# Mac.init

> **Chapter:** JCA Mac API  
> **Lesson:** `Mac.init` – initializing a `javax.crypto.Mac` object with a secret key before generating or verifying an HMAC.  
> **Context:** HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per a signing contract. Learners practice HMAC-SHA256, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization.

## 1. Role of Mac.init in Request Authentication

In Java, `javax.crypto.Mac` is an API in the Java Cryptography Architecture (JCA/JCE) used to produce a **Message Authentication Code**. For HMAC-SHA256, the authentication code is the result of applying the HMAC function to a byte sequence using a shared secret.

Two systems that share a secret can perform:

1. **Client:** construct the canonical byte sequence of the HTTP request, compute the HMAC, and send the encoded tag in a header.
2. **Server:** rebuild the *exact* canonical byte sequence from the received request, retrieve the secret provisioned for the client, compute the expected HMAC, and compare tags.
3. **Post-authentication:** validate the timestamp, check the nonce against replay, and enforce **business authorization** before processing.

`Mac.init(key)` sits at the preparation step of the HMAC computation: it loads a suitable `Key` into the `Mac` object. Without proper initialization, the object cannot produce a valid tag and the entire request verification flow breaks down.

```mermaid
flowchart LR
    A["Mac.getInstance('HmacSHA256')"] --> B["Fetch valid key for client"]
    B --> C["Mac.init(key)"]
    C --> D["Mac.update(canonicalBytes)"]
    D --> E["Mac.doFinal()"]
    E --> F["Compare tag with received bytes"]
    F --> G["Check timestamp / nonce"]
    G --> H["Authorization / business logic"]
```

**Distinction:** `Mac.getInstance("HmacSHA256")` selects the algorithm/implementation; `Mac.init(key)` supplies the key. Calling `getInstance` alone does **not** produce an object ready to sign.

## 2. Two Overloads of Mac.init

The `javax.crypto.Mac` API provides two primary initialization forms:

```java
void init(java.security.Key key)
        throws java.security.InvalidKeyException;

void init(
        java.security.Key key,
        java.security.spec.AlgorithmParameterSpec params)
        throws java.security.InvalidKeyException,
               java.security.InvalidAlgorithmParameterException;
```

| Call | When to Use | Notes |
| --- | --- | --- |
| `mac.init(key)` | Standard HMAC such as `HmacSHA256` | Primary usage for HTTP request signing |
| `mac.init(key, params)` | A MAC algorithm/provider requiring specific parameters | Only use when specified by a concrete algorithm/provider spec; do not add parameters on a whim to “increase security” |

### 2.1 Mac.init(Key key)

Example:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] secretBytes = new byte[32]; // Local illustration only
new java.security.SecureRandom().nextBytes(secretBytes);
SecretKeySpec key = new SecretKeySpec(secretBytes, "HmacSHA256");

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(key);
```

After a successful `init`, `mac` is ready to accept bytes via `update` or `doFinal`. If the key is invalid for the provider/algorithm, the API can throw `InvalidKeyException`; the system must not continue signing or verifying as if initialization had succeeded.

**Note:** The snippet above only demonstrates API ordering with a random key. In a real system, `secretBytes` must be retrieved from the client's secret store; **never** generate a new key per request and never hard-code production secrets.

### 2.2 Mac.init(Key key, AlgorithmParameterSpec params)

Some MAC algorithms require parameters in addition to the key. This overload allows the provider to accept an appropriate `AlgorithmParameterSpec`. A provider may reject an unsupported parameter set with `InvalidAlgorithmParameterException`.

For **standard HMAC-SHA256, no algorithm parameters are needed**; use `mac.init(key)`. Do not assume `params = null` has identical security or compatibility semantics across all providers. If an application selects a different MAC algorithm, read the contract of that algorithm and provider.

### 2.3 Reading the Method Name, Parameters, and Exceptions

- `Mac` is a **stateful object**: before `init` there is no key; after `init` that key is used for subsequent MAC computations.
- `Key` is the `java.security.Key` interface; for HMAC, you typically pass a `SecretKey` such as `SecretKeySpec` or a key supplied by `KeyGenerator`/HSM.
- `InvalidKeyException` indicates the key is unsuitable or rejected. It does not mean the incoming request was necessarily crafted by an attacker: it may indicate a configuration, key distribution, or provider issue.
- `InvalidAlgorithmParameterException` applies to the `params` overload and does not appear in the signature of `init(key)`.

## 3. Creating and Selecting a Key Properly

### 3.1 SecretKeySpec Only Wraps Bytes

`SecretKeySpec` turns a byte array into a `SecretKey` object tagged with an algorithm name. It does **not** prove the secret was randomly generated, has sufficient entropy, or is securely stored.

```java
byte[] secret = new byte[32];
new java.security.SecureRandom().nextBytes(secret);

