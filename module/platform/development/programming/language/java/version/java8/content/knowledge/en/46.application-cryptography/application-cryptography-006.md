# Distinguishing Computational Randomness from Cryptographic Randomness in Java

**A sequence of numbers that looks random is not necessarily suitable for security.** Java provides multiple number generators for different purposes. `Random`, `ThreadLocalRandom`, and `SplittableRandom` are suited for simulations, sampling, games, algorithms, and testing. **`SecureRandom`** is designed for values that must be unpredictable in security contexts, such as session tokens, recovery codes, challenges, salts, nonces, and key material.

The core difference is not whether the output "looks scrambled." Computational pseudorandom number generators (*PRNGs*) prioritize statistical quality, speed, and sometimes reproducibility. Cryptographic random number generators (*CSPRNGs*) must produce output that is practically unpredictable to an attacker under a security model, even when the attacker knows the algorithm and observes part of the output.

An important point: **cryptographic randomness does not mean every output bit must come directly from a fresh physical measurement**. Many `SecureRandom` implementations use a DRBG (*Deterministic Random Bit Generator*)—a deterministic algorithm that expands a seed with sufficient entropy into a cryptographically strong pseudorandom bit sequence. Therefore, "pseudo" does not mean "insecure"; seed quality, algorithm, internal state, and prediction resistance are what decide security.

This lesson belongs to **Application Cryptography**, with the topic **Distinguishing computational randomness from cryptographic randomness**. The content uses only currently applicable APIs and knowledge: classes from Java 8 and the `java.util.random` interfaces added in Java 17. The complete example at the end of the lesson was compiled and run on OpenJDK 24.

## 1. Two Different Goals

| Criterion | Computational Pseudorandomness | Cryptographic Randomness |
| --- | --- | --- |
| Goal | Appropriate statistical distribution, performance, repeatability | Practical unpredictability of output |
| Fixed seed | Often useful for reproducing experiments | Never use predictable seeds for security data |
| Observing prior output | Acceptable in simulations | Must not help an attacker deduce subsequent outputs |
| Performance | Usually prioritizes throughput and low overhead | May incur higher cost to meet security requirements |
| Applications | Monte Carlo, games, tests, simulations, sampling | Tokens, key material, challenges, salts, nonces |
| Typical Java API | `Random`, `ThreadLocalRandom`, `SplittableRandom` | `SecureRandom` |

### 1.1. An Intuitive Example

~~~text
Simulation:
Random(seed = 12345)
-> 251, 80, 241, 828, ...
Run again with the same seed and same call sequence:
-> 251, 80, 241, 828, ...

Verification code:
SecureRandom
-> 583104 (example)
Next call -> a fresh value generated from a CSPRNG
~~~

A repeatable simulation sequence is **a benefit**, not a bug. However, if you use the same kind of predictable seed to generate verification codes, an attacker can attempt to reproduce the sequence. Conversely, if you use `SecureRandom` for an experiment that needs per-run reproducibility, you must design a separate recording and replay mechanism; do not expect it to behave like `Random(seed)`.

### 1.2. Pseudo Does Not Mean Useless

A good PRNG can produce billions of values with approximately uniform distribution and independence suited for simulation. It can pass many statistical test suites. That **does not prove** it resists an observer capable of analyzing internal state or guessing the seed.

Conversely, `SecureRandom` may also use a pseudorandom algorithm internally. It remains cryptographically random if the implementation satisfies its security contract and is initialized with appropriate entropy.

## 2. How Does a PRNG Work?

A PRNG (*Pseudorandom Number Generator*) maintains an **internal state**. Starting from an initial seed, the algorithm updates its state and produces output:

~~~text
initial seed
    |
    v
state s0
    |
    v
PRNG algorithm ----> output 1
    |
    v
state s1
    |
    v
PRNG algorithm ----> output 2
    |
    v
state s2
    |
    v
output 3 ...
~~~

Conceptually:

\[
s_{i+1}=f(s_i), \qquad x_i=g(s_i)
\]

Where `f` updates the state and `g` produces output. If the state has finitely many bits, the sequence eventually has a period. The seed determines the starting state and therefore dictates the sequence.

### 2.1. A Fixed Seed Yields Reproducibility

~~~java
Random first = new Random(12345L);
Random second = new Random(12345L);

int a = first.nextInt();
int b = second.nextInt();
// a == b
~~~

This is illustrative code. Two objects with the same seed and the same sequence of method calls produce the exact same sequence per `Random`'s contract.

This property is useful for:

- Reproducing bugs in tests.
- Repeating simulation experiments.
- Comparing two algorithms on the same synthetic input stream.
- Running simulations from a saved seed.
- Generating stable test data for regressions.

**Never use fixed seeds or predictable seeds to create secrets.** If an attacker knows the seed or can narrow down the seed space, they can reproduce the output of an ordinary PRNG.

### 2.2. `Random` Uses a Deterministic Algorithm

The Javadoc for `java.util.Random` describes an LCG (*linear congruential generator*), a 48-bit internal seed, and a period of \(2^{48}\). This is why `new Random(seed)` has strong reproducibility: the same seed and same call sequence produce the same sequence across Java implementations adhering to the contract.

