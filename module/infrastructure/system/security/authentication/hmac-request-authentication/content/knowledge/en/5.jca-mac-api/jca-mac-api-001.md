# `javax.crypto.Mac`: Using JCA to Sign and Verify HMAC for HTTP Requests

## Learning Objectives

After this lesson, you will be able to:

- Explain what `javax.crypto.Mac` does in the Java Cryptography Architecture (JCA) and why it fits **HMAC request authentication**.
- Correctly use the `Mac.getInstance() → init() → update() → doFinal()` lifecycle and distinguish `reset()` from key re-initialization.
- Generate, manage, and supply keys via `SecretKey` or `SecretKeySpec`; understand provider effects and initialization errors.
- Write Java code to compute **HMAC-SHA256**, encode signatures, and verify signatures using secure comparison.
- Connect the HMAC computation to a canonical request consisting of method, URI, headers/body, timestamp, nonce, and key version.
- Identify what `Mac` **does not solve on its own**: HTTP normalization across proxies, replay protection, key rotation, and authorization.

**Scope:** This lesson belongs to the **JCA Mac API** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The primary focus is the `javax.crypto.Mac` class and how to use this API properly in HTTP client–server communication using a **shared secret**. The signing contract examples in this lesson are illustrative, not a universal wire protocol standard.

## 1. What Is `Mac` and Where Does It Sit in JCA?

A **MAC (Message Authentication Code)** is a **keyed** value used to verify message integrity and authenticity. For HMAC-SHA256, the inputs to the computation are a secret key `K` and a byte sequence `M`; the output is 32 bytes:

```text
tag = HMAC-SHA256(K, M)
```

In Java, `javax.crypto.Mac` provides a high-level interface to compute a MAC using a specified algorithm and provider:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(secretKey);
mac.update(messageBytes);
byte[] tag = mac.doFinal();
```

This is an **authentication code**, not data encryption: an observer can read the HTTP body if the transport channel is unprotected. Therefore, the system must still use HTTPS/TLS for transport.

| Java API | Question It Solves | Difference from `Mac` |
|---|---|---|
| `java.security.MessageDigest` | Computes an unkeyed hash, e.g., SHA-256 of the body | Anyone can recompute the hash; a plain hash does not prove the sender knows the secret |
| **`javax.crypto.Mac`** | Computes a keyed MAC, e.g., HMAC-SHA256 | Both the signer and the verifier can use the **same secret** |
| `java.security.Signature` | Creates/verifies asymmetric digital signatures (e.g., RSA/ECDSA/EdDSA) | The signer holds a private key; the verifier uses a public key |
| `javax.crypto.Cipher` | Encrypts/decrypts data using an appropriate algorithm | HMAC does not hide content and does not replace encryption |

Be careful to distinguish the terminology: `Mac` is the **Java object**, whereas “HMAC” is the family of MAC mechanisms built from a hash function. `HmacSHA256` is the JCA algorithm name used in the examples below.

### Abstract Mechanism

```mermaid
flowchart LR
    K["Shared secret K"]
    M["Canonical HTTP request<br/>UTF-8 bytes"]
    H["javax.crypto.Mac<br/>HmacSHA256"]
    B["32 bytes HMAC"]
    S["Unpadded Base64URL<br/>X-Signature header"]
    K --> H
    M --> H
    H --> B
    B --> S
```

**What is authenticated:** the bytes in `M` and the ability to use `K`. If the method, path, query, or a security-relevant header **is not included in `M`**, `Mac` itself has no way to protect it.

## 2. Classes and Types to Know

```java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
```

- `Mac`: a **stateful** instance used to accept data and complete the MAC computation; obtained via `getInstance`.
- `SecretKey`: an interface representing a secret key; a provider can supply its own implementation, including keys whose raw bytes cannot be exported.
- `SecretKeySpec`: wraps **raw key bytes** into a key object associated with an algorithm name. It does not generate keys and does not validate whether the bytes have sufficient entropy.
- `SecureRandom`: a cryptographic randomness source for generating secrets and nonces; do not use `Random` or timestamps as secrets.
- `MessageDigest`: can be used to hash raw body bytes so the **digest** is included in the canonical request contract, and `MessageDigest.isEqual` can be used to compare tags.
- `Base64`: encodes MAC bytes into a string suitable for HTTP transmission. Encoding does not make the tag more secure; it only defines the wire representation.

Both sides must use the **same key bytes**. If one side treats the key as a hex/Base64 string and uses the characters of that string directly as the key while the other decodes it into the original bytes, the signatures will not match.

## 3. Lifecycle and States of `Mac`

`Mac` is a **stateful object**. Think of it in three stages:

```mermaid
stateDiagram-v2
    [*] --> Uninitialized: getInstance("HmacSHA256")
    Uninitialized --> Initialized: init(secretKey)
    Initialized --> Updating: update(bytes)
    Updating --> Updating: update(moreBytes)
    Updating --> Initialized: doFinal() auto-resets message state
    Initialized --> Initialized: doFinal() or reset()
    Updating --> Initialized: reset() discards updated data
    Initialized --> Initialized: init(otherKey) changes key
