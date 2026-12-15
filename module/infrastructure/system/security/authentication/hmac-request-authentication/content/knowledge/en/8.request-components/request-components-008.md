# Nonce in HMAC HTTP Request Authentication

> **Chapter:** Request components  
> **Topic:** Number used once (*nonce*) — the component identifying a single request submission to detect replay.  
> **Scope:** HTTP request authentication with a shared secret and a canonical request containing method, URI, headers, or body per the signing contract; timestamp/nonce checks, key rotation, proxy/gateway testing, and separating authentication from authorization.

## 1. Why Does an HMAC Request Need a Nonce?

Suppose an application calls a money-transfer API:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: billing-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Signature: <base64url-hmac-sha256>

{"transactionId":"tx-101","toAccount":"A-203","amount":100000}
```

The client computes an HMAC signature from the shared secret and the agreed HTTP components. The server rebuilds the same canonical request to verify the MAC. If an attacker alters the **signed** amount or path, the old MAC will no longer match.

Now consider an attacker who captures the **entire valid request**, including timestamp, nonce, and signature, and resends it verbatim. The signed data is unchanged, so the HMAC still passes. A server checking HMAC alone could execute the transaction a second time.

A **nonce** is a value generated for each signed request submission and recorded by the server when the request is valid. If the same nonce appears again within the acceptance scope, the server rejects the request before running business logic. The nonce must be **included in the HMAC-protected input**; otherwise an attacker could change the nonce while keeping the old MAC.

HMAC, timestamp, and nonce work together:

- **HMAC:** detects changes to the exact signed bytes and authenticates via the shared secret.
- **Signed timestamp:** bounds the time window in which the request can be accepted.
- **Signed nonce + replay store:** permits only one use within that time window.

A nonce is **not a password, authorization token, or signature**. A valid HMAC plus a fresh nonce must still pass permission checks for the specific resource and action.

## 2. Is a Nonce a "Number" or a String? Which Properties Matter?

The name *number used once* or *nonce* is literally translated as a **single-use number**, yet in HTTP it can be represented as a **character string** encoded from random bytes; it does not have to be an integer.

Example of a nonce generated from 16 random bytes and encoded in unpadded Base64URL:

```text
Bph1bgR7mMYnUnkY_UY6NA
```

| Property | Requirement | Rationale |
| --- | --- | --- |
| Fresh per request | Never reused within the protection scope | Prevents the same message from being accepted again |
| Unpredictable | Generated with a CSPRNG with sufficient entropy | Reduces chance of prediction and nonce pre-claiming |
| Well-defined format | Consistent alphabet, length, and encoding | Avoids multiple strings representing the same value or parser divergence |
| Size-bounded | Reject overly long values or out-of-contract characters | Prevents abuse of CPU/memory, logs, and storage |
| Protected by HMAC | Included in the canonical request | Prevents swapping the nonce while keeping the old signature |
| Stateful verification | Atomic "claim once" operation | Duplicates are detected only while the server retains usage markers |

**Recommended value for the example:** 16 bytes from `SecureRandom` = 128 bits of randomness; unpadded Base64URL encoding yields **22 characters**. This nonce may be sent publicly in an HTTP header because security relies primarily on HMAC and replay-store state; hiding the nonce is unnecessary for replay protection.

To estimate the collision probability of a random 128-bit nonce after `n` generations (while `n` is not huge), the approximate probability is:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{129}}.
\]

For example, at `n = 10^9` requests, the collision probability is approximately `1.47 \times 10^{-21}` with a proper random generator. Despite the tiny random risk, **the server must still check for duplicate nonces**; never treat low probability as a substitute for a replay store.

### 2.1 Nonce vs. timestamp, request ID, and idempotency key

| Component | Purpose | Reusable? |
| --- | --- | --- |
| Nonce | Identifies a single use of a **signed request** | Cannot be reused while inside the anti-replay window |
| Timestamp | Proves the request falls within the accepted time range | Multiple requests may share the same timestamp |
| Request/correlation ID | Correlates logs, traces, and debugging | Per observability contract; does not prevent replay on its own |
| Idempotency key | Identifies a **business operation** so retries do not create duplicate side effects | **Yes**: retries of the same operation normally keep the same key |
| HMAC tag | Authentication code for the signed bytes | Old tag still validates if the exact request is replayed |

For example, a client sends a payment request with `Idempotency-Key: transfer-101`. If the response is lost, the client can send a **newly signed request** with a fresh nonce/timestamp/signature while **keeping the idempotency key** so the business layer does not execute a second transfer. The idempotency key field should be signed or bound into the authenticated context; the server must also verify the key belongs to the right client, payload, and resource.

### 2.2 Timestamp alone is not enough

If the server allows ±300 seconds of timestamp skew, a signed request can be replayed multiple times within those 5 minutes. Timestamp blocks expired requests, yet has no memory of whether a request was already used. A nonce is effective only if **the server records and checks its usage**.

Conversely, using a nonce without a timestamp and keeping nonces only briefly allows replaying requests once the nonce record expires. Combining both bounds how long nonces must be retained.

## 3. Generating Nonces Safely in Java 17

Use `java.security.SecureRandom`; do not use `Random`, `Math.random()`, a simple counter, system time, or a hash of the timestamp as cryptographic randomness. A client **must generate a fresh nonce for every signed HTTP request**, including retries after timeouts when the system retries with a new signature.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceFactory {
    private static final int NONCE_BYTES = 16;
    private static final SecureRandom RNG = new SecureRandom();

    private NonceFactory() {}

    public static String newNonce() {
        byte[] randomBytes = new byte[NONCE_BYTES];
        RNG.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }

    public static void main(String[] args) {
        String nonce = newNonce();
        System.out.println(nonce);
        System.out.println(nonce.length()); // 22
    }
}
```