That reproducibility **is not** a security property. If an attacker guesses or deduces the seed/state, they can predict subsequent values.

### 2.3. Statistical Quality Does Not Prove Unpredictability

A PRNG may have a nearly flat histogram, low correlation across many measures, and a long period, yet if its seed is small or its state easily recoverable, the sequence remains predictable. **Good statistics and unpredictability are two different criteria.**

## 3. Entropy, Seeds, and Output

**Entropy** describes the uncertainty of a value. In security, *min-entropy* is a conservative measure based on the probability of guessing the most likely value.

For example:

- A seed based on current time in milliseconds may have many digits, yet an attacker can often narrow down the generation window.
- Seeds derived from PID, counters, user IDs, or `hashCode` typically have small ranges and are easy to brute-force.
- A 32-byte output does not automatically prove it has 256 bits of entropy if the initial source was weak.
- 32 bytes generated properly from `SecureRandom` are 32 bytes of CSPRNG output; security depends on the implementation and entropy, not merely array length.

### 3.1. Entropy Sources and DRBGs

~~~text
System entropy source
        |
        v
sufficiently unpredictable seed
        |
        v
DRBG / CSPRNG
        |
        v
cryptographically suitable pseudorandom byte stream
        |
        +----> token
        +----> nonce
        +----> salt
        +----> key material
~~~

NIST separates these aspects into complementary documents:

- **SP 800-90A:** DRBG mechanisms based on cryptographic algorithms.
- **SP 800-90B:** entropy sources and entropy quality assessment.
- **SP 800-90C:** how to combine entropy sources and DRBGs into a random bit generator.

These standards show that a secure system must examine both the **seed source** and the **bit-expansion algorithm**. Never harvest clocks, mouse movements, network timings, or counters yourself and treat them as sufficient entropy; the operating system and providers already have dedicated entropy collection mechanisms.

### 3.2. Why Can a CSPRNG Still Be Deterministic?

Once initialized from a seed with sufficient entropy, a DRBG computes output via a deterministic algorithm. That enables generating many bits without needing a fresh physical measurement for every byte. If internal state is exposed, protection of past/future outputs depends on the DRBG's design and reseeding/backtracking-resistance mechanisms.

Therefore:
- Ordinary PRNG: deterministic sequence suited for simulation, no guarantee against prediction.
- CSPRNG/DRBG: can also be deterministic internally, but is designed and seeded so output is unpredictable under a cryptographic threat model.

**Never classify a generator solely by whether its algorithm is deterministic.**

## 4. `SecureRandom`: The Standard API for Cryptographic Randomness

`java.security.SecureRandom` is the Java class providing a cryptographically strong random number generator. It extends `java.util.Random`, so it has methods such as `nextInt`, `nextLong`, `nextBoolean`, and `nextBytes`.

~~~java
SecureRandom secureRandom = new SecureRandom();

byte[] randomBytes = new byte[32];
secureRandom.nextBytes(randomBytes);

int challenge = secureRandom.nextInt(1_000_000);
~~~

This is illustrative code requiring `import java.security.SecureRandom`. `nextBytes` fills the array with bytes from `SecureRandom`; `nextInt(bound)` returns a value from 0 (inclusive) to `bound` (exclusive).

### 4.1. `SecureRandom` Is Not Necessarily a True Random Generator

Oracle describes many `SecureRandom` implementations as PRNGs/DRBGs using a deterministic algorithm from a random seed; some implementations may draw true randomness from physical sources or combine multiple techniques.

The key point is that the implementation must provide **cryptographically strong** output per contract. Each `nextBytes` call is not required to read directly from a physical hardware device.

### 4.2. Implementation-Driven Self-Seeding

With `new SecureRandom()`, Java picks an implementation from registered security providers. A `SecureRandom` PRNG can self-seed from an implementation-specific entropy source upon the first `nextBytes` call. This is the normal usage:

~~~java
SecureRandom random = new SecureRandom();
byte[] keyMaterial = new byte[32];
random.nextBytes(keyMaterial);
~~~

**Never call `setSeed(System.currentTimeMillis())` to "make `SecureRandom` safer."** The Javadoc warns that if `setSeed` is called before the first `nextBytes` or `reseed`, a `SecureRandom` PRNG will not self-seed normally; the caller must ensure the seed has sufficient entropy. Clocks, PIDs, and counters are not safe self-assembled seeds.

### 4.3. Do Not Confuse `setSeed` with `Random`'s Fixed Seed

For `Random`, `setSeed` resets the seed state per the class contract, useful for simulations. For `SecureRandom`, `setSeed` **supplements** the seed state and follows specific rules; it is not a mechanism for creating reproducible sequences like `new Random(seed)`.

In normal applications:
- Never manually seed `SecureRandom` with predictable values.
- Use `new SecureRandom()` and let the implementation initialize itself.
- Configure seeds/DRBG parameters explicitly only with a clear cryptographic design, provider, and entropy model.
- Never log seeds or internal state.

### 4.4. `SecureRandom` Is Thread-Safe

The Javadoc specifies that `SecureRandom` objects are safe for concurrent use by multiple threads. Providers may advertise thread-safety directly; otherwise `SecureRandom` synchronizes necessary calls to the SPI.

