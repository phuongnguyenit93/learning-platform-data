# Adding a Nonce When Signing an HTTP Request with HMAC

> **Chapter:** Signing Requests  
> **Lesson:** Adding a Nonce — integrating a single-use value into the **client workflow for constructing requests and HMAC signatures**, from HTTP payload preparation through sending, retries, and server checks.  
> **Module context:** Authenticating HTTP requests using a shared secret and a canonical request containing method, URI, headers, or body per signing contract. Requires replay control via timestamp/nonce, key rotation, proxy/gateway transformations, and distinguishing authentication from authorization.

## 1. Why add a nonce right at the request-signing step?

Suppose a client holds the shared secret and can generate a valid HMAC signature:

```http
POST /v1/orders?mode=commit HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: partner-2026-11
X-Timestamp: 1795800000
X-Nonce: hCEr8MA3-lEZiNtoV8hFrQ
X-Idempotency-Key: ORD-1024
X-Signature: <base64url-hmac-sha256>

{"orderId":"ORD-1024","amount":100000,"currency":"VND"}
```

HMAC proves that a party holding the shared secret computed the authentication tag for the signed bytes. HMAC **does not remember** which requests were previously used. If an attacker replays the entire request, signature included, HMAC verification on the exact same bytes still succeeds.

To prevent replay (*replay*), the sender must **add a fresh nonce to the request before computing HMAC**, and the receiver must track single-use state:

```text
Client:
  generate fresh nonce → put nonce into signed headers
  → build canonical request including nonce
  → compute HMAC → send HTTP request + signature

Server:
  read nonce from received HTTP request
  → rebuild canonical bytes including nonce
  → verify HMAC and timestamp
  → claim nonce atomically → proceed to authorization/business logic
```

If the client adds `X-Nonce` **after signing**, that header sits outside HMAC. An attacker can change the nonce and try bypassing the replay store without knowing the secret. If the client generates a new nonce yet accidentally **reuses the old signature**, the server must reject the new request because the signed input changed.

**Lesson goal:** build a Java 17 signer that generates a nonce per transmission, binds the nonce with timestamp/body/method/URI inside canonical bytes, sends exact headers via the HTTP client, designs retries without reusing nonces, and understands which server-side checks are mandatory.

## 2. What is a nonce on the client?

*Nonce* stands for "number used once," though it need not be an integer; it can be a Base64URL string of random bytes. In an HMAC-authenticated API, a nonce is a **unique identifier for a single signed transmission**, not a shared secret or an authorization token.

| Property | Example profile rule | Purpose |
| --- | --- | --- |
| Generation source | `SecureRandom` (CSPRNG) | Unpredictability and collision resistance |
| Length | 16 random bytes = 128 bits | Large value space |
| Header representation | Unpadded Base64URL | Header-safe ASCII characters only |
| Encoded length | Exactly **22 characters** | Parser needs no format guessing |
| Generation timing | Right before signing for **each transmission** | Avoids reuse and stale timestamps |
| Uniqueness scope | Per `clientId + audience` within acceptance window | Supports consistent anti-replay store |
| Protection | Nonce is inside HMAC-signed canonical bytes | Cannot swap nonce while keeping old tag |
| Verification | Server claims nonce atomically | Blocks repeated uses of the same nonce |

A nonce can be **transmitted openly** in an HTTP header. Security does not rely on keeping the nonce secret; it rests on HMAC, unpredictability, and the receiver's replay store.

### 2.1 Why not use the timestamp as the nonce?

Timestamps have second-level granularity; multiple requests from the same client can be signed within the same second. Two requests may share a timestamp, yet **must carry distinct nonces**.

```text
X-Timestamp: 1795800000
X-Nonce: first-random-value

X-Timestamp: 1795800000
X-Nonce: second-random-value
```

Timestamp and nonce complement one another:

- **Signed timestamp** bounds how long a request remains acceptable.
- **Signed nonce + store** confirms the request has not yet been used within that span.
- Timestamps **do not** replace nonces; conversely, nonces without timestamps and matching TTLs cannot deliver sustainable replay protection.

### 2.2 Why not use a counter or `Math.random()`?

A local counter can reset on restarts, collide across multiple processes, or drift out of sync across multiple client instances. `Math.random()` and `java.util.Random` are not designed for cryptographic randomness.

With a 128-bit CSPRNG, the random collision probability after `n` generations, by the birthday approximation, is:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{129}}.
\]

At `n = 10^9`, the probability is roughly `1.47 × 10^{-21}` assuming a sound generator. Even though minuscule, that **does not replace** server-side duplicate checking.

## 3. Generating a secure nonce in Java 17

