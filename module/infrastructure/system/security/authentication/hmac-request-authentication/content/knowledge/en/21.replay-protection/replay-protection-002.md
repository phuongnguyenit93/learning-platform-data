# Replay signals in HMAC HTTP request authentication

> **Chapter:** Replay protection  
> **Lesson:** Replay signals — identifying, verifying, and investigating signs that a signed HTTP request has been re-sent, including legitimate retries, proxy auto-replays, or nonce-generation bugs.  
> **Context:** Module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` designs request authentication with HMAC using shared secrets and canonical requests containing method, URI, headers, or body under a signing contract. Replay protection must coordinate with timestamps/nonces, key rotation, proxies/gateways, authorization, and idempotency.

## 1. What counts as a replay signal?

Suppose a legitimate client signs a money transfer request:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: partner-2026-11
X-Timestamp: 1795800000
X-Nonce: 3NHKKNy74FG5cgv7QEYFjQ
X-Idempotency-Key: transfer-101
X-Signature: <base64url-hmac-sha256>

{"transferId":"transfer-101","amountMinorUnits":100000}
```

The client sends the request, the server verifies the HMAC, and executes the business operation. A few seconds later, another request arrives with **the exact same timestamp, nonce, method, target, body, and signature**. Computing HMAC on both requests yields the exact same result, because HMAC **has no memory** of prior requests.

This situation is a **very strong replay signal**, though the underlying cause can vary:

- An attacker captured the request and attempted to replay it.
- An HTTP client or proxy automatically retried the **verbatim signed request** after a connection error.
- A queue worker re-sent the same payload and signature after restarting.
- A test/load generator accidentally reused a request fixture.
- Two client instances generated identical nonces due to a broken random source or duplicated seed.

**A replay signal is not proof of an attacker.** The security layer must **reject reuse of an already claimed nonce** per contract, while the observability/investigation layer determines the root cause.

### 1.1 Valid HMAC does not mean a fresh request

Three distinct checks:

| Check | Question | What it does not prove |
| --- | --- | --- |
| HMAC | Do canonical bytes match the tag of an allowed shared secret? | That the request has never arrived before |
| Signed timestamp | Is the signing time still within the accepted window? | That the nonce has not already been used in that window |
| Atomic nonce claim | Has this identity/audience's nonce already been used? | Whether the sender is attacking or merely retrying |

Therefore, a **MAC-authenticated replay** can still occur within the time window. If the replay store works properly, the second request must be rejected before business logic creates side effects.

### 1.2 Lesson objectives

After this lesson, learners can:

1. Classify **strong**, **suggestive**, and **inconclusive** replay signals.
2. Distinguish replay of the same signed attempt from a retry re-signed with a fresh nonce.
3. Design a detector based on **valid HMAC + valid timestamp + atomic nonce claim**, rather than guessing from IP or body.
4. Analyze collisions of nonces, signatures, canonical fingerprints, and idempotency keys.
5. Collect telemetry safely and evaluate false positives, concurrency, proxy retries, cache eviction, and failover.
6. Use Java 17 to simulate replay scenarios and classify outcomes.
7. Propose operational response workflows without confusing authentication with authorization.

## 2. What is a replay, and which cases are not replays?

Within this lesson's profile, **an HTTP attempt** consists of signed values: client ID, key ID, audience, method, target, signed headers, timestamp, nonce, and body digest. A request represents a specific attempt when these values produce the same canonical bytes and tag.

### 2.1 Exact replay: re-sending a verbatim signed request

```text
Attempt 1:
  client=partner-01, audience=payments-api-prod
  timestamp=T, nonce=N, bodyHash=H, MAC=M
  HMAC=valid, timestamp=in-window
  atomic claim(N)=CLAIMED                 -> proceed

Attempt 2:
  client=partner-01, audience=payments-api-prod
  timestamp=T, nonce=N, bodyHash=H, MAC=M
  HMAC=valid, timestamp=in-window
  atomic claim(N)=ALREADY_USED            -> REJECT
```

This is the **strongest** signal that a request was re-sent. Even so, nonce reuse alone cannot prove an "attacker": automated retries can produce the exact same appearance.

### 2.2 Re-signed retry: not a replay of the same attempt

A client that did not receive a response may retry the same operation:

```text
Attempt A: timestamp=T1, nonce=N1, MAC=M1
Attempt B: timestamp=T2, nonce=N2, MAC=M2
Both: idempotencyKey=transfer-101, same businessPayload
```

If the client generates a **new** nonce, valid timestamp, and recomputes the signature, attempt B is a **new valid request at the authentication layer**. This is not a replay **of the same signed attempt**, though it still risks duplicating the transaction. The **idempotency** layer must link both attempts to a single operation.

Do not place "same JSON body" or "same idempotency key" logic into the replay detector and reject all new attempts; doing so can break legitimate retries.

### 2.3 Re-signing with the same nonce: different MAC, still rejected

If a secret holder signs two requests with different contents using **the same nonce** within one replay scope:

```text
Request A: nonce=N, bodyHash=H1, MAC=M1 (valid)
Request B: nonce=N, bodyHash=H2, MAC=M2 (valid)
```

Request B must be rejected if nonce N has already been claimed, even though its MAC differs. This may stem from a client bug, duplicated RNG seed, or intentional reuse by the key holder.

**Nonce uniqueness is a constraint on signed attempts within the defined scope**, not a raw string comparison of signatures.

### 2.4 Expired timestamp alone is not enough to conclude replay

A request with an expired timestamp is a **stale request**, which could be:

- An expired replay;
- A request stuck in a queue too long;
- Client/server clock skew;
- An SDK signing too early and sending too late;
- A timestamp filled in the wrong units (seconds vs. milliseconds).

Regardless of cause, a signed timestamp outside the window must be rejected. However, a "too old" error alone **does not prove** the request was processed previously.

## 3. Hierarchy of replay signals

For accurate analysis, classify based on **verified evidence** rather than a single observed pattern.

