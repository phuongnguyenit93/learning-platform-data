# HMAC Cost When Authenticating HTTP Requests

## 1. Lesson Context

In the **Performance** chapter, the **HMAC Cost** topic examines the CPU, memory, I/O, and latency costs of authenticating each HTTP request using **HMAC with a shared secret**. Performance should not be evaluated solely by the execution time of a single `Mac.doFinal()` call: in practice, a request also passes through a proxy/gateway, is normalized into a canonical request, may require hashing and buffering the body, looking up credentials/keys, checking the timestamp, recording a nonce for replay protection, creating a principal, and applying authorization policies.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The client and server agree on the signed components such as method, URI, signed headers, and/or body; the server must verify the signature, prevent replay attacks via timestamp/nonce, support key rotation, handle proxy/gateway transformations, and **distinguish authentication from authorization**.

Learning outcomes:

- Decompose HMAC request processing cost into stages and identify bottlenecks from measurements rather than assumptions.
- Understand the complexity of HMAC-SHA256, body digest, and canonicalization relative to request size.
- Estimate body buffering cost, heap/GC, concurrency, streaming, and backpressure.
- Design key lookup, timestamp/nonce checks, and an anti-replay store with reasonable performance **while remaining fail closed**.
- Use Java/JMH for microbenchmarks and Micrometer/Prometheus for end-to-end measurement.
- Test valid cases, invalid signatures, replays, key rotation, large bodies, and proxy rewrites.
- Avoid "optimizations" that weaken the system: removing the nonce, truncating the tag length, omitting headers/body from the signature, using an improperly scoped secret, or stopping safe MAC comparison.

**Guiding principle:** you must measure the **latency of the entire authentication path** (and end-to-end latency), along with throughput and system resources. The time to compute a single MAC is only one part of the budget.

## 2. What Does HMAC Cost?

Suppose a client sends `POST /api/orders?channel=partner` and has signed a canonical request:

```text
HMAC-V1
POST
/api/orders?channel=partner
content-type:application/json
x-client-id:partner-a
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<hex SHA-256 of the raw body bytes>
```

This contract is **for illustration only**, not a format provided out of the box by Spring Security. The server may use HMAC-SHA256:

```text
bodyDigest  = SHA256(bodyBytes)
canonical   = UTF8(method + "\n" + target + "\n" + signedHeaders + ...)
expectedMac = HMAC_SHA256(sharedSecret, canonical)
isValid     = constantTimeEquals(expectedMac, receivedMac)
```

A successful verification typically involves these steps:

```mermaid
flowchart TD
    A["Client / Gateway"] --> B["HTTP parse, route, input limits"]
    B --> C["Read signed headers, parse timestamp/keyId"]
    C --> D["Credential lookup + key state"]
    D --> E["Read/hash body, build canonical bytes"]
    E --> F["HMAC-SHA256 + compare tag"]
    F --> G["Atomic nonce reservation in replay store"]
    G --> H["Create Authentication / Security Context"]
    H --> I["Authorization by authority"]
    I --> J["Business Controller/Handler"]

    B -.-> B1["CPU parsing, network"]
    D -.-> D1["Cache/DB/KMS latency"]
    E -.-> E1["CPU, memory, body I/O"]
    F -.-> F1["Cryptographic CPU"]
    G -.-> G1["Network RTT, contention, TTL"]
```

The observed time can be expressed as:

```text
T_auth = T_parse + T_key_lookup + T_canonicalize
       + T_body_digest + T_hmac_compare + T_replay_store
       + T_security_context + T_overhead

T_request = T_gateway + T_auth + T_authorization
          + T_handler + T_downstream + T_transport
```

This is an analytical model; **components do not necessarily add up strictly on every reactive pipeline**: there may be overlap, queueing, or asynchronous I/O. In sequential execution, approximate addition helps locate where time is spent; with concurrency and backpressure, the actual critical path must be measured.

### Cost Breakdown Table

| Component | Dominant Resource | Characteristics and Notes |
| --- | --- | --- |
| Header parsing, canonical URI/query | CPU, allocation | Scales with the number/length of fields to normalize; can be exploited with oversized or ambiguous input. |
| Lookup `keyId`, tenant/client, and key state | Cache hit/miss, DB/secret manager | Can be dominated by network RTT; must support revocation/rotation and proper scoping. |
| Read full body to verify MAC | I/O, heap/direct memory, GC | Can cost more than the MAC operation for large requests; requires size limits. |
| SHA-256 of body | CPU per input byte | When the canonical request contains a digest instead of the full body, body SHA-256 cost is linear in body size. |
| HMAC-SHA256 on canonical bytes | CPU per MAC'd byte | The canonical string is usually small if it only contains the body digest; do not automatically assume the cost is always negligible. |
| Decode MAC and compare | CPU, small allocation | Needs grammar checks, length checks, and appropriate byte comparison; do not sacrifice security for micro-optimizations. |
| Timestamp check | Very small CPU in many workloads | Strict parsing and clock read; the main risk is wrong policy/clock rather than heavy computation. |
| Atomic nonce write | Network I/O, store contention, memory | Requires a shared store, atomic insert-if-absent, and TTL; do not replace with an unsafe local cache. |
| Build principal/authorities | CPU, allocation, and possibly I/O | Authorities come from a server-side source; avoid unnecessary repeated DB calls. |
| Spring Security filters/WebFilters | Framework overhead, scheduling | Depends on the chain, body wrapper, context propagation, and number of filters. |
| Logging, tracing, metrics | CPU, allocation, I/O | Labels/logs must be bounded and must not contain secrets, raw body, signature, or nonce. |

