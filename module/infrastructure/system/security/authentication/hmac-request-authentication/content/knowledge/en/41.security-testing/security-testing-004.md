# Timing Tests: Testing for Timing Side-Channel Leaks in HMAC Authentication

## 1. Objectives and Scope

The **Timing test** lesson belongs to the **Security testing** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module designs HTTP request authentication using **HMAC with a shared secret** and a **canonical request** that may contain the method, URI, headers, and/or body per the signing contract. Learners must verify signatures, prevent replay with timestamps/nonces, manage key rotation, test gateways/proxies, and always separate **authentication** from **authorization**.

A system may return the exact same HTTP `401 Unauthorized` and identical JSON for every invalid HMAC signature, yet a sender can still observe response times. If processing time systematically depends on whether a key ID exists, whether the key is active, or which byte position in the MAC mismatches, a **timing side channel** can reveal information that the response body intentionally hides.

A **timing test** is a controlled experiment designed to detect unintended timing differences between test cases whose inputs have equivalent processing cost except for a sensitive attribute. It combines code-path inspection, MAC comparison microbenchmarks, networked HTTP probes, statistical analysis, and verification that no fail-open conditions exist.

After this lesson, learners will be able to:

1. Distinguish **constant-time MAC comparison** from **an end-to-end authentication path with near-equivalent response times**; never conflate the two.
2. Design test fixtures for `wrong-first-byte`, `wrong-last-byte`, `unknown-key`, `revoked-key`, `invalid-MAC`, and timestamp/nonce scenarios.
3. Write timing collection harnesses with warm-up, randomized ordering, identical request sizes, valid timestamps/nonces, and low-noise environments.
4. Use JMH for Java microbenchmarks, HTTP test tools for full-pipeline measurements, and analyze distributions/uncertainty rather than asserting on a single sample.
5. Identify side channels in key lookup, cache hits/misses, rotation/revocation states, body handling, replay stores, and gateways.
6. Apply safe MAC comparison practices, avoid connection-level authentication caching, enforce input limits, emit generic public errors, and separate authorization.
7. Integrate appropriate deterministic checks into CI while keeping deep statistical timing runs in stable environments to avoid flaky tests.

## 2. What Is a Timing Side Channel in an HMAC API?

Suppose two requests share the same method, URI, body size, and headers, differing in a single signature byte:

```text
Request A: MAC mismatches on the very first byte
Request B: MAC mismatches on the very last byte
```

If code compares `expectedMac` against `receivedMac` using a loop that **breaks on the first mismatched byte**, A can execute fewer operations than B. Repeated enough times in a favorable environment, this difference can become a signal revealing how much of the MAC matched. HMAC-SHA256 remains cryptographically strong, yet **how the HMAC result is checked** can leak information.

Another example:

```text
Key ID does not exist  → return 401 immediately
Key ID exists          → call Mac.doFinal(...), then return 401
```

Even with identical status codes and response bodies, response time can reveal **whether a key ID exists**. In multi-tenant systems, that can be sensitive information. An attacker may also observe cache hits/misses or key rotation/revocation states if branches exhibit characteristic latencies.

### 2.1. Distinguishing Timing Signal Sources

| Timing source | Example | Is it a leak? |
|---|---|---|
| MAC comparison | Stops at first wrong byte | Risk of leaking prefix match length |
| Credential lookup | Unknown key returns immediately, known key computes HMAC | Potential key-existence oracle |
| Cache/DB | Old key in cache, new key hits DB | Can signal key state/flow; requires evaluation |
| Freshness | Expired timestamp rejected before later steps | Not always sensitive; depends on what is revealed and threat model |
| Replay guard | Used nonce vs fresh nonce requiring a Redis write | Difference may be intentional, still analyze what leaks |
| Payload | 100 KiB body takes longer to hash than empty body | Size difference already known to client is usually not a secret |
| Authorization | Valid HMAC request with different scopes | Can leak resource existence if response/latency is poorly designed |
| Network/proxy | Cache, TLS handshake, DNS, connection pool, retries | Usually noise to control before attributing |
| Resource contention | GC, thread pool, event loop, loaded Redis | Can mask or amplify a side channel |

**Define clearly what is secret.** A body size sent by the client itself is not secret from that client. By contrast, whether a key ID is issued to another tenant, is revoked, or how many bytes of the expected HMAC matched may be information the system intends to conceal.

### 2.2. Three Distinct Measurement Levels

- **Cryptographic level:** time to compare two already-computed MACs of equal length. Excludes HTTP/Redis noise to isolate prefix-comparison bugs.
- **Verifier/service level:** time from credential/canonical processing start to authentication outcome. Includes lookup, body hashing, MAC, timestamp, and replay store along the real flow.
- **Black-box HTTP level:** time from client request dispatch to response receipt across TCP/TLS, gateway, backend, and network. This is what a remote sender can observe, though it carries the most noise.

Never use results at one level to declare the other levels safe. **A stable JMH result on `MessageDigest.isEqual` does not prove key lookup or the gateway lacks a timing oracle.**

## 3. Formulating Test Hypotheses Before Measuring

A useful timing test begins with a falsifiable hypothesis, not a random HTTP loop.

| ID | Hypothesis | Two groups to compare | Impact if difference exists |
|---|---|---|---|
| H1 | MAC comparison does not significantly depend on wrong-byte position under test conditions | MAC wrong at byte 0 vs last byte, both 32 bytes | Leaks MAC prefix information |
| H2 | No easily observable key-existence oracle | Unknown key vs known active key + wrong MAC | Enables key ID enumeration |
| H3 | Responses do not leak revocation status via unintended timing | Revoked key vs unknown/active-invalid key | Reveals key lifecycle state |
| H4 | Invalid Base64 cost is bounded by policy without DoS | Syntactically valid string vs malformed/oversized | Parser can be abused or act as an oracle |
| H5 | Timestamp/nonce failures do not attach unauthenticated client identity | Expired timestamp/replay vs invalid MAC | Leaks verifier/state info or assigns wrong identity |
| H6 | Gateway does not negate timing mitigations or turn 5xx into 401 | Direct backend test vs via gateway | Mapping bugs or proxy noise |
| H7 | Latency under high load meets SLO without bypassing HMAC checks | Varying throughput and concurrency | Fail-open, timeouts, queue saturation |

**H1–H3** test for sensitive signal leaks. **H4/H7** also test resistance to resource exhaustion; you should not force every input (including arbitrarily long strings) to consume identical CPU. Missing headers, oversized inputs, or malformed HTTP framing can be rejected early per input-limit policy, provided no unnecessary secret information is leaked.

### 3.1. Defining Practical Acceptance Criteria

You cannot prove from a few thousand measurements that a Java program is "strictly constant-time" across all CPUs, JIT states, GCs, VMs, and networks. Therefore, define **two types of criteria**:

