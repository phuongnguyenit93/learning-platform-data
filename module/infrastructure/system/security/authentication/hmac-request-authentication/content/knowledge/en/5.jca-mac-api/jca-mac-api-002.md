# Mac.getInstance in JCA: Selecting the HMAC Engine for HTTP Request Authentication

> **Chapter:** JCA Mac API  
> **Topic:** Mac.getInstance  
> **Module Scope:** Authenticating HTTP requests with HMAC using a shared secret and a canonical request containing method, URI, headers, or body per a signing contract. This lesson focuses on the `Mac.getInstance` API in Java, connecting it to signature verification, replay protection with timestamp/nonce, key rotation, proxies/gateways, and the boundary between authentication and authorization.

## 1. What Is Mac.getInstance?

A **MAC (Message Authentication Code)** is a value computed from a message and a secret key. **HMAC** is a family of MACs based on cryptographic hash functions; a common choice for API systems is **HMAC-SHA-256**. In HMAC request authentication, the client and server share a **shared secret**. The client signs the canonical request; the server recomputes the HMAC from the same secret and canonical bytes to verify the authenticity and integrity of the signed data.

Java provides the **javax.crypto.Mac** engine in JCA/JCE (Java Cryptography Architecture / Java Cryptography Extension). The static method **Mac.getInstance** asks the Java runtime for an implementation of a specific MAC algorithm.

~~~java
import javax.crypto.Mac;

Mac mac = Mac.getInstance("HmacSHA256");
~~~

This call **does not generate a key**, **does not load a shared secret**, and **does not compute an HMAC**. It only creates an engine object that can be initialized with a key:

~~~mermaid
flowchart TD
    A["Algorithm name: HmacSHA256"] --> B["Mac.getInstance"]
    B --> C["JCA searches security providers for implementation"]
    C --> D["Mac engine, no secret yet"]
    D --> E["mac.init(secretKey)"]
    E --> F["mac.update(bytes) or mac.doFinal(bytes)"]
    F --> G["HMAC tag, typically 32 bytes"]
    G --> H["Receiver compares against tag in HTTP request"]
~~~

An HMAC value proves that the tag creator possessed the secret and that **the signed components** were not modified. HMAC **does not encrypt** data, **does not automatically prevent request replay**, and **does not decide access permissions**.

### 1.1. Do Not Confuse Mac with Other Cryptographic APIs

| Java API | Responsibility | Role in HTTP HMAC |
|---|---|---|
| MessageDigest.getInstance("SHA-256") | Computes an unkeyed hash | Hashes raw body before placing digest into canonical request |
| **Mac.getInstance("HmacSHA256")** | Computes a keyed message authentication code | **Signs and verifies HMAC** |
| Signature.getInstance("SHA256withRSA") | Digital signature with asymmetric keys | Different protocol, uses private/public keys |
| Cipher.getInstance(...) | Encryption or decryption | Does not substitute for HMAC authentication |
| TLS/HTTPS | Protects the transport connection | Still needed alongside HMAC |

A SHA-256 hash of the body is not enough to prove identity: an attacker can modify the body and recompute the hash. HMAC incorporates the secret into verification in a standardized construction.

## 2. Three Overloads of Mac.getInstance

In Java, `Mac` belongs to the **javax.crypto** package, even when the application uses Java 17+ and Jakarta Servlet. JCA provides the following overloads:

~~~java
public static Mac getInstance(String algorithm)
        throws NoSuchAlgorithmException;

public static Mac getInstance(String algorithm, String provider)
        throws NoSuchAlgorithmException, NoSuchProviderException;

public static Mac getInstance(String algorithm, Provider provider)
        throws NoSuchAlgorithmException;
~~~

| Overload | Meaning | When to Choose? |
|---|---|---|
| getInstance(algorithm) | Searches for an implementation across runtime-configured providers | **Default preference** |
| getInstance(algorithm, providerName) | Specifies a provider by its registered name | When a specific provider is required |
| getInstance(algorithm, providerObject) | Specifies a Provider object directly | When integrating with a dedicated/HSM provider |

Example:

~~~java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Mac;

// Selected from runtime configuration.
Mac automatic = Mac.getInstance("HmacSHA256");

// Example only works if SunJCE is present in the runtime.
Mac byName = Mac.getInstance("HmacSHA256", "SunJCE");

Provider p = Security.getProvider("SunJCE");
if (p == null) {
    throw new IllegalStateException("Security provider is not registered");
}
Mac byObject = Mac.getInstance("HmacSHA256", p);
~~~