You can keep a shared instance:

~~~java
private static final SecureRandom SECURE_RANDOM =
        new SecureRandom();
~~~

This is an illustrative pattern. Do not instantiate a new instance for every byte or every request without specific reason; reusing instances typically reduces initialization overhead. Under heavy workloads, still measure performance and understand the active provider.

### 4.5. `getInstanceStrong()`

`SecureRandom.getInstanceStrong()` selects an implementation from `securerandom.strongAlgorithms` in security properties. It is useful when an application has specific requirements for a strong implementation, such as generating high-value or long-lived secrets.

~~~java
SecureRandom strong = SecureRandom.getInstanceStrong();
byte[] material = new byte[32];
strong.nextBytes(material);
~~~

This is an illustrative snippet; the method can throw `NoSuchAlgorithmException` if no algorithm is found in the configuration. There is no blanket rule that "every application must use `getInstanceStrong` instead of `new SecureRandom`." Entropy collection in some implementations can block; verify the provider, configuration, and latency requirements.

### 4.6. Choosing Algorithm/Provider Names

Specify `SecureRandom.getInstance("DRBG")` or a provider name only when you have explicit compatibility/compliance requirements and have verified the implementation on the target runtime. Algorithm names, providers, and parameters can vary across JDKs/distributions. Never hard-code a legacy or provider-specific name merely because you saw it in an old example.

## 5. Comparing Number Generators in Java

| API | Since | Purpose | Seed / Reproducibility | Thread Behavior | Cryptographically Secure? |
| --- | --- | --- | --- | --- | --- |
| `java.util.Random` | Java 1.0 | General-purpose PRNG, simulation/tests | Fixed seed reproduces sequence per contract | Thread-safe, but contention possible when shared | **No** |
| `ThreadLocalRandom` | Java 7 | PRNG for multi-threaded tasks | Internal seed; callers cannot call `setSeed` | Each thread has its own generator | **No** |
| `SplittableRandom` | Java 8 | PRNG for parallel computation | Has seeded constructor; uses `split` to fork state | Not thread-safe; designed to be split | **No** |
| `RandomGenerator` | Java 17 | Common interface for many generators | Depends on implementation/algorithm | Not thread-safe by default | **Not by default** |
| `RandomGeneratorFactory` | Java 17 | Select implementation by name | Can be instantiated with a seed | Depends on selected generator | **Not by default** |
| `SecureRandom` | Java 1.1 | CSPRNG for security applications | Not used as a seeded simulation PRNG | Thread-safe per contract | **Yes** |

**Key takeaway:** `SecureRandom` also implements `RandomGenerator` in Java 17+. Therefore, an object having type `RandomGenerator` does not indicate whether it is cryptographically secure. Select a concrete implementation according to requirements.

## 6. `Random`: When Is It Appropriate?

`Random` is suitable when you need repeatable pseudorandom sequences:

~~~java
Random random = new Random(2026L);

int die = random.nextInt(6) + 1;
double probabilitySample = random.nextDouble();
boolean coin = random.nextBoolean();
~~~

- `nextInt(6)` returns 0 to 5; add 1 for a die roll from 1 to 6.
- `nextDouble()` returns values in `[0.0, 1.0)`.
- `nextBoolean()` produces a pseudorandom boolean.

**Never use `Random` for tokens, session IDs, password reset links, OTPs, API keys, key material, or cryptographically required nonces.** Identical seeds produce identical sequences, and the algorithm is designed for repeatability, not resisting attackers.

### 6.1. Thread-Safe Does Not Mean Fast When Shared

`Random` is thread-safe, yet multiple threads updating one instance contend on state and degrade throughput. For multi-threaded code, `ThreadLocalRandom` or splittable generators are usually more suitable for simulations.

### 6.2. `Math.random()`

`Math.random()` is a utility returning a pseudorandom `double` in `[0.0, 1.0)`. It fits simple non-sensitive operations, but is not a cryptographic API. For security purposes, use `SecureRandom`.

## 7. `ThreadLocalRandom`: For Independent Multi-Threaded Computation

~~~java
int index = ThreadLocalRandom.current().nextInt(0, items.size());
~~~

This is illustrative code. `ThreadLocalRandom.current()` returns the current thread's generator; `[origin, bound)` avoids sharing a global `Random` instance.

Use for:
- Sampling in background tasks.
- Simulations running on a thread pool.
- Randomized backoff in non-security algorithms.
- Games or logic insensitive to prediction.

Do not use for:
- Login tokens.
- OTP/reset codes.
- Secret challenges.
- Nonces/IVs requiring unpredictability.
- Key generation.

**Never confuse "internally runtime-generated seed" with "cryptographically secure seed."** The Javadoc explicitly confirms `ThreadLocalRandom` is not cryptographically secure.

## 8. `SplittableRandom`: Splitting Generators for Parallel Processing

`SplittableRandom` is designed to produce pseudorandom sequences for independent computation and provides a `split()` method:

~~~java
SplittableRandom root = new SplittableRandom(2026L);

SplittableRandom taskA = root.split();
SplittableRandom taskB = root.split();