| Signal | Strength of evidence | Correct interpretation |
| --- | --- | --- |
| Claimed nonce, valid MAC, timestamp within window | **Very strong** | A signed nonce is being reused; reject |
| Same nonce and same verified canonical fingerprint | **Very strong** | Likely an exact signed-attempt retransmission |
| Same nonce but different canonical fingerprint, both MACs valid | **Very strong** | Uniqueness violation; likely bug or intentional signer reuse |
| Same signature text across multiple requests | Suggestive | May be exact replay, but check profile, key, body, scope, and validation |
| Same timestamp across multiple requests | **Weak** | Many requests can be signed within the same second |
| Same body hash or path | **Weak** | Multiple identical reads/writes can be completely legitimate |
| Same idempotency key, different nonce | Usually a business retry | Not an exact replay; requires business deduplication |
| Same IP or User-Agent | **Very weak** | NAT, proxy, load balancer can be shared |
| Expired timestamp | Signal that request is no longer valid | Does not prove the nonce was previously used |
| Duplicate `X-Nonce` header | Ambiguous input | HTTP parsing/format error, do not infer replay |
| Replay store error or data loss | **Indeterminate** | Must never be turned into an "unused" conclusion |

### 3.1 Difference between "evidence" and "verdict"

**Evidence** is information supporting investigation: whether the nonce collided, whether fingerprints match, what the previous response was, or whether a gateway retried.

**Verdict** is the security decision on the request path:

- `ACCEPTED`: required checks pass, new nonce is claimed.
- `BAD_SIGNATURE`: tag does not match canonical bytes.
- `EXPIRED` or `FUTURE`: signed timestamp is outside the window.
- `REPLAY`: valid nonce was already claimed within scope.
- `STORE_UNAVAILABLE`: cannot deterministically verify nonce state.

For requests resulting in `REPLAY`, never "accept again because it might just be a legitimate retry." The proper recovery for legitimate retries is for the client to create a **new attempt** with a fresh nonce/tag and a **stable idempotency key**.

### 3.2 Client-side vs. server-side signals

On the **client**, you may detect:

- Two attempts signed with the same nonce due to a generator bug;
- A signed `HttpRequest` object being re-sent without re-signing;
- Abnormal clock skew or requests sitting in a queue too long;
- Multiple workers sharing a static signed request fixture.

On the **server**, you may detect:

- Two claims for the same replay key;
- An already claimed nonce arriving from a different gateway route or instance;
- Two valid MACs using the same nonce with different fingerprints;
- Replay attempts spiking after disconnects, redeploys, or key rotations.

Both sides have partial visibility. The client **lacks the server's complete claim history**; the server **cannot be certain of the client's intent**. Correlation IDs and properly designed telemetry are needed for reconciliation.

## 4. Scope of replay detection: client, audience, and nonce

A nonce is not a global ID for the entire Internet. You must select a **single-use scope** in the signing profile.

Example namespace:

```text
hmac-replay:v1:<audience>:<authenticated-client-id>:<nonce>
```

Here:

- `audience` is server-configured and signature-bound.
- `authenticated-client-id` is treated as authenticated **only after valid MAC** and key policy checks.
- `nonce` has passed strict format validation and is included in canonical bytes.
- `v1` is the replay namespace version, not necessarily the key ID.

A valid HMAC request from client A should not occupy client B's nonce if the profile defines per-client uniqueness. Conversely, do not partition by `keyId` if policy requires a nonce to be used **once across key rotation** for the same client/audience.

### 4.1 When the same nonce appears on two endpoints

Suppose a signer uses nonce N for:

```text
POST /v1/orders?mode=commit
POST /v1/refunds?mode=commit
```

For the same client and audience, under this lesson's protection profile, nonce N **must not be reused**, even though the targets differ. If per-endpoint uniqueness is desired, it must be explicitly specified and evaluated for allowing clients to reuse nonces across endpoints; never slip the path into the Redis key just to "reduce collisions" when doing so relaxes policy.

### 4.2 When multiple keys are active simultaneously

During key rotation, the server may temporarily accept two distinct key IDs. Two requests signed with two valid keys carry the same nonce:

```text
Key A: client=partner-01, nonce=N, MAC_A valid
Key B: client=partner-01, nonce=N, MAC_B valid
```

If the profile scopes nonces by `client + audience`, the second one must still be rejected. Do not implicitly treat changing key ID as a "nonce namespace reset."

## 5. Verify HMAC before concluding a nonce is duplicated

An `X-Nonce` header sent by an external party is **not inherently trustworthy**. An attacker can try millions of random or deliberately colliding nonce strings. If the server records the nonce before authenticating the HMAC, the attacker can cause **nonce poisoning**: marking a nonce "used" even though the request was not validly signed.

Recommended order:

```mermaid
flowchart TD
    A["Request at trust boundary"] --> B{"HTTP framing/headers/size/format valid?"}
    B -->|No| X["Reject"]
    B -->|Yes| C["Resolve active key by client/key/audience/profile"]
    C --> D{"Key valid?"}
    D -->|No| X
    D -->|Yes| E["Build canonical bytes from method/URI/headers/raw body"]
    E --> F["HMAC-SHA256 and compare tag bytes"]
    F --> G{"HMAC matches?"}
    G -->|No| X
    G -->|Yes| H{"Signed timestamp fresh?"}
    H -->|No| X
    H -->|Yes| I["Atomic claim nonce in shared replay store"]
    I --> J{"Claim result?"}
    J -->|NEW| K["Authorization + idempotency"]
    J -->|ALREADY_USED| X
    J -->|UNKNOWN / FAILED| X
```

**Do not infer "a valid replay occurred" from a duplicate nonce on a request with a bad MAC.** An unauthenticated request may copy a nonce from a real request without knowing the secret, or match by coincidence.

### 5.1 Canonical bytes must include the nonce

Example self-designed contract `hmac-replay-signals-v1`:

```text
hmac-replay-signals-v1
payments-api-prod
POST
/v1/transfers?mode=commit
application/json
partner-01
partner-2026-11
1795800000
3NHKKNy74FG5cgv7QEYFjQ
transfer-101
<sha256-lowercase-hex-of-raw-body>
```

Format:

1. Version and audience are bound in the signature.
2. Method/target are the actual HTTP values agreed upon at the trust boundary.
3. Content-Type, client/key ID, signed timestamp, signed nonce, and idempotency key are grammar-validated.
4. Body digest is SHA-256 of **raw body bytes** per contract.
5. Join lines with LF `0x0A`, encode UTF-8, no trailing LF.
6. Tag is 32-byte HMAC-SHA256, sent as unpadded Base64URL (43 characters).

```text
bodyHashHex = lower_hex(SHA256(rawBodyBytes))
canonicalBytes = UTF8(joinWithLF(
    version, audience, method, rawTarget, contentType,
    clientId, keyId, timestamp, nonce, idempotencyKey, bodyHashHex))
expectedTag = HMAC_SHA256(sharedSecret, canonicalBytes)
receivedTag = BASE64URL_DECODE(signatureHeader)
macValid = constant_time_compare(expectedTag, receivedTag)
```