javax.crypto.SecretKey key =
        new javax.crypto.spec.SecretKeySpec(secret, "HmacSHA256");

javax.crypto.Mac mac =
        javax.crypto.Mac.getInstance("HmacSHA256");
mac.init(key);
```

This creates a **test key** for HMAC-SHA256: 32 randomly generated bytes correspond to 256 bits of random data. HMAC-SHA256 does not require every key to be **exactly** 32 bytes; what matters is that the key has appropriate entropy, is properly managed, and both parties use the exact same bytes. Never use `"my-secret"`, an application name, or a guessable user password as a shared secret.

Do not do the following in production code:

```java
// Key management flaw: secret exposed in source code
byte[] secret = "hard-coded-demo-key".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);
```

Real secrets should be generated using a cryptographic randomness source and stored in a secret manager/KMS/HSM or equivalent secret management system. Deliver the secret only to authorized signing/verifying components; keep it out of logs, exceptions, dumps, and public configuration.

### 3.2 Another Option: KeyGenerator

Java supports generating a `SecretKey` for HMAC without manually allocating byte arrays:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
generator.init(256, new SecureRandom());
SecretKey key = generator.generateKey();

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(key);
```

In this example, `256` is the desired key size in **bits**, not the tag size. Support for specific key sizes depends on the provider; verify your deployment environment. For KMS/HSM-managed keys, you may receive a `SecretKey` handle that does not allow exporting bytes via `getEncoded()`; do not force byte extraction if the provider supports using the handle directly.

### 3.3 Client Mapping, Key ID, and Rotation

For HTTP requests, you usually do not store a single shared secret for all clients. The server looks up the key using a validated identifier, such as `clientId + keyId` plus environment:

```text
(clientId="billing-service", keyId="2026-11", audience="payment-prod")
    -> active secret of billing-service in production
```

Although `X-Client-Id` and `X-Key-Id` are client-supplied and untrusted prior to verification, they are only used to **locate an allowed key set per policy**. After selecting the key, the server must verify that the HMAC binds those identity fields and audience to the request; never assume self-declared headers grant access.

During rotation, both the new key and the previous key may be temporarily accepted within clear validity windows. The key ID must point to the exact version; never iterate arbitrarily over all secrets until one MAC matches. Expired or revoked keys must be rejected. The replay store and nonce scope must continue blocking old requests across key transition windows.

## 4. Lifecycle of a Mac Object

Typical sequence:

```java
Mac mac = Mac.getInstance("HmacSHA256"); // Has algorithm, no key yet
mac.init(secretKey);                     // Initializes state with key
mac.update(messageBytes);                // Feeds bytes into computation
byte[] tag = mac.doFinal();              // Computes MAC and resets state
```

You can call `mac.doFinal(messageBytes)` instead of a single `update` followed by `doFinal()`. Both approaches are equivalent when processing the **same byte sequence**, with the same key and same algorithm.

| Operation | Meaning | Key Notes |
| --- | --- | --- |
| `getInstance("HmacSHA256")` | Obtains suitable implementation | No key yet |
| `init(key)` | Initializes or re-initializes with key | Must succeed before processing data |
| `update(bytes)` | Feeds message incrementally | Can be called multiple times; byte order is critical |
| `doFinal()` | Finalizes MAC calculation, returns tag bytes | Upon completion, object resets to post-`init` state and can sequentially reuse the same key |
| `doFinal(bytes)` | Feeds bytes and computes MAC in one call | Convenient for small canonical requests |
| `reset()` | Clears in-progress message state | Keeps initialized key; does not erase secret |
| `getMacLength()` | Tag length in bytes | Full HMAC-SHA256 is typically 32 bytes |