Crucially: **HMAC-SHA256 can be fast while an HMAC endpoint is still slow** if every request has to wait on the credential store, read the body multiple times, or write to the replay store over the network. Conversely, when tens of MiB of body must be hashed at high traffic volume, CPU and memory bandwidth can become real bottlenecks. Do not draw conclusions before measuring.

## 3. Complexity of HMAC and Body Hashing

### 3.1. HMAC Is Not a String Comparison

HMAC uses a cryptographic hash function together with a secret key according to a defined construction. Conceptually with SHA-256:

```text
HMAC(K, m) =
    SHA256((K' xor opad) ||
           SHA256((K' xor ipad) || m))
```

`K'` is the key after processing to match the hash block size. For a message of `n` bytes, hashing work grows with message length: **O(n)**, plus key initialization/padding and block processing overhead. Actual cost depends on the JDK, JCA provider, CPU instruction support, input size, allocations, and how the API is invoked.

If the canonical request only contains the method, URI, bounded headers, and **body digest**, then:

- Computing `SHA256(bodyBytes)` costs **O(B)** where `B` is the number of body bytes.
- Computing `HMAC_SHA256(canonicalBytes)` costs **O(C)** where `C` is the number of canonical string bytes, usually smaller than `B` when the body is large.
- The body must be read and canonical bytes constructed, which may require buffering or temporary storage depending on the architecture.

If the HMAC contract signs the **entire body** directly along with the prefix/headers:

- Computing HMAC costs **O(C + B)**.
- A **separate** body SHA-256 pass is not necessarily required, but all body bytes must still be processed and the controller must still be able to read the content after authentication.
- Do not unilaterally change the format from "HMAC over full body" to "HMAC over body hash" solely for performance; this is a protocol/signature contract change.

**There is no universal rule that signing the body hash is always faster than signing the body directly.** Signing the body hash typically facilitates canonicalization and keeps the body portion of the string-to-sign fixed in size, but may require performing SHA-256 on the body and then HMAC on the canonical bytes; the benefit/cost depends on architecture, provider, and data path. Both should be benchmarked **with the same well-defined level of protection**.

### 3.2. Distinguishing Bytes Processed from Number of Copies

A 1 MiB JSON body can be:

1. Read from the network into a server buffer.
2. Copied into a byte array in the HMAC filter to compute the digest.
3. Copied again when a wrapper replays the body to the controller.
4. Deserialized into a Java object graph with additional allocations.

HMAC may only hash 1 MiB once, yet **allocation/copying and GC** remain significant. To optimize, measure total bytes allocated per request, GC pauses, heap/direct memory, throughput, and p95/p99—not just the nanoseconds of `Mac.doFinal()`.

### 3.3. Safe Tag Verification

Suppose HMAC-SHA256 produces a 32-byte tag. After decoding in the proper format, check the length and compare the MAC bytes using an appropriate primitive, for example:

```java
boolean valid = MessageDigest.isEqual(expectedTag, receivedTag);
```

Do not use `Arrays.equals` or write a custom loop that may terminate early based on content if the threat model requires limiting timing leaks. Do not truncate the tag to save a few network bytes or a few CPU operations without rigorous cryptographic review and protocol agreement. Also do not cache a "signature valid" result solely by URL: authentication must be bound to the exact method, URI, signed headers, body, timestamp, nonce, and key.

## 4. Large Bodies: CPU, Memory, and Application Replayability

### 4.1. Why Pre-Handler Authentication May Require Buffering

If HMAC covers the body and the server only allows the handler to run **after verifying the entire body**, the verifier must read the full body before concluding the MAC is valid. In Spring MVC, the original request's `ServletInputStream` is typically consumed after one read; if a filter reads the body and passes the original request to the controller, `@RequestBody` may have no data left.

A synchronous JSON design with a small limit can:

1. Check `Content-Length` as an initial hint, **but do not trust it as the sole limit**.
2. Read at most `MAX_BYTES + 1` to detect over-limit payloads on actual bytes.
3. Cache the body bytes in a wrapper capable of properly replaying `getInputStream()` and `getReader()`.
4. Compute the body digest directly on the cached bytes.
5. Verify the MAC, timestamp, key, and nonce; only then allow the controller to read the body from the wrapper.

Spring MVC's `ContentCachingRequestWrapper` **does not automatically guarantee replaying** an input stream that has already been read to exhaustion by a filter; it caches data already read for observation and does not replace a properly designed replayable-body wrapper. For JSON streaming or large files, a different strategy is needed.

### 4.2. Formula for Estimating Buffer Memory

If at a given time there are `N` requests holding a body of average size `B` and the number of copies or effective overhead factor is `A`:

```text
M_body ≈ N × B × A
```

As an **illustrative** example, 500 concurrent requests with a 1 MiB body already consume roughly 500 MiB for just a single byte-array copy; with additional buffers and object allocations, usage is even higher. That does not yet count other requests, application heap, TLS/Netty buffers, database objects, or memory reserved for GC.

Therefore, raising the body limit from 1 MiB to 16 MiB can heavily impact load capacity even though the HMAC computation time per request still looks acceptable. **Size limits, concurrency limits, timeouts, and backpressure** usually yield far greater impact than shaving a few microseconds off HMAC.

### 4.3. Streaming and Uploads Do Not Mean Skipping Authentication

For large uploads/files:

- Hash the body as a stream so the entire payload does not need to stay in heap; it can be spooled to an isolated disk/object store with size and disk quotas.
- **Do not pass unverified content to business logic with irreversible side effects.** Allowing downstream processing before the MAC of the entire body is verified alters the trust boundary.
- A purpose-built chunk-signing/streaming MAC mechanism may be used, but that is a **new signing contract** with rules for chunk ordering, checksums, length, stream termination, and replay protection. Do not stitch independent tags together without a threat model.
- Check whether proxies/gateways compress/decompress/transform the body. The verifier must hash the exact **bytes that the client signed** per the contract.
- Set quotas for disk spool, body size, request time, stream count, and cleanup handling when the client cancels the connection.

With Spring WebFlux, the body is a `Flux<DataBuffer>`; reading and caching must properly manage pooled `DataBuffer` instances and re-provide the body downstream if consumed. Do not call `block()` on the event loop; nor use unbounded `DataBufferUtils.join(...)` as a universal solution for large uploads.

## 5. Canonicalization: Optimize in the Right Place Without Dropping Signed Fields

Part of the HMAC request cost is actually building the **canonical bytes**. For example:

```text
canonical = version + "\n"
          + method + "\n"
          + canonicalPathAndQuery + "\n"
          + canonicalSignedHeaders + "\n"
          + sha256Hex(bodyBytes)
```

Operations may include:

- Parsing and normalizing path/query according to rules for percent-encoding, parameter ordering, duplicate keys, and empty values.
- Normalizing header names, whitespace, and signed header ordering.
- Converting character data to UTF-8; avoiding parsing/serializing JSON bodies if the contract signs raw bytes.
- Allocating `StringBuilder`, intermediate strings, byte arrays, digests, and the MAC tag.

Sound optimization approaches:

1. **Publish a clear canonical request specification.** Limiting ambiguity keeps the code simple and avoids trying multiple normalization variants.
2. **Bound the size/count of headers and query parameters** before canonicalizing; reject duplicate headers that cause ambiguity.
3. **Avoid creating unnecessary intermediate strings** if profiling proves allocations are significant; bytes can be written into a bounded buffer.
4. **Use a single canonicalizer version in the verifier** and independent golden test vectors between client and server; do not fall back to trying multiple canonicalization variants.
5. **Do not drop signed headers, method, URI, or body digest** merely to make the canonical string shorter. Changing the scope of signed data is a security and protocol change.

Example of a dangerous "optimization" mistake: when an API requires signing `POST /orders/123` together with the body, dropping the body digest from the signature can allow modifying the content while the MAC remains valid. No performance gain justifies breaking request integrity guarantees.

## 6. Key Lookup, Key Rotation, and Conditional Cache Optimization

Each HMAC request must identify the shared secret **matching the client/tenant/key ID**. If credential lookup hits a database, remote KMS, or secret manager on every request, network latency can outweigh cryptographic CPU. Caching can help, but introduces stale-credential risk upon revocation/rotation.

### 6.1. Credential Caching Principles

- Cache by a clearly scoped identifier, such as a **bounded/normalized** tenant/client/key ID—never cache a single system-wide shared secret.
- Cache entries must carry key state, `validFrom`, `validTo`, and version/revocation metadata; re-check time-based policy on each use.
- TTL/cache invalidation must serve **key revocation** requirements. A revoked key must not continue authenticating indefinitely because one instance still holds it in cache.
- Bound cache size, memory retention, concurrency, and negative caching. If negative caching is used to reduce load for nonexistent key IDs, avoid leaking key existence and use a sensible TTL.
- Do not log key material, `SecretKeySpec`, `Mac` objects, secret `byte[]` copies, or full credential records.
- In multi-tenant systems, do not allow client A to locate secret B by supplying a foreign key ID or an unauthenticated tenant header; pre-authentication lookup yields only a **candidate credential**, not a granted identity.

### 6.2. Is Caching `Mac` Safe?

`javax.crypto.Mac` is a **stateful object and must not be assumed thread-safe**. Sharing a single `static Mac` and calling `update/doFinal` concurrently is wrong. Each request can create and `init` its own `Mac`, or reuse per-thread/per-execution only after verifying safety with the provider and secret lifecycle.

Pre-initializing/reusing can reduce initialization overhead on some JVMs/providers, but has drawbacks:

- Keeps secrets alive longer in objects, requiring memory/key lifecycle policies.
- `ThreadLocal<Mac>` can retain an **old key after rotation**, especially in long-lived thread pools.
- In WebFlux, a single reactive request can run across multiple threads; correctness must not depend on thread affinity and stateful `Mac` instances.
- Object pooling/locking can introduce contention and tail latency worse than the benefit.

**Engineering recommendation:** default to an independent `Mac` instance per verification. Only optimize `Mac` lifecycle after benchmarks prove `getInstance/init` is a bottleneck, backed by concurrency, rotation, and thread-safety tests.

## 7. The Replay Store Can Be the Real Bottleneck

Timestamp checking is usually a local parse/comparison; **nonce replay protection** is what requires shared state. Across multiple nodes and gateways, verifiers must enforce the same anti-replay semantics.

A typical atomic operation when using Redis:

```text
SET replay:<scope>:<keyId>:<nonce> 1 NX PX <ttlMillis>
```

`SET NX` succeeds only if the nonce does not already exist. `PX` sets the TTL. The key namespace must distinguish client/tenant/key ID according to the verified model; nonce data must follow retention policies and raw values must not be logged.

