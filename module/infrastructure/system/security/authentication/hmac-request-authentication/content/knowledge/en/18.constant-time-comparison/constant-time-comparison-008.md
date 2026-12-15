# Timing Tests When Comparing HMAC Signatures

> **Chapter:** Constant-time comparison  
> **Lesson:** *Timing tests* to detect whether MAC/tag comparisons leak information via processing duration.  
> **Context:** HTTP request authentication with HMAC using a shared secret and a canonical request containing method, URI, signed headers, and body. This connects signature comparison with timestamp/nonce replay protection, key rotation management, proxies/gateways, and authorization.

## 1. Why Are Timing Tests Needed?

A client invokes an HMAC-protected API:

```http
POST /v1/payments?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: 0M3HqYN8L0z2jcuTd-Aeaw
X-Signature: <base64url-hmac-sha256>

{"transactionId":"T-101","amount":100000}
```

The server reconstructs the canonical request from the real HTTP request, selects the valid shared secret, and computes:

```text
expectedTag = HMAC_SHA256(sharedSecret, canonicalRequestBytes)
receivedTag = BASE64URL_DECODE(X-Signature)
acceptedMac = secureCompare(expectedTag, receivedTag)
```

Suppose the tag comparison is implemented with a loop that **stops immediately upon hitting the first differing byte**:

```java
// EXAMPLE NOT TO BE USED for verifying MACs:
static boolean earlyExitEquals(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) return false;
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) return false;
    }
    return true;
}
```

If the two tags differ at the first byte, the function needs only one byte comparison. If leading bytes match and only the last byte differs, the function may scan nearly the entire tag. Depending on compiler, CPU, and runtime environment, this difference can affect observable timing.

That is a form of **timing side channel**: execution duration correlates with the position of the first mismatched byte. Under certain threat models and favorable measurement conditions, the difference can contribute to a *timing oracle*, weakening MAC verification security.

The goal of this lesson is not to chase the “fastest” number, but to:

1. Distinguish **functional correctness** from **not leaking information via mismatch position**.
2. Choose the right MAC comparison primitive in Java 17.
3. Structure *first / middle / last byte mismatch* experiments using controlled measurement methodology.
4. Understand the limits of `System.nanoTime()`, microbenchmarks, and statistical tests.
5. Test the real HMAC pipeline, not just an isolated comparison function.
6. Avoid confusing safe comparison with replay protection, key rotation, or authorization.

**Note:** Fast/slow runs on a laptop **do not prove** a program is cryptographically “constant-time.” Timing tests complement code review, proper API usage, execution-path analysis, and testing in target environments.

## 2. What Is the Scope of “Constant-Time”?

In HMAC comparison, “constant-time comparison” typically means **comparison work does not depend on secret contents or mismatched byte positions**, given protocol-fixed input lengths.

It **does not mean** every HTTP request completes in the exact same number of nanoseconds. CPU clock scaling, JIT, garbage collector, thread scheduling, caches, network load, and I/O all introduce variance.

### 2.1 Three Concepts to Distinguish

| Concept | Question to Answer | Tools / Practice |
| --- | --- | --- |
| **Functionally correct** | Are valid tags accepted and invalid tags rejected? | Unit tests, golden vectors |
| **Content-independent comparison** | Does comparison time depend on mismatch at start/middle/end? | Proper primitive, code review, timing experiments |
| **End-to-end timing behavior** | Does the verifier leak secrets across the full flow? | Integration tests, analysis of key lookup, canonicalization, MAC, nonce, I/O |

A function can be **functionally correct yet unsafe in timing**. Conversely, a comparison whose cost barely depends on data **cannot rescue** a signing flow using wrong canonical bytes or omitting nonces.

### 2.2 Sensitive Content vs. Public Data

In HMAC computation:

- **Shared secret** is confidential and must never be leaked.
- **Expected MAC** is computed by the server from the secret and rebuilt canonical bytes.
- **Supplied MAC** is the client-sent tag, which an attacker controls when sending forged requests.
- **Tag length** is usually a public property of the signing profile. For instance, a full HMAC-SHA256 tag is **32 bytes**.
- **Accept/reject outcome** is inherently observable via HTTP status. Minimizing leaks in comparison aims to avoid emitting extra signals about **leading bytes of the expected MAC**.

What we want to avoid is a pattern like:

```text
Tag wrong at byte 0   -> returns false early
Tag wrong at byte 31  -> performs many more comparisons
```

This is a relationship an attacker may try to infer given enough high-quality measurements.

### 2.3 Holding Length Fixed in Test Scope

Two full HMAC-SHA256 tags are always 32 bytes. Therefore, to test for leaks by **mismatch position**, use candidates that:

- Are all 32 bytes long.
- Are all **invalid tags**.
- Differ only at the start, middle, or end.
- Traverse the exact same profile, key, canonical request, and code path.

Do not compare a 1-byte candidate against a 32-byte candidate and conclude the function is not constant-time. Protocols are entitled to **reject wrong lengths before comparing** because tag format/length is not secret.

What deserves particular focus is ensuring **the position of the wrong byte does not systematically shift comparison duration**.

## 3. Comparing Tags in Java 17

### 3.1 Avoid Early-Exit Loops

A classic mistake:

```java
for (int i = 0; i < expected.length; i++) {
    if (expected[i] != supplied[i]) {
        return false; // Early exit by mismatched byte position.
    }
}
return true;
```

The loop contains a data-dependent branch at every byte, and iteration count depends on the first differing byte’s index. For MAC verification, avoid writing this style of comparison.

### 3.2 Why Not Default to `String.equals`?

In many APIs, tags arrive as Base64URL:

```text
X-Signature: E... (43 unpadded Base64URL characters)
```

Avoid checking with:

```java
// Avoid string comparison on MAC representations as a security check:
return expectedBase64Url.equals(suppliedBase64Url);
```

`String.equals` is built for general text equality; never assume it promises content-independent timing. Moreover, padding, alphabet, Unicode, or alternate Base64 representations can cause format logic to branch.

A better structure is:

1. Check that the signature header has a single value matching the profile.
2. Cap **text length** before decoding to reject huge inputs.
3. Validate unpadded Base64URL syntax and decode to bytes.
4. Confirm the result is exactly 32 bytes and canonically encoded.
5. Compute the expected HMAC as bytes from the real request.
6. Compare **two byte tag arrays** using an appropriate primitive.

### 3.3 Use `MessageDigest.isEqual`

Java/JCA offers:

```java
import java.security.MessageDigest;

// expectedTag is the 32-byte HMAC-SHA256 computed by the server.
boolean matched = MessageDigest.isEqual(expectedTag, suppliedTag);
```

