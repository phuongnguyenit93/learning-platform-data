# Reusing `Mac` Safely in HTTP Request HMAC Authentication

## 1. The Problem: Optimizing HMAC Without Breaking Security Boundaries

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a system receives HTTP requests signed using HMAC and a **shared secret**. Client and server must share the same **canonical request** contract, typically covering method, URI/query, selected headers, and body or body digest. The server verifies the MAC, anti-replay timestamp/nonce, key ID, and key state during rotation before establishing the client identity for authorization.

Under high traffic, development teams often ask: **Should we create a new `javax.crypto.Mac` per request, or reuse objects to cut allocations and initialization cost?** What sounds purely like a performance question touches HMAC secrets directly: `Mac` is a **stateful object** holding an initialized key and bytes currently fed via `update`. Improper reuse can mix bytes from two requests, use the wrong client's secret, or keep accepting a revoked key.

This lesson belongs to the **Performance** chapter, directly covering **Safe `Mac` Reuse**. Learners will:

- Understand the `Mac.getInstance` → `init` → `update` → `doFinal`/`reset` lifecycle.
- Distinguish **reuse within a single request/owner** from sharing a `Mac` across concurrent requests.
- Evaluate `ThreadLocal<Mac>`, object pools, and `Mac.clone()` for both performance and key lifecycle.
- Write a Java verifier that initializes the exact key per key ID, compares MACs safely, and never skips nonces or authorization.
- Organize benchmarks and stress tests to prove optimizations genuinely help and never mix signatures.

**Default rule upfront:** in most HMAC request authentication systems, the safest, clearest default is to **create a dedicated `Mac` per verification, `init` it with the registry-approved key, use it, and discard the object**. Consider complex reuse only when measurements confirm this step is a significant bottleneck.

## 2. `javax.crypto.Mac` Is a State Machine

The Java Cryptography Architecture (JCA/JCE) API provides `javax.crypto.Mac` to compute Message Authentication Codes such as `HmacSHA256`. A typical lifecycle:

```mermaid
flowchart LR
    A["Mac.getInstance('HmacSHA256')"] --> B["init(SecretKey)"]
    B --> C["update(bytes) multiple times"]
    C --> D["doFinal() -> tag"]
    D --> E["Post-init state\nsame key"]
    E --> C
    E --> F["init(other key)\nbefore switching client/key"]
    F --> C
```

Key methods:

| Operation | Effect | Things to Watch Out For |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Obtains an object from a crypto provider supporting the algorithm | Incurs provider lookup/instantiation cost; no secret chosen yet |
| `mac.init(key)` | Re-initializes with a secret key | Must be called with the **exact currently valid key** |
| `mac.update(bytes)` | Feeds bytes into the ongoing MAC calculation | Accumulates state; two requests must never interleave |
| `mac.doFinal()` | Computes the MAC over the supplied bytes | Afterward, the object resets to the state **right after the latest `init`**, still holding the key |
| `mac.reset()` | Resets computation back to the state right after the latest `init` | **Does not clear the key** and does not pick a new key |
| `mac.getMacLength()` | Output MAC length per implementation | Match the signature encoding/length contract |
| `mac.clone()` | Copies the object if the provider supports cloning | May throw `CloneNotSupportedException`; evaluate state/key copying risk |

**Two easily misunderstood facts:**

1. `doFinal()` or `reset()` **does not erase the secret**. They enable reusing the initialized state with the **same key**; the object or provider may still retain key material.
2. `Mac` **is not guaranteed thread-safe by the API**. Never treat a mutable instance as a shared service for threads calling `update` and `doFinal` concurrently.

Nothing in the HMAC model forces the server to keep a single `Mac` object across HTTP requests. HMAC is an algorithm; `Mac` is simply one stateful implementation of that algorithm.

## 3. Consequences of Sharing One `Mac` Across Requests

Anti-pattern: a Spring singleton with a mutable `Mac` field:

```java
// WRONG: shared Mac is mutable state used concurrently across requests.
@Component
final class UnsafeHmacService {
    private final Mac mac;

    UnsafeHmacService() throws GeneralSecurityException {
        this.mac = Mac.getInstance("HmacSHA256");
    }

    byte[] compute(SecretKey key, byte[] canonicalBytes)
            throws GeneralSecurityException {
        mac.init(key);
        mac.update(canonicalBytes);
        return mac.doFinal();
    }
}
```