1. **Structural invariants:** never use `Arrays.equals` or early-exit loops for MAC comparison; never return secrets/expected MACs; never skip verification on cache miss; claim nonces only after a valid MAC; fail closed on dependency errors.
2. **Empirical evidence:** in a controlled environment, compare distributions of appropriate groups, recording deltas and confidence intervals; if a stable, exploitable difference under the threat model appears, investigate.

Any project-defined difference threshold must be justified by **noise floor, attacker measurement capability, allowed query budget, rate limiting, and sensitivity**. No single nanosecond/millisecond number fits every HMAC API.

## 4. Preparing Proper Fixtures for HMAC Timing Tests

Signing contract used for the examples:

```text
HMAC-V1
<METHOD>
<RAW_PATH>
<RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
<HEX_SHA256_BODY>
```

- Lines joined with LF, no trailing LF.
- Method and raw URI use the byte representation agreed between signer and verifier; gateway rewrites must be evaluated separately.
- Body hash is computed over actual bytes at the verification point; never parse and re-serialize JSON.
- `TIMESTAMP_SECONDS`, `NONCE`, and `KEY_ID` are signed with the request.
- Example signature is `Base64URL_noPadding(HMAC_SHA256(secret, UTF8(canonical)))`; raw MAC is 32 bytes.

This is an **illustrative contract**, not an out-of-the-box Spring Security HMAC format.

### 4.1. Controlled Input Pairs

For H1, use **the same 32-byte `expectedMac`** and construct two 32-byte `receivedMac` values:

```text
expected   = [32 bytes from HMAC-SHA256 of request fixture]
wrongFirst = copy(expected); wrongFirst[0]  ^= 0x01
wrongLast  = copy(expected); wrongLast[31] ^= 0x01

Compare:
  Compare(expected, wrongFirst) == false
  Compare(expected, wrongLast)  == false
```

Thus, the two groups differ only in the **mismatched byte index**. Never supply a malformed signature string for group A and a valid Base64URL string for group B, because parser time will confound the comparison.

For H2, construct two groups with:

- Identical method, raw path/query, body bytes, header sizes, valid timestamp, and fresh nonce.
- Group A has a **key ID absent from the registry**.
- Group B has an **existing, active key ID**, but a mismatched signature.
- Both return a uniform public `401`.
- All tests run in an **authorized test environment**, using synthetic key IDs/secrets, never production traffic.

You cannot make every property identical between unknown and known groups because the lookup itself differs; that branch is precisely what is being tested. Still, hold all other factors constant as far as possible.

### 4.2. Fixture Matrix

| Fixture | Key/state | Signature | Timestamp/nonce | Logical expectation |
|---|---|---|---|---|
| `known_wrong_first` | ACTIVE key | Full 32-byte MAC, wrong first byte | Valid, fresh nonce | 401 `invalid_mac` |
| `known_wrong_last` | Same ACTIVE key | Full 32-byte MAC, wrong last byte | Valid, fresh nonce | 401 `invalid_mac` |
| `unknown_key` | Non-existent key ID | Valid-length Base64URL | Valid, fresh nonce | 401 internal `unknown_key` |
| `revoked_key` | REVOKED credential | Valid signature under old secret (if fixture has access) | Valid, fresh nonce | 401 `credential_revoked` |
| `expired_timestamp` | ACTIVE key | Valid MAC over old timestamp | Outside window, fresh nonce | 401 `timestamp_window` |
| `replayed_nonce` | ACTIVE key | Valid MAC | Already claimed nonce | 401 `nonce_replay` |
| `invalid_base64` | ACTIVE key | Unparseable signature | Valid | 401 per malformed credential policy |
| `oversized_signature` | ACTIVE key | Longer than header/scheme limit | Valid | 400/401/431 per documented rejection point |
| `valid_positive` | ACTIVE key | Valid MAC | Valid, fresh nonce | Authentication passes, authorization evaluated |
| `nonce_store_timeout` | ACTIVE key | Valid MAC | Redis claim outcome unknown | 503/5xx, **fail-closed** |

**Do not compare the latency of `valid_positive` and `invalid_mac` and demand identical timings.** A valid MAC case may need to claim a nonce, run authorization, and execute the handler; those are meaningfully different operations. Positive fixtures prove the verifier does not blindly reject everything, whereas timing comparisons must target the right boundary.

### 4.3. Avoiding False Positives from Replay

If you sign one request with nonce N, send it once successfully, and then send it a second time, the second request may be rejected for **replay**. That proves neither MAC checking nor any other side channel.

- In MAC microbenchmarks, **do not use** Redis or a nonce store.
- In HTTP tests for the two wrong-MAC groups, generate a fresh timestamp/nonce, **re-sign the request over the exact fields**, and flip one signature byte before the first send. Never claim a nonce on a wrong-MAC request.
- In dedicated replay tests, send a valid request once to claim the nonce, then replay that proof expecting 401; do not treat replay-attempt timings as `invalid_mac` evidence.
- For unknown/revoked key tests, normalize the request and ensure timestamps or body digests do not accidentally drift.
- In concurrency tests, use separate fixtures from timing probes so cross-node nonce contention does not pollute timing distributions.

## 5. Understanding Early-Exit MAC Comparison Bugs

The following code is an **antipattern**, shown only to illustrate the class of bug to detect:

```java
// DO NOT USE IN PRODUCTION: returns false immediately on first mismatched byte.
static boolean insecureCompare(byte[] expected, byte[] actual) {
    if (expected.length != actual.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != actual[i]) {
            return false;
        }
    }
    return true;
}
```

For a 32-byte HMAC-SHA256 tag, this comparison executes different numbers of operations when byte 0 differs versus byte 31. The delta can be tiny on a modern JVM and not always observable over the Internet, but an implementation **should never introduce prefix-dependent differences** in the first place.

### 5.1. Using an Appropriate MAC Comparison Primitive

In Java, `MessageDigest.isEqual(byte[], byte[])` is the primitive for comparing digest/MAC results instead of early-exit loops or `String.equals`. With HMAC-SHA256 data, the application must also verify:

- The expected MAC is actually **32 bytes**, computed via `Mac.getInstance("HmacSHA256")` with a properly managed secret.
- The client-supplied signature has **bounded syntax and length**, preventing multi-MiB inputs from hitting the Base64 decoder.
- After decoding, the MAC must be 32 bytes. Byte-first/byte-last timing measurements must use **equal lengths**.
- Never use Base64 string comparison as the cryptographic check; never print expected MACs to logs.
- JDK/VM variations do not guarantee that parsing, lookup, verification, and HTTP response take fixed time solely by calling `MessageDigest.isEqual`.