int a = taskA.nextInt(1_000);
int b = taskB.nextInt(1_000);
~~~

This is illustrative code. `split()` creates a new generator with independent state, suited for fork/join or parallel computation. Never share a single `SplittableRandom` object across multiple threads.

### 8.1. Why Is Splitting Useful?

If multiple tasks share a mutable generator, they can contend or make results depend on execution scheduling. Splitting gives each task independent state and reduces shared mutable state.

### 8.2. Splitting Does Not Create a CSPRNG

`SplittableRandom` has statistical quality for computational purposes, yet the Javadoc confirms it is **not cryptographically secure**. Splitting a sequence many times still does not turn it into a source for tokens/secrets.

## 9. `RandomGenerator` Starting in Java 17

Java 17 introduced `java.util.random` with the `RandomGenerator` interface, providing a unified contract for number generators and number streams.

~~~java
RandomGenerator generator =
        RandomGeneratorFactory.of("L64X128MixRandom")
                .create(2026L);

int value = generator.nextInt(100);
long largeValue = generator.nextLong();
double probability = generator.nextDouble();
~~~

This is a Java 17+ example. `RandomGeneratorFactory` selects a named algorithm and creates an instance with a seed. It decouples code from a specific concrete class when only general number-generation methods are needed.

### 9.1. A Common Interface Does Not Guarantee Security

Classes implementing `RandomGenerator` include `Random`, `SecureRandom`, `SplittableRandom`, and `ThreadLocalRandom`. They have different characteristics. Never accept a `RandomGenerator` from a dependency and assume it is a CSPRNG just because methods are named `nextBytes` or `nextInt`.

If security-sensitive, explicitly require `SecureRandom` or an abstraction whose contract guarantees a cryptographic random source.

### 9.2. `RandomGeneratorFactory`

`RandomGeneratorFactory.of(name)` selects a generator by algorithm name. `all()` lists available implementations. You can use the factory to pin an algorithm for simulations requiring reproducibility.

~~~java
RandomGeneratorFactory<RandomGenerator> factory =
        RandomGeneratorFactory.of("L64X128MixRandom");

RandomGenerator first = factory.create(1234L);
RandomGenerator second = factory.create(1234L);
~~~

The algorithm name must exist on the runtime; otherwise `of` can throw `IllegalArgumentException`.

### 9.3. Do Not Rely on `getDefault()` When Long-Term Sequence Stability Is Needed

`RandomGenerator.getDefault()` returns an implementation meeting baseline requirements. The Javadoc notes the default algorithm may change over time as algorithms improve.

If you need reproducible experiments across runs or JDK versions:
- Save the seed.
- Choose an explicit algorithm name.
- Record the runtime/implementation version.
- Preserve the exact call sequence and task partitioning.
- Re-test when upgrading the JDK or changing algorithms.

For `Random`, Java makes specific sequence guarantees for identical seeds and calls; for other generators, read that algorithm's contract instead of generalizing.

### 9.4. Splittable/Jumpable Generators in Parallel Streams

`RandomGenerator.SplittableGenerator` and `JumpableGenerator` are interfaces allowing splitting or jumping generator state, useful when partitioning workloads. They solve parallel stream independence for computation; **they are not a security layer**.

## 10. Choosing the Right API for the Task

| Task | Suitable API | Reason |
| --- | --- | --- |
| Unit test needing a fixed sequence | `new Random(seed)` | Same seed and same calls reproduce sequence |
| Sequential Monte Carlo | `Random` or suitable generator | Adequate for simulation, easy to reproduce |
| Simple multi-threaded simulation | `ThreadLocalRandom.current()` | Reduces contention across threads |
| Fork/join needing split sequences | `SplittableRandom.split()` or `SplittableGenerator` | Each task has independent state |
| Game without security assets | `Random`/`ThreadLocalRandom` | Speed and distribution are primary |
| Selecting an element in security context | `SecureRandom.nextInt(bound)` | Must be unpredictable |
| Session token / reset token | `SecureRandom.nextBytes` | Needs entropy and unpredictability |
| Generating key / secret material | JCA key generator using `SecureRandom` | Uses proper key-management primitives |
| Salt for password KDF | `SecureRandom` | Salts need uniqueness/randomness, not secrecy |
| Nonce for AEAD | `SecureRandom` or proper unique counter | Must satisfy mode uniqueness and protocol rules |
| Lottery / financial audit | CSPRNG + fairness/audit protocol | A good RNG alone does not prove system transparency |

**Choose according to the threat model and data contract.** Not every task "needing randomness" is a cryptographic task; equally, never optimize performance by replacing `SecureRandom` with `Random` in token-generation flows.

## 11. Using `SecureRandom` to Generate Tokens

A bearer token must be unpredictable. For example, generate 32 bytes and represent them in Base64url:

~~~java
SecureRandom random = new SecureRandom();

byte[] tokenBytes = new byte[32];
random.nextBytes(tokenBytes);

String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(tokenBytes);
~~~

This is illustrative code requiring `import java.util.Base64` and `import java.security.SecureRandom`.