JCA provides `java.security.SecureRandom`. The example below generates 16 bytes and encodes them as unpadded Base64URL:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    private NonceGenerator() {}

    public static String nextNonce() {
        byte[] raw = new byte[16];
        RNG.nextBytes(raw);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
    }

    public static void main(String[] args) {
        String nonce = nextNonce();
        System.out.println(nonce);
        System.out.println(nonce.length()); // 22
    }
}
```

Never hardcode example nonces in production. Never reuse the same nonce across requests; even two requests with identical bodies need distinct nonces when signed afresh.

### 3.1 Format must be validated on both sides

Lesson rule: unpadded Base64URL encoding **exactly 16 bytes**.

```java
import java.util.Base64;

public final class NonceFormat {
    private NonceFormat() {}

    public static boolean validNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(value);
            return decoded.length == 16
                    && Base64.getUrlEncoder()
                            .withoutPadding()
                            .encodeToString(decoded).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }
}
```

Decoding and re-encoding rejects non-canonical representations. Checking 22 characters or a regex **does not prove** the nonce came from a CSPRNG; the client must ensure generation quality, and the server must still claim it once.

Reject empty nonces, `=` padding if forbidden by the profile, `+` or `/` from standard Base64, whitespace, commas, or CR/LF. The HTTP adapter must reject **duplicate `X-Nonce` headers**, because frameworks or proxies may choose or merge values differently.

## 4. Where the nonce fits in the request-signing pipeline

A safe client workflow is not merely "generate a nonce and stick it in a header." It must guarantee the **exact same nonce and body bytes** enter both the signing string and the real HTTP request.

### 4.1 Recommended execution order

1. **Freeze business request:** method, URI (path + query), signed headers, Content-Type, and JSON payload serialized into bytes. Avoid modifying them after signing.
2. **Select active key:** client ID, key ID, algorithm/version, audience, and shared secret from secure storage.
3. **Capture fresh timestamp:** Unix epoch seconds from a synchronized clock. Bound clock skew per contract.
4. **Generate fresh nonce:** 16 CSPRNG bytes; unpadded Base64URL, 22 characters.
5. **Assemble canonical request:** include method, target, client/key ID, timestamp, **nonce**, signed business headers, and hash of raw body bytes.
6. **Encode canonical text to bytes:** UTF-8, LF delimiter between lines, no trailing LF per profile.
7. **Compute HMAC:** use current shared secret and agreed algorithm; encode tag as Base64URL.
8. **Attach headers and send:** `X-Timestamp`, `X-Nonce`, `X-Key-Id`, `X-Client-Id`, signature, and business headers; the HTTP client must send the exact signed body bytes.
9. **Handle response/retry:** if a new HTTP attempt is needed, regenerate timestamp/nonce and signature, while keeping the idempotency key for the **same business operation**.

```mermaid
flowchart TD
    A["Build immutable business payload"] --> B["Serialize JSON once into bytes"]
    B --> C["Select active secret, client ID, key ID, audience"]
    C --> D["Capture current timestamp"]
    D --> E["SecureRandom 16 bytes -> Base64URL nonce"]
    E --> F["Assemble canonical request with nonce + body hash"]
    F --> G["UTF-8 bytes and HMAC-SHA256"]
    G --> H["Encode MAC as Base64URL"]
    H --> I["Attach headers and send exact body bytes"]
    I --> J{"New attempt needed?"}
    J -->|Yes| D
    J -->|No| K["Finish or process response"]
```

Never take the nonce from a request ID generated by a proxy after signing. If a client uses a library that retries automatically in the background, ensure **each attempt is re-signed** or recognize that an attempt reusing an already-claimed nonce will be rejected by the replay store.

### 4.2 Nonce must never sit outside HMAC scope

Mistake:

```text
message = method + LF + uri + LF + bodyHash
tag = HMAC(secret, message)
headers["X-Nonce"] = newNonce()    // Outside the signed message
```

An attacker simply swaps `X-Nonce` without changing the tag. If the server lets a new nonce bypass replay checks, the attacker can replay the request.

Correct:

```text
nonce = newNonce()
message = version + LF + audience + LF + method + LF
        + uri + LF + timestamp + LF + nonce + LF + bodyHash