### 5.2. Bounded Java Pattern for Signature Handling

The Java 17+ snippet below illustrates **normalizing the signature to a fixed-size byte array** before comparing against the expected HMAC. The goal is to eliminate early-exit loops and reduce divergence in the byte-comparison branch; **it does not prove the whole function is constant-time**, since Base64 parsing and length checks may depend on the input.

```java
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;

final class HmacSignatureComparator {
    private static final int HMAC_SHA256_BYTES = 32;
    private static final int MAX_ENCODED_CHARS = 48;

    private HmacSignatureComparator() {}

    static boolean matches(byte[] expectedMac, String encodedSignature) {
        Objects.requireNonNull(expectedMac, "expectedMac");
        if (expectedMac.length != HMAC_SHA256_BYTES) {
            throw new IllegalArgumentException("Expected MAC must be SHA-256 length");
        }

        byte[] candidate = new byte[HMAC_SHA256_BYTES];
        boolean validSyntaxAndLength = false;

        // Bound length before decoding to prevent CPU/RAM abuse.
        if (encodedSignature != null
                && encodedSignature.length() <= MAX_ENCODED_CHARS) {
            try {
                byte[] decoded = Base64.getUrlDecoder()
                        .decode(encodedSignature);
                if (decoded.length == HMAC_SHA256_BYTES) {
                    System.arraycopy(decoded, 0,
                            candidate, 0, HMAC_SHA256_BYTES);
                    validSyntaxAndLength = true;
                }
            } catch (IllegalArgumentException ignored) {
                // Malformed client input: caller returns generic public error.
            }
        }

        // Both compared arrays are always 32-byte MACs. No early-exit loop.
        boolean macEqual = MessageDigest.isEqual(expectedMac, candidate);

        // Use bitwise & on booleans so both operands are always evaluated.
        return validSyntaxAndLength & macEqual;
    }
}
```

`MAX_ENCODED_CHARS=48` is an illustrative limit suitable for receiving a typical Base64URL-encoded HMAC-SHA256; **production** must specify exact padding/no-padding rules, allowed characters, and canonical signature encoding per contract. `Base64.getUrlDecoder()` may accept representations the API does not intend; add canonical encoding validation where needed. Do not assume a 43-character length alone proves a signature valid.

**Important:** this function only changes how signatures are compared. To mitigate key-existence oracles, the verifier must also address lookup/secret processing and error semantics in the next section. Avoid adding a fixed `Thread.sleep(...)` delay to every 401 as a "constant-time fix"; delays consume resources and typically still leave distributional differences from network/scheduler/cache behavior.

## 6. Key-Existence Timing Oracle: The Lookup Path Matters

A verifier might have this flow:

```text
keyId not in DB → return 401
keyId in DB     → compute HMAC, compare MAC, check freshness → 401 if invalid
```

Here, the MAC comparison itself may be flawless while overall response time still leaks a signal tied to **credential existence**. Key IDs are not always secret, yet in sensitive partner/tenant systems, probing whether a key exists can aid enumeration and reconnaissance.

### 6.1. Illustrative Mitigation Design

One model works as follows:

```mermaid
flowchart TD
    A["Request with keyId and signature"] --> B["Validate size/syntax, extract canonical bytes"]
    B --> C["Lookup credential in registry"]
    C --> D{"Matching active credential?"}
    D -- "Yes" --> E["Use managed key secret"]
    D -- "No" --> F["Use dedicated dummy key"]
    E --> G["Compute HMAC-SHA256 over same canonical bytes"]
    F --> G
    G --> H["Compare MAC with safe primitive"]
    H --> I{"Valid credential and matching MAC?"}
    I -- "No" --> J["401 + generic public body/challenge"]
    I -- "Yes" --> K["Check timestamp and atomic nonce claim"]
    K -- "Fail freshness" --> J
    K -- "Dependency error" --> L["503/5xx fail-closed"]
    K -- "Pass" --> M["Authenticated principal, proceed to authorization"]
```

A **dummy key** is a fake secret, securely generated, kept internal, and matching the type/length of real keys. When key lookup fails, the verifier still computes an HMAC and runs the MAC comparison path before rejecting rather than returning early. This **reduces one source of divergence** without guaranteeing equal end-to-end latency: DB hits/misses, caching, key state, logging events, and network latency can still differ.

If a key ID is revoked, policy may no longer supply the real secret for verification. The system must reject even if a MAC computed with the old secret would match; it may run a controlled dummy-verification path to reduce divergence, but must never allow the dummy-key path to satisfy `authenticated=true`. All public status codes, correlation IDs, and telemetry must follow the security contract.

### 6.2. Common Mistakes Alongside Dummy Keys

| Mistake | Consequence |
|---|---|
| Allowing a MAC computed with the dummy key to create a principal | An unknown key could "authenticate" under a flawed design |
| Using a public hardcoded dummy secret string in production | Defeats protection and introduces configuration risk |
| Treating a DB timeout as "key not found" | Infrastructure outages turn into 401s and mask incidents |
| Caching unknown keys vastly differently from known keys | Timing oracle persists despite dummy MAC computation |
| Returning `"key not found"` for unknown, `"invalid signature"` for known | Direct body leak, no timing attack even needed |
| Writing raw key ID/signature to responses or public logs | Leaks sensitive metadata and signing material |
| Adding artificial timeouts/delays to "equalize" all cases | Does not fix root cause; can create a DoS vector |

### 6.3. Separating System Failures from Authentication Failures

If the credential registry fails to respond, the verifier **does not know** whether the key is active or revoked. That is a **dependency failure**: it should fail closed and return HTTP 503/5xx per contract while emitting telemetry. Do not collapse every error into 401 just to make responses uniform, because clients will retry for the wrong reason and operations will lose outage signals.

Likewise, a Redis nonce-store timeout does not mean "nonce unused" or "nonce replayed." A nonce claim command may have been committed while its reply was lost. The system must never let a request through when freshness has not been verified.

## 7. Microbenchmarking MAC Comparison with JMH

To evaluate **byte-position-dependent bugs** at the function level, do not place `System.nanoTime()` around a tiny expression and treat individual readings as nanosecond-accurate. JIT compilation, dead-code elimination, branch prediction, CPU frequency scaling, GC, and clock-call overhead can dominate the measurement.

Java Microbenchmark Harness (**JMH**) is built for JVM microbenchmarks with warm-up, iterations, and forks. Below is a **sample benchmark**; running it requires JMH dependencies and its annotation processor.

