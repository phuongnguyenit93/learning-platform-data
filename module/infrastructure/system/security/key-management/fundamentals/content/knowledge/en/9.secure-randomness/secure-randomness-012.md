# Testing Randomness Properly: Evaluating Random Sources for Cryptographic Systems

Suppose a Java service uses **`SecureRandom`** to create AES-256 keys, AES-GCM nonces, HMAC keys, and account-recovery tokens. The engineering team generates one million bytes, sees an almost equal ratio of 0 and 1 bits, and declares the generator **cryptographically secure**. That conclusion **has no basis**: a completely predictable sequence can still pass many statistical checks. Conversely, a genuinely secure random source can occasionally yield a sample flagged as anomalous by a statistical test due to natural fluctuation.

**Testing randomness properly** is not finding a single check that returns PASS and certifying security. It requires combining **entropy-source evaluation**, **CSPRNG/DRBG design and state assessment**, **correctly interpreted statistical testing**, **API integration testing**, **nonce/seed governance**, and **operational monitoring**. Each layer answers a distinct question.

In the **Secure randomness** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, random-source quality directly impacts the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**. Even if keys sit inside a KMS/HSM, encrypt via AES-GCM, or sign via ECDSA, key material or cryptographic parameters drawn from a predictable source can break the entire system. This lesson also connects KDFs, symmetric/asymmetric cryptography, digital signatures, envelope encryption, IAM, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **statistical randomness**, **entropy**, **unpredictability**, and **cryptographic security**.
2. Explain the roles of **entropy sources**, **seeds**, **reseeding**, **DRBGs/CSPRNGs**, and **health tests**.
3. Understand the limits of frequency tests, chi-square tests, collision checks, and suites like **NIST SP 800-22**.
4. Write Java 17 *smoke tests* for **`SecureRandom`** without mistaking them for cryptographic security certification.
5. Write **deterministic unit tests** via dependency injection while ensuring production always uses an approved CSPRNG.
6. Specifically test **per-key nonce uniqueness**, tokens, key generation, and multi-instance, fork, and snapshot/restore scenarios.
7. Build checklists for evaluating providers, KMS/HSM, monitoring, and RNG incident response.

## 2. "Random" Has More Than One Meaning

### 2.1. Looking Random Does Not Mean Unpredictable

Consider a program producing a pseudorandom sequence from a **publicly known fixed seed**:

~~~text
seed = 123456789
generator = deterministicNonCryptoPRNG(seed)
sample = generator.nextBytes(1_000_000)

The 0/1 bit frequency may be close to 50/50.
Yet anyone knowing the algorithm and seed can reproduce the entire sample.
=> Never use for generating secret keys.
~~~

Conversely, a fair coin landing heads 16 times in a row still has a non-zero probability. A test failing on a short sample **does not immediately prove** the generator is broken.

### 2.2. Concepts to Distinguish

| Concept | Question it seeks to answer | Limitation |
|---|---|---|
| **Statistical uniformity** | Are values distributed near the expected distribution? | Does not prove the next bit is unpredictable |
| **Independence** | Are there detectable dependencies across samples under a test model? | Does not rule out all hidden structures |
| **Shannon entropy** | What is the average uncertainty of a distribution? | Does not directly prove security against secret guessing |
| **Min-entropy** | How high is the probability of the single most guessable value? | Cannot be reliably measured from a short histogram alone |
| **CSPRNG/DRBG** | Is the generator designed for unpredictable outputs assuming proper seed/state? | Insecure if seed/state leaks or is cloned |
| **Entropy source** | What quality does the physical/environmental source supplying seed material have? | Not automatically strong just because marketed as hardware RNG |
| **Health test** | Can certain forms of source degradation/failure be detected? | Does not prove every security property |

For a discrete random variable \(X\), **min-entropy** is:

\[
H_{\infty}(X)=-\log_2\left(\max_x\Pr[X=x]\right).
\]

A fair bit has **1 bit** of min-entropy. If that bit equals 0 with probability 0.99, min-entropy is drastically lower. In practice, evaluating entropy sources relies on **source modeling, observed raw data, and proper estimation methods**, never taking output bit length and calling it "bits of entropy."

**A 256-bit AES-256 key does not automatically hold 256 bits of entropy.** If built entirely from a seed with only 20 bits of uncertainty, an adversary can brute-force the small seed space instead of \(2^{256}\) keys.

## 3. Architecture of Cryptographic Random Sources

Applications rarely take raw sensor bits and use them directly as keys. Systems typically span several layers:

~~~mermaid
flowchart TD
    E["Entropy source: OS, hardware, or noise source"] --> H["Conditioning and health monitoring per design"]
    H --> S["Seed / entropy input"]
    S --> D["CSPRNG / DRBG with secret state"]
    D --> O["Random bytes returned via API"]
    O --> K["AES/HMAC keys and bearer tokens"]
    O --> N["Nonces, salts where required by policy"]
    O --> P["RSA/EC key generation"]
    D --> R["Reseed per provider rules"]
    H -.-> A["Entropy validation and health tests"]
    D -.-> B["Conformance/self-tests if required"]
    O -.-> C["Statistical smoke checks, not security certification"]