In modern JDK versions, this method is designed to avoid deciding equality via early-exit mismatch position; JDK documentation describes comparison cost as tied to the length of the first digest argument rather than byte contents. To bound the code path clearly, pass the **fixed-length expected tag as the first argument** and validate that the supplied tag matches the profile’s exact length.

**Do not overgeneralize:** Using `MessageDigest.isEqual` **does not** guarantee every machine instruction, JIT trace, CPU, or entire HTTP handler executes in identical wall-clock time. System guarantees also depend on runtime version and all operations before/after comparison.

### 3.4 Do Not Hand-Roll “Constant Time” and Call It Done

You may see the XOR/OR pattern:

```java
// For discussion only; prefer an appropriate library primitive.
static boolean accumulatorEquals(byte[] a, byte[] b) {
    if (a.length != b.length) return false;
    int diff = 0;
    for (int i = 0; i < a.length; i++) {
        diff |= a[i] ^ b[i];
    }
    return diff == 0;
}
```

Conceptually, it does not stop at the first mismatch. Yet Java source code lets nobody assert with certainty that final machine code lacks compiler optimizations or microarchitectural differences. Do not invent cryptographic primitives when Java already supplies an appropriate API.

Note also `if (a.length != b.length)`: this is a **difference by public length**, not secret byte position. In a MAC profile, the right rule is rejecting wrong lengths before calling tag comparison.

## 4. Do Not Overlook Decoding, Format, and Key Lookup

A verifier usually performs several steps before calling `MessageDigest.isEqual`:

```mermaid
flowchart TD
    A["HTTP request at trust boundary"] --> B{"Format/size/duplicate headers valid?"}
    B -->|No| R["Reject"]
    B -->|Yes| C["Look up key by client ID, key ID, audience"]
    C --> D{"Key/profile currently permitted?"}
    D -->|No| R
    D -->|Yes| E["Build canonical bytes from real request"]
    E --> F["HMAC-SHA256 -> expectedTag 32 bytes"]
    F --> G["Base64URL decode suppliedTag -> 32 bytes"]
    G --> H["MessageDigest.isEqual(expectedTag, suppliedTag)"]
    H --> I{"MAC matches?"}
    I -->|No| R
    I -->|Yes| J["Check signed timestamp"]
    J --> K["Atomic nonce claim"]
    K --> L["Authorization + business idempotency"]
```

Whether tag decoding happens before or after HMAC computation may vary by implementation; what matters is **all mandatory checks run before business execution**, and secret-dependent branches do not create unintended oracles.

Other timing sources also deserve review:

| Step | Reason Timing Varies | Distinction to Make |
| --- | --- | --- |
| Signature format/length | Missing text, bad padding, invalid Base64URL | Public format info; still bound resource usage |
| Key lookup | Client/key ID existence, cache hit/miss, vault latency | May expose account/key enumeration depending on threat model |
| Canonicalization | Long or complex URI/headers/body | Timing depends on public request size, but requires DoS caps |
| HMAC | Differing payload byte lengths | HMAC cost scales with input size; profile must bound size |
| Tag comparison | Candidate wrong at start/middle/end | **Direct focus of this lesson** |
| Timestamp gate | Too old or too far in future | Typically runs after MAC; analyze state disclosure |
| Nonce store | Cache hit, miss, timeout, network | Can cause large deltas, not necessarily MAC-byte leaks |
| Authorization | Permitted vs. denied resource | Separate from constant-time MAC; curb enumeration per policy |

Not every HTTP error path needs identical latency. For example, requests missing a signature header can fail early. However, **the matching prefix position of an attacker-supplied tag** must never alter the comparison’s execution path.

### 4.1 Why Format Checks Do Not Undermine Comparison Goals

This HMAC-SHA256 contract uses unpadded Base64URL for 32-byte tags:

```text
Supplied header text: 43 ASCII characters [A-Za-z0-9_-]
Decoded bytes: strictly 32 bytes
```

A client sending a 3-character string can be rejected immediately. The mismatched byte position in the expected MAC is unrelated to whether the string meets length or alphabet rules. Those are observable, protocol-specified constraints.

**Content timing measurements** must compare candidates **that already passed identical format validation**, never mixing malformed inputs with syntactically valid wrong-MAC inputs.

### 4.2 Avoid Trying Multiple Keys or Multiple Decoding Schemes

An implementation like this is hard to analyze for timing and invites downgrades:

```text
for each availableKey:
    for each canonicalizationVariant:
        for each signatureEncoding:
            if HMAC(...) matches:
                accept
```

Iteration count can depend on allowed keys, ordering, and variants, shifting duration. Worse, it undermines signing-policy clarity.

Select the exact `clientId + keyId + audience + signingProfile` per policy, reject expired/revoked keys, accept a single defined tag format, and compute MAC over one permitted canonicalization. Key rotation may permit two distinct key IDs during a transition, which **never means** trying every secret on every request.

## 5. Designing Timing Tests for the Right Question

**Test question:** Given the same 32-byte expected tag, is a comparison wrong at byte 0 systematically faster than one wrong at byte 31?

Keep all other factors as constant as possible.

### 5.1 Test Dataset

Randomly generate one 32-byte expected tag and three candidates:

```text
expected = [32 bytes]

firstMismatch:
  copy expected, XOR 1 bit at index 0

middleMismatch:
  copy expected, XOR 1 bit at index 15

lastMismatch:
  copy expected, XOR 1 bit at index 31
```

Each candidate has **equal length** and differs by a single bit. Flipping one bit is a simple test-data construction; never use a production key or real request HMAC to build a benchmark.

Note that candidates are **not valid signatures** in the sense of “MAC matches,” yet they are valid **in byte length** for testing comparison behavior.

### 5.2 Groups to Compare

| Group | Comparator | Candidate | Logic Expectation | Purpose |
| --- | --- | --- | --- | --- |
| A | Early exit | Wrong byte 0 | `false` | Pattern prone to timing leakage |
| B | Early exit | Wrong byte 31 | `false` | Compare with A to observe extra byte scan cost |
| C | `MessageDigest.isEqual` | Wrong byte 0 | `false` | Hardened comparison path |
| D | `MessageDigest.isEqual` | Wrong byte 31 | `false` | Compare with C for mismatch-position dependence |
| E | Both | Valid tag | `true` | Functional check; not the primary timing-oracle group |
| F | Both | Wrong length | `false` | Format check; never mix into A–D |

When measuring only content-based leaks, **A vs. B** and **C vs. D** are the critical pairs. Do not compare “valid MAC” vs. “invalid MAC” and declare the comparator broken: valid requests proceed to the nonce store and handler, naturally taking different time than rejected requests.

### 5.3 Variables to Control