```java
import java.util.Arrays;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.infra.Blackhole;

import java.security.MessageDigest;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class HmacCompareBenchmark {

    @Param({"FIRST", "LAST", "EQUAL"})
    public String variant;

    private byte[] expected;
    private byte[] candidate;

    @Setup(Level.Trial)
    public void prepare() {
        expected = new byte[32];
        for (int i = 0; i < expected.length; i++) {
            expected[i] = (byte) (i * 17 + 3);
        }
        candidate = Arrays.copyOf(expected, expected.length);

        if ("FIRST".equals(variant)) {
            candidate[0] ^= 1;
        } else if ("LAST".equals(variant)) {
            candidate[31] ^= 1;
        }
    }

    @Benchmark
    public void compareMac(Blackhole blackhole) {
        blackhole.consume(MessageDigest.isEqual(expected, candidate));
    }
}
```

**How to interpret results:**

- `FIRST` and `LAST` must both return `false`; `EQUAL` returns `true`, though `EQUAL` is not necessarily a cost-matched comparison for the full authentication path.
- Compare average time between `FIRST` and `LAST` at the same 32-byte length; also examine confidence intervals and iteration/fork counts.
- Run on the JDK/CPU configurations used in production; a JIT microbenchmark can behave differently from native-image or another JDK release.
- If `FIRST` and `LAST` show a consistent gap, investigate the implementation and its threat-model impact. If no gap is observed, **do not** claim a "proof of constant-time."
- Do not run a microbenchmark as a unit test asserting `latency < 100 ns` on arbitrary CI runners; it will be flaky and will not reflect network behavior.

You can run an early-exit implementation as a positive control **in an isolated test environment only** to confirm the measurement harness actually detects the expected skew. Never deploy that control code to production.

## 8. Black-Box Timing Measurement over HTTP

A remote attacker typically observes only the duration from sending a request to receiving the response. HTTP tests simulate that view, while accounting for noise from TCP/TLS, proxies, scheduling, GC, and credential/Redis lookups.

### 8.1. Measurement Architecture

```mermaid
sequenceDiagram
    participant T as Test client
    participant G as Gateway
    participant V as HMAC verifier
    participant D as Credential registry
    participant R as Nonce store
    T->>G: HMAC request group A or B
    G->>V: Forward per signing contract
    V->>D: Lookup key
    D-->>V: Key / not found
    V->>V: Canonical + HMAC + compare
    opt Valid MAC and credential
        V->>R: Atomic claim nonce
        R-->>V: Accepted / replay / error
    end
    V-->>G: 401 / success / 5xx
    G-->>T: HTTP response
    Note over T: Record timing, status, headers, body
```

Groups A and B must be **interleaved or block-randomized** rather than sending all of group A followed by all of group B, because CPU warm-up, autoscaling, GC, DNS, throttling, and background load drift over time.

### 8.2. Sample Probe Using Java HttpClient

The snippet below illustrates a **standalone harness** using `HttpClient` with connection reuse. `FixtureFactory` is a test component you implement to generate valid HMAC requests per call; `WRONG_FIRST` and `WRONG_LAST` must carry **exact 32-byte MACs**, differing only in the flipped byte index while keeping all other fields equivalent.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

enum TimingVariant { WRONG_FIRST, WRONG_LAST }

interface FixtureFactory {
    // Generate fresh nonce/timestamp, sign with TEST key, and flip one MAC byte.
    // Body/header lengths must match between the two variants.
    HttpRequest invalidMacRequest(TimingVariant variant);
}

final class HmacHttpTimingProbe {

    static Map<TimingVariant, List<Long>> measure(
            HttpClient client,
            FixtureFactory fixtures,
            int warmupRounds,
            int measuredRounds) throws Exception {

        Map<TimingVariant, List<Long>> durations =
                new EnumMap<>(TimingVariant.class);
        for (TimingVariant variant : TimingVariant.values()) {
            durations.put(variant, new ArrayList<>());
        }

        Random orderRandom = new Random(12345L);

        for (int round = 0; round < warmupRounds + measuredRounds; round++) {
            List<TimingVariant> order = new ArrayList<>(
                    List.of(TimingVariant.WRONG_FIRST,
                            TimingVariant.WRONG_LAST));
            Collections.shuffle(order, orderRandom);

            for (TimingVariant variant : order) {
                HttpRequest request = fixtures.invalidMacRequest(variant);
                long start = System.nanoTime();
                HttpResponse<Void> response = client.send(
                        request, HttpResponse.BodyHandlers.discarding());
                long elapsed = System.nanoTime() - start;

                if (response.statusCode() != 401) {
                    throw new AssertionError(
                            "Expected 401, got " + response.statusCode());
                }

                if (round >= warmupRounds) {
                    durations.get(variant).add(elapsed);
                }
            }
        }

        return durations;
    }