### 4.1 Before init: Cannot Compute HMAC

A `Mac` freshly obtained from `getInstance` can throw `IllegalStateException` if `update`/`doFinal` is called before `init`. Design the code path so `doFinal` can only be reached after `init` succeeds.

```java
Mac mac = Mac.getInstance("HmacSHA256");
// mac.doFinal(new byte[] {1, 2}); // Error: key not initialized

mac.init(secretKey);
byte[] tag = mac.doFinal(new byte[] {1, 2});
```

### 4.2 After doFinal: Message State Is Reset

The `Mac` API's `doFinal()` automatically resets the calculation back to the state immediately following the most recent `init`. For example, on a single thread:

```java
mac.init(secretKey);
byte[] first = mac.doFinal("abc".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));
byte[] second = mac.doFinal("abc".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));
// first and second are identical given the same algorithm, key, and bytes
```

However, **do not share a single `Mac` object being updated across multiple requests or threads**. `Mac` has mutable state; concurrent `update` or `init` calls on the same instance can mix data or keys across requests. The simplest, easiest-to-verify pattern for an HTTP server is to create a fresh `Mac` instance **per computation**, or use a carefully designed per-thread instance management mechanism.

### 4.3 Reusing an Instance with a Different Key

If you actually reuse an instance to sign with another key, you must call `init(newKey)` before updating with new data. Still, in multi-client request authentication code, creating a separate instance per request is recommended to reduce the risk of key mix-ups and state corruption under concurrency.

**Do not equate reset with init:** `reset()` clears the message state being hashed; it does **not** load a new key, revoke an old key, or guarantee wiping the key from memory.

## 5. Java 17 Lab: Initialize, Tag, Verify, and Switch Keys

