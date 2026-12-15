# Limits of Timing Measurements

**Timing measurement** is the practice of observing execution times to detect relationships between processing duration and protected data. In HMAC-based HTTP authentication, the typical sensitive spot is comparing the server-recomputed **expected HMAC tag** against the **client-supplied HMAC tag**. If comparison stops immediately at the first differing byte, processing time can depend on how many leading bytes matched—a *timing side channel*.

However, measuring time is not the same as proving security. A Java program running on the JVM involves JIT compilation, garbage collection, schedulers, and complex CPU hardware; an HTTP request also traverses TLS, proxies/gateways, key registries, canonicalization, replay stores, and authorization. Those layers can introduce noise dwarfing the tag comparison signal. Conversely, **failing to observe a difference in one measurement** does not prove a system is leak-free.

This lesson belongs to the **Constant-time comparison** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module uses shared secrets and canonical requests covering method, URI, signed headers, and/or body for HMAC HTTP authentication; it also requires timestamp/nonce replay defense, key rotation management, proxy/gateway testing, and separating authentication from authorization.

> **Principle:** Constant-time comparison mitigates leaks from **secret tag comparison**. Timing tests supply empirical evidence **under the measured conditions**, never absolute proof that the entire HTTP authentication flow runs in uniform time or has zero side channels.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how timing leaks arise from **early-exit** HMAC tag comparisons.
2. Distinguish timing across **comparison primitives**, **HMAC verifiers**, and **end-to-end HTTP requests**.
3. State the limits of single measurements, small samples, means/medians, and p-values.
4. Identify effects of JIT, GC, CPU, thread scheduling, timer overhead, networks, and gateways.
5. Design experimental groups with equal tag lengths differing only in mismatch byte position, using warm-up and interleaved ordering.
6. Apply Java 17 `MessageDigest.isEqual` within its true scope without claiming whole-request constant-time guarantees.
7. Write correctness tests, design illustrative benchmarks, and interpret results with explicit caveats.
8. Pair safe tag comparison with strict signature parsing, expected HMAC computation, timestamp/nonce, key rotation, and authorization.

## 2. Sources of Timing Leaks When Comparing HMAC Tags

Assume HMAC-SHA256 outputs a full **32-byte** tag:

~~~text
expectedTag: 32 bytes computed by server from secret and canonical request
suppliedTag: 32 bytes decoded from caller's X-Signature
~~~

A typical byte-comparison loop used for ordinary data can exit early:

~~~java
// Buggy example: do not use to compare cryptographic tags.
static boolean insecureEquals(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) {
            return false; // Stops immediately at first differing byte.
        }
    }
    return true;
}
~~~

If byte 0 differs, the program may run one iteration. If the first 31 bytes match and only byte 31 differs, it executes nearly all 32 iterations. When an attacker can submit many probe tags and observe latency, this path risks leaking information about **the expected tag’s prefix**.

One cannot conclude that a single Internet request suffices to read mismatch positions. Exploitation depends on query budgets, noise, expected-tag stability, rate limiting, and attacker vantage point. Still, **unproven exploitability** is no excuse to leave an early-exit comparator in authentication code.

### 2.1. What Secrets Are Being Protected?

| Data | Security Role | What to Avoid |
| --- | --- | --- |
| Shared HMAC secret | Long-lived or session key | Never log or transmit externally; protect in secret manager |
| Expected HMAC tag | Server-computed value used for comparison | Do not expose prefix match degree via execution |
| Presented signature | Caller-sent, attacker-controllable | Validate format/length; never treat as proof before comparing |
| Tag length | Typically public per algorithm | Safe to reject wrong length; do not equate with secret byte values |
| Key ID | Credential identifier, usually non-secret | Avoid building oracles leaking status/ownership beyond policy |
| Timestamp/nonce | Non-secret metadata that is signed | Block replays with time windows and atomic nonce stores |
| Principal/scope | Server-side registry permissions | Never infer from caller-declared headers |

The goal of timing-safe comparison is avoiding leaking **expected tag content** via mismatch positions; it does not require requests with varying body sizes and methods to have identical latency.

### 2.2. HMAC Does Not Replace TLS or Replay Defense

HMAC verifies integrity and authenticity under a shared secret. It does not encrypt URIs, headers, or bodies. TLS remains essential in transit. A valid request can be replayed verbatim and still yield **the exact same HMAC tag**, hence timestamps/nonces and replay stores are mandatory.

## 3. What Does “Constant-Time” Mean?

In cryptography, constant-time usually means preventing **secret values** from dictating observable control-flow branches, memory access patterns, and execution timing. For full HMAC-SHA256 tags, comparison is designed not to halt at the first differing byte.

Illustrative structure:

~~~java
// Illustrates processing all bytes; prefer library APIs in production.
static boolean fullScan(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) {
        return false; // Valid tag length is public contract info.
    }

    int diff = 0;
    for (int i = 0; i < expected.length; i++) {
        diff |= expected[i] ^ supplied[i];
    }
    return diff == 0;
}
~~~

At the source level, the loop does not exit early on mismatched bytes. Yet you cannot infer that JVM/JIT/CPU will execute **identical clock cycles** for every secret value. Source-level full scans and machine-level timing behavior are two distinct evaluation levels.

### 3.1. Java 17: MessageDigest.isEqual

In Java, the standard choice for tag/digest bytes is:

~~~java
import java.security.MessageDigest;

boolean macMatches = MessageDigest.isEqual(expectedTag, suppliedTag);
~~~

This API is preferable to custom early-exit loops or comparing hex/Base64URL strings. When using it:

- Enforce **fixed tag length** per contract: full HMAC-SHA256 = 32 bytes.
- Decode signatures to `byte[]` prior to comparing.
- Never run `expectedHex.startsWith(presentedHex)` or compare just an 8- or 16-byte prefix.
- Never claim this call guarantees constant-time **for the whole verifier, JVM, and HTTP endpoint**.
- Read the API documentation for your exact deployed JDK version; array lengths and surrounding steps can affect total latency.

### 3.2. Why Not Choose String.equals / Arrays.equals?

~~~java
// Should not be used as an HMAC tag comparator:
boolean a = expectedHex.equals(presentedHex);
boolean b = java.util.Arrays.equals(expectedTag, suppliedTag);
~~~

General equality methods may optimize for performance and exit immediately upon finding a mismatch. Furthermore, string equality is sensitive to uppercase/lowercase hex, Base64URL padding, or noncanonical representations. **Validate encoding**, decode, and **compare full tag bytes**.

### 3.3. Public-Length Checks vs. Secret-Dependent Early Exits

If a signature is 20 characters while the contract mandates 43 unpadded Base64URL characters of HMAC-SHA256, the verifier may reject during format parsing. Callers already know the length they sent. The primary danger of early-exit comparison is timing reflecting **expected tag content** when both tags already share valid length.

This does not mean all early errors are harmless: responses can leak key existence, scopes, or revocation status if poorly designed. Those are **separate oracles**, distinct from prefix-comparison leaks.

## 4. Three Timing Measurement Layers to Separate

### 4.1. Comparator-Only

~~~text
expected[32] + supplied[32]
           |
   MessageDigest.isEqual
           |
        true/false
~~~

This isolated experiment compares tag bytes alone. It omits parsing, HMAC computation, secret managers, HTTP, and networking. That makes checking mismatch-position dependence easier, yet does not reflect final API latency.

### 4.2. In-Process Verifier

~~~text
HTTP adapter
  -> parse signature/keyId/timestamp/nonce
  -> key registry lookup
  -> canonicalize path/query/headers
  -> SHA-256 raw body
  -> HMAC-SHA256 expected tag
  -> decode/compare
  -> freshness, nonce gate
~~~

Latency can be dominated by body hashing, key caches, parsers, or shared nonce stores. A gap between “malformed signature” and “wrong HMAC tag” is not necessarily a comparator leak; the two classes traverse **different code paths**.

### 4.3. End-to-End HTTP

~~~text
Client -> TCP/TLS -> load balancer -> WAF/API gateway
       -> HTTP server -> verifier -> application
       -> response network -> Client
~~~

Network round-trips, connection reuse, queueing, WAFs, backend nodes, and caches all add noise. A tiny comparator delta can disappear externally, yet **noise is never a reliable cryptographic defense**.

| Layer | What Can Be Found | What Cannot Be Inferred |
| --- | --- | --- |
| Comparator-only | Signs that wrong byte index affects compare | That the whole HTTP service is safe |
| Verifier in-process | Differences across verifier steps | That an Internet attacker can observe them |
| HTTP end-to-end | Latency distribution from one vantage point | Zero leaks across all networks/hardware/runtimes |

## 5. Noise Sources When Measuring on Java 17

### 5.1. JIT, Tiered Compilation, and Warm-Up

The JVM transitions from interpreted code to compiled code, inlines methods, updates branch profiles, or deoptimizes. Consequently, the first 1,000 measurements reflect warm-up rather than steady-state behavior.

A solid harness uses warm-up, multiple runs, records runtime/JDK versions, and avoids measuring groups in a fixed order.

### 5.2. Garbage Collection and Allocation

If every iteration creates `String`s, Base64URL-decodes, allocates `byte[]` arrays, logs output, or throws exceptions, allocation/GC overhead can swamp the comparator.

- Comparator tests: pre-allocate byte arrays outside the timed region.
- Verifier tests: accept allocation as part of the pipeline, yet analyze separately.
- Track GC pauses/pressure where possible.
- Never attribute every outlier to secret-dependent comparison.