tag = HMAC(secret, UTF8(message))
headers["X-Nonce"] = nonce         // Exact bytes included during signing
```

In a real system, client ID, key ID, Content-Type, and other processing-relevant data must also be signed or bound at the trust boundary. The snippet above is pseudocode focused on the nonce.

## 5. Canonical request contract with nonce

We pick an illustrative signing profile `hmac-nonce-v1` for order creation.

| Canonical line | Illustrative value | Binding |
| --- | --- | --- |
| 1. Version | `hmac-nonce-v1` | Included in signed bytes to prevent profile mix-ups |
| 2. Audience | `orders-api-prod` | Trusted target API/environment |
| 3. HTTP method | `POST` | Actual method received at verifier |
| 4. Raw target | `/v1/orders?mode=commit` | Path and query per contract |
| 5. Content-Type | `application/json` | Exact signed body media type |
| 6. Client ID | `partner-01` | Maps to identity/key policy |
| 7. Key ID | `partner-2026-11` | Currently active key |
| 8. Timestamp | `1795800000` | Unix seconds, signed and checked against time window |
| 9. **Nonce** | `hCEr8MA3-lEZiNtoV8hFrQ` | 16 random bytes encoded as Base64URL |
| 10. Idempotency key | `ORD-1024` | Kept stable when retrying the same business operation |
| 11. Body digest | Hex SHA-256 of raw JSON bytes | Detects body tampering |

Example string:

```text
hmac-nonce-v1
orders-api-prod
POST
/v1/orders?mode=commit
application/json
partner-01
partner-2026-11
1795800000
hCEr8MA3-lEZiNtoV8hFrQ
ORD-1024
<sha256-hex-of-raw-json-body>
```

Lines are separated by **a single LF byte `0x0A`**, UTF-8 encoded, with **no trailing LF**. The body hash placeholder must be replaced with the 64-character lowercase hex digest computed from the **exact bytes to be transmitted**.

Formula:

```text
bodyHash = lowercase_hex(SHA256(rawBodyBytes))
canonicalBytes = UTF8(joinFieldsWithLF(
    version, audience, method, rawTarget, contentType,
    clientId, keyId, timestamp, nonce, idempotencyKey, bodyHash))
