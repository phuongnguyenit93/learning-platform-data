# Managing Mac Instances

## 1. Why Manage the `Mac` Lifecycle?

In Java, `javax.crypto.Mac` is an API in the **Java Cryptography Architecture (JCA)** used to compute a *Message Authentication Code*. In HMAC request authentication, the sender computes a MAC from a **shared secret** and the bytes of a **canonical request**; the receiver recomputes the MAC to verify the signature.

The problem goes beyond knowing how to call `Mac.getInstance("HmacSHA256")`. A `Mac` object has **mutable state**: it holds the algorithm and provider, receives a key during `init(...)`, ingests bytes incrementally via `update(...)`, and produces a tag during `doFinal(...)`. Improperly sharing an instance across requests or reusing an instance with the wrong key can yield invalid signatures, mix data across requests, or trigger hard-to-reproduce bugs under concurrency.

This lesson belongs to the **JCA Mac API** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The application scope is HTTP request authentication with HMAC and a shared secret, using a canonical request containing method, URI, headers, and/or body per a signing contract; it also addresses timestamp/nonce replay protection, key rotation, proxies/gateways, and separating authentication from authorization.

**Learning goal:** explain `Mac` state transitions, create and reuse instances properly, avoid multithreading bugs, design a signing/verifying service suited for a Java backend, and test lifecycle choices.

## 2. What States Does a `Mac` Object Have?

Common operations:

| API | Role | What to Remember |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Creates an object using the HMAC-SHA-256 algorithm from a JCA provider | **No key yet**; not ready to compute MAC |
| `mac.init(key)` | Initializes the instance with a secret key | Establishes initial state for MAC computation |
| `mac.update(byte[])` | Feeds a data chunk into the MAC calculation state | May be called multiple times, **in exact byte order** |
| `mac.update(byte[], offset, length)` | Feeds a slice of a byte array into the MAC | Array bounds must be exact to avoid under- or over-signing |
| `mac.update(ByteBuffer)` | Feeds remaining bytes of a buffer into the MAC | Mutates buffer `position`; manage buffer state |
| `mac.doFinal()` | Completes MAC over updated data | Returns tag and **resets to state right after most recent `init`** |
| `mac.doFinal(byte[])` | Updates with the entire array and finalizes | Convenient when message is already in a `byte[]` |
| `mac.reset()` | Discards `update`d but unfinalized data | **Keeps most recently initialized key**; does not wipe secret |
| `mac.getMacLength()` | Returns full tag length per provider/algorithm | Typically **32 bytes** for HMAC-SHA-256 |
| `mac.getProvider()` | Returns the selected provider | Useful for diagnostics and verifying runtime compatibility |

Typical state flow:

```mermaid
stateDiagram-v2
    [*] --> New : Mac.getInstance(...)
    New --> Ready : init(secretKey)
    Ready --> Updating : update(bytes)
    Updating --> Updating : update(moreBytes)
    Updating --> Ready : doFinal() returns tag
    Ready --> Ready : doFinal(emptyMessage) or reset()
    Updating --> Ready : reset() discards partial data
    Ready --> Ready : init(newKey)
    Updating --> Ready : init(newKey)
    Ready --> [*] : out of scope
```

This diagram illustrates **logical API states**, not an automatic JVM resource lifecycle manager. After `getInstance` without `init`, calling `update` or `doFinal` is an invalid state transition and can throw `IllegalStateException`. Once `init`ed, an instance can process one or more messages **sequentially**, provided each message finishes or is reset and the active key matches that message.

### 2.1. Does `doFinal()` Reset the Instance?

**Yes.** Per the `javax.crypto.Mac` contract, after `doFinal()` finishes computing the MAC, the instance resets to the state it held immediately following the most recent `init(...)`. Thus, on **one thread with the same key**, you can sign two messages sequentially:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));