### 5.3. CPU, Memory, Scheduler

Noise sources include caches/TLB, branch prediction, DVFS/Turbo Boost, thermals, SMT/hyper-threading, context switches, thread migration, noisy VM neighbors, OS interrupts, and microcode. Source code with a fixed loop count **never proves** equal machine-cycle counts.

### 5.4. Timer Resolution and Overhead

`System.nanoTime()` returns nanoseconds for **relative elapsed time**, without guaranteeing 1 ns real resolution or accuracy. Every timer call carries overhead; a tiny comparison can take comparable or less time than timer invocation itself.

Never read `25 ns` and claim the comparison runs in **exactly 25 nanoseconds** on every CPU.

### 5.5. Network/Proxy Noise

| Component | Source of Variance |
| --- | --- |
| TCP/TLS | Handshakes, keep-alive, congestion, retransmissions |
| Gateway | Rate limits, WAF, tracing, header/path rewrites |
| Load balancer | Routing to different nodes, varying queue depths |
| HTTP server | Thread-pool saturation, request buffering |
| Key registry | Cache hit/miss, secret manager latency |
| Replay store | Network RTT, shard contention, store failures |
| JVM | GC, JIT, class loading |
| Business layer | DB queries, authorization, and response building |

Measuring response times of two HTTP requests with different inputs alone cannot pinpoint the cause of a delta.

## 6. Seeing No Difference Does Not Prove Security

Suppose an experiment observes:

~~~text
Group A (wrong first byte):  median 4.8 ms
Group B (wrong last byte):   median 4.9 ms
Observed difference:         0.1 ms
~~~

This result **is insufficient to prove** the comparator is constant-time or that any delta stems from tag comparison. Network noise, small samples, clock drift, key-cache differences, or routing to different nodes could explain it.

### 6.1. Three Ways to Phrase Findings

| Evidence | Appropriate Phrasing |
| --- | --- |
| Code has early exit on mismatched byte index | Structural leak source present; requires remediation |
| Benchmark detected no difference | No clear difference observed under measured conditions |
| Multiple tests + library/runtime review | Increases confidence in leak mitigation; not absolute proof |

### 6.2. A Large p-Value Does Not Prove Two Groups Are Equal

If a test yields `p = 0.6`, it does not prove two timing distributions are identical. The test may lack statistical power or data may be too noisy. To evaluate **equivalence within an acceptable margin**, define an equivalence margin, sensitivity, and confidence bounds.

### 6.3. Sample Size Has No Universal Magic Number

Required sample size depends on signal magnitude, variance, heavy tails, vantage point, confidence/power targets, and group count. A glaring early-exit comparator is easy to spot locally; a tiny delta over the Internet may demand huge sample counts. Never state a rule like “running 1,000 times is enough.”

### 6.4. Do Not Discard Outliers Arbitrarily

GC pauses, context switches, and retransmissions produce outliers. Deleting samples from one group only after inspecting results introduces bias. Predefine filtering rules or robust statistics, and disclose dropped data and reasons.

## 7. Designing Experiments for the Right Question

A clear test hypothesis:

> “Given a fixed 32-byte expected HMAC-SHA256 tag and 32-byte supplied tags, does comparison duration depend on the position of the first differing byte?”

### 7.1. Controlled Input Groups

~~~text
expected:  fixed 32 bytes

A: differs only at byte 0
B: differs only at byte 15
C: differs only at byte 31
D: full match
~~~

Groups A/B/C share equal length, identical count of differing bytes, and differ only in **position**. If A has 16 bytes and C has 32 bytes, length handling gets measured too, failing to isolate prefix leakage.

Group D (valid tag) is useful for correctness, yet in end-to-end HTTP it continues to the replay store/authorization, skewing latency heavily. For measuring the comparator, keep D out of business branches.

### 7.2. Randomization/Counterbalancing

A flawed measurement layout:

~~~text
100,000 runs of A
100,000 runs of B
100,000 runs of C
~~~

JVM/JIT, CPU thermals, and caches drift over time. Interleave or counterbalance groups across many rounds and record the seed for reproducibility. Keep sample counts balanced across groups.

### 7.3. Keep Setup Outside the Timed Region

In a comparator-only benchmark:

- Pre-create `expected` and `supplied`.
- Avoid decoding signatures, calling `Random`, or allocating byte arrays inside the timed block.
- Never log or print to console during each comparison.
- Consume outputs to prevent dead-code elimination.
- Warm up and verify pass/fail correctness prior to measuring.
- Test across multiple runtimes/CPUs if conclusions span diverse deployments.

### 7.4. Correctness Before Timing

Must prove:

~~~text
expected vs expected          => true
expected vs wrong byte 0      => false
expected vs wrong byte 15     => false
expected vs wrong byte 31     => false
expected vs truncated tag     => false per contract
invalid Base64URL             => reject
~~~