tag = HMAC_SHA256(sharedSecret, canonicalBytes)
signature = BASE64URL_NO_PADDING(tag)
```

**Note:** This is a custom educational contract, not a universal HTTP signature format. For APIs depending on `Host`, tenant headers, Content-Encoding, or other metadata, include action-affecting fields in HMAC or pin them from trusted sources. Dedicated contracts must handle URI percent-encoding, query duplicates, header duplicates, and gateway transforms consistently.

### 5.1 Nonces must be scoped to audience and client

The nonce belongs to a request signed for a client and audience. The replay store should namespace accordingly:

```text
hmac-replay:v1:orders-api-prod:partner-01:<nonce-digest>
```

If the same client and audience are served by multiple API instances, all instances must share the used-nonce state. Do not blindly include the key ID in the namespace if that would allow a client's nonce to be reused when rotating from an old key to a new key.

### 5.2 Idempotency key vs nonce

| Attribute | Nonce | Idempotency key |
| --- | --- | --- |
| Identifies | One signed HTTP attempt | One logical business operation |
| On retry | **Generate fresh** | **Keep identical** for the same operation |
| On brand-new request | Generate fresh | Generate fresh per policy |
| Checked by | Replay store after authentication | Business/idempotency store |
| Prevents | Replaying the exact signed request within validity | Repeating side effects despite a fresh nonce |
| Must be signed? | **Yes** | Should be signed if it affects business handling |

For example, a client creates order `ORD-1024`; the backend records it successfully, yet the response drops on the network. The client cannot tell whether it executed. A retry with a **fresh nonce and fresh signature** passes anti-replay, while the backend recognizes the **same idempotency key** and returns the stored outcome without creating a second order.

Never use a nonce as an idempotency key when the business goal is to coalesce multiple retries into one operation.

## 6. Java 17: signer generating a nonce per HTTP attempt

The example below uses JDK 17 (`SecureRandom`, `Mac`, `MessageDigest`, and `java.net.http.HttpRequest`). The program:

- Serializes JSON into a UTF-8 byte array **once**; sends no real network traffic.
- Generates a 16-byte nonce and timestamp for each signing attempt.
- Signs method, URI, metadata, nonce, idempotency key, and raw body digest.
- Builds an `HttpRequest` with contract-compliant headers and signed body bytes.
- Builds a retry attempt with a **different nonce** yet the **same idempotency key/body**.
- Proves that altering the nonce while retaining the old signature breaks the MAC, whereas replaying the exact request still yields a **valid MAC**, necessitating a separate replay store.

Save as `NonceSigningDemo.java`:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NonceSigningDemo {
    private static final String PROFILE = "hmac-nonce-v1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/orders?mode=commit";
    private static final String CONTENT_TYPE = "application/json";
    private static final String CLIENT_ID = "partner-01";
    private static final String KEY_ID = "partner-2026-11";
    private static final String MAC_ALGORITHM = "HmacSHA256";

    private NonceSigningDemo() {}

    public record SignedRequest(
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

        public SignedRequest {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    static String newNonce(SecureRandom rng) {
        byte[] nonceBytes = new byte[16];
        rng.nextBytes(nonceBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(nonceBytes);
    }

    static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(nonce);
            return decoded.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static byte[] canonicalBytes(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey,
            byte[] body) throws GeneralSecurityException {

        // Demo fixes method/target/audience so it does not guess
        // how an HTTP client or gateway normalizes URLs.
        if (!METHOD.equals(method)
                || !TARGET.equals(rawTarget)
                || !CONTENT_TYPE.equals(contentType)
                || clientId == null
                || !clientId.matches("[A-Za-z0-9._-]{1,64}")
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._-]{1,64}")
                || timestamp == null
                || !timestamp.matches("[1-9][0-9]{9,11}")
                || !validNonce(nonce)
                || idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9._-]{1,80}")
                || body == null || body.length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        String canonical = String.join("\n",
                PROFILE,
                AUDIENCE,
                method,
                rawTarget,
                contentType,
                clientId,
                keyId,
                timestamp,
                nonce,
                idempotencyKey,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(message);
    }

    static SignedRequest signNewAttempt(
            byte[] secret,
            byte[] serializedJson,
            String idempotencyKey,
            Clock clock,
            SecureRandom rng) throws GeneralSecurityException {

        if (secret == null || secret.length < 32
                || serializedJson == null) {
            throw new IllegalArgumentException("Invalid demo input");
        }

        byte[] bodySnapshot = serializedJson.clone();
        String timestamp =
                Long.toString(clock.instant().getEpochSecond());
        String nonce = newNonce(rng);

        byte[] canonical = canonicalBytes(
                METHOD, TARGET, CONTENT_TYPE,
                CLIENT_ID, KEY_ID, timestamp, nonce,
                idempotencyKey, bodySnapshot);

        String signature = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(hmac(secret, canonical));

        return new SignedRequest(
                METHOD, TARGET, CONTENT_TYPE,
                CLIENT_ID, KEY_ID, timestamp, nonce,
                idempotencyKey, bodySnapshot, signature);
    }

    static boolean verifyMacOnly(
            byte[] secret, SignedRequest request)
            throws GeneralSecurityException {

        if (secret == null || secret.length < 32
                || request == null
                || request.signature() == null
                || !request.signature()
                        .matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder()
                    .decode(request.signature());
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied)
                        .equals(request.signature())) {
            return false;
        }

        try {
            byte[] canonical = canonicalBytes(
                    request.method(), request.rawTarget(),
                    request.contentType(), request.clientId(),
                    request.keyId(), request.timestamp(),
                    request.nonce(), request.idempotencyKey(),
                    request.body());

            byte[] expected = hmac(secret, canonical);
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException invalidRequest) {
            return false;
        }
    }

    // Builds an HTTP request WITHOUT sending it over the network.
    static HttpRequest buildHttpRequest(SignedRequest signed) {
        URI uri = URI.create(
                "https://orders.example.test" + signed.rawTarget());

        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", signed.contentType())
                .header("X-Client-Id", signed.clientId())
                .header("X-Key-Id", signed.keyId())
                .header("X-Timestamp", signed.timestamp())
                .header("X-Nonce", signed.nonce())
                .header("X-Idempotency-Key",
                        signed.idempotencyKey())
                .header("X-Signature", signed.signature())
                .POST(HttpRequest.BodyPublishers.ofByteArray(
                        signed.body()))
                .build();
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom rng = new SecureRandom();
        byte[] demoSecret = new byte[32];
        rng.nextBytes(demoSecret);

        // Serialize once, reuse exact bytes on retry.
        byte[] body = (
                "{\"orderId\":\"ORD-1024\","
                + "\"amount\":100000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        String businessKey = "ORD-1024";
        Clock clock = Clock.systemUTC();

        SignedRequest first = signNewAttempt(
                demoSecret, body, businessKey, clock, rng);
        SignedRequest retry = signNewAttempt(
                demoSecret, body, businessKey, clock, rng);

        HttpRequest httpRequest = buildHttpRequest(first);

        System.out.println("Nonce format: "
                + validNonce(first.nonce()));
        System.out.println("Nonce changed on retry: "
                + !first.nonce().equals(retry.nonce()));
        System.out.println("Idempotency key stable: "
                + first.idempotencyKey().equals(
                        retry.idempotencyKey()));
        System.out.println("First MAC valid: "
                + verifyMacOnly(demoSecret, first));
        System.out.println("Retry MAC valid: "
                + verifyMacOnly(demoSecret, retry));
        System.out.println("Signatures differ: "
                + !first.signature().equals(retry.signature()));

        SignedRequest tampered = new SignedRequest(
                first.method(), first.rawTarget(),
                first.contentType(), first.clientId(),
                first.keyId(), first.timestamp(),
                retry.nonce(), first.idempotencyKey(),
                first.body(), first.signature());

        System.out.println("Changed nonce, old MAC valid: "
                + verifyMacOnly(demoSecret, tampered));
        System.out.println("Exact replay MAC valid: "
                + verifyMacOnly(demoSecret, first));
        System.out.println("HTTP method: "
                + httpRequest.method());
        System.out.println("HTTP nonce header matches: "
                + httpRequest.headers().firstValue("X-Nonce")
                        .orElse("").equals(first.nonce()));
    }
}
```

