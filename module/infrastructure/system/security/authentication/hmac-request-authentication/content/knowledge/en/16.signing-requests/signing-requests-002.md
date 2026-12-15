# Initializing Mac in Java to Sign an HTTP Request with HMAC

## 1. What step is `Mac` initialization in request signing?

When authenticating HTTP requests with HMAC, the sender must compute a **Message Authentication Code (MAC)** from a **shared secret** and **canonical request bytes**. In Java, the standard API for this computation is `javax.crypto.Mac` from the **Java Cryptography Architecture (JCA)**. Before calling `update(...)` or `doFinal(...)`, the `Mac` object **must be initialized with a compatible key**.

```java
Mac mac = Mac.getInstance("HmacSHA256");
SecretKeySpec key = new SecretKeySpec(secretBytes, "HmacSHA256");
mac.init(key);
byte[] signatureBytes = mac.doFinal(canonicalRequestBytes);
```

Those four lines perform four distinct tasks:

1. `Mac.getInstance("HmacSHA256")`: selects the **MAC algorithm** and an implementation provided by a JCA provider.
2. `new SecretKeySpec(secretBytes, "HmacSHA256")`: wraps the **secret key bytes** under a compatible algorithm name.
3. `mac.init(key)`: loads the key, putting the `Mac` object into an **initialized state ready to accept data**.
4. `mac.doFinal(canonicalRequestBytes)`: computes the MAC using the loaded key and message bytes, returning the **MAC byte array**, not hex or Base64.

The **Initializing Mac** lesson belongs to the **Signing Requests** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. In this module, learners design **HMAC request authentication** with a shared secret and a canonical request containing **HTTP method, URI, signed headers, and/or body** per contract, while practicing signature verification, replay protection via timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**. Accordingly, the focus of this lesson is **properly initializing `Mac` within an HTTP signing/verification flow**, not merely computing HMAC over an arbitrary string.

### How does `Mac` differ from `MessageDigest`?

| JCA API | Input | Output | Role in request signing |
| --- | --- | --- | --- |
| `MessageDigest.getInstance("SHA-256")` | Body bytes, **no secret** | 32-byte SHA-256 digest | Computes `bodyDigest` to include in the canonical request. |
| `Mac.getInstance("HmacSHA256")` | **Secret key** and canonical request bytes | 32-byte HMAC | Authenticates the request and protects integrity of signed fields. |
| `SecretKeySpec` | Key bytes and algorithm name | `SecretKey` object | Supplies the key to `Mac.init`; by itself it **does not create a signature**. |

**Common mistake:** computing `SHA-256(secret || request)` with `MessageDigest` and calling the result HMAC. That is **not** the standard HMAC algorithm. Use `Mac` and `HmacSHA256`; JCA implements the HMAC construction internally.

## 2. State lifecycle of a `Mac` object

```mermaid
flowchart LR
    A["Select algorithm and JCA provider"] --> B["Mac.getInstance"]
    B --> C["Uninitialized Mac"]
    C --> D["SecretKeySpec / SecretKey"]
    D --> E["mac.init(key)"]
    E --> F["Initialized Mac"]
    F --> G["update or doFinal(message)"]
    G --> H["Receive MAC bytes"]
    H --> I["Mac resets to post-init state"]
    I --> G
```

Key facts to know before signing HTTP requests:

- `Mac.getInstance` **does not provide a key**. Calling `doFinal` on an uninitialized `Mac` causes a state exception.
- `mac.init(key)` is the **mandatory step that binds the secret to the algorithm**. The key must have an algorithm and key material suitable for the chosen provider.
- `mac.update(bytes)` feeds more data into the ongoing MAC calculation. `doFinal()` finishes it and returns the result. You can call `doFinal(message)` directly for a prepared message byte array.
- After `doFinal`, the object returns to the **initialized state with that key** to compute another MAC. However, **never share a single mutable `Mac` instance across threads or requests**.
- Calling `mac.reset()` clears accumulated message state but **does not select a new key**; changing keys requires `init` with the new key. Do not confuse `reset` with key rotation.
- `mac.getMacLength()` reports the MAC length for the algorithm/provider; for example, `HmacSHA256` yields **32 bytes**. The signing contract should pin **length and encoding**, never arbitrarily truncating without explicit design.

Equivalent ways to compute **a single MAC**:

```java
// Option A: pass all canonical bytes at once
byte[] a = mac.doFinal(canonicalBytes);

// Option B: when the message is large and Mac is properly reset/initialized:
mac.update(part1);
mac.update(part2);
byte[] b = mac.doFinal();
```

Both produce the same result only if `canonicalBytes` **equals** `part1 || part2` using the same secret and algorithm. Do not call `update` and then `doFinal(canonicalBytes)` unless you intentionally want the MAC of **both the updated bytes and `canonicalBytes`**.

