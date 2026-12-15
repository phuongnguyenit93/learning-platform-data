# SecureRandom with DRBG Mechanisms in Java 9 and Modern JDKs

## 1. Why Do Applications Need DRBG?

When generating **authentication tokens**, secret keys, nonces, or other unpredictable values, applications require **cryptographically strong** random data. A random generator designed for simulations or games may exhibit good statistical distribution yet still allow its internal state or output sequence to be predicted; that behavior is unsuitable for security-sensitive values.

Java provides `java.security.SecureRandom` to obtain cryptographically strong random bytes. Starting in **Java 9 (JEP 273)**, Java added explicit support for working with a **DRBG** (*Deterministic Random Bit Generator*) via the standard algorithm name `"DRBG"` and the `java.security.DrbgParameters` class. These APIs **remain present in Java SE 27** and can be used on currently supported Java versions.

A DRBG produces bit sequences deterministically **after being initialized from an entropy source**. Security comes from unpredictable seeds/entropy, a sound cryptographic algorithm, and properly managed internal state. The word “deterministic” does not mean an actual `SecureRandom` will repeat its output across runs; it describes how the algorithm generates bits **once an initial state is fixed**.

This lesson covers five essential tasks:

1. Distinguish `SecureRandom`, DRBG, and ordinary random number generators.
2. Select `SecureRandom.getInstance("DRBG")` and request required capabilities via `DrbgParameters.instantiation`.
3. Inspect the **effective parameters** actually granted by the provider; understand strength, reseeding, and prediction resistance.
4. Generate tokens safely with Java 17+, supplying additional input and reseeding when justified.
5. Avoid real-world pitfalls such as predictable seeds, confusing token length with security strength, or assuming every provider uses the same mechanism.

**Scope:** Java's cryptographic randomness APIs, especially DRBG in `SecureRandom`. This does not dive into NIST algorithm proofs or implementing custom bit generators; in applications, we rely on vetted JCA/JDK providers.

## 2. How Does DRBG Differ from Random and SecureRandom?

| Concept | Purpose | Key Points |
| --- | --- | --- |
| `java.util.Random` | Simulations, sampling, non-security logic | Never use for tokens, password-reset links, or secret keys |
| `ThreadLocalRandom` / `SplittableRandom` | Efficient number distribution for general processing | Lacks `SecureRandom`'s security contract |
| `SecureRandom` | JCA interface for cryptographically strong random data | Provider chooses the specific mechanism; the algorithm name need not be DRBG |
| `SecureRandom` with `"DRBG"` | Requests a provider implementing a DRBG | Supports requesting strength, reseeding, and prediction resistance |
| `DrbgParameters` | Parameter objects for DRBG in `getInstance`, `nextBytes`, and `reseed` | Not a standalone bit-generation algorithm |

**`new SecureRandom()` remains a valid and secure choice for many CSPRNG needs**; it selects an algorithm from the runtime's provider list. Specify `"DRBG"` explicitly only if the application requires DRBG capabilities or has governance/audit requirements tied to that implementation.

Do not assume that `new SecureRandom()` is **always** DRBG or that `SecureRandom.getInstanceStrong()` is **always** DRBG. `getInstanceStrong()` selects according to the `securerandom.strongAlgorithms` security property, may pick a different algorithm/provider, and can occasionally block on entropy. Verify such choices on the actual JDK, OS, and provider.

### Three-Step Model

```text
Unpredictable entropy source (supplied by provider/system)
              |
              v
      Instantiate / initialize DRBG
              |
              v
      Cryptographic internal state
              |
              +---- generate/nextBytes ----> Random bytes
              |
              +---- reseed (if supported) <--- Fresh entropy
```

Normal `nextBytes` output is computed from the DRBG's internal state. `reseed` folds in fresh entropy to refresh the state according to the provider's implementation. **Never** construct a “seed” from a clock, PID, user ID, or fixed string and assume the DRBG is secure.

## 3. DRBG Mechanisms and Provider Responsibilities

NIST SP 800-90A specifies several DRBG mechanisms. Three families are commonly referenced:

- **Hash_DRBG:** generates bits based on a cryptographic hash function.
- **HMAC_DRBG:** uses HMAC as the core cryptographic primitive.
- **CTR_DRBG:** uses a block cipher in counter mode, commonly AES.