Run with JDK 17:

```bash
javac -encoding UTF-8 NonceSigningDemo.java
java NonceSigningDemo
```

Expected output:

```text
Nonce format: true
Nonce changed on retry: true
Idempotency key stable: true
First MAC valid: true
Retry MAC valid: true
Signatures differ: true
Changed nonce, old MAC valid: false
Exact replay MAC valid: true
HTTP method: POST
HTTP nonce header matches: true
```

**Interpretation:**

- Two signing attempts share the same body, idempotency key, and possibly the same timestamp second; **different nonces** produce different canonical bytes and signatures.
- Swapping `X-Nonce` while keeping the old signature causes HMAC to mismatch.
- Re-sending the **exact signed request** still produces a valid MAC. That is why the server needs a replay store; the name `verifyMacOnly` deliberately highlights what is missing.
- `buildHttpRequest` only builds an illustrative HTTP request object; **it makes no network call** and cannot replace real gateway testing.
- `HttpRequest.BodyPublishers.ofByteArray` uses the body bytes from the signed snapshot. Never re-serialize the JSON object after computing the signature.
- The secret in the demo is randomly generated only for the test run; production uses a key manager/secret store and an active key ID.

### 6.1 Gaps to fill before taking this to a real API

The snippet uses a fixed method, URI, and audience; performs no strict JSON parsing; does not detect duplicate HTTP headers off the wire; handles no real timeouts/retries; verifies neither timestamp freshness nor seen nonces; and performs no authorization. In production:

- A server-side HTTP adapter must reconstruct canonical bytes from the **actually received method, raw target, signed headers, and raw body**, never trusting a client-supplied `SignedRequest`.
- Requests with ambiguous queries/headers must be rejected before verification. Never trust external client-supplied `X-Original-URI` or `X-Forwarded-*` headers.
- Authentication output must bind to the exact client/key/audience; the idempotency key must be tied to body hash, client, and operation to prevent abuse.
- In Spring/Servlet apps, control single-read body streams, filter ordering, and any URI/header mutations by the HTTP client or framework.
- This code illustrates only the **client-side nonce-addition step**, not a complete anti-replay system.

## 7. Do not confuse "adding a nonce" with "successfully preventing replay"

A sender may generate fresh nonces properly, yet if the server does not track used values, an attacker can still replay the exact request with that nonce. **Single-use enforcement does not live inside the nonce characters**—it lives in server-side stateful checks.

### 7.1 Required server pipeline

```mermaid
sequenceDiagram
    participant C as Client signer
    participant G as Gateway
    participant V as HMAC verifier
    participant S as Replay store
    participant B as Business handler
    C->>C: Body bytes, timestamp, fresh nonce
    C->>C: Canonical request and HMAC
    C->>G: Request + signed headers + signature
    G->>V: Request at trust boundary
    V->>V: Parse, validate format and key/profile
    V->>V: Rebuild canonical bytes, verify HMAC
    alt MAC mismatch
        V-->>C: Reject
    else MAC matches
        V->>V: Check signed timestamp
        V->>S: Atomic single-use nonce claim
        alt Duplicate nonce or store error
            S-->>V: ALREADY_USED / UNAVAILABLE
            V-->>C: Reject, do not process
        else Claim succeeded
            S-->>V: CLAIMED
            V->>B: Authenticated identity, signed request
            B->>B: Authorization + idempotency
        end
    end
```

The claim operation has three distinct outcomes:

| Outcome | Meaning | Action |
| --- | --- | --- |
| `CLAIMED` | Nonce was unused and recorded successfully | Proceed to permission checks and execution |
| `ALREADY_USED` | Nonce was already claimed within the protected scope | Reject replay |
| `UNAVAILABLE` / unknown | Connection error, timeout, failover, or uncertain write | **Fail closed**, do not execute business logic |

Never split `GET` then `SET` into two separate steps. When concurrent requests carrying the same nonce arrive together, both can pass the existence check before either writes. You need an **atomic insert-if-absent** operation backed by appropriate consistency.

### 7.2 Redis `SET NX EX` and TTL

Example shared nonce store command:

```redis
SET hmac-replay:v1:orders-api-prod:partner-01:<nonce-digest> 1 NX EX 660
```

- `NX`: set only if the key does not yet exist.
- `EX 660`: expire the key after 660 seconds.
- `OK` means claim succeeded; nil means it already existed; timeout/error means unknown and must reject.
- Namespace must bind the authenticated identity and audience. You may hash the nonce before forming the Redis key to avoid raw nonces in keys; never store or log shared secrets.

**Why does the example use a 660-second TTL?** With signed timestamps accepted across a ±300-second window, a request timestamped 300 seconds ahead of the server clock can be received early and stay valid until about **600 seconds later**. The TTL from first claim must cover that entire span plus a timing-model margin, e.g., 660 seconds. Never copy a TTL blindly without analyzing your actual window, clock skew, and inter-instance drift.