`SecureRandom` is the appropriate cryptographic random generator in JCA. A `SecureRandom` instance can be reused per Java's design; each `nextBytes` call still generates a fresh byte array. The example nonce in the HTTP snippet at the top is illustrative only; **never hardcode nonces in production requests**.

### 3.1 Nonce format per contract

Suppose the protocol accepts only unpadded Base64URL of exactly 16 bytes. The server must reject:

- Empty, too-short, or too-long nonces.
- Characters outside Base64URL (e.g., `+`, `/`, `=` if padding is disallowed).
- Multiple `X-Nonce` headers, merged headers, or values containing commas/CR/LF.
- Non-canonical encodings (decodes to valid bytes yet re-encodes differently).
- Nonces altered by a proxy or omitted from the signed input.

Example format-validation method:

```java
import java.util.Base64;

public final class NonceFormat {
    private NonceFormat() {}

    public static boolean valid(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }

        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 16
                    && Base64.getUrlEncoder()
                            .withoutPadding()
                            .encodeToString(bytes)
                            .equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }
}
```

Syntactic validation checks only **format and length**; it cannot prove a particular nonce came from a CSPRNG. That is the responsibility of the client and testing, while the server must still enforce uniqueness.

## 4. Where Must the Nonce Be Signed in an HTTP Request?

Example API using these headers:

```http
X-Client-Id: billing-service
X-Key-Id: billing-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Signature: <base64url-tag>
```

Server and client agree on a canonical request consisting of these exact UTF-8 lines, separated by LF (`0x0A`) bytes, **with no trailing newline**:

```text
request-hmac-v1
payments-api-prod
POST
/v1/transfers?mode=commit
application/json
billing-service
billing-2026-11
1795800000
Bph1bgR7mMYnUnkY_UY6NA
<sha256-hex-of-body-bytes>
```

Meaning:

- `request-hmac-v1` identifies the contract version; `payments-api-prod` is the signature's audience/target.
- `POST`, raw path + query, and `application/json` bind how the request is processed.
- Client ID and key ID must match a key authorized by the server; this is metadata **verified via HMAC**, not trusted merely by header presence.
- **Timestamp and nonce appear inside the HMAC-protected bytes.**
- The hash of raw body bytes is included in the signing string to detect body tampering.