These are **mechanism families**; whether `Hash_DRBG` pairs with `SHA-256` or `CTR_DRBG` pairs with `AES-256` depends on the implementation. Meanwhile, **`"DRBG"` in `SecureRandom.getInstance("DRBG")` is the JCA algorithm name for selecting the RNG service**, not the name of Hash_DRBG or HMAC_DRBG specifically.

Choices regarding entropy sources, DRBG mechanism, hash/AES algorithms, and operational limits belong to the **provider**. `DrbgParameters` lets an application request properties such as security strength, personalization, and prediction resistance, **not** a portable Java parameter forcing every provider to use Hash_DRBG or CTR_DRBG.

In the **reference JDK's SUN provider**, `DRBG` supports Hash_DRBG, HMAC_DRBG, and CTR_DRBG; mechanism/algorithm configuration is controlled via the **security property** `securerandom.drbg.config`. When not otherwise configured, Java SE 27 documentation describes this provider's default as **Hash_DRBG with SHA-256**. That is a note about the **SUN provider**, not a guarantee for every runtime.

**Distinguishing property types:** `securerandom.drbg.config` is a Java **security property** (read via `Security.getProperty(...)`), not a regular system property set merely by passing `-Dsecurerandom.drbg.config=...`. Changing configuration for a specific JDK must follow that JDK's `java.security` administration or supported security-property loading mechanism; evaluate application-wide impact before changing it.

## 4. Creating a DRBG-Backed SecureRandom

Shortest form:

```java
SecureRandom drbg = SecureRandom.getInstance("DRBG");
byte[] data = new byte[32];
drbg.nextBytes(data);
```

This is a **method-body snippet** requiring `import java.security.SecureRandom;`, `NoSuchAlgorithmException` handling, and surrounding program context. It requests a provider offering `"DRBG"`. If none exists, `getInstance` throws `NoSuchAlgorithmException`: never silently substitute `Random`.

To explicitly request strength and capabilities, use the overload taking `SecureRandomParameters`:

```java
SecureRandom drbg = SecureRandom.getInstance(
        "DRBG",
        DrbgParameters.instantiation(
                128,
                DrbgParameters.Capability.RESEED_ONLY,
                null));
```

This Java 9+ overload takes a `DrbgParameters.Instantiation`. On success, the provider must satisfy **at least** the requested strength and capability. If no matching provider exists, `NoSuchAlgorithmException` may be thrown. A provider **is allowed to grant more** than requested, so inspect `getParameters()` to see the actual properties.

**Choosing strength:** `128` is the minimum *security strength* in bits, **not** a request for 128 bits of output or a caller-supplied seed size. `256` requests at least 256-bit strength and may not be satisfied by some providers or configurations. A value of `-1` lets the provider pick its default strength, and does **not** mean 0 bits of security.

## 5. Understanding DrbgParameters and Capability Properly

`DrbgParameters` provides three frequently used factory methods:

| Factory | Where Used | Parameter Meaning |
| --- | --- | --- |
| `instantiation(int strength, Capability cap, byte[] personalization)` | `SecureRandom.getInstance("DRBG", ...)` | Minimum requirements at instantiation |
| `nextBytes(int strength, boolean pr, byte[] additionalInput)` | `SecureRandom.nextBytes(bytes, ...)` | Requirements for a specific byte-generation call |
| `reseed(boolean pr, byte[] additionalInput)` | `SecureRandom.reseed(...)` | Parameters for an entropy refresh operation |

### 5.1. Three Capability Levels

| Requested Capability | Minimum Guarantee on Successful `getInstance` | Effective Capability You May Receive |
| --- | --- | --- |
| `NONE` | Neither reseeding nor prediction resistance required | `NONE`, `RESEED_ONLY`, or `PR_AND_RESEED` |
| `RESEED_ONLY` | Supports reseeding | `RESEED_ONLY` or `PR_AND_RESEED` |
| `PR_AND_RESEED` | Supports both reseeding and prediction resistance | `PR_AND_RESEED` |

Two methods inspect these capabilities explicitly:

```java
capability.supportsReseeding();
capability.supportsPredictionResistance();
```