- **Warm-up:** let JIT compile code before collecting metrics.
- **Identical input length:** every expected/probe array in A–D is 32 bytes.
- **Batch sizing:** do not time single comparisons with one `nanoTime()` call; timer overhead can exceed the signal under study.
- **Interleaving:** do not measure all A samples followed by all B samples, because CPU temperature or JIT state can drift over time.
- **Order randomization:** shuffle group order each round using a reproducible seed.
- **No I/O inside the timed loop:** never log inside individual comparison calls.
- **Garbage-collection control:** avoid allocating objects inside the hot loop; inspect GC logs/JFR for deep analysis.
- **Session independence:** repeat across multiple JVM processes, times, and target environments.
- **Ensure outputs are consumed:** keep the compiler from dead-code-eliminating the timed work.
- **Protect secrets:** test data uses synthetic tags, never production shared secrets.

**Key takeaway:** These steps improve experiment quality, yet still **do not turn a hand-written microbenchmark into a proof of constant-time**.

## 6. Java 17: Experiment Measuring First/Last Byte Mismatch

Below is a complete Java 17 program using only the JDK. It deliberately places an early-exit comparator alongside `MessageDigest.isEqual`.

The program:

1. Generates a 32-byte test expected tag from `SecureRandom`.
2. Builds candidates wrong at the first, middle, and last bytes.
3. Verifies return-value logic before timing.
4. Warms up both comparators.
5. Measures in batches via `System.nanoTime()`, shuffling group order across rounds.
6. Reports median nanoseconds/call; **never assigns PASS/FAIL security verdicts from an arbitrary latency threshold**.

Save as `TimingComparisonLab.java`:

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

public final class TimingComparisonLab {
    private static final int TAG_BYTES = 32;
    private static final int WARMUP_ROUNDS = 8;
    private static final int MEASURE_ROUNDS = 31;
    private static final int WARMUP_CALLS = 20_000;
    private static final int CALLS_PER_BATCH = 40_000;

    // Keep results observable to curb dead-code elimination.
    // This does not prevent every possible JIT optimization.
    private static volatile int blackhole;

    private TimingComparisonLab() {}

    @FunctionalInterface
    interface ByteComparator {
        boolean equal(byte[] expected, byte[] supplied);
    }

    record Probe(
            String name,
            ByteComparator comparator,
            byte[] supplied) {}

    // UNSAFE EXAMPLE for verifying HMACs.
    static boolean earlyExitEquals(byte[] expected, byte[] supplied) {
        if (expected.length != supplied.length) {
            return false;
        }
        for (int i = 0; i < expected.length; i++) {
            if (expected[i] != supplied[i]) {
                return false; // Iteration count depends on mismatch position.
            }
        }
        return true;
    }

    static boolean recommendedEquals(
            byte[] expected, byte[] supplied) {
        return MessageDigest.isEqual(expected, supplied);
    }

    static byte[] changeOneBit(byte[] source, int index) {
        byte[] changed = source.clone();
        changed[index] ^= 1;
        return changed;
    }

    static void checkBehavior(
            byte[] expected, byte[] first, byte[] last) {
        if (!earlyExitEquals(expected, expected)
                || !recommendedEquals(expected, expected)
                || earlyExitEquals(expected, first)
                || earlyExitEquals(expected, last)
                || recommendedEquals(expected, first)
                || recommendedEquals(expected, last)) {
            throw new AssertionError("Incorrect comparator results");
        }
    }

    // Identical measurement wrapper for both comparators and positions.
    // Measures call overhead too; not exact single-instruction timing.
    static double measureNsPerCall(
            ByteComparator comparator,
            byte[] expected,
            byte[] supplied,
            int iterations) {

        int accepted = 0;
        long started = System.nanoTime();

        for (int i = 0; i < iterations; i++) {
            if (comparator.equal(expected, supplied)) {
                accepted++;
            }
        }

        long elapsed = System.nanoTime() - started;
        blackhole ^= accepted + supplied[0];
        return (double) elapsed / iterations;
    }

    static double median(List<Double> values) {
        List<Double> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int middle = sorted.size() / 2;
        if (sorted.size() % 2 == 1) {
            return sorted.get(middle);
        }
        return (sorted.get(middle - 1)
                + sorted.get(middle)) / 2.0;
    }