~~~

This is an overview diagram. Operating systems, JVMs, cloud KMSes, and HSMs implement different architectures. In Java, **`SecureRandom` is an API**, not a single algorithm. Security depends on **algorithm, provider, seeding, configuration, versions, and operational environment**.

### 3.1. Seeding and Reseeding

- **Seed** is material initializing or supplementing CSPRNG/DRBG state and must satisfy the entropy requirements of the mechanism and desired security strength.
- **Reseed** injects fresh entropy into state per design. Recovery capability after state compromise depends on the DRBG, reseed timing, and threat model.
- **Timestamps, PIDs, usernames, counters, or memory addresses** are not strong enough entropy sources for cryptographic key creation.
- Manually passing a **predictable seed** into the API does not "boost security"; it cannot replace provider-managed secure initialization/reseeding.

In Java, constructor and **`SecureRandom.setSeed`** behavior depend on the contract/provider; never assume calling it establishes a fresh strong secret seed just because the method was invoked. In high-assurance deployments, verify the exact provider and seeding source per policy.

### 3.2. Relevant Standard Families

| Standard | Role | What must NOT be inferred |
|---|---|---|
| **NIST SP 800-90A** | Standardized **deterministic random bit generator (DRBG)** mechanisms | Picking the right DRBG name guarantees strong underlying entropy |
| **NIST SP 800-90B** | Evaluating **entropy sources**, entropy estimation, and health tests | Bit-checking `SecureRandom` output equals source evaluation |
| **NIST SP 800-90C** | Constructions combining entropy sources and DRBGs | Every app calling the same API name shares identical assurance |
| **NIST SP 800-22** | Suite of **statistical tests** for bit sequences | Passing every statistical check means cryptographic unpredictability |
| **FIPS 140-3** | Cryptographic module validation within a specific scope/config | Any JVM calling `SecureRandom` is automatically FIPS validated |

Never substitute **SP 800-22** results for entropy-source evaluation under **SP 800-90B**, DRBG validation under **SP 800-90A**, or module/config validation under applicable FIPS procedures.

## 4. Layering Tests for the Right Target

| Layer | Question | Appropriate activity | Limitation |
|---|---|---|---|
| **Entropy source** | Do noise sources have proper entropy and health? | Characterization, min-entropy estimates, startup/online health tests | Requires real source modeling and raw data |
| **DRBG / provider** | Are algorithm/state/reseeding and implementation sound? | Provider review, config checks, known-answer tests, conformance | Does not prove runtime state cannot be stolen |
| **Statistical output** | Do output samples deviate visibly from hypotheses? | Monobit, byte histograms, chi-square, runs/serial tests | Has false positives/negatives; does not prove unpredictability |
| **Unit / integration** | Does the app use APIs and contracts properly? | Token length, encoding, key sizes, dependency injection, error handling | Does not prove provider entropy quality |
| **Nonce uniqueness** | Can nonces repeat under the **same key** across concurrency/restarts? | Test counter allocation, failovers, rollbacks, invocation limits | Unique nonces do not imply strong key material |
| **Operations** | Did sources/providers change or emit unexpected errors? | Inventory, health alerts, auditing, change management | Never log raw secrets to prove RNG quality |

**Passing multiple checks** reinforces confidence within each scope, yet cannot be summed into a security certification if threat models and foundational assumptions remain unverified.

## 5. Statistical Testing: Interpreting Through Probability Models

### 5.1. Monobit Frequency Test

For \(n\) independent uniformly distributed bits, the count of 1 bits has mean \(n/2\) and standard deviation:

\[
\sigma=\sqrt{n\cdot0.5\cdot(1-0.5)}=\sqrt{n/4}.
\]

For **1 MiB = 1,048,576 bytes = 8,388,608 bits**, the expected count is **4,194,304 one-bits** with a standard deviation of roughly **1,448 bits** under the reference model. Real samples rarely hit exactly 50%: fluctuation around 50% is normal.

Never write a rule requiring "exactly half the bits must be 1." A sound check specifies **null hypothesis, sample size, tolerance, and significance level** up front.

### 5.2. Byte Histogram and Chi-Square

For \(N\) independent uniform bytes over 256 values, the expected frequency per byte value is \(E=N/256\). One statistic is:

\[
\chi^2=\sum_{i=0}^{255}\frac{(O_i-E)^2}{E},
\]

where \(O_i\) is the observed count of byte value \(i\). When approximation assumptions hold, this maps to a chi-square distribution with **255 degrees of freedom**. Even so, a reasonable-looking chi-square value **does not prove a sequence is unpredictable** or backed by secure state.

### 5.3. Runs, Serial Correlation, and Multiple Tests

