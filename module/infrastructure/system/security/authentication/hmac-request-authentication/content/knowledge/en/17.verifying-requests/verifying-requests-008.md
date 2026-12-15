# Checking the Nonce

## 1. Why Does Verifying an HMAC Signature Still Require Checking a Nonce?

An HTTP request signed with HMAC proves—assuming the secret is protected and the protocol is properly implemented—that the signing party held the valid secret and **the bytes covered by the signing contract** were not altered. However, if an attacker **copies the signed request verbatim**, the HMAC still verifies: the attacker needs no secret to resend the exact same message and tag.

Example payment transaction:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The fields above are **test data only**. The fixed timestamp, all-`A` nonce, and signature placeholder are not for production use.

If a client signs a request once and the server receives it twice, the second delivery can carry the **exact same valid HMAC**. Checking the timestamp only bounds the acceptance interval; it **cannot distinguish the first delivery from a replay inside that window**.

A **nonce** (*number used once*) solves "have we seen this request already?": the sender supplies a fresh value on every signing attempt, includes it in the canonical request, and the verifier **atomically records accepted values**. Once recorded, a nonce is spent; subsequent requests repeating that nonce within the control scope are rejected.

The lesson **"Checking the Nonce"** belongs to the **Verifying Requests** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module targets designing HTTP request authentication using HMAC with a shared secret and a canonical request covering method, URI, headers, or body per contract; learners practice signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

After this lesson, you will be able to:

- Explain why the nonce must **be signed** and checked **after HMAC verification succeeds**.
- Design nonce formatting, generation, and validation in Java 17.
- Use **atomic insert-if-absent** with an appropriate TTL on a shared replay store.
- Handle retries, concurrency, multiple nodes, key rotation, proxies/gateways, and nonce store outages.
- Build test vectors, concurrency tests, security regressions, and distinguish anti-replay from authorization/idempotency.

## 2. Distinguishing Nonce, Timestamp, HMAC, and Idempotency Key

| Mechanism | Purpose | What Can It Not Solve? |
| --- | --- | --- |
| **HMAC** | Authenticates holder of secret; verifies integrity of **signed** data | Does not remember whether the request was already received |
| **Timestamp** | Bounds the time window during which a signature is accepted | Does not block requests replayed inside the valid window |
| **Nonce** | Identifies a single transmission; detects reuse via stateful server tracking | Does not guarantee a business operation runs only once |
| **Idempotency key** | Groups valid attempts into the **same business intent** | Does not replace HMAC or authentication |
| **Authorization** | Checks which actions a principal may perform on which resources | Does not replace signatures or replay protection |

Consider three requests:

```text
First submission:
  Timestamp = T1
  Nonce     = N1
  Signature = HMAC(secret, canonical(T1, N1, ...))
  Idempotency-Key = PAYMENT-O42

Attacker replay:
  Timestamp = T1
  Nonce     = N1
  Signature = exact same old signature
  Idempotency-Key = PAYMENT-O42

Legitimate client retry:
  Timestamp = T2
  Nonce     = N2
  Signature = HMAC(secret, canonical(T2, N2, ...))
  Idempotency-Key = PAYMENT-O42
```

The **replay** would pass timestamp and HMAC, yet nonce `N1` already exists in the replay store and is blocked. The **legitimate retry** uses a fresh nonce `N2`; after passing anti-replay, the business layer uses idempotency key `PAYMENT-O42` to avoid creating a duplicate payment.

One point requiring careful design: **a reserved nonce is never "refunded" when business logic fails**. Retries must carry a fresh nonce and signature. Resending the old attempt may be rejected by anti-replay even if business logic never ran, because the server cannot safely infer from an old request that re-executing it is benign.

## 3. What Properties Must a Nonce Have?

A nonce in a server-to-server HMAC system should be:

1. **Fresh per signing attempt:** never intentionally reused across endpoints or distinct requests from the same client.
2. **Negligible collision probability:** sufficiently large value space and cryptographic randomness source.
3. **Exact format:** client and server agree on encoding, length, and casing.
4. **Bound to HMAC:** the nonce is signed data; altering a nonce on an old request must invalidate the signature.
5. **Clear anti-replay scope:** typically scoped by **authenticated principal/client**, not merely by key ID.
6. **Consistent shared state store:** multiple nodes receiving the same nonce concurrently must never all accept it.
7. **Sufficient retention duration:** the nonce must not vanish while its corresponding timestamp could still be accepted.

Nonces **do not need to be secret**: they travel in request headers and are observable. Unpredictability and collision resistance remain beneficial, yet **the real proof of authenticity is the HMAC**; never treat a random nonce as proof of secret possession.

### 3.1. How Many Bits Should Be Used?

In the illustrative contract, the sender generates **16 bytes from a CSPRNG**—i.e., **128 random bits**—and encodes them using **unpadded Base64URL**:

```text
16 random bytes
        |
        v
Base64URL without padding
        |
        v
22 ASCII characters
```

A 128-bit space keeps accidental collision probability negligible for practical API volumes. Under the *birthday bound*, collision probability grows with the square of generated nonces, so evaluate actual load for ultra-high-scale systems. **Never substitute "128 bits rarely collide" for an atomic replay store**: an attacker can **intentionally replay the exact same nonce verbatim**.

Never generate nonces solely from `System.currentTimeMillis()`, an easily reset local counter, `Math.random()`, or a fixed string. Timestamp and nonce are **two independent fields**.

### 3.2. Avoid Ad-Hoc Multi-Part Concatenation

A design like `nonce = timestamp + ":" + clientId` can collide when two requests are signed within the same timestamp unit, exposes generation patterns, and fails under concurrency. A persistent counter combined with randomness can work in a custom protocol, provided **uniqueness scope** is explicitly designed and tested. In Java examples, 16 `SecureRandom` bytes is simple and easy to integrate.

## 4. Defining the Canonical Nonce Format

The **HMAC-SHA256-V1** contract in this lesson selects:

| Property | Rule |
| --- | --- |
| Raw nonce | Exactly **16 bytes** generated by a CSPRNG |
| Header | `X-Nonce`, exactly **one** value |
| Encoding | Base64URL, **no padding** |
| Length | Exactly **22 ASCII characters** |
| Alphabet | `A-Z a-z 0-9 - _` |
| `=` characters | **None** |
| Newline/tab/space | Disallowed |
| Canonical form | Decoding to 16 bytes and re-encoding unpadded URL must **match identically** |
| Signature binding | Line `x-nonce:<nonce>` sits inside the canonical request |
| Replay scope | Scoped by **authenticated principal**, not arbitrary unverified headers |

Example nonce of **16 zero bytes**:

```text
Raw bytes (hex):
00000000000000000000000000000000

Base64URL no-padding:
AAAAAAAAAAAAAAAAAAAAAA
```

This is an **encoding test vector only**, **not a good production nonce**. Never use an all-`A` string to sign real requests.

### 4.1. Why Check Canonical Encoding?

Some Base64 decoders accept non-canonical strings—for instance, values with non-canonical *pad bits* or missing/extra padding under permissive modes. Two distinct strings could decode to identical bytes, while one layer keys the nonce store by text and another by bytes.

To prevent mismatches:

1. Check **exact 22-character length** and Base64URL alphabet.
2. Decode to raw bytes; require **exact 16 bytes**.
3. Re-encode using `Base64.getUrlEncoder().withoutPadding()`.
4. Compare the re-encoded string against the input string.
5. Reject non-canonical input **before HMAC and replay store**.

Never "fix" a nonce string using `trim`, `replace`, appending `=`, or switching to Basic Base64 when the protocol chose unpadded Base64URL.

### 4.2. Duplicate Headers Are an Input Error

Example:

```http
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
x-nonce: BBBBBBBBBBBBBBBBBBBBBB
```

Both headers share the same HTTP field name under **case-insensitivity**. If a gateway takes the first value, the verifier takes the last, or a library merges them, layers will disagree on which request is being verified.

The sample contract requires **exactly one nonce header**. The application must reject duplicates at a boundary where raw occurrences remain visible; if the HTTP framework merges headers before the app reads them, configure the gateway/HTTP server to block duplicates at ingress.

## 5. Nonce Must Appear in the Signed Canonical Request

A dangerous design flaw is checking a nonce header **without including the nonce in the HMAC input**.

Suppose a request is signed with:

```text
HMAC(secret, method || path || timestamp || bodyHash)
```

An attacker copies an old request and simply swaps `X-Nonce` to another value. Since the signature **does not depend on the nonce**, the HMAC still matches and the replay store treats it as an unseen request.

Better:

```text
canonical = version
          + method
          + public path
          + raw query
          + signed headers including x-nonce
          + body hash

signature = HMAC-SHA-256(secret, UTF8(canonical))
```

**The nonce must be signed by the sender, and the server uses that exact received nonce to build the canonical request.** Never let the server generate a different nonce during verification. Never embed the nonce in `X-Signature` with an ad-hoc format lacking an explicit parsing specification.

### 5.1. HMAC Test Vector with Nonce

For self-verification, examine a fixed sample request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <signature-from-vector>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The body is **exactly 51 UTF-8 bytes**, with no trailing LF. `SHA-256(bodyBytes)` in lowercase hex:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Canonical request consisting of **10 lines**, joined by **LF**, **no trailing LF**:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

**Test-only** secret, 32 ASCII bytes:

```text
0123456789abcdef0123456789abcdef
```

Full **32-byte** HMAC-SHA-256, standard padded Base64:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

**Important note:** this test vector has a fixed nonce/timestamp and a public secret, so **never use it as a live request**. It is meant for checking canonical bytes, HMAC, and encoding. To test anti-replay, pin the **server clock with `Clock.fixed(...)`** and use an atomic mock replay store in tests.

### 5.2. What If Only the Nonce Changes?

Keep method, path, query, timestamp, body, and secret unchanged while changing `x-nonce`:

```text
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
          |
          v
x-nonce:AAAAAAAAAAAAAAAAAAAAAQ
```

The canonical request **differs byte-for-byte**. A request with a new nonce requires computing a **new HMAC**. Merely altering the nonce header while reusing the old `X-Signature` will fail at HMAC verification **before ever reaching the replay store**.

## 6. Verification Order: HMAC Before Recording the Nonce

Never check replay by "read nonce, store nonce, then check signature". That lets an attacker without the secret send forged inputs and **occupy a client's nonces**, causing legitimate requests to fail.

Recommended flow:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Size limits, validate headers and nonce format]
    B --> C[Check timestamp within window]
    C --> D[Look up candidate secret by clientId/keyId]
    D --> E[Build canonical request from actual received data]
    E --> F[Compute HMAC and check raw tag]
    F --> G{HMAC valid?}
    G -- No --> X[Reject]
    G -- Yes --> H[Obtain authenticated principal]
    H --> I[Atomic insert-if-absent nonce into replay store]
    I --> J{Reserve succeeded?}
    J -- No --> Y[Reject replay or store error]
    J -- Yes --> K[Authorization on resource]
    K --> L[Idempotency and business execution]
```

Some **format** and **timestamp** checks can precede HMAC to shed load, yet **never treat client ID/key ID as a trusted principal or record the nonce before the HMAC matches**. The ingress layer must block ambiguous inputs like multiple `X-Nonce` or two `X-Timestamp` headers.

**An accepted nonce** means the server verified HMAC and atomically reserved the nonce—it **does not mean** the business transaction succeeded. For payments, retries and idempotency must handle that distinction.

### 6.1. Should Authorization Run Before Reserving the Nonce?

For a valid-HMAC request, a system might evaluate certain **pure policy checks** before reserving to avoid storing nonces for unauthorized requests. However, **consistent ordering** is essential, and zero side effects may occur prior to anti-replay. In the illustrative contract, we choose:

```text
Valid HMAC -> atomic nonce reserve -> authorization -> business logic
```

The advantage is that the exact same signed request cannot be retried repeatedly just because authorization rules change. The trade-off is that the nonce is also spent when authorization fails. This is a **policy choice**, not an HTTP protocol mandate requiring every system to use the same order.

## 7. How Must the Replay Store and Anti-Duplicate Key Be Designed?

A replay store is a **stateful** mechanism tracking spent nonces. An in-memory `Set` inside **one** API instance is unsuitable when multiple machines process requests concurrently.

Example with two instances:

```text
Request R with valid HMAC, nonce N

                    +--> API instance A --> Replay store