The name **SunJCE** is commonly available in many OpenJDK or Oracle JDK distributions, but is **not guaranteed** in every runtime. Environments using HSMs, PKCS#11, or special compliance configurations may require a different provider. Verify that the provider exists and supports the algorithm before pinning it.

### 2.1. Algorithm Names Are a Cross-System Contract

Common algorithm names in JCA:

~~~text
HmacSHA256      -> Mac (HMAC-SHA-256)
SHA-256         -> MessageDigest (SHA-256)
SHA256withRSA   -> Signature (asymmetric digital signature)
~~~

Do not call `Mac.getInstance("SHA-256")` and treat it as HMAC; nor should you invent HMAC by concatenating the secret with the body and hashing. Explicitly choosing an HMAC algorithm, such as **HmacSHA256**, is part of the signing contract.

Do not let the client choose an arbitrary algorithm:

~~~java
// Design flaw: caller chooses the algorithm.
Mac unsafe = Mac.getInstance(request.getHeader("X-Algorithm"));

// Correct for the illustrative hmac-v1 contract:
Mac approved = Mac.getInstance("HmacSHA256");
~~~

If the protocol has multiple versions, the server must map **approved version → allowed algorithm and policy**, guard against downgrade attacks, and never silently fall back to a weaker algorithm.

### 2.2. Possible Errors

| Case | Exception/Symptom | How to Handle |
|---|---|---|
| Provider does not support algorithm | NoSuchAlgorithmException | Configuration/runtime capability error; check at startup |
| Provider name is not registered | NoSuchProviderException | Check provider configuration and installation |
| Provider with that name exists but lacks requested algorithm | NoSuchAlgorithmException | Use an approved provider/algorithm |
| Empty provider name or null Provider argument | Argument error, typically IllegalArgumentException | Validate configuration before calling |
| Calling update or doFinal before init | IllegalStateException | Initialize Mac with a valid key |
| init receives a key rejected by the provider | InvalidKeyException | Check key type and algorithm compatibility |

A missing algorithm or provider error is **not** evidence that the client's request is forged. It is a configuration or infrastructure error that should be observed and handled; never bypass authentication or silently fall back to another algorithm.

## 3. JCA Providers and Implementation Selection

The **Engine class** defines the consistent API, while the **security provider** supplies the concrete implementation. A JVM can register multiple providers in priority order; a provider may use pure Java software, native libraries, or cryptographic hardware.

~~~mermaid
flowchart LR
    A["Application: Mac.getInstance"] --> B["JCA/JCE provider lookup"]
    B --> C["Provider A: supports HmacSHA256"]
    B --> D["Provider B: supports HmacSHA256"]
    B -.-> E["Provider C: unsupported"]
    C --> F["Mac engine"]
    D --> F
    F --> G["init with permitted key"]
~~~

When no provider is pinned, JCA uses the provider list according to runtime configuration and compatibility rules. Some implementations may **defer provider selection** until `init` to inspect the key type. To confirm the actual provider in use, call `getProvider` **after `init`**:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));

String algorithm = mac.getAlgorithm();
String actualProvider = mac.getProvider().getName();
int macLength = mac.getMacLength(); // Full HMAC-SHA-256 is typically 32 bytes.
~~~

You can inspect registered providers and available MAC algorithms:

~~~java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    System.out.println(provider.getName());
}
System.out.println(Security.getAlgorithms("Mac"));
~~~

Listing an algorithm does not guarantee every key type will be accepted. When using a specialized provider, test the full sequence **getInstance → init with the real key type → compute a test vector**. Two compliant HMAC-SHA-256 providers must produce the exact same tag for the same key bytes and message bytes, even if performance and key management mechanisms differ.

## 4. Lifecycle of a Mac Object

A `Mac` object holds **internal state**:

| Step/API | Function | Notes |
|---|---|---|
| Mac.getInstance(...) | Creates engine | No secret yet |
| mac.init(SecretKey) | Sets the key | Mandatory before processing messages |
| mac.update(byte[]) | Feeds data incrementally | Must preserve exact byte order |
| mac.update(ByteBuffer) | Feeds data from buffer | Watch buffer position and limit |
| mac.doFinal() | Finalizes and returns tag from fed data | Afterward, returns to the post-`init` state |
| mac.doFinal(byte[]) | Feeds message and returns tag in one call | Suitable for short canonical requests |
| mac.reset() | Clears incomplete message from MAC state | **Does not change the key** and does not erase the secret from the engine |
| mac.getMacLength() | Returns MAC size in bytes | For full HMAC-SHA-256, typically 32 |
| mac.getProvider() | Reports the provider actually used | Check after `init` if confirmation is needed |

