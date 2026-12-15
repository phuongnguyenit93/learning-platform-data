# `Mac.reset()` in Java: Resetting HMAC State While Keeping the Key

> **Chapter:** JCA Mac API  
> **Lesson:** `Mac.reset`  
> **Context:** HTTP request authentication using HMAC and a shared secret, with a canonical request covering method, URI, headers, or body per a signing contract. This lesson dives into the **lifecycle of a `javax.crypto.Mac` object**, specifically the role of `reset()` across multiple requests, mid-flight errors, and key changes.

## 1. What Does `Mac.reset()` Do?

In the Java Cryptography Architecture (JCA), `javax.crypto.Mac` represents a stateful **Message Authentication Code** computation. When using HMAC-SHA256, each `update(...)` call appends bytes to the message currently being computed. The method:

```java
public final void reset()
```

returns the `Mac` object **to the state immediately following its most recent `init(...)` call**. It discards the **message portion fed via `update(...)`** so you can begin computing a MAC for **a new message with the same key**.

In other words:

- `init(key)`: configures the credential/key for the `Mac` object.
- `update(bytes)`: appends bytes to the **current message**.
- `reset()`: discards the in-progress message and returns to the initial state **with the initialized key**.
- `doFinal()`: finalizes and returns the tag, while **automatically resetting** to the initialized state.
- `doFinal(bytes)`: processes `bytes` after whatever was `update`d, finalizes, and **automatically resets**.

Therefore, `reset()` is **not equivalent** to `init(newKey)`, does not erase or revoke the shared secret, does not generate a new nonce, and does not alter the signing contract version.

**Core rule:** To start **a new message with the same key**, use `reset()` or simply continue after a successful `doFinal()`. To use **a different key**, you must call `init(...)` with the new key.

Per the Java SE specification, all `doFinal(...)` variants return `Mac` to its initialized state so it can continue to be used with the same key.

## 2. Lifecycle and States of a `Mac` Object

```mermaid
stateDiagram-v2
    [*] --> Created: Mac.getInstance("HmacSHA256")
    Created --> Initialized: init(keyA)
    Initialized --> Accumulating: update(part1)
    Accumulating --> Accumulating: update(part2)
    Accumulating --> Initialized: reset()
    Accumulating --> Initialized: doFinal() returns tag
    Initialized --> Initialized: doFinal() returns empty tag
    Initialized --> Initialized: init(keyB) switches key
```

The states in this diagram are a **conceptual model for understanding the API**, not an official JCA enum type.

| Call | Prior `update` Content | Key / Algorithm | Result |
| --- | --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | None | Algorithm selected, **no key yet** | Creates object, not ready to sign. |
| `mac.init(keyA)` | Starts a fresh MAC session | Sets key A | Enables `update` / `doFinal`. |
| `mac.update(A)` | Records A | Still key A | Accumulates message; does not return tag yet. |
| `mac.update(B)` | Records `A || B` | Still key A | Accumulates B as well. |
| `mac.reset()` | **Discards A and B** | **Still key A** | Ready to sign another message. |
| `mac.doFinal(C)` | Processes C (plus any bytes `update`d since last reset) | Still key A | Returns tag then auto-resets. |
| `mac.doFinal()` | Processes existing message portion | Still key A | Returns tag then auto-resets. |
| `mac.init(keyB)` | Starts a fresh MAC initialization | **Switches to key B** | Begins authenticating with a different credential. |

`update` does not return a tag; `doFinal` completes the calculation. Without a prior successful `init`, `update` and `doFinal` cannot be used validly and may throw `IllegalStateException`. **Calling `reset()` before `init()` is not a way to initialize `Mac`.**

### Easy Mathematical Mental Model

Suppose `K` is a shared secret:

```text
mac.init(K)
mac.update("POST")
mac.update("/v1/orders")
mac.doFinal()
    -> HMAC(K, "POST" || "/v1/orders")
    -> Auto-resets, still K

mac.update("GET")
mac.doFinal()
    -> HMAC(K, "GET")                // does not contain "POST/v1/orders"

mac.update("UNFINISHED")
mac.reset()
mac.update("DELETE")
mac.doFinal()
    -> HMAC(K, "DELETE")             // discarded "UNFINISHED"
```