Suppose thread A verifies a request from `partner-a` using secret A, while thread B verifies a request from `partner-b` using secret B. Execution can interleave:

```text
Thread A: mac.init(keyA)
Thread A: mac.update(firstHalfOfRequestA)
Thread B: mac.init(keyB)               <-- overwrites active state/key
Thread B: mac.update(requestB)
Thread A: mac.update(secondHalfOfRequestA)
Thread A: mac.doFinal()                <-- no longer the HMAC of request A
```

Never rely on incidental execution timing or hope the provider protects the instance itself. Output can be wrong, throw exceptions, or depend on race conditions. Even if all clients shared one secret, `update` calls would still interleave bytes.

### 3.1. Should We Wrap the Object in `synchronized`?

```java
synchronized (mac) {
    mac.init(key);
    mac.update(canonicalBytes);
    return mac.doFinal();
}
```

This eliminates the race **only if every** code path touching that object acquires the same lock and selects the right key. However, it **serializes all verifications**, hurts concurrency, funnels multiple clients/keys through one sensitive state, and easily breaks as code evolves. It does not solve secret lifecycle during key rotation or stale cached keys after revocation.

Therefore, `synchronized` should not be used as a default performance optimization strategy. A local `Mac` per calculation is usually simpler and avoids lock contention.

## 4. Safe Default: Create a Local `Mac` per Calculation

Minimal HMAC calculator:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.security.GeneralSecurityException;

public final class HmacSha256 {
    private HmacSha256() {}

    public static byte[] compute(
            byte[] secretCopy, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretCopy, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }
}
```

`secretCopy` here is the secret retrieved **after** the server confirms a valid key via the registry; the request's key ID is only untrusted input for lookup. This API does not itself enforce key revocation, timestamps, nonces, or permissions.

Managing the secret at the call site:

```java
byte[] secretCopy = activeKey.materialCopy();
try {
    byte[] expectedMac =
            HmacSha256.compute(secretCopy, canonicalBytes);
    // Compare expectedMac against the MAC decoded from the request.
} finally {
    java.util.Arrays.fill(secretCopy, (byte) 0);
}
```

Here `activeKey.materialCopy()` is a hypothetical server-side key-store API returning a byte-array copy; it is not a Spring API. Zeroing the copy with `Arrays.fill` reduces how long sensitive data lingers in application-managed memory, though it **does not guarantee** the JVM/provider wiped every copy inside `SecretKeySpec` or `Mac` state. The `Mac` object naturally goes out of scope after computation; do not store it in a singleton field.

### Why Is This Usually Fast Enough?

HMAC-SHA-256 over a small canonical request is seldom the largest latency source. In real HTTP authentication, secret lookup, atomic nonce stores, body parsing/copying, authorization, network I/O, and gateways can dominate. **Measure** rather than assuming object allocation is the bottleneck.

`Mac.getInstance`/`init` cost varies by provider, JDK, CPU, and key management. Avoid claiming "reuse is N× faster" without benchmarks and profiling in a production-equivalent environment.

## 5. Safe Reuse Within **One** HMAC Calculation Using `update`

The most useful reuse is **using a single instance across multiple byte segments of the same canonical request**, instead of creating a new MAC per field. This still shares zero state across HTTP requests.

Suppose an example signing contract defines six exact UTF-8 lines joined by LF with no trailing newline:

```text
UPPERCASE_METHOD
RAW_PATH_AND_QUERY
KEY_ID
TIMESTAMP_ISO_8601
NONCE
LOWERCASE_HEX_SHA256_OF_BODY_BYTES
```

Meaningful fields:

- Method is the uppercase representation per contract.
- `RAW_PATH_AND_QUERY` is captured at the agreed **trust boundary**; do not sort queries or decode/re-encode if the contract forbids it.
- Key ID, timestamp, and nonce are **inside the signed data**.
- Body hash comes from the **contract-defined body bytes**, not an arbitrarily re-serialized JSON object.
- If other business-critical headers like `Content-Type` or tenant routing exist, the signing contract must be versioned to cover them.

The Java pattern below feeds canonical lines via multiple `update` calls on the **same local instance**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class StreamingCanonicalHmac {
    private StreamingCanonicalHmac() {}

    public record CanonicalParts(
            String method,
            String rawPathAndQuery,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodySha256
    ) {
        public CanonicalParts {
            bodySha256 = bodySha256.clone();
            if (bodySha256.length != 32) {
                throw new IllegalArgumentException("SHA-256 length");
            }
        }

        @Override
        public byte[] bodySha256() {
            return bodySha256.clone();
        }
    }

    public static byte[] compute(
            byte[] secretCopy, CanonicalParts p)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretCopy, "HmacSHA256"));

        String[] fields = {
                p.method(),
                p.rawPathAndQuery(),
                p.keyId(),
                p.timestamp(),
                p.nonce(),
                HexFormat.of().formatHex(p.bodySha256())
        };

        for (int index = 0; index < fields.length; index++) {
            if (index != 0) {
                mac.update((byte) '\n'); // LF, no trailing LF
            }
            mac.update(fields[index].getBytes(StandardCharsets.UTF_8));
        }
        return mac.doFinal();
    }
}
```