Other checks inspect consecutive bit run lengths, positional correlation, sub-pattern distributions, or longer-range structure. **NIST SP 800-22**, **TestU01**, and **PractRand** can surface statistical bias signals when properly applied. They cannot replace cryptographic analysis.

Remember:

1. **A p-value is not the probability the generator is secure**; it is computed under the null hypothesis and test model.
2. A sound generator can still trigger **false positives** at chosen thresholds.
3. Passing tests does not prove absence of weak seeds, backdoors, state predictability, or side channels.
4. Running hundreds of tests raises the odds of seeing at least one false positive; interpret **multiple testing** properly.
5. Never re-generate samples until one "PASSes," as cherry-picking invalidates the statistical test.
6. Sample sizes, sampling methods, test counts, and acceptance criteria must be locked **before** inspecting outputs.

### 5.4. Seeing No Collisions Is Not Proof of Uniqueness

For independent uniform draws over a \(2^b\) space, the probability of at least one collision after \(q\) draws, when small, is **approximately**:

\[
\Pr[\text{collision}]\approx\frac{q(q-1)}{2^{b+1}}.
\]

For example, **96-bit** random AES-GCM nonces see collision odds rise with the square of total encryptions under **the same key**. Observing zero collisions across 1,000 samples is expected; it proves nothing about safety across billions of invocations.

A durable, non-colliding per-key counter allocator provides a **structural uniqueness argument**. That is a different discipline from statistically checking a random generator.

## 6. Java 17 Example: Statistical Smoke Test for SecureRandom

The example below only catches **extremely obvious distributional flaws**—it is strictly **not certification of entropy or CSPRNG security**. It draws a **1 MiB** sample, counts 1 bits, computes byte chi-square across 256 values, and prints the algorithm/provider name to aid configuration review.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;

public final class SecureRandomSmokeTest {
    private static final int SAMPLE_BYTES = 1 << 20; // 1 MiB

    public static void main(String[] args) {
        SecureRandom random = new SecureRandom();
        byte[] sample = new byte[SAMPLE_BYTES];
        random.nextBytes(sample);

        long oneBits = 0;
        int[] counts = new int[256];
        for (byte value : sample) {
            int unsigned = value & 0xFF;
            counts[unsigned]++;
            oneBits += Integer.bitCount(unsigned);
        }

        double bitCount = sample.length * 8.0;
        double expected = bitCount / 2.0;
        double stdDev = Math.sqrt(bitCount / 4.0);
        double z = (oneBits - expected) / stdDev;

        double expectedByteCount = sample.length / 256.0;
        double chiSquare = 0.0;
        for (int observed : counts) {
            double diff = observed - expectedByteCount;
            chiSquare += diff * diff / expectedByteCount;
        }

        System.out.println("Algorithm: " + random.getAlgorithm());
        System.out.println("Provider : " + random.getProvider().getName());
        System.out.println("Samples  : " + sample.length + " bytes");
        System.out.printf("Fraction of 1 bits: %.6f%n", oneBits / bitCount);
        System.out.printf("Monobit z-score   : %.3f%n", z);
        System.out.printf("Byte chi-square   : %.3f%n", chiSquare);

        // Very wide threshold solely to flag catastrophic frequency anomalies.
        // PASS does NOT mean secure or certified.
        try {
            if (Math.abs(z) > 8.0) {
                throw new AssertionError("Severe frequency anomaly");
            }
        } finally {
            Arrays.fill(sample, (byte) 0);
        }
    }
}
~~~

Save as **`SecureRandomSmokeTest.java`** and run on JDK 17+:

~~~bash
javac SecureRandomSmokeTest.java
java SecureRandomSmokeTest
~~~

An **illustrative-only** output:

~~~text
Algorithm: DRBG
Provider : SUN
Samples  : 1048576 bytes
Fraction of 1 bits: 0.500131
Monobit z-score   : 0.758
Byte chi-square   : 247.510
~~~

Actual algorithm/provider names and numbers vary across OS/JDK/provider. This result **shows only that the current sample exhibited no severe frequency skew under this check**. Never use it to claim **min-entropy = 256 bits**, unpredictability, or FIPS compliance.

### 6.1. When Deeper Testing Is Required

- Define hypotheses, sample sizes, significance levels, and test counts before data collection.
- Verify applicability conditions, data grouping, and theoretical limits of each test.
- Keep **test output samples** distinct from production keys/tokens; never log real secrets for analysis convenience.
- Test across multiple states: startup, long uptime, high load, reseeds, restarts, failovers, snapshots/restores.
- Account for **multiple testing**; never cherry-pick passing runs while discarding failing ones.
- Review **conformance, providers, and entropy sources**, because output statistics are merely supporting data.

## 7. Testing Entropy Sources and Health Tests

**Entropy-source validation** differs from counting 1 bits on `SecureRandom` output. A degraded entropy source can still feed seeds that let a DRBG emit uniform-looking output for a time. You must evaluate **noise sources**, conditioning, entropy estimation, and hardware/software faults at the right layer.