byte[] tagA = mac.doFinal(messageA); // Finalize and reset
byte[] tagB = mac.doFinal(messageB); // Sign messageB from clean state
```

`tagB` is the MAC of **messageB**, not of `messageA + messageB`. Still, this does **not** permit two concurrent requests to share `mac`; `Mac` is stateful and must not be assumed thread-safe.

### 2.2. What Does `reset()` Do?

`reset()` clears **data accumulated in the ongoing calculation**, returning the instance to the state immediately after the last `init`. It is useful when processing a message that must be aborted before `doFinal`:

```java
mac.init(key);
mac.update(prefixBytes);

// Detect invalid request, discard partially signed data:
mac.reset();

// Can sequentially reuse the same key for another message:
byte[] cleanTag = mac.doFinal(anotherMessage);
```

**`reset()` does not erase the key, does not return the instance to the “uninitialized” state, and does not guarantee wiping all secret copies from memory/provider.** When switching clients or rotating keys, select the right key and call `init(newKey)`; in multi-client services, it is usually simpler to create a **fresh instance per computation**.

## 3. Why Not Share One `Mac` Across Requests?

A Spring bean is commonly created as a **singleton** and accessed concurrently by many HTTP requests. That works well for stateless services, but is unsuitable for holding a shared `Mac` without strict access isolation.

**Flawed design:**

```java
// Do not use this pattern in multi-threaded applications.
public final class UnsafeSigner {
    private final Mac mac;

    public UnsafeSigner(byte[] secret) throws Exception {
        mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
    }

    public byte[] sign(byte[] message) {
        return mac.doFinal(message); // Multiple threads can interleave
    }
}
```

Suppose requests A and B call `sign` simultaneously. One thread executing `update/doFinal` while another mutates state produces undefined results. If the application also switches keys via `init(...)` on the shared instance, the risk escalates: request A could be signed with B's key or yield a corrupt MAC.

```mermaid
sequenceDiagram
    participant A as Thread A / client A
    participant M as Shared Mac
    participant B as Thread B / client B
    A->>M: init(keyA)
    A->>M: update(canonicalA)
    B->>M: init(keyB)
    B->>M: update(canonicalB)
    A->>M: doFinal()
    Note over M: State/key was overwritten by B
    M-->>A: Wrong or unpredictable tag
```

**Principle:** algorithm config objects, key resolvers, or signing services may be singletons, whereas a **`Mac` instance actively processing a message should be scoped to a single computation or exclusively owned by one thread at a time**.

## 4. Recommended Pattern: Create a Fresh Instance Per Sign or Verify Operation

For typical HTTP APIs, the clearest and safest pattern is a **stateless signer**: each call fetches the right secret, allocates a fresh `Mac`, calls `init`, computes the MAC, and lets the object go out of scope.

```java
import java.security.GeneralSecurityException;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256Signer {
    private static final String ALGORITHM = "HmacSHA256";

    private HmacSha256Signer() {}

    public static byte[] sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");

        if (secret.length == 0) {
            throw new IllegalArgumentException("Secret must not be empty");
        }

        // Local variable: each call owns its own Mac state.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }
}
```

In this example, `canonicalBytes` **has already been built** by the protocol's canonicalization step; never let the signer guess how to assemble HTTP fields. The signing contract must precisely define the order of method, URI, protected headers, body hash, timestamp, and nonce, as well as how every byte is encoded.

**Benefits of local instances:**

- No shared MAC state mutated concurrently by two threads.
- Easy to bind a specific secret/`keyId` to an exact request.
- Mid-flight exceptions cannot poison MAC state reused by later requests.
- Keeps singleton services simple: no `synchronized` lock around a shared `Mac`.
- Naturally compatible with concurrent request models and virtual threads; avoids tying secrets to long-lived threads.

Creating a new `Mac` carries some cost depending on provider/JVM, but **never optimize with pooling or `ThreadLocal` before measuring**. For most APIs, correctness, maintainability, and clean key boundaries outweigh unmeasured micro-optimizations.

### 4.1. Verifying HMAC from a Base64 Header

A verifier must avoid both concurrency bugs and “accepting arbitrary-length signatures.” Example using a **full 32-byte HMAC-SHA-256** encoded in standard padded Base64:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;

public final class HmacSha256Verifier {
    private HmacSha256Verifier() {}

    public static boolean verify(byte[] secret, byte[] canonicalBytes,
                                 String signatureBase64)
            throws GeneralSecurityException {
        // 32-byte tag => standard padded Base64 is exactly 44 chars.
        if (signatureBase64 == null || signatureBase64.length() != 44) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (supplied.length != 32) {
            return false;
        }

        // Enforce contract encoding; string comparison here
        // checks only public syntax, not secret MAC values.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(signatureBase64)) {
            return false;
        }

        byte[] expected = HmacSha256Signer.sign(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

Key points:

1. `HmacSha256Signer.sign` creates a **fresh `Mac` per verification**, so concurrent requests do not contend over state.
2. `MessageDigest.isEqual` compares **MAC bytes**, rather than `String.equals` on two secret signatures or a hand-written loop stopping at the first mismatched byte.
3. The server dictates algorithm, tag length, and encoding via the **trusted contract**; never read tag length from the client's signature to truncate the expected tag.
4. If the contract uses a **16-byte truncated tag**, the verifier must enforce a fixed policy comparing strictly the **first 16 bytes** of the full HMAC. Never silently accept both 16 and 32 bytes unless the protocol version permits it.
5. This method only verifies **HMAC**. Timestamp, nonce, key validity, authorization, and business processing must be checked separately.

Handle compromised or corrupted secrets through key management processes. Never log secrets, raw tags, or canonical requests containing sensitive data.

## 5. Using `update(...)` and `doFinal()` for Canonical Requests

`Mac` allows incremental computation as long as **the combined byte sequence and order match the target message identically**. Both forms below produce identical results with the same key:

```java
byte[] fullMessage = "POST\n/v1/payments\nbody-hash"
        .getBytes(StandardCharsets.UTF_8);