This is an **illustrative contract**, not a universal HMAC standard. To prevent canonical ambiguity, the parser must validate field formats, forbid newlines inside these fields, and enforce percent-encoding, duplicate query parameter, and size rules. If signed headers may have multiple values, define exact canonicalization rules.

The main benefit of `update` is avoiding concatenating one long canonical string and allocating an extra large byte array. Still, when the canonical string is only a few short lines, the difference may be negligible. Never drop body hashing or alter signed content just to save allocations.

## 6. Streaming Body Hashing Before Signing the Canonical Request

When a contract uses `SHA-256(rawBodyBytes)` instead of embedding the full body in the HMAC input, the body can be hashed chunk by chunk to save memory during digesting:

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256FromChunks(
        Iterable<byte[]> chunks) throws NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    for (byte[] chunk : chunks) {
        digest.update(chunk);
    }
    return digest.digest();
}
```

In real applications, data usually comes from a Servlet `InputStream` or WebFlux `Flux<DataBuffer>`, not an `Iterable<byte[]>`. Two concerns must stay distinct:

1. **Streaming digest calculation:** processes a sequence of chunks without merging all chunks into a giant array solely to hash.
2. **Delivering the body to the controller:** if a filter consumes the stream and the controller still needs the body, you need bounded buffering/replay or a streaming contract that safely hands content to the handler.

Spring MVC's `ContentCachingRequestWrapper` does not automatically guarantee replaying the stream once a filter drains the body. In WebFlux, `DataBuffer` has release lifecycles and backpressure; never call `block()`/`subscribe()` arbitrarily to read the body. Never use unbounded `DataBufferUtils.join` for large uploads.

**Performance/security boundary:** hash only the actual bytes protected by the contract. Proxies/gateways may rewrite paths, headers, `Content-Encoding`, or convert HTTP/1.1 chunked framing into HTTP/2 DATA frames; signing raw transport framing is not durable across hops.

## 7. `doFinal`/`reset`: Conditional Reuse Still Retains the Key

After `mac.init(key)`, you can compute multiple **independent** MACs under the same key within a controlled single-thread/single-owner scope:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(batchKey, "HmacSHA256"));

byte[] tagFirst = mac.doFinal(firstMessage);
// doFinal() returns Mac to its post-init state, keeping batchKey.
byte[] tagSecond = mac.doFinal(secondMessage);
```

Two `doFinal` calls compute two separate MACs without concatenating messages if the provider follows the contract. This works for a **fixed batch within the same trust domain and key version**, on one thread, with a clearly bounded batch lifetime.

**Do not apply this pattern unconditionally across independent HTTP requests:**

- Keys can differ by `keyId`, client, or tenant.
- A key may be revoked mid-batch.
- `Mac` retains the secret after `doFinal`; `reset` does not clear the secret.
- If an exception occurs between `update` calls, ensure stale bytes do not bleed into the next calculation; `reset` only restores post-init state, never wiping the secret.
- Never share the object across threads even if everyone uses the same key.

To switch from key A to key B, **call `mac.init(keyB)` before computing with B**; never call `reset()` hoping it picks a new key.

## 8. `ThreadLocal<Mac>`: Looks Fast, Full of Traps

A common optimization idea:

```java
// Not recommended directly for production.
static final ThreadLocal<Mac> MACS = ThreadLocal.withInitial(() -> {
    try {
        return Mac.getInstance("HmacSHA256");
    } catch (GeneralSecurityException e) {
        throw new IllegalStateException(e);
    }
});
```