- **Reseeding:** allows the DRBG to absorb fresh entropy to refresh its state. Useful for long-running systems or security policies requiring state refresh.
- **Prediction resistance (PR):** requests that the mechanism obtain fresh entropy as needed during generation to limit predicting subsequent outputs after a prior state compromise, subject to the provider's security model/implementation. This can consume entropy and block or add latency; do **not** enable PR automatically on every call without a concrete reason.
- `NONE` is a **minimum requested capability**, not a statement that the DRBG output is insecure.

Distinguish “**the provider supports PR**” from “**a specific call requests PR**”. A `PR_AND_RESEED` instance can call `nextBytes(bytes, DrbgParameters.nextBytes(-1, false, null))` to **omit PR on that call**. Conversely, an instance supporting only `RESEED_ONLY` cannot satisfy `nextBytes(..., nextBytes(-1, true, ...))`.

### 5.2. Strength, Personalization, and Additional Input

- **Strength:** cryptographic security level in bits permitted by the mechanism/provider. **Not equivalent** to the length of the output `byte[]`. You can request a 128-bit strength DRBG and generate a 32-byte array; doing so does **not** turn the DRBG into 256-bit strength.
- **Personalization string:** optional `byte[]` passed at instantiation to separate usage contexts (e.g., `"password-reset/v1"` vs. `"session-token/v1"`). It **does not replace an entropy source**, need not be secret, and should use a stable encoding (such as UTF-8).
- **Additional input:** optional `byte[]` passed during generation/reseed to diversify context. It also **does not replace a secure seed/entropy**. Never rely on additional input to fix a weak random source.
- `-1` in `DrbgParameters.nextBytes(-1, ..., ...)` means use the instance's effective strength; it does not request a negative strength.

Byte arrays inside parameter objects are copied per the API contract. When handling secret outputs in separate workflows, still manage in-memory data lifetimes at the application level.

## 6. Complete Example: Generating Secure Random Tokens with DRBG

The following example runs on **JDK 17+** when a provider supplies `"DRBG"` meeting the minimum requirements. Reference JDKs typically provide `SUN/DRBG`.

Create **`DrbgTokenDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.DrbgParameters;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public class DrbgTokenDemo {
    public static void main(String[] args)
            throws NoSuchAlgorithmException {

        SecureRandom random = SecureRandom.getInstance(
                "DRBG",
                DrbgParameters.instantiation(
                        128,
                        DrbgParameters.Capability.RESEED_ONLY,
                        "session-token/v1".getBytes(StandardCharsets.UTF_8)));

        byte[] secret = new byte[32];
        random.nextBytes(secret);

        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);

        DrbgParameters.Instantiation actual =
                (DrbgParameters.Instantiation) random.getParameters();

        System.out.println("algorithm=" + random.getAlgorithm());
        System.out.println("bytes=" + secret.length);
        System.out.println("tokenChars=" + token.length());
        System.out.println("strength>=128="
                + (actual.getStrength() >= 128));
        System.out.println("reseedSupported="
                + actual.getCapability().supportsReseeding());
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 DrbgTokenDemo.java
java DrbgTokenDemo
```

When `getInstance` succeeds under the `DrbgParameters` contract, the program outputs:

```text
algorithm=DRBG
bytes=32
tokenChars=43
strength>=128=true
reseedSupported=true
```

**Explanation of results:**

1. The generator is created requesting at least **128-bit security strength** and **mandatory reseeding support**. The provider may supply higher strength or capability.
2. `nextBytes(secret)` fills **32 bytes**. The byte count represents 256 bits of output representation; do not confuse it with the DRBG mechanism's security strength.
3. Unpadded URL-safe Base64 encodes 32 bytes into **43 characters**, convenient for URLs or headers. Real tokens **differ across runs** in normal operation, so the example does not print a fixed token string.
4. `getParameters()` returns the **effective** parameters; here we requested a DRBG with valid parameters so casting to `Instantiation` is valid.
5. In real systems, transmit tokens only over appropriate channels and manage expiration, storage, and comparison per application policy. **Good randomness alone does not prevent token leakage via logs, URLs, databases, or telemetry**.

Never “add extra secrecy” by calling `random.setSeed("test".getBytes(...))` before `nextBytes`. Seeding manually with predictable data can undermine unpredictability. Always let the provider obtain entropy from the system.