    static HttpClient httpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }
}
```

**Harness characteristics and limitations:**

- The sample assumes a server is running at the test URL supplied by `FixtureFactory` and both variants return **401**. It will not run out of the box without implementing the fixture; never use production secrets.
- `HttpClient.Version.HTTP_2` is a **protocol preference**, not a guarantee the server negotiates HTTP/2. Record the actual negotiated protocol during benchmarking; test HTTP/1.1 separately when needed.
- `BodyHandlers.discarding()` reads and discards the response body so the connection can be reused; measured time generally includes response-body transfer. Keep error JSON shape and size identical across groups.
- `invalidMacRequest` must avoid re-signing in a way that alters length or request composition between groups. A buggy fixture can introduce differences via Base64 parsing rather than byte position.
- `Random(12345L)` makes **measurement ordering** reproducible; it is not an RNG for cryptographic nonces. Test nonces must still be unique per policy and never reused within the window.
- Measure **signature/request construction time** separately if investigating client-side cost, but **exclude** signer time from `elapsed` when measuring the server; here the request is built **before** `start`.
- Never draw conclusions from a single `elapsed` sample: analyze **distributions** across hundreds or thousands of samples (per noise level and test budget), repeat across multiple runs, and rate-limit traffic so you do not inadvertently DoS the system under test.
- Networked tests require authorization and strict scope control. Never scan third-party key IDs or send measurement traffic outside approved environments.

### 8.3. Asserting the HTTP Contract Independently of Timing

Every request in both wrong-MAC groups must satisfy:

```text
HTTP status = 401
WWW-Authenticate = HMAC challenge applicable to the route
Content-Type = application/problem+json (if the API uses Problem Details)
code = AUTHENTICATION_FAILED
body contains no expected MAC, shared secret, key state, or stack trace
business handler does not execute
nonce of the wrong-MAC request is not claimed
```

This is a **functional/security contract** that can be verified deterministically in CI. Timing distributions are a separate check and do not replace this contract.

## 9. Statistical Analysis: Avoid Concluding from a Single Mean

HTTP latencies typically have **skewed distributions, long tails, and outliers**. Most samples cluster tightly, with occasional spikes from GC, thread scheduling, network retransmissions, or queue contention.

### 9.1. Basic Statistics to Report

For each fixture group, record:

- Sample count after warm-up, time window, JDK/OS/CPU, HTTP version, client location, and gateway release.
- Median (P50), P90/P95/P99, mean, and dispersion; percentiles require sufficient sample counts.
- Median difference between the two groups and drift across time blocks.
- Confidence interval (e.g., bootstrap) for a pre-selected **effect size**.
- Rate of expected 401 responses, timeout counts, retries triggered, and dropped samples with reasons.
- Where available, server-side durations for credential lookup, MAC comparison, and nonce operations over the same window to aid attribution.

Example **hypothetical** results table:

| Group | Samples | Median | P95 | Initial interpretation |
|---|---:|---:|---:|---|
| MAC wrong first byte | 2,000 | 3.8 ms | 7.2 ms | Baseline |
| MAC wrong last byte | 2,000 | 3.9 ms | 7.4 ms | 0.1 ms delta; inconclusive |
| Unknown key | 2,000 | 2.2 ms | 5.1 ms | Large gap vs known-invalid; inspect lookup |
| Known key, wrong MAC | 2,000 | 3.8 ms | 7.2 ms | May require examining dummy MAC/cache |

These numbers are **purely illustrative**, not real benchmark data or acceptance standards. A 0.1 ms delta could be noise or a real signal; a 1.6 ms gap could stem from an early return, caching, or environmental differences between groups. Repeat controlled measurements and inspect the code path before concluding.

### 9.2. Statistical Significance Differs from Security Significance

A statistical test can produce a small p-value with a huge sample size even when the timing gap is tiny and unexploitable over a real network. Conversely, a high p-value with too few samples does not prove two branches are equivalent.

Therefore:

1. Define upfront the **effect to measure**: e.g., median difference or shift across wrong-byte index.
2. Estimate **confidence intervals** and noise; repeat in randomized blocks to reduce drift.
3. If the project sets an equivalence margin, justify it from the threat model and sensitivity—never pick it after seeing the data.
4. For suspicious findings, corroborate with a profiler, code review, and lower-level measurements.
5. Avoid "tuning" tests by trimming outliers until two groups look alike; any outlier policy must be pre-registered and transparent.

A sound conclusion looks like:

> In test environment A, no operationally meaningful difference was observed between the two wrong-MAC byte positions at the stated sample size and noise floor. This result **does not prove** the system is constant-time under all conditions.

If a significant difference appears, document the hypothesis, held-constant variables, results, confidence level, and next steps rather than declaring an exploit exists.

## 10. Isolating Sources of Noise

### 10.1. JIT, GC, and CPU

The JVM compiles and optimizes hot code, GC can pause execution, and CPUs scale frequency under load/thermal conditions. Therefore:

- Warm up the measured code paths thoroughly before sampling.
- Measure across multiple processes/forks or independent runs when needed.
- Avoid running benchmarks alongside fluctuating workloads if comparing very small deltas.
- Record GC events, CPU saturation, and background load.
- Avoid running benchmarks under heavy debuggers/tracing that distort timing.

### 10.2. Network/TLS, Keep-Alive, and HTTP/2

New connections pay TCP/TLS, DNS, and handshake overhead; established connections do not. In HTTP/2, multiple streams on one connection interact through flow control and queueing. Ensure:

- Connections are warmed for all groups when measuring the verifier; or test cold-connection scenarios separately on purpose.
- HTTP version and TLS settings match across groups.
- Group A does not systematically reuse warm connections while Group B opens new ones.
- Monitor timeouts, automatic retries, redirects, and connection resets; these can change method/URI or latency.
- Track pool pending-acquire and upstream latency when testing through a gateway.

**Never cache "authentication pass" per TCP/TLS connection.** A keep-alive or HTTP/2 connection carrying multiple requests must run HMAC verification independently on every request; timing optimizations must never skip nonce or key-state checks on subsequent requests.

### 10.3. Body Size and Canonicalization

If request A has a 1 KiB body and B has a 1 MiB body, differing HMAC-SHA256/body-digest costs are normal. For timing test pairs, keep **body bytes and raw method/URI/query identical** (except for the tested variable), along with `Content-Encoding` and proxy transforms.

A proxy altering path percent-encoding, query order, `Content-Encoding`, or body bytes will make the MAC fail due to **canonical mismatch**, not a timing oracle. Before measuring, verify a positive control through the exact gateway/proxy to confirm signer and verifier agree on the canonical contract.

## 11. Timestamp, Nonce, and Cache: Layered Measurements

### 11.1. Expired Timestamp

A verifier may check the timestamp before computing the HMAC to shed load on stale requests. Because the timestamp is **client-supplied**, responding quickly to a bad timestamp does not necessarily leak a secret. However, if timestamp validation behaves differently depending on whether a key exists, timing can still reveal key state.

Tests should specify:

```text
Fixture A: known key, valid MAC, valid timestamp, fresh nonce
Fixture B: known key, valid MAC over expired timestamp, fresh nonce
Fixture C: unknown key, expired timestamp, syntactically equivalent signature
```

Compare only when backed by a clear security hypothesis. Do not demand A and B take equal time since A will claim a nonce and may run authorization; instead check whether failure branches leak **attributes that should remain hidden**.

### 11.2. Nonce Replay

A request with a **valid MAC** whose nonce was already used must be rejected per policy. Redis `SET key 1 NX EX ttl` succeeding differs from failing; latency may differ. This can expose a signal about replay state, so evaluate it against the threat model and throttle query abuse.

More importantly:

1. Never claim a nonce before the MAC is verified, preventing attackers from "burning" legitimate clients' nonces.
2. Never use local-only stores when multi-instance cluster-wide anti-replay is required.
3. Never fail open when Redis times out or claim outcome is unknown.
4. Never put raw nonces into metric labels; emit only bounded reason codes.
5. In timing analysis, never confuse a replay 401 with an invalid-MAC 401; inspect internal reasons via test fixtures.

### 11.3. Credential Cache and Key Rotation

New keys often miss cache; older keys may be cached; revoked keys may be evicted. Different states incur different latencies, impacting H2/H3.

| Scenario | Risk of confusion | Appropriate test |
|---|---|---|
| Active key always cache-hits | Faster than unknown key | Test lookup path with warm/cold controls |
| Unknown key is negative-cached | Timing differs from known key | Test with/without negative cache; prevent cache DoS |
| Revoked key evicted immediately from cache | Latency differs from active key | Measure H3 and verify uniform public 401 |
| New key during rotation has cold cache | Client observes latency spike | Distinguish performance regression from oracle |
| Stale cache reports ACTIVE after revoke | Real authentication bypass | Functional revocation/freshness test takes higher priority than timing |

If a revoked key is still **accepted** due to a stale cache, that is a far more severe security-correctness bug than a latency delta. Optimize timing only after tests prove the verifier enforces sufficiently fresh credential state per policy.

## 12. Integrating Spring Security and Java Web Stacks

### 12.1. Servlet/Spring MVC

In the Servlet stack, `AuthenticationFilter` or a custom HMAC filter can look up the key, compute canonical bytes/MAC, check the nonce, and populate `Authentication`. `AuthenticationEntryPoint` returns the public 401. `AccessDeniedHandler` handles 403 when an authenticated client lacks permission.

Checkpoints for timing tests:

- Does the custom filter have an early-return branch when the key does not exist?
- Does a credential cache miss run blocking I/O on the request thread?
- Does 401 exception mapping differ between `unknown_key` and `invalid_mac`?
- Is `SecurityContextHolder` created and cleared **per request**, especially under async processing?
- Does failed authentication ever invoke the business controller? If so, that is a critical bug even if timings look equal.

Do not rely on `@RestControllerAdvice` to catch all exceptions inside security filters: filters typically run before controllers. Realistic tests must traverse the real `SecurityFilterChain`, custom filter, and entry point.

### 12.2. Spring WebFlux

In WebFlux, blocking I/O on the Netty event loop makes latency depend on concurrent requests and produces noisy, hard-to-analyze signals. If the credential/nonce store uses a blocking client, switch to a reactive driver or offload to a bounded scheduler. Never call `block()` or manual `subscribe()` in the filter.

For signed bodies, stream reading, bounded `DataBufferUtils.join`, digesting, and request decoration affect latency and memory. WebFlux timing tests should verify:

- Is the full body read before MAC verification; how are body-size limits enforced?
- Are `DataBuffer` leaks or backpressure failures avoided under concurrent requests?
- On error and cancel paths, are buffers released and double-writes avoided?
- Do requests sharing an HTTP/2 connection leak principals, nonces, or Reactor Context?
- Does an `onErrorResume` collapse a Redis timeout into `BadCredentialsException` to return a misleading 401?

### 12.3. Placing Instrumentation in the Right Spots

Measure two primary durations:

```text
http_response_duration
  = from ingress receiving request until response completes