Each thread gets its own `Mac`, reducing the risk of two threads mutating the same object directly. However, **thread-local does not mean right key, right request, or safe lifecycle**:

| Risk | Why It Happens | Consequence |
| --- | --- | --- |
| Forgetting `init` | Object from prior request still holds old key | Wrong secret used or corrupted signature |
| Key rotation/revocation | Thread pool outlives key version | Old key stays in RAM; cache policy can break |
| Servlet thread pool | One thread serves many clients over time | Cross-client state risk without strict re-init |
| Reactive execution | Reactor may switch threads/schedulers mid-pipeline | `ThreadLocal` does not follow the subscription |
| Java virtual threads | Each virtual thread has its own map; huge thread counts | Can increase overhead and secret retention |
| Redeploy/classloader lifecycle | Long-lived thread pools/`ThreadLocal` | Retention risk, hard to clean up all instances |
| Logging/debugging | Keyed state hidden in thread-locals | Difficult to audit credential lifecycle |

If you still benchmark a per-thread strategy for specialized needs, at minimum you must:

1. Call `init(activeKey)` **for every verification**, never trusting the key from the previous call.
2. Build canonical bytes for the exact current request; never let bytes from prior `update` calls enter the calculation.
3. Define exception handling and cleanup on configuration/provider changes or thread shutdown.
4. Never retain secrets past policy limits; note that `ThreadLocal.remove()` clears only the **calling thread's** value, not across all worker threads.
5. Run concurrency/stress tests and key-rotation tests on the exact production execution model.
6. Keep the strategy only if benchmarks prove an end-to-end gain substantial enough to justify maintenance cost and risk.

**Key takeaway:** calling `MACS.remove()` after each request curbs secret retention on the thread, yet eliminates most object-reuse gains; you cannot simultaneously hold keyed objects indefinitely in a thread pool and claim keys are wiped from memory after each request.

With Spring WebFlux, prefer a local `Mac` inside the per-subscription computation. If secrets or Redis nonces must be fetched, use reactive/non-blocking clients; fast or slow `Mac` creation never justifies calling `block()` on the event loop.

## 9. Object Pools and `Mac.clone()`: Specialized Cases

### 9.1. Pooling Keyed `Mac` Instances Can Expose Old Keys

A pool of `Mac` instances pre-initialized by `keyId` or `clientId` cuts `init` calls, yet creates an **in-heap credential cache**. Once a key is revoked, the pool may still hold objects initialized with the old key, and buggy code paths may keep computing/verifying MACs with them.

Even a pool holding unkeyed `Mac` objects retains keyed state after every `init`; `reset` has no "unkey" operation. Returning objects to a shared pool increases cross-client risk unless every checkout strictly re-initializes and enforces tight lifecycle controls.

If specialized requirements demand pooling, design strict ownership, exclusive checkout, bounded pool size, per-key-version invalidation, zero-retention policies, exception paths, observability, and concurrency tests. That is substantial complexity for an optimization of uncertain value.

### 9.2. `Mac.clone()` Is Not a Default Solution

Some JCA providers support cloning `Mac`; others throw `CloneNotSupportedException`. Cloning an initialized object copies **keyed state**, so:

- Do not treat `clone()` as a portable, universally supported API.
- Do not clone an object while another thread calls `update` or changes its key.
- Never use a template `Mac` initialized with a revoked key just because cloning is fast.
- If supported by your provider and validated via benchmarks, document exact provider/version, invalidation, key expiry, and synchronization scope.

For multi-tenant applications with per-client keys, creating a fresh `Mac` and calling `init` with the exact registry key is usually clearer and far less risky than cloning or pooling.

## 10. Key Rotation Bounds Every Reuse Optimization

A credential registry may contain:

```text
partner-reporting:
  tenant: tenant-a
  keys:
    reporting-v1: retiring (valid during overlap, if policy permits)
    reporting-v2: active

partner-fulfillment:
  tenant: tenant-b
  keys:
    fulfillment-v1: active
```

When a client sends `X-Key-Id: reporting-v2`, the verifier must not "try every secret" in a pool. The safe flow is:

1. Parse and validate the key ID with length/character limits.
2. Query a trusted registry for the **currently permitted key version**, client/tenant mapping, and policy.
3. Build the canonical request per contract from method, URI/query, signed headers, and body bytes/digest.
4. Initialize `Mac` with the secret of that **exact resolved version**, and compute the expected MAC.
5. Decode and safely compare MACs; if valid, verify the timestamp window and atomically claim the nonce (or follow the exact order specified by contract/threat model).
6. Build the authenticated principal and authorities from server policy; authorize separately per endpoint and tenant.

Essential rules:

- The key ID sent in the request **is not the client's identity**; never set `verifiedClientId` or grant permissions before the MAC passes.
- Two keys in overlap may map to the same client, yet a revoked key must **stop being accepted** once revocation policy takes effect.
- A `Mac` instance holding an old key **must never bypass** registry key-state checks.
- Secret/policy caches (if used) require appropriate TTL/invalidation independent of `Mac` reuse strategy.
- Public error messages should not reveal whether a key exists; wrong MACs/invalid keys typically map to `401`.

In particular, **never cache `Authentication` results by key ID and skip HMAC on subsequent requests**. Every HTTP request must verify method, URI, body integrity, timestamp, and nonce to prevent replay or forgery.

## 11. Comparing Signatures by Bytes and Preserving Error Semantics

Example MAC verifier using an approved key version:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacSignatureVerifier {
    public boolean matches(
            byte[] usableSecretCopy,
            byte[] canonicalBytes,
            String signatureBase64) {

        byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        if (received.length != 32) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(usableSecretCopy, "HmacSHA256"));
            byte[] expected = mac.doFinal(canonicalBytes);
            return MessageDigest.isEqual(expected, received);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC provider unavailable", ex);
        }
    }
}
```

This snippet demonstrates **only** signature comparison. The caller must treat `false` as an authentication failure and enforce key status, timestamp/nonce, policies, payload bounds, and authorization separately. `usableSecretCopy` must be a secret copy safely managed by the caller; never log it. Validate null/input lengths prior to computation per contract.

With **full** HMAC-SHA-256, output is 32 bytes; if a signing contract mandates truncation, design the exact length and verification rules explicitly rather than accepting arbitrary lengths. When comparing MACs, use `MessageDigest.isEqual` on byte arrays instead of `String.equals` or a custom loop that exits on the first differing byte.

| Scenario | Typical Result | Required Action |
| --- | --- | --- |
| Wrong MAC, undecodable signature, unusable key | `401 Unauthorized` | Do not create authenticated principal, do not enter controller |
| Timestamp outside window or already-used nonce | `401` per HMAC contract | Reject replay; never skip checks for throughput |
| Valid MAC but client lacks `ORDER_CREATE` | `403 Forbidden` | Do not execute business operation |
| Valid HMAC accessing another tenant's resource | `403` or `404` per policy | Never leak cross-tenant data |
| Body exceeds protective limit | `413 Content Too Large` or API limit error | Never buffer the entire body unboundedly |
| Key registry/nonce store unavailable | Appropriate server error, typically `503` | Fail closed; never fake MAC success |

Crypto provider configuration failures differ from "client signed incorrectly": do not convert every provider exception into `BadCredentialsException` if that hides infrastructure outages. Responses must never leak shared secrets or expected MACs.

## 12. How Do Spring MVC and WebFlux Differ?

| Aspect | Spring MVC | Spring WebFlux |
| --- | --- | --- |
| Execution model | Servlet filter, typically one thread per request | Reactive publisher, may switch threads/schedulers |
| HMAC verification hook | `OncePerRequestFilter`, `AuthenticationManager`/`AuthenticationProvider` | `WebFilter`/`AuthenticationWebFilter`, `ReactiveAuthenticationManager` |
| Safe `Mac` usage | Create locally per verification | Create locally inside the corresponding operator/block |
| Risk when caching `Mac` | Servlet worker threads are reused across clients | `ThreadLocal` is not tied to subscription; shared event loop |
| Reading body | Servlet `InputStream`, needs replayable wrapper | `Flux<DataBuffer>`, manage release/backpressure/replay |
| Key lookup and nonce store | Blocking I/O requires timeouts and proper pools | Prefer reactive/non-blocking I/O; never call `block()` on event loop |
| Security context | `SecurityContextHolder` per Servlet lifecycle | `ReactiveSecurityContextHolder` per Reactor Context |
| Integration testing | `MockMvc` with real security filters | `WebTestClient` with reactive security chain |

In WebFlux, `Mac` is a local CPU calculation; it is not a reactive API, and **you do not need** to wrap a short HMAC call in `Mono.fromCallable`. However, if hashing a very large body or using a slow crypto provider causes heavy CPU latency, measure event-loop impact and apply a controlled scheduling strategy. In particular, blocking key lookup/nonce claims are a separate problem to solve—never solvable by caching `Mac`.

In Spring MVC, using a servlet-worker `ThreadLocal` still requires re-calling `init` with the right key per request and a cleanup strategy; storing a `Mac` in a Spring singleton does not become thread-safe merely by sitting behind a security filter.

## 13. Benchmarking Reuse: Measure Properly, Do Not Guess

Before investing in pooling or `ThreadLocal<Mac>`, state a measurable hypothesis:

> "`Mac` creation and `init` cost accounts for a substantial share of p95/p99 HMAC verification latency under production load; scoped reuse improves latency/CPU without increasing memory retention or complexity."

### 13.1. Breaking Down Latency Components

```text
HTTP request
  -> parse signed headers, validate format
  -> read/hash body bytes
  -> key lookup + key status
  -> canonical request construction
  -> Mac.getInstance + init + update + doFinal
  -> constant-time comparison
  -> timestamp check + atomic nonce claim
  -> load authorities + authorization
  -> business handler