Mac first = Mac.getInstance("HmacSHA256");
first.init(new SecretKeySpec(secret, "HmacSHA256"));
byte[] tagOneShot = first.doFinal(fullMessage);

Mac second = Mac.getInstance("HmacSHA256");
second.init(new SecretKeySpec(secret, "HmacSHA256"));
second.update("POST\n".getBytes(StandardCharsets.UTF_8));
second.update("/v1/payments\n".getBytes(StandardCharsets.UTF_8));
second.update("body-hash".getBytes(StandardCharsets.UTF_8));
byte[] tagIncremental = second.doFinal();

// tagOneShot and tagIncremental must be equal.
```

This illustrates the **JCA Mac API**, not a canonical request contract sufficient to protect real payments: production protocols must specify query, headers, timestamp, nonce, and body hash, keeping data identical on both sides through gateways.

### 5.1. Common Mistakes with `update`

- **Missing or extra delimiters:** signing `"POST" + "/v1/payments"` differs from signing `"POST\n/v1/payments"`.
- **Wrong charset:** using the OS default charset on one side and UTF-8 on the other.
- **Wrong order:** swapping header or query parameter positions without a uniform canonical rule.
- **Mutating body after signing:** client hashes one JSON representation, then the HTTP library serializes JSON differently.
- **Reusing an instance without `doFinal/reset`:** leftover data from an earlier request remains in processing state.
- **Feeding the same field twice:** calling `update(methodBytes)` and then `doFinal(canonicalBytes)` when `canonicalBytes` already contains the method.
- **Misusing `ByteBuffer` bounds:** `update(ByteBuffer)` consumes bytes from `position` to `limit`; if the buffer is already at its limit, zero bytes remain to sign.

For HTTP request authentication, the most reliable approach is constructing **one explicit canonical byte array**, validating it against test vectors, and signing it. Stream incrementally only when necessary and when exact ordering, separators, encodings, and byte boundaries are guaranteed.

### 5.2. Large Bodies and Streaming Processing

If the contract signs the **SHA-256 hash of the body**, the sender must compute the hash from the **exact body bytes transmitted** before building the canonical request containing that body hash. For large bodies, SHA-256 can be streamed; however, **never assume** calling `Mac.update(chunk)` directly on the body matches a contract that signs **hex SHA-256(body)**.

Two distinct designs:

```text
Contract A:
  HMAC(secret, method + path + ... + hex(SHA256(bodyBytes)))