Client/attacker ----|
                    +--> API instance B --> Replay store

Requirement: at most ONE instance may reserve N.
```

The API requires an atomic **check + write** (*atomic insert-if-absent*). Two separate steps:

```text
if (!exists(key)) {
    put(key);
    accept();
}
```

are **unsafe** under concurrency: two threads or two nodes can both read "not found" and both accept.

### 7.1. Defining the Replay Key

Under a **nonce unique per authenticated client** policy:

```text
replayKey = "hmac-replay:v1:"
          + authenticatedPrincipalId
          + ":"
          + nonce
```

Key points:

- `authenticatedPrincipalId` must come from the **key resolver after valid HMAC**, never merely trusting a self-declared `X-Client-Id`.
- Separate components cleanly, normalize IDs, and enforce length limits to prevent **key collisions** from ambiguous concatenation.
- If a principal ID can contain delimiter characters, encode/hash the ID before embedding it in store keys.
- **Do not include key ID** in the replay key if policy requires nonce uniqueness across all secret versions of the same client. During rotation, a client switching from `key-old` to `key-new` must still have old nonces caught.
- Parts of the key may be hashed before storage to reduce sensitive data in stores/logs, provided the mapping remains deterministic.

**System-wide global nonces are not always desirable.** Two independent clients might rarely generate colliding nonces; scoping by principal lets them operate without interfering with each other.

### 7.2. What Primitive Can Redis Provide?

An atomic pattern when using Redis is:

```redis
SET hmac-replay:v1:client-42:AAAAAAAAAAAAAAAAAAAAAA 1 NX EX 420
```

Explanation:

- `NX`: write only if the key **does not exist**.
- `EX 420`: auto-expire after **420 seconds**; this is an example that must match your timestamp policy.
- Write succeeds: first reservation of the nonce.
- Write fails because key exists: request reused a nonce and is rejected.

**Operational warning:** an atomic Redis command on one primary **does not automatically prevent replay record loss across all replication/failover events**. Multi-region deployments, asynchronous replicas, or backup/restores can lose recently written nonces. For sensitive APIs, evaluate consistency, durability, failover strategy, partition tolerance, and replay store SLAs.

If the replay store times out or is unavailable, never automatically fall back to **"let it pass because HMAC succeeded"**. Sensitive operations generally require **failing closed**, returning an error retryable with a **freshly signed** request.

## 8. Nonce TTL Must Span the Entire Timestamp Window

If a nonce entry disappears while its timestamp is still accepted, an old request copy can be replayed.

Suppose the time policy is:

\[
\text{serverNow} - 300 \le \text{signedTimestamp} \le \text{serverNow} + 60
\]

Meaning a request can be up to **300 seconds** old, or up to **60 seconds** in the future. Consider a request whose timestamp is **exactly 60 seconds in the future** when first accepted:

```text
At reservation time:
  serverNow       = 1000
  signedTimestamp = 1060
  maxFutureSkew   = 60
  maxPastAge      = 300

The same timestamp remains acceptable until:
  serverNow = signedTimestamp + 300 = 1360

Remaining duration:
  1360 - 1000 = 360 seconds
```

If TTL were only **300 seconds from reservation time**, the nonce would expire at `now=1300` while the timestamp stays valid until `1360`. Replaying after nonce eviction would then succeed.

A sound design:

```text
replayDeadline = signedTimestamp + maxPastAgeSeconds
remaining      = replayDeadline - serverNow
ttl            = max(1, remaining + consistencyAndClockMarginSeconds)
```

In a simple setup, a fixed TTL of **420 seconds** = 300 past + 60 future + 60 margin can be chosen. However, **60 seconds of margin is purely an operational assumption**, not an automatic safety guarantee for clusters with larger clock offsets, time jumps, or unmeasured latencies.

### 8.1. Why Not Use `timestamp + window` While Ignoring Cross-Node Skew?

One node's clock may run **fast** while another runs **slow**. The first request hits the fast node and is accepted, while a replay hits the slow node where the timestamp remains valid longer. The shared replay store must retain the nonce until **no valid node** will still accept that timestamp.

Define a realistic **clock-skew bound**, monitor NTP/clock sync, and size margins accordingly. Choosing a fixed TTL cannot magically fix a system with unbounded clock drift.

### 8.2. Never Derive TTL from Nonce Length

A 128-bit nonce describes only **value-space size**. It has no bearing on how many seconds a request remains valid. Nonce TTL must be derived from **timestamp acceptance policy and clock/cluster assumptions**, not from a 16-byte or 22-character nonce length.

## 9. Java 17: Generating and Validating Canonical Base64URL Nonces

The following utility has two clear responsibilities: **generating fresh nonces** from `SecureRandom` and **validating canonical syntax/encoding** of incoming nonces.

```java
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Pattern;

public final class NonceCodecV1 {
    private static final int RAW_BYTES = 16;
    private static final int TEXT_CHARS = 22;
    private static final Pattern ALPHABET =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final SecureRandom RANDOM = new SecureRandom();

    private NonceCodecV1() {}

    public static String fresh() {
        byte[] raw = new byte[RAW_BYTES];
        RANDOM.nextBytes(raw);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
    }

    public static boolean isCanonical(String nonce) {
        if (nonce == null
                || nonce.length() != TEXT_CHARS
                || !ALPHABET.matcher(nonce).matches()) {
            return false;
        }

        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        if (raw.length != RAW_BYTES) {
            return false;
        }

        // Detect Base64URL strings with non-canonical pad bits.
        String canonical = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
        return canonical.equals(nonce);
    }
}
```

Sender example:

```java
String nonce = NonceCodecV1.fresh();
String timestamp = Long.toString(
        java.time.Instant.now().getEpochSecond());

