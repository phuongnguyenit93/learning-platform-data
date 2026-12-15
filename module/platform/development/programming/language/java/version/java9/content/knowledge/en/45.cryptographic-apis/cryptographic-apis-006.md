# DrbgParameters: Strength, Prediction Resistance, and Reseeding

`java.security.DrbgParameters` was added in Java 9 to configure and inspect a **DRBG** (*Deterministic Random Bit Generator*) via `SecureRandom`. The three main concerns are: **security strength**, **prediction resistance** (resisting prediction after potential state exposure using fresh entropy), and **reseed** (refreshing state with new entropy). These APIs remain in use in modern Java; the examples below run on Java 17+.

This exercise does not build new cryptographic algorithms. We learn how to state requirements explicitly to the security provider, inspect what the provider actually grants, generate cryptographic bytes properly, and know when reseeding is warranted.

## 1. DRBG and the Role of Entropy

A DRBG generates bit sequences using a cryptographic algorithm and an **internal state**. That state is initialized from a seed derived from the provider's **entropy** source. “Deterministic” means that if an attacker knew the complete state and algorithm, bit generation would be deterministic; thanks to an unpredictable state and sound cryptographic design, the output can remain secure for tokens, keys, or nonces when properly deployed.

```text
Provider entropy ──► Instantiate ──► DRBG state
                          ▲               │
       strength /         │               ├──► Generate/nextBytes ──► bytes
       capability /       │               │         ▲
       personalization    │               │    additional input
                     Reseed ◄── fresh entropy ──┘
                        ▲
                   additional input
```

Three concepts are not equivalent:

- **Entropy**: the unpredictability of inputs from a trusted random source; source quality is determined by the provider and system.
- **Seed and state**: data used to initialize/update the DRBG; a 32-byte array does not by itself prove 256 bits of entropy.
- **Output**: the byte sequence requested via `SecureRandom.nextBytes(...)`. Output size **differs** from security strength.

`SecureRandom` is the Java API for security-grade randomness; DRBG is one implementation type for that API. Not every `SecureRandom` instance supports `DrbgParameters`.

## 2. The Three Factory Methods of `DrbgParameters`

| Purpose | Method | Where Used |
| --- | --- | --- |
| Instantiate a DRBG | `instantiation(int strength, Capability capability, byte[] personalizationString)` | `SecureRandom.getInstance("DRBG", params)` |
| Generate randomness with per-call requirements | `nextBytes(int strength, boolean predictionResistance, byte[] additionalInput)` | `random.nextBytes(output, params)` |
| Refresh state from fresh entropy | `reseed(boolean predictionResistance, byte[] additionalInput)` | `random.reseed(params)` |

They return `DrbgParameters.Instantiation`, `DrbgParameters.NextBytes`, and `DrbgParameters.Reseed` respectively, all implementing `SecureRandomParameters`. They represent operation configuration, not DRBG algorithms themselves.

Minimal example (a code snippet inside a method declaring `throws NoSuchAlgorithmException` with the appropriate imports):

```java
SecureRandom random = SecureRandom.getInstance(
        "DRBG",
        DrbgParameters.instantiation(
                128, DrbgParameters.Capability.RESEED_ONLY, null));

byte[] bytes = new byte[32];
random.nextBytes(bytes, DrbgParameters.nextBytes(-1, false, null));
random.reseed(DrbgParameters.reseed(false, null));
```

Some runtimes or providers do not support `"DRBG"` or that parameter combination; in such cases instantiation may fail with `NoSuchAlgorithmException`. That is a deployment condition to handle, not an excuse to silently lower security policy.

## 3. Security Strength: 128 Bits Is Not 128 Bytes

Security strength expresses the cryptographic protection level a DRBG can provide, measured in **bits**. It is neither the output length nor the resulting key length.

```java
DrbgParameters.Instantiation request =
        DrbgParameters.instantiation(
                128, DrbgParameters.Capability.RESEED_ONLY, null);
```

This requests **at least 128-bit strength**. A provider may return a DRBG stronger than requested (for example, 256-bit), but must not silently return less than the minimum when parameterized instantiation succeeds.

The meaning of `-1` depends on the operation:

| Location | Value `-1` |
| --- | --- |
| `instantiation(-1, ...)` | No specific level requested; use the provider's default |
| `nextBytes(-1, ...)` | Use the effective strength established at instantiation |
| `reseed(...)` | Has no strength argument |