```

### 3.1. `getInstance("HmacSHA256")`

```java
Mac mac = Mac.getInstance("HmacSHA256");
```

This call selects an implementation from the **security providers** available in the runtime. It can throw `NoSuchAlgorithmException` if no provider supports the algorithm. Overloads exist to request a specific provider when integrating with an HSM/KMS or an environment with special cryptographic policies.

**Do not hand-roll HMAC by concatenating the key and SHA-256.** `SHA256(key || message)` is not HMAC-SHA256 and cannot replace `Mac.getInstance("HmacSHA256")`.

### 3.2. `init(key)`

```java
byte[] secretBytes = /* secret provisioned by the key management system */;
SecretKeySpec key = new SecretKeySpec(secretBytes, "HmacSHA256");
mac.init(key);
```

`init` puts the object into a state ready to sign using the selected key, clearing any previous message processing state. It can throw `InvalidKeyException` if the provider rejects the key. On the verifier side, you must verify that the secret is valid, matches the environment, and belongs to the right client **before** calling `init`. `Mac` has no knowledge of `clientId` or tenant.

Never log secrets or print them to the terminal during debugging. For keys inside an HSM/specialized provider, you may need a provider-specific `SecretKey` type instead of extracting raw bytes and constructing a `SecretKeySpec`.

### 3.3. `update(bytes)`

```java
mac.update(part1);
mac.update(part2);
```

`update` feeds bytes into the MAC computation state. Multiple `update` calls in sequence are equivalent to signing the **exact concatenation** of those data parts:

```text
update(A); update(B); doFinal()
             is equivalent to
doFinal(bytes(A || B))
```

No delimiter or newline is automatically inserted between two `update` calls. If the signing contract requires `\n`, you must supply **those exact bytes**. When using a Java string as input, convert it explicitly to UTF-8 via `StandardCharsets.UTF_8` to avoid charset mismatches across parties.

### 3.4. `doFinal()` and `reset()`

```java
byte[] tag = mac.doFinal();
```

`doFinal` completes the computation, returns the tag, and **resets the message state** so the object can process another message with the **initialized key**. In another flow, `doFinal(byte[] lastBytes)` **updates with** `lastBytes` and then completes; it does not implicitly discard previously updated data.

`reset()` discards **data currently being updated**, while keeping the configured key. To switch keys, call `init(newKey)` again. Avoid reusing an object without knowing what state it is in.

| Method | Effect | Operational Notes |
|---|---|---|
| `Mac.getInstance(String)` | Selects algorithm/provider | Fails if the algorithm does not exist |
| `init(Key)` | Loads key and initializes state | Key must match algorithm/provider |
| `update(byte[])` | Appends bytes to the message | Byte order and exact values determine the signature |
| `update(byte[], offset, len)` | Appends a slice of an array | Avoids unnecessary copying; validate offset/len |
| `update(ByteBuffer)` | Appends bytes from `position` to `limit` | Buffer position advances by the number of bytes read |
| `doFinal()` | Completes and returns MAC `byte[]` | Object returns to the post-`init` state afterward |
| `doFinal(byte[])` | Appends final bytes then completes | Does not replace `init` |
| `doFinal(output, outOffset)` | Writes MAC into caller-supplied output buffer | Must have enough space; can throw `ShortBufferException` |
| `reset()` | Discards the message currently being updated | Does not change the initialized key |
| `getMacLength()` | Returns MAC output length in bytes | HMAC-SHA256 is normally 32 bytes |
| `getAlgorithm()` / `getProvider()` | Inspects active algorithm and provider | Useful when troubleshooting runtime/provider differences |

**Concurrency note:** Do not assume a single `Mac` instance is safe for concurrent updates across multiple threads. The clearest and least error-prone approach is to create/initialize a separate `Mac` per signing operation or per request; do not use a shared static singleton `Mac` across all requests. If optimizing with pooling or `ThreadLocal`, ensure neither state nor keys leak across clients.

## 4. Runnable Java Example: Standard HMAC-SHA256 Vector

Before introducing HTTP into the problem, verify your `Mac` usage against **a test vector with a fixed expected output**. The HMAC-SHA256 example in RFC 4231 (test case 1) uses a key of 20 `0x0b` bytes and the ASCII message `Hi There`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class HmacMacApiDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        // TEST VECTOR key, solely for verifying the computation.
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testKey, "HmacSHA256"));

        // Equivalent to MAC over ASCII bytes "Hi There".
        mac.update("Hi ".getBytes(StandardCharsets.US_ASCII));
        byte[] result = mac.doFinal(
                "There".getBytes(StandardCharsets.US_ASCII));

        StringBuilder hex = new StringBuilder();
        for (byte value : result) {
            hex.append(String.format("%02x", value & 0xff));
        }

        System.out.println(hex);
        // b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
    }
}
```