### 7.1. Goals of Replay Store Optimization

| Measure | Appropriate When | Non-Negotiable Trade-off |
| --- | --- | --- |
| Connection pooling and configured timeouts | High round-trip volume or requests wait on connections | Do not raise timeouts indefinitely and hang authentication. |
| Single atomic insert-if-absent command | Avoiding "exists then insert" race conditions | Do not replace with check-then-set to save cost. |
| Partition/shard by appropriate namespace | High load and replay store supports distribution | Never allow the same nonce to be accepted on different shards. |
| Measure latency/p99 and timeouts | Needing visibility into the store's impact on tail latency | Store errors must **fail closed** if the API requires anti-replay. |
| Bounded TTL aligned with timestamp window | Needing to reclaim old keys | Do not let a key expire while the same timestamp is still valid. |
| Reject clearly invalid format/time before store | Reducing wasted writes | Do not reserve nonces for requests whose MAC has not been verified. |

If the accepted timestamp window is 5 minutes in the past and 30 seconds in the future, the nonce TTL must account for future skew and cross-node margin. Setting a TTL of only 5 minutes from first receipt can be **insufficient** for a request with a future timestamp that remains valid after the nonce has been evicted.

### 7.2. Verification Order and Cost Under Malicious Traffic

A pipeline may reject requests missing headers, exceeding body limits, or carrying malformed/expired timestamps **before** MAC verification to save CPU. However:

- Do not grant `Authentication`, record a "valid used nonce," or run business logic before verifying the MAC.
- If key lookup incurs network cost, throttle traffic with arbitrary key IDs, enforce timeouts, rate limits, and controlled caching.
- Do not leak key or secret existence through differing public error messages; timing differences must be evaluated against the threat model.
- Do not skip MAC verification before writing the nonce just to reduce latency; forged requests could fill up replay store space.
- Do not allow requests through on replay store timeout: trading security for availability by disabling anti-replay alters the security model.

**An anti-replay nonce is not an idempotency key.** Two valid requests using two different nonces can still create two orders; operations with side effects require a separate business idempotency policy, including across gateway retries.

## 8. Estimating Throughput, CPU, and Queueing

As request rate increases, small average costs can accumulate into bottlenecks. If `C_cpu` is the CPU seconds needed to authenticate one request and `K` equivalent CPU cores are dedicated to that work, a simplified upper bound is:

```text
authentication_cpu_capacity ≈ K / C_cpu    (requests/second)
```

This is **not a production throughput prediction**: I/O, lock contention, heap/GC, store latency, and scheduling can make actual throughput much lower; requests also share CPU with business logic and other runtime work.

By Little's Law in a stable system:

```text
in_flight_requests ≈ arrival_rate × mean_response_time
```

If traffic arrives faster than it can be processed, queues and in-flight requests grow; when each request holds a body buffer, memory grows accordingly. Therefore observe **p95/p99** rather than only p50 or the mean. Nonce store latency or an unusual cache miss can spike p99 even when MAC computation is fast for most requests.

### Illustrative Calculation Scenario

Suppose a service receives 1,000 requests/second and each request holds on **average** one 256 KiB body copy for 100 ms. Applying Little's Law to these hypothetical numbers: roughly 100 requests are concurrently in flight, corresponding to about **25 MiB** for that single buffer layer alone, excluding other objects. If response time rises to 1 second at the same arrival rate, there can be roughly 1,000 in-flight requests and about **250 MiB** of buffers if concurrency limits/backpressure are absent.

The goal of this example is to show that **tail latency can create memory pressure**. Real-world sizing must account for heterogeneous body size distributions, per-request overhead, maximum concurrency, rejection/throttling, and the distinction between heap and direct memory.

## 9. Microbenchmarking HMAC with JMH

To find out how much CPU `Mac.getInstance/init/doFinal` and `SHA-256(body)` consume, you can use **Java Microbenchmark Harness (JMH)**. Do not use a `for` loop in `main()` taking total `System.nanoTime()` as a standard benchmark: JIT warmup, dead-code elimination, GC, allocations, CPU frequency scaling, and scheduling can skew results.

### 9.1. Standalone JMH Example for Cryptographic Operations