Values below `-1` are invalid. `nextBytes(new byte[32])` only states you want **32 output bytes**, not that the DRBG has 256-bit strength. If business requirements mandate 256-bit security, request and verify that level at instantiation; never infer it from the byte array size.

The level chosen should match system policy and threat model. There is no need to force 256 for every application when the provider/policy specifies 128; conversely, never drop down to 128 when a security contract mandates 256.

## 4. `Capability`: Three Request Levels

`DrbgParameters.Capability` defines three constants:

| Capability | Guarantees Reseeding? | Guarantees Prediction Resistance? |
| --- | --- | --- |
| `NONE` | No | No |
| `RESEED_ONLY` | Yes | No |
| `PR_AND_RESEED` | Yes | Yes |

**Subtlety:** this is a **minimum requested level**, not a cap on enabled features. A provider may grant more than requested.

```text
Request NONE          ⇒ effective NONE / RESEED_ONLY / PR_AND_RESEED
Request RESEED_ONLY   ⇒ effective RESEED_ONLY / PR_AND_RESEED
Request PR_AND_RESEED ⇒ effective PR_AND_RESEED
```

A mechanism supporting prediction resistance must also support reseeding. To check the result, use the two explicit query methods:

```java
DrbgParameters.Capability capability = effective.getCapability();

boolean reseedSupported = capability.supportsReseeding();
boolean prSupported = capability.supportsPredictionResistance();
```

Here `effective` is the `DrbgParameters.Instantiation` obtained from the actual instance (see Section 5). Do not check reseeding with `capability == RESEED_ONLY`, because `PR_AND_RESEED` also supports reseeding.

## 5. Requested Inputs vs. Effective Properties

At instantiation:

```java
DrbgParameters.Instantiation request = DrbgParameters.instantiation(
        128, DrbgParameters.Capability.RESEED_ONLY, null);
SecureRandom random = SecureRandom.getInstance("DRBG", request);
```

`request` holds the **minimum requirements**. `random.getParameters()` returns the **effective parameters** chosen by the provider, which may differ from `request`:

```java
SecureRandomParameters params = random.getParameters();

if (!(params instanceof DrbgParameters.Instantiation effective)) {
    throw new IllegalStateException("DRBG effective parameters missing");
}
if (effective.getStrength() < 128) {
    throw new IllegalStateException("Strength requirement not met");
}
if (!effective.getCapability().supportsReseeding()) {
    throw new IllegalStateException("Reseed requirement not met");
}
```

This is an illustrative method-body snippet requiring `java.security` imports. Java 17 supports pattern matching `instanceof` with the `effective` variable. `getParameters()` may return `null` on other `SecureRandom` implementations, so never cast unconditionally.

Effective attributes are determined per instance and may exceed the requested thresholds. Checking `effective.getStrength() == 128` would be semantically wrong if the provider granted 256. Always compare against a **minimum threshold**.

## 6. What Is Prediction Resistance?

Under the NIST SP 800-90A DRBG model, **prediction resistance** is designed to limit predicting future outputs if the random generator's state may have been compromised earlier, by folding in fresh entropy at appropriate points. Actual protection still depends on entropy quality, implementation details, and threat model. You cannot conclude a DRBG is unconditionally secure solely because `Capability.PR_AND_RESEED` is present.

- `Capability.PR_AND_RESEED` at instantiation requires the provider to **support** prediction resistance.
- `DrbgParameters.nextBytes(strength, true, additionalInput)` requests **prediction resistance for that specific generation call**.
- If the instance supports only `RESEED_ONLY`, you cannot assume calling with `true` will be accepted. Parameters exceeding capability may be rejected.
- Requesting PR can force the provider to read fresh entropy for that call, increasing latency or relying on entropy-source availability. Use it according to security policy rather than enabling it unconditionally on every call.

**Difference from manual `reseed()`:** calling `reseed()` once does not mean subsequent generation calls individually request PR. PR applies to output generation when its flag is set; reseeding is a state-refresh operation.

For a DRBG, parameterless `nextBytes(byte[])` uses the effective strength and prediction-resistance setting established at instantiation. To control flags **per call**, use the overload accepting `DrbgParameters.NextBytes`.

## 7. How Does Reseeding Update State?

`SecureRandom.reseed()` asks the provider to draw **fresh entropy** and update the DRBG state. The parameterized form is:

```java
random.reseed(
        DrbgParameters.reseed(
                false,
                "phase:rotate".getBytes(StandardCharsets.UTF_8)));
```