Both calling styles below produce the same tag given the same key and exact same byte order:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] data = "POST\n/v1/payments".getBytes(StandardCharsets.UTF_8);

Mac once = Mac.getInstance("HmacSHA256");
once.init(new SecretKeySpec(secret, "HmacSHA256"));
byte[] tag1 = once.doFinal(data);

Mac streamed = Mac.getInstance("HmacSHA256");
streamed.init(new SecretKeySpec(secret, "HmacSHA256"));
streamed.update("POST\n".getBytes(StandardCharsets.UTF_8));
streamed.update("/v1/payments".getBytes(StandardCharsets.UTF_8));
byte[] tag2 = streamed.doFinal();

boolean equal = MessageDigest.isEqual(tag1, tag2);
~~~

The **secret** variable in the example is a pre-provisioned key byte array. Using `update` is helpful for multi-part data; calling `doFinal(message)` is simpler when canonical bytes are already assembled.

### 4.1. Do Not Share a Mac Across Threads

A `Mac` instance must not be assumed to be thread-safe. Sharing a static field creates the risk of requests interleaving `init/update/doFinal`:

~~~java
// ANTI-PATTERN: do not share a stateful engine like this.
static final Mac GLOBAL = Mac.getInstance("HmacSHA256");
// Thread A: GLOBAL.init(keyA); GLOBAL.update(messageA)
// Thread B: GLOBAL.init(keyB); GLOBAL.update(messageB)
// Thread A: GLOBAL.doFinal() -> state no longer corresponds to A.
~~~

The easiest approach to verify is to **create a fresh Mac for every sign or verify operation**. If pooling or `ThreadLocal` is needed for performance, design the lifecycle carefully so keys/bytes never leak across clients or tenants; only optimize after actual measurement.

## 5. Java 17 Lab: RFC 4231 Test Vector

An independent way to verify correctness is to use the public test vector from **RFC 4231, test case 2**:

~~~text
Key             : Jefe
Data            : what do ya want for nothing?
HMAC-SHA-256 hex: 5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843
~~~

The key **Jefe** is solely for the test vector, **not a production secret**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MacGetInstanceDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        byte[] key = "Jefe".getBytes(StandardCharsets.UTF_8);
        byte[] input = "what do ya want for nothing?"
                .getBytes(StandardCharsets.UTF_8);
        byte[] expected = HexFormat.of().parseHex(
                "5bdcc146bf60754e6a042426089575c75"
              + "a003f089d2739839dec58b964ec3843");

        // 1. Select HMAC-SHA-256 from security provider.
        Mac mac = Mac.getInstance("HmacSHA256");

        // 2. Initialize engine with test key.
        mac.init(new SecretKeySpec(key, "HmacSHA256"));

        // 3. Compute HMAC over exact message bytes.
        byte[] actual = mac.doFinal(input);

        // 4. Compare against reference test vector.
        if (!MessageDigest.isEqual(expected, actual)) {
            throw new AssertionError("HMAC does not match RFC 4231");
        }

        System.out.println("RFC 4231: PASS");
        System.out.println("Algorithm: " + mac.getAlgorithm());
        System.out.println("Provider: " + mac.getProvider().getName());
        System.out.println("Tag length: " + mac.getMacLength());
    }
}
~~~

Put the code into **MacGetInstanceDemo.java** and run:

~~~bash
javac MacGetInstanceDemo.java
java MacGetInstanceDemo
~~~

Expected output includes **RFC 4231: PASS** and a tag length of 32 bytes; the provider name depends on your JVM. This example only verifies JCA/HMAC and does not implement HTTP signatures, replay protection, or authorization.

## 6. SecretKeySpec, Key Generation, and Rotation

**SecretKeySpec** is a wrapper for key bytes; it does not create entropy or generate a new secret. A server-to-server HMAC API should use a strong secret, such as **32 bytes from a CSPRNG**, protected by a vault/KMS:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

byte[] secret = new byte[32];
new SecureRandom().nextBytes(secret); // 256 random bits.

// Encoding is only for provisioning over a secure channel; adds no entropy.
String encoded = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(secret);
~~~

Never derive a secret from a client ID, timestamp, memorable string, or weak pseudorandom source. Never log secrets or place them in URLs, source code, frontends, or request headers. The **X-Key-Id** identifier is a selector used to locate the key; the actual secret must be fetched by the server from a key store scoped to the principal and audience.