hmac_verify_duration
  = from verifier starting request processing until HMAC/freshness decision
```

Additional detailed timings:

- `credential_lookup_duration` tagged with **bounded labels** (`hit/miss/error`) and hop.
- `canonicalize_body_duration` grouped by **size buckets** rather than raw body values.
- `mac_compute_duration` and `mac_compare_duration` in authorized environments.
- `nonce_claim_duration` and `nonce_claim_result` (`new/replay/error`).
- `gateway_pool_acquire_duration` / `backend_latency` to avoid misattributing upstream delays.

Never use raw key IDs, nonces, signatures, URIs with dynamic IDs, or request IDs as Prometheus labels. Investigation details belong in RBAC-protected structured security logs with retention policies, not unbounded-cardinality time series.

## 13. Gateways, Proxies, and End-to-End Timing Tests

A client request may traverse:

```mermaid
flowchart LR
    A["HTTP client"] --> B["CDN/WAF"]
    B --> C["Gateway HMAC verifier"]
    C --> D["Gateway re-signs"]
    D --> E["Backend HMAC verifier"]
    C --> F["Credential registry/Redis"]
    E --> G["Authorization/handler"]
```

Identify precisely **which point** is under measurement:

- **Ingress gateway:** Internet client's HMAC. Unknown key / invalid MAC can create a timing oracle here.
- **Gateway → backend:** gateway uses internal key/nonce/audience; backend rejections may reflect bad gateway keys unrelated to client keys.
- **Proxy transformation:** rewritten method/raw URI/query/body can make the verifier fail on signature mismatch, confounding timing tests.
- **Gateway error mapping:** internal 401s must not forward raw `WWW-Authenticate` realms meant for the gateway; public errors must follow contract.
- **Upstream connection pool:** acquire waits/timeouts add latency unrelated to HMAC.
- **Backend authorization:** 403 after valid HMAC has different semantics from 401; do not force equal timing.

### 13.1. Per-Hop Comparison

| Test case | Where to measure? | Expectation |
|---|---|---|
| Client MAC wrong first/last byte | Public ingress and verifier-level timing | Same public 401 contract; evaluate timing delta |
| Unknown key vs known-invalid | Public ingress | No key-existence leak in messages; inspect suspicious timing |
| Body hash changes after proxy | Backend verifier or gateway re-sign point | MAC fails at right hop; do not confuse with key timing |
| Gateway key revoked | Internal backend, after public mapping | Backend rejects; client receives 5xx per public policy for integration errors |
| Redis outage | Gateway/auth dependency | Fail-closed, 503/5xx, not collapsed into 401 |
| Client retries same nonce | Replay guard at right hop | Replay rejected; metrics do not attribute to wrong client |
| Key revoked while keep-alive stays open | Ingress verifier | New requests rejected; do not cache auth per connection |

### 13.2. Proxy Control Checklist

1. Document which **raw method/URI and body bytes** the client signs.
2. Test a positive request through the gateway to confirm both sides agree on canonicalization.
3. Use a single route/HTTP method across timing groups; never let one group hit 404/405 before the verifier.
4. Enable safe correlation metadata (request ID, hop, route template, bounded reason) while keeping secrets/expected MACs out of logs.
5. Ensure the gateway does not auto-retry one group more than the other; if retries exist, track outbound attempt counts.
6. Keep HTTP version, TLS settings, and connection reuse uniform across groups.
7. Compare server-side timings with client-observed timings to separate network/proxy effects from the verifier.

## 14. Timing-Leak Mitigations and Their Limits

| Mitigation | What it addresses | Limitation |
|---|---|---|
| Use `MessageDigest.isEqual` on equal-length MACs | Eliminates custom early-exit MAC comparison loops | Does not make Base64 parsing/lookup/HTTP constant-time |
| Signature length/format limits | Prevents parser DoS, enforces contract inputs | Malformed inputs may fail fast; evaluate threat model |
| Dummy-key MAC path for unknown/revoked keys | Reduces delta from skipping HMAC computation | DB/cache hits/misses and I/O still differ in latency |
| Generic 401/challenge/body | Prevents direct leaks via status/body | Timing, headers, and logs must still be checked |
| Rate limits at ingress and per verified principal | Reduces repeated probing/exploitation and resource exhaustion | Does not replace sound code; unverified key ID is not a principal |
| Cache with freshness/version policy | Reduces lookup latency while honoring revocation | Stale cache may accept revoked keys |
| Bounded async/non-blocking I/O | Prevents event-loop blocking and unbounded queues | Does not cure a key-existence oracle by itself |
| Per-step telemetry | Simplifies pinpointing deltas | Avoid logging secrets or high-cardinality labels |
| Controlled benchmarks across environments | Catches regressions across JDK/gateway releases | Cannot prove absolute security |

### 14.1. Why Trying to Make Every Response "Exactly 10 ms" Is Insufficient

Consider implementing:

```java
// NOT a reliable side-channel fix.
Thread.sleep(10);
return unauthorized();
```

Actual latency equals work before sleep + scheduling + I/O; total time still differs, especially when one branch takes 1 ms and another 20 ms. Sleeping also ties up Servlet threads or schedulers and can cause denial of service under floods of bad requests. In WebFlux, blocking sleeps on the event loop are even more dangerous.

Padding/jitter mechanisms occasionally appear in specialized security designs, but require thorough threat-model evaluation, resource accounting, and empirical testing; they must **never** serve as a band-aid in place of removing early exits and path-based leaks.

### 14.2. Never "Fix" Timing by Skipping Security Checks

**Unacceptable** optimizations:

- Skipping nonce lookup because Redis is slow.
- Skipping revocation checks while a credential remains cached.
- Accepting invalid MACs under server overload.
- Treating an unverified header key ID as the principal/quota identity.
- Treating a TLS keep-alive connection verified once by HMAC as an "authenticated session."
- Skipping authorization so all requests have uniform speed.
- Skipping body-hash or canonical method/URI validation for large bodies.

Timing side-channel tests must follow functional security-correctness tests. A verifier that "returns 401 equally fast for everything" may have no timing oracle yet be **useless** if it rejects valid requests; always pair with a real positive control.

## 15. Unit Testing Signature Correctness Before Timing Measurements

Minimal functional test suite:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class HmacSignatureComparatorTest {

    @Test
    void firstAndLastByteMutationsMustBothFail() {
        byte[] expected = new byte[32];
        for (int i = 0; i < expected.length; i++) {
            expected[i] = (byte) (i + 1);
        }

        byte[] first = Arrays.copyOf(expected, expected.length);
        byte[] last = Arrays.copyOf(expected, expected.length);
        first[0] ^= 1;
        last[31] ^= 1;

        String firstEncoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(first);
        String lastEncoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(last);
        String correctEncoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(expected);

        assertFalse(HmacSignatureComparator.matches(expected, firstEncoded));
        assertFalse(HmacSignatureComparator.matches(expected, lastEncoded));
        assertTrue(HmacSignatureComparator.matches(expected, correctEncoded));

        // Ensure the two variants differ while sharing identical MAC size.
        assertEquals(first.length, last.length);
        assertFalse(MessageDigest.isEqual(first, last));
    }

    @Test
    void malformedOrWrongLengthSignatureMustFail() {
        byte[] expected = new byte[32];

        assertFalse(HmacSignatureComparator.matches(expected, "not base64!"));
        assertFalse(HmacSignatureComparator.matches(expected, ""));
        assertFalse(HmacSignatureComparator.matches(
                expected, "a".repeat(10000)));
    }

    @Test
    void wrongExpectedMacLengthIsProgrammingError() {
        assertThrows(IllegalArgumentException.class,
                () -> HmacSignatureComparator.matches(
                        new byte[8], "dummy"));
    }
}
```