This example uses short strings purely to explain `Mac`. **In HTTP request auth, you must sign the full canonical request/string-to-sign per your contract, not simply concatenate method and path like this example.**

## 3. When to Call `reset()`, and When Not Needed?

| Scenario | Approach | Explanation |
| --- | --- | --- |
| Just called `init(key)` and starting the first request | No `reset()` needed | Object is already in the freshly initialized state. |
| `doFinal()` succeeded; continuing to sign another message with the same key | Can call `update` immediately | `doFinal` already auto-reset. |
| `doFinal(input)` succeeded | Can call `update` immediately | This variant also auto-resets. |
| Partially `update`d, then the request is canceled/truncated/invalid | **Call `reset()` before reusing with the same key** | Prevents leaking bytes from the aborted request into the next request. |
| Recomputing HMAC for a different signing input, discarding old data | `reset()`, then `update` new data | Drops accumulated bytes. |
| Switching from client A's key to client B's key | **`init(keyB)`** | `reset` keeps key A. |
| Have a new `Mac` not yet `init`ed | **`init(key)`**, do not rely on `reset` | `reset` does not provide a key. |
| Revoking a secret, wiping secrets from memory, blocking replay, or resetting principal | Use appropriate mechanisms outside `Mac` | `reset` only manages MAC state; it does not clear policies or business data. |

### Critical Mistake: Calling `reset` Between Parts of the **Same** Request

Suppose the signing contract requires:

```text
bytesToSign = canonicalHeadersBytes || bodyDigestBytes
```

Wrong:

```java
mac.update(canonicalHeadersBytes);
mac.reset();                    // Wrong: erases canonical headers!
mac.update(bodyDigestBytes);
byte[] tag = mac.doFinal();     // Signs only bodyDigestBytes
```

Right:

```java
mac.update(canonicalHeadersBytes);
mac.update(bodyDigestBytes);
byte[] tag = mac.doFinal();     // Signs both parts
```

Any section separators, encodings, LF delimiters, body hashes, or versions must have their **byte order** and concatenation rules clearly defined by the signing contract. `reset` is a boundary between **two distinct MAC computations**, not a separator between parts of the same signing input.

## 4. Java 17+ Example: Proving `reset()` Keeps Key and Discards Message

The following example runs standalone on Java 17+ using standard JCA APIs. The key value in the example is **test data**, not a production secret.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class MacResetDemo {
    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static Mac createMac(byte[] key) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac;
    }

    public static void main(String[] args) throws Exception {
        byte[] key = utf8("test-key-for-learning-only");
        Mac mac = createMac(key);

        mac.update(utf8("discard-me"));
        mac.reset();                       // Discards "discard-me", keeps key.

        byte[] afterReset = mac.doFinal(utf8("message-B"));
        byte[] fromFresh = createMac(key).doFinal(utf8("message-B"));

        if (!MessageDigest.isEqual(afterReset, fromFresh)) {
            throw new AssertionError("reset() did not discard old input");
        }

        // doFinal() auto-resets, so compute another message right away.
        byte[] next = mac.doFinal(utf8("message-C"));
        byte[] expectedNext = createMac(key).doFinal(utf8("message-C"));

        if (!MessageDigest.isEqual(next, expectedNext)) {
            throw new AssertionError("doFinal() did not reset state");
        }

        // Without reset between updates, bytes concatenate into the same message.
        mac.update(utf8("message-"));
        byte[] concatenated = mac.doFinal(utf8("B"));
        byte[] expectedConcatenated =
                createMac(key).doFinal(utf8("message-B"));

        if (!MessageDigest.isEqual(concatenated, expectedConcatenated)) {
            throw new AssertionError("update() + doFinal(input) mismatch");
        }

        System.out.println("PASS: reset, doFinal and update semantics");
        System.out.println("HMAC-SHA256(message-B): "
                + HexFormat.of().formatHex(afterReset));
    }
}
```

Three checks verify these properties:

1. `reset()` after `update("discard-me")` makes the next tag match a brand-new `Mac` initialized with the same key and processing only `message-B`.
2. After `doFinal`, no extra `reset` is needed to compute the tag of `message-C` under the same key.
3. `update("message-"); doFinal("B")` is equivalent to computing the HMAC over `message-B`, **not** `B` alone.

`HexFormat.of().formatHex(...)` only formats the tag for observation **in this test example**. In production, never log real tags or shared secrets without legitimate need and appropriate safeguards.

## 5. `Mac.reset()` in the HTTP Request Authentication Loop

A client signing HTTP requests per a contract can use HMAC-SHA256 as follows:

```text
HTTP request
  -> Extract method, URI, signed headers per contract
  -> SHA-256(raw body bytes), if contract signs body digest
  -> Build normalized canonical request
  -> Build string-to-sign (version, canonical request, metadata ...)
  -> HMAC-SHA256(secret, bytesToSign)
  -> Send keyId, timestamp, nonce, and signature