### 7.1. Two Common Health Tests in NIST SP 800-90B

| Health test | Principle | Example defect caught | Limitation |
|---|---|---|---|
| **Repetition Count Test (RCT)** | Detects a raw source value repeating consecutively for too long | Noise source stuck at one value | Does not catch all predictable patterns |
| **Adaptive Proportion Test (APT)** | Tracks how often one value appears inside a sample window | One value occurring at excessive proportion | Does not substitute for full entropy analysis |

Thresholds for these tests must be derived from **source modeling, entropy estimates, and standard criteria**—you cannot pull numbers off `SecureRandom` outputs and claim "SP 800-90B RCT/APT implemented." Dedicated sources may require **startup, continuous, and on-demand tests** per applicable design.

When using an HSM or KMS, applications usually lack direct access to raw noise sources. Instead, inspect **evaluation docs, health statuses, configs, limits, and provider error behavior**, while still testing application-level nonce allocation, key versioning, and IAM controls.

### 7.2. Handling Health Alerts

Procedures must clarify: which component failed, alert confidence, whether to halt new secret generation, whether an approved independent fallback exists, which time window/keys may be affected, who authorizes recovery, and which audit evidence is saved. **Never silently fall back to `java.util.Random` or predictable seeds** just to "keep the service alive."

## 8. Proper Unit Testing: Real Randomness Need Not Return Fixed Results

An easy-to-write but misguided unit test:

~~~java
SecureRandom rng = new SecureRandom();
byte[] tokenBytes = new byte[32];
rng.nextBytes(tokenBytes);
// WRONG: assertArrayEquals(expectedFixedBytes, tokenBytes);
~~~

Production CSPRNG outputs are designed to be **unpredictable**. You cannot build reliable tests by expecting fixed byte sequences. What should be tested is **the contract of code consuming random bytes**: length, encoding, argument validation, formatting, permissions, error handling, and ensuring secrets stay out of logs.

To test deterministic logic, use **dependency injection** with a fake random source. Fakes must live strictly in **test source sets**, never configured as production fallbacks.

### 8.1. Java 17: Token Generator with Production and Fake Sources

The code below illustrates **32-byte** tokens encoded as **unpadded Base64URL**. **`SecureRandomSource`** runs in production; **`FixedSequenceSource`** is intentionally predictable to verify logic.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class TokenGeneratorDesign {
    @FunctionalInterface
    interface RandomBytes {
        void fill(byte[] destination);
    }

    static final class SecureRandomSource implements RandomBytes {
        private final SecureRandom rng = new SecureRandom();

        @Override
        public void fill(byte[] destination) {
            rng.nextBytes(destination);
        }
    }

    // Fake strictly for unit tests; never use in production.
    static final class FixedSequenceSource implements RandomBytes {
        private int next = 0;

        @Override
        public void fill(byte[] destination) {
            for (int i = 0; i < destination.length; i++) {
                destination[i] = (byte) (next++);
            }
        }
    }

    static final class TokenGenerator {
        private final RandomBytes random;

        TokenGenerator(RandomBytes random) {
            this.random = java.util.Objects.requireNonNull(random);
        }

        String newToken() {
            byte[] bytes = new byte[32];
            try {
                random.fill(bytes);
                return Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes);
            } finally {
                Arrays.fill(bytes, (byte) 0);
            }
        }
    }

    public static void main(String[] args) {
        TokenGenerator forTest =
                new TokenGenerator(new FixedSequenceSource());

        String first = forTest.newToken();
        String second = forTest.newToken();
        if (first.length() != 43 || second.length() != 43) {
            throw new AssertionError("Wrong Base64URL length");
        }
        if (first.equals(second)) {
            throw new AssertionError("Fake source did not advance");
        }
        if (Base64.getUrlDecoder().decode(first).length != 32) {
            throw new AssertionError("Token does not encode 32 bytes");
        }
        System.out.println("Token contract tests passed");

        // Production wiring MUST use SecureRandomSource.
        TokenGenerator forProduction =
                new TokenGenerator(new SecureRandomSource());
        String token = forProduction.newToken();
        System.out.println("Production token length: " + token.length());
        // Never log the production token itself: it is a bearer credential.
    }
}
~~~

Save as **`TokenGeneratorDesign.java`**:

~~~bash
javac TokenGeneratorDesign.java
java TokenGeneratorDesign
~~~

Expected output:

~~~text
Token contract tests passed
Production token length: 43
~~~

**The fake here has zero security entropy.** To ensure fakes never reach production, keep them in test sources, exclude them from deployment artifacts, and verify dependency wiring via integration/configuration tests. Combining both sources in one file **is solely to illustrate the difference**; real implementations must separate them.

### 8.2. Recommended Test Matrix for Tokens