// Include both in canonical request BEFORE computing HMAC.
```

**Notes:**

- `SecureRandom` is shared as a cryptographic random generator; in real applications pay attention to CSPRNG configuration and platform seeding.
- Never call `fresh()` each time you **rebuild** the canonical request during one signing attempt. Generate the nonce **once**, hold it in the request object, and send the exact signed value.
- `isCanonical` checks **format** only, not uniqueness or whether the nonce was already spent.
- The `AAAAAAAAAAAAAAAAAAAAAA` nonce (16 zero bytes) is **valid encoding** yet a **test value unsuitable for production**. A server cannot prove client entropy from observing a single nonce string.
- A server cannot rely on `isCanonical` to authenticate a client. HMAC must be verified independently.

## 10. Java 17: Verifier Checking HMAC Before Reserving the Nonce

The example below focuses on **where nonce checking sits in the pipeline**. To keep the code clear, the `HMAC-SHA256-V1` contract assumes a **fixed endpoint** `POST /v1/payments?merchantId=m-42`, Content-Type `application/json`, and the signed headers from Section 5. Multi-route deployments require **generalized contract canonicalization** and HTTP parser controls.

### 10.1. Request Model and Two Infrastructure Interfaces

```java
import java.util.Objects;

public final class ReplayContractsV1 {
    private ReplayContractsV1() {}