This is a **functional** unit test for the comparator, containing no assertion that "two cases run in the exact same nanosecond." It guarantees the fixtures fed into timing benchmarks truly carry invalid MACs of identical length. Proceed to JMH/HTTP timing measurements only after functional invariants pass.

## 16. Designing a Complete Security Test Matrix

| Test ID | Manipulated variable | Positive/negative control | Mandatory outcome | Timing evidence |
|---|---|---|---|---|
| T01 | MAC wrong first byte | Valid MAC same request | 401, no handler | JMH + HTTP depending on setup |
| T02 | MAC wrong last byte | MAC wrong first byte | 401, no handler | FIRST/LAST distribution delta |
| T03 | Unknown key | Known key + wrong MAC | Identical public 401 | Lookup/oracle measurement |
| T04 | Revoked key | Unknown/known invalid key | Generic 401 | Lifecycle oracle measurement |
| T05 | Malformed Base64 signature | Valid syntax but wrong MAC | Correct response contract | Separate parser/DoS check |
| T06 | Out-of-window timestamp | Valid timestamp with valid MAC | 401, nonce not claimed | Layered check if hypothesized |
| T07 | Nonce replay | First valid claim | Subsequent 401, handler not re-run | Redis timing by reason |
| T08 | Body altered by one byte after signing | Unaltered validly signed body | 401, no side effects | Verify body hash, not just timing |
| T09 | Method/raw URI altered after signing | Unaltered method/URI | 401 at appropriate verifier | Verify proxy mapping |
| T10 | Key revoked during keep-alive | Request with key active pre-revoke | New request 401 | No connection-level auth reuse |
| T11 | Credential store timeout | Healthy store | 503/5xx, fail-closed | Never collapsed to 401 |
| T12 | Redis timeout after uncertain claim | Healthy Redis | 503/5xx, do not pass | Do not report as nonce replay |
| T13 | Authn passes, authz fails | Authorized caller | 403/404 per policy | Never confuse HMAC with authz |
| T14 | Gateway re-signs different method/body | Backend receives proper outbound request | Must verify MAC at right hop | Measure ingress/backend separately |
| T15 | Rate-limited ingress | Traffic below threshold | 429 per policy | Never treat claimed key as principal |
| T16 | HTTP/2 multi-stream/principal | HTTP/1.1 single request | No security context bleed | Latency under concurrency |
| T17 | Oversized header/body | Input within limits | 413/431 per policy | Detect parser DoS, do not try to equalize |
| T18 | Fresh valid HMAC with active key | Negative cases | Real authentication success | Do not require equality with 401 timings |
| T19 | Known-invalid vs unknown key warm/cold cache | Two cache-control batches | Same public contract | Isolate lookup/cache |
| T20 | JDK/gateway release upgrade | Pre-change baseline | Must not weaken correctness | Monitor timing regression |

### 16.1. Statistics-Independent Assertions

Any change allowing any of the following requests to succeed must **FAIL the security suite immediately**:

- MAC wrong at first or last byte.
- Unknown, revoked, or expired key per policy.
- Invalid timestamp or replayed nonce.
- Body/method/URI altered after signing.
- Credential/nonce store failure where the verifier still grants a principal.
- Unauthenticated principal reaching authorization/handler.
- Public response leaking expected MAC, shared secret, or sensitive key state.

Never accept "clean timing" as a reason to overlook correctness bugs. Cases capable of causing side effects must use test fixture data and verify via DB/outbox/service spy that no unintended execution occurred.

## 17. CI Integration and Security Review Workflow

### 17.1. Tests That Should Block Builds Immediately