```

If a network key store takes milliseconds while HMAC takes a tiny fraction, optimizing the `Mac` object may barely move end-to-end latency. Separate metrics for `crypto_compute`, `key_lookup`, `nonce_claim`, `body_hash`, and total `authentication_latency`; never put key ID, secret, or nonce into metric labels.

### 13.2. Approaches to Compare Fairly

| Approach | How It Works | What Must Be Measured |
| --- | --- | --- |
| **Baseline** | `Mac.getInstance` + `init` + `doFinal` per request | Throughput, p50/p95/p99, allocations, GC |
| Split canonical bytes via `update` | Still local `Mac`, fewer intermediate allocations | Allocations and CPU without breaking contract |
| Scoped batch-owner reuse | Same key, same thread, bounded lifetime | Does it genuinely help this valid workload? |
| `ThreadLocal` with `init` per attempt | No cross-thread sharing, retains object/keyed state | Performance **and** retention/lifecycle |
| Specialized pool/clone | Bounded, version-aware, invalidation support | Benefit vs cost/risk |

Never test an unsynchronized shared singleton as a "production candidate"; it is a race condition by design.

### 13.3. Use JMH Instead of Manual Timing Loops

JIT compilation, warmup, dead-code elimination, provider initialization, allocations, and GC distort naive benchmarks. **JMH** is the right tool for Java microbenchmarks. Include warmup, multiple iterations/forks, recorded CPU/JDK/provider specs, deterministic and suitably varied inputs, and output consumption so the JVM does not optimize away the work.

Conceptual JMH test snippet:

```java
@State(Scope.Thread)
public class HmacBenchmarkState {
    byte[] secret = "benchmark-secret-only".getBytes(StandardCharsets.UTF_8);
    byte[] canonicalBytes = "GET\n/integrations/orders/O-17\n..."
            .getBytes(StandardCharsets.UTF_8);
}

@Benchmark
public byte[] freshMac(HmacBenchmarkState state)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(state.secret, "HmacSHA256"));
    return mac.doFinal(state.canonicalBytes);
}
```

This is a **JMH illustration** requiring JMH dependencies/imports and a benchmark runner in a separate project; it is not a production setup. JMH prevents return values from being eliminated, yet you still must design benchmarks reflecting actual usage.

Microbenchmarks reveal only `Mac` cost; complement them with **end-to-end HTTP load tests** across Spring Security, the key registry, nonce store, and gateway. Compare memory retention after key rotation and behavior under concurrency rather than looking solely at ops/s.

## 14. Correctness Tests Before Accepting Any Reuse Optimization

### 14.1. Independent HMAC Test Vectors

Pure MAC checks can use known HMAC-SHA-256 test vectors to verify the implementation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

@Test
void hmacSha256MatchesKnownVector() throws Exception {
    byte[] key = new byte[20];
    Arrays.fill(key, (byte) 0x0b);
    byte[] input = "Hi There".getBytes(StandardCharsets.US_ASCII);

    byte[] actual = HmacSha256.compute(key, input);
    String actualHex = HexFormat.of().formatHex(actual);

    assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b" +
            "881dc200c9833da726e9376c2e32cff7",
            actualHex);
}
```