## 7. Inspecting Provider and Effective Parameters

### 7.1. Providers and Algorithms Are Not Fixed Across Machines

`new SecureRandom()` selects an algorithm according to provider priority order; on one JDK/OS it may be `NativePRNG`, while on another it may be `DRBG`. With `getInstance("DRBG")`, the specific provider still depends on the environment's registered list and capabilities.

The following snippet (inside a program importing `SecureRandom`, `DrbgParameters`, and handling exceptions) inspects these details:

```java
SecureRandom random = SecureRandom.getInstance("DRBG");
System.out.println(random.getProvider().getName());
System.out.println(random.getAlgorithm());

if (random.getParameters() instanceof DrbgParameters.Instantiation p) {
    System.out.println("Strength: " + p.getStrength());
    System.out.println("Capability: " + p.getCapability());
}
```

**There is no single fixed stdout for this snippet** because provider name, effective strength, and capability depend on the runtime and configuration. Differences across environments **do not by themselves prove a configuration is weak**: consult application requirements and provider documentation.

### 7.2. Do Not Confuse Requested and Effective Parameters

For example, suppose an application requests:

```java
DrbgParameters.instantiation(
        128, DrbgParameters.Capability.NONE, null);
```

After successful instantiation, `getParameters()` may report capability `RESEED_ONLY` or `PR_AND_RESEED` because the provider supplies more than the requested minimum. Likewise, the effective strength may exceed 128.

When auditing configuration, log the **provider name, algorithm name, effective strength, and capability**; never log seeds, tokens, private keys, or DRBG state.

### 7.3. When DRBG Is Unavailable

`SecureRandom.getInstance("DRBG", parameters)` throws `NoSuchAlgorithmException` if no provider satisfies both the algorithm name **and** the parameters. Distinguish two situations:

- If you only need a **CSPRNG for tokens** without mandating DRBG specifically, `new SecureRandom()` remains an appropriate standard API; verify the environment's security policy.
- If the system requires **DRBG with a specific strength/capability**, report a configuration error or install a compliant provider. Never lower strength or silently switch to `Random` just to “make it run”.

Portable code typically catches `NoSuchAlgorithmException` during initialization, reports a clear error, and refuses to generate security-sensitive values when the desired RNG source is unavailable.

## 8. Generating Bytes with Per-Call Parameters: Additional Input

To influence a single generation call, use the overload:

```java
random.nextBytes(
        byteArray,
        DrbgParameters.nextBytes(
                -1,                  // Use effective strength
                false,               // Do not request PR for this call
                additionalInput));
```

`additionalInput` provides context separation and supports the DRBG design, but should not be used to store passwords/sensitive data or relied upon to “fix” source entropy. If independent randomness is needed across business domains, combine explicit key/secret partitioning in application architecture rather than relying solely on additional input.

### Complete Example: Generate, Reseed, and Generate Again

Create **`DrbgReseedDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.DrbgParameters;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;

public class DrbgReseedDemo {
    public static void main(String[] args)
            throws NoSuchAlgorithmException {

        SecureRandom random = SecureRandom.getInstance(
                "DRBG",
                DrbgParameters.instantiation(
                        128,
                        DrbgParameters.Capability.RESEED_ONLY,
                        null));

        byte[] output = new byte[24];
        random.nextBytes(
                output,
                DrbgParameters.nextBytes(
                        -1, false,
                        "batch-A".getBytes(StandardCharsets.UTF_8)));

        DrbgParameters.Instantiation actual =
                (DrbgParameters.Instantiation) random.getParameters();

        if (actual.getCapability().supportsReseeding()) {
            random.reseed(
                    DrbgParameters.reseed(
                            false,
                            "rotation-1".getBytes(StandardCharsets.UTF_8)));
        }

        random.nextBytes(output);
        System.out.println("outputBytes=" + output.length);
        System.out.println("reseedSupported="
                + actual.getCapability().supportsReseeding());
    }
}
```

```bash
javac --release 17 -encoding UTF-8 DrbgReseedDemo.java
java DrbgReseedDemo
```

Output when a provider satisfies the DRBG request:

```text
outputBytes=24
reseedSupported=true
```