The snippet illustrates three measurements: body SHA-256, HMAC with a newly created `Mac` per call, and HMAC with a `Mac` initialized separately for **each JMH worker thread**. It uses a **dummy benchmark key**—never a production secret.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(java.util.concurrent.TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
@State(Scope.Thread)
public class HmacCostBenchmark {

    @Param({"0", "1024", "65536", "1048576"})
    public int bodySize;

    private byte[] body;
    private SecretKeySpec key;
    private Mac reusableMac;

    @Setup(Level.Trial)
    public void setup() throws GeneralSecurityException {
        body = new byte[bodySize];
        Arrays.fill(body, (byte) 0x5a);
        byte[] fakeSecret = new byte[32];
        Arrays.fill(fakeSecret, (byte) 0x32);
        key = new SecretKeySpec(fakeSecret, "HmacSHA256");

        reusableMac = Mac.getInstance("HmacSHA256");
        reusableMac.init(key);
    }

    @Benchmark
    public void bodySha256(Blackhole bh)
            throws GeneralSecurityException {
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        bh.consume(sha256.digest(body));
    }

    @Benchmark
    public void hmacNewInstance(Blackhole bh)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        bh.consume(mac.doFinal(body));
    }

    @Benchmark
    public void hmacReusedPerBenchmarkThread(Blackhole bh) {
        // Mac.doFinal resets the object to its initialized state.
        // @State(Scope.Thread) prevents concurrent use of this Mac.
        bh.consume(reusableMac.doFinal(body));
    }
}
```

**Benchmark limitations:**

- `hmacNewInstance` and `hmacReusedPerBenchmarkThread` measure HMAC **directly on body bytes**, not full canonicalization, SHA-256 body digest, body buffering, Redis, key lookup, or the Spring Security chain.
- `bodySha256` creates a new `MessageDigest` on each invocation, thus measuring setup as well; if you want to isolate instance-creation cost, add a separate benchmark and explain the exact variant.
- `Mac.doFinal` resets state back to the initialized state with the same key per the JCA API; the reuse pattern here is only safe within **JMH's thread scope**. Do not infer from this result that `ThreadLocal<Mac>` should be used in production, especially with key rotation/WebFlux.
- The benchmark uses a fixed byte-array input to compare operations; it does not reflect network reads or body allocation costs upon request arrival.
- The parameters 0, 1 KiB, 64 KiB, and 1 MiB are only an example size set; replace them with your actual size distribution.
- Run on a JDK/CPU/provider and configuration close to production, controlling background processes, memory, and thread count. Report results with units, error intervals, and runtime specs; **do not extrapolate performance from another machine**.

### 9.2. Benchmarking the Full HMAC Canonical Contract

If the contract signs `body-sha256`, add a test including:

1. Compute `SHA256(bodyBytes)`.
2. Encode the digest per contract (hex or base64) and build canonical bytes.
3. `Mac.init(secret)`, `Mac.doFinal(canonicalBytes)`.
4. Compare the tag bytes against a valid fixture tag.

Measure each step individually and the total pipeline to observe allocations from hex/UTF-8 conversions, not just the cryptographic primitives. Verify output using golden test vectors; do not apply optimizations that alter canonical bytes. Dropping a delimiter or changing header order breaks the signature rather than speeding it up.

## 10. Measuring Real Latency in Spring Security with Micrometer

### 10.1. Recommended Metrics

| Metric | Type | Scope |
| --- | --- | --- |
| `hmac.authentication.duration` | Timer | Full authentication path from verifier start to final outcome. |
| `hmac.stage.duration` | Timer | Bounded stages: `parse`, `key_lookup`, `body_digest`, `mac_verify`, `replay_store`. |
| `hmac.authentication.requests` | Counter | `outcome=accepted/rejected/error` and bounded reason enum. |
| `hmac.signature.verifications` | Counter | `result=match/mismatch` at the MAC comparison itself. |
| `hmac.replay.store.errors` | Counter | Timeout/unavailable from the replay store. |
| HTTP request latency | Framework timer | Whole endpoint latency to put authentication in business context. |
| JVM/Runtime metrics | Gauges, histograms | CPU, heap/direct memory, allocation, GC, thread/connection pressure. |

Tags must have bounded cardinality: server-side route ID/template, stage, result/outcome/reason enum, and configured region/environment. Never attach **shared secrets, high-cardinality key IDs, raw client IDs, signatures, nonces, body hashes, raw URIs/queries, or request IDs** to time series.

### 10.2. End-to-End Measurement Pattern at the Verifier

Java example with Micrometer for a synchronous authentication coordinator. The types `HmacPrincipal`, `HmacRequest`, and `HmacVerifier` are application-implemented.

```java
final class MeteredHmacAuthentication {
    private final MeterRegistry meterRegistry;
    private final HmacVerifier verifier;

    MeteredHmacAuthentication(
            MeterRegistry registry,
            HmacVerifier verifier) {
        this.meterRegistry = registry;
        this.verifier = verifier;
    }

    HmacPrincipal authenticate(
            HmacRequest request,
            String trustedRouteId) {

        // Route must be a server-side allowlisted ID,
        // never a raw URI or routeId from a client header.
        Timer.Sample timer = Timer.start(meterRegistry);
        String outcome = "error";

        try {
            HmacPrincipal principal = verifier.verify(request);
            outcome = "accepted";
            return principal;
        } catch (BadCredentialsException expected) {
            outcome = "rejected";
            throw expected;
        } finally {
            timer.stop(
                Timer.builder("hmac.authentication.duration")
                    .tag("route", trustedRouteId)
                    .tag("outcome", outcome)
                    .register(meterRegistry));
        }
    }
}
```

This example measures around `verifier.verify(...)`. If the verifier does not yet include replay store/key lookup, the timer will not reflect those parts. On requests with a body, choose start/end points that capture the actual body read/hash cost, but avoid double-counting the same interval across multiple filters.

When infrastructure errors need classification, add dedicated catch blocks for `ReplayStoreUnavailableException`/`CredentialStoreUnavailableException` to increment the corresponding `error` metric and **fail closed** per the API contract. Do not use `exception.getMessage()` as a tag. Setting `outcome=error` for unclassified exceptions in the sample code is a conservative choice for observability.

In WebFlux, the timer must wrap the subscription/reactive completion lifecycle using the appropriate operator; a `try/finally` around **creating the `Mono`** does not measure the asynchronous execution that follows. Account for `onError`, `doFinally`, cancellation, and possible `retry/resubscribe`; do not call `block()` on the event loop to collect measurements.

## 11. Reading p95/p99, Throughput, and Alerting Properly

Average time can remain low even when a small fraction of requests wait long on Redis. Inspect:

- **p50:** median experience; useful, but does not replace the tail.
- **p95/p99:** uncovers anomalous latency from cache misses, stop-the-world GC, queueing, and Redis/network tails.
- **Throughput (RPS)** and rejected/throttled request rate: distinguish fast timing caused by rejecting most requests from capacity to process valid requests.
- **CPU utilization, allocation/GC, and memory pressure:** reveal resource limits.
- **Replay store p95/p99, timeouts, and error rate:** diagnose dependency-driven tail latency.
- **Body size distribution:** body size buckets correlate directly with hashing/buffering.

With Micrometer's Prometheus registry, `hmac.authentication.duration` is typically exported as time series following the exporter's conventions. Exact bucket/count/sum names and histogram presence depend on meter distribution configuration; verify the actual metrics endpoint.

For example, if histograms in seconds are enabled:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(hmac_authentication_duration_seconds_bucket[5m])
  )
)
```