The following example can be saved as `MacInitDemo.java` and compiled with Java 17. The code generates two random secrets strictly for demonstration. Each signing call invokes `Mac.getInstance` and `init` separately, and handles the MAC in byte form before Base64URL encoding.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class MacInitDemo {
    private static final String ALGORITHM = "HmacSHA256";

    private MacInitDemo() {}

    private static SecretKey newDemoKey() {
        byte[] bytes = new byte[32];
        new SecureRandom().nextBytes(bytes);
        return new SecretKeySpec(bytes, ALGORITHM);
    }

    private static byte[] macBytes(SecretKey key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(key); // Core point: key must be valid
        mac.update(message);
        return mac.doFinal();
    }

    private static String signBase64Url(SecretKey key, byte[] message)
            throws GeneralSecurityException {
        byte[] tag = macBytes(key, message);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    private static boolean verify(
            SecretKey key, byte[] message, String encodedTag)
            throws GeneralSecurityException {
        if (encodedTag == null) return false;

        byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(encodedTag);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }

        // Accept only full 32-byte HMAC-SHA256 tags.
        if (received.length != 32) return false;

        String normalized = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(received);
        if (!normalized.equals(encodedTag)) return false;

        byte[] expected = macBytes(key, message);
        return MessageDigest.isEqual(expected, received);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecretKey clientKey = newDemoKey();
        SecretKey wrongKey = newDemoKey();

        // Illustrative message bytes only, not a complete HTTP canonical
        // request for a production protocol.
        byte[] canonicalBytes = String.join("\n",
                "hmac-v1",
                "orders-api-prod",
                "POST",
                "/v1/orders",
                "application/json",
                "client-123",
                "key-2026-11",
                "nonce-001",
                "body-sha256-placeholder")
                .getBytes(StandardCharsets.UTF_8);

        String tag = signBase64Url(clientKey, canonicalBytes);

        System.out.println("Tag Base64URL length: " + tag.length());
        System.out.println("Valid key, same message: "
                + verify(clientKey, canonicalBytes, tag));

        byte[] modified = canonicalBytes.clone();
        modified[0] ^= 1; // Flip one byte in the message

        System.out.println("Modified message: "
                + verify(clientKey, modified, tag));
        System.out.println("Wrong key: "
                + verify(wrongKey, canonicalBytes, tag));
    }
}
```

Run:

```bash
javac MacInitDemo.java
java MacInitDemo
```

Expected output:

```text
Tag Base64URL length: 43
Valid key, same message: true
Modified message: false
Wrong key: false
```

Things to observe:

- `mac.init(clientKey)` initializes the HMAC computation with the valid client's secret.
- The same message with a different key produces a different tag, so `verify(wrongKey, ...)` must return `false`.
- Even with the right key, altering a single byte in the message causes the expected MAC result not to match.
- A full HMAC-SHA256 tag is 32 bytes; when encoded as unpadded Base64URL it has 43 characters.
- `MessageDigest.isEqual` compares the MAC **bytes** to minimize content-dependent timing differences. Checking syntax/Base64 before this step is reasonable; never return the expected MAC details to the client.

**Sample scope:** The `canonicalBytes` string is purely illustrative to keep the focus on `Mac.init`. It does not compute a real body SHA-256, ensure a sufficiently random nonce, verify a timestamp, or include a key store, replay store, or HTTP parser. Do not deploy this sample directly to production as authentication middleware.

## 6. Mac.init in a Real HTTP Request Verifier

A complete verifier can organize processing as follows:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant V as HTTP verifier
    participant K as Key store
    participant R as Replay store
    participant B as Business API
    C->>G: HTTP request + X-Key-Id + X-Signature
    G->>V: Request at agreed trust boundary
    V->>V: Validate method, URI, headers, body size, format
    V->>K: Fetch secret for clientId/keyId/audience
    K-->>V: Current key or reject
    V->>V: Build canonical bytes per contract
    V->>V: Mac.getInstance -> Mac.init(key)
    V->>V: doFinal(canonicalBytes), compare MAC
    alt MAC mismatch
        V-->>C: Reject authentication
    else MAC matches
        V->>V: Check signed timestamp
        V->>R: Atomically claim signed nonce
        alt Fresh nonce, claim succeeds
            V->>B: Authenticated identity
            B->>B: Authorization + idempotency handling
        else Duplicate nonce or store error
            V-->>C: Reject
        end
    end
```

**Crucial distinction:** `Mac.init(key)` does not verify *which client the key belongs to*. It only initializes the math operation with whatever key the developer supplies. Ensuring that “the key is active and belongs to the right client/audience” belongs to the **key resolver and authentication policy**, before calling `init`.

### 6.1 Selecting and Managing Versioned Secrets

The server may hold multiple keys for rotation, but must select a key strictly from a registered mapping:

```text
(clientId, keyId, audience) -> active SecretKey
```

After loading into `Mac.init`, compute the HMAC over a canonical request containing the matching identity fields. If the HMAC is valid without `clientId` bound into the signature, an attacker could attempt identity substitution in downstream layers.

Key initialization failures or KMS outages must never result in “allowing authentication to pass.” The application should classify internal outcomes clearly: unknown key/revoked key, invalid HMAC, invalid format, backend key store unavailable, replay store unavailable; the client only receives an appropriate response code and never sees keys or internal MACs.

### 6.2 Canonical Request Is a Byte Contract, Not an Arbitrary String

Example API signing requirements:

```text
hmac-v1
orders-api-prod
POST
/v1/orders?source=partner
application/json
client-123
key-2026-11
<unix-timestamp>
<random-nonce>
<sha256-hex-of-raw-body>
```

In this illustrative contract, lines are joined by LF `\n` with no trailing newline, using UTF-8. The exact HMAC input is the bytes of this string; `Mac.init` **does not canonicalize** methods, URIs, headers, or JSON on its own.

- Method/target/query must reflect the exact request at the verification point; rules for percent-encoding, slashes, duplicate parameters, query ordering, and casing must be agreed upon.
- If headers affect routing, tenant selection, or body interpretation, sign those headers or lock them down from a trusted source. Duplicate authentication headers or headers containing CR/LF must be rejected.
- Body hashing must use the exact bytes required by the contract. Re-serializing JSON before hashing can change the tag even when business data is identical.
- `Host`, `X-Forwarded-*`, or `X-Original-URI` are not inherently trustworthy because clients can forge them. The gateway must strip and reconstruct accurate values before the verifier uses them.