| Test type | Fit for CI? | Reason |
|---|---|---|
| Byte length and Base64URL format | **Yes** | Completely deterministic check |
| Decoded token yields exact byte count | **Yes** | Verifies serialization |
| Errors from random source handled explicitly | **Yes** | Prevents fallback to weak, empty, or fixed values |
| Expiry, scope, and revocation rules | **Yes** | Verifies business security logic |
| Small sample of two tokens do not collide | **Optional**, smoke check only | Does not prove unpredictability; avoid overclaiming |
| Real token equals one fixed string | **No** | Contradicts CSPRNG goal |
| Algorithm/provider is on allowlist | **Yes**, via integration test | Matches actual runtime config |
| Running SP 800-22 on every token request | **No** | Unsuitable overhead and invalid conclusion |

**Note:** Although the token byte array is cleared best-effort after building the `String`, **the returned token `String` stays on the heap until unreferenced/GC'd**. For credential tokens, manage lifetime, logging, and storage separately; wiping the raw array does not wipe the `String`.

## 9. Selecting and Verifying SecureRandom in Java

### 9.1. Do Not Use Non-Cryptographic PRNGs for Secrets

| API | Designed for | Keys / tokens / secrets? |
|---|---|---|
| **`java.util.Random`** | General-purpose PRNG, simulations, reproducible seeded code | **No** |
| **`ThreadLocalRandom`** | High-throughput concurrent PRNG | **No** |
| **`SplittableRandom`** | Splitting pseudorandom streams for parallel computation | **No** |
| **`SecureRandom`** | Provider-backed cryptographic random API | **Yes**, when provider/config aligns with policy |

To generate key material, use **`KeyGenerator`**, **`KeyPairGenerator`**, or **`GenerateDataKey`** per library/provider and policy, rather than assembling key bits manually outside algorithm contracts.

Example using a CSPRNG for a temporary secret buffer in Java 17:

~~~java
import java.security.SecureRandom;
import java.util.Arrays;