    public static void main(String[] args) {
        byte[] expected = new byte[TAG_BYTES];
        new SecureRandom().nextBytes(expected);

        byte[] first = changeOneBit(expected, 0);
        byte[] middle = changeOneBit(expected, 15);
        byte[] last = changeOneBit(expected, 31);

        checkBehavior(expected, first, last);
        if (recommendedEquals(expected, middle)) {
            throw new AssertionError("Middle mismatch accepted");
        }
        System.out.println("Comparator behavior: PASS");

        List<Probe> probes = List.of(
                new Probe(
                        "early-first",
                        TimingComparisonLab::earlyExitEquals,
                        first),
                new Probe(
                        "early-middle",
                        TimingComparisonLab::earlyExitEquals,
                        middle),
                new Probe(
                        "early-last",
                        TimingComparisonLab::earlyExitEquals,
                        last),
                new Probe(
                        "digest-first",
                        TimingComparisonLab::recommendedEquals,
                        first),
                new Probe(
                        "digest-middle",
                        TimingComparisonLab::recommendedEquals,
                        middle),
                new Probe(
                        "digest-last",
                        TimingComparisonLab::recommendedEquals,
                        last));

        // Warm-up to reduce initial JIT compilation effects.
        for (int round = 0; round < WARMUP_ROUNDS; round++) {
            for (Probe probe : probes) {
                measureNsPerCall(
                        probe.comparator(),
                        expected,
                        probe.supplied(),
                        WARMUP_CALLS);
            }
        }

        Map<String, List<Double>> samples = new LinkedHashMap<>();
        for (Probe probe : probes) {
            samples.put(probe.name(), new ArrayList<>());
        }

        for (int round = 0; round < MEASURE_ROUNDS; round++) {
            List<Probe> shuffled = new ArrayList<>(probes);
            // Random here only shuffles group order in the experiment.
            // Never use java.util.Random to generate secrets or nonces.
            Collections.shuffle(
                    shuffled, new Random(2026L + round));

            for (Probe probe : shuffled) {
                double ns = measureNsPerCall(
                        probe.comparator(),
                        expected,
                        probe.supplied(),
                        CALLS_PER_BATCH);
                samples.get(probe.name()).add(ns);
            }
        }

        for (Map.Entry<String, List<Double>> entry
                : samples.entrySet()) {
            System.out.printf(
                    "%-14s median = %.2f ns/op (%d rounds)%n",
                    entry.getKey(),
                    median(entry.getValue()),
                    entry.getValue().size());
        }
        System.out.println("blackhole=" + blackhole);
        System.out.println(
                "Timing numbers are observations, NOT a proof.");
    }
}
```

Run with JDK 17:

```bash
javac -encoding UTF-8 TimingComparisonLab.java
java TimingComparisonLab
```

Expected output format:

```text
Comparator behavior: PASS
early-first    median = <machine/JIT-dependent> ns/op (31 rounds)
early-middle   median = <machine/JIT-dependent> ns/op (31 rounds)
early-last     median = <machine/JIT-dependent> ns/op (31 rounds)
digest-first   median = <machine/JIT-dependent> ns/op (31 rounds)
digest-middle  median = <machine/JIT-dependent> ns/op (31 rounds)
digest-last    median = <machine/JIT-dependent> ns/op (31 rounds)
blackhole=<data-dependent value>
Timing numbers are observations, NOT a proof.
```

This is an **output template**, not a measured benchmark result. There is no fixed ns/op number valid across all CPUs/JVMs.

### 6.1 Proper Interpretation

If you observe:

```text
early-first < early-middle < early-last
```

across multiple independent runs, that behavior aligns with early exit: later mismatches require more byte comparisons.

For `MessageDigest.isEqual`, we expect no **consistent upward trend by first mismatched byte position** among 32-byte candidates. Nevertheless, means or medians can still differ due to noise, JIT, small sample counts, CPU effects, or compiler behavior.

**Never conclude “it is constant-time” because three medians are equal**, and do not jump to claiming a vulnerability if a single run shows a slightly higher median for the last group than the first.

### 6.2 Limitations of the Hand-Written Program

The demo intentionally avoids benchmark libraries outside the JDK, yet note:

- `System.nanoTime()` measures elapsed intervals and does not guarantee sub-nanosecond resolution capable of isolating individual byte comparisons.
- HotSpot may inline, unroll loops, eliminate code, or recompile differently after warm-up.
- Reusing the same `byte[]` alters cache behavior compared to live HTTP requests.
- Callbacks, `blackhole` updates, and loop overhead contribute to measurements.
- CPU thermals, frequency scaling, GC, thread scheduling, and OS activity can drown out the signal.
- Measurements do not generalize across all JVM versions, CPU architectures, or deployment setups.
- Batching calls improves signal-to-noise yet sacrifices strict per-call independence.

For rigorous performance benchmarking, **JMH** handles warm-up, forks, state, and blackholes properly. Even so, JMH is a performance tool; it **does not certify** constant-time security of cryptographic primitives.

## 7. Statistical Analysis: Is There a Data-Dependent Signal?

Rather than staring at a single number, inspect **timing distributions** across independent test groups.

### 7.1 Comparing Medians, Spread, and Distributions

Hypothetical example:

| Comparator | Wrong First Byte | Wrong Last Byte | Tentative Conclusion |
| --- | ---: | ---: | --- |
| Early exit | 3 ns/op | 16 ns/op | Signs of correlation with mismatch position |
| `MessageDigest.isEqual` | 15 ns/op | 15.3 ns/op | No clear difference observed in this measurement |

**Table values are hypothetical illustrations**, not real machine measurements or JDK speed promises.

Do not report only a mean. Record medians, percentiles like p10/p90, dispersion, and per-round/fork results. Those metrics expose outliers and shifting environment phases.

### 7.2 Welch's t-Test / *dudect*-Style Testing Concept

One leak-testing method builds **two simulated secret-input classes** and checks whether their timing distributions differ systematically. Welch’s statistic can be used:

\[
t = \frac{\bar{x}_A - \bar{x}_B}{
\sqrt{\frac{s_A^2}{n_A} + \frac{s_B^2}{n_B}}
}.
\]

Where:

- \(\bar{x}_A\) and \(\bar{x}_B\) are the group sample means.
- \(s_A^2\), \(s_B^2\) are sample variances.
- \(n_A\), \(n_B\) are respective independent sample counts.

A large absolute value **may** show the groups differ, yet **does not prove exploitability**, nor does a small value rule out leaks. Consider sample independence, multiple comparisons, environment, statistical power, and the threat model.

*dudect*-style testing seeks timing dependencies across input classes and can help in cryptographic audits. However, **in Java/JIT**, tests require tightly controlled runtime state; blindly copying a statistical threshold from another example does not guarantee reliable detection.

### 7.3 Why Samples Must Be Interleaved

Avoid collecting sequentially:

```text
A A A A A ... (1 million times)
B B B B B ... (1 million times)
```

and comparing averages, because CPU frequency may ramp or GC may fire between phases.

Prefer:

```text
A B B A A B B A ...
```

with randomized order, fixed fixtures, and enough rounds to reveal the distribution. Record JVM/CPU/version/config, round counts, GC activity, and raw results in an authorized test environment.

### 7.4 A Negative Result Is Not Proof of Security

“No timing leak found” can occur because:

- No real leak exists.
- The signal is smaller than the noise.
- Wrong input classes were chosen.
- JIT compiled the test path differently than production.
- Too few samples were run.
- Local setup differs from production runtime.
- The actual leak resides in **key lookup, format validation, or replay store** rather than comparison.

Thus, phrase test results as **“no timing dependency detected under this test configuration”**, never “proven strictly constant-time.”

## 8. Placing Safe Comparison Inside a Real HTTP Verifier

So learners do not stop at microbenchmarks, let us illustrate a core HMAC-SHA256 verifier in Java 17.

Illustrative signing contract:

| Field | Example | Constraint |
| --- | --- | --- |
| Version | `request-hmac-v1` | Included in canonical bytes |
| Audience | `payments-api-prod` | From server policy |
| Method | `POST` | Actual method at verification point |
| Raw target | `/v1/payments?mode=commit` | Matches backend’s representation |
| Content-Type | `application/json` | Unspecified variants rejected |
| Client ID | `billing-service` | Used to look up matching key |
| Key ID | `key-2026-11` | Key must still be valid |
| Timestamp | Unix epoch seconds | Signed and checked after MAC |
| Nonce | Base64URL of 16 bytes | Signed and claimed once |
| Body digest | SHA-256 hex of raw body bytes | Never parse/reserialize JSON before hashing |

The canonical request joins fields with LF (`0x0A`), UTF-8, no trailing LF:

```text
request-hmac-v1
payments-api-prod
POST
/v1/payments?mode=commit
application/json
billing-service
key-2026-11
<unix-epoch-seconds>
<base64url-nonce>
<sha256-hex-of-raw-json-body>
```

Signature:

```text
expected = HMAC_SHA256(secret, canonicalBytes)
received = BASE64URL_NO_PADDING_DECODE(signatureHeader)
macValid = MessageDigest.isEqual(expected, received)
```

**Mandatory principle:** `received` comes solely from a single format-checked signature header; `canonicalBytes` must be built from **the request the backend actually executes**, never from a separate client-supplied canonical string.

### 8.1 Java 17: Verifier Code Checking Tag, Time, and Nonce

The snippet below is a standalone example using an in-JVM mock replay store to spotlight **where comparison fits** in the pipeline. It signs test data, flips the first/last byte of the tag, and distinguishes format, MAC, and replay errors.

Save as `HmacConstantTimeDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacConstantTimeDemo {
    private static final String PROFILE = "request-hmac-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long MAX_PAST_SECONDS = 300L;
    private static final long MAX_FUTURE_SECONDS = 60L;

    private HmacConstantTimeDemo() {}

    enum Result {
        ACCEPTED, BAD_FORMAT, BAD_SIGNATURE,
        TOO_OLD, TOO_FAR_FUTURE, REPLAY, STORE_UNAVAILABLE
    }

    static class StoreUnavailableException extends Exception {
        StoreUnavailableException(String reason) {
            super(reason);
        }
    }

    interface ReplayStore {
        boolean claimOnce(String key, long ttlSeconds)
                throws StoreUnavailableException;
    }

    // For single-JVM demo only, no TTL or durability.
    static final class InMemoryStore implements ReplayStore {
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean claimOnce(String key, long ttlSeconds) {
            return used.add(key);
        }
    }

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body,
            String signature) {

        public Request {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null ||
                !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] value = Base64.getUrlDecoder().decode(nonce);
            return value.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(value).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static boolean validRequest(Request r) {
        return r != null
                && "POST".equals(r.method())
                && "/v1/payments?mode=commit".equals(r.rawTarget())
                && "application/json".equals(r.contentType())
                && "billing-service".equals(r.clientId())
                && "key-2026-11".equals(r.keyId())
                && r.timestamp() != null
                && r.timestamp().matches("[1-9][0-9]{9,11}")
                && validNonce(r.nonce())
                && r.body() != null
                && r.body().length <= 1_048_576;
    }

    private static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {

        if (!validRequest(r)) {
            throw new IllegalArgumentException("Invalid signed request");
        }
        String digestHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));

        String canonical = String.join("\n",
                PROFILE,
                AUDIENCE,
                r.method(),
                r.rawTarget(),
                r.contentType(),
                r.clientId(),
                r.keyId(),
                r.timestamp(),
                r.nonce(),
                digestHex);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] bytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(bytes);
    }

    private static String signForDemo(
            byte[] secret, Request request)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(secret, canonicalBytes(request)));
    }

    private static Result verify(
            byte[] resolvedSecret,
            Request request,
            Clock clock,
            ReplayStore store)
            throws GeneralSecurityException {

        if (resolvedSecret == null || resolvedSecret.length < 32
                || clock == null || store == null
                || !validRequest(request)
                || request.signature() == null
                || !request.signature()
                        .matches("[A-Za-z0-9_-]{43}")) {
            return Result.BAD_FORMAT;
        }

        final byte[] provided;
        try {
            provided = Base64.getUrlDecoder()
                    .decode(request.signature());
        } catch (IllegalArgumentException malformed) {
            return Result.BAD_FORMAT;
        }
        if (provided.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(provided)
                        .equals(request.signature())) {
            return Result.BAD_FORMAT;
        }

        // expected is a FIXED 32-byte tag from the server.
        byte[] expected = mac(resolvedSecret, canonicalBytes(request));

        // Never compare Strings or exit early on first byte mismatch.
        if (!MessageDigest.isEqual(expected, provided)) {
            return Result.BAD_SIGNATURE;
        }

        long signedAt;
        try {
            signedAt = Long.parseLong(request.timestamp());
        } catch (NumberFormatException invalid) {
            return Result.BAD_FORMAT;
        }

        long now = clock.instant().getEpochSecond();
        if (signedAt < now - MAX_PAST_SECONDS) {
            return Result.TOO_OLD;
        }
        if (signedAt > now + MAX_FUTURE_SECONDS) {
            return Result.TOO_FAR_FUTURE;
        }

        // Nonce is claimed ONLY AFTER MAC and timestamp pass.
        String replayKey = AUDIENCE + ":" + request.clientId()
                + ":" + request.nonce();

        try {
            // 300 + 60 + 60 margin; illustrative, not a universal TTL.
            boolean claimed = store.claimOnce(replayKey, 420L);
            return claimed ? Result.ACCEPTED : Result.REPLAY;
        } catch (StoreUnavailableException unavailable) {
            return Result.STORE_UNAVAILABLE;
        }
    }

    private static String newNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);
    }

    private static Request withSignature(Request r, String signature) {
        return new Request(
                r.method(), r.rawTarget(), r.contentType(),
                r.clientId(), r.keyId(), r.timestamp(),
                r.nonce(), r.body(), signature);
    }

    private static String alterTagByte(String signature, int index) {
        byte[] decoded = Base64.getUrlDecoder().decode(signature);
        decoded[index] ^= 1;
        return Base64.getUrlEncoder()
                .withoutPadding().encodeToString(decoded);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom rng = new SecureRandom();
        byte[] demoSecret = new byte[32];
        rng.nextBytes(demoSecret);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"),
                ZoneOffset.UTC);
        String timestamp = Long.toString(
                clock.instant().getEpochSecond());

        byte[] body = (
                "{\"transactionId\":\"T-101\","
                + "\"amount\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        Request unsigned = new Request(
                "POST", "/v1/payments?mode=commit",
                "application/json", "billing-service",
                "key-2026-11", timestamp, newNonce(rng), body, "");

        String validSignature =
                signForDemo(demoSecret, unsigned);
        Request valid =
                withSignature(unsigned, validSignature);

        // Use a fresh store per group except when replaying exact request.
        ReplayStore store = new InMemoryStore();

        System.out.println("First: "
                + verify(demoSecret, valid, clock, store));
        System.out.println("Replay: "
                + verify(demoSecret, valid, clock, store));

        Request badFirst = withSignature(valid,
                alterTagByte(validSignature, 0));
        Request badLast = withSignature(valid,
                alterTagByte(validSignature, 31));

        System.out.println("Bad first byte: "
                + verify(demoSecret, badFirst, clock, store));
        System.out.println("Bad last byte: "
                + verify(demoSecret, badLast, clock, store));
        System.out.println("Bad format: "
                + verify(demoSecret,
                        withSignature(valid, "abc"), clock, store));

        Request expiredUnsigned = new Request(
                valid.method(), valid.rawTarget(),
                valid.contentType(), valid.clientId(), valid.keyId(),
                Long.toString(
                        clock.instant().getEpochSecond() - 301),
                newNonce(rng), valid.body(), "");
        Request expired = withSignature(
                expiredUnsigned,
                signForDemo(demoSecret, expiredUnsigned));

        System.out.println("Expired with valid MAC: "
                + verify(demoSecret, expired, clock, store));

        ReplayStore unavailable = (key, ttl) -> {
            throw new StoreUnavailableException("timeout");
        };
        Request freshUnsigned = new Request(
                valid.method(), valid.rawTarget(),
                valid.contentType(), valid.clientId(), valid.keyId(),
                timestamp, newNonce(rng), valid.body(), "");
        Request fresh = withSignature(
                freshUnsigned,
                signForDemo(demoSecret, freshUnsigned));

        System.out.println("Store unavailable: "
                + verify(demoSecret, fresh, clock, unavailable));
    }
}
```

Run with JDK 17:

```bash
javac -encoding UTF-8 HmacConstantTimeDemo.java
java HmacConstantTimeDemo
```

Expected **status** output:

```text
First: ACCEPTED
Replay: REPLAY
Bad first byte: BAD_SIGNATURE
Bad last byte: BAD_SIGNATURE
Bad format: BAD_FORMAT
Expired with valid MAC: TOO_OLD
Store unavailable: STORE_UNAVAILABLE
```

**Takeaways:**

- Tags wrong at byte 0 and byte 31 are both rejected at the MAC step, yet status output **does not by itself prove** equal timing between the two cases.
- Replayed requests have valid MACs; the nonce store blocks subsequent attempts.
- Legitimately signed requests with stale timestamps are rejected by the time gate.
- Replay store unavailability results in rejection, never bypassing checks because the MAC matched.
- `MessageDigest.isEqual(expected, provided)` sits at the decision point of tag comparison; Base64URL strings serve transport only.
- `InMemoryStore` is an illustration without TTL, cluster sharing, or durability and **is insufficient for production**.

### 8.2 Limitations of the HTTP Verifier Example

The example fixes method, raw target, Content-Type, client ID, key ID, and audience to focus on MAC timing. On a real server, those values must be **read from the HTTP request at the trust boundary** and checked against policy; never trust a client-supplied `Request` object.

Also required:

- Reject duplicate signed headers, illegal CR/LF, and ambiguous request framing.
- Ensure hashed raw body bytes are the exact bytes processed by the backend, never parsing and re-serializing JSON before signing.
- Map client ID + key ID + audience + signing profile to an **active secret**, never hardcoding as in the demo.
- Check timestamps with safe arithmetic, including overflow guards when policies or inputs change.
- Atomic, consistent replay stores scoped by client/audience; fail closed when outcomes are uncertain.
- Authorization and business idempotency after authentication.
- Resource limits and logging to prevent DoS and data leaks.

## 9. How Measuring at Comparison Layer vs. HTTP Endpoint Differs

This is a key distinction in **timing testing**.

### 9.1 Microbenchmark: Isolating the Comparison

At the function level, we already ensure:

- Expected and candidate arrays are both 32 bytes.
- No HTTP stack or network is involved.
- No key manager, JSON parser, Redis, or database is touched.
- Candidates wrong at different positions are measured repeatedly.

This test helps detect certain data-dependent costs **inside the comparator itself**. It **does not** evaluate the full verifier.

### 9.2 Integration Test: Path of a Signed Request

A real HMAC request traverses:

```mermaid
sequenceDiagram
    participant C as Test client
    participant G as Gateway/Proxy
    participant V as HMAC verifier
    participant S as Replay store
    participant B as Business handler
    C->>G: HTTP request + signed headers + tag
    G->>V: Real request at trust boundary
    V->>V: Validate format and key lookup
    V->>V: Build canonical bytes and compute expected HMAC
    V->>V: Constant-time tag comparison
    alt Invalid HMAC
        V-->>C: Authentication failure
    else Valid HMAC
        V->>V: Check signed timestamp
        V->>S: Atomic nonce claim
        alt Store error / used nonce
            V-->>C: Reject
        else Unused
            V->>B: Authenticated identity + request
            B->>B: Authorization and idempotency
        end
    end