If client and server sign the same logical content using **different bytes**, they will get different MACs even when `Mac.init` is called properly.

### 6.3 Proxy/Gateway and Where Mac Is Initialized

If a gateway rewrites `/public/orders` to `/v1/orders` or translates HTTP/2 to HTTP/1.1, the verifier may observe a different target than the client signed. Decide whether HMAC verification occurs before or after rewriting and codify the handling in the contract. Test along the real path, including header casing, duplicate headers, body compression, URL encoding, and canonicalization.

`Mac.init` has no HTTP or gateway parameters: handling trust boundaries belongs to the **canonical request builder layer** and network layer, and cannot be solved by swapping keys or calling `init` multiple times.

### 6.4 Replay and Authorization Are Not Handled by Mac.init

Even when `Mac.init` succeeds and the HMAC tag matches, an old request can still be replayed with its old signature. Signed timestamps and nonces must be checked separately:

- Timestamp lies within the accepted window, e.g., ±300 seconds.
- Nonce has sufficient randomness and is **atomically claimed** in a shared store with a TTL long enough to cover the request's validity period.
- When the replay store times out, errors, or returns an unknown state, **fail closed**: stop before business logic.

A client with a valid HMAC must still pass authorization checks for action, resource, and tenant. For business actions like money transfers, pair with idempotency via a transaction ID or idempotency key so valid retries with a new nonce do not create duplicate transactions.

## 7. Error Handling When Calling Mac.init

| Scenario | Symptom | Proper Handling |
| --- | --- | --- |
| Algorithm not supported | `NoSuchAlgorithmException` at `Mac.getInstance` | Treat as configuration/deployment error; verify provider and algorithm |
| Incompatible key or key rejected by provider | `InvalidKeyException` at `Mac.init` | Reject operation; investigate key, mapping, and provider |
| MAC algorithm requires params and gets invalid ones | `InvalidAlgorithmParameterException` on params overload | Fix parameters per algorithm; HMAC-SHA256 usually uses `init(key)` |
| Secret/Key store unavailable | Unable to retrieve key before `init` | Fail closed, never fall back to a default secret |
| Client sends unknown or revoked key ID | No permitted key available | Reject authentication, never sequentially probe all secrets |
| Calling `doFinal` before `init` | Can throw `IllegalStateException` | Enforce ordering and fix programming error |
| Running concurrent requests on one `Mac` | Risk of mixing updates/keys across requests | Allocate a dedicated instance per computation |
| Tag sent with bad encoding or wrong length | Cannot compare MAC reliably | Parse Base64URL strictly, verify 32-byte tag, then compare bytes |
| Client and server use different key versions | HMAC mismatch | Use key ID, rotation policy, and proper auditing |
| MAC fails after passing through a proxy | Canonical bytes differ | Compare canonicalization rules at both ends; never skip verification |

**Never log** shared secrets, serialized key objects, expected MACs, or bodies containing sensitive information for debugging. Log allowed client/key ID identifiers, correlation ID, error category, non-sensitive provider/algorithm info, and processing time; restrict log read access.

## 8. Lab Exercises and Testing

### 8.1 Unit Tests for Mac.init and Lifecycle

| Test Case | Operation | Expected Result |
| --- | --- | --- |
| Valid key | Create key then `mac.init(key)`; sign `"abc"` | 32-byte HMAC-SHA256 tag |
| Same key, same bytes | Two independent `Mac` instances | Identical tags |
| Different key | Replace secret with another random key | Different tag; verification with wrong key fails |
| Different bytes | Flip one byte in message | HMAC mismatch |
| Chunking | `update("ab")`, `update("c")`, `doFinal()` | Equals `doFinal("abc")` |
| DoFinal reset | Sign `"abc"` twice sequentially on the same initialized instance | Identical tags |
| Key switch | Call `init(newKey)` before re-signing | Tag computed under the new key |
| Uninitialized | Call `doFinal` on object straight from `getInstance` | Cannot be used validly; expect `IllegalStateException` per API |
| Malformed tag | Base64URL with invalid characters | Rejected |
| Unsupported algorithm | Call `Mac.getInstance` with name unsupported by provider | Handle `NoSuchAlgorithmException`, do not run business logic |