An atomic Redis `SET NX EX` on a single primary **does not automatically guarantee** an acknowledged record survives failover under asynchronous replication. For sensitive transactions, evaluate durability, eviction, multi-region behavior, and database-level idempotency/transactions.

### 7.3 Check order to prevent "nonce preemption"

The server must validate format, key/profile, canonical HMAC, and timestamp **before recording the nonce**. If nonces were claimed for requests failing MAC checks, an attacker could exhaust the store and preempt predictable nonces.

Even when both HMAC and nonce pass, the API must still enforce **authorization by client + operation + resource/tenant**. Never treat a nonce as proof of client permissions.

## 8. Retries: fresh nonce, fresh signature, same business operation

This is a common pitfall when configuring signers behind HTTP clients that retry automatically.

### 8.1 Lost response scenario

Suppose:

1. Client signs request A with timestamp `T1`, nonce `N1`, and idempotency key `ORD-1024`.
2. Server verifies MAC, claims `N1`, and creates the order.
3. Response drops on the network; client does not know whether the request succeeded.
4. Client re-sends exact request A (same `T1, N1, signature`): server must **reject the replay**.
5. If retry policy permits, client signs **attempt B** with `T2, N2, signature2` while keeping idempotency key `ORD-1024` and identical business payload.
6. Server authenticates attempt B (fresh nonce) and the idempotency layer returns the **stored outcome** without creating a second order.

```text
Attempt A:
  nonce = N1
  timestamp = T1
  idempotencyKey = ORD-1024
  signature = HMAC(secret, canonical(... N1, T1, ORD-1024 ...))

Attempt B:
  nonce = N2 (differs from N1)
  timestamp = T2 (fresh; may match second if very close)
  idempotencyKey = ORD-1024 (unchanged)
  signature = HMAC(secret, canonical(... N2, T2, ORD-1024 ...))
```

**Never** generate a fresh idempotency key for each retry of the same transaction. Doing so tells the backend each attempt is an independent business command, duplicating side effects.

### 8.2 Retrying when request status is unknown

A timeout does not prove the server never processed the request. Possible states include:

- Request never reached the gateway.
- Gateway received it but did not reach the verifier.
- Verifier claimed the nonce, yet business execution has not completed.
- Business logic committed, yet the response never reached the client.

The client cannot resolve this ambiguity with a nonce alone. You need a clearly specified idempotency store and a status-lookup API. In high-value payment flows, retries must obey business idempotency and retry limits—never blindly sign new nonces and retry forever.

### 8.3 Queues and delayed jobs

If a request sits in a queue for 30 minutes before dispatch, a timestamp signed at enqueue time will be expired. For deferred execution:

```text
Enqueue:
  store business operation + payload/idempotency key

Immediately before network attempt:
  pick active key, capture fresh timestamp
  generate fresh nonce
  build canonical request and HMAC
  send frozen payload
```

Never pre-sign an HTTP request to replay minutes later while ignoring timestamp windows, nonces, or key rotation.

### 8.4 HTTP library auto-retries

An HTTP library may retry on connection resets, redirects, or proxy errors. For signed requests, verify:

- Does the retry **resend the exact old headers and signature**?
- Does the retry alter URL, method, body bytes, or Content-Encoding?
- Does it redirect to another host/audience?
- Is the body publisher single-use?
- Is the signature still fresh after several minutes?

**Preferred pattern:** control retries at an application layer close enough to the signer so **every new network attempt receives a fresh timestamp, nonce, and signature**, reusing the stable business key. If the server already claimed the request and the library resends the verbatim request, the rejection is correct security behavior—not a "random HMAC bug."

## 9. Gateways and canonicalization when adding a nonce

An HMAC request carrying a nonce passing through a proxy/gateway can face several issues:

| Component | Risk | Mitigation |
| --- | --- | --- |
| `X-Nonce` header | Stripped, mutated, merged, or duplicated | Reject missing/duplicates; sign exact received header |
| `X-Timestamp` header | Proxy alters format/clock or duplicates | Signed value must match; never "fix the clock" after signing |
| URI/path/query | Redirect/rewrite/percent-decoding | Verify at agreed trust boundary; sign raw or canonical target per profile |
| Content-Type | HTTP client auto-appends charset parameter | Freeze format before signing; verify on wire |
| Body publisher | Re-serializes JSON after HMAC computed | Keep immutable byte snapshot |
| HTTP/2 → HTTP/1.1 | Pseudo-headers/method/target translation | Verify actual method/target per contract |
| Client identity | Gateway trusts external `X-Client-Id` | Authenticate identity only after MAC with policy key; sanitize forwarded headers |
| API instances | Each instance keeps its own local nonce cache | Use a shared replay store |
| Multi-region | Two regions claim the same nonce nearly simultaneously | Enforce uniqueness/consistency within audience scope |
| Key rotation | Gateway uses old key while backend uses new key | Propagate keys/policies with clear overlap windows |
| CORS OPTIONS | Preflight carries no business signature | Separate preflight from signed requests; never bypass HMAC on POST |