```

To test timing of **first- vs. last-byte wrong tags** at the endpoint layer, hold constant:

- Identical HTTP method, URI, headers, and body.
- Identical active key ID, client ID, and signing profile.
- Identical validly formatted timestamp/nonce (wrong-MAC paths reject before claiming).
- Identical signature text length and decoded byte length; both pass Base64URL validation.
- Identical gateway route, backend instance, and load conditions where possible.
- Identical response class for both wrong-MAC groups, avoiding format-error signal mixing.

Never compare an entirely valid request against an invalid-signature request and label the delta a “comparison timing leak.” A valid request proceeds to timestamp/nonce, authorization, and databases; it **must** follow a different path.

### 9.3 Network Noise Usually Dwarfs Tag Comparison

Comparing 32 bytes in-process takes very little time, whereas an HTTP round-trip includes:

- DNS, TLS handshakes, or connection reuse.
- HTTP/2 multiplexing, connection queues, and thread scheduling.
- CDN/gateway/load balancer hops, retries, and rate limiting.
- Redis latency, logging, instrumentation, and GC.
- Network jitter and background traffic.

Consequently, end-to-end tests struggle to isolate comparator behavior without matching code review and analysis. Prefer measuring in staging with controlled internal tracing before assessing remotely observable impact.

**Only run probes against systems you are authorized to test.** Use test data, test secrets, and test accounts; never flood production just to hunt tiny timing signals.

## 10. Layered Timing Testing Across Environments

A sensible workflow:

| Testing Tier | Goal | Tools / Hints | Limitations |
| --- | --- | --- | --- |
| Unit correctness | Valid/wrong tag, decode errors, wrong length | Java tests / `main` | Measures no timing leaks |
| Comparator timing | Wrong byte 0/15/31, fixed 32 bytes | `nanoTime` batches, JMH | Does not model full HTTP handler |
| Statistical leakage check | Do two input distributions differ? | Welch-style analysis | Does not prove exploitability |
| In-process integration | Key lookup + canonical + HMAC | Service tests in single JVM | Influenced by runtime |
| Gateway integration | HTTP/1.1, HTTP/2, proxy rewrites | Test env with real proxy | High network noise |
| Operational review | JIT, runtime version, rate limits, rotation, logging | Config and code review | Does not replace security tests |

### 10.1 Do Not Set Arbitrary PASS/FAIL Thresholds

A rule like this lacks foundation:

```text
if abs(medianFirst - medianLast) < 5ns:
    secure = true