Do not accept client-supplied "canonical request text" as truth. The server must rebuild it from the actual request, handling duplicate signed headers, URI encoding, and header/body canonicalization per profile.

### 5.2 Reject duplicate headers before MAC comparison

```http
X-Nonce: 3NHKKNy74FG5cgv7QEYFjQ
x-nonce: AAAAAAAAAAAAAAAAAAAAAA
```

HTTP header names are case-insensitive. If a proxy picks the first value, the verifier picks the last value, and the backend picks another, the replay store may claim one nonce while business logic processes a different request.

Reject duplicate signed headers at the layer that can still observe their raw structure. If a proxy already merges them before the verifier sees them, the gateway configuration must be tested and must reject ambiguous input at the appropriate point.

## 6. Fingerprint: request fingerprint for investigation

To distinguish **exact replay** from **nonce reuse with different content**, you can compute a request fingerprint from the **authenticated canonical bytes**.

```text
fingerprint = lowercase_hex(SHA256(canonicalRequestBytes))
```

Because canonical bytes contain method, target, signed timestamp, nonce, idempotency key, and body digest, the fingerprint changes if any signed field under the profile differs.

| Two receipts | Nonce | Fingerprint | Internal interpretation |
| --- | --- | --- | --- |
| A then A | Same | Same | The same signed attempt was re-sent |
| A then B, B has a different body but valid signature | Same | Different | Nonce reused on a different signed request |
| A then B, B has a fresh nonce | Different | Different | Two distinct attempts, check idempotency |
| A then forged request without valid MAC | Possibly same | Should not compute/compare as reliable evidence | Blocked at HMAC first |

**This is investigative data, not a replacement for the replay key.** An implementation can simply store `nonce -> used` and reject all duplicate claims without fingerprints.

### 6.1 A fingerprint is not a business identifier

If a client sends two signed requests with identical JSON bodies but different nonces, their canonical fingerprints **differ** because the nonce is signed. That is correct fingerprint behavior for an **HTTP attempt**, yet does not prove two separate business actions were intended.

To identify a transaction, you need an authenticated business operation ID/idempotency key checked under separate business policy.

### 6.2 Do not expose fingerprints arbitrarily

SHA-256 is not an obfuscation mechanism. If canonical bytes contain predictable fields, the digest can reveal relationships or allow dictionary guessing in certain scenarios. Do the following:

- Store fingerprints only for debugging within an evaluated scope.
- Do not log shared secrets, expected HMACs, sensitive raw bodies, or full canonical requests.
- Consider computing fingerprints via **HMAC with a separate diagnostic key** if you need to limit data guessing from logs.
- Enforce TTL, access control, and retention on telemetry.
- Never turn nonces, signatures, or fingerprints into ultra-high-cardinality **metric labels**.

Whether fingerprints are "same" or "different" should be an **internal classification code**; there is no need to return those details to rejected callers.

## 7. Atomic replay claim: the decisive signal

Do not use logic like:

```text
if NOT EXISTS(replayKey):
    SET replayKey
    accept
```

Two concurrent requests can both observe the key absent and both execute business logic. You must use **an atomic insert-if-absent operation**.

Redis example on a single primary:

```redis
SET hmac-replay:v1:payments-api-prod:partner-01:<nonce> 1 NX EX 420
```

Interpretation:

| Result | Meaning | Decision |
| --- | --- | --- |
| `OK` | Fresh nonce atomically claimed | Proceed to authorization |
| Nil / not written because key exists | Nonce already claimed | Reject replay |
| Timeout, failover, connection error | Indeterminate outcome | **Fail closed**, do not run business logic |

If storing fingerprints to classify duplicates, you can set the replay key's **value** to the fingerprint on initial claim. When `SET NX EX` returns "already exists," an additional read can help investigate whether the fingerprint matches or differs. **Never use `GET` then `SET` to decide acceptance.** Diagnostic reads can race with expiration; if data is gone or status is unclear, the system must still reject based on the original claim outcome.

### 7.1 Timestamp window and TTL

Suppose the profile accepts:

- `PAST=300` seconds in the past;
- `FUTURE=60` seconds in the future.

Timestamp `t` is valid when:

\[
now - PAST \le t \le now + FUTURE.
\]

A request can be accepted earliest at `now=t-FUTURE`, and latest at `now=t+PAST`. Maximum duration from earliest claim to final deadline:

\[
TTL_{\text{min, ideal}} = PAST + FUTURE = 360\ \text{seconds}.
\]

An example TTL of `420 seconds` adds 60 seconds of buffer for operational variance analyzed above. In real systems, calculate margin based on cross-instance clock skew, latency, TTL precision, and consistency requirements. With a symmetric ±300-second window, the maximum protection span is **600 seconds**, not 300 seconds.

**Replay signals can vanish if TTL is set too short or the store loses records**, even if the nonce was once claimed. Therefore, a store reporting "nonce not seen" is not global proof that the request never appeared historically.

### 7.2 Multi-region and failover

Redis `SET NX EX` is atomic on a single primary, but asynchronous replication can lose acknowledged records before failover. If two regions have independent primaries, the same nonce can be claimed concurrently in both regions.

For high-risk transactions:

- Choose a uniqueness scope backed by suitable consistency;
- Route or synchronize to prevent double claims across regions;
- Monitor failover, eviction, replication lag, and cache flushes;
- Consider a durable database unique constraint or a stronger-consistency claim system;
- **Do not treat a replay cache as exactly-once guarantees for money transfers**; business-layer idempotency and transactions are required.

## 8. Java 17: classifying replay signals after HMAC verification

The following example runs on JDK 17 with no external dependencies. Its goal is to simulate:

- A request with valid MAC and fresh nonce being accepted;
- Exact signed attempt replay;
- Two requests **both with valid HMACs** reusing the same nonce with different bodies;
- Retry with a new nonce and the old idempotency key;
- Nonce modified after signing causing a bad MAC;
- Expired timestamp and unavailable replay store;
- Two threads racing to claim one nonce, with only one accepted.

**Modeling note:** The code uses an in-JVM `ConcurrentHashMap` to illustrate atomic claims. It **lacks TTL, durability, replication, or cross-instance shared state**, so it **must not be used as-is in production**. To focus on replay, method, target, Content-Type, client ID, key ID, and audience are hardcoded; a real HTTP adapter must read/validate these fields from actual requests.