- 32 bytes equals 256 bits of **output length**.
- Unpadded Base64url turns 32 bytes into 43 characters.
- Base64url only changes representation for URL safety; it **adds no entropy**.
- Unpredictability comes from `SecureRandom` and an appropriate seed/provider.

### 11.1. How Should Tokens Be Stored?

With a bearer token, whoever possesses it may gain access within the token's scope. A common design:
1. Generate a random token via CSPRNG.
2. Send the token to the client once over TLS.
3. The server stores a digest/hash of the token or a protected identifier, depending on design.
4. When the client presents the token, the server verifies status, expiry, scope, user/session, and revocation.
5. Revoke/rotate tokens as needed.
6. Never log plaintext tokens.

Randomness is one part of security; authorization, transport, storage, expiry, and revocation are still essential.

## 12. OTPs and Bounded Random Numbers

Example generating a 6-digit code:

~~~java
SecureRandom random = new SecureRandom();
int code = random.nextInt(1_000_000);
String otp = String.format(Locale.ROOT, "%06d", code);
~~~

`nextInt(1_000_000)` produces values from `0` to `999999`. `%06d` preserves leading zeros, such as `004281`. Use `Locale.ROOT` for consistent formatting.

There are 1,000,000 possibilities, corresponding to roughly:

\[
\log_2(1{,}000{,}000) \approx 19.93 \text{ bits}
\]

Thus short OTPs must additionally be protected by short expiration times, attempt limits, rate limiting, one-time use, replay protection, and server-side verification state. `SecureRandom` makes codes unpredictable, yet cannot turn a 6-digit space into a 256-bit space.

## 13. Never Use Arbitrary Modulo for Bounded Selection

A common bug:

~~~java
int value = Math.abs(random.nextInt()) % 10;
~~~

This has two issues:
1. `Math.abs(Integer.MIN_VALUE)` remains negative due to overflow.
2. Taking modulo over an input range not divisible by 10 creates **modulo bias**: some values have more inputs mapping to them than others.

Use the bounded API:

~~~java
int value = secureRandom.nextInt(10);
~~~

Or with a simulation generator:

~~~java
int value = random.nextInt(10);
~~~

Bounded APIs are designed to select according to the distribution contract. When building custom alphabets/tokens, select via `nextInt(alphabet.length())` rather than `% alphabet.length()` on arbitrary random bytes.

## 14. Keys, Salts, and Nonces: Three Distinct Kinds of Data

| Value | Purpose | Needs Secrecy? | Needs Uniqueness? | Needs Unpredictability? |
| --- | --- | --- | --- | --- |
| Cryptographic key | Authority to encrypt/decrypt or sign/verify | **Yes** for secret/private keys | Per algorithm/lifecycle | Usually yes on generation |
| Password salt | Gives each password hash a distinct input | **No** | Needs uniqueness/randomness per policy | Does not need secrecy |
| AEAD nonce/IV | Ensures each cipher invocation meets mode rules | Usually **no** | AES-GCM requires no repeats under the same key | Depends on mode/protocol |
| Session token | Bearer credential | **Yes** | Needs sufficiently low collision odds | **Yes** |
| Challenge | Proves an ongoing session/action | Can be public once sent | Usually one-time | **Yes** |
| Request ID | Correlation/tracing | No | May need uniqueness | Not necessarily |

### 14.1. Key Generation

For AES/RSA/EC or other JCA keys, typically use `KeyGenerator` or `KeyPairGenerator` with appropriate providers/parameters rather than assembling bytes via `Random`.

~~~java
KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, new SecureRandom());
SecretKey key = generator.generateKey();
~~~

This is a JCA example; supported key sizes and providers depend on runtime/policy. For asymmetric algorithms, use `KeyPairGenerator` with suitable parameters. Keys also require proper storage, access control, rotation, backup, and deletion.

### 14.2. Salt Generation for Password Hashing

Salts are normally stored alongside the password verifier; a salt **is not a secret key**. Its purpose is to ensure each password hash has its own salt, preventing shared precomputation/rainbow tables.

~~~java
byte[] salt = new byte[16];
new SecureRandom().nextBytes(salt);
~~~

This generates random bytes; password hashing itself must use a dedicated KDF like Argon2id, scrypt, or PBKDF2 per current security guidance. Never use `Random` to create salts for security systems, and never invent custom password hashes.

### 14.3. AES-GCM Nonces Require Per-Key Uniqueness

`SecureRandom` can generate random 96-bit nonces, yet **does not itself guarantee zero collisions**. For a key used heavily, nonce collision probability grows with usage count. AES-GCM requires nonces never to repeat under the same key; violating this can severely break security.

High-volume systems need an explicit nonce policy:
- Use random nonces with per-key encryption caps and timely rotation.
- Or use a synchronized counter/unique allocator guaranteeing uniqueness.
- Bind the nonce accurately to ciphertext/tag and store complete metadata.
- Never use fixed nonces or simple timestamps.
- Never use the same key/nonce pair for multiple messages.

**Do not equate "unpredictable" with "non-repeating."** A value can be unpredictable yet still collide; a counter can be non-repeating yet non-secret. Protocol requirements determine how each is constructed.

## 15. Reproducibility for Simulations and Tests