**Key rule:** Gateways must never invent a new nonce for an already-signed request unless the gateway is an authorized re-signing party under a separate protocol. Changing the nonce breaks the client's tag.

External `X-Original-URI` or `X-Forwarded-*` headers supplied by clients are never inherently trustworthy. If a verifier relies on them, the gateway must strip/recreate them and protect the internal trust boundary so clients cannot sign one path while the backend executes another.

## 10. Key rotation and nonce handling in the signing profile

Key rotation and nonce generation are independent responsibilities that must interoperate cleanly.

A key resolver may map:

```text
(clientId, keyId, audience, signingProfile)
    -> active shared secret + validity window
```

When transitioning from an old key to a new key, new requests must carry the `keyId` actually matching the secret used. Key ID must be signed or bound per contract; the server selects only keys belonging to the right client/profile that are still valid.

Nonces must still be **fresh per attempt**, even after switching keys. Never include key ID in the replay uniqueness scope without evaluating risk: if the replay store keys by `clientId:keyId:nonce`, a nonce could be reused when a client switches from key A to key B. Under this illustrative profile, nonces are protected per client + audience across the full window regardless of key ID.

An attacker who steals a shared secret can sign new requests with fresh nonces, so **nonces cannot rescue a compromised key**. You still need key revocation/rotation, per-client permissions, anomaly monitoring, TLS, and layered defenses.

Switching HMAC algorithms or changing nonce canonicalization alters the **signing profile**, requiring a new version and downgrade protections. Never allow clients to request fallback via an algorithm header disallowed by policy.

## 11. Testing "adding a nonce" from client to server

### 11.1 Test matrix

| Test case | Action | Expected result |
| --- | --- | --- |
| Valid nonce | Generate 16 CSPRNG bytes, Base64URL encode | 22 chars, decodes to exact 16 bytes |
| Two consecutive attempts | Sign same payload within the same second | Different nonces, different signatures |
| Empty/badly encoded nonce | Send missing `X-Nonce`, padded, or with `+` | Server rejects |
| Wrong nonce length | Encode 8 bytes or 32 bytes | Server rejects per profile |
| Unsigned nonce | Swap nonce while keeping old MAC | Test catches design flaw; must not be accepted |
| Signed nonce | Alter `X-Nonce`, keep signature | HMAC fails |
| Alter timestamp | Keep nonce and signature | HMAC fails |
| Alter method | `POST` to `PUT`, keep tag | HMAC fails |
| Alter target | `mode=commit` to `mode=preview` | HMAC fails |
| Alter body | Change `amount`, keep tag | HMAC fails |
| Alter idempotency key | Keep old signature | HMAC fails |
| Duplicate nonce header | Two `X-Nonce` headers (same or different) | Reject ambiguity |
| Verbatim request replay | Resend identical nonce/timestamp/tag | HMAC may pass; store rejects |
| Two concurrent requests | Same nonce hits two API instances | Only one claim succeeds |
| Replay store timeout | Uncertain claim status | Fail closed; no business execution |
| TTL expires too early | Evict nonce while signed timestamp still valid | Test exposes replay vulnerability |
| Multi-region replication | Send same nonce across two regions | Uniqueness enforced per architectural spec |
| Key rotation | Sign with revoked key ID | Rejected |
| Retry after lost response | Sign fresh nonce, keep idempotency key | No duplicate side effects |
| HTTP client auto-retry | Library resends old headers | Caught and handled per retry policy |
| Gateway rewrite | Path/query/headers modified in transit | Canonical stays consistent or rejects |
| Valid signature, missing permission | Client signs command outside allowed scope | Authorization denies |

### 11.2 Golden vectors for the signer

When cross-testing across Java/Go/Node/Python, publish a **fixed** vector set using a test-only secret:

```text
profile: hmac-nonce-v1
algorithm: HmacSHA256
test_secret_hex: <test-key-bytes>
method: POST
raw_target: /v1/orders?mode=commit
content_type: application/json
client_id: partner-01
key_id: partner-2026-11
timestamp: <fixed-epoch-seconds>
nonce: <fixed-22-char-base64url>
idempotency_key: ORD-1024
raw_body_utf8_hex: <exact-json-bytes>
body_sha256_hex: <64-hex>
canonical_utf8_hex: <exact-bytes>
hmac_tag_hex: <64-hex>
signature_base64url: <43-char-tag>
```

**Distinguish production from test:** fixed-nonce test vectors are vital for compatibility testing. **Never use a fixed nonce in production.** Unit tests can inject a deterministic nonce source to reproduce vectors; production always uses a CSPRNG.

