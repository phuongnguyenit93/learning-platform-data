# Randomness source selection

## 1. The randomness source is part of recovery authorization

In account recovery, many values serve as proof for granting a sensitive privilege: password reset tokens, backup codes, verification challenges, recovery grants, or temporary secrets for a recovery session. If an attacker can predict them, all downstream checks may behave completely correctly and the account will still be compromised.

**Randomness source selection** is choosing a random number generation source suited to the security objectives and operating environment. The goal is not merely to produce strings that look unreadable, but to make it infeasible for an unauthorized party to predict the value at viable cost.

For example, a token generated like this is still dangerous:

```text
token = SHA-256(account_id || current_time_millis)
```

The hash produces a string that visually looks hard to guess, but the input may lie within a small set that an attacker can test on their own. Base64-encoding it, adding a secret prefix in source code, or hashing for additional rounds cannot by itself fix a weak input source.

Conversely, a token generated with a good cryptographic source still needs to be bound to the account, recovery flow, and purpose, have an expiration, be stored securely, and be single-use. Strong randomness protects unpredictability; it does not by itself produce a valid identity verification decision.

## 2. Distinguishing entropy, CSPRNG, and representation

### 2.1. Entropy is not character count

Entropy describes the uncertainty of a source from the perspective of a party trying to predict it. A long string does not equal high entropy.

| Generation method | External appearance | Key takeaway |
| --- | --- | --- |
| Timestamp converted to hex | May be long | The time window may be predictable |
| Hashed counter | May look very random | The input space may still be easy to enumerate |
| Uniformly generated six-digit code | Easy to enter | Only one million possibilities |
| 32 bytes from an appropriate CSPRNG | Can be encoded into a long token | Has a large output space, though still depends on source quality and generator state |

A base64url string representing 32 bytes can be 43 characters long when padding is omitted. Do not multiply 43 by 8 and conclude there are 344 bits of randomness. That is only an encoding representation of 256 bits of output data.

Similarly, taking 8 random bytes and printing them as a long string or hashing them into 32 bytes does not turn them into a secret with 256 bits of uncertainty.

### 2.2. A CSPRNG expands a securely initialized state

A CSPRNG is a pseudorandom number generator designed for cryptographic goals. It produces output from internal state, with appropriate resistance to prediction, and must be initialized with sufficient entropy. The entropy source, generator algorithm, and protection of its state all matter.