A comparator that always returns `false` could run fast and uniformly yet have zero HMAC verification value.

## 8. Java 17: Safer Tag-Comparison Helper

Illustrative contract: clients send a **full 32-byte HMAC-SHA256 tag**, encoded as **43 unpadded Base64URL characters** in `X-Signature`.

~~~java
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Pattern;

public final class SignatureCheckV1 {
    private static final Pattern FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private SignatureCheckV1() {}

    public static boolean matches(
            byte[] expectedTag, String presentedSignature) {

        if (expectedTag == null || expectedTag.length != 32
                || presentedSignature == null
                || !FORMAT.matcher(presentedSignature).matches()) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag =
                    Base64.getUrlDecoder().decode(presentedSignature);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        if (suppliedTag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(suppliedTag)
                        .equals(presentedSignature)) {
            return false;
        }

        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
~~~

**Intentional limits of the helper:**

- It only compares tags; it **does not** look up secrets, compute HMAC, check timestamp/nonce, or authorize.
- Duplicate headers must be rejected by the HTTP adapter prior to calling the helper; never pick first/last values.
- Wrong signature formats/lengths can be rejected early. That does not leak any prefix of `expectedTag`.
- Never substitute `String.equals` for cryptographic byte comparison after decoding.
- Accept only one encoding/version; never try hex or other Base64 variants until one passes.

### 8.1. Compute Expected HMAC Before Comparing

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ExpectedHmacV1 {
    private ExpectedHmacV1() {}

    public static byte[] calculate(
            byte[] trustedSecret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }
}
~~~

Verifier executes:

~~~java
byte[] expectedTag = ExpectedHmacV1.calculate(
        secretFromTrustedKeyRegistry,
        canonicalBytesRebuiltFromReceivedRequest);

boolean macValid =
        SignatureCheckV1.matches(expectedTag, signatureHeader);
~~~

Never trust an expected tag or canonical string supplied by the caller in a header. If the server uses a body digest, it must hash **the actual received raw body bytes**, never taking a client-declared digest as truth.

## 9. Java 17: Local Benchmark Illustrating Limitations

This example must not be treated as proof of constant-time; it solely demonstrates input setup and avoiding common pitfalls.

~~~java
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

public final class LocalTimingDemo {
    private static volatile int sink;
    private static final int GROUPS = 3;
    private static final int SAMPLES = 10_000;

    public static void main(String[] args) {
        byte[] expected = new byte[32];
        Arrays.fill(expected, (byte) 0x5a);

        byte[][] cases = new byte[GROUPS][];
        for (int g = 0; g < GROUPS; g++) {
            cases[g] = expected.clone();
        }
        cases[0][0] ^= 1;
        cases[1][15] ^= 1;
        cases[2][31] ^= 1;

        // Warm-up for all three groups.
        for (int i = 0; i < 100_000; i++) {
            boolean result = MessageDigest.isEqual(
                    expected, cases[i % GROUPS]);
            sink ^= result ? 1 : 0;
        }

        long[][] timings = new long[GROUPS][SAMPLES];
        int[] counts = new int[GROUPS];
        List<Integer> order = new ArrayList<>(GROUPS * SAMPLES);
        for (int k = 0; k < SAMPLES; k++) {
            for (int g = 0; g < GROUPS; g++) {
                order.add(g);
            }
        }

        // Fixed seed for reproducible ordering; NOT a nonce RNG.
        Collections.shuffle(order, new Random(2026L));

        for (int group : order) {
            long start = System.nanoTime();
            boolean result = MessageDigest.isEqual(
                    expected, cases[group]);
            long elapsed = System.nanoTime() - start;

            sink ^= result ? 1 : 0;
            timings[group][counts[group]++] = elapsed;
        }

        for (int g = 0; g < GROUPS; g++) {
            Arrays.sort(timings[g]);
            System.out.println("Group=" + g
                    + " median(ns)="
                    + percentile(timings[g], 50)
                    + " p90(ns)="
                    + percentile(timings[g], 90));
        }
        System.out.println("sink=" + sink);
    }

    private static long percentile(long[] sorted, int p) {
        int index = (int) Math.ceil(
                sorted.length * p / 100.0) - 1;
        return sorted[Math.max(0, index)];
    }
}
~~~

### 9.1. What Can Be Learned From the Demo?

- Three groups share identical tag length and differ only by mismatched byte index.
- Inputs are pre-allocated outside the timed region.
- Groups are interleaved instead of measured as three large contiguous blocks.
- Warm-up is present.
- Results feed a `volatile` sink to curb one form of dead-code elimination.

### 9.2. What Cannot Be Concluded?

- Cannot conclude timer precision is 1 ns.
- Cannot prove Java/JIT/CPU guarantees constant-time.
- Cannot deduce whether a remote attacker can or cannot measure a signal.
- Cannot conclude the whole HTTP verifier is constant-time.
- Cannot determine statistical significance from three printed medians alone.

For serious Java performance measurement, use **JMH** with proper warm-up, forks, and benchmarking discipline. Even JMH does not replace security reviews or threat-model-backed leakage analysis.

## 10. Interpreting Statistics Appropriately

### 10.1. Look Beyond a Single Average

A report should document:

- Sample counts and sampling strategy.
- Runtime/JDK, JVM flags, OS, CPU, and load environment.
- Vantage point and whether a proxy/gateway sits in path.
- Warm-up/fork/run counts and randomization order.
- Distribution, medians, quantiles, spread, and outliers.
- Group differences with effect sizes and suitable confidence intervals.
- Fixed variables and remaining limitations.

Two groups can share **identical medians yet differ in tails**. Means can be skewed by a handful of outliers. Inspect multiple statistics rather than one number.

### 10.2. Tests Are Not Absolute Proof

Methods like Welch’s t-test, permutation tests, or bootstrap confidence intervals help when data and assumptions fit. Yet:

- HTTP latencies often exhibit heavy tails, outliers, and serial dependence.
- Multiple groups/byte positions introduce the multiple-comparisons problem.
- `p < 0.05` does not automatically make an effect a practical security risk.
- `p > 0.05` does not prove two distributions are equal.
- Assessing equivalence demands an **acceptable difference margin**, adequate sample size, and sensitivity.

Tweaking outlier filters or methods until results look clean introduces bias. Pre-register the experimental plan and log any adjustments.

### 10.3. “Not Detected” Differs From “Does Not Exist”

Good phrasing:

> “With N samples under the specified JVM/JDK and network environment, the experiment detected no clear timing delta across groups. This does not rule out a signal smaller than measurement resolution or leaks in other environments.”

Avoid:

> “Proven that the endpoint is immune to timing attacks.”

## 11. Limits of Remote Measurements

Remote HTTP measurements routinely encounter:

- TCP/TLS handshakes or connection reuse.
- WAFs/rate limiters and API gateway filters.
- Load balancing across heterogeneous nodes.
- Secret manager/cache hits or misses.
- Thread scheduling and JVM GC.
- Replay store RTT and contention.
- Authorization/DB queries and response formatting.
- Network jitter, retransmissions, and OS buffering.

Comparing a **valid HMAC** request against a **bad HMAC** request sends the valid request into the replay gate and business logic. Any timing difference **cannot be attributed solely** to tag comparison.

To probe mismatched byte positions at the verifier layer, all probe requests should fail HMAC while sharing identical structure, key/URI/body, and valid signature encoding, differing only in tag byte position. Even then, key caches/networks/gateways add noise.

### 11.1. The Attacker Model Governs Confidence

Determine what an attacker can do:

1. Send how many requests before rate limiting triggers?
2. Repeat the exact canonical request inside the timestamp window?
3. Observe distinct statuses/bodies or only latency?
4. Send requests from the distant Internet, the same cloud region, or a local machine?
5. Route through a stable gateway or multiple nodes?
6. Probe over a long period to gather distributions?

Never use “Internet latency is very noisy” to excuse leaving an early-exit comparator unfixed. A closer attacker or one collecting many samples faces very different measurement conditions than a tester.

### 11.2. Nonces Do Not Replace Constant-Time Comparison

Many systems write nonces to the replay store **only after a valid HMAC** so attackers cannot pollute the nonce store. Consequently, **wrong-MAC** requests still reach tag comparison before rejection. Thus, timestamps/nonces curb replays yet do not replace safe tag comparison.

Rate limiting, generic errors, and monitoring are likewise complementary layers; they do not turn a branch-dependent comparator into constant-time.

## 12. Key Lookup Timing, Statuses, and Other Oracles

Example:

~~~text
nonexistent keyId  -> fast rejection
ACTIVE keyId       -> secret lookup + HMAC + compare
REVOKED keyId      -> separate policy branch
~~~

Branches can produce distinct timings. This **is not necessarily a tag-byte leak**, yet can disclose credential status beyond intended system exposure.

Potential mitigations:

- Generic external authentication errors.
- Rate limits and monitoring for key-ID probing.
- Consistent key-registry lookups and clear cache policies.
- Never log or return expected signatures or secrets.
- When required by the threat model, evaluate a dummy MAC path for unknown keys as an option with its own costs/risks; never let a dummy key authenticate successfully.

Not every system needs identical execution time for every key lookup. Identify **which information is sensitive** and evaluate practical risk.

### 12.1. Why Not Add Random Sleep to Mask Differences?

~~~java
// Counterproductive example: fails to fix early-exit comparison.
Thread.sleep(randomDelayMillis);
return unauthorized;
~~~

Random delays add noise without removing the underlying leak source; repeated probes average out noise while delays increase load and expand DoS exposure. Prioritize fixing the comparison, governing errors, and curbing clear oracles.

## 13. HMAC Canonical Requests Also Affect Timing

Sample signing contract:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256>

{"orderId":"order-42"}
~~~

Illustrative canonical text:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders
currency=VND
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<sha256-of-raw-body>
~~~

The server must:

1. Determine method/path/query and signed headers at a trusted HTTP boundary.
2. Compute SHA-256 of the **exact raw body bytes** per contract.
3. Build UTF-8 canonical bytes with LF and fixed field ordering.
4. Look up the exact key ID and secret record.
5. Compute expected HMAC-SHA256, decode the presented signature, and compare tag bytes.
6. Verify timestamp/nonce and authorization before running the business handler.

A 1 MB request body naturally costs more hashing time than a 20-byte body. That is variance by **data size**, not evidence of a prefix-leaking comparator.

### 13.1. Parser Differentials Often Matter More Than Timing

If the verifier normalizes `/v1/orders/` to `/v1/orders` while the router treats them as distinct, an HMAC can match one representation while the handler executes another. Likewise, duplicate query parameters `tenant=A&tenant=B` may follow differing first-wins vs. last-wins rules.

Constant-time comparison **cannot fix canonicalization/routing/authorization mismatches**. Test end-to-end and define unambiguous path/query/header contracts.

## 14. Replay, Rotation, and Authorization in Measurements

### 14.1. The Replay Gate Adds Its Own Timing Branch

With signed timestamp/nonce:

~~~text
x-timestamp:<unix-seconds>
x-nonce:<random-identifier>
~~~

The server checks the timestamp window and writes the nonce via **atomic put-if-absent** in a shared store **only after a valid HMAC**.

Categories:

| Case | Processing Path May Differ |
| --- | --- |
| Malformed signature | Rejected at parser |
| Valid-format signature, wrong MAC | Computes HMAC + compares, then rejects |
| Valid MAC, expired timestamp | Freshness reject |
| Valid MAC, seen nonce | Replay store → reject |
| Valid MAC, fresh nonce | Replay gate → principal/authorization |
| Valid MAC, insufficient permission | Authorization reject |
| Valid MAC, authorized | Business handler |

Because these traverse different steps, never attribute latency deltas across these categories solely to the comparator.

### 14.2. Key Rotation

~~~text
partner-a-k2 -> RETIRING, secret v2
partner-a-k3 -> ACTIVE,   secret v3
~~~

The verifier must pick **the exact secret by key ID**; never loop through all secrets until a tag matches. Caching and key states can produce timing differences, yet that is a **key lifecycle/policy** question, not tag comparison.

### 14.3. Authentication Differs From Authorization

Client A holding a valid secret can still sign a `DELETE` request targeting tenant B. The HMAC may match and timestamp/nonce may be fresh, yet authorization must check principal/action/resource/tenant and **deny** if unauthorized.

Never rely on self-declared `X-Role` or `X-Tenant-Id` headers to grant permissions, even when those headers are HMAC-signed.

## 15. Proxies/Gateways and Network Measurement Limits

~~~mermaid
sequenceDiagram
    participant C as Tester/Client
    participant G as Gateway/WAF
    participant V as HMAC verifier
    participant R as Replay store
    participant A as Application

    C->>G: HTTPS request + signed fields
    Note over G: TLS, queues, routing, rewrites, rate limits
    G->>V: Forward request
    V->>V: Canonicalize + expected HMAC + tag comparison
    V->>R: Nonce put-if-absent after valid MAC
    R-->>V: inserted or replay
    V->>A: Authenticated principal
    A->>C: HTTP response
~~~

Simplified mental model:

~~~text
T_observed ~ T_network + T_gateway + T_queue + T_parse
           + T_key_lookup + T_canonicalize + T_hmac
           + T_compare + T_replay + T_authorization
           + T_response
~~~

This is an analytical sketch, **not a strict additive measurement formula** when systems employ parallel processing or pipelining.

If a gateway alters path prefixes, trailing slashes, query escaping, or JSON bodies, signer and verifier can derive **different canonical bytes**. HMAC failures stemming from signed semantics cannot be fixed by adding jitter or changing statistical tests.

When verification sits at the gateway, protect the internal context/principal after auth. When verification sits at the backend, the gateway must preserve signed fields or apply trusted versioned mappings. Never trust caller-supplied `X-Original-URI` or `X-Forwarded-Host`.

## 16. Test Matrix for Timing Limits

| Category | Test | Objective |
| --- | --- | --- |
| Correctness | Valid 32-byte tag | Tag compare returns true |
| Correctness | Wrong first byte | Returns false |
| Correctness | Wrong middle byte | Returns false |
| Correctness | Wrong last byte | Returns false |
| Correctness | Short tag | Reject per contract |
| Correctness | Malformed Base64URL | Reject before comparison |
| Comparator timing | 32-byte tags flipping 1 bit at different positions | Compare distributions, not single samples |
| Comparator timing | Illustrative early-exit comparator | Identify prefix-dependent source |
| Comparator timing | `MessageDigest.isEqual` | Evaluate within API scope; does not prove whole HTTP |
| JVM | With/without warm-up | Identify JIT effects |
| JVM | Heavy allocations in timed block | Identify GC noise |
| CPU | Machine under load | Observe scheduling/cache impact |
| Timer | Ultra-short comparisons | Observe overhead/quantization |
| Design | Sequential group measurements | Detect time drift |
| Design | Randomized order | Reduce ordering confounders |
| Statistics | Small sample size | Do not claim absence of leaks |
| Statistics | High p-value | Do not infer equivalence |
| Statistics | Many groups/byte positions | Account for multiple comparisons |
| Verifier | Unknown key ID | Review status/timing oracle |
| Verifier | Bad tag format vs. wrong tag byte | Do not blame parser delta on comparator |
| Verifier | 1 KB vs. 1 MB body | Hashing cost changes |
| Verifier | Valid MAC vs. bad MAC | Replay/authorization branches differ |
| HTTP | Varying TCP connection reuse | Annotate connection conditions |
| HTTP | Different gateway nodes | Record routing/node effects |
| HTTP | WAF/rate limiting | Policies can dominate statistics |
| HTTP | Proxy path/body rewrite | Check canonicalization differences |
| Replay | Duplicate nonce | Reject at atomic replay gate |
| Rotation | k2/k3 overlap | Select exact secret by key ID |
| Authorization | Client A calls tenant B | Deny permission despite valid MAC |

### 16.1. Timing Tests Require Functional Validation

A comparator that runs fast and evenly because it **always returns false** is useless. Tests must verify:

- Valid tags pass comparison.
- Tags differing at any byte are rejected.
- No prefix/truncated tags are accepted.
- Invalid encodings are rejected.
- Valid HMACs are still rejected by replay/authorization gates when warranted.

### 16.2. Do Not Compare 200 OK Directly Against 401 Unauthorized

A `200 OK` request hits databases and writes audits; a `401` stops after comparison. Comparing latency between them mostly measures **divergent processing paths**, failing to isolate byte-level tag comparison.

## 17. Real-World Case: False Conclusion Due to Gateway and JVM

A testing team measures 500 requests wrong at the first byte and 500 wrong at the last byte against an Internet API. The first group has a median of `4.8 ms`, the second `5.0 ms`, and they report “HMAC is vulnerable to timing attack.”

To verify the claim, check:

1. **Code review:** Does the comparator exit early or use a proper tag-comparison API?
2. **Measurement point:** Did requests traverse a gateway or instrument the comparator directly?
3. **Inputs:** Identical 32-byte tag length, method/URI/body/key ID, differing only in tag byte?
4. **Ordering:** Were the two groups measured sequentially or interleaved?
5. **JVM:** Did warm-up/GC/JIT, CPU load, or runtime versions differ?
6. **HTTP:** Did TLS reuse, load-balancer routing, or WAF/rate limits differ?
7. **Statistics:** Sample size, effect size, spread, confidence intervals, outliers, and test assumptions?
8. **Conclusion:** Is there evidence in the code, or merely an unattributed latency delta?

An accurate report would read:

> “External probing observed a latency difference, yet gateway/JVM noise could not be separated from tag comparison. If code review confirms an early-exit comparator over secret bytes, fix it regardless of whether remote measurements are conclusive. After remediation, follow-up probes detected no clear signal under observed conditions; absolute security is not claimed.”

That conclusion is far more honest than claiming either “definitely exploitable” or “impossible to exploit because the network is noisy.”

## 18. Practice Exercises

1. **Code reading:** Explain why `insecureEquals` depends on mismatched byte position even when HTTP measurements show no delta.
2. **JUnit correctness:** Write tests for `SignatureCheckV1` covering valid tags, wrong first/middle/last byte, wrong lengths, malformed Base64URL, and null.
3. **Experiment design:** Build a pre-test table specifying groups, sample counts, warm-up, order randomization, JVM/runtime, effect size, and decision criteria.
4. **Isolating variables:** Compare a comparator-only benchmark against a verifier including parser/HMAC/key lookup. Identify which steps add noise.
5. **Interpreting p-values:** If an experiment yields `p = 0.5`, may you claim “constant-time proven”? Why or why not?
6. **Proxy test:** Behind a gateway rewriting `/public/v1/orders` to `/v1/orders`, identify the signing boundary and explain why signature errors are not timing leaks.
7. **Replay vs. compare:** Replay a valid-MAC request with a used nonce. Explain why rejection does not mean HMAC mismatched.
8. **Authorization:** A tenant A client sends a signed request for tenant B’s resource. Separate authentication, freshness, and authorization.

## 19. Timing Evaluation Checklist

- [ ] Threat model specifies attacker, vantage point, query rate, and observable responses.
- [ ] Cryptographic tag comparison uses a proper API like `MessageDigest.isEqual`; no prefix/early-exit loops.
- [ ] Full 32-byte HMAC-SHA256 tag; strict signature encoding/length.
- [ ] Distinguishes public length validation from secret-dependent comparison.
- [ ] Correctness tested before any timing experiments.
- [ ] Comparator timing groups share equal length and vary only mismatch byte index.
- [ ] Warm-up, randomized/counterbalanced order, and multiple runs included.
- [ ] Allocations, logging, and encoding kept out of timed region when measuring comparator only.
- [ ] JVM/JDK, CPU/OS, GC, load, and sample sizes recorded.
- [ ] Distributions, quantiles, effect sizes, and uncertainty inspected—not just means.
- [ ] High p-values never used to claim equivalence.
- [ ] Outlier handling predefined and disclosed consistently.
- [ ] Distinguishes local primitive, in-process verifier, and remote HTTP timing.
- [ ] Random sleep never added as a primary fix instead of removing leak sources.
- [ ] Key lookups, revoked states, error responses, and logs avoid unintended sensitive oracles.
- [ ] Canonical URI/headers/body and signature encoding specified and versioned.
- [ ] Gateways/parsers uphold signed semantics without trusting spoofable proxy metadata.
- [ ] Timestamp/nonce signed, atomic replay store after MAC, sufficient TTL.
- [ ] Key rotation selects secret by exact key ID without trying arbitrary keys.
- [ ] Authorization checks principal/action/resource/tenant independently of comparison.
- [ ] Report states clear limits on conclusions; never claims absolute constant-time from benchmarks alone.

## 20. Self-Check Questions

1. **Why is early-exit comparison dangerous?** Execution time can depend on the first differing byte position in the tag.
2. **Does observing no timing difference prove safety?** No; noise or small sample sizes can mask an effect.
3. **Does varying HTTP latency prove a comparator leak?** No; parsers, key lookup, GC, networks, replay, and authorization all contribute.
4. **In Java 17, which API should be used for HMAC tag comparison?** `MessageDigest.isEqual` on validated tag bytes.
5. **Does fast rejection of wrong tag lengths automatically leak secrets?** Not inherently; valid length is public contract info.
6. **Why not compare tags using `String.equals`?** It lacks suitable timing guarantees and introduces encoding ambiguity.
7. **Does `System.nanoTime()` have 1 ns absolute precision?** No; the unit returned does not guarantee 1 ns precision.
8. **What does warm-up accomplish?** Reduces variance from unstabilized JIT/tiered compilation.
9. **Why interleave/shuffle group order?** Limits time drift and JVM/CPU state changes acting as confounders.
10. **Does a high p-value prove two groups have equal timing?** No; statistical power, effect size, and equivalence margins must be evaluated.
11. **Do rate limiting or nonces replace constant-time comparison?** No; they are complementary defense layers.
12. **Can leaks be fixed with random sleep?** Unreliable; noise can be averaged out while the leak source remains.
13. **Does a valid MAC mean a request has not been replayed?** No; timestamps and nonces must be checked.
14. **Can switching keys during rotation change timing?** Yes, due to lookup/cache/policy; do not attribute directly to the comparator.
15. **Does a valid MAC let client A modify tenant B’s data?** No; authorization always checks real permissions.
16. **What should a timing test report state?** Measurement conditions, samples, variables, statistics, confidence levels, and conclusion limits.

## 21. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Foundation of message authentication with shared secrets.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests for HMAC primitives.
- **Java SE 17 API — `java.security.MessageDigest.isEqual`.** API for comparing digest/tag bytes under JDK semantics.
- **Java SE 17 API — `javax.crypto.Mac`, `System.nanoTime`.** HMAC primitive and relative clock used in benchmarks.
- **JMH — Java Microbenchmark Harness.** Java performance benchmarking tool; does not certify timing side-channel safety.
- **OWASP timing/side-channel testing guidance.** Context on controlling timing leaks in application authentication.

**Conclusion:** **The most important limit of timing measurement is the difficulty of inferring a security property from numbers influenced by dozens of other components.** Seeing no delta in a benchmark does not prove constant-time; seeing a latency difference does not automatically prove the comparator leaks prefixes. To reduce risk, use **full-length HMAC tags, strict parsing, appropriate tag-comparison primitives, and trusted canonical requests**, while auditing code/runtime, designing controlled measurements, interpreting statistics honestly, and maintaining replay protection, key rotation, gateway contracts, and authorization.