Illustrative signature computation:

```text
bodyDigest = lowercase_hex(SHA256(raw_body_bytes))
signature  = BASE64URL_NO_PADDING(
    HMAC_SHA256(shared_secret, UTF8(canonical_request))
)
```

If an attacker changes the nonce while keeping the tag, the expected HMAC changes. Changing both nonce and tag requires knowing the shared secret to produce a valid tag (assuming sound HMAC-SHA256 and key management). If the nonce is unsigned, an attacker can swap the nonce to evade the replay store while keeping the MAC of everything else.

**Do not put the `X-Signature` header into the signed input itself**: that creates a circular dependency. This is an **illustrative signing contract**, not a universal mandate imposed on all systems. If Host, tenant, content encoding, or other headers affect processing decisions, include them in the signing scope or fix them reliably at the gateway.

### 4.1 Proxy/gateway transformations to test

- A proxy may rewrite the URI, change query encoding, or reorder/normalize headers; signer and verifier must agree on the representation at the trust boundary.
- The gateway must preserve `X-Nonce` and `X-Timestamp` within the contract scope; reject duplicate headers or ambiguous formats rather than picking one value.
- When translating HTTP/1.1 to HTTP/2, header names are normalized differently; rules for reading **values** and handling duplicate headers must remain consistent.
- `X-Forwarded-*` or `X-Original-URI` headers are trusted only when the gateway strips client-declared values and sets them over a trusted internal channel.
- Moving verification from the gateway to the backend can change canonical bytes or trust boundaries; test signing/verification across the real path.

A proxy must not generate a new nonce for an already-signed request unless there is an authorized re-signing protocol; modifying the nonce breaks the original HMAC.

## 5. How Does the Server Check the Nonce?

A replay store must perform an **atomic claim-once operation**; the result must distinguish *unused*, *already used*, and *unknown due to error*. This cannot rely on separate `SELECT`/`GET` followed by a write.

```mermaid
flowchart TD
    A["Receive request + nonce + timestamp + HMAC"] --> B{"Valid format / size?"}
    B -->|No| X["Reject"]
    B -->|Yes| K["Look up valid secret by client/key ID"]
    K --> H["Build canonical bytes and verify HMAC"]
    H --> M{"MAC matches?"}
    M -->|No| X
    M -->|Yes| T{"Timestamp within window?"}
    T -->|No| X
    T -->|Yes| N["Atomically claim nonce in shared replay store"]
    N --> U{"Result?"}
    U -->|"ALREADY_USED"| X
    U -->|"UNAVAILABLE / unknown"| X
    U -->|"CLAIMED"| P["Check authorization"]
    P --> BIZ["Execute business logic with idempotency"]
```

**Critical ordering:** never claim the nonce before verifying the HMAC; otherwise an attacker can flood bogus nonces to exhaust memory or "occupy" a client's nonces. Timestamp must be signed and checked. A valid HMAC alone must not allow business execution if claiming fails.

### 5.1 Three operational outcomes of the replay store

| Claim Status | Meaning | API Decision |
| --- | --- | --- |
| `CLAIMED` | Nonce did not exist and was atomically recorded | Allow request to proceed to **authorization** |
| `ALREADY_USED` | Nonce was already used within the verification scope | Reject replay, execute no business logic |
| `UNAVAILABLE` / `UNKNOWN` | Disconnect, timeout, write failure, failover, or indeterminate outcome | **Fail closed**: reject temporarily, execute no business logic |

A timeout can happen **after** the replay store recorded the nonce yet **before** the server received the acknowledgment. In that case the server cannot tell whether the claim succeeded; never let the request proceed on a guess. The client can retry per contract and rely on idempotency to avoid duplicating business effects.

### 5.2 Atomic claim with Redis

Redis example for a properly configured replay store:

```redis
SET hmac-replay:v1:payments-api-prod:billing-service:<nonce> "1" NX EX 660
```