Contract B:
  HMAC(secret, method + path + ... + rawBodyBytes)
```

Both can be valid if carefully designed, yet their **signatures are incompatible**. Sender and verifier must agree precisely on what `Mac` receives, how reverse proxies are prevented from altering the body, and at which layer compression/decompression occurs.

## 6. When Is Reusing a `Mac` Reasonable?

In a **sequential** task with the same algorithm and same secret, `Mac` can be reused:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));

for (byte[] message : messages) {
    byte[] tag = mac.doFinal(message); // Resets after each call
    persistTag(tag);
}
```

This pattern is safe only when there is **no concurrent access** and no other request can touch the state. When switching keys, you must call `mac.init(new SecretKeySpec(nextSecret, "HmacSHA256"))` at the right point before signing the next message.

| Strategy | When Appropriate? | Risks / Trade-offs |
| --- | --- | --- |
| **New instance per computation** | Default for servers handling concurrent HTTP across multiple clients/keys | Incurs provider instantiation/init cost, yet easy to reason about |
| **Sequential reuse, same key** | Batch processing within a clear single-threaded scope | Easy to overlook reset/reinit on error branches |
| **`ThreadLocal<Mac>`** | Consider only with profiling and strict thread/key lifecycle controls | Thread pools retain state long-term, cross-client key mix-ups, harder rotation, memory retention |
| **`Mac` pool** | Only with proven bottleneck and exclusive checkout policy | Concurrency management, key isolation, reset/reinit, error paths tainting pool |
| **`synchronized` around a shared `Mac`** | Technically ensures mutual exclusion | Serializes all requests, scales poorly, easy to lock the wrong scope |
| **`Mac.clone()` if provider supports it** | Cases wanting to clone pre-initialized state | **Not guaranteed** across all providers; never rely on it as the default thread-safety mechanism |

### 6.1. Why Can `ThreadLocal<Mac>` Be Dangerous?

In a multi-tenant backend, a thread from a thread pool handles **client A**'s request and is later reused for **client B**. If `ThreadLocal` holds a `Mac` initialized with `keyA` and the code forgets `init(keyB)`, request B gets computed with key A.

Even when code always re-`init`s, `ThreadLocal` can keep instances and key material alive longer than expected. Key rotation or emergency revocation also has to ensure no caches keep using old secrets. On long-lived thread pools, `ThreadLocal` should be cleared via `remove()` when appropriate; designs must handle key changes and exceptions cleanly. Avoid `ThreadLocal` just to save one `getInstance` call without compelling benchmark evidence.

### 6.2. Why Is `clone()` Not a Default Solution?

JCA provides `Mac.clone()` when the underlying implementation supports cloning. Some providers throw `CloneNotSupportedException`. If cloned mid-message, the clone carries intermediate state; never treat it as a “blank” fresh instance without knowing the exact clone point. Service designs must work properly **even when a provider does not support cloning**.

## 7. Key Rotation and Per-Instance Key Boundaries

A server typically verifies signatures for multiple clients, each potentially having multiple `keyId`s across rotation cycles. The safe pattern resolves **`clientId` + `keyId`** before creating the MAC:

```text
Request received from Internet
      |
      v
Read clientId/keyId (not yet trusted as authenticated)
      |
      v
Lookup valid key config for that client
      |
      v
Create new Mac -> init(secret for that keyId)
      |
      v
Compute HMAC over defined canonical request
      |
      v
Compare tag -> authenticate client if valid
      |
      v
Check timestamp/nonce and enforce authorization
```

Initially, `clientId` and `keyId` are merely **key lookup hints**, not proof of identity. They should be bound into the canonical request or trusted context of the signing contract to prevent identity/key-version tampering outside protected data.

During rotation:

1. Provision a new secret with its own `keyId`; during the transition window, the server may allow both old and new keys per policy.
2. The sender uses the **matching key ID and secret pair** within a single signing operation; avoid races where a header carries the new ID while `Mac.init` uses the old secret.
3. The verifier uses the secret for the **exact active client/`keyId`**, never a `Mac` carrying state from another request.
4. Revoke old keys on schedule, even if `Mac` objects initialized with the old key still exist in any pool or cache.
5. If a secret is compromised, replay protection cannot stop an adversary from minting new requests; revoke the key, rotate secrets, and audit permissions.

**Note:** `mac.reset()` only resets in-progress data and **never switches to a new key**. Using a different secret requires calling `init(...)`; creating a fresh instance is usually simpler and reduces cross-key leakage risks.

## 8. Selecting JCA Algorithms and Providers

When calling:

```java
Mac mac = Mac.getInstance("HmacSHA256");
System.out.println(mac.getAlgorithm());  // HmacSHA256
System.out.println(mac.getMacLength());  // Typically 32 bytes
System.out.println(mac.getProvider().getName());
```

JCA locates a provider supporting the algorithm based on the environment's security configuration. Provider choice can affect performance, system characteristics, HSM support, or compliance requirements.

Guidelines to apply:

- **Never accept arbitrary MAC algorithm names from clients** and pass them into `Mac.getInstance(userInput)`. Keep a server allowlist tied to the **signing contract version**.
- If the system requires a specific provider, use the `Mac.getInstance(algorithm, provider)` overload per deployment policy and test compatibility in the real environment. Never silently fall back to a weaker or unintended provider when the required provider fails.
- `Mac.getMacLength()` is the **full MAC** size of the algorithm/provider; if the contract specifies a **truncated tag**, truncation happens at the protocol layer and the verifier must still enforce an exact byte count.
- `Mac` can throw `NoSuchAlgorithmException` if the algorithm is missing, or `InvalidKeyException` if the key is unsuitable. Handle these safely as configuration/key failures without returning secret contents or sensitive stack traces to clients.
- Cloning support and initialization overhead can vary across providers; never build lifecycle logic assuming all providers behave identically beyond API guarantees.

For applications with special cryptographic requirements, verify algorithm, provider, and key-management support before production rollout.

## 9. Integrating `Mac` into HTTP Request Authentication

`Mac` only computes and verifies **a signature over the bytes fed to it**. A complete HMAC request authentication system clearly separates responsibilities:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Validate structure and input limits]
    B --> C[Lookup clientId/keyId in key store]
    C --> D[Check timestamp within allowed window]
    D --> E[Build canonical request from method URI headers body]
    E --> F[Create local Mac and init right secret]
    F --> G[Compute HMAC then compare tag]
    G --> H{Signature valid?}
    H -- No --> X[Reject request]
    H -- Yes --> I[Accept nonce via atomic operation]
    I --> J{Nonce fresh?}
    J -- No or store error --> X
    J -- Yes --> K[Establish authenticated principal]
    K --> L[Authorize scope merchant resource]
    L --> M[Idempotency and business logic]