**Key points:** the program does not print random bytes because their values have no fixed output. `reseed(...)` draws entropy from the **provider's entropy source**; `"rotation-1"` is merely additional input. You do not need to call `reseed()` manually for every token: providers can automatically reseed according to seed lifetime; if your application enforces a manual reseed policy, choose appropriate intervals, check capability, and measure performance impact.

## 9. Prediction Resistance: When Is It Worth Requesting?

In DRBG terminology, **prediction resistance** concerns limiting an attacker's ability to predict future outputs after prior state exposure by incorporating fresh entropy as implemented by the mechanism. It does not make already-exposed random data secret again, nor does it replace protecting memory and secrets.

To **require PR capability at creation time**, use:

```java
SecureRandom random = SecureRandom.getInstance(
        "DRBG",
        DrbgParameters.instantiation(
                256,
                DrbgParameters.Capability.PR_AND_RESEED,
                null));
```

This is an illustrative snippet inside a method importing `java.security.SecureRandom` and `java.security.DrbgParameters` and handling `NoSuchAlgorithmException`. It requires at least 256-bit strength and both PR and reseeding; **a provider may reject this if unsupported**.

If an instance supports PR, you can request it **for a specific generation call**:

```java
byte[] bytes = new byte[32];
random.nextBytes(
        bytes,
        DrbgParameters.nextBytes(
                -1,
                true,   // Request prediction resistance for this call
                null));
```

The prerequisite is that `((DrbgParameters.Instantiation) random.getParameters()).getCapability().supportsPredictionResistance()` returns `true`. Otherwise, the provider may reject the `nextBytes` request with unsupported parameters by throwing `IllegalArgumentException`; never assume PR is enabled by default on every `SecureRandom`.

**Operational trade-off:** fetching fresh entropy can slow down or block the calling thread. Request PR when security requirements justify it and the provider is verified to support it; never enable `PR_AND_RESEED` or `true` everywhere merely because the name sounds stronger.

## 10. Reading Key APIs Accurately

| API | Effect | Common Misconception |
| --- | --- | --- |
| `new SecureRandom()` | Obtain CSPRNG from default provider | Does not guarantee `"DRBG"` |
| `SecureRandom.getInstance("DRBG")` | Request a DRBG | Internal mechanism and default strength depend on provider |
| `getInstance("DRBG", instantiation(...))` | Request minimum strength/capability | May throw `NoSuchAlgorithmException` if unmet |
| `getParameters()` | Retrieve effective parameters or `null` if RNG provides none | Not necessarily identical to requested parameters |
| `nextBytes(byte[])` | Retrieve random bytes | Does not imply strength = `length * 8` |
| `nextBytes(byte[], params)` | Retrieve bytes with per-call provider requirements | Not supported by all RNGs/params |
| `reseed()` / `reseed(params)` | Pull source entropy to refresh DRBG if supported | Not equivalent to `setSeed(...)` |
| `setSeed(byte[])` | Supply a **caller-controlled** seed | Weak seeds can make outputs predictable; do not use for real tokens |
| `generateSeed(int)` | Obtain seed bytes using provider's seeding mechanism | Not required before calling `nextBytes` |
| `getInstanceStrong()` | Select per runtime strong algorithms list | Not guaranteed to be DRBG and may block for entropy |

**`SecureRandom.nextBytes(byte[])` is usually sufficient** once you have chosen an appropriate `SecureRandom`. The overloads taking `DrbgParameters` are intended when you explicitly need to control DRBG requirements.

## 11. Entropy and Lifecycle Issues to Understand

### 11.1. Auto-Seeding and the Weak-`setSeed` Pitfall

`SecureRandom` documentation notes that for a newly created PRNG not yet seeded by the caller, the first `nextBytes` call triggers auto-seeding from an implementation-chosen entropy source. Calling `SecureRandom(byte[] seed)` or `setSeed(...)` prior to auto-seeding can alter that behavior.

This pattern must **not be used in production**:

```java
// WRONG for cryptographic tokens/keys: seed is predictable.
SecureRandom random = new SecureRandom(
        Long.toString(System.currentTimeMillis()).getBytes());
```

This is an **illustration of insecure code**, not something to run. When deterministic behavior is needed for repeatable tests, use dependency injection and a test-only deterministic generator; never inject that configuration into real secret generation.