Meaning:

- `NX`: writes the key only when **it does not yet exist**; two concurrent requests reaching the same primary cannot both claim the same key.
- `EX 660`: sets a 660-second TTL on the nonce marker.
- Result `OK` → `CLAIMED`; nil due to `NX` → `ALREADY_USED`; timeout/error → `UNAVAILABLE`.
- The key is namespaced by version, audience, and authenticated client; omit key ID if nonces should not be reusable when a client switches keys during rotation.

The example above illustrates atomicity where Redis processes the command. **It does not automatically guarantee nonce persistence across crashes/failovers**: asynchronous replication can lose a recently ACKed claim. For high-value operations, evaluate storage durability and consistency; a unique constraint in a durable database or stronger transaction/idempotency guarantees may be needed.

Do not let multiple API instances keep separate per-instance `HashSet` caches; if the first request hits instance A and the replay hits instance B, B will not know the nonce was used. Share a state store with guarantees suited to the audience/region scope.

### 5.3 TTL must cover the entire period the signature remains valid

Suppose the server accepts timestamps satisfying:

```text
abs(nowEpochSeconds - signedTimestamp) <= 300
```

If a client signs a timestamp **300 seconds in the future**, the request can be accepted right now and remain valid up to **600 seconds later**. Therefore, evicting the nonce marker after exactly 300 seconds from first claim would allow the old request to be accepted again.

In this example, TTL from first claim should **cover at least 600 seconds**, plus an appropriate buffer for inter-node clock skew and operational variance; e.g., **660 seconds** once the buffer is verified. TTL can also be calculated from the signed timestamp's expiration, provided clock skew, rounding, and multi-instance behavior are handled correctly.

If an endpoint accepts only past timestamps (no future allowance), the minimum TTL formula differs. **Do not blindly copy `660 seconds`**: derive it from the actual acceptance window and prove the nonce marker cannot expire prematurely.

### 5.4 How should key state be scoped?

Illustrative namespace:

```text
hmac-replay:{profileVersion}:{audience}:{clientId}:{nonceDigest}
```

`nonceDigest` can be SHA-256 of the nonce string when avoiding storing raw nonces in keys; if hashed, fix encoding and apply identically on all instances. To prevent cross-environment replay, sign the audience in the canonical request and separate keys/contexts per environment. If multiple regions serve the same audience and key, uniqueness must hold **across that entire scope**.

A nonce from client A need not collide with the same nonce bytes from client B when the two clients use independent secrets and per-client namespaces. Conversely, including `keyId` in the namespace would allow the same client to reuse a nonce after switching to another key; decide intentionally whether that aligns with your anti-replay contract.

## 6. Java 17 Example: Signing Nonces and Rejecting Replay