[RFC 4086 on randomness for security](https://www.rfc-editor.org/rfc/rfc4086.html) explains that a complex algorithm cannot rescue a seed drawn from a predictable space. Therefore, applications should use mechanisms provided by the platform rather than inventing a randomness source by combining clocks, process IDs, and environment data.

```text
Platform entropy source
        ↓
Managed cryptographic generator
        ↓
Random bytes for the token
        ↓
Application token representation and lifecycle
```

The number of output bits is not proof that the algorithm or seed provides the same level of assurance. For example, requesting 256 output bits does not by itself prove the entire generator configuration achieves 256-bit security strength.

## 3. Identifying which values require a cryptographic source

| Value in the system | Primary requirement | Selection approach |
| --- | --- | --- |
| Recovery token or recovery grant | Unpredictable and sufficiently long | Bytes from an appropriate CSPRNG |
| Short OTP | Uniform distribution across the code domain | CSPRNG paired with attempt limits and expiration |
| Backup code | Unpredictable, single-use secret | CSPRNG; clearly defined format and entropy |
| Anti-replay challenge | Fresh, unpredictable when required by the protocol | Protocol's source and rules |
| HMAC key or encryption key | Meets algorithm and key lifecycle requirements | Library/provider key generation API or appropriate key service |
| Internal sorting ID, random number for UI | May only require distribution or uniqueness | Do not treat the ID itself as an authorization-granting secret |

Some protocols require a nonce unique per key, some require an unpredictable challenge, and some cases require both. Do not apply a blanket "just use random" rule to every cryptographic IV or nonce; follow the requirements of the specific algorithm and protocol.

For recovery operations, issue a fresh random value for each purpose. Do not take a single token and slice segments of it to use as an email code, a challenge, and a password reset authorization. Exposing one part must not create an exploitable relationship with other privileges.

## 4. Choosing a source in Java

For recovery secrets in Java, use cryptographic APIs instead of generators intended for simulation or general performance.

| API or approach | Use for generating recovery secrets? | Reason |
| --- | --- | --- |
| `Math.random()` | No | Lacks the required security contract |
| `Random`, `ThreadLocalRandom`, `SplittableRandom` | No | Not an option for cryptographic secrets |
| Counter, timestamp, or account data | No | Can be guessed or inferred |
| `SecureRandom` with an appropriate provider | Yes | Dedicated API for cryptographic randomness |
| Managed key generation service | Depends on value type | Suitable when dedicated keys and management policies are required |

[OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#secure-random-number-generation) distinguishes ordinary generators from sources intended for security functions and lists `SecureRandom` for Java.

A variable's type does not replace the actual generator type. A dependency accepting `RandomGenerator` can be assigned many different implementations; ensure the secret-generation path actually receives an approved cryptographic source.

Do not use the high speed of an ordinary generator as a reason to use it for tokens. If the recovery path is overloaded, apply rate limiting and adjust the architecture; do not degrade randomness source quality to preserve throughput.

## 5. Examples of generating tokens and numeric codes

The following example focuses on generating secrets and does not implement a full recovery service:

```java
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Locale;

public final class RecoverySecrets {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder TOKEN_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private RecoverySecrets() {
    }

    public static String newRecoveryToken() {
        byte[] secret = new byte[32];
        RANDOM.nextBytes(secret);
        return TOKEN_ENCODER.encodeToString(secret);
    }

    public static String newSixDigitCode() {
        int value = RANDOM.nextInt(1_000_000);
        return String.format(Locale.ROOT, "%06d", value);
    }
}
```

Java provides a mechanism to automatically obtain a seed from the implementation's source when needed; `nextBytes` fills the array with random bytes. `SecureRandom` supports use from multiple threads. See [Java API: SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html).

In this example:

- 32 bytes is an illustrative choice for a long random token, not a universal rule for every protocol.
- Base64url serves transport and representation; it does not encrypt the secret and does not increase entropy.
- A six-digit code remains a small-space secret even when generated from a good source.
- The output must enter the token lifecycle: storing a secure verifier, binding context, expiration, and atomic consumption.
- Secret strings must not be placed in logs or responses outside the designed issuance channel.

Reusing a single instance in the example avoids creating a new secret-generation configuration at every call site. If the system requires a specific provider or configuration, centralize that choice in a dedicated component rather than letting each endpoint decide on its own.

### 5.1. Do not use arbitrary modulo to select characters or digits

An example not to copy:

```java
int digit = (randomByte & 0xff) % 10;
```

A byte has 256 values, which is not evenly divisible by 10. Remainders from 0 to 5 have more input values than remainders from 6 to 9. The output is biased even when the initial byte is uniformly generated.

Use a bounded integer selection API such as `nextInt(bound)`, or a rejection sampling mechanism provided by the library. Do not take the absolute value of a random integer and apply modulo; the minimum value of the integer type also has a special edge case when taking its absolute value.

If selecting characters from an alphabet, also avoid modulo bias. A simple approach for tokens that do not need manual entry is to generate bytes and encode them in a fixed format.

## 6. Do not weaken the source with self-created seeds

A bug that looks correct on the surface:

```java
SecureRandom random = new SecureRandom();
random.setSeed(System.currentTimeMillis());
```

The clock is not secret entropy. Similarly, account IDs, process IDs, hostnames, or constants in configuration should not be used as a seed in place of the provider's mechanism.

According to the [JCA Reference Guide on seeding](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html), caller-supplied seeds and implementation-acquired entropy must be properly understood. In particular, manually setting a seed before the first generation call can prevent a PRNG's automatic seeding mechanism from gathering entropy as the developer expects.

One should not interpret every `setSeed` call as replacing and erasing an already well-seeded state; the API has rules for supplementing seed material. The mistake here is treating predictable data as sufficient for secure initialization.

Practices to avoid:

- Creating `SecureRandom` from a fixed byte array so that nodes behave "identically".
- Storing a seed in an environment variable and reusing it across every startup.
- Calling `setSeed(timestamp)` before every token generation.
- Hashing an old token to create a new token.
- Mixing multiple insecure sources and assuming the combination automatically becomes secure.

A fixed source can be useful in a simulation example or an isolated test environment. It must never enter the real recovery authorization path through a debug flag or a fallback configuration.

## 7. Should getInstanceStrong() always be used?

`SecureRandom.getInstanceStrong()` selects an implementation based on the `securerandom.strongAlgorithms` configuration. The method name does not guarantee that every environment has the same provider or the same latency. Some implementations may block waiting for the entropy source. [Java API: getInstanceStrong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html#getInstanceStrong()).

The choice should be based on the deployment environment:

| Scenario | Selection approach |
| --- | --- |
| Typical Java application with managed JDK and platform | Use the platform's cryptographic source without manual seeding |
| Policy requires a specific algorithm or provider | Select and configure explicitly, defining behavior when that implementation is unavailable |
| Long-lived key generation with specific management requirements | Use an appropriate key generation API or key management system |
| Requirements for a validated cryptographic module | Match the exact provider, version, and mode; an API name does not by itself prove compliance |

Do not hardcode an algorithm name just because it runs on a development machine. Provider lists and entropy-gathering mechanisms can differ across operating systems or JDK distributions.

`generateSeed` is for obtaining seed material; there is no need to call it for each token and build an extra generator on top of it. The token-generation path should use the chosen output-generation API, with initialization and reseeding managed by the provider's design.

If a required provider is a mandatory security condition but is unavailable, the application must fail or become unavailable to issue tokens according to policy. Do not catch the exception and fall back to `Random` just to "keep running".

## 8. Randomness sources and the operating environment

### 8.1. Startup, blocking, and readiness

A cryptographic source may need to wait for initialization conditions. For example, Linux documentation describes `getrandom()` blocking by default when the entropy source has not yet been initialized. That is behavior of the specific API and OS state, not a reason to switch to a weak source. See [Linux getrandom(2)](https://man7.org/linux/man-pages/man2/getrandom.2.html).

The application needs to define:

- Where initialization of the secret-generation source occurs.
- If the source is not ready, how the token-issuance path responds.
- Whether wait times and resources accumulate when many concurrent requests arrive.
- Which component is responsible for alerting and operational recovery.

The secret-generation component can be proactively initialized when the application begins serving. A single successful call only confirms the component worked at that moment; looking at a few bytes does not prove cryptographic quality, and it does not guarantee all subsequent calls will succeed.

Do not modify OS entropy settings based on instructions meant for a different environment. Containers, virtual machines, and bare-metal hosts must rely on mechanisms supported by the platform.

### 8.2. Snapshots and state cloning

A state-based CSPRNG can produce the same sequence if two replicas continue from the same state with identical operations. Therefore, live snapshots, checkpoint/restore, or cloning generator objects are scenarios that must be designed for at the runtime and platform levels.

Do not serialize an instance or seed for nodes to share. Each process must be initialized using its environment's secure mechanism.

If the application uses a snapshot/restore platform, identify the mechanism that supports re-establishing the randomness source before issuing new secrets. Do not assume that a new process ID or a `setSeed(currentTimeMillis())` call automatically resolves cloning risk.

### 8.3. Source failures must stop secret issuance

An operational principle of this design:

```text
Unable to obtain random bytes according to policy
  → do not generate a fallback token from predictable data
  → do not write a successful token record
  → do not send an email containing a fallback value
  → return a handleable error and emit an operational signal
```

Do not return a default all-zero array when generation fails. Do not use a timestamp as a fallback token. Do not retry indefinitely on the HTTP request thread.

If token issuance involves writing to the database and sending an email, ensure a secret-generation failure does not leave a half-completed grant behind. Begin saving the token only after a valid secret exists; subsequent failures are handled by the system's transactions and delivery mechanisms.

## 9. Length, guessing probability, and uniqueness

For a secret chosen uniformly from a space of `2^n` values, the probability of guessing a fixed secret in `q` distinct attempts is approximately:

```text
P ≈ q / 2^n
```

This formula applies when assumptions about distribution and space hold, and the result is bounded not to exceed 1. It no longer describes the system if the generator is predictable or if secrets leak through logs.

A uniformly chosen six-digit code has one million possibilities. With at most five distinct attempts for the same code, the guessing probability is `5 / 1,000,000`. This explains why short codes require expiration and strict attempt limits; a good source does not enlarge the code space.

Users must not be allowed to request new codes indefinitely to reset the attempt counter. Policy must count attempts and re-issuances at the scope of the recovery flow, account, and appropriate anti-abuse signals.

### 9.1. Collision is different from prediction

A strong source still has a nonzero probability of producing duplicates. Randomness is not a guarantee of absolute uniqueness.

For `m` values chosen uniformly in a space of `2^n`, while the probability remains small, the probability of at least one collision is approximated by:

```text
P_collision ≈ m × (m - 1) / (2 × 2^n)
```

This is a different problem from an attacker guessing a specific token. The system should enforce uniqueness constraints where non-duplicate identifiers are required and handle collisions by generating a new value within reasonable bounds.

If an unusually high number of collisions is detected, do not simply increase retry counts and ignore it. Investigate implementation bugs, data truncation, misuse of the wrong source, cloned state, or storage errors.

Do not apply a rule that "every OTP system-wide must be distinct": multiple independent challenges can share the same short code. What matters is verifying the code in the right context and limiting attempts.

### 9.2. UUIDs must be understood by their specific generation method

In Java, `UUID.randomUUID()` creates a UUID v4 using a cryptographically strong pseudorandom number generator, according to the [Java UUID documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html#randomUUID()). One should not claim that all UUIDs are predictable or that all UUIDs are equally secure.

However, a UUID contains structural bits, and time-based or name-based UUIDs differ from a token consisting entirely of random bytes. Token design must specify the generation method, number of random bits, and purpose, rather than just picking a familiar identifier type.

In particular, taking the first few characters of a UUID to make a "short secure code" drastically reduces the secret space. If a 32-byte token is needed, generate an actual 32 bytes using an appropriate source instead of concatenating and slicing multiple IDs.

## 10. Observing the generation source without exposing output

Operational policy may allow recording the algorithm name, provider, runtime version, initialization errors, and operation latency. Do not log seeds, internal state, tokens, backup codes, or random bytes used as secrets.

An observability component should not collect raw outputs to "evaluate entropy" in production. That collection itself can create an unintended store of secrets.

Nor should a source be concluded secure merely because:

- A small batch of tokens has no duplicates.
- Character frequency charts look uniform.
- Strings show no visually obvious patterns.
- Tokens pass a simple statistical test.

A deterministic sequence can have clean statistics yet still be predictable if its state or seed is known. Confidence comes from source design, managed implementations, configuration, and environmental protection.

When signs indicate a weakened source or exposed state, scope the secrets issued during the affected window. Measures may include halting new issuance, fixing the source, invalidating pending tokens, and requiring recovery flows to restart. Simply increasing string length while keeping a predictable source does not solve the root problem.

## 11. Example selections for a recovery service

Suppose a service needs a long email token, a short verification code, and a challenge for a verification step:

| Component | Illustrative decision | Accompanying conditions |
| --- | --- | --- |
| Email token | Generate 32 bytes from `SecureRandom`, encode as base64url | No logging, store verifier, restrict purpose, single-use |
| Verification code | Sample uniformly with `nextInt(bound)` | Attempt limit, expiration, challenge binding |
| Protocol challenge | Use the protocol's generation and verification mechanism | Verify proper context and replay protection |
| Randomness source repository | Centrally managed Java component | No manual seeding; explicit provider policy |
| Source failure | Halt secret issuance | No fallback to time, counters, or ordinary generators |

If a user loses the phone holding their MFA or passkey, the randomness source only protects the secrets of the fallback flow. It does not justify bypassing identity verification or issuing a strong session solely because a token contains many bytes.

Source selection meets its goal when the application knows clearly where secrets originate, why they are hard to predict, what environment maintains that assurance, and what happens when the source can no longer satisfy requirements.