```

Areas that must be protected:

**Canonical request:** The signing contract must define method, URI, query, business-significant headers, body/body hash, ordering, encoding, and delimiters. Sender and server must compute over **the same byte sequence**. If a proxy/gateway rewrites paths, alters queries, or re-serializes JSON, verify at the right boundary or use trusted original metadata.

**Replay:** Even with a valid HMAC tag, a copy of the request can be replayed. Timestamp and nonce must be **included in the canonical request**, and the server must record nonces per principal using an **atomic insert-if-absent** operation. Accept/record nonces **only after the signature passes**, preventing forged requests from burning nonces.

**Key rotation:** `Mac.init` must use the secret belonging to the active client/`keyId`. Accepting multiple keys during migration requires explicit expiration and revocation policies.

**Authorization:** HMAC proves the sender knows the matching secret and that signed data was not altered. It **does not automatically prove permission** to act on a specific merchant, resource, or scope. Authorization runs after authentication.

**Retry/idempotency:** When a client retries a sensitive operation, it needs a **new** timestamp/nonce/signature while preserving the business idempotency key. Anti-replay nonces do not automatically prevent duplicate transaction execution.

## 10. Handling Errors and Secrets Across the MAC Lifecycle

An error in one request must never corrupt processing state for subsequent requests. With **local instances**, when an error occurs while constructing canonical bytes or computing HMAC, the old object simply goes out of scope; the next computation starts with a fresh instance.

Operational principles:

1. **Protect keys:** retrieve secrets from a secret manager/KMS or equivalent store; never hard-code in Java source, transmit in HTTP headers, or log.
2. **Never trust input:** enforce limits on request size, signature headers, and Base64 before decoding; validate method, URI, and canonical fields per contract.
3. **Avoid leaking sensitive causes:** return uniform error responses per API spec; log error codes and request IDs server-side without exposing secrets, MACs, or sensitive personal data in canonical requests.
4. **Provider/key errors must fail closed:** if JCA cannot instantiate or initialize `Mac` with the right algorithm/key, never let the request bypass checks for availability's sake.
5. **Do not assume `Arrays.fill(secret, 0)` wipes every copy:** `SecretKeySpec` and providers may copy key material. Clearing application arrays when done can reduce exposure windows, provided it aligns with key lifecycle and avoids wiping arrays still needed elsewhere.
6. **Never cache `Mac` indefinitely:** instances can retain state tied to old secrets. Audit cache/pool lifecycles if implemented.
7. **Test gateways and multi-instance setups:** every node must construct canonical bytes and select keys identically; local `Mac` instances solve intra-JVM state races, not cross-node replay-store synchronization.

## 11. Common Bugs and Fixes

| Symptom | `Mac` or Architectural Cause | Fix |
| --- | --- | --- |
| Signatures succeed intermittently under heavy load | Sharing a `Mac` across threads | Use a local instance per computation |
| Tenant B's signature fails after Tenant A's request | Reusing `MAC`/`ThreadLocal` holding `keyA` | Fetch right key per client/`keyId`; create fresh or mandate `init` |
| New request's MAC differs from standalone calculation | Forgot `doFinal/reset` after prior `update` | Finalize/reset each message; prefer fresh instance |
| Still signs with old key after `reset()` | Misunderstanding `reset` as wiping the key | Call `init(newKey)` or create new instance |
| `IllegalStateException` | Calling `update`/`doFinal` before `init` | Enforce `getInstance → init → update/doFinal` |
| `NoSuchAlgorithmException` | Algorithm missing from providers | Configure right algorithm/provider for runtime |
| `InvalidKeyException` | Malformed key or rejected by provider | Validate key data and provider contract |
| MAC mismatches despite signing identical JSON object | Body/canonical bytes differ between sender and verifier | Test vectors with canonical bytes, body hash, URI/header order |
| API gateway breaks signatures | Path/headers/body mutated between parties | Verify before rewrite or preserve trusted representation |
| Old validly signed request executes twice | Missing timestamp/nonce or non-atomic replay store | Add time check and shared atomic nonce store |
| Client signs validly yet gets 403 | Lacks resource permissions | Check authorization independently from authentication |
| Abnormally short signature tag accepted | Verifier lets client dictate comparison length | Fix algorithm, tag byte length, and encoding in contract |

## 12. Testing the `Mac` Lifecycle

To verify correctness, test suites should separate **HMAC computation** from **HTTP authentication flow** and use independent test vectors.

### 12.1. Known HMAC-SHA-256 Vector

Cryptographic test example (test data only; **never use as a production secret**):

```text
Key: 20 bytes, each byte = 0x0b
Message (ASCII/UTF-8): "Hi There"
HMAC-SHA-256 expected (hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

When writing unit tests, pass this key and message to `HmacSha256Signer.sign` and compare the hex output against the expected vector. This checks algorithm and key-byte handling, **not HTTP canonicalization**.

### 12.2. Test Case Suite

| Test | Execution | Expected |
| --- | --- | --- |
| Fresh instance | Sign same message + secret with two new `Mac`s | Identical tags |
| One-shot vs. incremental | Compare `doFinal(allBytes)` with multiple `update`s then `doFinal()` | Identical tags when byte order matches |
| Reset after `doFinal` | Use same `Mac` to sign two messages sequentially | No bytes leak from previous message |
| Reset on abort | `update(partial)` → `reset()` → `doFinal(newMsg)` | Matches fresh instance signing `newMsg` |
| Reinit key | `init(keyA)` → sign → `init(keyB)` → sign | Results match each respective key |
| Uninitialized | `getInstance` then call `doFinal` | Rejected due to invalid state |
| Concurrent requests | Multiple threads calling stateless signer | Every tag matches its message/key; no race |
| Tenant isolation | Interleave client A/B with different keys | No state or secret mixing |
| Reject revoked key | Key resolver marks old key invalid | Request rejected before verify/acceptance |
| 1-bit tag tamper | Flip one byte of signature | Verifier rejects |
| Wrong tag length/encoding | Send short, long, or syntactically invalid Base64 | Verifier rejects |
| Tamper method/URI/body | Keep old tag, alter signed field | HMAC mismatch |
| Replay | Resend valid request with used nonce | Blocked at anti-replay layer |
| Proxy rewrite | Compare canonical bytes before/after gateway | Detects contract drift and fixes verification point |

**Never use a buggy shared `Mac` as an expected concurrency test baseline**: race conditions may not trigger on every run. Tests should verify correctness with local instances; code reviews and design checks ensure no mutable `Mac` is shared in singletons.

### 12.3. Measure Performance Before Optimizing

If profiling actually shows `Mac.getInstance/init` is a bottleneck, benchmark using **production-like** provider, JVM, secret source, thread count, and canonical request size. Any optimization such as thread-local, object pooling, or cloning must be verified for **isolation, key rotation, exception paths, and memory security**. Never trade correctness for unmeasured speedups.

## 13. Case Study Exercise

A Java Spring Boot API verifies HMACs for partners A and B. The server handles concurrent requests, uses keys identified by `keyId`, and sits behind a reverse proxy. The development team proposes:

```java
// Flawed design: Mac is a shared field in a singleton bean.
@Service
class HmacAuthService {
    private final Mac mac = Mac.getInstance("HmacSHA256");

    boolean verify(Request req) {
        mac.init(resolveKey(req.clientId(), req.keyId()));
        byte[] expected = mac.doFinal(canonicalize(req));
        return MessageDigest.isEqual(expected, req.signatureBytes());
    }
}
```

The snippet above is **Java/Spring pseudocode for flaw analysis**, not a compilable class (e.g., missing exception handling and types). Answer:

1. When A and B send requests concurrently, what can happen even though each call runs `mac.init(...)`?
2. If you replace the `mac` field with `ThreadLocal<Mac>`, what risks remain in a multi-tenant system and during key rotation?
3. If the developer calls `mac.reset()` between two requests, does that guarantee switching from key A to key B?
4. If the server allocates a new `Mac` per request yet canonicalization differs from the sender because a proxy rewrote the path, will the HMAC match?
5. If the tag is valid yet the nonce was already used, which layer must block the request? If the client lacks permission for the merchant, which layer decides?
6. If `Mac` creation overhead climbs, what should the team do before introducing a pool?

**Hints:** (1) `Mac` has mutable state and multiple threads can overwrite each other mid-operation; (2) risks of retaining old secrets, mixing keys, and thread-pool retention remain; (3) no, `reset` keeps the key—must `init` with the other key or allocate fresh; (4) no, canonical bytes must align at the verification point; (5) anti-replay via timestamp/nonce and separate authorization; (6) profile, benchmark, and test correctness against the actual provider.

## 14. Summary of Design Rules

`Mac` in JCA is **a stateful cryptographic engine**. The standard lifecycle is **`getInstance → init → update/doFinal`**. `doFinal` and `reset` restore computation state under the **most recently initialized key**; they do not switch keys, eliminate shared-secret management requirements, or make `Mac` thread-safe.

For HMAC HTTP request authentication, the simple and reliable model is a **stateless service + one local `Mac` per computation**, paired with a precise canonical request contract, client/`keyId`-scoped key lookup, safe tag comparison, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and independent authorization. Optimize `Mac` reuse only when backed by performance measurements and proven isolation across requests, clients, and secret versions.