For simulations, what matters typically includes:
- Ability to reproduce the number sequence.
- Knowing the seed used.
- Knowing the algorithm and runtime version.
- Partitioning sequences across tasks deterministically.
- Avoiding nondeterministic scheduling dependencies if reproducible results are required.

~~~java
long seed = 2026L;
RandomGenerator generator =
        RandomGeneratorFactory.of("L64X128MixRandom")
                .create(seed);

double sample = generator.nextDouble();
~~~

This is a Java 17+ example. Record both seed and algorithm name in simulation metadata. Do not just log "random seed"; if the default algorithm changes across versions, results may cease to be reproducible.

### 15.1. Notes on Parallel Execution

If splitting a generator across tasks, scheduling order can affect a shared generator. Use `SplittableRandom.split()` or `RandomGenerator.SplittableGenerator` to create dedicated streams per task structure.

For strict reproducibility in simulations, control the root seed, split/task-numbering strategy, algorithm/version, result-aggregation order, and any auxiliary randomness from third-party libraries.

### 15.2. Never Use `SecureRandom` as a Reproducible Test Seed

If you need deterministic tests, inject a fixed-seed generator via dependency injection. If production code needs a CSPRNG, inject `SecureRandom` behind a dedicated abstraction and test via an appropriate fake/stub. **Never swap `SecureRandom` for `Random` in production just to make testing easier**; separate dependencies and test behavior against the proper interface.

## 16. Statistical Testing and Security Testing

A distribution test can catch certain bugs: all-zero streams, invalid bounds, blatant distribution skew, overly short periods, or obvious correlations.

However, statistical tests **do not prove a CSPRNG resists prediction**. RFC 4086 emphasizes that statistically random-looking data can still be predictable if the algorithm/seed is weak. Conversely, a small sample showing uneven counts does not necessarily prove a generator broken; sample size and proper statistical tests must be considered.

### 16.1. Testing a PRNG

- Same seed and same calls yield identical output where guaranteed by API.
- Bounded values stay within `[origin, bound)`.
- Generators do not accidentally share state across tasks.
- Seeds are logged and tests are reproducible.
- Run sufficiently large statistical checks for simulation goals.
- Do not rely on a tiny histogram to claim quality.

### 16.2. Testing `SecureRandom`

Never write:

~~~java
assertNotEquals(firstToken, secondToken);
~~~

Two CSPRNG outputs **can probabilistically collide**; in a large enough space the odds are tiny, not zero. Tests should not assert "every call is always distinct."

Instead verify:
- Byte arrays have the expected length.
- Token encoding matches the expected alphabet and length.
- Bounded values fall within range.
- Integration tests cannot predict tokens from user ID, timestamp, or counter.
- Key/nonce protocols are applied properly without forbidden reuse.
- Security providers and algorithms comply with environment policy.
- Secrets, seeds, tokens, and key material are never logged.

**No small unit test replaces choosing the right implementation, seed source, and protocol.** For cryptographic systems, evaluate against standards, providers, configuration, and threat models.

## 17. Critical Mistakes to Avoid

1. **Using `Random` for session IDs.** `Random` is not cryptographically secure; use `SecureRandom` for tokens.
2. **Seeding with `currentTimeMillis`.** Time can be guessed within a narrow window; many digits do not equal high entropy.
3. **Seeding with PID, counter, user ID, or `hashCode`.** These values are often public, repetitive, or small-range.
4. **Calling `setSeed` on `SecureRandom` with a weak seed.** Calling it before the first `nextBytes`/`reseed` can prevent normal self-seeding.
5. **Using `ThreadLocalRandom` because "each thread has its own seed."** Separate seeds do not mean unpredictable.
6. **Using `SplittableRandom` for tokens.** State splitting serves parallel computation, not cryptographic security.
7. **Thinking every `RandomGenerator` is secure.** It is a common interface; check the concrete implementation.
8. **Using modulo to generate bounded numbers.** Causes bias and overflow bugs; use `nextInt(bound)`.
9. **Using output length as a measure of entropy.** 32 bytes do not prove 256 bits of entropy if seeded weakly.
10. **Printing tokens/seeds to logs.** Logs can leak bearer credentials or seeds.
11. **Writing a custom CSPRNG from `Random` + SHA-256.** Ad-hoc hash loops do not automatically meet DRBG standards.
12. **Calling `getInstanceStrong` on every request.** May add overhead or block; reuse instances and choose it only when policy requires.
13. **Thinking `SecureRandom` is always true random.** Many implementations are DRBGs; what matters is cryptographic strength.
14. **Thinking `SecureRandom` never blocks.** Some providers may block when harvesting entropy.
15. **Using the same AES-GCM nonce for multiple messages under one key.** Severe violation of nonce uniqueness.
16. **Using a salt as a secret key.** Salts are typically public; password verifiers still require an appropriate KDF.
17. **Using `SecureRandom` yet leaving OTPs non-expiring.** An RNG does not replace expiry, one-time use, attempt limits, and replay prevention.
18. **Using short tokens assuming `SecureRandom` compensates.** Small spaces remain easy to brute-force; increase length and rate-limit.
19. **Sharing one `SplittableRandom` instance across threads.** The class is not thread-safe; use `split` to give each task its own generator.
20. **Sharing a global `Random` for heavy parallel workloads.** Causes contention; choose `ThreadLocalRandom` or splittable generators for computation.
21. **Using `getDefault` when long-term reproducibility is required.** Default algorithms may change; pin algorithm name and seed.
22. **Treating passing statistical tests as cryptographic certification.** Statistical tests do not prove unpredictability.