Expected output:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This value is a **public test vector**, so the key used here **must not** be reused in production. In a real system, secrets must be generated by a CSPRNG and managed throughout their lifecycle; never hard-code the example key into a service.

**What this test confirms:** the HMAC-SHA256 calculation uses the API correctly and segmented `update + doFinal(input)` produces the same result as a single contiguous message. It does not prove that your system's HTTP canonicalization contract is correct; that must be tested separately.

## 5. Generating Keys and Creating `SecretKeySpec` Safely

```java
import java.security.SecureRandom;
import javax.crypto.spec.SecretKeySpec;

byte[] secretBytes = new byte[32]; // Example: 256 bits of entropy from a CSPRNG
new SecureRandom().nextBytes(secretBytes);

SecretKeySpec key = new SecretKeySpec(secretBytes, "HmacSHA256");
```

This snippet illustrates key generation **during key provisioning**, not on every incoming HTTP request. If the client and server each generate keys independently, they will end up with two different secrets and will be unable to verify each other's HMACs.

In operations, a provisioning workflow is typically needed:

1. Generate the key once in an authorized provisioning component; store it in a secret manager/KMS or protected key store.
2. Bind the key to `(clientId, keyId, environment)` and a lifecycle status (`ACTIVE`, `VERIFY_ONLY`, `DISABLED`).
3. Deliver the key to the client over a secure channel; the verifier only accesses the corresponding client's key using an authorized identity.
4. Do not share one global key across all clients; if one partner's key is compromised, the incident must be isolated.
5. Support rotation: the verifier can temporarily accept both the old and new keys during a transition window, but revoked keys must be invalidated in the verifier's cache as well.

**Distinguish keys from key identifiers:** `X-Key-Id: k2` may appear in requests and logs according to policy, whereas the secret bytes must never be sent in the request. `SecretKeySpec` wraps existing bytes; it does not provide key rotation, secure storage, or access control checks.

## 6. Using `Mac` for HTTP Signatures: Bytes First, Encode Later

In HTTP request authentication, `Mac` **does not accept an `HttpRequest` object** and does not know on its own which fields to sign. Client and server must first agree on a canonical byte sequence and then feed those bytes into `Mac`.

Flow:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant M as javax.crypto.Mac
    participant V as HTTP verifier
    participant K as Key store
    C->>C: Lock in method, URI, signed headers, raw body
    C->>C: Create timestamp + nonce, build canonical bytes
    C->>M: init(secret for keyId), update(canonical bytes)
    M-->>C: doFinal() returns HMAC bytes
    C->>V: HTTPS request + clientId/keyId + Base64URL signature
    V->>K: Look up exact secret by clientId/keyId/env
    K-->>V: Key and version status
    V->>V: Rebuild canonical bytes from received request
    V->>V: Compute HMAC and compare tag safely
    V->>V: Check replay; create principal if valid