**Condition:** the query above is only valid when the exporter actually emits `hmac_authentication_duration_seconds_bucket` and the `route` label. If the timer only exports count/sum/max without buckets, configure the histogram accordingly; do not "derive" p99 from `sum/count`, which is merely the mean.

To inspect throughput of the authentication path:

```promql
sum by (route, outcome) (
  rate(hmac_authentication_requests_total[5m])
)
```

When setting latency SLOs or alerts, derive targets from service requirements and baselines—**do not assign arbitrary p99 thresholds**. A useful performance alert should pair with replay store errors, saturation, body size mix, and deployment markers.

## 12. DoS-Resilient Optimization: Bound Inputs Before Heavy Computation

An HMAC verifier is a resource-consuming endpoint exposed to unauthenticated traffic. An attacker does not need the shared secret to send large bodies or invent endless unknown key IDs, forcing the application to parse and query credentials.

Defensive layers to consider:

| Input Behavior | Risk | Appropriate Control |
| --- | --- | --- |
| Large bodies or unbounded uploads | OOM, direct memory pressure, hash bandwidth/CPU | Body size limits at gateway/container/filter, quota-backed spooling, and timeouts. |
| Very long or duplicate headers/queries | Canonicalizer CPU consumption, parser ambiguity | Byte/field-count limits, strict validation, and rejection of duplicate signed headers. |
| Continuous random key IDs | Cache misses, DB/secret manager load | Rate limits/connection quotas, timeouts, bounded negative cache when appropriate. |
| Repeated invalid signatures | Wasted MAC operations and log events | Rate limiting, rate-limited event logging, aggregated metrics. |
| Many valid nonces with genuine MACs | Growth of keys in replay store | Per-authenticated-client quotas, TTL, and capacity planning. |
| Slow connections / incomplete bodies | Holding connections/buffers open | Header/body read timeouts, in-flight limits, slow-client protection. |
| Concurrent replay requests | Race conditions / Redis store cost | Atomic reservation on shared store and backpressure; do not drop anti-replay. |
| Uncontrolled gateway retries | Duplicate body/hash/nonce work, duplicate business ops | Retry policy and business idempotency keys. |

Prefer **early rejection of inputs that are definitely invalid** per the contract while preserving security correctness. For instance, header count limits, timestamp format checks, and body size caps do not require trusting identity first; conversely, never grant authority from an unverified `X-Client-Id`.

Design clear public error semantics:

- `401 Unauthorized`: invalid signature, invalid timestamp/nonce, unacceptable key.
- `403 Forbidden`: authenticated client lacking authority.
- `413 Content Too Large`: body exceeds limit.
- `429 Too Many Requests`: rate limiting per defined policy.
- `503 Service Unavailable` or appropriate infrastructure error: replay store unavailable, **fail closed**.

These codes are API contract examples aside from standard HTTP semantics; do not turn Redis errors into `signature_invalid` to mask latency/outages.

## 13. Performance Comparison Between Spring MVC and Spring WebFlux

Both stacks must verify the **same canonical bytes**, key, timestamp, nonce, and authorization policy. They differ mainly in I/O model, concurrency, and buffer management.

| Aspect | Spring MVC / Servlet | Spring WebFlux / Reactive |
| --- | --- | --- |
| Body | `ServletInputStream`, replayable wrapper for `@RequestBody` | `Flux<DataBuffer>`, bounded decorator/cache for downstream subscription. |
| Scheduling | Typically tied to servlet request threads, can be async | Event loop/reactive scheduling; do not block network operations on event loop. |
| Replay store | Synchronous Redis/JDBC client if architecture uses blocking threads | Appropriate reactive client; blocking calls must be offloaded to a controlled scheduler. |
| Context | `SecurityContextHolder` managed by Spring in request lifecycle | `ReactiveSecurityContextHolder` and Reactor Context. |
| Performance pitfall | Multiple body buffers, GC, thread pool saturation | `block()`, pooled `DataBuffer` leaks, repeated subscribe/retry, missing backpressure. |
| Latency measurement | Around synchronous verifier/filter and HTTP timer | Measure in reactive signal lifecycle, distinguishing cancel/error/complete. |

**Do not assume WebFlux is always faster than MVC** or vice versa. Performance depends on real workload, number of blocking downstreams, body sizes, runtime, gateway, and replay store. Choose the stack based on application architecture; an HMAC microbenchmark is insufficient justification to switch platforms.

## 14. End-to-End Benchmarking Through Proxy/Gateway

Testing HMAC directly in a unit test misses substantial overhead:

- TLS termination, TLS re-encryption/mTLS, and upstream certificate validation.
- Path prefix rewrites, percent-encoding, query normalization, and signed header forwarding.
- Body compression, chunked transfer, buffering, or gateway limits.
- Connection pooling, keep-alive, HTTP/2 ↔ HTTP/1.1 translation, ingress rate limiting.
- Shared nonce store contention across multiple verifiers/nodes and key lookup cache misses.
- Security filter chain, authorization, JSON decode/validation, and handler execution.

Design **two complementary benchmark layers**:

1. **In-process integration test:** requests pass through the Spring Security chain, verifier, body wrapper/decorator, and controller; measure stages and verify correctness. Use `MockMvc` or `WebTestClient` with the real security configuration—do not merely bind a controller and conclude authentication ran.
2. **HTTP end-to-end load test:** an independent client signs requests and sends them through a gateway/TLS and multiple backends to a production-like replay store. Monitor CPU, p95/p99, error/status distribution, cache hit rate, nonce store latency, and memory.

A valid HMAC load test must generate a **new nonce and new signature over the exact canonical body** for every request. If a single signed request is reused, subsequent requests are rejected by the replay guard; the benchmark may measure a very fast `401` path and report "high" throughput, which does not reflect capacity for valid requests.

### Suggested Load Matrix

| Axis | Illustrative Test Values | Goal |
| --- | --- | --- |
| Body size | 0 B, 1 KiB, 64 KiB, 1 MiB, near limit | Isolate hashing, buffering, GC, and gateway costs. |
| Request type | Valid HMAC; wrong signature; malformed; expired; replay; 403 | Distinguish branches through MAC/replay/authorization. |
| Credential | Cache hit, cache miss, verify-only key, revoked key | Measure lookup latency and key rotation behavior. |
| Concurrency | Stepwise load increase within lab limits | Find maximum sustainable throughput, saturation, p99. |
| Replay store | Healthy, injected latency, timeout, cluster failover | Check tail latency and fail-closed semantics. |
| Proxy mode | Direct backend, TLS gateway, path rewrite, mTLS upstream | Measure canonicalization overhead/correctness. |
| Runtime | JDK/provider/CPU, heap size, GC config | Detect regressions after upgrades. |
| Body/content | Raw JSON bytes, gzip if contract allows, duplicate header/query | Prove optimizations do not break signatures. |

**Separate valid load from malicious load** and evaluate rate limiters: if 80% of traffic is rejected early, low CPU may be good for infrastructure protection, but says nothing about capacity to process business requests.

### Empirical Measurement Procedure

1. Define functional targets and security invariants: valid MAC, freshness, atomic nonce, 401/403, and no secret leaks.
2. Choose a production-like environment and control JDK, CPU, container limits, gateway, replay store, and network zone.
3. Prepare request fixtures with golden vectors; use an independent signer to sign each request.
4. Warm up the JVM, connection pools, JIT, and caches per scenario; distinguish cold-start from steady state.
5. Record a baseline at low load, then ramp RPS/concurrency in a controlled manner and observe latency and saturation.
6. Apply one small change at a time: canonical buffer allocation, credential cache, I/O batching, or body strategy.
7. Compare p50/p95/p99, throughput, allocations, GC, Redis RTT, and error rates—not just MAC time.
8. Re-run security/regression tests; keep an optimization only if signed bytes are unchanged and no bypass or stale-key risk is introduced.

Do not benchmark in production with real keys, sensitive raw bodies, or with the nonce guard disabled to boost request counts. In a lab you may measure a pure crypto function separately, but **do not treat numbers from a security-disabled environment as proof of full-path protection capacity**.

## 15. A Runbook When HMAC p99 Spikes

Suppose after a deployment, HMAC request p99 increases noticeably. How to isolate it:

1. **Locate where it increased:** HTTP server p99, authentication timer, or upstream gateway latency? If only the gateway increased, check TLS/upstream routing first.
2. **Check body distribution:** did body sizes, content encoding, or buffer/copy counts change?
3. **Measure each stage:** `key_lookup`, `body_digest`, `mac_verify`, `replay_store`; use a profiler if CPU/allocations rose.
4. **Check cache/key rotation:** did credential miss rate, number of `VERIFY_ONLY` keys, revocation status, or DB/network change?
5. **Check the nonce store:** p99 round-trip, connection pool, timeouts, hot shards, and key count/TTL; do not disable nonces to "fix" p99.
6. **Check resources:** CPU throttling, thread pool/event loop saturation, heap/direct memory, GC, socket exhaustion.
7. **Check proxy changes:** did URI rewrites, signed header normalization, or body decompression increase rejections/retries?
8. **Check traffic mix:** ratio of bad signatures, expired, replay, malformed, and 403; avoid comparing a valid-load benchmark against production full of rejected traffic.
9. **Reproduce with synthetic data:** run the same test vectors on the before and after versions, on identical JDK/hardware/policy.
10. **Verify regression tests:** better performance is not enough; signatures, nonces, key lifecycle, and access controls must still hold.

Do not log shared secrets, full signatures, raw canonical requests, nonces, raw URIs/queries, or bodies to find "what's slow." Use stage timers, trusted system-generated correlation IDs, bounded route IDs, and synthetic traffic fixtures.

## 16. Common Optimization Mistakes