```

The server repeats the process to compute the expected tag itself. The `Mac` object is only responsible for **computing the MAC over `bytesToSign`**. It does not normalize URIs, select key IDs, or enforce authorization.

### 5.1. Illustrative Signing Contract

Suppose the service defines:

```text
stringToSign =
  "HMAC-SHA256/v1\n"
  + METHOD + "\n"
  + CANONICAL_URI + "\n"
  + CANONICAL_SIGNED_HEADERS + "\n"
  + HEX_SHA256_RAW_BODY
```

The `METHOD`, `CANONICAL_URI`, and `CANONICAL_SIGNED_HEADERS` components must follow specific rules for Unicode, percent-encoding, query parameters, whitespace, duplicate headers, and LF delimiters. **This is a structural example, not a complete canonicalization specification.**

Client signs each request:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));

// stringToSign was built completely per the signing contract.
byte[] tag = mac.doFinal(stringToSign.getBytes(StandardCharsets.UTF_8));

// After doFinal(), mac auto-resets with the same secretBytes.
// When signing another request with the SAME key, doFinal(...) can be called again.
```

On the server side, the verifier fetches `secretBytes` from a trusted credential registry by `keyId`, reconstructs `stringToSign` from the received request, and compares tags via `MessageDigest.isEqual(expected, supplied)` after validating signature format/length. Only when all required checks pass is the authenticated principal assigned.

### 5.2. Aborting a Multi-Part Request Mid-Flight

In a streaming design, `Mac` can be updated incrementally across well-defined parts of the signing input:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));

try {
    mac.update(canonicalPrefixBytes);
    // Example helper that enforces limits and reads the next signing part:
    mac.update(nextSigningPartBytes);

    byte[] tag = mac.doFinal(); // Auto-resets.
    // Use tag per contract; never log secret.
} finally {
    mac.reset(); // Helpful if an error occurs after one or more updates.
}
```

`reset()` inside `finally` is a **safeguard for aborted computations**. After a successful `doFinal()`, `reset()` in `finally` is redundant and does not alter the returned tag. The example assumes `mac` is already `init`ed and used by **a single thread**.

**Note:** `Mac` does not automatically limit byte counts, validate request bodies, verify freshness, or roll back business state. If a request is rejected mid-flight, manage HTTP streams, byte buffers, security contexts, and transactions separately.

### 5.3. Do Not Reset Between Computing HMAC and Verifying the Tag

A common design bug:

```text
Verifier calls mac.update(canonicalRequest)
          -> mac.reset() before doFinal()
          -> mac.doFinal()
```

The result is the tag for the **empty message**, not the canonical request. Place `reset()` after receiving the tag (if still needed), or when **canceling the computation**; never use it as a “cleanup” step right before fetching the result.

## 6. Shared Secrets, Key Rotation, and `reset`

### 6.1. Reset Does Not Switch Keys

```java
// Fixed test data to clarify API behavior, never use in production.
byte[] keyA = "demo-key-A".getBytes(StandardCharsets.UTF_8);
byte[] keyB = "demo-key-B".getBytes(StandardCharsets.UTF_8);
byte[] messageOfClientA = "request-A".getBytes(StandardCharsets.UTF_8);
byte[] messageOfClientB = "request-B".getBytes(StandardCharsets.UTF_8);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(keyA, "HmacSHA256"));