Some providers/HSMs do not allow exporting raw keys and provide a specialized `SecretKey` object instead. In those cases, `init` must receive the provider-managed key type directly; do not force raw byte extraction just to construct a `SecretKeySpec`.

### 6.1. Using Multiple Key IDs

| Key ID | Status | Should Receiver Verify? |
|---|---|---|
| key-2026-11 | ACTIVE | Yes |
| key-2026-10 | VERIFY_ONLY during transition window | Yes, until approved expiration |
| key-2026-09 | REVOKED | No |

The receiver looks up the exact **(clientId, keyId, audience)** record, verifies status and validity period, then creates a `Mac` and calls **init with that record's key**. Calling `reset` does not rotate or change keys. If a secret shows signs of compromise or guessing, revoke it promptly and provision a fresh independent secret; do not keep overlap windows open indefinitely.

## 7. Input Fed to Mac Must Be the Canonical HTTP Request

Java `Mac` operates strictly on bytes. Two HTTP requests with nearly identical semantics but different bytes produce two different signatures:

~~~text
/v1/orders?a=1&b=2    != /v1/orders?b=2&a=1
/v1/a%2Fb             != /v1/a/b
{"a":1,"b":2}          != {"b":2,"a":1}
~~~

Sender and receiver must agree on a **signing contract**: method, raw URI, signed headers, body digest, timestamp/nonce format, field ordering, encoding, and delimiters. If the contract signs the raw body, do not parse JSON and re-serialize it before hashing.

### 7.1. Illustrative Contract hmac-v1

This contract is for learning purposes and is **not a mandatory HTTP HMAC standard**.

| Component | Rule |
|---|---|
| Version | First line `hmac-v1` |
| Method | HTTP method token, e.g., `POST` |
| URI | Encoded path + raw query, preserving order and percent-encoding |
| Content-Type | Single header; trimmed and lowercased with `Locale.ROOT`; empty string if absent |
| X-Client-Id | Client identifier, included in signed content |
| X-Key-Id | Key version, included in signed content |
| X-Timestamp | Unix epoch seconds in canonical decimal form |
| X-Nonce | Unpadded Base64URL of 16–32 CSPRNG bytes |
| Body | SHA-256 of raw body bytes, lowercase hex |
| Separator | LF between each line, no trailing LF |
| Transmitted Tag | 32-byte HMAC-SHA-256 encoded as unpadded Base64URL in `X-Signature` |

Illustrative request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: nQdcX9lzC_vPV-ia1O2-AQ
X-Signature: <hmac-base64url>

{"orderId":"o-123","amount":150000}
~~~

Canonical string before passing to `Mac`:

~~~text
hmac-v1
POST
/v1/payments?currency=VND
application/json
merchant-17
key-2026-11
1795824000
nQdcX9lzC_vPV-ia1O2-AQ
<sha256-hex-of-raw-body>
~~~

Angle-bracketed expressions are **illustrative placeholders**, not actual signatures or digests. The secret is never sent in the request.

### 7.2. Java 17: Feeding Canonical Bytes into Mac

This is the **cryptographic core**, not a complete HTTP authentication filter. The HTTP adapter must validate duplicate headers, body size, valid raw target, nonce/timestamp, and key record before calling it.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HttpHmacV1 {
    private HttpHmacV1() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {}

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null || r.rawBody() == null) {
            throw new IllegalArgumentException("Invalid request/body");
        }
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));
        String ct = r.contentType() == null ? ""
                : line(r.contentType()).trim().toLowerCase(Locale.ROOT);
        String canonical = String.join("\n",
                "hmac-v1",
                line(r.method()),
                line(r.rawTarget()),
                ct,
                line(r.clientId()),
                line(r.keyId()),
                line(r.timestamp()),
                line(r.nonce()),
                bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || canonical == null) {
            throw new IllegalArgumentException("Invalid secret/message");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(r)));
    }

    // Pure MAC check; timestamp/nonce/key status handled by caller.
    public static boolean verifyMac(Request r, String signature, byte[] secret)
            throws GeneralSecurityException {
        if (signature == null || signature.length() != 43) return false;
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                          .encodeToString(received).equals(signature)) {
            return false;
        }
        byte[] expected = hmac(secret, canonicalBytes(r));
        return MessageDigest.isEqual(expected, received);
    }

    private static String line(String value) {
        if (value == null || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid canonical field");
        }
        return value;
    }
}
~~~