    public record SignedParts(
            String method,
            String publicPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestampSeconds,
            String nonce,
            byte[] bodyBytes) {

        public SignedParts {
            Objects.requireNonNull(bodyBytes, "bodyBytes");
            bodyBytes = bodyBytes.clone();
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    // Key is returned only if currently valid for the right client.
    public record ActiveKey(String principalId, byte[] secret) {
        public ActiveKey {
            Objects.requireNonNull(principalId, "principalId");
            Objects.requireNonNull(secret, "secret");
            if (secret.length == 0) {
                throw new IllegalArgumentException("Empty secret");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    @FunctionalInterface
    public interface KeyResolver {
        ActiveKey resolveActive(String clientId, String keyId);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // TRUE when key was absent and atomically inserted.
        // Store errors must throw exception / reject, never return TRUE.
        boolean reserveOnce(
                String authenticatedPrincipalId,
                String nonce,
                long ttlSeconds);
    }
}
```

**These are application abstractions**, not pre-built Redis bindings. `KeyResolver` must ensure `principalId` genuinely maps to the client and an active secret; never derive principal solely from an unverified `X-Client-Id`. `ReplayStore` must perform atomic insert-if-absent in shared storage.

### 10.2. Verification and Nonce Recording Logic

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacReplayVerifierV1 {
    private static final long MAX_PAST_SECONDS = 300;
    private static final long MAX_FUTURE_SECONDS = 60;
    private static final long REPLAY_TTL_SECONDS = 420;

    private HmacReplayVerifierV1() {}

    public static boolean verify(
            ReplayContractsV1.SignedParts r,
            String signatureHeader,
            Clock clock,
            ReplayContractsV1.KeyResolver keys,
            ReplayContractsV1.ReplayStore replay)
            throws GeneralSecurityException {

        Objects.requireNonNull(r, "request");
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(keys, "keys");
        Objects.requireNonNull(replay, "replay");

        // HTTP adapter must have already rejected duplicate signed headers,
        // out-of-contract content coding, and oversized bodies.
        if (!"POST".equals(r.method())
                || !"/v1/payments".equals(r.publicPath())
                || !"merchantId=m-42".equals(r.rawQuery())
                || !"application/json".equals(r.contentType())
                || !validId(r.clientId())
                || !validId(r.keyId())
                || !NonceCodecV1.isCanonical(r.nonce())) {
            return false;
        }

        if (r.timestampSeconds() == null
                || !r.timestampSeconds()
                        .matches("0|[1-9][0-9]{0,11}")) {
            return false;
        }
        long ts = Long.parseLong(r.timestampSeconds());
        long now = Instant.now(clock).getEpochSecond();
        if (ts < now - MAX_PAST_SECONDS
                || ts > now + MAX_FUTURE_SECONDS) {
            return false;
        }

        // clientId and keyId are only inputs to look up candidate secret.
        ReplayContractsV1.ActiveKey active =
                keys.resolveActive(r.clientId(), r.keyId());
        if (active == null) {
            return false;
        }

        if (signatureHeader == null
                || signatureHeader.length() != 44) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }
        if (received.length != 32
                || !Base64.getEncoder()
                        .encodeToString(received)
                        .equals(signatureHeader)) {
            return false;
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.bodyBytes()));

        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                r.method(),
                r.publicPath(),
                r.rawQuery(),
                "content-type:" + r.contentType(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestampSeconds(),
                "x-nonce:" + r.nonce(),
                bodyHash);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(active.secret(), "HmacSHA256"));
        byte[] expected = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

        if (!MessageDigest.isEqual(expected, received)) {
            return false;
        }

        // Record nonce ONLY after valid HMAC!
        // TTL=420 is an illustrative assumption; validate against cluster skew.
        return replay.reserveOnce(
                active.principalId(), r.nonce(), REPLAY_TTL_SECONDS);
    }

    private static boolean validId(String id) {
        return id != null && id.matches("[A-Za-z0-9._-]{1,80}");
    }
}
```

The code above demonstrates **HMAC + anti-replay verification logic**, excluding HTTP request parsing, body buffering, authorization, or propagating the principal downstream. It returns `true` only when both HMAC **and** nonce reservation succeed.

**Intentional limitations:**

- Endpoint and canonical path/query are **hard-coded**. Never use this class for any other URI without redesigning the contract.
- `bodyBytes` must come from the **actual received raw body**, never reserialized from a JSON object.
- Duplicate headers, malformed HTTP, proxy rules, and content coding must be handled earlier by the **HTTP adapter/gateway**.
- The replay store must **fail closed** when unavailable; never catch an exception and treat reservation as successful.
- `ActiveKey` returns only secrets of **currently accepted** client/key IDs. Revocation or rotation must be enforced by the key resolver.
- Once `verify(...)` returns `true`, the caller must establish the resolver-verified principal and **check authorization**. The boolean in this example is not an access-control decision.
- The `300/60` window and `420` TTL are illustrative policies; bind them explicitly to real deployment clock skew and failure modes.

### 10.3. Critical Bug: Never Use the Nonce as Part of Secret Selection

A secret resolver must never select a secret purely by nonce, or treat an unpredictable nonce as a credential. `X-Client-Id` + `X-Key-Id` only supply the **candidate lookup key**, while HMAC authenticates secret possession. The replay store becomes meaningful only after that authentication succeeds.

## 11. Redis Replay Store: Atomic Implementation and Failure Control

A Redis implementation of `ReplayStore` can use a **single `SET ... NX EX` command**:

```text
function reserveOnce(principalId, nonce, ttlSeconds):
    replayKey = makeSafeReplayKey(principalId, nonce)
    result = redis.SET(replayKey, "1", NX, EX=ttlSeconds)
    if result == OK:
        return true

    if result means key already exists:
        return false

    if Redis unavailable, timeout, or result ambiguous:
        fail closed; do not return true
```

Simulated command example:

```redis
SET hmac-replay:v1:client-42:AAAAAAAAAAAAAAAAAAAAAA 1 NX EX 420
```

Never split into `GET` then `SET`, as two nodes could both observe the key absent. Never use a per-JVM static `Set` in a load-balanced system: requests hitting another node bypass local memory.

### 11.1. Timeouts Are Ambiguous

Suppose Redis **recorded the nonce** yet the network reply was lost. The verifier sees a timeout and cannot tell whether reservation succeeded or failed. The safe choice for a side-effecting request is **rejecting it**. The sender can retry with a **new nonce and new signature** carrying the same intent's idempotency key.

Never write:

```text
try:
    reserveOnce(...)
catch timeout:
    return true  // WRONG: fail open
```

If a Redis failover loses existing records, previously signed requests could be accepted again. Select **durability/replication/fencing/consistency** architecture matching business sensitivity, test failovers, and understand your system's true guarantees. **Atomicity on one node does not automatically mean system-wide exactly-once.**

### 11.2. Sizing Without Losing State

Every valid HMAC request consumes one replay entry for the duration of the TTL. If a client sends many requests per second, concurrent live entries can grow large. The system must:

- Estimate **maximum key count** from traffic × TTL × principal count.
- Bound nonce size, client ID, request size, and per-client/IP rates appropriately.
- Set quotas and monitor replay store capacity and eviction rates.
- Never configure eviction policies that purge records **earlier than TTL** while requests remain verifiable.
- Protect the replay store via internal networking, authentication, and least-privilege access.
- Never use a "best-effort" cache that evicts nonces under memory pressure while still letting requests proceed.

If capacity runs out, **fail closed** and investigate capacity rather than silently bypassing anti-replay.

## 12. Concurrency, Multiple Nodes, and Multi-Region

Replay protection must be tested under the **actual deployment architecture**.

```mermaid
sequenceDiagram
    autonumber
    participant A as API instance A
    participant B as API instance B
    participant R as Atomic replay store
    participant P as Business handler
    Note over A,B: Two copies of the same request with valid HMAC, nonce N
    A->>R: reserveOnce(client-42, N)
    B->>R: reserveOnce(client-42, N)
    R-->>A: OK, reservation succeeded
    R-->>B: Key already exists
    A->>P: Permit proceeding to authorization/business logic
    B-->>B: Reject replay
```

**Requirement:** at most one verifier may proceed past `reserveOnce` for the same replay key within a validity window. Tests must run **concurrently**, not merely sequentially.

### 12.1. Cross-Instance Testing

Behind a load balancer:

1. Send a validly signed request to instance A; it reserves the nonce.
2. Send the **exact same request** to instance B.
3. B must reject it as a replay even though B never saw the first request.
4. Repeat across restarts, failovers, and every network path supported by the system.

If each instance maintains its own `HashSet`, the test exposes the flaw immediately when requests hit different nodes.

### 12.2. Multi-Region with Two Eventual-Consistency Stores

If region A and region B use two asynchronously replicated nonce stores, two replay copies can arrive **near-simultaneously** before A's write replicates to B. Each store could allow the insert independently. **"Eventual" synchronization is insufficient** to guarantee global instant replay blocking.

Design options depending on requirements:

- Use a store providing **linearizable/strongly consistent conditional inserts** within the protected scope.
- Pin **each principal to one owning region** with failover mechanisms preserving fencing/consistency.
- Narrow the published guarantee if business needs do not demand strict global anti-replay, without advertising weak conditions as "exactly once".
- Pair with **durable idempotency** and business-layer deduplication for side-effecting operations.

Placing a local nonce store on every node without a consistency strategy **does not** prevent cross-region replays.

## 13. Retries, Timeouts, Idempotency, and "Exactly Once"

A request with a valid HMAC can fail at several points:

```text
A. Bad HMAC
B. Valid HMAC yet nonce reservation fails
C. Nonce reservation succeeds yet authorization fails
D. Nonce reservation succeeds, business not yet run, server crashes
E. Business ran, response lost on network
```

In cases C–E, **the nonce may already be spent**. Resending the old request verbatim will be treated as a replay. The proper retry strategy is generating a **fresh timestamp, fresh nonce, and fresh signature**, while keeping the **idempotency key** of the same business intent.

```mermaid
sequenceDiagram
    autonumber
    participant C as Sender
    participant V as HMAC verifier
    participant R as Replay store
    participant I as Idempotency/business store
    C->>V: POST (T1,N1,S1) + Idempotency-Key PAY-O42
    V->>R: Reserve (principal,N1)
    R-->>V: First use
    V->>I: Process PAY-O42
    Note over C,I: Response lost, sender times out
    C->>C: Generate T2,N2 and sign new S2
    C->>V: POST (T2,N2,S2) + same PAY-O42
    V->>R: Reserve (principal,N2)
    R-->>V: First use
    V->>I: Look up idempotency key PAY-O42
    I-->>C: Return prior result; do not create new transaction
```

**Never treat the nonce store as a business exactly-once mechanism.** It blocks a second transmission carrying an already-reserved nonce, yet does not know whether business logic committed. An idempotency store must bind principal, operation, request intent, and processing state using appropriate transactions/constraints in the business database.

### 13.1. Should Idempotency-Key Be Signed?

If `Idempotency-Key` can alter how the server processes a payment, it is a **request-semantics-affecting field**. The signing contract should include it or bind it through another trustworthy mechanism. Otherwise an intermediary could modify the idempotency key while keeping a valid HMAC, causing behavior differing from the signed intent.

### 13.2. Request Stolen Before First Delivery

A nonce store protects against the **second use**, yet if an attacker intercepts a signed request and delivers it **before the legitimate request reaches the server**, the attacker's copy can **win the reservation race**. Anti-replay does not ensure only the original sender can submit the **first copy** of an exposed signature.

Use **HTTPS/TLS**, keep logs and traces confidential, avoid sending signed requests over insecure channels, and enforce authorization, transaction constraints, and idempotency. Nonces never replace transport security.

## 14. Key Rotation: Nonce Scope Should Bind to Principal

When a client rotates keys:

```text
client-42:
  key-A (old, possibly still active during overlap)
  key-B (new, currently active)
```

If the replay key is `(clientId, keyId, nonce)`, the same nonce `N` could be accepted under key A, then accepted again under key B (if re-signed accordingly). Under a "nonce **once per client**" policy, that is undesirable.

Prefer:

```text
replayKey = (authenticatedPrincipalId, nonce)
```

That way, a spent nonce cannot be reused simply by switching key IDs. However, the key resolver must map all overlapping rotation keys to the **exact same principal**.

### 14.1. Valid HMAC Yet Key Revoked

A request signed with a revoked secret **must never be accepted** even when the timestamp is valid and the nonce is fresh. The key resolver must enforce validity per current policy. **Nonces do not restore validity to a revoked secret**; they form the replay layer after key eligibility passes.

### 14.2. If a Secret Leaks, Does the Nonce Store Stop Forgeries?

No. An attacker holding the secret can mint brand-new requests with **fresh nonces and fresh HMACs**. The replay store sees an unused nonce and lets it pass anti-replay. The required response is **revoking/rotating the compromised key**, investigating impact, restricting permissions if needed, and enforcing authorization.

## 15. Gateways, HTTP Headers, and Trust Boundaries

Because the nonce is part of the **canonical request**, it must be preserved cleanly across infrastructure:

```text
Sender
  -> CDN/WAF
  -> Reverse proxy
  -> API gateway
  -> HMAC verifier
  -> Replay store
  -> Authorization
  -> Business handler
```

Key scenarios:

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Gateway auto-generates `X-Nonce` after client signs | HMAC mismatch; nonce was not signed by sender | Nonce must be created by sender before signing |
| Gateway changes header name casing | Usually harmless if canonicalized properly | Lowercase header names in canonical contract |
| Gateway modifies nonce value | Bad HMAC | Never alter signed headers |
| Duplicate `X-Nonce` | Verifier/router pick different values | Reject duplicates at ingress |
| Proxy merges nonce headers | Loses original count of values | Reject ambiguity before merging |
| Proxy rewrites method/path/body | Bad HMAC or verifier checks wrong data | Verify where original public request is visible |
| Both gateway and backend reserve nonce | Backend rejects legitimate request as replay | **Single point** owns reservation, or use hop-specific contract |
| Each node uses local store | Replay across load balancer | Shared/consistent store |
| Replay TTL too short | Nonce disappears while timestamp stays valid | TTL spans window + skew margin |
| CORS preflight `OPTIONS` | Browser sends no business HMAC on preflight | Handle preflight via CORS policy, never treat as signed payment |
| Out-of-sync key rotation across gateway/backend | Same request judged under different key states | Sync key policy and verification location |

### 15.1. When Gateway Verifies Upstream of Backend

A common pattern is having the **gateway check HMAC + timestamp + nonce**, then forwarding the **authenticated principal** over a protected internal channel. The backend **distrusts** Internet-sent `X-Authenticated-Client`; the gateway must strip/overwrite any spoofed identity headers before forwarding.

In this setup, the backend should not **reserve the same nonce** again in the same replay scope, since the gateway already spent it. The backend performs authorization and business logic based on the trusted principal/resource.

Alternatively, the backend verifies directly; then the gateway must preserve signed method, URI, headers, and body verbatim, and **never rewrite the nonce** or introduce ambiguity from caller-declared `X-Original-URI`.

### 15.2. TLS Remains Essential

HMAC protects **integrity of signed parts** and proves secret possession, without encrypting HTTP content. TLS protects request confidentiality and reduces the chance of an attacker stealing a replayable request. A replay store cannot compensate for cleartext transport or logs recording full valid requests and signatures.

## 16. Testing Nonces: Unit, Concurrency, and End-to-End

Test across **multiple layers**. Never rely solely on one test calling `sign` then `verify`, since both could share a canonicalization bug or use a fake non-atomic replay store.

### 16.1. Unit Tests for Format and Encoding

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class NonceCodecV1Test {

    @Test
    void generatesCanonical128BitNonce() {
        String nonce = NonceCodecV1.fresh();

        assertEquals(22, nonce.length());
        assertTrue(NonceCodecV1.isCanonical(nonce));

        byte[] raw = Base64.getUrlDecoder().decode(nonce);
        assertEquals(16, raw.length);
    }

    @Test
    void rejectsMalformedAndNoncanonicalValues() {
        String[] invalid = {
                "", "short", "AAAAAAAAAAAAAAAAAAAAAA=",
                "AAAAAAAAAAAAAAAAAAAAAA ",
                "AAAAAAAAAAAAAAAAAAAAA+",
                "AAAAAAAAAAAAAAAAAAAAA/",
                "AAAAAAAAAAAAAAAAAAAAA\n"
        };

        for (String nonce : invalid) {
            assertFalse(NonceCodecV1.isCanonical(nonce),
                    "Should reject: " + nonce);
        }
    }

    @Test
    void zeroBytesAreValidEncodingButNotProductionRandomness() {
        assertTrue(NonceCodecV1.isCanonical(
                "AAAAAAAAAAAAAAAAAAAAAA"));
    }
}
```

This tests **format**. An all-`A` nonce is valid unpadded Base64URL, yet the test does not prove the sender used a CSPRNG. Randomness quality must be assured by **design and configuration**, not inferred from a single observed value.

### 16.2. Testing HMAC Nonce Binding Using Golden Vectors

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;

class HmacReplayVerifierV1Test {
    private static final byte[] SECRET = (
            "0123456789abcdef0123456789abcdef"
    ).getBytes(StandardCharsets.US_ASCII);

    private static final String SIGNATURE =
            "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=";

    private static final Clock FIXED = Clock.fixed(
            Instant.ofEpochSecond(1795856400L),
            ZoneOffset.UTC);

    private ReplayContractsV1.SignedParts parts(String nonce) {
        return new ReplayContractsV1.SignedParts(
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "application/json",
                "client-42",
                "key-demo-01",
                "1795856400",
                nonce,
                ("{\"orderId\":\"O-42\",\"amount\":250000,"
                    + "\"currency\":\"VND\"}")
                        .getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void acceptsOnceAndRejectsExactReplay() throws Exception {
        var seen = new ConcurrentHashMap<String, Boolean>();

        ReplayContractsV1.KeyResolver keys =
                (client, keyId) -> new ReplayContractsV1.ActiveKey(
                        client, SECRET);

        // Fake store: atomic putIfAbsent yet NO TTL,
        // for unit testing only.
        ReplayContractsV1.ReplayStore store =
                (principal, nonce, ttl) ->
                        seen.putIfAbsent(
                            principal + "|" + nonce, true) == null;

        var request = parts("AAAAAAAAAAAAAAAAAAAAAA");
        assertTrue(HmacReplayVerifierV1.verify(
                request, SIGNATURE, FIXED, keys, store));

        assertFalse(HmacReplayVerifierV1.verify(
                request, SIGNATURE, FIXED, keys, store));
    }

    @Test
    void tamperedNonceDoesNotReachReplayStore() throws Exception {
        var reserveCalls = new java.util.concurrent.atomic.AtomicInteger();
        ReplayContractsV1.ReplayStore store =
                (principal, nonce, ttl) -> {
                    reserveCalls.incrementAndGet();
                    return true;
                };

        ReplayContractsV1.KeyResolver keys =
                (client, keyId) -> new ReplayContractsV1.ActiveKey(
                        client, SECRET);

        // New nonce is still canonical Base64URL, differs by 1 byte.
        var changed = parts("AAAAAAAAAAAAAAAAAAAAAQ");
        assertTrue(NonceCodecV1.isCanonical(changed.nonce()));
        assertFalse(HmacReplayVerifierV1.verify(
                changed, SIGNATURE, FIXED, keys, store));

        assertEquals(0, reserveCalls.get(),
                "Invalid signature must not reserve nonce");
    }
}
```

**These are JUnit 5 examples**, not executed via automated build/test in STEP 4. `KeyResolver` and `ReplayStore` here are **test doubles**: they simplify verifying ordering. Production must resolve active keys, reject revoked keys, and implement real TTLs and persistent storage.

### 16.3. Concurrency Test for Atomic Reservation

A replay store unit test can fire many concurrent tasks with the **same principal and nonce**:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AtomicReplayStoreTest {

    @Test
    void atMostOneReservationWins() throws Exception {
        // In mock test, ConcurrentHashMap provides atomic putIfAbsent
        // within one JVM. Never use it as a multi-instance production store!
        ConcurrentMap<String, Boolean> seen =
                new ConcurrentHashMap<>();
        ReplayContractsV1.ReplayStore store =
                (principal, nonce, ttl) ->
                        seen.putIfAbsent(
                                principal + ":" + nonce, true) == null;

        int contenders = 32;
        ExecutorService pool = Executors.newFixedThreadPool(contenders);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger accepted = new AtomicInteger();
        try {
            var futures = new java.util.ArrayList<Future<?>>();
            for (int i = 0; i < contenders; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    if (store.reserveOnce(
                            "client-42",
                            "AAAAAAAAAAAAAAAAAAAAAA",
                            420)) {
                        accepted.incrementAndGet();
                    }
                    return null;
                }));
            }
            start.countDown();
            for (Future<?> task : futures) {
                task.get();
            }
            assertEquals(1, accepted.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

In-memory concurrency tests prove only that the fake store works in **one process**. Add integration tests against the real nonce store: multiple JVMs/containers/regions reserving the same replay key concurrently, testing timeouts, restarts, failovers, eviction, and clock skew.

### 16.4. Security Test Matrix

| Scenario | Expected |
| --- | --- |
| Fresh nonce, valid timestamp, valid HMAC | Reservation succeeds and proceeds to authorization |
| Bad HMAC, fresh nonce | **Do not record nonce**, reject |
| Spent nonce, valid HMAC | Reject replay |
| Alter nonce while keeping old signature | HMAC mismatch |
| Nonce wrong alphabet/length/padding | Reject prior to reservation |
| Nonce with non-canonical Base64URL pad bits | Reject via decode/re-encode |
| Duplicate `X-Nonce` or `X-Timestamp` | Reject ambiguous input |
| Same nonce across two requests from same client to different endpoints | Reject if scope is client-wide principal |
| Same nonce across two different clients | Evaluated independently per principal |
| Same nonce after key rotation for same client | Reject if scope is not keyed by key ID |
| Expired or far-future timestamp | Reject; do not reserve |
| Future timestamp near allowed upper edge | TTL sufficiently spans remaining validity |
| TTL expires before timestamp | **Test catches bug**, fix config |
| 32 concurrent requests with same nonce | At most one reservation succeeds |
| Replay across two cluster nodes | Second request rejected |
| Replay across multiple regions | Evaluate true consistency; never accept both |
| Redis timeout after possible write | Fail closed; never assume success |
| Redis failover loses record | Test detects gap; enforce appropriate durability policy |
| Signed body/path/header modified | Bad HMAC, no reservation |
| Valid HMAC yet revoked key | Key resolver rejects |
| Valid HMAC, fresh nonce, wrong merchant | Authorization rejects |
| Client retry with fresh nonce and same idempotency key | Anti-replay allows; business logic avoids duplication |
| CORS preflight OPTIONS | Business nonce not applied; CORS policy handles separately |

### 16.5. TTL Tests Should Not Rely Purely on `Thread.sleep`

A test sleeping 420 seconds to observe nonce expiry is slow and flaky. Use a test replay store with a **virtual/injectable clock**, or integration tests with smaller test-env TTLs, alongside dedicated unit tests of the **TTL calculation function** over `signedTimestamp` and `serverNow`.

On production backends, test verifier time handling using `Clock.fixed(...)` to verify `now-300` and `now+60` boundaries independent of test execution date.

## 17. Operations, Monitoring, and Resource Limits

Because the replay store sits on the **synchronous authentication path**, it impacts both security and availability.

Metrics worth tracking:

- Rates of `nonce_reserve_success`, `nonce_replay_rejected`, and `nonce_store_error`.
- Latency of reserve operations, timeouts, and retries to the store.
- Store capacity, active key count, memory pressure/eviction.
- Clock skew across API nodes, rates of too-old/future timestamps.
- Rejection rates for malformed nonce encoding, duplicate headers, or invalid keys.
- Anomalous traffic per client/principal and post-timeout retry rates.

**Never log raw secrets or full signed requests** for production debugging. Any captured copy with a valid HMAC and live timestamp could be stolen and used to race nonce reservation. Nonces are not secrets, yet logging them alongside full requests and signatures increases risk.

When returning errors, avoid exposing internal key resolver, secret state, or replay store details. Return a generic invalid-request message with a request ID for investigation in controlled logs. Depending on the API, a replay may return an authentication error or conflict code; **the exact status code is a product contract**, not a property of HMAC.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Timestamp only, no nonce | Replays within valid window | Sign nonce and use replay store |
| Nonce header present yet unsigned | Attacker swaps nonce keeping old HMAC | Put nonce inside canonical request |
| Saving nonce before checking HMAC | Forged input occupies legitimate nonces | Reserve only after valid HMAC |
| `GET` then `SET` | Multi-node race condition | Atomic insert-if-absent |
| Per-JVM nonce store | Replays bypass across load balancer | Shared sufficiently consistent store |
| TTL equals maxPastAge only, omitting future skew | Record expires while timestamp stays valid | Derive TTL from remaining window + margin |
| Keying replay entries by key ID | Nonce reusable across rotation | Scope by authenticated principal |
| Letting requests pass on store outage | Anti-replay bypassed | Fail closed |
| Undetected duplicate headers | Verifier and downstream pick different nonces | Reject duplicates at ingress |
| Unbounded nonce length | Memory/CPU inflation before auth | Strict format and request limits |
| Deriving nonce from `System.currentTimeMillis()` | Collisions under concurrency, predictable rules | CSPRNG with sufficient bits |
| Retrying exact same signed request | Blocked as replay even on client retry | Fresh timestamp, nonce, signature |
| Using a new idempotency key per retry | Risks creating duplicate transactions | Keep same intent's idempotency key |
| Treating nonce as authorization | Legitimate client accesses other tenants | Authorize on principal + resource |
| Double verification against shared store | Backend treats gateway-verified request as replay | Single reservation point or hop-specific scope |
| Multi-region eventual consistency | Both copies accepted concurrently | Pick matching consistency mechanism |
| Replay store evicts keys early | Copies accepted again | Guarantee TTL/durability and quotas |

## 19. Hands-on Exercises

A payment API `POST /v1/payments` uses HMAC-SHA-256, Unix epoch seconds timestamp, 128-bit unpadded Base64URL nonce, and multiple API instances serving requests. Acceptance window is **300 seconds past, 60 seconds future**.

Analyze:

1. Why can a request with valid HMAC and timestamp still be a replay?
2. How many unpadded Base64URL characters does a 16-byte nonce produce? Is format enough to prove the nonce came from a CSPRNG?
3. Why must the client add the nonce to the canonical request **before** calling `Mac.doFinal`?
4. If an attacker swaps the nonce while keeping the old signature, which step rejects it?
5. Should the server reserve the nonce before checking HMAC to "block spam"? Explain.
6. Two nodes both run `if (!exists) put`. Why can both let the request proceed?
7. If using Redis, which part of the problem does `SET key value NX EX ttl` solve? Does it automatically prevent record loss during failover?
8. With `maxPastAge=300` and `maxFutureSkew=60`, why can a 300-second TTL be insufficient?
9. Should the replay key be tied to unverified client ID, key ID, or **post-authentication principal**? Why?
10. When rotating from key A to key B, should the same nonce be reusable for the same client?
11. The server reserves a nonce and crashes before sending the response. How should the client retry without duplicating payment?
12. Is a regional replay store with asynchronous replication sufficient to block two requests arriving simultaneously in two regions?
13. If an attacker intercepts a signed request and sends it ahead of the client, will a nonce store always stop the attacker? What other defenses are required?
14. A request has valid HMAC and fresh nonce yet is authorized only for merchant `m-42` while targeting `m-99`. How must the server respond?
15. Write a multithreaded test proving that among **32 concurrent calls with the same nonce**, only one reservation succeeds.
16. List proxy/gateway bugs that can cause the nonce header and canonical request to diverge.

**Suggested answers:** (1) HMAC keeps no history, timestamp only bounds time; (2) 22 chars, does not prove entropy; (3) so HMAC protects the nonce; (4) HMAC mismatch; (5) no, prevents occupying nonces via forged requests; (6) separate check and put create a race; (7) atomic insert-if-absent + TTL, does not solve all replication failures; (8) a future timestamp can remain valid up to 360 seconds after reservation; (9) authenticated principal, with consistent scope; (10) no if nonces are unique per client; (11) new timestamp/nonce/signature, keep idempotency key; (12) does not guarantee strict replay protection; (13) no, requires TLS and protecting signed requests/secrets; (14) authorization denies; (15) use concurrency/integration tests as in Section 16; (16) duplicate headers, rewrites, header value mutation, two reservation points sharing one store.

## 20. Summary

**Checking the nonce is mandatory whenever you must prevent a valid HMAC request from being replayed while its timestamp remains valid.** In the illustrative contract, the sender generates **16 cryptographically random bytes**, sends **22 unpadded Base64URL characters**, and **signs the nonce inside the canonical request**. The server validates syntax, timestamp, and HMAC first, then uses **atomic insert-if-absent** to accept a nonce strictly once within the authenticated principal's replay scope.

This mechanism is trustworthy only when the replay store has **appropriate consistency, a TTL covering the full timestamp window, fail-closed behavior**, and when gateway and backend honor the chosen verification point. Test concurrency, multi-node/multi-region behavior, clock skew, key rotation, malformed headers, retries, and store outages.

Finally, **nonces do not replace authorization or idempotency**: a request with a fresh nonce may still lack permissions; a valid retry with a fresh nonce may still execute the same business operation without business deduplication. For payments and sensitive APIs, security comes from combining **HMAC + timestamp + nonce store + TLS + key management + authorization + idempotency**, never from any single header field alone.