This vector tests the standalone HMAC-SHA-256 operation—it **does not** prove your API's canonical request HMAC is right. Add dedicated vectors covering method, raw URI/query, signed headers, body digest, timestamp/nonce, and contract encoding.

### 14.2. Testing Key Switching Between Calculations on the Same Thread

If code reuses an object within an allowed scope, tests must prove keys never bleed across calls:

```java
@Test
void reinitializeMacWhenKeyChanges() throws Exception {
    byte[] message = "canonical-request".getBytes(StandardCharsets.UTF_8);
    SecretKeySpec a = new SecretKeySpec(
            "key-A-for-tests".getBytes(StandardCharsets.UTF_8), "HmacSHA256");
    SecretKeySpec b = new SecretKeySpec(
            "key-B-for-tests".getBytes(StandardCharsets.UTF_8), "HmacSHA256");

    Mac reused = Mac.getInstance("HmacSHA256");
    reused.init(a);
    byte[] tagA = reused.doFinal(message);
    reused.init(b); // Required: reset() does not select key B.
    byte[] tagB = reused.doFinal(message);

    Mac fresh = Mac.getInstance("HmacSHA256");
    fresh.init(b);
    byte[] freshTagB = fresh.doFinal(message);

    assertArrayEquals(freshTagB, tagB);
    assertFalse(MessageDigest.isEqual(tagA, tagB));
}
```

Assertions use JUnit 5 with corresponding static imports. This test proves only sequential computation after re-calling `init` with a new key—it does not permit sharing a `Mac` across threads.

### 14.3. Concurrency and Key-Lifecycle Tests

| Test | Design | What Must Hold |
| --- | --- | --- |
| 100 parallel requests, multiple clients/keys | Each request has distinct MAC and canonical bytes | Results match only their respective key/request; zero races |
| Requests A and B sharing the same key | Concurrent execution with separate `Mac`s | Output matches deterministic baseline |
| Keys A and B alternating on same worker | Concurrency/`ThreadLocal` test if used | Never leaks key A into B |
| Key rotation v1 → v2 | Both keys valid during overlap | Both pass per policy with identical client/tenant mapping |
| Key v1 revoked | Send new request signed with v1 | `401` promptly once revocation policy takes effect |
| Reused nonce | Send two requests with the same MAC/nonce | Second request blocked, zero side effects |
| Valid MAC, insufficient permission | Client holding only `ORDER_READ` sends POST | `403`, no data created |
| Body modified after signing | Flip one byte in JSON | `401`, controller never called |
| Proxy path/header rewrite | HTTP request through real gateway | Matches contract or safely rejects |
| Nonce store/key registry unavailable | Simulate timeout/connection drop | Fail closed with appropriate server error |

With `MockMvc` or `WebTestClient`, run the real verifier instead of bypassing with `@WithMockUser`. Assert both status codes **and** side effects. If a custom filter reads the body to hash, the controller must still receive the exact bytes afterward; cutting allocations must never create a mismatch between signed bytes and processed bytes.

## 15. Optimization Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Dangerous | Safe Alternative |
| --- | --- | --- |
| `static final Mac` shared by all requests | Unsynchronized mutable state | Per-request `Mac` |
| `synchronized` around whole verifier with shared `Mac` | Serializes all requests, adds contention | Per-request `Mac`; profile before optimizing |
| `ThreadLocal` without calling `init` every time | Retains old key or stale state | Re-init with right key; prefer no caching |
| Pooling `Mac` already initialized for old keys | Retains secrets and risks post-revocation use | Bound lifetime; prefer local `Mac` |
| Assuming `reset()` wipes the secret | `reset` preserves keyed state | Do not retain objects long-term; manage keys separately |
| Cloning a pre-initialized template `Mac` | Copies key and state, provider-dependent | Use only if supported/benchmarked with strict lifecycle |
| Trimming canonical bytes for speed | Weakens integrity contract | Keep method, URI, signed headers, and body digest per design |
| Dropping timestamp/nonce to save Redis I/O | Opens replay attacks | Atomic nonce store, tune infrastructure properly |
| Caching `Authentication` by key ID | Bypasses HMAC on new requests | Every request must verify signature/freshness |
| Comparing signatures with `String.equals` | Possible timing side-channel | Strict decode; `MessageDigest.isEqual` |
| Logging secrets or expected MACs while benchmarking | Leaks credentials | Latency/allocation metrics, dummy test data |
| Optimizing crypto when I/O is the bottleneck | Negligible end-to-end improvement | Profile end-to-end first |