A test where "Java signs and the same Java canonicalizer verifies" does not prove compatibility with other SDKs. Compare canonical bytes and tags against an independent implementation.

### 11.3 Debugging HMAC mismatches involving nonces

Inspect in order:

1. Do client and server share the exact signing profile, algorithm, client ID, key ID, audience, and active secret?
2. Does `X-Nonce` actually sent match the value used when building the canonical request?
3. Was the timestamp captured too early or mutated across a proxy?
4. Did the client sign and transmit the **exact same raw JSON body bytes**? Did Content-Type acquire extra parameters outside the contract?
5. Do method, raw URI, and query at the trust boundary match the profile bytes?
6. Are canonical lines in exact order, UTF-8, LF-separated, with no trailing LF?
7. Is the tag encoded as unpadded Base64URL? Is the server decoding and comparing HMAC bytes rather than raw strings?
8. If the MAC passes yet the API still rejects, inspect the replay store, signed timestamp, key policy, and authorization.

Never log shared secrets, expected MACs, or full sensitive bodies. Log correlation ID, client ID, key ID, nonce validation outcome, error class, and safe metrics; restrict logging full nonces/signatures in production.

## 12. Practice exercises

**Exercise 1 — Put the nonce in the right place:** Write a signer that signs only method/target/body hash and attaches the nonce to the header afterward. Show how an attacker replays the request by changing the nonce. Fix it so the nonce sits inside canonical bytes **before** the HMAC step.

**Exercise 2 — Nonces within one second:** Generate 1,000 HTTP attempts sharing the same timestamp and body using `SecureRandom`. Verify distinct nonces and distinct tags, and explain why matching timestamps are not an error.

**Exercise 3 — HTTP client:** Extend `NonceSigningDemo` to send requests to a mock server you control. On the server, check for duplicate headers, rebuild canonical bytes from the real HTTP request, and prove that changing the nonce post-signing invalidates the MAC.

**Exercise 4 — Retry:** Simulate the server committing an order on the first try while the client loses the response. Create a second attempt with a fresh nonce/timestamp/tag and the same idempotency key. Design the response handling so no duplicate order is created.

**Exercise 5 — Replay store:** Design a `claimOnce(clientId, audience, nonce, ttl)` interface returning `CLAIMED`, `ALREADY_USED`, or `UNAVAILABLE`. Test two concurrent threads and simulated timeouts; prevent business execution whenever the state is uncertain.

**Exercise 6 — Key rotation:** Simulate a client transitioning from `key-old` to `key-new`. Explain why every attempt still needs a fresh nonce and why the replay namespace should not automatically partition by key ID when single-use policy spans the client.

**Exercise 7 — Proxy/gateway:** Route HTTP/1.1 and HTTP/2 through a test gateway checking URI rewrites, duplicate `X-Nonce`, body bytes, Content-Encoding, and verifier placement. Identify which hop, if any, is authorized to re-sign.

**Exercise 8 — TTL:** Given a ±300-second timestamp window, calculate the earliest and latest acceptance times for a single request. Prove why retaining a nonce for 300 seconds from first receipt is insufficient.

## 13. Self-check questions

1. Why must the nonce be generated **before** computing HMAC rather than after placing the signature in the header?
2. How does a single-use nonce differ from a timestamp, a request ID, and an idempotency key?
3. Why are a 128-bit CSPRNG and unpadded Base64URL good choices for a nonce header?
4. If two requests are signed within the same second, must their timestamps differ? What about their nonces?
5. If a client alters the nonce while keeping the old signature, how must the server respond?
6. Why can re-sending a verbatim request produce a valid HMAC yet still be rejected by the server?
7. Why can you not rely solely on a per-instance `HashSet` for anti-replay?
8. When the replay store times out, should the request proceed because the MAC already matched?
9. Why must the nonce TTL cover the full period during which the signed timestamp remains valid, especially when future timestamps are allowed?
10. On a retry after a lost response, which fields must be fresh and which must remain unchanged?
11. May an API gateway arbitrarily rewrite the `X-Nonce` value of an already-signed request?
12. When rotating shared secrets, can you skip nonce generation or skip authorization checks?
13. Does a client with a fresh nonce, valid HMAC, and valid timestamp automatically have permission to create an order for another tenant?

**Key takeaway:** Adding a nonce when signing requests means **generating a fresh random nonce for every HTTP attempt, binding that exact value into both the canonical request and signed header before computing HMAC**, and transmitting the exact signed body/method/URI. The server must reconstruct bytes from the real request, verify MAC and timestamp, **claim the nonce atomically in a replay store**, and fail safely when the store is unavailable. On retries, issue a fresh nonce/signature while preserving the idempotency key for the same business operation; key rotation, gateway canonicalization, and authorization remain independent protective layers.