The example uses a fixed contract to focus on nonces. It generates a test secret, signs a request with timestamp/nonce, verifies the tag, and calls a `NonceStore` interface. `DemoNonceStore` simulates storage **within a single JVM without TTL** merely to show a replayed request getting blocked; production must replace it with an atomic, cross-instance shared store with proper TTL and durability.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NonceHmacDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 16;
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    private NonceHmacDemo() {}

    interface NonceStore {
        // Must be atomic; unknown outcome -> exception.
        boolean claimOnce(String namespace, long ttlSeconds)
                throws StoreUnavailableException;
    }

    static final class StoreUnavailableException extends Exception {
        StoreUnavailableException(String message) {
            super(message);
        }
    }

    // DEMO ONLY: shared within one JVM, no TTL/failover.
    static final class DemoNonceStore implements NonceStore {
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        public boolean claimOnce(String key, long ttlSeconds) {
            return used.add(key);
        }
    }

    static String newNonce() {
        byte[] value = new byte[NONCE_BYTES];
        RNG.nextBytes(value);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value);
    }

    static boolean validNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }

        try {
            byte[] decoded = Base64.getUrlDecoder().decode(value);
            return decoded.length == NONCE_BYTES
                    && Base64.getUrlEncoder()
                            .withoutPadding()
                            .encodeToString(decoded).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static byte[] canonicalBytes(
            String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {

        if (timestamp == null || nonce == null || body == null) {
            throw new IllegalArgumentException("Missing field");
        }

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        String canonical = String.join("\n",
                "request-hmac-v1",
                "payments-api-prod",
                "POST",
                "/v1/transfers?mode=commit",
                "application/json",
                "billing-service",
                "billing-2026-11",
                timestamp,
                nonce,
                digest);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(input);
    }

    static String sign(
            byte[] secret, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(
                        hmac(secret, canonicalBytes(timestamp, nonce, body)));
    }

    static boolean verifyAndClaim(
            byte[] secret,
            String timestamp,
            String nonce,
            byte[] body,
            String signature,
            Clock clock,
            NonceStore store) throws GeneralSecurityException {

        if (!validNonce(nonce) || timestamp == null
                || !timestamp.matches("[0-9]{10,12}")
                || body == null || signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        long signedAt;
        try {
            signedAt = Long.parseLong(timestamp);
        } catch (NumberFormatException invalidTime) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (signedAt < now - WINDOW_SECONDS
                || signedAt > now + WINDOW_SECONDS) {
            return false;
        }

        byte[] receivedTag;
        try {
            receivedTag = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidSignature) {
            return false;
        }

        if (receivedTag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(receivedTag).equals(signature)) {
            return false;
        }

        byte[] expected = hmac(
                secret, canonicalBytes(timestamp, nonce, body));
        if (!MessageDigest.isEqual(expected, receivedTag)) {
            return false;
        }

        // Claim only here, after timestamp and MAC are valid.
        // Do not continue business logic on store error/timeout.
        String namespace =
                "hmac-replay:v1:payments-api-prod:billing-service:" + nonce;
        try {
            return store.claimOnce(namespace, NONCE_TTL_SECONDS);
        } catch (StoreUnavailableException unavailable) {
            return false; // Fail closed.
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        RNG.nextBytes(secret);

        byte[] body =
                "{\"transactionId\":\"tx-101\",\"amount\":100000}"
                        .getBytes(StandardCharsets.UTF_8);
        String timestamp =
                Long.toString(Clock.systemUTC().instant().getEpochSecond());
        String nonce = newNonce();
        String signature = sign(secret, timestamp, nonce, body);

        NonceStore store = new DemoNonceStore();
        Clock clock = Clock.systemUTC();

        System.out.println("First request: "
                + verifyAndClaim(secret, timestamp, nonce, body,
                        signature, clock, store));

        System.out.println("Exact replay: "
                + verifyAndClaim(secret, timestamp, nonce, body,
                        signature, clock, store));

        String forgedNonce = newNonce();
        System.out.println("Changed nonce, old signature: "
                + verifyAndClaim(secret, timestamp, forgedNonce, body,
                        signature, clock, store));
    }
}
```

Save as `NonceHmacDemo.java`, compile with JDK 17, and run:

```bash
javac NonceHmacDemo.java
java NonceHmacDemo
```

When there are no environment errors, expected output:

```text
First request: true
Exact replay: false
Changed nonce, old signature: false
```

Explanation: the first request has a valid HMAC and a fresh nonce, so it is claimed. The repeated request has the same HMAC, yet its nonce is already used and blocked. Changing the nonce while **keeping the old signature** causes the MAC to mismatch because the nonce is a signed field.

**Boundaries of the demo:** There is no HTTP adapter reading actual headers, key resolver, active client/key ID check, Redis replay store, TTL, business transaction, or authorization. Method/path/content type/audience are hardcoded in the example; real APIs must read them from HTTP and canonicalize per contract. Never use `DemoNonceStore` for replay protection in multi-instance services or across restarts.

### 6.1 Mapping store outcomes in production

Rather than a method returning only a boolean, a real adapter should report distinct outcomes clearly:

```java
enum ClaimResult {
    CLAIMED, ALREADY_USED
}

interface DurableReplayStore {
    ClaimResult claim(String key, long ttlSeconds)
            throws StoreUnavailableException;
}
```

With Redis, `SET key 1 NX EX 660` returning `OK` means the claim succeeded; nil means the nonce already exists; connection failures, failovers, or timeouts must throw an exception / yield an unknown state and **must never** be turned into `CLAIMED`. Use appropriate HTTP status codes such as `401`/`409` for replay per API policy and `503` for store outages; avoid exposing internal structure to callers.

## 7. Failures and Attacks Involving Nonces

| Case | Cause | Consequence | Defense |
| --- | --- | --- | --- |
| Unsigned nonce | Signed only body/URI | Attacker swaps nonce to evade replay checks | Include nonce in canonical bytes |
| Fixed or predictable nonce | Weak counter/time/RNG | Collisions, risk of guessing/pre-claiming nonces | CSPRNG, sufficient entropy |
| Timestamp only | No usage markers stored | Multiple replays within window | Timestamp + nonce store |
| `GET` then `SET` | Non-atomic claim | Two concurrent requests both accepted | Atomic insert-if-absent |
| Per-instance local store | No shared state | Replay to another instance | Shared store scoped by audience |
| Store timeout bypassed | Error handling "fails open" | Replays accepted | Fail closed |
| Redis eviction/failover loses keys | Nonce marker vanishes early | Old requests become acceptable again | Proper capacity, durability/consistency |
| TTL shorter than window | Expires before timestamp | Replay after key deletion | Prove TTL covers entire window |
| Key rotation changes nonce namespace | Old markers no longer checked | Nonce reused across client's two keys | Namespace by client/audience, verify policy |
| Duplicate/ambiguous header encoding | Gateway and backend parse differently | One value verified, another processed | Reject ambiguous structures |
| Attacker holds secret | Can validly sign fresh nonces | Forges new requests | Revoke key, rotate, least privilege |
| Client retries with fresh nonce | All requests are valid | Business side effect executed twice | Idempotency key/transaction ID and business safeguards |

### 7.1 Nonce poisoning and denial of service

If the server **writes the nonce before verifying the HMAC**, an attacker can pre-claim predictable nonces or flood invalid requests to fill the store. Checking syntax, payload limits, key, timestamp, and HMAC **before** recording the nonce prevents invalid requests from consuming replay-store capacity.

Even so, a client with a valid secret can issue many fresh nonces to pressure the store. Apply rate limits, quotas, timeouts, capacity monitoring, eviction alerts, and resource pool isolation. Never resolve overload by turning off nonce verification.

### 7.2 Multi-region and failover

If an active-active system runs across two regions with separate stores using asynchronous replication, two copies of the same nonce can be accepted simultaneously in both regions before replication completes. You cannot deduce **global uniqueness** solely from `SET NX` on two independent primaries.

For sensitive operations, pick an authoritative source with appropriate consistency, route consistently per client/audience, or enforce explicit regional binding in the signing contract and authorization. When a primary fails over to a replica missing recent records, assess the risk of losing ACKed nonces. Both the replay store and data-layer transaction/idempotency must meet acceptable risk levels.

### 7.3 Nonce "consumed" when business logic fails

If HMAC and nonce pass, yet authorization denies or the service errors after claiming, the nonce normally remains **marked as used**. Never delete the nonce to "allow retries," because the old request could be replayed. A client retrying an operation must generate a new nonce and retain an appropriate idempotency key, or query operation status before retrying.

## 8. Comprehensive Testing

To verify nonces, run both unit tests and integration tests through the API gateway. A test that merely compares HMAC tags does not prove replay protection.

| Test Case | How to Construct | Required Outcome |
| --- | --- | --- |
| First valid request | Timestamp in window, fresh nonce, valid MAC | Claim succeeds; proceeds to authorization |
| Exact request replay | Resend verbatim | HMAC still matches, yet nonce is rejected |
| Change nonce, keep signature | Modify only `X-Nonce` | Invalid HMAC |
| New nonce, re-signed | Generate fresh nonce and HMAC | May pass authn; business layer still checks idempotency |
| Malformed nonce encoding | Contains `=`, `+`, `/`, or wrong length | Rejected prior to claim |
| Duplicate nonce header | Send two `X-Nonce` headers | Rejected as ambiguous |
| Invalid MAC | Altered body or query, old tag | Rejected, **does not record** nonce |
| Expired timestamp | Old signature outside window | Rejected even with unseen nonce |
| Future timestamp | Exceeds clock-skew threshold | Rejected |
| Two concurrent requests | Same nonce hitting two instances | At most **one** claim succeeds |
| Redis timeout | Disconnect during claim | Fails closed; no business logic executed |
| Timeout after write | ACK lost before reaching client | Do not assume claim succeeded; retry via idempotency |
| TTL/eviction | Nonce evicted prematurely | Test exposes replay risk |
| Failover | After an ACKed claim | Evaluate and test preserving nonce markers |
| Multi-region | Same nonce sent to two regions | Uniqueness within audience scope per design |
| Key rotation | Same client, old nonce, new key | Old nonce cannot be reused within window if disallowed by policy |
| Unauthorized | Valid HMAC/nonce, client lacks permission | Authorization denies, no business execution |
| Gateway rewrite | Alters raw target/headers/encoding | Verifies consistently or rejects; nonce not silently modified |

### 8.1 Practice exercises

**Exercise 1 — Generate nonces:** Use `SecureRandom` to generate 10,000 Base64URL nonces from 16 bytes and verify each has exactly 22 characters. Explain why observing zero collisions among 10,000 samples does not prove an RNG is cryptographically secure.

**Exercise 2 — Is the nonce signed?** Sign a request with nonce A, keep the signature, and change the nonce to B. Predict the HMAC result and explain why **having a store without signing the nonce** can still be bypassed.

**Exercise 3 — Concurrency:** Write a fake store using `ConcurrentHashMap.putIfAbsent` to simulate two concurrent requests with the same nonce; contrast with `containsKey` followed by `put` and observe the race. This fake store is for unit tests only and does not replace a shared production store.

**Exercise 4 — TTL:** With a ±300-second timestamp window and a request carrying a timestamp 300 seconds in the future, find the latest instant the request can remain valid. Why is `EX 300` insufficient? When is a 660-second TTL appropriate?

**Exercise 5 — Retries:** Assign a stable transaction ID/idempotency key to a payment command. After losing the response, create a fresh nonce/timestamp/signature and resend. Design how the backend returns the prior result or refuses creating a second transaction.

**Exercise 6 — Gateway:** Send HTTP/1.1 and HTTP/2 requests through a proxy, testing duplicate nonce headers, path rewrites, and query encoding. Describe the trust boundary and value-reading rules both gateway and verifier must share.

## 9. Self-Check Questions

1. Why is a valid HMAC insufficient to detect a request replayed verbatim?
2. Must a nonce be an integer? Why can a Base64URL string be used?
3. What is wrong with generating nonces using `Math.random()` or using the timestamp as the nonce?
4. Why must the nonce be in the HMAC-protected canonical request?
5. How do timestamp and nonce solve two different problems?
6. With a ±300-second timestamp window, why can a nonce TTL of exactly 300 seconds be insufficient?
7. Why does `GET` followed by `SET` fail to create a safe claim under concurrent requests?
8. If the replay store times out after writing but before returning an ACK, should the server let the request run?
9. Does a nonce replace an idempotency key in payment workflows?
10. During key rotation or multi-region deployment, what guarantees must the nonce namespace and state maintain?
11. Is a client with valid HMAC, valid timestamp, and fresh nonce allowed to access every resource?

**Takeaway:** A nonce is the component that **identifies a single use of a signed request**. It must be generated via a CSPRNG, follow a consistent format, be bound into the HMAC, and be atomically claimed in a durable replay store with sufficient TTL shared across the right scope. When the replay store cannot confirm status, the system must fail closed; after anti-replay, authorization and business idempotency must still be enforced.