## 16. Practice Lab

Suppose a system has:

- `GET /integrations/orders/{id}` requiring authority `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.
- `partner-reporting` (tenant A) has two overlapping keys during rotation, with only `ORDER_READ`.
- `partner-fulfillment` (tenant B) has `ORDER_READ` and `ORDER_CREATE`.

Practice step by step:

1. Define a full canonical request contract covering method, URI/query, signed headers, timestamp, nonce, and body digest. Create test vectors for client and server verification.
2. Implement a **baseline** verifier using `Mac.getInstance("HmacSHA256")`, `init` with the right secret, and `doFinal` per request; use `MessageDigest.isEqual` to compare MACs.
3. Use `Mac.update` to hash canonical segments sequentially without building one giant string; compare outputs against the baseline and test vectors.
4. Write concurrency tests across two keys, key rotation/revocation tests, timestamp/nonce replay tests, and 401/403 tests before benchmarking.
5. Measure isolated `getInstance`/`init` and MAC latency with JMH, then measure end-to-end HTTP via Spring MVC or WebFlux.
6. Compare the baseline against scoped batch reuse for stable keys. Explore `ThreadLocal`/pooling only if measurements show clear gains and you have secret-cleanup/key-invalidation plans.
7. Verify whether the gateway rewrites paths/headers or transforms bodies in ways that break the canonical request; never weaken the security contract just for nicer benchmarks.
8. Document the engineering decision: throughput, p95/p99, CPU, GC, memory retention, complexity, key-rotation impact, and rollback plan.

### Self-Check Questions

**1. Why can't one `Mac` instance be shared across threads?** Because the instance holds `init/update/doFinal` state and the API is not thread-safe; two requests can interleave keys and bytes.

**2. Once `doFinal()` finishes, is the secret erased from the object?** No. The object returns to its post-init state with the same key, and `reset()` neither picks a new key nor guarantees clearing key material.

**3. When rotating keys from v1 to v2, is calling `reset()` enough?** No. Look up the active key version and call `init` with the exact new key; key state/revocation must be checked per policy.

**4. Is `ThreadLocal<Mac>` automatically safe?** No. It separates objects across threads yet still carries risks of retaining old keys, memory retention, missing `init`, and breaks whenever reactive subscriptions hop threads.

**5. If HMAC computation is only a tiny slice of latency, should you build a `Mac` pool?** Usually no. Optimize whatever actually consumes time per profiling; pooling adds risk and complexity.

**6. Can you drop the body digest or nonce to speed things up?** No. That alters the protection contract and breaks integrity or replay protection; optimizations must never weaken required security.

**7. Does a valid HMAC guarantee permission to create orders?** No. Authentication only establishes a trusted identity; authorization by authority and tenant still decides independently and may return `403`.

**8. Why must you test through the gateway?** Because proxies can rewrite URIs, queries, headers, or bodies. A fast `Mac` producing exact bytes in unit tests does not prove both sides sign the same canonical request on the real deployment path.

## 17. Key Takeaway

**Safe `Mac` reuse starts with managing state and keys properly.** `javax.crypto.Mac` is stateful, must not be treated as thread-safe, and `doFinal`/`reset` do not wipe secrets. Creating a local `Mac` per verification is the auditable default; calling `update` across parts of the same canonical request avoids intermediate buffers without extending key lifetime. Reuse across multiple messages should occur only with a single owner, an active permitted key, and a strictly bounded lifetime.

Every HMAC optimization must be backed by **correctness tests, concurrency tests, key-rotation/revocation tests, and end-to-end benchmarks**. Even when crypto runs faster, the server must still enforce canonical method/URI/signed headers/body, timestamp/nonce, key state, authorization, and proxy/gateway trust boundaries. Never accept higher throughput at the cost of letting bad MACs or replays slip past security.