**Key points:** `Mac.getInstance` obtains the engine; `init` selects the secret for **one operation**; `doFinal` computes the tag from the **exact canonical bytes**. `MessageDigest.isEqual` compares tag bytes. The `String` comparison in the snippet only checks **canonical Base64URL encoding form**, not secrets or two HMAC tags.

The core above assumes the adapter has preserved the exact raw target, signed headers, and raw body; byte arrays may be mutated if the caller retains a reference, so copy or pin buffers when crossing layers. Before accepting a request, the receiver must also verify identity/audience/key status, timestamp, nonce, and authorization.

## 8. What Else Must the Verifying Receiver Check?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant K as Key store
    participant N as Nonce store
    participant A as Authorization
    C->>C: Canonical bytes + Mac.getInstance/init/doFinal
    C->>G: HTTPS request and signature
    G->>V: Request per contract
    V->>V: Validate headers, raw URI, raw body, size
    V->>K: Lookup clientId, keyId, audience
    K-->>V: Valid key for verification
    V->>V: Check timestamp and MAC
    V->>N: Atomically reserve nonce
    N-->>V: Fresh or already used
    V->>A: Authenticated principal
    A->>A: Check action/resource/tenant
~~~

`Mac.getInstance` is only responsible for **selecting the MAC engine**. It does not check the following HTTP/security conditions:

- Required headers, duplicate signed headers, CR/LF values, or invalid bytes.
- Whether the secret is bound to the correct client ID, key ID, audience, environment, and `ACTIVE`/`VERIFY_ONLY` status.
- Whether the timestamp falls within the accepted window, e.g., ±300 seconds.
- Whether the nonce was generated per request and **never previously used** within the client/key scope.
- Whether the proxy preserved the URI, query, headers, and raw body at the verification point.
- Whether the authenticated principal has permission to perform the action on the specific resource/tenant.

### 8.1. Replay Protection with Timestamp and Nonce

Illustrative policy:

~~~text
now - 300 <= signedTimestamp <= now + 300
Valid HMAC with matching secret and canonical bytes
nonceScope = (clientId, keyId, nonce)
Record nonce after HMAC succeeds using atomic insert-if-absent
Example TTL: 600 seconds, enough to cover the valid timestamp window
~~~

With Redis, you can use a primitive equivalent to **SET nonceKey 1 NX EX 600**. Do not use `GET` followed by `SET`, because two concurrent requests could both pass. The nonce store must be shared across multiple nodes; nonce store failures must **fail closed**. Timestamp/nonce only prevents replaying old requests; it does not prevent a party who already knows the secret from creating a new timestamp/nonce and signing a fresh request.

For operations that create or modify business state, **idempotency** is a complementary control: a legitimate retry with a fresh nonce must not accidentally create two transactions.

### 8.2. Authentication vs. Authorization

A valid HMAC shows that the sender **possesses the principal's key**, not that they are permitted to perform every action:

~~~text
authentication:
  clientId = merchant-17
  keyId    = key-2026-11
  mac      = valid

authorization:
  action   = payments:create
  resource = order-123
  tenant   = merchant-17
  decision = policy(principal, action, resource, tenant)
~~~

If a request is validly signed but acts on another merchant's order, the **authorization** layer must still reject it, e.g., with HTTP 403.

## 9. Testing Across Proxy/Gateway

Even when sender and receiver call the same `Mac.getInstance("HmacSHA256")`, the tag will still fail if canonical bytes differ:

| Infrastructure Change | Impact | How to Verify |
|---|---|---|
| Path rewrite from `/public/v1` to `/v1` | Verified URI differs from signed data | Verify before rewrite or use original target supplied by a trusted proxy |
| Decode `%2F` to `/` or sort query params | Raw target changes | Test URI percent-encoding, query order, duplicate query keys |
| Add/modify `Content-Type` or fold headers | Signed headers differ or become ambiguous | Lock down canonicalization rules; reject duplicates |
| Decompress body or re-serialize JSON | Body SHA-256 changes | Verify on consistent bytes per contract |
| TLS termination, HTTP/2 to HTTP/1.1 | Authority/header/target may change | Test over the exact production path |
| Load balance across multiple verifier nodes | Local nonce causes cross-node replay | Shared nonce store with atomic writes |

Never trust `X-Forwarded-*` or `X-Original-URI` if internet callers can inject them. A trusted proxy must strip client-supplied values and reattach metadata over a protected channel.

## 10. Essential Test Checklist