### 11.2. Automatic Reseeding

A DRBG has limits on calls or bit blocks generated before its state must be refreshed. Providers may reseed automatically to comply with the mechanism. Applications should not invent rules like “call `reseed` every N tokens” by guesswork; consult provider documentation, security policies, and real latency tests.

### 11.3. Reuse and Multithreading

`SecureRandom` is documented in Java SE as **thread-safe across concurrent threads**; when a provider does not declare thread safety, the wrapper synchronizes corresponding SPI operations. Thus you can retain an instance inside a service rather than instantiating a new one per call. However, a single shared instance can experience contention under high load: measure before deciding on multiple instances or an appropriate allocation pattern.

**Never** serialize internal DRBG state as a way to back up a randomness source: DRBG specifications prohibit reusing serialized internal state; when reinitializing, let the provider handle entropy.

### 11.4. Blocking and Operations

`nextBytes`, `generateSeed`, and `reseed` **may block** when a provider waits for entropy. Latency depends on the entropy source and system; do not predict it from the name `DRBG`. If issues arise on servers or containers, record the provider, algorithm, security settings, stack traces, and latency; never work around them by seeding from system time.

## 12. Practical Applications: Tokens, Keys, and Nonces

**Session tokens or recovery links:** use `SecureRandom` to generate enough unpredictable bytes, encode as URL-safe Base64, and enforce expiration and storage/revocation policies. 32 random bytes is a common token size; real security also depends on overall authentication design, secret management, and access limits. Never infer from 32 bytes that the DRBG necessarily has 256-bit security strength.

**Cryptographic keys:** prefer `KeyGenerator` or algorithm-specific key-generation APIs, passing an appropriate `SecureRandom` when supported. Key sizes must follow algorithm rules; raw `nextBytes` output does not automatically form a valid key for every cryptographic scheme.

**Nonces/IVs:** many schemes require **uniqueness** (possibly alongside randomness). Relying solely on randomness without understanding collision bounds or per-key nonce management may violate the algorithm contract. Choose nonce generation according to the cipher/protocol requirements and manage key lifetimes.

**Simulations or games:** where security is not required, non-cryptographic RNG APIs may be more appropriate; DRBG does not necessarily offer better performance. Security requirements determine the choice.

## 13. SUN Provider Configuration: Knowing Enough to Use It Correctly

When running on a reference JDK with `SUN/DRBG`, you can inspect the security property:

```java
String value = java.security.Security.getProperty(
        "securerandom.drbg.config");
System.out.println(value == null ? "(not configured)" : value);
```

This is a **snippet** to inspect configuration, not a standalone program. When unset, the SUN provider uses its documented default, currently Hash_DRBG/SHA-256. When set, the string can specify mechanism choices (`Hash_DRBG`, `HMAC_DRBG`, `CTR_DRBG`), algorithms, strength, and capabilities per JDK syntax.

Keep these concerns separate:

- **Selecting JCA provider/algorithm:** `SecureRandom.getInstance("DRBG", ...)`.
- **Selecting minimum instance parameters:** `DrbgParameters.instantiation(...)`.
- **Selecting a specific Hash/HMAC/CTR mechanism:** **provider** property `securerandom.drbg.config` when supported by SUN.
- **Per-operation generate/reseed requests:** `DrbgParameters.nextBytes(...)` and `DrbgParameters.reseed(...)`.

Never copy one vendor's configuration verbatim across all JDKs and treat it as a portable Java standard contract. If an application must comply with specific cryptographic policies, verify the provider, version, organizational requirements, and runtime configuration evidence in the deployment environment.

## 14. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchAlgorithmException` when creating DRBG | No provider satisfies `"DRBG"` or parameters | Check providers, algorithm, and requested strength/capability |
| `getParameters() == null` | RNG does not expose parameters like standard DRBG, or another provider was selected | Use `instanceof DrbgParameters.Instantiation` before casting when selection is uncontrolled |
| `IllegalArgumentException` on `nextBytes(..., params)` | Invalid parameters, or requested strength/PR unsupported | Check effective strength/capability and adjust request accordingly |
| `UnsupportedOperationException` on `reseed` | Provider does not implement reseeding for that instance | Check capability and provider docs; never fake reseeding via weak `setSeed` |
| Slow or hanging token generation | Waiting on entropy or thread/device contention | Measure latency, inspect entropy config and provider behavior, size instances appropriately |
| Unexpected token character length | Confusing byte count with Base64URL character count | 32 bytes → 43 unpadded Base64URL characters |
| Output differs across runs | That is the purpose of a CSPRNG; asserting fixed byte output is wrong | Test length, encoding, configuration, and API behavior instead of fixed strings |
| Predictable output in custom-seeded design | Caller-supplied seed is weak or repeated | Let provider auto-seed from trusted entropy; remove custom seeds |