This is an illustrative snippet placed after instantiating a DRBG with `supportsReseeding() == true`, requiring `StandardCharsets`. Passing `false` means **do not request prediction resistance** for that reseed operation. The `"phase:rotate"` bytes serve as **additional input** for context separation, not a substitute for provider entropy.

Providers may reseed automatically when thresholds are reached or as required by the DRBG mechanism. Manual reseed policies should stem from your threat model, entropy-source characteristics, and operational measurements—not an arbitrary rule like “every 10 requests” for every application. Obtaining entropy has a cost and can slow operations in some environments.

Compared to `reseed()`, `setSeed(...)` takes seed bytes from the caller. Calling `setSeed` **before the first generation** can interfere with a PRNG's automatic entropy seeding. Never use fixed seeds or timestamps to make `SecureRandom` “reproducible” in secret-generating code. When deterministic output is needed for unit tests, inject a test double or abstraction at the application layer.

## 8. Complete Java 17+ Program

Create **`DrbgParametersDemo.java`**, saved with UTF-8 encoding:

```java
import java.nio.charset.StandardCharsets;
import java.security.DrbgParameters;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.security.SecureRandomParameters;

public final class DrbgParametersDemo {
    private static final int REQUIRED_STRENGTH = 128;

    public static void main(String[] args) throws NoSuchAlgorithmException {
        // This is instance context, not an entropy source.
        byte[] personalization =
                "lesson:credentials:v1".getBytes(StandardCharsets.UTF_8);

        DrbgParameters.Instantiation requested =
                DrbgParameters.instantiation(
                        REQUIRED_STRENGTH,
                        DrbgParameters.Capability.RESEED_ONLY,
                        personalization);

        SecureRandom random = SecureRandom.getInstance("DRBG", requested);
        SecureRandomParameters params = random.getParameters();

        if (!(params instanceof DrbgParameters.Instantiation effective)) {
            throw new IllegalStateException("Expected DRBG parameters");
        }
        if (effective.getStrength() < REQUIRED_STRENGTH) {
            throw new IllegalStateException("Insufficient DRBG strength");
        }
        if (!effective.getCapability().supportsReseeding()) {
            throw new IllegalStateException("Reseed is required");
        }

        // -1 uses effective strength; false omits PR for this call.
        byte[] first = new byte[32];
        random.nextBytes(
                first,
                DrbgParameters.nextBytes(
                        -1,
                        false,
                        "issue:token".getBytes(StandardCharsets.UTF_8)));

        // Provider supplies fresh entropy; additional input adds context only.
        random.reseed(
                DrbgParameters.reseed(
                        false,
                        "phase:rotate".getBytes(StandardCharsets.UTF_8)));

        byte[] second = new byte[32];
        random.nextBytes(
                second,
                DrbgParameters.nextBytes(-1, false, null));

        if (first.length != 32 || second.length != 32) {
            throw new AssertionError("Unexpected output length");
        }

        // Never log security bytes.
        System.out.println("PASS: DRBG strength and capability");
        System.out.println("PASS: generation and reseed");
    }
}
```

Compile and run on JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 DrbgParametersDemo.java
java DrbgParametersDemo
```

If the runtime provides a DRBG satisfying the minimum thresholds, stdout is:

```text
PASS: DRBG strength and capability
PASS: generation and reseed
```

Each run generates genuine randomness, so the bytes in `first` and `second` are not fixed. The two `PASS` lines reflect **successful configuration checks and API execution**, not certification of entropy quality or provider security.

### What Happens at Each Step?

1. `instantiation(128, RESEED_ONLY, personalization)` constructs the minimum request; `"lesson:credentials:v1"` is public context.
2. `getInstance("DRBG", requested)` finds a provider satisfying the requirements.
3. `getParameters()` verifies actual strength and reseed support rather than assuming from the initial request.
4. `nextBytes(-1, false, ...)` generates a 32-byte array using effective strength without requesting PR for that call.
5. `reseed(false, ...)` asks the provider to reseed state with fresh entropy.
6. `nextBytes(-1, false, null)` generates a second array; the program neither prints secrets nor asserts that the arrays must differ.

**Deployment condition:** `"DRBG"` is a standard algorithm name, yet a provider may be absent or may not support the parameters. `NoSuchAlgorithmException` signals missing policy capability. Never silently fall back to `java.util.Random`.

## 9. Example When 256-Bit Strength and PR Are Mandatory

This is an **illustrative method-body snippet** (requiring `java.security` imports and `throws NoSuchAlgorithmException`); it can intentionally fail on providers not supporting strict policies:

```java
SecureRandom high = SecureRandom.getInstance(
        "DRBG",
        DrbgParameters.instantiation(
                256, DrbgParameters.Capability.PR_AND_RESEED, null));