## 18. Complete Java Program: Comparing Generator Kinds

The program **`RandomnessKindsDemo.java`** demonstrates:

1. `Random(seed)` creating a reproducible sequence.
2. `SplittableRandom(seed)` creating a reproducible sequence within the same implementation.
3. `RandomGeneratorFactory` selecting an explicit LXM algorithm name and seed on Java 17+.
4. `ThreadLocalRandom` generating bounded numbers for computational tasks.
5. `SecureRandom` generating a 32-byte token without printing the token to screen.
6. Unpadded Base64url representing 32 bytes as 43 characters.
7. `SecureRandom` also implementing `RandomGenerator`, without implying other generators are secure.
8. `SecureRandom.nextInt(bound)` creating bounded values suited for challenges/OTPs.

Save as **`RandomnessKindsDemo.java`**. This is a standalone program using Java 17+ APIs, compiled and executed on OpenJDK 24.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.Random;
import java.util.SplittableRandom;
import java.util.concurrent.ThreadLocalRandom;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

public final class RandomnessKindsDemo {
    private RandomnessKindsDemo() {
    }

    private static int[] draw(RandomGenerator generator) {
        int[] values = new int[8];
        for (int i = 0; i < values.length; i++) {
            values[i] = generator.nextInt(1_000_000);
        }
        return values;
    }

    public static void main(String[] args) {
        Random randomA = new Random(12345L);
        Random randomB = new Random(12345L);
        System.out.println("randomSeedReproducible="
                + Arrays.equals(draw(randomA), draw(randomB)));

        SplittableRandom splitA = new SplittableRandom(2026L);
        SplittableRandom splitB = new SplittableRandom(2026L);
        System.out.println("splittableSeedReproducible="
                + Arrays.equals(draw(splitA), draw(splitB)));

        RandomGeneratorFactory<RandomGenerator> factory =
                RandomGeneratorFactory.of("L64X128MixRandom");
        RandomGenerator modernA = factory.create(77L);
        RandomGenerator modernB = factory.create(77L);
        System.out.println("namedGeneratorReproducible="
                + Arrays.equals(draw(modernA), draw(modernB)));

        int simulationValue =
                ThreadLocalRandom.current().nextInt(10, 20);
        System.out.println("threadLocalRangeValid="
                + (simulationValue >= 10 && simulationValue < 20));

        SecureRandom secureRandom = new SecureRandom();
        byte[] tokenBytes = new byte[32];
        secureRandom.nextBytes(tokenBytes);
        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tokenBytes);

        System.out.println("secureRandomImplementsRandomGenerator="
                + (secureRandom instanceof RandomGenerator));
        System.out.println("tokenByteLength=" + tokenBytes.length);
        System.out.println("tokenBase64UrlLength=" + token.length());
        System.out.println("tokenAlphabetValid="
                + token.matches("[A-Za-z0-9_-]{43}"));

        int challenge = secureRandom.nextInt(1_000_000);
        System.out.println("secureBoundedRangeValid="
                + (challenge >= 0 && challenge < 1_000_000));
    }
}
~~~

### 18.1. Compile and Run

~~~bash
javac -encoding UTF-8 RandomnessKindsDemo.java
java RandomnessKindsDemo
~~~

### 18.2. Verified Output

~~~text
randomSeedReproducible=true
splittableSeedReproducible=true
namedGeneratorReproducible=true
threadLocalRangeValid=true
secureRandomImplementsRandomGenerator=true
tokenByteLength=32
tokenBase64UrlLength=43
tokenAlphabetValid=true
secureBoundedRangeValid=true
~~~

### 18.3. Explaining the Results

- The three `...Reproducible=true` lines prove that two objects with the same seed and same call sequence in the example generate the exact same sequence on the running runtime. This behavior is useful for simulations.
- `threadLocalRangeValid=true` checks only that the value lies in `[10, 20)`; the program avoids printing specific random numbers so stdout stays stable.
- `secureRandomImplementsRandomGenerator=true` shows `SecureRandom` can be used through the common Java 17 interface. That does not make `Random` secure.
- `tokenByteLength=32` confirms 32 output bytes. No actual token is written to the console.
- `tokenBase64UrlLength=43` is the character length of 32 bytes in unpadded Base64url.
- `tokenAlphabetValid=true` confirms the text contains only URL-safe alphabet characters.
- `secureBoundedRangeValid=true` confirms the challenge lies in the valid range; it does not claim one run can never match another.

The program intentionally avoids printing sensitive seeds, tokens, random bytes, runtime algorithms/providers, or actual challenges. Thus the checked stdout lines are deterministic and independent of CSPRNG output values.

## 19. Quick Decision Table for Code Review