### 8.2 Integrated HTTP Authentication Tests

The following cases do not test `Mac.init` in isolation, but verify that API usage is securely integrated into the HTTP flow.

| Scenario | Expected |
| --- | --- |
| Client provisioned with active key, request follows full contract | Valid MAC; proceeds to timestamp/nonce and authorization |
| Change signed method or URI, keep old tag | Invalid MAC |
| Change signed business header, keep old tag | Invalid MAC |
| Flip one body byte, keep old tag | Invalid MAC |
| Replay identical request | MAC may still match; nonce must block it |
| KMS returns no secret | Reject; never substitute a generated key |
| Key rotation within transition window | Only valid keys accepted; expired old keys rejected |
| Gateway rewrites URI/encoding | Same canonical bytes at trust boundary or explicit rejection |
| Two concurrent requests hit different nodes | Each calculation has its own `Mac`; nonce claim accepts only one request |
| Authenticated request lacks permission | Authorization layer rejects |

### 8.3 Extended Exercises

**Exercise 1 — Verify Chunked Updates:** Use one `SecretKeySpec` and two `Mac` objects. The first instance calls `update("hello")`, `update("world")`, then `doFinal()`. The second calls `doFinal("helloworld")`. Are the tags identical? What happens if a space is inserted between the two words?

**Exercise 2 — Key Switching:** Create key A and key B with `SecureRandom`. Initialize `Mac` with A and sign a message; call `init(B)` on the same instance and re-sign the same message. Compare with the result of a fresh instance initialized with B. Explain the role of `init` and how it differs from `reset`.

**Exercise 3 — HTTP Contract:** Build a canonical string containing method, raw target, content type, client ID, key ID, timestamp, nonce, and SHA-256 of the raw body. Use `Mac.init` with the secret looked up by client/key ID to verify the tag. Try altering the query, body, headers, and key ID; separate MAC errors from timestamp/nonce errors.

**Exercise 4 — Review Buggy Code:**

```java
static Mac SHARED_MAC; // Assumed initialized at startup

// Multiple requests/threads execute concurrently:
SHARED_MAC.init(keyForCurrentClient);
SHARED_MAC.update(canonicalBytes);
byte[] signature = SHARED_MAC.doFinal();
```

Explain why multiple requests sharing an instance can corrupt state and keys. Propose replacing it with a separate `Mac` per request or a thread-safe instance management design, and provide an illustrative concurrency test.

## 9. Self-Check Questions

1. Why can calling `Mac.getInstance("HmacSHA256")` and immediately calling `doFinal` fail?
2. How do `Mac.init(key)` and `Mac.init(key, params)` differ? Which overload is typically chosen for `HmacSHA256`?
3. Does `SecretKeySpec` check entropy or generate a random secret?
4. Must an HMAC-SHA256 key be strictly 32 bytes? Why is a 32-byte secret generated by a CSPRNG recommended?
5. What happens to the object's state after `doFinal()`? Does `reset()` erase the key?
6. Why is sharing a mutable `Mac` instance across multiple threads dangerous?
7. In HTTP HMAC, does `Mac.init` canonicalize JSON, URIs, or headers?
8. If the HMAC tag is valid but the timestamp is expired or the nonce has already been used, may the server run the business operation?
9. How does key rotation relate to `Mac.init`, the key resolver, and key IDs?
10. After a valid HMAC check, why must the server still enforce authorization?

**Key takeaway:** `Mac.init` is the step that **binds a key to a stateful MAC computation**. It must be called with the right key, right algorithm, and right client scope before `update`/`doFinal`. HMAC only verifies the bytes actually signed; HTTP request security also relies on consistent canonicalization, secret management, replay protection, gateway alignment, and authorization.