DrbgParameters.Instantiation actual =
        (DrbgParameters.Instantiation) high.getParameters();

if (actual.getStrength() < 256
        || !actual.getCapability().supportsPredictionResistance()) {
    throw new IllegalStateException("Required PR policy not available");
}

byte[] secret = new byte[32];
high.nextBytes(secret, DrbgParameters.nextBytes(256, true, null));
```

Unlike the program in Section 8, this example requires 256-bit strength and PR on generation. A provider supporting only 128/192 bits or lacking PR **cannot** satisfy it. If `getInstance` or `nextBytes` fails, handle the error according to system policy; never downgrade `PR_AND_RESEED` to `NONE` or `true` to `false` merely to avoid an exception.

A call with PR may draw fresh entropy more frequently and run slower. This is a security-versus-performance decision to benchmark in the real runtime environment; declaring stronger parameters does not cure secret-storage flaws, poor key control, sensitive logging, or weak entropy sources.

## 10. Personalization and Additional Input: Distinct from Seeds

| Input | When Used | Role |
| --- | --- | --- |
| Provider entropy | Instantiate/reseed | Unpredictable source protecting internal state |
| `personalizationString` | Instantiate | Separates context, service, purpose, or instance |
| `additionalInput` | Generate/reseed | Diversifies state for a single operation |
| `byte[] output` | Generate | Destination buffer for generated bytes, not a seed |

Both byte-array parameters may be `null`. `DrbgParameters` factories copy the contents of passed arrays to prevent unintended external mutation. Use UTF-8 when converting context strings to bytes.

Passing `"2026-11-07"`, `"user123"`, `"instanceA"`, or a timestamp as `personalizationString` or `additionalInput` **does not turn them into secret entropy**. Never use predictable strings in place of provider-managed entropy. Never stuff passwords, private keys, or sensitive tokens into these parameters thinking they raise DRBG “strength”. Effective strength is tied to the algorithm configuration and actual entropy, not the length of caller-supplied arrays.

If multiple random purposes exist, define clear application-level domain/context boundaries; `personalizationString` helps separate instances, but does not replace key management and must not be treated as proof against token collisions.

## 11. Selecting Providers and Algorithms

`SecureRandom.getInstance("DRBG", params)` requests the `"DRBG"` **SecureRandom algorithm** plus minimum parameters. The underlying DRBG mechanism (e.g., Hash_DRBG, HMAC_DRBG, or CTR_DRBG), entropy source, and operational limits are determined by the provider. Never equate `"DRBG"` with a specific hash algorithm, AES, cryptographic certification, or entropy source.

On reference JDKs, the SUN provider allows controlling mechanism selection via the `securerandom.drbg.config` security property. That is a **provider detail**, not a portable configuration across JVMs. Avoid hardcoding provider assumptions when teaching or writing general API code.

Error cases to know:

- `NoSuchAlgorithmException`: no provider supports `"DRBG"` combined with the requested parameters.
- `IllegalArgumentException`: invalid factory arguments or generate/reseed parameters rejected by the provider.
- `UnsupportedOperationException`: a `SecureRandom` implementation does not support the corresponding reseed operation.
- `getParameters()` may return `null` on non-DRBG implementations; check the type before calling DRBG accessors.

For environment diagnostics, you may log `random.getAlgorithm()`, `random.getProvider().getName()`, `effective.getStrength()`, and `effective.getCapability()`. **Never** log seeds, outputs used as secrets, or DRBG state.

`new SecureRandom()` and `SecureRandom.getInstanceStrong()` can satisfy policies requiring cryptographic randomness, though neither guarantees returning a DRBG with `DrbgParameters`. If a system mandates specific DRBG features, request them explicitly and fail when missing. Never fall back to `Random`/`ThreadLocalRandom` for secret data.

## 12. Contract Testing and CI Operations

A sound test verifies **integration behavior**: a provider satisfies the conditions, effective strength is sufficient, capability matches, generate/reseed calls execute, and output has the expected length. It does not validate cryptographic quality by counting random bytes or checking that two runs differ.

| Goal | Assertion to Use | Avoid |
| --- | --- | --- |
| Minimum strength | `effective.getStrength() >= 128` | `== 128`, since providers may grant higher |
| Reseed | `effective.getCapability().supportsReseeding()` | Comparing solely against `RESEED_ONLY` |
| PR | `supportsPredictionResistance()` before requesting `true` | Trying `true` and silently falling back to `false` |
| Generated bytes | Verify length and handle secrets safely | Comparing against a fixed byte array |
| Provider | Log capability and handle `NoSuchAlgorithmException` | Substituting a weak PRNG |
| Missing entropy errors | Investigate config, provider, and entropy source | Synthesizing seeds from timestamps/PIDs |

A good testing strategy has two layers:

1. **Business-logic unit tests:** isolate secret generation behind an interface or injectable component. A test double yields deterministic bytes to verify formatting, lengths, and error branches without relying on a live DRBG.
2. **Cryptographic integration/smoke tests:** run against the target environment's real JDK/provider, negotiate required parameters, and execute the operations. Assert success or clear failure; never claim “NIST compliance” from a smoke test alone.

For services running in containers/VMs, evaluate OS entropy availability, behavior after restore/snapshot, reseed strategy if mandated by policy, and startup latency. Do not assume laptop tests accurately mirror production. Providers may reseed automatically when internal limits require it; do not invent mandatory reseed schedules for every provider.

## 13. Common Mistakes and Right Approaches

| Misconception | Correct Understanding |
| --- | --- |
| “32 output bytes means 256-bit strength” | Output length and security strength are distinct |
| “Requesting NONE means reseeding must be forbidden” | NONE is only the requested minimum; effective capability can be higher |
| “RESEED_ONLY implies prediction resistance” | Only PR_AND_RESEED guarantees PR |
| “Reseeding once gives every subsequent call PR” | PR is a per-operation request subject to capability |
| “Personalization is a security seed” | Context does not replace entropy |
| “A 256-bit additional input raises strength by 256 bits” | Context arrays do not prove entropy |
| “Every SecureRandom has DrbgParameters” | `getParameters()` may be null or a different type |
| “`getInstanceStrong()` is guaranteed to be DRBG” | It picks per provider configuration, not necessarily DRBG |
| “Must reseed on every call” | Policy depends on provider, threat model, and entropy cost |
| “`setSeed(1234)` tests DRBG properly” | Fixed seeds can weaken security; use test doubles for logic |
| “Two different test tokens prove RNG security” | Sampling a few outputs does not audit entropy or algorithm |
| “If no provider exists, use `new Random()`” | Downgrades cryptographic requirements; fail or pick a policy-compliant alternative |

## 14. Adoption Checklist

- [ ] Clear justification for using DRBG (rather than simulation randomness).
- [ ] Minimum `strength` defined by policy; `-1` understood and bits not confused with output bytes.
- [ ] `Capability.NONE`, `RESEED_ONLY`, or `PR_AND_RESEED` chosen according to actual requirements.
- [ ] Instantiated via `SecureRandom.getInstance("DRBG", instantiation(...))` when policy requires DRBG.
- [ ] Inspected `getParameters()` and verified effective strength and capability.
- [ ] `predictionResistance=true` requested only when supported and justified by the threat model.
- [ ] Reseed policy aligned with provider; never substitute fixed seeds, timestamps, or guessable data for entropy.
- [ ] `personalizationString` and `additionalInput` treated as context/diversity, not secret seeds.
- [ ] Secret bytes never logged; tokens/keys managed with proper lifecycles.
- [ ] Business logic tested with test doubles; integration tests run on real providers.
- [ ] Missing provider/entropy errors handled properly without silent security downgrades.

## Official Reference Documentation

- [Java SE 17 — DrbgParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/DrbgParameters.html) — the three factories and parameter semantics.
- [Java SE 17 — Capability](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/DrbgParameters.Capability.html) — capability levels and query methods.
- [Java SE 17 — Instantiation](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/DrbgParameters.Instantiation.html) — requested vs. effective parameters.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html) — `getInstance`, `nextBytes`, `getParameters`, and `reseed`.
- [OpenJDK JEP 273](https://openjdk.org/jeps/273) — design background for DRBG introduced in Java 9.
- [NIST SP 800-90A Rev. 1](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final) — instantiate, generate, reseed, and prediction resistance terminology behind Java's API.

**Key takeaway:** `DrbgParameters` lets you **negotiate and inspect a DRBG's protection level**. Specify clear minimum parameters, verify effective values, distinguish reseeding from prediction resistance, and let the provider manage entropy properly. Correct API usage still relies on sound infrastructure security and secret management.