```

### Illustrative Signing Contract

Suppose contract `hmac-v1` specifies:

- Method is uppercase.
- Path and query use a consistent `request-target` representation, e.g., `/v1/orders?currency=VND`; do not sort query parameters if the contract forbids it.
- Required headers: `host`, `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`; each header is normalized **by a fixed rule** and appears only once.
- Body is signed indirectly via `Base64URL-NoPadding(SHA-256(rawBodyBytes))`.
- Join lines in a fixed order with LF (`\n`), with no trailing LF after the last line, and encode the entire string fed to `Mac` as UTF-8.
- Algorithm `HmacSHA256`, with the 32-byte output encoded as unpadded Base64URL and sent in `X-Signature`. Do not include `X-Signature` itself in the canonical string.

Example string to sign, with illustrative `timestamp` and `nonce`:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<unique-random-nonce>
body-sha256:<base64url-sha256-of-exact-body-bytes>
```

The `<...>` entries are placeholders and must be replaced with actual values before signing. Do not parse a JSON body into an object and re-serialize it on the verifier side: changes in whitespace, field order, escaping, or newlines can produce **different raw bytes** even when the JSON has the same meaning.

### Example Shared Code for Client and Verifier

The following class takes **canonical bytes already constructed according to the contract**. It handles the HMAC computation and signature representation; HTTP header parsing, timestamp/nonce verification, key lookup, and authorization live in separate components.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RequestHmacSha256 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private RequestHmacSha256() {}

    private static byte[] mac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac instance = Mac.getInstance(ALGORITHM);
        instance.init(new SecretKeySpec(secret, ALGORITHM));
        return instance.doFinal(canonicalBytes);
    }

    public static String sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return ENCODER.encodeToString(mac(secret, canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes, String receivedSignature)
            throws GeneralSecurityException {

        // HMAC-SHA256 output is exactly 32 bytes;
        // unpadded Base64URL of 32 bytes has 43 characters.
        if (receivedSignature == null ||
                !receivedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(receivedSignature);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }

        if (received.length != 32) {
            return false;
        }

        // Avoid accepting multiple representations of the same byte value.
        if (!ENCODER.encodeToString(received).equals(receivedSignature)) {
            return false;
        }

        byte[] expected = mac(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Why use `MessageDigest.isEqual`?** It is a byte comparison designed to avoid depending on byte values during comparison, unlike `String.equals` or `Arrays.equals` in many scenarios. For a signature with a valid format and fixed 32-byte length, it is an appropriate choice for tag comparison; note that overall endpoint timing can still vary across other error branches, so do not treat it as the sole side-channel defense.

In a real system, the `secret` input must come from a key record looked up for the exact `clientId/keyId`. You must check algorithm, key type, length/scope, and key status against policy before use. Never let the client request a provider or weak algorithm via an unauthenticated header.

### Example: Hashing the Body into a Canonical Field

```java
import java.security.MessageDigest;
import java.security.GeneralSecurityException;
import java.util.Base64;

public static String bodyHash(byte[] rawBodyBytes)
        throws GeneralSecurityException {

    byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(rawBodyBytes);

    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
}
```

The method above is only an **illustrative method** to place inside an appropriate Java class. It accepts raw body bytes exactly as specified by the contract. `Mac` signs the **canonical string containing the body hash**, without needing to sign the body again under a different convention. An empty body still has a SHA-256 of the empty byte array; do not omit the body hash line.

## 7. Streaming Data Signing and Using `ByteBuffer`

`Mac` supports multiple `update` calls, so you do not have to allocate a massive array holding all message bytes if canonicalization permits streaming.

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(key);

mac.update("POST\n".getBytes(StandardCharsets.UTF_8));
mac.update("/v1/orders\n".getBytes(StandardCharsets.UTF_8));
// ... continue with the other canonical lines in exact order

byte[] tag = mac.doFinal(finalCanonicalLineBytes);
```

However, the earlier HTTP example places the `body-sha256` line last. To stream a large body, you can use `MessageDigest.update(chunk)` to compute the SHA-256 of the raw body in chunks, and then put the **encoded digest** into the final canonical line. Ensure the hashed bytes match the bytes received by the backend per the contract, and enforce size limits to prevent unbounded resource consumption.

With `ByteBuffer`:

```java
mac.update(buffer);  // Reads bytes from position to limit
byte[] result = mac.doFinal();
```

Note that `update(buffer)` consumes the remaining bytes and advances the buffer's position. When reusing buffers in network processing, manage `position/limit` carefully so you neither under-sign nor duplicate bytes.

### Be Careful with Object Reuse

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(keyA);

mac.update(firstMessage);
byte[] firstTag = mac.doFinal(); // Auto-resets state to post-init(keyA).

mac.update(secondMessage);
byte[] secondTag = mac.doFinal(); // Still uses keyA.

mac.init(keyB);                 // Must re-init if signing with keyB.
byte[] thirdTag = mac.doFinal(thirdMessage);
```

The API permits sequential reuse as shown above, but in a **multi-tenant server**, prefer a fresh instance per request to reduce the risk of using the wrong key or state. Never share a single `Mac` across concurrent requests.

## 8. Where `javax.crypto.Mac` Ends: HTTP Authentication Has Many More Steps

Computing an HMAC value correctly is not complete request authentication. The verifier must combine `Mac` output with HTTP rules, a key store, and replay protection.

```text
[HTTP ingress receives request]
    |
    v
[Validate size, duplicate headers, URI, signature format]
    |
    v
[Read clientId + keyId; look up key for exact client/env/status]
    |
    v
[Check timestamp within allowed window]
    |
    v
[Rebuild canonical bytes from actual received request]
    |
    v
[javax.crypto.Mac + safe tag comparison]
    |
    v
[Atomic insert-if-absent(clientId, nonce) on shared nonce store]
    |
    v
[Create authenticated principal]
    |
    v
[Authorization by tenant, action, and resource]
    |
    v
[Business handler + idempotency]
```

### 8.1. Timestamp and Nonce

- `x-timestamp` (e.g., Unix seconds) and `x-nonce` must be **signed data** in the canonical request; validate the time window (e.g., ±300 seconds), format, and clock skew.
- After the HMAC succeeds, check the nonce in a store **shared across all replicas** using an **atomic** insert-if-absent operation. Do not use separate `GET` then `SET` calls or pod-local caches.
- Nonce TTL must cover the entire period during which the timestamp may be accepted, including requests arriving early in the window and clock skew. When the nonce store fails, sensitive APIs should **fail closed**.
- Nonce/timestamp limits replay of **old signatures**, but does not stop someone who has stolen the secret from generating **new signatures** with fresh timestamps/nonces.

### 8.2. Secret Rotation and Revocation

A client may use `keyId=k1` and then transition to `k2`. The verifier can temporarily accept both during migration; each verification must fetch the **exact key for client + key ID + environment**, never brute-force all keys. Revoked keys must be rejected even in caches. `Mac` only computes a tag for whatever key is passed in: key status is the responsibility of the key management system.

### 8.3. Gateway/Proxy and Canonical Bytes

A gateway may alter `Host`, path prefixes, query encoding, headers, or body before the request reaches the verifier. If the client signs a different string than the verifier rebuilds, the signature will fail. Worse, if the verifier signs/verifies one interpretation while the backend executes another, a policy bypass vulnerability can occur.

Clearly define where signature verification runs and how duplicate headers, percent-encoding, body bytes, and trusted sources for `Forwarded`/`X-Forwarded-*` are handled. Integration tests should run **real client → ingress → verifier → backend** across rewrite scenarios.

### 8.4. Authentication vs. Authorization

A valid HMAC proves the request was signed by a party able to use the client's shared secret and that the signed fields were not tampered with. It does **not** prove the client is authorized to create orders for another tenant. After establishing the authenticated principal, the backend must still check scopes, tenant, resource, and endpoint permissions.

## 9. Common Mistakes When Using `Mac`

| Mistake | Consequence | Fix |
|---|---|---|
| Using `SHA-256(key + body)` instead of HMAC | Cryptographically non-standard | Use `Mac.getInstance("HmacSHA256")` |
| Using the characters of a Base64/hex secret as the key | Both sides sign with different key bytes | Decode the secret once per the provisioning format |
| Forgetting `init` or using the wrong key ID | `IllegalStateException` or invalid signature | Look up the key and explicitly initialize before each operation |
| Sharing one `Mac` across multiple threads | Mixed state, wrong tags, hard-to-reproduce bugs | Create a per-request instance |
| Assuming `doFinal(byte[])` discards previously `update`d bytes | Wrong message gets signed | Understand the API: it **appends and then completes** |
| Automatically inserting newlines / changing charset | HMAC mismatch | Sign the exact UTF-8 bytes of the canonical contract |
| Using `String.equals` to compare signatures | Fails to meet secure tag comparison goals | Decode bytes; validate format/length; use `MessageDigest.isEqual` |
| Signing a serialized JSON body that differs from sent bytes | Server computes a different digest | Freeze raw body bytes before signing; preserve exact bytes across proxies |
| Checking HMAC only, skipping timestamp/nonce | Replay of valid requests | Signed timestamp + atomic nonce store |
| Setting “admin” from a client-supplied header | Identity spoofing or privilege escalation | Build principal after verification; pass only across trusted context |
| Trying every key on new key or secret-store failure | Cross-tenant key confusion and load amplification | Strictly scoped lookup; fail closed when no valid key exists |
| Putting secrets in source code or logs | Key exposure enabling request forgery | Secret manager, least privilege, rotation, auditing |

## 10. Testing from API Level to End-to-End HTTP

### 10.1. `Mac`-Level Tests

| Test | Input | Expected |
|---|---|---|
| RFC 4231 vector | 20-byte `0x0b` key; `Hi There` | Exact standard hex tag shown above |
| Multi-chunk update | `update("Hi "); doFinal("There")` | Matches `doFinal("Hi There")` initialized with the same key |
| Flip one byte | Same key; modify one message byte | Different tag |
| Change key | Same canonical bytes; key A differs from key B | Different tag |
| Reset | `update(partA); reset(); doFinal(partB)` | Matches HMAC of `partB` alone with the same key |
| DoFinal then reuse | `doFinal(messageA); doFinal(messageB)` | Each tag matches its own message, not concatenated |
| Malformed Base64URL signature | Invalid alphabet, wrong length, or noncanonical | Verifier rejects |
| Signature altered by one char | HMAC bytes no longer match | `verify` returns `false` |

### 10.2. Client–Server Integration Tests

| Scenario | Expected |
|---|---|
| Request signed with valid method/URI/headers/body | Authentication succeeds with expected principal |
| Modify URI/query, signed header, or body after signing | Authentication fails |
| Missing/duplicate HMAC header or invalid newline | Rejected before decoding/key lookup |
| Expired timestamp or too far in the future | Request rejected |
| Two replicas receive the same `(clientId, nonce)` concurrently | At most one request is accepted |
| Nonce store unavailable | Fails closed according to API policy |
| Gateway rewrites Host/path/body | Matches canonical contract or rejects explicitly |
| Key `k1` revoked after client switches to `k2` | `k1` rejected, `k2` accepted |
| Valid HMAC for client A accessing tenant B | Authentication may pass; authorization must deny |
| Client times out and retries with a new nonce | Handler uses idempotency to avoid duplicate operations |

Beyond unit tests for `Mac`, proxy/gateway scenarios and multi-replica nonce store tests are **mandatory integration tests** if your system runs in that architecture.

## 11. Practice Exercise

Design a Java utility using `javax.crypto.Mac` to sign `POST /v1/payments?tenant=acme` from `payment-client` to `payment-api`.

Requirements:

1. Generate a 32-byte HMAC-SHA256 secret using `SecureRandom` at provisioning time; assign `clientId` and `keyId` accordingly, and describe where the key is stored.
2. Define a **canonical request contract version 1** containing method, raw path/query, host, client ID, key ID, timestamp, nonce, and body hash from raw bytes. Specify UTF-8, LF lines, and signature representation.
3. Implement `sign(secret, canonicalBytes)` with `Mac.getInstance`, `init`, and `doFinal`; encode as unpadded Base64URL.
4. Implement `verify` with signature format validation, decoding, tag recomputation, and `MessageDigest.isEqual`.
5. Add the server-side logic to look up the key for the exact client/env, validate timestamp, use an atomic nonce store, establish the principal, and enforce tenant authorization.
6. Run tests changing one body byte, changing HTTP method, replaying an old nonce, changing key ID, and testing when a gateway alters the path.
7. Describe rotation from `k1` to `k2`, how `k1` is revoked, and how payment retries work with an idempotency key.

**Passing criteria:** The code uses the `Mac` lifecycle properly, both sides compute HMAC over **the exact same canonical bytes**, no secret is leaked, replays are rejected, and a principal with a valid signature cannot automatically access another tenant's resources.

---

## Key Takeaways

`javax.crypto.Mac` is the core JCA tool for computing and verifying **HMAC-SHA256** in HTTP request authentication systems. Once you master `getInstance → init → update/doFinal → reset`, you can focus on designing the **canonical request**, managing **shared secrets/key rotation**, preventing replay with **timestamp/nonce**, testing through **proxies/gateways**, and separating **authentication** from **authorization**. All of these controls must work together: a valid HMAC tag only solves the cryptographic piece of the overall API protection flow.