**Reasonable verification:** log `getAlgorithm()`, `getProvider().getName()`, and effective `DrbgParameters.Instantiation` in test environments; generate some bytes to confirm API operation; never log real seeds or secrets. Evaluating provider performance or security relies on documentation, guidance, and formal validation, **not** on printing distinct strings as cryptographic proof.

## 15. Practical Selection Guidelines

1. **Need secure bytes for ordinary tokens/secrets:** `new SecureRandom()` followed by `nextBytes(...)` is the clean standard Java choice.
2. **Need DRBG by policy or technical requirement:** choose `getInstance("DRBG", DrbgParameters.instantiation(...))`, checking provider and effective parameters.
3. **Need conditional reseeding:** request `RESEED_ONLY` (or higher) and call `reseed(...)` when justified; never supply weak manual seeds.
4. **Need prediction resistance:** request `PR_AND_RESEED`, verify support, and evaluate entropy/latency costs on calls requesting PR.
5. **Need context separation:** use personalization/additional input for their intended purpose, never as a substitute for entropy.
6. **Need portability across Java runtimes:** never hardcode assumptions about Hash_DRBG, the SUN provider, default strength, or a JDK picking the same algorithm on every OS.
7. **Need repeatability in unit tests:** mock/inject a controlled test source and keep it completely isolated from production secret generation.

## 16. Self-Check Questions

1. Is `SecureRandom` always a DRBG? **No.** It is the CSPRNG API; the provider selects the algorithm.
2. Is `new SecureRandom()` insecure? **No.** It remains a standard cryptographic randomness API; specify `DRBG` only when specifically required.
3. Does `DrbgParameters.instantiation(128, RESEED_ONLY, null)` promise exactly 128-bit strength? **No.** That is a **minimum**; the provider may grant higher.
4. Does a 32-byte token prove the DRBG has 256-bit security strength? **No.** Output length differs from security strength.
5. Does `Capability.NONE` mean the DRBG cannot reseed? **Not necessarily.** It only means reseeding was not **requested**; the effective capability may be higher.
6. Does `setSeed(System.currentTimeMillis()...)` make tokens harder to guess? **No.** A predictable seed can undermine security.
7. Should PR be enabled on every `nextBytes` call? **No.** PR has specific costs and prerequisites and should only be used when explicitly needed.
8. Does `"DRBG"` mean `"Hash_DRBG with SHA-256"` on every JVM? **No.** Hash_DRBG/SHA-256 is the documented default for the **SUN provider**, not a universal standard mandate.
9. Can a personalization string replace the system entropy source? **No.** Its purpose is primarily context separation.
10. Why is `getParameters()` useful? **It reports the effective strength/capability** of the instance when a provider supplies more than requested.

## Official Reference Documentation

- OpenJDK JEP 273 — DRBG-Based SecureRandom Implementations (Java 9): https://openjdk.org/jeps/273
- Oracle Java SE 27 — `java.security.SecureRandom`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/SecureRandom.html
- Oracle Java SE 27 — `java.security.DrbgParameters`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/DrbgParameters.html
- Oracle Java SE 27 — `DrbgParameters.Capability`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/DrbgParameters.Capability.html
- Oracle Java SE 27 — JDK Providers documentation: https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html
- NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators: https://csrc.nist.gov/pubs/sp/800/90/a/r1/final

Key takeaway: **`SecureRandom` provides cryptographic randomness; `"DRBG"` selects an implementation family capable of requesting strength/capability; actual entropy sources and runtime behavior remain the provider's responsibility.** Use `DrbgParameters` to express requirements clearly, inspect effective configuration, and maintain proper lifecycles for tokens and keys.