**Deterministic security tests** should run on every PR:

- Valid/invalid MAC comparison, method/URI/body mutations, key state, timestamp, and nonce.
- No early-exit loops in the comparator (code review / static checks).
- Correct public 401/403/503 statuses/headers/bodies; no secret leaks.
- Dummy-key failure path creates no principal.
- Unknown/revoked keys never pass; unavailable Redis/KMS fails closed.
- Nonce never claimed before a valid MAC.
- Gateway never forwards internal challenges or skips verification due to connection reuse.

These tests have clear PASS/FAIL outcomes independent of nanoseconds or CI runner load.

### 17.2. Dedicated Timing Regression Suite

Run JMH and HTTP timing suites in a more stable environment:

1. Record a **baseline** for the same JDK, CPU, gateway config, network path, cache policy, and deployment.
2. Run warm-up, interleave/randomize in blocks, and collect sufficient samples while respecting test rate limits.
3. Separate **functional failures** from **statistical findings**. An anomalous difference opens an investigation; never automatically "fix" timing by dropping HMAC checks.
4. Report effect size and confidence intervals, not merely a p-value or flattering nanosecond count.
5. Prioritize running timing regressions when changing the HMAC comparator, caching, proxy rewrites, Redis client, or JDK.
6. Track differences between staging and production: low-load staging can hide high-load interactions; production telemetry must never log secrets or probe real partner keys.
7. Archive test artifacts containing only statistics, synthetic fixture IDs, commit/version, and environment metadata; never attach shared secrets or full signatures.

### 17.3. Timing Test Report Template

```text
Module: SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION
Test: T03 unknown_key vs known_active_with_invalid_mac
Environment: staging-isolated / Java 17 / gateway release test-42
Scope: HTTPS ingress, same raw route/body size, warm connections
Inputs: test-only credential IDs; fresh nonce and timestamp each attempt
Response contract: 401 / AUTHENTICATION_FAILED in both groups
Samples: N per group (after warm-up), interleaved in randomized blocks
Metrics: median, p95, median difference, CI, cache hit/miss, timeouts
Result: OBSERVATION / NO_DETECTABLE_DIFFERENCE / NEEDS_INVESTIGATION
Security invariants: no side effects, no secret leakage, fail-closed PASS
Limitations: specific runtime/load/path; not a proof of constant time
Next action: code review of credential lookup/cache or repeat controlled run
```

Labels like `NO_DETECTABLE_DIFFERENCE` or `NEEDS_INVESTIGATION` are **conclusions scoped to the measurement**, not a certification that a system is completely immune to every side channel.

## 18. Practical Exercise

Consider a sample system:

- Client signs `POST /partner/orders` with HMAC-SHA256 over method, raw URI, timestamp, nonce, and SHA-256 of the body.
- A Spring Security/WebFlux gateway verifies client signatures, looks up secrets in a registry, claims nonces in Redis, and may re-sign requests to the backend.
- Two test clients with active keys, one revoked test key, and one non-existent key ID.
- API returns generic public `401 AUTHENTICATION_FAILED` for credential failures, `403 ACCESS_DENIED` for authorization failures, and `503 SERVICE_UNAVAILABLE` when dependencies are unavailable.

Carry out the steps in order:

1. **Design the threat model:** mark hidden facts (key existence, key revocation, expected MAC, tenant ownership), client-known facts (request body, timestamp), and measurement points (comparator, verifier, public ingress).
2. **Write comparator/functional tests:** generate HMAC-SHA256 MACs with fixture keys; flip first byte and last byte after signing and ensure both fail. Never use an early-exit MAC comparison loop.
3. **Run the microbenchmark:** use the FIRST/LAST/EQUAL JMH fixture with warm-up/forks; record average, dispersion, and JDK. Explain why HTTP timings cannot be extrapolated from this result.
4. **Build HTTP fixtures:** each attempt uses a valid timestamp and fresh nonce; signatures have identical syntax/length, and route/body match across groups. Create known-invalid, unknown, revoked-key, and positive-control cases.
5. **Measure through the gateway:** use `HttpClient` or an equivalent harness, interleave groups, and record durations; observe request IDs, statuses, and server-side lookup timings on an authorized test channel.
6. **Analyze results:** report median/P95 and difference with confidence intervals; determine whether any gap originates in the comparator, registry cache, Redis, or proxy. Never pick an arbitrary "safe" threshold after seeing the data.
7. **Simulate remediation:** replace early-exit comparison code with a safe MAC comparison primitive; evaluate a dummy-key path for unknown keys; verify registry timeout still returns 503 without creating a principal.
8. **Test key rotation/revocation:** active and revoked keys yield consistent public 401s on wrong MAC or inactive credential; confirm no new request with a revoked key succeeds via stale cache.
9. **Test replay/authorization:** nonce replay returns 401, Redis timeout returns 503, valid HMAC lacking permission returns 403. Explain why branches doing different work are not required to have identical latencies.
10. **Summarize report:** document environment, sample sizes, controlled variables, functional results, timing evidence, limitations, and investigation priority.

### Self-Assessment Questions

1. Why doesn't a strong HMAC-SHA256 algorithm guarantee that **MAC comparison** is free of timing side channels?
2. Why can `String.equals` or an early-return loop leak the index of the first mismatched byte?
3. What does `MessageDigest.isEqual` solve, and which parts of an HTTP verifier can still leak timing?
4. Why can returning 401 immediately for an unknown key while computing HMAC for a known-invalid key create an oracle?
5. On which branch is a dummy key used, and why must a signature matching the dummy key never produce an authenticated principal?
6. Why must a request with an invalid MAC never claim a nonce?
7. Why must body/method/URI/signature length stay identical when comparing unknown vs known-invalid keys?
8. Why can't replaying a proof whose nonce was already used serve as an invalid-MAC timing test?
9. Why does a 0.1 ms delta with a small p-value not prove exploitability, while a large p-value does not prove safety?
10. When is a JMH test more useful than an HTTP test, and when is an HTTP test mandatory?
11. Why can proxy rewrites or HTTP/2 pooling skew timing conclusions?
12. On a Redis timeout, why must you never return "nonce replay" or fail open just to respond faster?
13. Why shouldn't you add `Thread.sleep(10)` to force all 401s to take the same time?
14. Why must a valid positive control accompany negative timing fixtures?
15. When a stale cache lets a revoked key through, which bug must be fixed first?

**Expected outcome:** learners build a **Timing test** with clear hypotheses, fixtures, and measurement units; test MAC comparison, key-existence/lifecycle oracles, and timestamp/nonce/gateway factors; understand the value and limits of both JMH and HTTP latency statistics; and preserve proper HMAC verification, anti-replay, key rotation, and authorization per request without leaking shared secrets or introducing fail-open paths.