mac.update(messageOfClientA);
mac.reset();  // Still using keyA!
byte[] tag = mac.doFinal(messageOfClientB);
```

This snippet illustrates a **security bug**: the tag for `messageOfClientB` is computed with **key A** because `reset` does not change credentials. If a verifier infers identity from B's key ID while using a `Mac` initialized with A, the result will fail—or a poorly designed lookup could cause **credential confusion**.

How to fix when switching credentials:

```java
mac.init(new SecretKeySpec(keyB, "HmacSHA256"));
byte[] tagB = mac.doFinal(messageOfClientB);
```

In practice, avoid reusing a `Mac` across multiple tenants in hard-to-audit ways. The easiest pattern to review is **creating and initializing a separate `Mac` for each sign/verify operation** using the selected secret.

### 6.2. Key Rotation Means Replacing Credentials, Not Resetting the Algorithm

When a client rotates from `merchant-42-k1` to `merchant-42-k2`:

1. The server issues a **new secret and new key ID**, bound to the right principal and environment.
2. Within a controlled transition window, the verifier can accept both credentials while still valid.
3. The client sends the key ID so the server picks the exact matching secret; `mac.init(selectedKey)` configures the key for that verification.
4. Once `k1` is revoked or expired, the verifier **rejects** requests using `k1` even if the HMAC tag is mathematically valid.
5. `mac.reset()` only clears the current message's data from computation state; it does **not** update the credential registry, invalidate old keys, or sync key caches.

If a shared secret is compromised, an attacker can compute fresh signatures using that secret with valid timestamps and nonces. Calling `reset()` on the server is no substitute for **revoking/rotating the credential**.

## 7. Why Should You Not Share One `Mac` Across Concurrent Requests?

`Mac` is an object with **mutable state**. Calling `update`, `doFinal`, and `reset` all mutate the ongoing computation's data. There is no general guarantee that a single `Mac` instance can be safely invoked concurrently by multiple threads.

Example of a dangerous interleaving:

```text
Thread A: mac.update(bytesForRequestA)
Thread B: mac.reset()
Thread B: mac.update(bytesForRequestB)
Thread A: mac.doFinal()
```

Thread A may receive a tag that does not correspond to request A. Conversely, if two threads both call `update` without isolating state, bytes from both requests get mixed together. Exact behavior depends on the implementation/provider; never base security on accidental ordering of concurrent calls.

**Recommended practices:**

- **Create a `Mac` initialized with the exact secret per MAC computation:** simple and low-risk when a service verifies requests for many clients.
- If optimizing performance with pooling or `ThreadLocal<Mac>`, enforce **one owner at a time**, **strict key re-init** when switching credentials, careful exception handling, and secret lifecycle controls. Never retain revoked keys in caches indefinitely.
- Never declare `static final Mac SHARED_MAC` and let all HTTP requests call `update/reset/doFinal` on it.
- Each verified request/transaction must have its own **canonical input and key ID metadata**; `reset()` does not isolate identity or authorization policies.

## 8. `reset` vs. Replay Protection and Authorization

HMAC provides **integrity authentication of the signing input via a shared secret**. A request with a valid tag can still be a **replay of an older request**.

| Concept | What Does It Manage? | Does `Mac.reset()` Do It? |
| --- | --- | --- |
| **MAC message state** | Bytes fed to `update` for the current message. | **Yes**: discards accumulated data. |
| **HMAC key** | Secret used for computation. | **No**: keeps the initialized key. |
| **Credential status** | Key ID, expiration, revocation, rotation. | **No**: must check against registry. |
| **Timestamp window** | Whether the request is fresh or expired. | **No**: must validate signed timestamp. |
| **Nonce / replay cache** | Whether the nonce was already used. | **No**: requires atomic claim in shared store. |
| **Authenticated principal** | Identity tied to the verified credential. | **No**: assigned from registry after verification. |
| **Authorization** | Whether principal has access to tenant, endpoint, and resource. | **No**: requires separate authorization decision. |

**Example:** two consecutive `mac.doFinal(sameBytesToSign)` calls under the same key produce **the exact same HMAC tag**, because `doFinal` auto-resets and continues using the same key. This is expected deterministic behavior. The server must block **replay** using signed timestamps and nonces, not `Mac.reset()`.

A reference server control flow:

```mermaid
flowchart TD
    R["Receive request"] --> V["Validate format, keyId, version, timestamp"]
    V --> K["Lookup keyId -> secret, principal, status"]
    K --> C["Canonicalize method, URI, headers, body per contract"]
    C --> M["Mac.init(secret) -> update(bytesToSign) -> doFinal()"]
    M --> S{"Tag matches?"}
    S -->|No| X["Reject authentication"]
    S -->|Yes| N{"Atomic nonce claim succeeds?"}
    N -->|No| X
    N -->|Yes| A["Assign principal and check permissions"]
    A --> B["Execute business logic if permitted"]