| If You See in Code... | Ask Immediately... | Action |
| --- | --- | --- |
| `new Random(seed)` | Is the seed for simulation/test or secret generation? | Restrict strictly to non-sensitive purposes |
| `Math.random()` | Does the value affect access rights/tokens? | If yes, replace with `SecureRandom` |
| `ThreadLocalRandom.current()` | Is it used for tokens/OTPs/nonces? | If yes, replace with `SecureRandom` |
| `new SplittableRandom()` | Is the generator shared across threads? | Use `split` for parallelism; never use for security |
| `RandomGenerator.getDefault()` | Is reproducibility across versions required? | Pin algorithm name and seed |
| `new SecureRandom()` | What security purpose, and how long are tokens? | Define entropy/expiry/uniqueness policy |
| `secureRandom.setSeed(clock)` | Why manually seed? Does the source have entropy? | Remove weak seed, let provider self-seed |
| `Math.abs(nextInt()) % n` | Is there bias or overflow? | Use `nextInt(bound)` |
| `new byte[32]` | Is it actually filled by a CSPRNG? | Call `SecureRandom.nextBytes` |
| Fixed nonce | Is it reused under the same key? | Design uniqueness per mode |
| `getInstanceStrong()` | Is there a specific policy/provider requirement? | Measure latency, handle exceptions and blocking |
| Token printed to logs | Who has log read access? | Redact, never log secrets |

## 20. Checklist for Proper Application Use

- [ ] Determined whether randomness is for simulation/computation or for security?
- [ ] If reproducibility is needed, used a fixed seed and recorded algorithm/runtime?
- [ ] If running in parallel, used `ThreadLocalRandom` or split/jump generators instead of sharing state arbitrarily?
- [ ] Avoided `Random`, `Math.random`, `ThreadLocalRandom`, and `SplittableRandom` for tokens and secrets?
- [ ] For security-sensitive values, used `SecureRandom` or provider-supported JCA APIs?
- [ ] Allowed `SecureRandom` to self-seed and avoided `setSeed` with clock/PID/counter?
- [ ] If a specific strong provider is required, understood `getInstanceStrong` and `securerandom.strongAlgorithms` configuration?
- [ ] Understood that a CSPRNG may use a deterministic DRBG internally?
- [ ] Distinguished output byte length from actual entropy?
- [ ] When bounded randomness is needed, used `nextInt(bound)`/`nextLong(bound)` rather than modulo?
- [ ] Tokens have sufficient unpredictable space, expiry, one-time use, rate limiting, and revocation?
- [ ] Password salts generated with a CSPRNG and passwords hashed with a dedicated KDF?
- [ ] Keys generated via JCA `KeyGenerator`/`KeyPairGenerator` or an appropriate KMS?
- [ ] Nonces/IVs meet encryption mode requirements, especially uniqueness per key?
- [ ] Key usage limits and rotation policies enforced?
- [ ] Tokens, keys, seeds, or sensitive bytes never logged?
- [ ] CSPRNG tests do not assume consecutive outputs are guaranteed distinct?
- [ ] Distinguished statistical testing from security/unpredictability analysis?
- [ ] Re-tested algorithm availability, startup, performance, and security policy when upgrading JDK/providers?
- [ ] If auditing is needed, established a process to record algorithms/versions/policies without storing secret state?

**Takeaway:** Computational PRNGs optimize for reproducibility, speed, and statistical quality; CSPRNGs optimize for unpredictability against attackers. `Random`, `ThreadLocalRandom`, and `SplittableRandom` suit simulations and ordinary algorithms according to their respective properties. `RandomGenerator` from Java 17 is merely a common interface, not a security certification. For tokens, key material, OTPs, salts, and nonces, choose `SecureRandom` and follow the corresponding entropy, uniqueness, lifecycle, and protocol requirements.

## Official Documentation and Standards

- [Oracle Java SE 26 — SecureRandom: cryptographically strong RNG, self-seeding, `nextBytes`, thread safety](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html)
- [Oracle Java SE 26 — Random: 48-bit seed, LCG, sequence reproducibility, and security limitations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Random.html)
- [Oracle Java SE 26 — ThreadLocalRandom: thread-isolated generator and lack of cryptographic security](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html)
- [Oracle Java SE 26 — SplittableRandom: state splitting, parallel computation, and security limitations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/SplittableRandom.html)
- [Oracle Java SE 26 — RandomGenerator: common interface since Java 17, thread-safety, and security caveats](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/random/RandomGenerator.html)
- [Oracle Java SE 17 — RandomGeneratorFactory: selecting generators by name and seed](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGeneratorFactory.html)
- [Oracle Java SE 26 Security Developer's Guide — SecureRandom, DRBG, and seeding](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.pdf)
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final)
- [NIST SP 800-90B — Recommendation for the Entropy Sources Used for Random Bit Generation](https://csrc.nist.gov/pubs/sp/800/90/b/final)
- [NIST SP 800-90C — Recommendation for Random Bit Generator Constructions](https://csrc.nist.gov/pubs/sp/800/90/c/final)
- [RFC 4086 — Randomness Requirements for Security: good statistics do not imply unpredictability](https://www.rfc-editor.org/rfc/rfc4086)