public final class GenerateSecretBytes {
    public static void main(String[] args) {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        try {
            rng.nextBytes(secret);
            System.out.println("Generated length: " + secret.length);
            // Hand secret to authorized component; never print raw bytes.
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }
}
~~~

This is an API example, not a full key production/rotation workflow. **`Arrays.fill`** wipes only the array itself, not guaranteeing destruction of copies inside providers or the JVM.

### 9.2. Verifying Providers in the Exact Environment

A deployment workflow should:

1. **Inventory** selected algorithms and providers, JDK/OS versions, and security configs.
2. **Verify assurance requirements** of providers against threat models, regulations, and organizational policies.
3. **Check production runtimes**, not only developer laptops: security properties and native providers can differ.
4. **Assess low-entropy blocking risks**, initialization timing, and throughput under load.
5. **Fail closed per policy** if no approved provider is available; never fall back to **`Random`**.
6. **Track and review upgrades** to JDKs, providers, HSM firmware, and OSes since they can change entropy/reseed paths.

**`SecureRandom.getInstanceStrong()`** picks an algorithm per **`securerandom.strongAlgorithms`** and may exhibit blocking/performance differences across platforms. It **is not automatically the best choice on every request**. Never place it on latency-sensitive paths without testing on target hardware.

**`SecureRandom.setSeed`** likewise is not a substitute for OS seeding via timestamps/PIDs while expecting security. For specific DRBG configs, use only parameters/reseed mechanisms matching the provider's contract.

### 9.3. FIPS and HSM

If a project requires **FIPS 140-3**, verify the exact **module, version, configuration, and operational environment** within validation scope. Calling an API named `SecureRandom` or using hardware marketed as secure **does not prove the application is FIPS validated**.

HSMs can integrate entropy sources and DRBGs alongside self-tests and health monitoring. Applications must verify **module/provider evidence and contract compliance**, while still testing nonce allocation, key version selection, and IAM enforcement at the application layer.

## 10. Testing by Randomness Purpose

### 10.1. Generating AES, HMAC, RSA, and EC Keys

Secret keys need **unpredictability**, not merely "looking uniform." A histogram of 32 key bytes cannot prove 256 bits of entropy. Use vetted CSPRNGs and key generation APIs, and protect seeds/state, key material, access permissions, and key operations.

For **ECDSA**, the secret signing nonce (*k*) must be generated/managed per scheme. If **k repeats or is predictable**, the private signing key can be recovered. Some ECDSA profiles use standard deterministic nonces to avoid per-signature fresh randomness, yet **the initial private key must still be securely generated**. **Ed25519** also follows a standard deterministic signing flow; that never permits generating private keys from weak seeds.

For **RSA**, use `KeyPairGenerator`/trusted providers with policy parameters; never generate primes from seeds containing timestamps or counters.

### 10.2. AES-GCM Nonces: Prioritize Uniqueness

AES-GCM typically uses 96-bit nonces. The vital invariant is **never reusing the same nonce with the same AES key**. A strong random source only reduces collision odds under random nonces—**it does not make collision probability zero**.

~~~mermaid
flowchart TD
    K["One AES-GCM DEK"] --> Q{"How to allocate nonces?"}
    Q --> R["96-bit random from CSPRNG"]
    Q --> C["Unique prefix + durable counter"]
    R --> L["Cap total invocations system-wide / per DEK"]
    C --> S["Assign prefixes, persist state, handle failover & rollover"]
    L --> E["Encrypt with fresh nonce, proper AAD and tag"]
    S --> E
~~~

Critical tests:

- **Multi-instance:** do instances share a DEK and generate overlapping prefixes/counters?
- **Restart/snapshot:** can counters or DRBG state roll back into spent ranges?
- **Retries:** **re-encrypting** under the same DEK must use a fresh nonce; returning **the exact stored ciphertext** for an idempotent retry is distinct.
- **Counter overflow:** are wrap-arounds or out-of-spec ranges blocked?
- **Usage limits:** are total encryptions per **DEK** tracked and rotated on schedule?
- **Metadata:** are nonce, tag, key ID/version, and decryption metadata saved per record?

Never test 1,000 nonces for no duplicates as a substitute for structural uniqueness proofs or probabilistic bounds at production scale. Notably, **AES-256 cannot rescue nonce reuse**.

### 10.3. Salts, KDFs, and Password Hashing

- **Password salts** are typically random, distinct per password verifier. Salts **are not secrets**, yet must be stored accurately alongside verifiers and **Argon2id/scrypt/PBKDF2** parameters per policy.
- **HKDF salts** serve Extract; using random or structured salts follows protocol specs. Re-deriving the exact same key requires matching **IKM, salt, info, and KDF/version**.
- **HKDF does not increase entropy of weak passwords.** Deriving 32 bytes from a guessable seed never delivers 256-bit security.
- **Salts** and **nonces/IVs** have distinct security rules. Never replace GCM nonce discipline with advice like "just generate 12 random bytes and you're fine forever."

### 10.4. Tokens, OTPs, and Bounded Numbers

Bearer tokens need **unpredictability** plus **scope, expiry, revocation, rate limits, and secure storage/transport**. Even high-entropy random tokens can leak via logs, URLs, `Referer` headers, or database read breaches.

**6-digit OTPs** span at most **one million possibilities**; using a CSPRNG does not turn them into 256-bit secrets. Enforce attempt caps, short lifetimes, and session/user binding.

When sampling within a range not a power of two, **`randomByte % bound`** introduces **modulo bias**. Use bounded sampling APIs like **`SecureRandom.nextInt(bound)`** to avoid skew from naive remainder math.

**UUID v4** offers ~**122 random bits** when generated properly (other bits mark version/variant). UUIDs suit many ID tasks, yet not all UUID variants are random tokens; when used as credentials, still evaluate threat model, TTL, and authorization.

## 11. Forks, VM Snapshots, and Multi-Instance Systems: Bugs Histograms Miss

Suppose two VMs are cloned while holding identical CSPRNG state and continue emitting values without reseeding/snapshot handling. Each stream individually **can show a spotless distribution**, yet both VMs emit identical keys/tokens/nonces. That illustrates why inspecting output distributions alone fails.

Not every OS/JVM/provider has clone-state bugs: many implementations handle forks, VM generation IDs, or reseeding. What you must do is **verify the environment's actual guarantees and behavior**, neither assuming safety nor assuming failure blindly.

Test scenarios to include:

1. **Cold boot:** is the entropy source ready before issuing the first key?
2. **Simultaneous startup:** does the container image accidentally embed fixed seeds/state?
3. **VM snapshot/restore:** do generators or nonce counters revert to spent state?
4. **Fork/process clone:** how does the provider reinitialize state?
5. **Failover and network partitions:** can two nodes sharing a DEK issue overlapping nonces?
6. **Upgrades:** do OS/JDK/provider upgrades alter seeding/DRBG behavior or API policies?
7. **Health failures:** are new key issuances halted with clear audit records?

**Never log raw RNG streams or production keys to compare across instances.** If parallel checks are needed, collect dedicated governed test samples and log metadata instead of secrets.

## 12. KMS/HSM, Key Lifecycle, and Randomness Auditing

A properly generated random DEK can still leak in logs or remain used after nonce space becomes risky. A properly generated private key can still be abused by an account holding `Sign` permissions. Therefore randomness quality is one part of **key management**, never a replacement for other controls.

~~~mermaid
flowchart TD
    E["Approved entropy source / RNG"] --> G["KeyGen, GenerateDataKey, or nonce allocation"]
    G --> I["Register keyId, version, owner, purpose"]
    I --> U["Use per IAM, algorithm, and limits"]
    U --> A["Audit and monitor provider, health, key usage"]
    A --> Q{"Incident or rotation due?"}
    Q -->|"No"| U
    Q -->|"Yes"| D["Investigate and halt new issuance if severe risk"]
    D --> R["Remediate source/provider, replace keys"]
    R --> M["Re-encrypt / revoke / migrate keys as needed"]
    M --> X["Verify recovery then destroy per policy"]
~~~

| Stage | Risk | Control |
|---|---|---|
| **Generation** | Low seed/entropy, misconfigured DRBG | Provider assurance, health tests, source review |
| **Provisioning** | Seeds/keys cloned across environments | Key ID/version, env isolation, no hardcoded secrets |
| **Storage** | Keys/seeds in logs, backups, or dumps | KMS/HSM, wrapping, access policies, redaction |
| **Use** | GCM nonce collisions, flawed ECDSA `k`, weak tokens | Right algorithms, nonce strategy, key usage limits |
| **Audit** | Unknown which provider or key was affected | Log metadata, status, actor, operation, outcome |
| **Rotation** | Continuing to encrypt with suspect keys | Swap key versions, usage caps, migration |
| **Revocation** | Decrypt/Sign rights or issued tokens stay active | IAM, disable keys, token revocation, cache invalidation |
| **Destruction** | Destroying keys while old backups/ciphertexts need them | Restore tests, dependency checks, approval workflow |

### 12.1. When an RNG Is Suspected Faulty, Are All Keys Unsafe?

**Do not conclude without scoping.** Distinguish:

- **One statistical test fails:** could be a false positive, sampling error, or real anomaly; investigate.
- **Entropy source health test reports severe fault:** may require halting new secret generation and following device/provider procedures.
- **Evidence of predictable or cloned seed/state:** keys/tokens/nonces issued during the impacted window may need revocation and replacement.
- **Keys created earlier from an independent source:** may be unaffected in entropy, yet still review permissions and usage history.

If **AES-GCM nonce reuse occurred**, **rewrapping the DEK with a new KEK does not fix the aftermath**; evaluate replacing the DEK and re-encrypting impacted data. If a **private signing key is weak**, rotate/revoke and assess potentially forged signatures. If **tokens are guessable**, revoke tokens, inspect access logs, and run incident response.

### 12.2. How to Log Properly

Log **provider/algorithm, JDK version, health status, key ID/version, call counts, principal, operation, timestamps, errors, and correlation IDs** per policy. **Never log raw seeds/state, key material, plaintext DEKs, private keys, bearer tokens, or passwords.** When raw statistical test data is needed, generate it from an isolated test source and govern that data.

## 13. Architectural Scenario: Auth Service and Customer Data Service

A system has an **Auth Service**, **Customer Data Service**, **KMS**, and multiple container replicas. Goals: issue unpredictable tokens, encrypt records with AES-GCM, scale without nonce reuse, and retain operational evidence.

**Testing and deployment plan:**

1. **Providers:** specify approved `SecureRandom`/KMS/HSM. Never bake fixed seeds into images, never fall back to `Random` on init error.
2. **Token tests:** unit test with fakes for length, Base64URL, expiry, and error paths; integration test real providers, formats, and policies without inferring entropy from histograms.
3. **Token operations:** never log bearer tokens, bind principal/scope/expiry, enforce rate limits and revocation.
4. **DEK generation:** use KMS `GenerateDataKey` or an approved `KeyGenerator`. Keep plaintext DEKs short-lived; manage KEKs per policy.
5. **AES-GCM:** pick random nonces with total invocation caps or distributed structured nonces; test restarts, retries, backfills, snapshots, and counter rollovers.
6. **AAD and authorization:** bind tenant/record/version into AAD and verify permissions before decrypting. Good RNGs do not replace IAM and AEAD verification.
7. **Auditing:** track key ID/version, provider, actions, health alerts, and usage limits. Keep key material out of traces.
8. **Incident response:** on RNG/provider anomalies, halt new secret issuance if warranted, scope affected keys/tokens/nonces, rotate/revoke/re-encrypt, and verify recovery.

Remember there are **two distinct test targets**: (a) **the random source/mechanism** and (b) **the application consuming randomness per cryptographic contract**. A PASS on one does not dismiss risks in the other.

## 14. Misconceptions to Avoid

| Misconception | Issue | Right approach |
|---|---|---|
| "A 1-bit ratio near 50% is enough" | Predictable sequences can also be balanced | Assess entropy/DRBG/state; use statistics as supplement |
| "Passing SP 800-22 means the CSPRNG is certified" | Statistical tests do not prove unpredictability | Assess proper standards and providers |
| "One small p-value guarantees the RNG is broken" | False positives and sampling variance occur | Investigate under a defined test plan |
| "Zero collisions in 1,000 nonces means collisions are impossible" | Sample far too small relative to production volume | Analyze uniqueness/probabilities/limits per key |
| "Timestamp/PID is a strong enough seed" | Predictable or colliding | Use proper entropy sources/providers |
| "Use `Random` so production is easier to test" | Predictable secrets | Fakes in tests, CSPRNG in production |
| "Hardcoding a seed in images makes every host consistent" | State/streams can be cloned | Never bake seeds/secrets; test fork/restore |
| "`getInstanceStrong()` always has the best latency and traits" | Depends on provider and environment | Measure in real target runtime |
| "`randomByte % n` is always uniform" | Introduces **modulo bias** when not evenly divisible | Proper bounded sampling |
| "AES-GCM nonce is fixed, yet AES-256 is strong enough" | Nonce reuse breaks confidentiality/integrity | Non-repeating nonces per key |
| "Any UUID is a secret token" | Version/source and policies can vary | Use dedicated token generator/entropy policy |
| "Log all sample tokens to debug RNG" | Testing itself leaks credentials | Isolate test samples; log metadata and metrics |
| "Passing a CSPRNG smoke test means FIPS validated" | Validation applies to specific module/config | Inspect exact certification evidence |

## 15. Pre-Production Checklist for Secure Randomness

1. **Purpose:** Which values need unpredictability (keys/tokens), which need uniqueness (nonces/counters), and which are just simulations?
2. **Providers:** Are JDK name/version, algorithms, and KMS/HSM configurations inventoried and evaluated per policy?
3. **Entropy:** Are sources, seeding/reseeding, health monitoring, and startup conditions verified?
4. **Statistical testing:** Are hypotheses, sample sizes, significance levels, and false-positive interpretations defined?
5. **No overclaiming:** Passing frequency/chi-square checks is never treated as proof of cryptographic security.
6. **Unit tests:** Do tests use isolated fakes with no path for production to fall back to non-crypto sources?
7. **Key generation:** Do `KeyGenerator`/`KeyPairGenerator`/`GenerateDataKey` use secure sources and valid parameters?
8. **AES-GCM:** Are nonces unique per DEK across concurrency, retries, restarts, snapshots, and rotations?
9. **Tokens:** Adequate length per threat model, scoped, time-limited, revocable, rate-limited, and never logged?
10. **KDFs/passwords:** Are salts, IVs, seeds, IKMs, and derived keys properly distinguished per algorithm?
11. **Monitoring:** Are alerts configured for RNG/entropy failures or unexpected provider shifts?
12. **Incident response:** Can you halt secret issuance, scope impact, and rotate/revoke/re-encrypt?
13. **Auditing:** Are configuration and action evidence preserved without leaking seeds/keys/tokens?
14. **Standards:** If SP 800-90A/B/C or FIPS 140-3 applies, is compliance backed by scoped evidence rather than test output alone?

### Self-Check Questions

**Q1.** A generator seeded with a constant passes multiple frequency checks. Can it generate AES keys?

**Answer:** **No.** Anyone knowing the seed/algorithm can recreate the sequence; looking uniform does not replace unpredictability.

**Q2.** A `SecureRandom` sample has 49.9% 1-bits. Can you deduce it has 256 bits of entropy?

**Answer:** **No.** Bit frequency is a statistical property of the sample, not an entropy estimate of the source or proof of a secure DRBG.

**Q3.** Can a good CSPRNG yield a small p-value on one test?

**Answer:** **Yes.** Statistical tests have false-positive rates, especially when running many checks. Interpret according to model and thresholds.

**Q4.** Why should you not assert `SecureRandom` output equals a fixed byte string?

**Answer:** Real outputs must be unpredictable. Test logic using dependency injection and test fakes without changing production sources.

**Q5.** Does a 96-bit nonce drawn from `SecureRandom` guarantee AES-GCM never collides?

**Answer:** **No.** That allocation carries collision probability; compute over **total encryptions under the same DEK**, cap usages, or use a structured uniqueness design.

**Q6.** Are RCT/APT under SP 800-90B equivalent to counting bits on Java `SecureRandom` output?

**Answer:** **No.** They apply to entropy-source health monitoring under standard models and rules, not arbitrary output statistical tests.

**Q7.** Does a 6-digit OTP generated from a CSPRNG provide 256-bit security?

**Answer:** **No.** The code space is only ~1 million possibilities. Require expiration, rate limits, and attempt caps.

**Q8.** Two cloned VMs share identical DRBG state and emit the same sequence. Will a histogram on each VM reliably catch it?

**Answer:** **No.** Each stream individually can still appear uniform. Verify clone/reseed handling and cross-instance independence.

**Q9.** When a DEK may have been created from a weak seed source, is rewrapping that DEK under a new KEK enough?

**Answer:** **No.** Rewrapping does not improve the unpredictability of the DEK itself. Evaluate replacing the DEK, re-encrypting data, and responding within the impact scope.

**Core takeaway:** **Testing randomness properly** combines **evaluated entropy sources, trusted DRBGs/CSPRNGs, bounded statistical testing, application-logic testing, nonce management, and secure operations**. A "random-looking" sequence does not prove secrets are unpredictable. With Java and KMS/HSM, randomness quality must be governed as part of **key lifecycle, IAM, auditing, rotation, and incident response**.