## 3. Choosing the algorithm before initialization: server decides, not an arbitrary header

An HTTP request might declare:

```http
X-Signature-Version: hmac-http-v1
X-Key-Id: client-a-2026-11
```

Those headers are **sent by the client** and untrusted until MAC verification succeeds. The server may use them as **controlled lookup inputs**, but **never** let the client pick an arbitrary algorithm:

```java
// DO NOT DO THIS:
Mac mac = Mac.getInstance(request.getHeader("X-Algorithm"));
```

Instead, define a **fixed registry**:

| Signature version | MAC algorithm | Canonical schema | Signature encoding |
| --- | --- | --- | --- |
| `hmac-http-v1` (this lesson's profile) | `HmacSHA256` | `HMAC-HTTP-REQUEST-V1` + method/URI/headers/body digest | 64 lowercase hex characters |
| Future version | Changed only under a new contract | May change fields or normalization | Published new version rules |

Changes to canonical schema, MAC algorithm, signature encoding, or URL/header/body canonicalization must be **versioned**. The server looks up `X-Key-Id`, verifies the key is active, matches service/tenant/audience, and is **permitted to use the declared version**. On MAC mismatch, **do not fall back to weaker versions or try multiple secrets**.

The **JCA algorithm name** for this example is `"HmacSHA256"`, not `"SHA-256"`, `"SHA256"`, or a client-supplied header string. `MessageDigest.getInstance("SHA-256")` hashes the body; `Mac.getInstance("HmacSHA256")` computes the HMAC.

### JCA provider selection

`Mac.getInstance("HmacSHA256")` asks JCA to locate a provider supporting the algorithm. You may select a provider per environment policy, but **never automatically fall back to a weaker MAC** if the provider lacks HmacSHA256. Errors such as `NoSuchAlgorithmException`, `InvalidKeyException`, or provider failures must be handled **fail closed** and alerted as configuration issues.

When deploying in environments with specialized compliance requirements, use **approved providers and key management**, and run interoperability/golden-vector tests. Do not assume all providers behave identically beyond standardized specifications if code relies on provider-specific extensions.

## 4. Initializing the HMAC key properly

The input to `SecretKeySpec` is **key bytes**, not a "key name" and not a key ID string:

```java
byte[] secretBytes = ...; // Read from credential store / secret manager.
SecretKeySpec hmacKey = new SecretKeySpec(secretBytes, "HmacSHA256");
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(hmacKey);
```

Requirements to enforce:

1. **Sufficient key material entropy:** for the demo profile, provision a **32-byte** random secret from a CSPRNG or managed key provisioning system. This is an **example policy**, not a claim that HMAC-SHA256 cannot operate with shorter keys. Guessable keys (user passwords, timestamps, emails, or fixed-format strings) are unsuitable.
2. **Client and server must hold the exact same bytes:** if the key is stored as Base64, **decode Base64 into bytes before `Mac.init`**; do not use the UTF-8 bytes of the Base64 string itself.
3. **Key ID is distinct from secret:** `X-Key-Id` is used to look up the key in the store; sending the key ID in a request is normal, whereas sending the shared secret is unacceptable.
4. **Never hard-code secrets:** do not place keys in source code, Git, public configuration, logs, URLs, or bodies; use a secret manager, KMS/HSM, or appropriate credential store.
5. **Proper scoping and lifecycle:** separate secrets across tenants, services, and environments. On rotation, the new key ID points to the new secret; the old key is restricted/sunset and can be revoked immediately.
6. **Never generate a fresh random key on every verify:** if the server generates a random key instead of looking up the exact credential provisioned to the client, the signature can never match.

Generating a demo secret **for one-time credential issuance only**:

```java
import java.security.SecureRandom;
import java.util.Base64;

byte[] newSecret = new byte[32];
new SecureRandom().nextBytes(newSecret);
String secretForSecureProvisioning =
        Base64.getEncoder().encodeToString(newSecret);
// Deliver over a protected key-provisioning channel; never print/log in production.
```

Once a Base64 secret is stored in a **secret manager**:

```java
byte[] keyBytes = Base64.getDecoder().decode(storedBase64Secret);
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(keyBytes, "HmacSHA256"));
```

Use this decoding only if the **key storage format is explicitly defined as standard Base64**; if the keystore uses Base64URL or raw bytes, use the matching format. `SecretKeySpec` is a wrapper for key bytes, not a key generator, encryption function, or secret strength validator. In Java, key bytes can linger in memory; minimize copies, manage retention, and never log them. Zeroing temporary arrays where possible is only **best-effort risk reduction**, not a guarantee that every copy in the JVM has been cleared.

## 5. Building the canonical request before calling `doFinal`

A `Mac` object **has no concept of HTTP**. It receives only the exact **`byte[]` message** supplied by the application. Thus, a correct `init` step paired with a wrong canonical request still produces a bad signature, or worse, omits critical fields from protection.

Suppose the client sends:

```http
POST /v1/payments?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-a-2026-11
X-Signature-Version: hmac-http-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: Fu8VpE7PXoZbsE9ycmGoGQ
X-Signature: <64 lowercase hex chars>

{"account":"A123","amount":250000}
```

The `hmac-http-v1` signing contract below is a **custom educational example**, not default HTTP syntax. Sender and receiver agree on:

- **Method:** exact `POST`.
- **Audience/origin:** `https://api.example.test`, taken from trusted configured destination/routing; never blindly trust a sender-editable `Host` or `X-Forwarded-Host`.
- **Raw request target:** `/v1/payments?dryRun=false`. Do not reorder queries, decode `%2F`, strip segments, or normalize between signing and verification.
- **Signed header values:** `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce` with **exactly one value**, valid syntax, and no CR/LF. The adapter rejects duplicates and canonical ambiguities.
- **Body:** `SHA-256` hash over the **body bytes actually processed by the application**, after stripping HTTP transfer framing; this profile forbids `Content-Encoding`/body transforms.
- **MAC:** full-length 32-byte `HmacSHA256`, 64 lowercase hex characters; no MAC truncation.
- **Canonical framing:** lines joined by LF (`0A`), UTF-8, **no trailing LF**; prefix line is the domain separator `HMAC-HTTP-REQUEST-V1`.

Canonical message:

```text
HMAC-HTTP-REQUEST-V1
POST
https://api.example.test
/v1/payments?dryRun=false
content-type:application/json
x-key-id:client-a-2026-11
x-signature-version:hmac-http-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:Fu8VpE7PXoZbsE9ycmGoGQ
<64 lowercase hex chars of SHA-256(bodyBytes)>
```

**The last line is a placeholder only.** At runtime it must be replaced with the real digest without signing `<` or `>`. `X-Signature` **is not in the canonical text** because it is the output produced **after** `Mac.doFinal`.

Signing flow:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant K as Credential store
    participant M as JCA Mac
    participant S as HTTP server
    C->>C: Serialize body bytes once
    C->>C: Generate timestamp and fresh nonce
    C->>K: Fetch secret for key ID
    K-->>C: Secret bytes
    C->>C: SHA-256(body bytes) + canonical UTF-8 bytes
    C->>M: Mac.getInstance + init(secret)
    C->>M: doFinal(canonicalBytes)
    M-->>C: Signature bytes
    C->>S: Request + body + X-Signature
    S->>S: Recompute canonical, verify MAC, replay, authorization
```

Never sign one body snapshot and let `HttpClient` re-serialize JSON into different bytes afterward. Serialize **once**, sign over the exact bytes to be sent, and keep the URI and signed headers unchanged until transmission.

## 6. Complete Java 17 example: initializing `Mac`, signing, and verifying a request

The program below illustrates the core points:

- `newMac(secret)` selects `HmacSHA256`, creates `SecretKeySpec`, and calls **`mac.init`** before `doFinal`.
- Each sign/verify operation creates a **separate `Mac` instance**; no mutable state is shared across requests or threads.
- `canonicalBytes` computes the digest of the **body snapshot** and builds the message in the exact order.
- `sign` produces `X-Signature` from canonical bytes; `verify` recomputes the MAC and checks key/version, timestamp, and nonce.
- The demo alters the body while keeping the old signature to demonstrate integrity; re-sending with the same nonce demonstrates that a valid MAC **alone is not enough to prevent replay**.

**Example boundaries:** the HTTP adapter is assumed to have already rejected duplicate signed headers, headers containing CR/LF, body compression, request smuggling, and ambiguous paths/queries, and to provide `trustedOrigin` from trusted routing. The demo supports only **one fixed endpoint**. The mock `NonceStore` in `main` is in-memory only, **with no TTL and not shared across instances**; production must replace it with an atomic distributed store with TTL. The demo key is generated by `SecureRandom`, not fetched from a real keystore.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestMacInitializationDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "hmac-http-v1";
    private static final String PREFIX = "HMAC-HTTP-REQUEST-V1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/payments?dryRun=false";
    private static final Duration MAX_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);
    private static final HexFormat HEX = HexFormat.of();

    // Body is copied on record construction and access to prevent external mutation.
    public record Request(
            String method, String rawTarget, String trustedOrigin,
            String contentType, String keyId, String version,
            String timestamp, String nonce, byte[] body,
            String signatureHex) {
        public Request {
            body = body == null ? null : body.clone();
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record Credential(
            String keyId, byte[] secret, boolean active,
            String allowedOrigin, Set<String> allowedVersions) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public interface NonceStore {
        // Production: atomic insert-if-absent, shared, with TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    // Core step: use only the profile-mandated algorithm.
    private static Mac newMac(byte[] secret)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            // Policy: minimum 32 bytes of entropy from credential store.
            throw new IllegalArgumentException("Weak/missing HMAC secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        SecretKeySpec key = new SecretKeySpec(secret, ALGORITHM);
        mac.init(key);
        if (mac.getMacLength() != 32) {
            throw new GeneralSecurityException("Unexpected MAC length");
        }
        return mac;
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        byte[] body = r.body(); // Snapshot preserved by adapter.
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                PREFIX,
                r.method(),
                ORIGIN,
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.version(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateMac(Request r, byte[] secret)
            throws GeneralSecurityException {
        Mac mac = newMac(secret);   // getInstance + SecretKeySpec + init
        return mac.doFinal(canonicalBytes(r));
    }

    // Client: signer uses exact bytes to be sent over HTTP.
    public static Request sign(Request unsigned, byte[] secret)
            throws GeneralSecurityException {
        String signature = HEX.formatHex(calculateMac(unsigned, secret));
        return new Request(unsigned.method(), unsigned.rawTarget(),
                unsigned.trustedOrigin(), unsigned.contentType(),
                unsigned.keyId(), unsigned.version(),
                unsigned.timestamp(), unsigned.nonce(),
                unsigned.body(), signature);
    }

    // Server: key has been looked up from server-side credential store.
    public static boolean verify(
            Request r, Credential credential,
            NonceStore nonceStore, Clock clock)
            throws GeneralSecurityException {
        if (r == null || credential == null || nonceStore == null
                || clock == null || r.method() == null
                || r.rawTarget() == null || r.trustedOrigin() == null
                || r.contentType() == null || r.keyId() == null
                || r.version() == null || r.timestamp() == null
                || r.nonce() == null || r.body() == null
                || r.signatureHex() == null) return false;

        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !ORIGIN.equals(r.trustedOrigin())
                || !"application/json".equals(r.contentType())
                || !VERSION.equals(r.version())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{22,128}")
                || !r.signatureHex().matches("[0-9a-f]{64}")
                || r.body().length == 0
                || r.body().length > 1_048_576) {
            return false;
        }

        Instant issuedAt;
        try {
            issuedAt = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (issuedAt.getNano() != 0
                || !issuedAt.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), issuedAt)
                        .abs().compareTo(MAX_SKEW) > 0) return false;

        // All credential conditions come from server-side policy.
        if (!credential.active()
                || !r.keyId().equals(credential.keyId())
                || !ORIGIN.equals(credential.allowedOrigin())
                || credential.allowedVersions() == null
                || !credential.allowedVersions().contains(VERSION)) {
            return false;
        }

        byte[] expected = calculateMac(r, credential.secret());
        byte[] received = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, received)) return false;

        // Claim nonce only after MAC succeeds; do not process before claim finishes.
        return nonceStore.claim(r.keyId(), r.nonce(), NONCE_TTL);
        // After true: business handler MUST STILL enforce resource authorization.
    }

    public static void main(String[] args) throws Exception {
        // Demo provisioning of 32 random bytes; never print secret to logs.
        byte[] secret = new byte[32];
        SecureRandom rng = new SecureRandom();
        rng.nextBytes(secret);
        Credential credential = new Credential("client-a-2026-11",
                secret, true, ORIGIN, Set.of(VERSION));

        // Real timestamp, fresh 24-byte random nonce.
        byte[] nonceBytes = new byte[24];
        rng.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = Instant.now()
                .truncatedTo(ChronoUnit.SECONDS).toString();

        byte[] body = (
                "{\"account\":\"A123\",\"amount\":250000}")
                .getBytes(StandardCharsets.UTF_8);
        Request unsigned = new Request("POST", TARGET, ORIGIN,
                "application/json", credential.keyId(), VERSION,
                timestamp, nonce, body, "");
        Request signed = sign(unsigned, secret);

        // In-memory test only, no TTL, not for production use.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore demoNonces = (id, n, ttl) -> seen.add(id + ":" + n);

        // Tamper: keep old MAC, alter body bytes.
        Request tampered = new Request(signed.method(),
                signed.rawTarget(), signed.trustedOrigin(),
                signed.contentType(), signed.keyId(), signed.version(),
                signed.timestamp(), signed.nonce(),
                "{\"account\":\"A123\",\"amount\":900000}"
                    .getBytes(StandardCharsets.UTF_8),
                signed.signatureHex());
        System.out.println("Tampered accepted? "
                + verify(tampered, credential, demoNonces,
                        Clock.systemUTC())); // false
        System.out.println("Original accepted? "
                + verify(signed, credential, demoNonces,
                        Clock.systemUTC())); // true
        System.out.println("Replay accepted? "
                + verify(signed, credential, demoNonces,
                        Clock.systemUTC())); // false
    }
}
```

### Analyzing the key initialization lines

<escape>In</escape> `newMac`:

```java
Mac mac = Mac.getInstance(ALGORITHM);
SecretKeySpec key = new SecretKeySpec(secret, ALGORITHM);
mac.init(key);
```

- `ALGORITHM` is a constant determined by the **server's signature profile**, not an arbitrary value from the HTTP caller.
- `secret` must be the **actual key bytes** from the credential whose key ID is verified against policy. Different requests may have different secrets due to tenant isolation or key rotation.
- `Mac.init` prepares internal state for **one key**. Never replace the secret with `keyId.getBytes(UTF_8)`; the key ID is a public identifier, not a secret.
- `mac.getMacLength() == 32` checks the expectation of the `HmacSHA256` profile. This check does not replace policy on secret length and entropy.
- `mac.doFinal(canonicalBytes(r))` computes the MAC over **bytes reconstructed by the application from the request**, never trusting a canonical string sent directly by the client and re-signing it.
- `HexFormat.of().formatHex(...)` produces lowercase hex by default. Switching to Base64 or uppercase hex without updating the contract causes the verifier to properly reject it.

**Demo limitations:** it accepts a pre-looked-up `Credential` and a `Request` already checked by the HTTP adapter. A real backend must **count/reject duplicate signed headers**, prevent parser ambiguity, bound body size before buffering in memory, establish trusted raw URI/authority, and fail closed if the secret store or nonce store errors. All of those steps must occur before any business handler causes side effects.

## 7. Testing `Mac.getInstance` / `Mac.init` independently with a test vector

Before debugging canonical HTTP requests, prove that your **HMAC implementation** works correctly on an independent vector. Below is the HMAC-SHA256 test case with a **20-byte `0x0b` key** and ASCII message `Hi There`, which has a standard expected output:

```text
key:    0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b
input:  "Hi There" (8 ASCII bytes)
HMAC-SHA256:
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Standalone run:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class MacInitializationVector {
    public static void main(String[] args) throws Exception {
        byte[] vectorKey = new byte[20];
        Arrays.fill(vectorKey, (byte) 0x0b);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(vectorKey, "HmacSHA256"));
        byte[] result = mac.doFinal(
                "Hi There".getBytes(StandardCharsets.US_ASCII));

        String actual = HexFormat.of().formatHex(result);
        String expected =
                "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da"
                + "726e9376c2e32cff7";
        if (!expected.equals(actual)) {
            throw new AssertionError("HMAC-SHA256 vector mismatch");
        }
        System.out.println("HMAC-SHA256 vector PASS");
    }
}
```

**Why does the test vector use 20 bytes while the HTTP profile requires a 32-byte secret?** This vector checks the **algorithm** and `Mac` API; HMAC-SHA256 can still be computed with shorter keys. Requiring **at least 32 random bytes** is a **new-key provisioning policy** in the illustrative HTTP contract. Never use a test vector as a production credential.

If the test vector above fails, check the algorithm name, message encoding, key bytes, and JCA provider before investigating HTTP URI/query/body. If the vector PASSES yet HTTP signatures still mismatch, the cause is most likely **canonical request, charset, signed headers, body bytes, or secret mapping**, not the HMAC operation itself.

### When should you use `update` instead of `doFinal(message)`?

For short canonical messages, `doFinal(canonicalBytes)` is clear and less error-prone. If a message is assembled from multiple byte buffers, you can use:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
mac.update(prefixBytes);
mac.update(methodBytes);
mac.update(delimiterBytes);
mac.update(pathBytes);
byte[] signature = mac.doFinal();
```

In that case, the code is responsible for ensuring **bytes are concatenated in order** matching the contract: `prefixBytes || methodBytes || delimiterBytes || pathBytes` must equal `canonicalBytes` exactly. Every field must have **unambiguous delimiters/lengths**, otherwise two concatenations could yield the same byte stream despite different field boundaries. For this lesson, prefer building explicit canonical UTF-8 bytes and calling `doFinal` once.

If you need to hash a large body, stream chunks into **`MessageDigest` for the body**, store the body in a protected snapshot/buffer, and then put the **computed hex digest** into the canonical HMAC. **Never spontaneously call `mac.update(bodyChunk)` alongside a canonical request already defined to contain a body digest**; doing so creates a **different signing protocol**.

## 8. Lifecycle, thread safety, and performance of `Mac`

### A `Mac` object is not a singleton for all requests

A seemingly efficient but broken design:

```java
// Wrong: a mutable Mac shared across concurrent requests.
static final Mac SHARED_MAC = createAndInitSomehow();

byte[] sign(byte[] request) {
    return SHARED_MAC.doFinal(request);
}
```

`Mac` accumulates state across `update` and `doFinal`, and can be re-initialized with another key. It carries **no general thread-safety guarantee**. Two requests can interleave calls and compute a MAC from corrupted state, or one request can accidentally use another tenant's key.

Appropriate choices:

- **One fresh `Mac` per request:** `getInstance` → `init` → `doFinal`. This is the approach chosen in the demo—easy to audit and avoids shared mutable state.
- **Controlled optimization:** you may cache factory/config or pool per key/provider when backed by measurements, but must prevent concurrent instance sharing, guarantee proper reset/init with the right key, avoid stale keys after rotation, and manage secret lifetimes. Optimize only with real benchmarks.
- **Never hold a global `static` `Mac`** across all users/tenants. `Mac.reset()` does not change the secret; `reset` cannot substitute for `init(newKey)`.

If a server must verify tens of thousands of requests per second, performance also depends on **HMAC, canonical request construction, body reading, secret lookup, distributed nonce store, and JSON parsing**. Optimizing `Mac.getInstance` in isolation while ignoring key policy or concurrency undermines security faster than it improves throughput.

### How do client and server produce the same `Mac`?

Here is the side-by-side comparison:

```text
Client                                        Server
------                                        ------
Key ID -> secretBytes             Key ID -> credential store -> secretBytes
signature version -> HmacSHA256   signature version -> allowed profile
body bytes -> SHA-256(body)        actual body bytes -> SHA-256(body)
method/URI/headers -> canonical   actual method/URI/headers -> canonical
Mac.getInstance("HmacSHA256")      Mac.getInstance("HmacSHA256")
mac.init(secretBytes)              mac.init(secretBytes)
doFinal(canonicalBytes)            doFinal(canonicalBytes)
send lowercase hex                 decode lowercase hex + compare bytes
                                             |
                                             v
                                   timestamp/nonce + authorization
```

Using the same algorithm with a different secret, different charset, missing LF, altered path/query, modified body, or wrong signature version will yield a different MAC. To debug, first compare **canonical bytes in golden fixture tests**; never log shared secrets or real user payloads.

## 9. Common `Mac` initialization mistakes and how to handle them

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Calling `doFinal` before `init`. | State exception or no valid MAC. | Always `getInstance` → `init(key)` → `doFinal(message)`. |
| Calling `Mac.getInstance("SHA-256")`. | `NoSuchAlgorithmException` or wrong primitive selected. | Use `HmacSHA256`; `SHA-256` is for `MessageDigest` only. |
| Creating `SecretKeySpec` from UTF-8 of Base64 secret. | Client and server get different key bytes. | Decode Base64 to raw secret bytes before `init`. |
| Using `X-Key-Id` as the secret. | Public data; signatures can be forged. | Key ID is only for lookup; fetch secret from credential store. |
| Missing/wrong or revoked key. | HMAC mismatch or credential blocked. | Check key status, tenant, route, version; rotate/revoke per policy. |
| Taking algorithm from client-chosen header. | Downgrade or configuration abuse. | Map signature version from a fixed registry; allowlist per credential. |
| Reusing `Mac` across threads. | Intermittent signatures, interleaved state/keys. | Create a separate instance per calculation, or pool safely per policy. |
| Unintended `update` before `doFinal(message)`. | MAC covers old bytes **and** new message. | Build message once or manage state; `reset` properly. |
| Comparing hex signatures with normal string equality. | Does not follow safe MAC comparison patterns. | Decode exact encoding/length; use `MessageDigest.isEqual` on bytes. |
| Truncating HMAC to a few bytes or switching to uppercase hex. | Signature violates profile, or weakens protection if truncated too short. | Use full 32-byte MAC, lowercase hex per contract; truncate only if explicitly designed/reviewed. |
| Signing `body.toString()` or `Map.toString()`. | Bytes are not the actual HTTP payload sent. | Serialize once, sign the final byte snapshot. |
| Proxy alters path, headers, or decompresses body. | Canonical mismatch even with correct `Mac.init`. | Pin contract and verification boundary before/after gateway. |
| Signed header appears twice. | Verifier and handler may pick different values. | Reject duplicate signed headers before canonicalization. |
| Nonce not checked. | Valid HMAC yet old requests can be replayed. | Sign timestamp/nonce, check freshness, and claim nonce atomically. |
| Provider, keystore, or nonce store fails. | Cannot verify safely. | **Fail closed**; never skip HMAC or replay checks to let a request succeed. |

### Exception handling must not "fail open"

In Java, exceptions related to `Mac` or credentials must route into a **safe request-rejection** path:

```java
try {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
    byte[] macBytes = mac.doFinal(canonicalBytes);
    // Continue to MAC comparison, nonce check, and authorization.
} catch (java.security.GeneralSecurityException
         | IllegalArgumentException ex) {
    // Log error category/trace ID; never log secret or raw body.
    // Request is rejected or returns service error per policy; DO NOT accept.
    throw new IllegalStateException("HMAC verification unavailable", ex);
}
```

The example code chooses to throw an exception for the HTTP layer to handle; a real system must translate errors consistently with its API contract and avoid leaking whether an `X-Key-Id` exists. Distinguish malformed syntax, invalid signature, keystore errors, and missing permissions for operations/monitoring without **exposing sensitive cryptographic details to the caller**.

## 10. Impact of HTTP gateways, replay, and key rotation on `init`

```mermaid
flowchart TD
    A["HTTP request arrives at ingress"] --> B["Validate parsing, target, headers, body size"]
    B --> C{"Valid key ID, version, route?"}
    C -->|No| R["Reject"]
    C -->|Yes| D["Look up secret in credential store"]
    D --> E["Build canonical request from actually received bytes"]
    E --> F["Mac.getInstance -> SecretKeySpec -> init"]
    F --> G["doFinal(canonicalBytes) and compare"]
    G --> H{"MAC matches?"}
    H -->|No| R
    H -->|Yes| I["Check timestamp and atomic nonce claim"]
    I --> J{"Fresh and not replayed?"}
    J -->|No| R
    J -->|Yes| K["Authorization + business handler"]
```

**Gateways and proxies:** `Mac.init` handles only the algorithm and key; it is **unaware** if a gateway sorted query parameters, rewrote the path, merged signed headers, or altered the body. If the verifier builds the canonical request from transformed data while the client signed the original data, signatures will differ. Test through the gateway and ensure **the data processed by the handler is the exact data that was verified**.

**Replay:** signing `X-Timestamp` and `X-Nonce` only prevents those two fields from being altered without breaking the MAC. A **verbatim** old request still carries the same MAC. The server must check the timestamp within a window (e.g., ±5 minutes) and call `nonceStore.claim(keyId, nonce)` using **atomic insert-if-absent** on shared storage. If the nonce has already been used, reject even when the MAC is valid. With a ±5-minute window, the ~11-minute TTL in the demo retains the nonce for nearly the maximum 10 minutes after first arrival; real systems must account for clock skew and configure accordingly.

**Key rotation:** after provisioning a new secret, the client picks the **new key ID**, and the server must look up the matching secret and call `mac.init(newKey)` on a **new instance**. Calling `reset()` on an instance loaded with the old key **does not** switch to the new key. During transition periods, policy may permit two distinct key IDs, but **never brute-force a list of keys** to rescue a request with a bad signature. Revoked keys must be blocked even if the HMAC math still computes cleanly.

**Authorization:** a valid MAC proves only that **the caller holds the corresponding shared secret** and that the signed fields retained integrity. It does not grant permission for an account/tenant or validate business transactions. After `verify`, you must still enforce authorization, quotas, idempotency, business validation, and use HTTPS/TLS to encrypt traffic and authenticate the server.

## 11. Test matrix for `Mac` initialization and request signing

To isolate JCA errors from HTTP errors, build two test groups: standalone **cryptographic fixtures** and **canonical HTTP request fixtures** containing full canonical bytes, body bytes, test secret, header values, and expected MAC.

| Test | Expected result |
| --- | --- |
| HMAC-SHA256 vector with 20-byte `0x0b` key, message `Hi There`. | Matches `b0344c61...` test vector from section 7. |
| `newMac` with 32-byte secret meeting entropy/policy. | `init` succeeds; `getMacLength() == 32`. |
| `newMac` with `null` or 0-byte secret. | Rejected; no MAC computed with an empty key. |
| `newMac` with 20-byte secret under demo HTTP profile. | Rejected by the **32-byte policy**, even though shorter HMAC vectors can run. |
| `Mac.doFinal` before `init` is called. | State error; no valid signature produced. |
| MAC computed with real key bytes vs UTF-8 of corresponding Base64 string. | Two different MACs; only raw secret bytes from the contract encoding are accepted. |
| Switching `HmacSHA256` to `HmacSHA512` without changing profile. | Verifier rejects due to wrong algorithm/length for the version. |
| Separate `Mac` instances for two concurrent requests. | No shared mutable state; signatures computed independently. |
| `update(part1)`, `update(part2)`, `doFinal()` vs `doFinal(part1 || part2)`. | Identical MAC if bytes and secret match. |
| Valid signature over exact canonical HTTP bytes. | MAC matches; proceeds to freshness, nonce, and authorization checks. |
| Modify one body byte or amount while keeping MAC. | MAC mismatch. |
| Alter path `/v1/payments`, query `dryRun`, or method `POST`. | Rejected due to contract violation or MAC mismatch. |
| Add or change JSON whitespace after client signs. | Body digest changes; old MAC fails. |
| Duplicate signed header or syntax violating contract. | HTTP adapter rejects before passing to `Mac`. |
| Swap `X-Key-Id` to another key or a revoked key. | Rejected by key lookup/scope and HMAC/policy. |
| Change only `X-Signature-Version` to an older version. | Rejected; no algorithm/canonical schema fallback. |
| Properly signed request with expired timestamp. | Rejected by freshness check. |
| Properly signed request re-sent with an old nonce. | MAC may still match, but nonce store rejects. |
| Valid MAC, caller lacks permission on account. | Authorization denies. |
| Gateway rewrites path/query, compresses/decompresses body, or alters signed header. | End-to-end test detects mismatch or inconsistent processed data. |
| KMS, JCA provider, or nonce store errors. | **Fail closed** and safely log the error. |

### Practice exercises

1. Create a `Mac` via `Mac.getInstance("HmacSHA256")` and attempt `doFinal` **before** `init`. Observe the exception and fix it using `SecretKeySpec`.
2. Read a **32-byte** test secret encoded as Base64 and decode it into bytes. Try signing with the UTF-8 bytes of the Base64 string to confirm the difference.
3. Run the `Hi There` test vector to verify the HMAC-SHA256 implementation independently of HTTP; explain why the 20-byte vector does not invalidate the profile's 32-byte key policy.
4. Using `HmacRequestMacInitializationDemo`, print the **hex of canonical bytes in a test environment** and compare against a fixed fixture. Mutate method, URI, `Content-Type`, and one body byte.
5. Let two worker threads share **one mutable `Mac` instance** in a controlled unit test, then fix it so each thread/request gets its own instance. Never use shared mutable MAC in production.
6. Simulate rotation: provision a new key ID with a new secret, sign with the old key, and verify with the new key. Explain why `mac.reset()` cannot replace `mac.init(newKey)`.
7. Send a request with the same timestamp and nonce twice. Distinguish **MAC verification**, **replay protection**, and **authorization**.
8. Route a request through a gateway that performs path rewriting or header normalization; record canonical bytes at client/ingress/backend using **non-sensitive test fixtures** and pinpoint which hop introduces divergence.

## 12. Pre-deployment checklist

- [ ] Signature version maps **statically** to `HmacSHA256`, canonical schema, MAC encoding/length, and key policy.
- [ ] Secrets are provisioned from a CSPRNG/credential store with sufficient entropy; key bytes are decoded in the right format, never confusing `X-Key-Id` with the secret.
- [ ] Every sign/verify operation calls `Mac.getInstance`, creates `SecretKeySpec`, calls **`mac.init(key)`**, and then `doFinal(canonicalBytes)`; never use a custom hash instead of HMAC.
- [ ] No concurrent sharing of mutable `Mac` instances, and no stale keys after rotation; `reset` does not change keys.
- [ ] Canonical request binds method, raw target/URI, audience, signed headers, body digest, timestamp, nonce, and version per contract.
- [ ] Body is serialized **once**; sign the exact bytes transmitted and verify the exact snapshot the handler will process.
- [ ] HTTP adapter blocks duplicate signed headers, ambiguous parsing, unagreed path/query rewrites, and out-of-contract content transformations.
- [ ] `Mac.doFinal` returns a byte array; signature format and length are validated, and MAC bytes are compared using an appropriate byte comparison function.
- [ ] Verifier selects key/profile via server allowlist; never tries multiple keys or downgrades on signature mismatch.
- [ ] Timestamp is signed and validated; nonce is signed and claimed atomically on shared storage with an appropriate TTL.
- [ ] Provider, key lookup, and nonce store errors **fail closed**; logs must not contain secrets or sensitive bodies.
- [ ] HMAC authenticates credentials and integrity, **never replacing authorization** or HTTPS/TLS server identity.
- [ ] Independent JCA test vectors, golden HTTP fixtures, and negative tests cover gateways, key rotation, replay, and concurrency.

**Key takeaway:** Proper `Mac` initialization means **selecting the algorithm mandated by the signature profile, loading the exact secret bytes, creating `SecretKeySpec`, and calling `mac.init(key)` before `doFinal(canonicalRequestBytes)`**. The `Mac` object does not understand HTTP and must not be shared mutably across requests. Getting the algorithm right is still not enough: canonical request, body snapshot, key scope, timestamp/nonce, gateway behavior, and authorization must all align so the signature protects the actual operation executed.