```

When using `Mac` per request, `doFinal()`'s automatic reset does not need to be invoked separately. If an error occurs after `update` but before `doFinal` and you intend to reuse that object, explicitly call `reset` or discard the object.

## 9. Distinguishing `Mac.reset()` from Similar APIs and Actions

| Operation | Purpose | What Remains Afterward |
| --- | --- | --- |
| `mac.reset()` | Discards current message, continues with initialized key. | Key, algorithm/provider, relevant init parameters. |
| `mac.doFinal()` | Finishes current message, returns tag, auto-resets. | Key and `Mac` configuration. |
| `mac.doFinal(input)` | Processes additional input, returns tag, auto-resets. | Key and `Mac` configuration. |
| `mac.init(key)` | Initializes/re-initializes with a new (or same) key. | The newly specified key. |
| `digest.reset()` on `MessageDigest` | Discards current message hash. | Unkeyed hash algorithm state; no HMAC key. |
| `new Mac` / `Mac.getInstance(...)` | Obtains a new MAC object from a JCA provider. | No key yet until `init`. |
| Revoking key in registry | Blocks client from using that credential. | Unrelated directly to a live `Mac` object's state. |
| Zeroing sensitive byte arrays | Reduces key persistence in memory where possible. | Cannot be inferred from calling `Mac.reset`. |

Do not infer that `reset` “zeroizes” all key copies inside the provider, Java heap, snapshots, or other secret stores. The API only guarantees **resetting the MAC computation state** per specification; key protection and lifecycle belong to credential management.

## 10. Testing Properties of `Mac.reset()`

Test suites should use fixed secrets and messages **strictly for testing**, comparing against a freshly initialized `Mac` with the same key to verify semantics. Avoid writing tests tied to a specific provider outside the JCA contract.

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | `init(K); update(A); reset(); doFinal(B)` | Equals `HMAC(K, B)`; A does not leak in. |
| 2 | `init(K); update(A); doFinal(); update(B); doFinal()` | Second tag equals `HMAC(K, B)` because `doFinal` auto-resets. |
| 3 | `init(K); update(A); doFinal(B)` | Tag equals `HMAC(K, A || B)`, not just `HMAC(B)`. |
| 4 | `init(K); reset(); doFinal(B)` | Equals `HMAC(K, B)`; reset right after init does not change output. |
| 5 | `init(K1); reset(); doFinal(B)` compared with `HMAC(K2, B)` | Reset still uses **K1**; does not switch to K2. |
| 6 | `init(K1); init(K2); doFinal(B)` | Equals `HMAC(K2, B)`; re-init switches keys. |
| 7 | `getInstance` without `init`, call `doFinal()` | Uninitialized state error (`IllegalStateException`). |
| 8 | `update(partial); reset(); update(full); doFinal()` | Equals HMAC over `full`; partial portion discarded. |
| 9 | Two requests share a `Mac` object interleaving `update/reset/doFinal` | Pattern must be eliminated or strictly synchronized with ownership control; never assume thread safety. |
| 10 | Request uses revoked old key, even if `Mac` computes valid tag | Server **still rejects** per credential status; reset does not revoke keys. |
| 11 | Replay a valid HMAC request with a duplicate nonce | Anti-replay nonce store rejects; unrelated to reset. |
| 12 | Through proxy, canonical URI/body changes while secret stays unchanged | HMAC must check agreed bytes; reset cannot fix mismatches. |
| 13 | Valid HMAC from principal A on a resource only B can access | Authorization rejects; reset does not grant permissions. |
| 14 | Two payloads with same logical content but different bytes (JSON order, whitespace) | If signing raw bytes/body digest, signatures differ when signing input differs. |

### Interpreting Failures to Find Root Causes

- **Tag after `reset` differs from HMAC of new message:** check for unintended `update` bytes, wrong `init` key, or differing byte encodings.
- **Tag is identical across all requests:** check whether the signing input became accidentally empty due to calling `reset` before `doFinal`, or failing to `update` required data.
- **Failures appear only under high load:** suspect sharing a mutable `Mac` across multiple threads.
- **Failures happen only for another client:** suspect calling `reset` instead of `init(newKey)`, or broken credential lookup.
- **Failures happen only via gateway/proxy:** check canonical request before/after rewrite, query/header normalization, body bytes, and verification point; `reset` cannot align canonicalization.
- **Old request succeeds a second time:** check timestamp/nonce/replay store; `Mac.reset` does not track request history.

## 11. Self-Check

**Question 1.** Does calling `mac.reset()` after `mac.init(keyA)` clear `keyA`?

*Answer:* No. `reset` discards the in-progress message and retains the initialized state with `keyA`; to switch to `keyB`, call `init(keyB)`.

**Question 2.** Do you need to call `reset()` after every `doFinal()`?

*Answer:* No. JCA `Mac.doFinal` automatically resets state back to post-`init`; calling `reset` afterward is redundant on the success path.

**Question 3.** Are `update(A); doFinal(B)` and `update(A); reset(); doFinal(B)` equivalent?

*Answer:* No. The first signs `A || B`; the second signs only `B`.

**Question 4.** If a request is rejected after partial `update`s before `doFinal`, what must you do before reusing `Mac` for another request?

*Answer:* Call `reset` to discard the incomplete request data, or discard the current instance and create and initialize a new `Mac`. Also clean up resources, transactions, and other request state separately.

**Question 5.** Can you use a single `static Mac` variable for all HTTP requests if you call `reset()` before each signing operation?

*Answer:* Not safe under concurrent threads. `Mac` is stateful and operations can interleave. Use a separate `Mac` per computation or strictly guard ownership and credential switching.

**Question 6.** Does `reset` make a request un-replayable?

*Answer:* No. HMAC is deterministic: the same key and signing input produce the same tag. Replay protection requires signed timestamps and nonces, a time window, and an atomic nonce store.

**Question 7.** When a client rotates from key `k1` to `k2`, can the server simply call `mac.reset()` and verify the new request?

*Answer:* No. It must select the right credential by key ID, check status/version, and call `init(k2)` or use a fresh `Mac` initialized with `k2`.

**Question 8.** When the HMAC tag matches but the request accesses an unauthorized resource, should you reset `Mac` to fix the error?

*Answer:* No. This is an **authorization** issue. The server must reject based on the authenticated principal and resource permissions.

---

## References

- [Oracle Java SE 25 – `javax.crypto.Mac` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Mac.html): `init`, `update`, `doFinal`, and `reset` methods; specification that `reset` preserves the key state from the most recent initialization.
- [Oracle JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): foundations of providers, engine classes, and Java cryptographic algorithms.

**Key takeaway:** `Mac.reset()` **discards the in-progress HMAC message while keeping the key from the most recent `init`**. `doFinal()` **auto-resets**, whereas **switching keys requires `init(newKey)`**. In HMAC HTTP request authentication, scope `Mac` to each computation boundary and separately protect canonicalization, shared secrets, timestamp/nonce, key rotation, proxies/gateways, and authorization.