Save as `ReplaySignalsDemo.java`:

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
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplaySignalsDemo {
    private static final String PROFILE = "hmac-replay-signals-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String METHOD = "POST";
    private static final String TARGET =
            "/v1/transfers?mode=commit";
    private static final String CONTENT_TYPE = "application/json";
    private static final String CLIENT = "partner-01";
    private static final String KEY_ID = "partner-2026-11";
    private static final long PAST = 300;
    private static final long FUTURE = 60;
    private static final long TTL = PAST + FUTURE + 60;

    private ReplaySignalsDemo() {}

    enum Verdict {
        ACCEPTED, BAD_FORMAT, BAD_SIGNATURE,
        EXPIRED, FUTURE_TIMESTAMP,
        REPLAY_SAME_REQUEST, REPLAY_DIFFERENT_REQUEST,
        STORE_UNAVAILABLE
    }

    enum ClaimType {
        FIRST, DUPLICATE_SAME, DUPLICATE_DIFFERENT
    }

    record ClaimResult(ClaimType type) {}

    static final class StoreFailure extends Exception {
        StoreFailure(String reason) { super(reason); }
    }

    interface ReplayStore {
        ClaimResult claimOnce(
                String replayKey, String fingerprint, long ttlSeconds)
                throws StoreFailure;
    }

    // Only illustrates atomicity within one JVM. No TTL.
    static final class DemoStore implements ReplayStore {
        private final ConcurrentHashMap<String, String> used =
                new ConcurrentHashMap<>();

        @Override
        public ClaimResult claimOnce(
                String replayKey, String fingerprint, long ttlSeconds) {
            String previous = used.putIfAbsent(replayKey, fingerprint);
            if (previous == null) {
                return new ClaimResult(ClaimType.FIRST);
            }
            return new ClaimResult(
                    previous.equals(fingerprint)
                            ? ClaimType.DUPLICATE_SAME
                            : ClaimType.DUPLICATE_DIFFERENT);
        }
    }

    public record SignedRequest(
            String timestamp,
            String nonce,
            String idempotencyKey,
            byte[] rawBody,
            String signature) {

        public SignedRequest {
            rawBody = rawBody == null ? null : rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    static String freshNonce(SecureRandom rng) {
        byte[] random = new byte[16];
        rng.nextBytes(random);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(random);
    }

    static boolean validNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] nonce = Base64.getUrlDecoder().decode(value);
            return nonce.length == 16
                    && Base64.getUrlEncoder()
                            .withoutPadding()
                            .encodeToString(nonce).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static boolean validFields(SignedRequest request) {
        return request != null
                && request.timestamp() != null
                && request.timestamp().matches("[1-9][0-9]{9,11}")
                && validNonce(request.nonce())
                && request.idempotencyKey() != null
                && request.idempotencyKey()
                        .matches("[A-Za-z0-9._-]{1,80}")
                && request.rawBody() != null
                && request.rawBody().length > 0
                && request.rawBody().length <= 1_048_576;
    }

    static byte[] canonicalBytes(SignedRequest request)
            throws GeneralSecurityException {
        if (!validFields(request)) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));

        String canonical = String.join("\n",
                PROFILE, AUDIENCE,
                METHOD, TARGET, CONTENT_TYPE,
                CLIENT, KEY_ID,
                request.timestamp(),
                request.nonce(),
                request.idempotencyKey(),
                bodyHash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(data);
    }

    static SignedRequest signForDemo(
            byte[] secret, SignedRequest unsigned)
            throws GeneralSecurityException {

        byte[] tag = hmac(secret, canonicalBytes(unsigned));
        String signature = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);

        return new SignedRequest(
                unsigned.timestamp(),
                unsigned.nonce(),
                unsigned.idempotencyKey(),
                unsigned.rawBody(),
                signature);
    }

    static SignedRequest request(
            long timestamp, String nonce,
            String operationId, byte[] body) {
        return new SignedRequest(
                Long.toString(timestamp),
                nonce,
                operationId,
                body,
                "");
    }

    static Verdict verify(
            byte[] resolvedSecret,
            SignedRequest request,
            Clock clock,
            ReplayStore store) throws GeneralSecurityException {

        if (resolvedSecret == null || resolvedSecret.length < 32
                || clock == null || store == null
                || !validFields(request)
                || request.signature() == null
                || !request.signature()
                        .matches("[A-Za-z0-9_-]{43}")) {
            return Verdict.BAD_FORMAT;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder()
                    .decode(request.signature());
        } catch (IllegalArgumentException malformedTag) {
            return Verdict.BAD_FORMAT;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder()
                        .withoutPadding()
                        .encodeToString(supplied)
                        .equals(request.signature())) {
            return Verdict.BAD_FORMAT;
        }

        byte[] canonical = canonicalBytes(request);
        byte[] expected = hmac(resolvedSecret, canonical);

        if (!MessageDigest.isEqual(expected, supplied)) {
            return Verdict.BAD_SIGNATURE;
        }

        long signedAt = Long.parseLong(request.timestamp());
        long now = clock.instant().getEpochSecond();
        final long earliest;
        final long latest;
        try {
            earliest = Math.subtractExact(now, PAST);
            latest = Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return Verdict.BAD_FORMAT;
        }

        if (signedAt < earliest) return Verdict.EXPIRED;
        if (signedAt > latest) return Verdict.FUTURE_TIMESTAMP;

        // Fingerprint ONLY AFTER MAC and timestamp pass.
        String fingerprint = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(canonical));

        // Namespace excludes key ID: nonce is one-time per client+audience.
        String replayKey = "hmac-replay:v1:" + AUDIENCE
                + ":" + CLIENT + ":" + request.nonce();

        final ClaimResult claim;
        try {
            claim = store.claimOnce(replayKey, fingerprint, TTL);
        } catch (StoreFailure unavailable) {
            return Verdict.STORE_UNAVAILABLE;
        }

        return switch (claim.type()) {
            case FIRST -> Verdict.ACCEPTED;
            case DUPLICATE_SAME -> Verdict.REPLAY_SAME_REQUEST;
            case DUPLICATE_DIFFERENT ->
                    Verdict.REPLAY_DIFFERENT_REQUEST;
        };
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        byte[] body1 = (
                "{\"transferId\":\"transfer-101\","
                + "\"amountMinorUnits\":100000}"
        ).getBytes(StandardCharsets.UTF_8);
        byte[] body2 = (
                "{\"transferId\":\"transfer-101\","
                + "\"amountMinorUnits\":900000}"
        ).getBytes(StandardCharsets.UTF_8);

        String nonce = freshNonce(rng);
        SignedRequest first = signForDemo(
                secret, request(now, nonce, "transfer-101", body1));

        DemoStore store = new DemoStore();
        System.out.println("First: "
                + verify(secret, first, clock, store));
        System.out.println("Exact replay: "
                + verify(secret, first, clock, store));

        // Same nonce, different body, but new valid HMAC.
        SignedRequest changedBody = signForDemo(
                secret, request(now, nonce, "transfer-101", body2));
        System.out.println("Valid MAC, reused nonce, changed body: "
                + verify(secret, changedBody, clock, store));

        // Same business intent, but new attempt with different nonce.
        SignedRequest retry = signForDemo(
                secret, request(now, freshNonce(rng),
                        "transfer-101", body1));
        System.out.println("New nonce retry: "
                + verify(secret, retry, clock, store));

        // Modify nonce after signing, keep old signature.
        SignedRequest forged = new SignedRequest(
                first.timestamp(), freshNonce(rng),
                first.idempotencyKey(), first.rawBody(),
                first.signature());
        System.out.println("Tampered nonce: "
                + verify(secret, forged, clock, store));

        // Sign a genuinely expired request.
        SignedRequest expired = signForDemo(
                secret, request(now - 301, freshNonce(rng),
                        "transfer-101", body1));
        System.out.println("Signed expired request: "
                + verify(secret, expired, clock, store));

        ReplayStore unavailable = (key, fingerprint, ttl) -> {
            throw new StoreFailure("timeout");
        };
        SignedRequest fresh = signForDemo(
                secret, request(now, freshNonce(rng),
                        "transfer-101", body1));
        System.out.println("Store unavailable: "
                + verify(secret, fresh, clock, unavailable));

        // Two threads race to claim the same signed request via shared store.
        DemoStore concurrentStore = new DemoStore();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Callable<Verdict> task = () -> {
            start.await();
            return verify(secret, first, clock, concurrentStore);
        };
        try {
            Future<Verdict> a = pool.submit(task);
            Future<Verdict> b = pool.submit(task);
            start.countDown();
            Verdict left = a.get();
            Verdict right = b.get();
            long accepted =
                    (left == Verdict.ACCEPTED ? 1 : 0)
                    + (right == Verdict.ACCEPTED ? 1 : 0);
            System.out.println("Concurrent exactly one accepted: "
                    + (accepted == 1));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Run with Java 17:

```bash
javac -encoding UTF-8 ReplaySignalsDemo.java
java ReplaySignalsDemo
```

Expected **status** output:

```text
First: ACCEPTED
Exact replay: REPLAY_SAME_REQUEST
Valid MAC, reused nonce, changed body: REPLAY_DIFFERENT_REQUEST
New nonce retry: ACCEPTED
Tampered nonce: BAD_SIGNATURE
Signed expired request: EXPIRED
Store unavailable: STORE_UNAVAILABLE
Concurrent exactly one accepted: true
```

### 8.1 How to read the output

- `First`: valid MAC, timestamp in window, nonce claimed for the first time.
- `Exact replay`: same canonical fingerprint and nonce → strong signal of retransmission.
- `Valid MAC, reused nonce, changed body`: a signer created a different request with an already used nonce. Could be an SDK bug, cloned RNG environment, or a signer intentionally violating the profile. **Still rejected.**
- `New nonce retry`: new attempt passes authentication, but business logic must check the idempotency key to avoid transferring money twice.
- `Tampered nonce`: modifying the nonce without re-signing breaks the MAC. The server **does not claim this nonce**.
- `Signed expired request`: valid HMAC, but timestamp is too old.
- `Store unavailable`: fail closed, no processing.
- `Concurrent exactly one accepted`: `putIfAbsent` demonstrates that only one claim succeeds when threads share a store.

### 8.2 Crucial limitations

This example **is not a production verifier**:

- No real HTTP parser, TLS, gateway, duplicate-header handling, or request framing validation.
- Method, target, client/key ID, and audience are hardcoded; a real server must reconstruct them from actual HTTP requests and a trusted key resolver.
- No strict JSON parsing, no duplicate object key or schema checks; handlers must consume the exact verified payload.
- `DemoStore` **does not support TTL, multi-process, multi-region, durability, restart, or failover**.
- Labels `REPLAY_SAME_REQUEST` and `REPLAY_DIFFERENT_REQUEST` are for **internal diagnostics** only; public APIs need not distinguish them.
- The program does not implement authorization/idempotency transactions and does not measure end-to-end MAC timing.

**The takeaway for real deployments** is the verification order and atomic claim, not using `ConcurrentHashMap` as a cluster security control.

## 9. Replay signals through proxies and gateways

When the path is client → CDN → API gateway → Java service, replay can occur at multiple hops.

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway
    participant V as HMAC verifier
    participant S as Replay store
    participant B as Business service
    C->>G: Signed request, nonce N
    G->>V: First send with nonce N
    V->>V: Valid MAC and timestamp
    V->>S: Atomic claim N
    S-->>V: NEW
    V->>B: Authorization and idempotency
    Note over G,V: Connection fails, gateway may auto-retry
    G->>V: Re-sends same signed request, nonce N
    V->>V: MAC and timestamp may still be valid
    V->>S: Atomic claim N
    S-->>V: ALREADY_USED
    V-->>G: Reject replay
```

### 9.1 Gateway retry vs. client re-sign

If a gateway does not hold the shared secret and is not a signing principal, it **cannot alter the nonce/timestamp and produce a valid MAC**. Therefore, gateway auto-retries typically re-send the same signed request and risk being blocked by the nonce store.

The client or an authorized re-signing component can create a **new attempt** with a new nonce, timestamp, and MAC. This must be paired with explicit retry/idempotency policies. Never bypass the replay detector just to preserve gateway auto-retry.

### 9.2 Parser differentials can mask signals

Common pitfalls:

| Issue | Impact | Action |
| --- | --- | --- |
| Gateway merges two `X-Nonce` headers | Verifier cannot see the ambiguous original input | Reject duplicates at a hop that can still observe them |
| Gateway rewrites URI | Client signed one target, backend processes another | Define clear trust boundaries and canonicalization |
| HTTP/2 `:path` translated to HTTP/1.1 request-target | Different wire representation | Sign defined semantic representation, test across protocols |
| Proxy auto-decompresses or re-serializes JSON | Body bytes after gateway differ from signed bytes | Constrain Content-Encoding and hash exact payload per contract |
| Client-supplied `X-Forwarded-*` headers | Can spoof origin/hops | Gateway strips and regenerates per trust policy |
| Both client and gateway retry | Same signed attempt replayed repeatedly | Telemetry helps pinpoint the retrying hop |
| Load balancer switches instances | Local nonce store misses prior claim | Use a shared consistent store |

HMAC and the replay store only protect **the exact request understood by the verifier**. If proxy and backend disagree on framing, method, URI, or headers, fix the trust boundary/parser differential rather than merely increasing TTL.

## 10. Distinguishing false positives from real attacks

**The replay detector should not try to guess intent on the request path.** The security path only needs to ensure that once a nonce is claimed, it is not processed a second time. The investigation path can examine additional signals.

### 10.1 Common benign causes

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Exact replay right after connection reset | HTTP client/proxy retried same signature | Client correlation ID, gateway retry logs |
| Replay signals spike after deploy | SDK reusing a signed request object | Check that signer creates a nonce per network attempt |
| Nonce collisions across multiple pods | Duplicated RNG seed or snapshot | Check `SecureRandom` lifecycle, restore/restart |
| Stale timestamps without duplicate claims | Queueing or clock skew | Measure queue delay and clock drift |
| Same idempotency key with different nonces | Retry working as designed | Check business idempotency store |
| Duplicate nonce headers | Proxy/HTTP SDK merge behavior | Capture permitted test traffic at ingress |
| Claim state lost after failover | Weak replay store durability | Failover logs, replication lag, eviction |
| Same body multiple times | Polling or identical legitimate business actions | Compare operation IDs, do not blame replay |

A client bug causing duplicate nonces can cause legitimate requests to be rejected. Never solve this by allowing nonce reuse: that destroys replay protection. Instead, fix the signer, create new attempts, and use idempotency.

### 10.2 Signals raising suspicion of adversarial behavior

- Multiple exact replays originating from completely different networks/ASNs or devices after initial use, while credentials are valid.
- Attempts to replay the same request into multiple regions near-simultaneously to exploit replication races.
- Old requests repeatedly replayed near the timestamp expiration boundary.
- Exploiting traffic after a period of suspected traffic capture, token, or logging exposure.
- Different nonces sent with the same old signature (producing bad MACs), suggesting attempts to probe or evade the store.
- Valid HMACs across signed requests with different payloads yet frequent nonce reuse, warranting signer/credential compromise checks.

These signals **do not prove an attack** without context. Do not infer individual identity or malicious intent from an IP, geographic region, or single indicator alone.

## 11. Observability and telemetry for replay protection

Telemetry aims to detect incidents, investigate false positives, and confirm replay-protection guarantees are working. Never log full secrets just to hunt replays.

### 11.1 Recommended event codes

| Internal code | Condition | Notes |
| --- | --- | --- |
| `hmac.signature_invalid` | MAC mismatch | Not yet classified as an authenticated replay |
| `hmac.timestamp_expired` | Signed timestamp too old | May indicate stale queue/clock |
| `hmac.timestamp_future` | Signed timestamp too far in future | May indicate clock skew |
| `hmac.nonce_claimed` | Atomic claim returned NEW | Does not yet imply authorization |
| `hmac.nonce_duplicate_same` | Duplicate nonce and matching fingerprint | Signal of exact signed-attempt retry |
| `hmac.nonce_duplicate_different` | Duplicate nonce with differing signed fingerprint | Signal of anomalous nonce reuse |
| `hmac.replay_store_unavailable` | Indeterminate claim status | Fail closed |
| `hmac.key_inactive` | Key not/no longer allowed by policy | Do not treat as replay |
| `business.idempotency_hit` | Fresh attempt, operation already has a result | Distinguish from nonce replay |
| `business.authorization_denied` | Valid MAC/nonce, insufficient permissions | Independent authorization failure |

Public response paths do not need to return all detailed internal codes. For instance, `nonce_duplicate_same` and `nonce_duplicate_different` can both return a generic "request cannot be accepted" error. Avoid letting public errors act as an oracle for replay state or transaction history.

### 11.2 Metrics should have low cardinality

Example:

```text
hmac_verify_total{result="bad_signature",profile="v1"}
hmac_verify_total{result="timestamp_expired",profile="v1"}
hmac_replay_claim_total{result="new",region="ap-southeast"}
hmac_replay_claim_total{result="duplicate",region="ap-southeast"}
hmac_replay_claim_total{result="unavailable",region="ap-southeast"}
hmac_replay_store_latency_seconds{operation="claim"}
hmac_gateway_retries_total{route="transfers"}
```

Do not attach `nonce`, `signature`, raw user ID, body digest, or full paths containing PII as metric labels. At high request volumes, cardinality will explode and can crash the monitoring system.

### 11.3 Safe structured logging

An investigative event might include:

```json
{
  "event": "hmac.nonce_duplicate_same",
  "profile": "hmac-replay-signals-v1",
  "audience": "payments-api-prod",
  "routeTemplate": "POST /v1/transfers",
  "clientRef": "opaque-client-reference",
  "requestCorrelationId": "req-example-1024",
  "gatewayAttempt": 2,
  "region": "region-example",
  "timeWindowResult": "in_window",
  "claimOutcome": "duplicate",
  "fingerprintRelation": "same",
  "decision": "reject"
}
```

This is an **illustrative** structure, not a mandate to log these exact fields. Evaluate what information can be retained, who can read it, and retention limits. Restrict raw nonces, signatures, secrets, bodies, and canonical requests in production logs.

If you need to correlate events sharing the same nonce without exposing the raw nonce, you can compute a reference via **HMAC of the nonce using a separate diagnostic key**, namespaced by client/audience, with limited retention. The diagnostic key must never replace signing keys, and its usage must be controlled.

## 12. Investigation workflow when replays spike abnormally

When seeing a spike in `nonce_duplicate` rates, do not immediately jump to credential theft. A workflow may include:

1. **Confirm safe blocking:** duplicate claim outcomes must stop business logic; unavailable stores must fail closed.
2. **Classify errors:** bad MAC, out-of-window timestamp, duplicate nonce, or idempotency hit? These are distinct phenomena.
3. **Scope the incident:** profile, audience, client reference, route template, region, and time window using permitted telemetry.
4. **Correlate retries:** are HTTP SDKs, gateways, load balancers, or queues re-sending the same signed attempt?
5. **Check nonce generator:** SDK changes, deterministic test sources, static seeds, multiple pods, VM snapshot/restore, clocks, or lifecycle.
6. **Check replay store:** eviction, failover, replication lag, key namespace, TTL, clock skew, multi-region routing.
7. **Check key policy:** did key rotation, key ID, or client identity change? Is a revoked key still accepted by some node?
8. **Check idempotency:** if an operation already succeeded, do fresh retries return the old result rather than running a second side effect?
9. **Assess adversarial risk:** cross-region patterns, unusual hops, leaked logs/traffic, signer compromise; do not speculate on causes without evidence.
10. **Remediate and add tests:** update gateway retry policy, signer, replay store, or key rotation; add regression tests at the layer where the failure occurred.

When store outcomes are uncertain, **never execute business logic to "avoid dropping requests."** Return a temporary error and instruct clients to send a newly signed attempt under idempotency rules rather than letting an old nonce pass.

### 12.1 Distinguishing three scenarios with similar "repeat" symptoms

**Scenario A — attacker replays a signed request:** valid HMAC, nonce was claimed previously. Detector rejects it. Operations may need to investigate traffic capture leaks or credential exposure.

**Scenario B — SDK auto-retry:** first request was received by the server, response lost. SDK replays identical headers/signature, causing nonce collision. Detector **also rejects it**. Fix the SDK to re-sign a new attempt keeping the idempotency key, and provide a status-lookup API.

**Scenario C — two legitimate identical business requests:** same body or same customer/amount, yet different nonces, new signatures, and possibly different idempotency keys. The replay detector must not classify this as an exact replay. If the business requires blocking duplicate payments, that policy belongs to business idempotency/fraud controls.

## 13. Key rotation, replay signals, and credential compromise

During rotation, multiple key IDs may be permitted concurrently per client policy. These requirements still hold:

- Look up a single secret by `clientId + keyId + audience + signingProfile`.
- Revoked/expired keys must be rejected even when the tag is valid and the nonce is unused.
- Never try every key/algorithm/canonicalization variant until the MAC matches.
- Claim nonces within the defined scope **across rotation** if policy enforces per-client/audience uniqueness.
- Keep `key_inactive`, `signature_invalid`, and `nonce_duplicate` events distinct.

**A compromised key lets an attacker create new signed requests with new nonces.** The replay detector only blocks nonce reuse; it cannot block fresh requests signed with a stolen key. Hence secret protection, revocation, least privilege, TLS, anomaly monitoring, and authorization are essential.

### 13.1 Replay and authorization are separate layers

For example, a client holding a valid secret sends a fresh signed request to modify another tenant's resource. The HMAC is valid, the timestamp is fresh, and the nonce is new; the replay detector returns **NEW**, yet authorization must reject because the client lacks permission.

Never treat `nonce_claimed` as sufficient proof to grant access; it merely means a nonce was recorded once in the replay store. A valid signer does not automatically become an admin.

### 13.2 Replay differs from exactly-once

The same business operation can produce multiple signed attempts with distinct nonces:

```text
Attempt 1: N1, signature1, idempotencyKey=transfer-101
Attempt 2: N2, signature2, idempotencyKey=transfer-101
```

Both may yield `NEW` at the replay store. The idempotency layer must use operation ID/body hash/client context and durable transactions to decide whether to return the stored result or create a new execution. Nonces are anti-replay checks at the authentication layer; idempotency protects side effects at the business layer.

## 14. Replay signal test matrix

### 14.1 Functional test cases

| Case | Condition | Expectation |
| --- | --- | --- |
| First request | Valid HMAC, valid timestamp, fresh nonce | Claim NEW |
| Exact replay within window | Same signed request/tag/nonce | REPLAY, business logic does not run |
| Reused nonce, different body, validly re-signed MAC | Same client/audience/nonce | REPLAY, can classify different fingerprint |
| Modified nonce, old tag kept | Canonical bytes change | BAD_SIGNATURE, no claim |
| Same body, new nonce, new MAC | Fresh attempt | Passes anti-replay, checked by idempotency |
| Same idempotency key, different nonce | Proper retry | Not treated as replay, business deduplication |
| Same timestamp, different nonce | Signed in the same second | Not treated as replay |
| Expired request with valid MAC | Signed timestamp outside window | EXPIRED before claim |
| Far-future request | Signed timestamp beyond policy | FUTURE before claim |
| Duplicate nonce with bad MAC | Attacker copied nonce | BAD_SIGNATURE before claim |
| Duplicate `X-Nonce` header | Ambiguous HTTP input | Parsing/format rejection |
| Duplicate signature header | Two signature values | Reject, do not pick arbitrarily |
| Different client, same nonce | Per-client/audience scope | No replay key collision if independently authenticated |
| Key rotation, same client/nonce | Two valid keys | Subsequent attempt blocked per defined scope |
| Store unavailable | Uncertain timeout/failover | Fail closed |
| Eviction before TTL | Claim record lost while request still valid | Test exposes risk of accepting replay |
| Concurrent duplicate | Two threads/nodes, same nonce | Only one claim succeeds |
| Multi-region | Two regions receive same nonce | Architecture must enforce uniqueness |
| Gateway auto-retry | Re-sends same signed request | Nonce store rejects |
| JSON body reformat | Payload bytes differ from signed body | MAC mismatch under raw-body profile |
| HTTP/2 → HTTP/1.1 | Different wire representations | Canonical semantics match or reject |
| Valid HMAC/nonce, unauthorized | Another tenant's resource | Authorization rejects |
| Replay blocked when client must retry | Re-sign new nonce, keep operation ID | No duplicate side effects |

### 14.2 Golden test vectors

Use a fixed test dataset:

```text
profile: hmac-replay-signals-v1
algorithm: HmacSHA256
test_secret_hex: <32-byte-test-secret>
audience: payments-api-prod
client_id: partner-01
key_id: partner-2026-11
method: POST
raw_target: /v1/transfers?mode=commit
content_type: application/json
timestamp: <fixed-epoch-seconds>
nonce: <fixed-base64url-22-char>
idempotency_key: transfer-101
raw_body_utf8_hex: <exact-test-body-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_utf8_hex: <exact-canonical-bytes>
hmac_tag_hex: <64-lowercase-hex>
signature_base64url: <43-char-tag>
first_claim: NEW
second_claim_same_nonce: ALREADY_USED
```

The `<...>` tokens are placeholders, **not** precomputed values. In actual tests, populate independently verified test data. Separate HMAC/canonical byte vectors from integration tests for TTL, concurrency, failover, and gateways.

### 14.3 Two-request concurrency test

Use `CountDownLatch` in the Java sample so two threads send the same signed request near-simultaneously. Assert:

```text
acceptedCount == 1
duplicateCount == 1
businessSideEffects <= 1
```

This test only illustrates atomicity within a single JVM. Production requires testing across multiple API instances/regions against a real shared store, including failover and eviction scenarios. Passing this test does not by itself prove replay store durability under all failures.

## 15. Common mistakes when identifying replay

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying solely on duplicate signature text | Confuses retries/formatting, misses nonce reuse with a different MAC | Claim nonce after HMAC/time |
| Relying solely on timestamp | Multiple requests in the same second misclassified | Sign timestamp and nonce separately |
| Using body hash as replay key | Legitimate business requests with same body get rejected | Nonce key for anti-replay, business key for idempotency |
| Claiming nonce before MAC | Attacker poisons the store | HMAC before claim |
| Trusting client ID header before auth | Spoofed namespaces and metrics | Resolve identity/key policy then MAC |
| Using `GET` then `SET` | Race condition | Atomic insert-if-absent |
| Using only local in-memory map in cluster | Other nodes miss already used nonces | Shared consistent replay store |
| Setting TTL equal to past allowance without future | Nonce expires early | Calculate `PAST + FUTURE + margin` |
| Accepting when store times out | Replay protection bypass | Fail closed |
| Losing cache state after failover | Old requests can be accepted | Evaluate durability/eviction |
| Splitting replay namespace arbitrarily by key ID | Nonce reuse possible after rotation | Scope by client/audience policy |
| Returning fingerprint details to callers | Increases information oracle | Generic public error, internal telemetry |
| Attaching raw nonce as a metric label | Cardinality explosion | Use result/route/profile/region |
| Treating every duplicate nonce as an attacker | Misdiagnosed root cause | Check retries, RNG, gateway, logs |
| Skipping idempotency when nonce is fresh | Double payment/side effect | Transaction/idempotency store |
| Skipping authorization when HMAC is valid | Cross-resource/tenant privilege escalation | Independent authorization |

## 16. Practice exercises

**Exercise 1 — Classifying evidence:** A system records two requests with the same timestamp and body but different nonces. Is that enough to conclude a replay? List what additional details to check and when this could be a business retry.

**Exercise 2 — Exact replay:** Use `ReplaySignalsDemo` to submit a signed request twice to the same `DemoStore`. Identify the condition that shifts the outcome from `ACCEPTED` to `REPLAY_SAME_REQUEST` and explain why the MAC remains valid.

**Exercise 3 — Same nonce, changed body:** Reuse the same nonce to re-sign a different body with a test secret. Demonstrate that both HMACs are valid yet the second claim is rejected; distinguish a signer bug signal from concluding an attacker.

**Exercise 4 — Retry/idempotency:** Simulate a client whose request was processed by the server, with the response lost. Design a retry using a new timestamp/nonce/signature and unchanged idempotency key, ensuring only one side effect occurs per transaction.

**Exercise 5 — Atomicity:** Replace `putIfAbsent` with `containsKey` followed by `put`. Run enough concurrency tests to expose the race and explain why a single test run finding no race does not prove safety.

**Exercise 6 — Redis TTL:** Given `PAST=300` and `FUTURE=60`, compute how long the nonce must be kept from the earliest possible claim. Repeat for a ±300-second policy. List margins that must be evaluated in a cluster.

**Exercise 7 — Failover:** Simulate Redis acknowledging a claim and failing over before replication. Clarify why `SET NX EX` on a primary does not by itself guarantee durable exactly-once behavior. Propose durable storage/idempotency layers for payments.

**Exercise 8 — Telemetry:** Design counters and structured events for `REPLAY_SAME_REQUEST`, `REPLAY_DIFFERENT_REQUEST`, and `STORE_UNAVAILABLE`. Ensure no shared secrets, full signatures, raw bodies, or high-cardinality metric labels are logged.

**Exercise 9 — Proxy:** When a gateway auto-retries a signed request, identify which hop can legitimately regenerate a valid nonce/signature and explain why the backend must reject re-sends of the same nonce despite the gateway's benign intent.

**Exercise 10 — Incident response:** Replay events spike after deploying a new SDK. List the order of checks across client retries, replay store, clock drift, key rotation, duplicate headers, and potential credential compromise without attributing an attack prematurely.

## 17. Self-check questions

1. Why does a matching HMAC-SHA256 not prove a request was never sent before?
2. What is the strongest replay signal when an atomic replay store is present?
3. Is a timestamp collision within the same second enough to conclude a replay?
4. Should duplicate nonces with different canonical fingerprints and valid MACs both be accepted?
5. Why must HMAC be verified before claiming the nonce?
6. What does a canonical-byte fingerprint help investigate? Does it replace the replay key?
7. Why is the same idempotency key with a different nonce usually a legitimate retry rather than an exact replay?
8. If a client alters the nonce while keeping the old signature, which step must reject first?
9. How does the replay key TTL relate to past/future timestamp windows?
10. Why does `GET` followed by `SET` easily cause a race condition?
11. Does Redis `SET NX EX` guarantee zero data loss after asynchronous failover?
12. How should a verifier handle a gateway retrying a verbatim signed request?
13. Why can duplicate nonces stem from an SDK/VM snapshot bug rather than necessarily an attacker?
14. Which fields should and should not appear in replay metrics/logs?
15. Why should key rotation not automatically alter the nonce uniqueness scope?
16. If a shared secret is compromised, will the replay detector block all new requests signed by the attacker?
17. When the replay store returns an indeterminate result, may the system execute business logic?
18. Do valid HMAC, timestamp, and nonce prove a client has authorization across all tenants?

**Remember:** *Replay signals* are observations of repeated signed requests or nonces, **not automatic proof of malicious intent**. The decisive signal in this lesson's profile is an **HMAC-protected nonce, valid timestamp, and an atomic replay claim reporting prior use**. Exact fingerprints help diagnose retransmissions, yet invalid HMAC, expired timestamps, identical bodies, or identical idempotency keys must be kept distinct. Verifiers must **fail closed** when the store is uncertain; proper retries generate new nonces/signatures, while authorization and business idempotency remain two independent control layers.