| "Optimization" | Risk | Correct Approach |
| --- | --- | --- |
| Dropping `body-sha256` from canonical request | Body can be modified while MAC stays valid. | Keep signing contract; optimize buffering/streaming safely. |
| Dropping timestamp/nonce or storing nonces per node | Replaying valid requests across multiple nodes. | Shared replay store, atomic insert-if-absent, sufficiently long TTL. |
| Failing open on Redis timeout | Disables anti-replay during infrastructure failures. | Fail closed with proper error codes/alerts. |
| Sharing a `static Mac` across threads | Races and corrupted MAC results, secret state risk. | Separate state per verification/worker and proper rotation. |
| Unbounded key caching | Revocation does not take effect promptly, secret lingers in memory. | Bounded cache, expiry/invalidation, and secret read controls. |
| Truncating tag to reduce CPU | Weakens forgery resistance depending on truncation, breaks protocol. | Full tag strength per design; avoid unilateral changes. |
| Skipping strict URI/header checks to "save parsing" | Parser ambiguity and request signing confusion. | Clear canonical grammar, input bounds, golden tests. |
| Logging raw body/secrets while profiling/debugging | Leaks sensitive data into logs/APM. | Stage metrics and synthetic fixtures; never dump credentials. |
| Benchmarking only `Mac.doFinal()` to infer API throughput | Ignores key lookup, Redis, body, proxy, framework. | Combine JMH and full-path load testing. |
| Replaying one pre-signed request in a load test | Most requests hit replay rejection; invalid throughput number. | Generate fresh nonce/signature for valid requests. |
| Confusing 403 with HMAC failure | Misattributes authentication vs authorization cost. | Classify responses and outcomes separately. |
| Raising body limits indefinitely to "avoid 413" | OOM, GC pressure, and DoS. | Per-endpoint body/concurrency/timeout quotas. |
| Calling blocking Redis on the WebFlux event loop | Blocks event loop, increases tail latency. | Reactive client or appropriate bounded scheduler. |
| Changing everything at once | Impossible to tell which change helped or caused a regression. | Measure baseline, change one thing at a time, test correctness. |

## 17. Pre-Production Checklist

- [ ] Clearly versioned canonical request contract with test vectors for method, URI/query, headers, and body bytes.
- [ ] Selected HMAC-SHA256/algorithm and MAC comparison implemented properly; no dropping signed fields to optimize.
- [ ] Measured CPU of body SHA, HMAC, and canonicalization across body sizes on production-like JDK/CPU.
- [ ] Measured key lookup cache hits/misses, key rotation, and revocation behavior without exposing secrets.
- [ ] Shared replay store across all verifiers, atomic nonce reservation, appropriate TTL, and fail closed.
- [ ] Body-size limits, header/query limits, timeouts, connection/concurrency limits, and streaming/spooling policy in place.
- [ ] MVC body wrapper or WebFlux body decorator preserves exact bytes for the controller to re-read; no unbounded buffering.
- [ ] No shared `static Mac`, no blocking I/O on the WebFlux event loop, no retaining old keys too long after rotation.
- [ ] Micrometer metrics use bounded route/stage/outcome enums—no secrets, key IDs, or raw nonces/signatures/bodies.
- [ ] Observe p50/p95/p99, RPS, memory/GC, replay store RTT, and request body sizes; distinguish success/reject/error.
- [ ] Load test executed through the Spring Security chain and production-like proxy/gateway, with fresh signed requests per attempt.
- [ ] Verified 401 (auth failure), 403 (insufficient authority), 413, 429, fail-closed on store errors, key rotation, and multi-tenant isolation.
- [ ] Runbook available distinguishing HMAC CPU, Redis latency, body buffering, proxy rewrites, and signature mismatches.
- [ ] Security integration/regression tests re-run after every optimization.

## 18. Self-Assessment Questions

1. Why is measuring only `Mac.doFinal()` insufficient to predict p99 of an HMAC-authenticated HTTP request?
2. If the canonical request includes `SHA256(body)`, which parts have costs proportional to body size?
3. When signing the body directly vs signing the body digest, what are the protocol and computational cost differences?
4. With 500 concurrent requests and a 1 MiB body, why can buffering even one copy already create heap pressure?
5. Why should `ContentCachingRequestWrapper` not be assumed by default to be a replayable body wrapper after a filter consumes the stream?
6. Should a single `static Mac` be used for all requests to reduce `getInstance()` overhead? Why or why not?
7. How does credential caching improve latency yet risk breaking key revocation?
8. Why is an atomic Redis `SET NX` preferable to a two-step "check exists then write"?
9. If the replay store times out, should the system let requests through to preserve throughput?
10. Why does a load test repeatedly sending the same timestamp/nonce/signature fail to represent capacity for processing valid requests?
11. How do you distinguish HMAC CPU cost from body buffering, key lookup, and nonce store costs using metrics?
12. Why can a good p50 paired with a high p99 indicate contention or dependency tail issues?
13. If a gateway modifies the signed `Host` and path, what impact appears on signature accuracy and processing cost?
14. In WebFlux, what happens when calling `block()` on the event loop to look up a key or store a nonce?
15. Why does an HMAC match not imply the request is granted business authority?
16. Propose a benchmark covering all these cases: valid HMAC, wrong MAC, replay, revoked key, large body, and gateway TLS termination.

**Takeaway:** HMAC request authentication performance is not solely the speed of the HMAC-SHA256 algorithm. Real cost usually stems from **body hashing/buffering, canonicalization, credential lookup, replay-store round-trips, concurrency, and the gateway**. Measure with JMH *and* end-to-end load testing, optimize after identifying bottlenecks, and preserve the canonical contract, atomic anti-replay, proper key rotation, and separate authorization rules. An optimization that weakens integrity or passes unverified requests is not a valid optimization.