| Test Case | Expected Result |
|---|---|
| Mac.getInstance with HmacSHA256 | Engine created on supported JDK |
| Non-existent algorithm/provider | Appropriate exception, fail closed |
| doFinal before init | IllegalStateException |
| RFC 4231 case 2 | HMAC-SHA-256 tag matches vector |
| update(part1), update(part2), doFinal | Equals doFinal(part1 + part2) |
| Two compliant providers, same key/bytes | Identical tag |
| Two concurrent requests with different keys | No Mac state mixing |
| Change method, URI, query, signed header, raw body | HMAC mismatch |
| Duplicate signed header, malformed signature encoding | Rejected before or during verification |
| Wrong client ID/key ID/audience | Does not select wrong secret or principal |
| Timestamp too old/too far in future | Rejected even if HMAC is valid |
| Replay nonce in same scope | Subsequent request rejected |
| Concurrent same nonce to two nodes | Only one request succeeds in reserving nonce |
| Nonce store error | Fail closed, no business processing |
| Key transitions VERIFY_ONLY to REVOKED | Rejected once revoked |
| Gateway alters URI or body | Integration test detects canonical mismatch |
| Valid HMAC, cross-tenant resource | Authorization step rejects |

Common HTTP status codes: 400 for malformed requests, 401 for missing/invalid authentication, 403 for insufficient permissions, 413 for oversized bodies, and 503 when an authentication dependency is unavailable. Tailor responses to your API contract without exposing secrets, expected tags, or sensitive key metadata.

## 11. Typical Mistakes When Using Mac.getInstance

1. **Confusing SHA-256 with HmacSHA256:** using `MessageDigest` instead of `Mac`.
2. **Assuming getInstance already initialized a secret:** calling `doFinal` before `init`.
3. **Weak or hard-coded secrets:** a 256-bit tag length cannot rescue a guessable secret.
4. **Using the default charset:** both sides can produce different canonical bytes; explicitly use UTF-8 per contract.
5. **Parsing then re-serializing JSON:** the raw body no longer matches the signed data.
6. **Sharing a static Mac:** multiple threads mix keys and messages.
7. **Comparing tags with String.equals:** decode the tag and use an appropriate byte comparison such as `MessageDigest.isEqual`.
8. **Letting the client pick an arbitrary algorithm/provider:** creates downgrade risks or unexpected configuration behavior.
9. **Calling reset to change keys:** `reset` does not change the secret; you must call `init` again.
10. **Assuming a valid HMAC is enough to accept the request:** missing timestamp, nonce, key status, audience, and authorization checks.

## 12. Practice Exercises

**Exercise 1 — Fix Lifecycle Error:** What is missing from the code below, and what error will occur?

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
byte[] tag = mac.doFinal(message);
~~~

**Exercise 2 — Provider Selection:** Run the RFC 4231 test vector on two different JVMs. Compare `getProvider`, `getMacLength`, and the tag. Why can provider names differ while the tags must match?

**Exercise 3 — Canonicalization:** The sender signs `POST /v1/items?a=1&b=2`, and the receiver sees `POST /v1/items?b=2&a=1`. Is the bug in `getInstance` or in the bytes fed to `doFinal`? Propose a fix.

**Exercise 4 — Key Rotation:** A merchant rotates from key A to key B. Describe lookup, status checking, and `init` with the right key for a request; explain why `reset` is not rotation.

**Exercise 5 — Replay:** A request with a valid MAC is replayed with the same timestamp and nonce. What design guarantees only one request is processed, even if two copies arrive at different nodes?

**Exercise 6 — Authorization:** Merchant A signs an HMAC validly but calls the API on Merchant B's order. Which layer must reject the request and based on what policy?

## 13. Key Takeaways

**Mac.getInstance("HmacSHA256")** is the first step in computing HMAC in Java: it selects an engine from a security provider. Next, you must **init with the right secret**, feed the **exact canonical bytes** into `update`/`doFinal`, and compare the tag appropriately. For HTTP request authentication, `Mac` is only the cryptographic layer; real-world security also depends on key management, replay protection via timestamp/nonce, consistency across gateways/proxies, and independent authorization.

**References:**

- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `getInstance`, `init`, `update`, `doFinal`, `reset`, `getProvider`, and `getMacLength`.
- [Java SE 17 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html): JCA/JCE algorithm names.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): construction and properties of HMAC.
- [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231): HMAC-SHA-256 test vectors.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference for signing HTTP components. The `hmac-v1` contract in this lesson is an educational example, not an RFC 9421 implementation.