```

A `5 ns` threshold does not automatically correlate with application security. Running identical algorithms on another CPU or a differently optimizing JVM yields different medians. Combine quantitative data with qualitative checks:

- Are there early returns by mismatched byte?
- Is a recommended library primitive used?
- Are tag length and format pinned?
- Are there separate branches driven by matched MAC prefixes?
- Do key lookup and canonicalization follow explicit policies?
- Are there leaks in status codes, bodies, or logs?

### 10.2 JMH and JDK Version Matters

When using JMH, consider:

- Fork independent JVMs; results from one warmed JVM may not generalize to others.
- Initialize expected/probe arrays with runtime data to defeat constant folding.
- Structure `@State` to avoid hot-path allocations.
- Feed results to JMH’s `Blackhole`.
- Record measurement mode, warm-up, sampling, and JVM flags.
- Run on the exact JDK/CPU line used in production.
- Never claim “constant time” from throughput or average-latency benchmarks alone.

JDKs or JITs can change API implementations across releases. Treat that as reason to **prefer maintained library primitives and re-test on the target runtime**—not to revert to hand-rolled XOR loops and guess at machine code.

## 11. Negative Testing and Positive Controls

A meaningful timing test needs a **positive control**—an implementation known to leak timing—to confirm the measurement rig is sensitive enough in the current environment.

In this lesson:

- **Positive control:** `earlyExitEquals`, intentionally returning immediately on mismatch.
- **Implementation under test:** `MessageDigest.isEqual` on fixed 32-byte tags.
- **Input classes:** First-byte wrong and last-byte wrong, equal length.
- **Correctness guard:** Both return `false` on mismatches and `true` on matching tags.

If the test rig fails to detect a clear gap on the positive control across repeated runs, **measurement sensitivity may be insufficient**; you cannot use that result to declare the target implementation safe.

Conversely, if the positive control clearly reveals the early-exit effect, you have stronger grounds to evaluate the target implementation—yet **still no absolute proof** that all leaks are absent.

### 11.1 Avoid Introducing Spurious Differences Yourself

Common measurement setup mistakes:

- Sample A is a 32-byte tag, sample B is a 31-byte tag.
- Sample A has a valid signature header, sample B has broken Base64.
- Sample A hits an active key cache, sample B hits an unknown key.
- Sample A has a valid timestamp, sample B has an expired timestamp.
- Sample A routes via gateway 1, sample B via gateway 2.
- Sample A returns 401, sample B returns 400 along different logic.
- Sample A carries a few-byte body, sample B carries a multi-MB JSON body.
- Sample A runs at cold JVM startup, sample B after JIT warm-up.

Such pairs differ on too many confounding variables, making it impossible to attribute differences to **MAC byte mismatch position**.

## 12. Connection to Replay Protection, Timestamps, and Key Rotation

Safe MAC comparison is **one link** and never replaces the rest of HMAC authentication.

### 12.1 Timestamp and Nonce

Even when `MessageDigest.isEqual` returns `true` for a request, a matching tag only means canonical bytes match the secret. If an attacker replays the exact request, the tag will match again.

The server must:

1. Verify **signed** timestamp and nonce.
2. Check timestamp within the server’s window, e.g., 300 seconds past and 60 seconds future.
3. Claim the nonce once in a shared replay store via atomic insert-if-absent.
4. Retain the nonce long enough to block replays throughout the valid timestamp window.
5. Fail closed if the store times out or the claim outcome is uncertain.

With `PAST=300` and `FUTURE=60`, the maximum span from earliest claim to expiration is `PAST + FUTURE = 360 seconds`; fixed TTLs need appropriate safety margins. For example, `420 seconds` holds only if operational assumptions and clock bounds are verified.

An in-JVM mock store fails across multiple instances. Redis `SET key value NX EX ttl` exemplifies atomic claiming on one primary, though durability and multi-region failover still require assessment.

### 12.2 Key Rotation

When rotating shared secrets:

- Clients send the exact key ID matching the secret used.
- Servers select secrets by policy for client, audience, and signing profile.
- Revoked/expired keys must be rejected.
- Never try multiple keys until an HMAC matches.
- Nonces must still be blocked across key rotation within the defined replay scope, rather than silently namespacing per key ID by default.

Using constant-time tag comparison **does not stop** an attacker with a compromised key from signing fresh requests. Key revocation, least privilege, TLS, anomaly detection, and secret hygiene are mandatory.

### 12.3 Authentication Is Not Authorization

A valid HMAC request might ask for:

```http
DELETE /v1/accounts/another-tenant/resource HTTP/1.1
X-Client-Id: billing-service
X-Signature: <valid-HMAC-for-signed-request>
```

If the secret is valid for that client, the MAC can pass. Yet the backend must verify whether the client is authorized to DELETE that tenant’s resource.

Constant-time comparison has no direct bearing on authorization decisions, nor does it guarantee **idempotency** when a client signs multiple new requests with fresh nonces for the same action.

## 13. Comprehensive Test Matrix

### 13.1 Byte-Comparison Tests

| Test Case | Input | Functional Expectation | Timing Purpose |
| --- | --- | --- | --- |
| Valid tag | Expected and supplied share 32 bytes | `true` | Logic control |
| Wrong first byte | Candidate wrong at index 0 | `false` | Timing group A |
| Wrong middle byte | Candidate wrong at index 15 | `false` | Intermediate timing group |
| Wrong last byte | Candidate wrong at index 31 | `false` | Timing group B |
| Single-bit flip | XOR one bit at each position | `false` | Equalize Hamming error count |
| Wrong length | 31 or 33 bytes | `false` | Separate format test |
| Empty string | Missing signature | Reject | Do not mix into timing A/B |
| Invalid Base64URL | Out-of-alphabet characters | Reject | Do not mix into timing A/B |
| Disallowed padding | Trailing `=` | Reject | Enforce profile format |
| Wrong case in tag | Altered Base64URL casing | Reject if tag bytes differ | Never normalize text arbitrarily |
| Same MAC, wrong encoding | Hex instead of Base64URL | Reject | Never guess encodings |
| Compare via `String.equals` | Compare two Base64URL strings | Do not use as MAC security primitive | Code review |
| Early-exit comparator | Wrong byte 0 vs. byte 31 | Both false, yet timing may diverge | Positive control |
| `MessageDigest.isEqual` | Wrong byte 0 vs. byte 31 | Both false | Should not exhibit position-based early exit |

### 13.2 HTTP Verifier Tests

| Scenario | Expected |
| --- | --- |
| Valid method, path/query, headers, body, and key | Valid MAC; proceed to anti-replay and permissions |
| Altered URI or HTTP method, old tag kept | Wrong MAC |
| Altered body amount, old tag kept | Wrong MAC |
| Duplicate signature headers differing in case | Reject |
| HTTP/2 converted to HTTP/1.1 by gateway | Same canonical semantics, or explicit rejection |
| Proxy reformats JSON after client signed raw body | MAC mismatch |
| Key ID does not belong to client | Reject per key policy |
| Key revoked during rotation | Reject |
| First/last-byte wrong tag with valid format | Same MAC error state; inspect timing independently |
| Signed timestamp too old | Time-gate reject |
| Signed timestamp too far in future | Time-gate reject |
| Already-claimed nonce | Replay reject |
| Concurrent nonce claim on two instances | At most one request claims successfully |
| Replay store timeout | Fail closed |
| Valid MAC, insufficient permissions | Authorization denies |
| Retry with same idempotency key and fresh nonce | No duplicate side effects |

## 14. Logging and Error Responses Can Create Other Side Channels

Even with a proper comparator, HTTP responses can leak details if code branches on matched signature prefixes:

```java
// Never branch responses on leading tag bytes.
if (expectedTag[0] == suppliedTag[0]) {
    return "almost correct";
}
return "incorrect";
```

This is clearly a security flaw, even when the final check uses `MessageDigest.isEqual`.

A subtler flaw is logging or tracing internally whenever “N bytes matched.” Such logging can alter response times and leak information via log volume or length.

**Operational recommendations:**

- Never log shared secrets, expected MACs, raw tag bytes, or “matching prefix length.”
- Never return hints about which bytes matched.
- Keep MACs and sensitive canonical requests out of uncontrolled tracing.
- Collapse invalid-signature failures into an appropriate authentication error class; keep necessary internal diagnostics without leaking secrets.
- Add rate limiting, authentication boundaries, TLS, and abuse monitoring; these are complementary defenses, **never replacements** for secure comparison.
- For nonexistent keys, policy may require preventing significant timing enumeration differences; exact mitigations depend on the system and threat model.

## 15. Checklist for Reviewing a Real Implementation

When reviewing Java/Spring/Servlet HMAC verifier code, follow this sequence:

1. **Signing contract:** verify MAC algorithm, version, tag length/encoding, canonical bytes, and signed fields.
2. **HTTP parsing:** at which trust boundary are method/path/headers/body captured? Are duplicate headers or proxy rewrites possible?
3. **Key lookup:** is the key uniquely selected by client ID + key ID + audience + profile? Are active/revoked states checked?
4. **Tag format:** decode Base64URL in one exact way, cap input length, and reject malformed strings.
5. **Expected MAC:** use `Mac.getInstance("HmacSHA256")`, `Mac.init(secretKey)`, and server-constructed canonical bytes.
6. **Compare:** pass 32-byte expected as first argument, confirm supplied is 32 bytes, and use `MessageDigest.isEqual`.
7. **No prefix branching:** avoid manual early exits, `String.equals`, or prefix logging.
8. **Timing experiment:** test first/middle/last byte mismatches with a positive control, warm-up, randomized order, and multiple JVM runs.
9. **Replay:** signed timestamp, signed nonce, shared atomic replay store, and fail-closed behavior.
10. **Authorization:** a key-bound identity does not imply resource permission; verify business privileges.
11. **Idempotency:** multiple fresh requests with different nonces may target the same operation; require transaction ID / idempotency storage.
12. **Deployment:** test HTTP/1.1, HTTP/2, proxies/gateways, key rotation, and target JDK/CPU runtimes.

**Review output** should explicitly state “which leak classes were tested, on which runtime version, with which data and environment,” rather than ticking a “constant time: yes” checkbox.

## 16. Practice Exercises

**Exercise 1 — Early-exit positive control:** Run `TimingComparisonLab` on JDK 17 and record medians for `early-first`, `early-middle`, and `early-last`. Repeat across several JVM processes and explain variations caused by JIT/noise.

**Exercise 2 — `MessageDigest.isEqual`:** Compare timings of `digest-first`, `digest-middle`, and `digest-last`. Why do close medians not prove absolute constant-time? If they diverge, what extra checks are needed?

**Exercise 3 — Test design:** Build a flawed experiment: group A uses 5-byte tags, group B uses 32-byte tags. Explain why the output fails to measure expected-MAC byte-position leakage. Fix the controlled variables.

**Exercise 4 — JMH:** Write a JMH benchmark with forks, warm-up, state, and blackholes for first/last candidates differing by one bit. Write a report covering JVM version, CPU, GC, iteration count, distribution, and conclusion limits.

**Exercise 5 — Base64URL:** Write a function validating full HMAC-SHA256 headers: strictly 43 unpadded Base64URL chars, decoding to 32 bytes, canonical re-encode, then comparing via `MessageDigest.isEqual`. Test invalid chars, padding, truncated tags, and wrong lengths.

**Exercise 6 — HTTP integration:** Send signed requests to a mock HMAC verifier in a test environment. Craft two signatures whose decoded bytes differ at index 0 and index 31 while keeping all other HTTP fields identical. Verify both yield MAC errors and design an authorized timing check.

**Exercise 7 — Replay:** Sign a valid request and send it twice inside the timestamp window. The second run still has a valid HMAC, yet the nonce store must reject. Why cannot timings of those two calls directly measure MAC-comparison safety?

**Exercise 8 — Key rotation:** Provision two active key IDs for a transition window plus one revoked key. Prove the verifier does not try every key to find a matching MAC; analyze key-lookup timing impacts.

**Exercise 9 — Gateway path:** Compare direct backend requests against HTTP/2 gateway requests with JSON bodies, URI rewrites, and signed headers. Why are timing differences between the two paths not necessarily caused by `MessageDigest.isEqual`?

## 17. Self-Check Questions

1. What information can an early-exit loop leak through execution timing?
2. Does “constant-time comparison” mean every HTTP request returns in the exact same number of nanoseconds?
3. Why must candidates all share a 32-byte length when testing for leaks by mismatched byte position?
4. Why decode a Base64URL signature before comparing MACs instead of calling `String.equals`?
5. What goal does `MessageDigest.isEqual` address, and what does it fail to guarantee for the whole system?
6. Which biases do JIT warm-up, order randomization, and batch measurement mitigate?
7. Why do equal group medians not prove there is no timing leak?
8. Which comparator serves as the “positive control” in this lesson, and why is it needed?
9. What signals can Welch’s t-test help uncover, and what are its inferential limits?
10. Why should you not compare response times of a valid HMAC vs. an invalid HMAC to measure constant-time comparison?
11. What risks arise if a key resolver tries multiple secrets sequentially?
12. If HMAC comparison is safe yet timestamp/nonce are unchecked, are replays blocked?
13. If a replay store fails over and loses nonces, can `MessageDigest.isEqual` preserve replay protection?
14. Why does a valid HMAC not prove a client is permitted to perform every business operation?
15. What must be re-tested when upgrading JVM versions, proxies/gateways, or signing profiles?

**Key takeaway:** *Timing tests* in HMAC comparison check whether **mismatched tag byte positions create systematic differences in processing duration**. In Java 17, prefer `MessageDigest.isEqual(expectedTag, suppliedTag)` on fixed-length tag bytes, avoiding early-exit loops and `String` comparisons of encoded signatures. Measure across first/middle/last byte mismatches with warm-up, randomized ordering, ample samples, and a positive control—recognizing that microbenchmarks and statistical tests offer evidence only under the tested configuration and **never prove absolute constant-time**. Beyond MAC comparison, servers must still verify signed timestamps, claim nonces atomically, enforce key policies, validate canonical HTTP requests across gateways, and enforce authorization and business idempotency.
