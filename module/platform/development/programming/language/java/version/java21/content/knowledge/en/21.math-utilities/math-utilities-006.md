# Distinguishing Simulation Random Sources from SecureRandom for Security

Java has multiple random number sources, and they serve different purposes. A Monte Carlo simulation needs a number sequence with an appropriate distribution that can be reproduced using the same seed. A password reset token, by contrast, needs values that are unpredictable to an attacker. Using the same generator for both cases easily leads either to hard-to-reproduce simulation results or to leaked security secrets.

Java 21 provides the `RandomGenerator` API family for ordinary pseudo-random generators and `SecureRandom` for cryptographic needs. Choosing the right type, managing seeds, sharing generators across threads, and generating values within a defined range are critical parts of the design.

## Learning Objectives

After this lesson, you can:

- Distinguish PRNGs for simulation from CSPRNGs for security.
- Choose `RandomGenerator`, `ThreadLocalRandom`, `SplittableRandom`, or `SecureRandom` according to requirements.
- Use seeds to reproduce simulation results and understand why you must not self-seed `SecureRandom` with predictable data.
- Generate tokens, nonces, and verification codes using `SecureRandom`.
- Generate numbers within a range properly, avoiding modulo bias and boundary bugs.
- Manage generators in multithreaded execution and test randomized logic.

## 1. Two Different Goals of Randomness

### 1.1. Randomness for simulation and computation

In simulations, statistical testing, or algorithms requiring random choices, we usually need a pseudo-random sequence with the following properties:

- A distribution suited to the problem.
- Sufficient generation speed for a large number of trials.
- Ability to recreate the sequence using the same algorithm and seed.
- Ability to split the number stream for parallel processing.

A PRNG (Pseudo-Random Number Generator) uses internal state and a deterministic algorithm to generate a sequence of numbers. When the algorithm and initial state are identical, the output sequence can be repeated. This reproducibility is very helpful when debugging a simulation or comparing two versions of an algorithm.

### 1.2. Randomness for security

In security, the key requirement is that an attacker cannot predict the next value based on previously observed values or public information. The source must have the properties of a CSPRNG (Cryptographically Secure Pseudo-Random Number Generator), designed to resist prediction and state recovery under an appropriate threat model.

Values that typically require a cryptographic random source:

- Session IDs and authentication tokens.
- Password reset tokens or email verification links.
- Nonces, challenges, and random values used in security protocols.
- Random salts for password hashing workflows.
- Keys or key material when cryptographic APIs require a random source.

Do not use an ordinary PRNG simply because the output "looks random". `Random`, `ThreadLocalRandom`, and `SplittableRandom` are not designed to prevent an attacker from predicting internal state.

| Criterion | PRNG for simulation | CSPRNG for security |
|---|---|---|
| Goal | Speed, distribution, reproducibility | Unpredictability against an adversary |
| Seed | Can be fixed for reproduction | Must be generated and managed securely |
| Algorithm selection | By statistical quality, performance, and splittability | Use `SecureRandom` and an appropriate provider/algorithm |
| Sharing across threads | Depends on implementation | `SecureRandom` is safe for concurrent use per the API contract |
| Examples | Simulations, games, randomized testing | Tokens, nonces, salts, challenges |

## 2. The RandomGenerator API Family in Java 21

Since Java 17, Java has included the `java.util.random` package with the `RandomGenerator` interface and factories for algorithm selection. Java 21 continues to support this API.

`RandomGenerator` provides generation methods such as:

- `nextInt()` and `nextLong()`.
- `nextInt(bound)` and `nextLong(bound)`.
- `nextDouble()` and `nextFloat()`.
- Methods generating values in ranges or distributions supported by the API.

Several current implementations:

| Implementation | Characteristics | Suitable use cases |
|---|---|---|
| `Random` | General-purpose PRNG, settable seed, thread-safe but can suffer contention when shared | API compatibility and simple needs |
| `ThreadLocalRandom` | Generator bound to the current thread, reducing contention when multiple threads generate numbers | Concurrent tasks not needing per-seed reproduction |
| `SplittableRandom` | Can `split()` into child generators; not designed for multiple threads mutating one instance | Parallel simulations or computations |
| Implementations provided by `RandomGeneratorFactory` | Selects PRNG algorithm by characteristics and seed | When an explicit algorithm is needed for a workload |
| `SecureRandom` | Cryptographic random generator | Secrets and security protocols |

Implementing `RandomGenerator` does not mean a class is cryptographically secure. Choose based on the implementation's contract, not merely the common interface.

## 3. Using RandomGenerator for Reproducible Simulations

For a simulation, you can instantiate `SplittableRandom` with a fixed seed:

```java
import java.util.SplittableRandom;

SplittableRandom random = new SplittableRandom(2026L);

for (int i = 0; i < 5; i++) {
    System.out.println(random.nextDouble());
}
```

Rerunning the same program with the same seed and the same sequence of calls reproduces the output sequence. This property is useful when investigating a failing simulation case.

If the algorithm only needs a general abstraction, declare the parameter as `RandomGenerator`:

```java
import java.util.random.RandomGenerator;
import java.util.SplittableRandom;

static double estimate(RandomGenerator random, int samples) {
    int inside = 0;

    for (int i = 0; i < samples; i++) {
        double x = random.nextDouble(-1.0, 1.0);
        double y = random.nextDouble(-1.0, 1.0);
        if (x * x + y * y <= 1.0) {
            inside++;
        }
    }

    return 4.0 * inside / samples;
}

double estimate = estimate(new SplittableRandom(2026L), 1_000_000);
```

In this example, `RandomGenerator` is solely an abstraction of a pseudo-random number source. The `estimate` function must not be used for security purposes.

### 3.1. Choosing an algorithm explicitly with RandomGeneratorFactory

If you need control over the PRNG algorithm, you can use `RandomGeneratorFactory`:

```java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

RandomGeneratorFactory<RandomGenerator> factory =
    RandomGeneratorFactory.of("L64X128MixRandom");

RandomGenerator random = factory.create(2026L);
```

The algorithm name must be supported by the deployed runtime. You can list available factories:

```java
RandomGeneratorFactory.all()
    .map(RandomGeneratorFactory::name)
    .sorted()
    .forEach(System.out::println);
```

When simulation results require long-term reproducibility, record the algorithm, seed, and environment version along with the input configuration. Saving only the seed while letting the default algorithm change can yield different results when deployed in another environment.

## 4. Choosing a Generator for Multithreaded Applications

Not all `RandomGenerator` implementations share the same thread-safety contract.

### 4.1. ThreadLocalRandom

`ThreadLocalRandom.current()` returns the generator bound to the current thread. It is suitable when multiple independent threads need to generate numbers for non-security decisions, such as retry jitter or picking test data.

```java
import java.util.concurrent.ThreadLocalRandom;

int delayMillis = ThreadLocalRandom.current().nextInt(100, 501);
```

The range above includes 100 and excludes 501, meaning values can be from 100 to 500. `ThreadLocalRandom` reduces contention compared to multiple threads sharing a single generator.

Do not use `ThreadLocalRandom` for tokens, session IDs, OTPs, or security nonces. It provides no unpredictability guarantees.

### 4.2. SplittableRandom

`SplittableRandom` is designed to create child generators for parallel computation. Do not share the same instance across multiple threads concurrently; split a generator for each branch of work:

```java
SplittableRandom root = new SplittableRandom(2026L);

SplittableRandom firstTaskRandom = root.split();
SplittableRandom secondTaskRandom = root.split();
```

Each task uses its own generator. This eliminates contention and allows structuring random streams by computational branch.

For parallel results to be reproducible, you must control how generators are split and assigned to tasks. If task order depends on scheduling, do not assume global results stay identical just because the root seed is unchanged. You can assign seeds by stable task ID or preserve the splitting structure.

### 4.3. Shared Random

`java.util.Random` remains a current API and is safe when called concurrently by multiple threads, though sharing a single instance can cause contention. If compatibility with an API taking `Random` is required, it can be used; for new code, consider `RandomGenerator`, `ThreadLocalRandom`, or `SplittableRandom` depending on the workload.

Do not use `new Random()` for secret data. Its default seed does not turn `Random` into a CSPRNG.

## 5. SecureRandom for Security Data

`SecureRandom` is the cryptographic random generator in `java.security`. It provides data-generation methods such as `nextBytes()`, `nextInt()`, and `nextLong()` aimed at resisting prediction under the security model supported by the provider.

Typically, create a single instance and reuse it:

```java
import java.security.SecureRandom;

private static final SecureRandom SECURE_RANDOM = new SecureRandom();
```

`SecureRandom` is designed to be safe when used concurrently by multiple threads. There is no need to create a new instance per request; reusing an application-managed instance generally avoids repeated initialization and seeding overhead.

Do not self-seed `SecureRandom` with timestamps, sequence numbers, user IDs, or predictable data. The provider is responsible for initializing an appropriate random source. Calling `setSeed()` with weak values does not make the source safer and can interfere with the implementation's self-seeding mechanism.

### 5.1. Generating random tokens

Example generating a token with 32 random bytes, then encoding it in URL-safe Base64:

```java
import java.security.SecureRandom;
import java.util.Base64;

private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newResetToken() {
    byte[] bytes = new byte[32];
    SECURE_RANDOM.nextBytes(bytes);

    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);
}
```

32 bytes correspond to 256 bits of random data before encoding. URL-safe Base64 makes the token convenient to place in URLs. When using tokens in production, combine with:

- Short expiration times and specific intended purposes.
- Single-use enforcement for password reset or verification tokens.
- Attempt rate limiting and endpoint protection against brute force.
- Storing a hash of the token server-side if the design requires token lookup without storing raw secrets.
- Never logging full tokens in logs, analytics, or error messages.

A good random source does not replace secure token lifecycle management and storage.

### 5.2. Generating fixed-length verification codes

If a six-digit numeric code is needed:

```java
import java.security.SecureRandom;
import java.util.Locale;

private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newVerificationCode() {
    int value = SECURE_RANDOM.nextInt(1_000_000);
    return String.format(Locale.ROOT, "%06d", value);
}
```

`nextInt(1_000_000)` generates uniformly in the range from 0 to 999,999; the `%06d` format preserves leading zeros. A six-digit code has a small search space, so it must be paired with rate limits, short expiration, attempt limits, and binding the code to the specific account or verification session.

### 5.3. Generating bytes for nonces or salts

```java
static byte[] randomBytes(int length) {
    if (length <= 0) {
        throw new IllegalArgumentException("length must be positive");
    }

    byte[] bytes = new byte[length];
    SECURE_RANDOM.nextBytes(bytes);
    return bytes;
}
```

`nextBytes()` generates random data for the application to use as input material. For cryptographic algorithm nonces, in addition to unpredictability, uniqueness or non-reuse rules required by the specific algorithm and key must be satisfied. Merely using random bytes does not replace managing nonces according to the encryption mode's contract.

Salts for password hashing generally do not need to be secret, but must be random and distinct across records. Use `SecureRandom` to generate salts along with an appropriate password-hashing function or KDF; do not use `Random` or an ordinary fast hash as a substitute for password hashing.

## 6. Choosing a SecureRandom Provider and Algorithm

`new SecureRandom()` asks the default security provider for an appropriate implementation. If the system needs to specify an algorithm or provider, use `SecureRandom.getInstance(...)`:

```java
SecureRandom random = SecureRandom.getInstance("DRBG");
```

Algorithm names and support depend on the provider and runtime. Before selecting an explicit algorithm, check the JDK documentation, provider documentation, and deployment requirements across target environments.

You can inspect the selected implementation:

```java
System.out.println(random.getAlgorithm());
System.out.println(random.getProvider().getName());
```

### 6.1. `getInstanceStrong()` is not the default choice for every case

Java provides `SecureRandom.getInstanceStrong()` to obtain the implementation configured as strong by the `securerandom.strongAlgorithms` security property.

```java
SecureRandom strong = SecureRandom.getInstanceStrong();
```

This method can select an implementation with blocking behavior in some environments, especially when waiting for entropy from system sources. "Strong" does not mean every application should call this method on every request. Use the default `SecureRandom` or an organization-approved algorithm/provider, and test latency and entropy configuration in the deployment environment.

Do not switch to an outdated algorithm or unsupported provider just to avoid blocking. If initialization or data generation is slow, identify the provider, entropy source, and how the application creates instances before altering security configuration.

## 7. Why Not Use Random or ThreadLocalRandom for Tokens?

Ordinary PRNGs are optimized for simulation or computation, not for unpredictability. If the seed or internal state can be inferred, an attacker can predict subsequent values or narrow down the search space.

Unsafe patterns:

```java
// Do not use for tokens or session IDs.
Random random = new Random();
int token = random.nextInt();

// Do not use for OTPs or reset codes.
int code = ThreadLocalRandom.current().nextInt(1_000_000);
```

These patterns may be suitable for simulations, non-sensitive random choices, or test data, but do not satisfy CSPRNG requirements.

Do not build your own CSPRNG by hashing timestamps, concatenating UUIDs with counters, or taking `Math.abs(random.nextInt())`. Use `SecureRandom` and Java's standard cryptographic APIs.

## 8. Generating Numbers in a Range Properly

Java's bounded generation methods generally help avoid modulo bias:

```java
int dice = SECURE_RANDOM.nextInt(6) + 1; // 1..6
long index = SECURE_RANDOM.nextLong(100); // 0..99
double ratio = SECURE_RANDOM.nextDouble(0.0, 1.0); // [0.0, 1.0)
```

For `nextInt(bound)`, `bound` must be greater than 0 and the returned value lies in `[0, bound)`. For `nextInt(origin, bound)`, `origin` is inclusive and `bound` is exclusive. The corresponding overloads on `RandomGenerator` and `SecureRandom` allow choosing a range without taking modulo manually.

### 8.1. Avoiding modulo bias

Do not write:

```java
int value = random.nextInt() % 10;
```

The modulo operator does not produce a uniform distribution if the count of input values is not divisible by 10; the result can also be negative. Use:

```java
int value = random.nextInt(10);
```

For tokens or verification codes, call the bounded method on `SecureRandom`, not on an ordinary generator.

### 8.2. Avoiding bugs with Math.abs

Do not use `Math.abs(random.nextInt()) % bound` to generate non-negative numbers. `Math.abs(Integer.MIN_VALUE)` remains negative due to `int` representation limits. Use `nextInt(bound)` or `nextInt(origin, bound)` to clearly specify the desired range.

## 9. Seeds and Reproducibility

A seed determines the initial state of a PRNG. For simulation generators, a fixed seed helps recreate results:

```java
SplittableRandom first = new SplittableRandom(12345L);
SplittableRandom second = new SplittableRandom(12345L);

for (int i = 0; i < 3; i++) {
    System.out.println(first.nextLong() == second.nextLong());
}
```

If two generators use the same implementation and seed and are called in the same sequence, their corresponding results will match.

For long-term simulations, record:

- The algorithm/generator name.
- The seed and how it was generated.
- The JDK or runtime version if reproduction across environments is needed.
- The generator splitting structure for parallel tasks.
- The order and number of calls to generation methods.

### 9.1. Do not use fixed seeds for security data

Do not initialize `SecureRandom` with timestamps, counters, user IDs, or a fixed seed committed in source code. Doing so can weaken the unpredictability provided by the provider.

`SecureRandom.setSeed()` has the semantics of supplementing seed material into the generator's state; it is not an API for resetting a reproducible pseudo-random sequence like `SplittableRandom`. In ordinary application code, let the provider initialize its entropy source automatically and do not call `setSeed()` with predictable data.

## 10. Testing Logic That Uses Randomness

Separating an algorithm from the number generator makes tests reproducible. For non-security logic, accept `RandomGenerator` as a parameter:

```java
static int chooseBucket(RandomGenerator random, int bucketCount) {
    return random.nextInt(bucketCount);
}
```

In tests:

```java
RandomGenerator testRandom = new SplittableRandom(1234L);
int bucket = chooseBucket(testRandom, 8);
```

A fixed seed makes investigating test failures easy. If you need to test distributions, use appropriate statistical tests and avoid expecting one specific sequence across all algorithms.

For security features, maintain a clear boundary around `SecureRandom`. Do not replace `SecureRandom` with `SplittableRandom` just to make tests easy to reproduce in production. You can inject a separate abstraction in tests, but the production API must ensure an insecure source cannot accidentally be configured.

## 11. Performance and Lifecycle Management

Generator selection affects throughput and contention:

- `ThreadLocalRandom` is well suited for simple number generation across many independent threads.
- `SplittableRandom` fits models that split generators per computational branch.
- `Random` is thread-safe, but a shared single instance can become a point of contention.
- `SecureRandom` has costs depending on provider, algorithm, and entropy source; reusing an application-managed instance is usually better than creating new ones repeatedly.

Do not optimize by replacing `SecureRandom` with an ordinary PRNG at a security boundary. If performance needs improvement, benchmark the actual workload, inspect the provider, and consider instance management strategies while preserving security requirements.

## 12. Selection Matrix

| Need | Suitable choice | Avoid using |
|---|---|---|
| Simulation needing a fixed seed | `SplittableRandom` or generator selected via `RandomGeneratorFactory` | `SecureRandom` when security is unneeded and reproduction is required |
| Multiple threads generating numbers for jitter or ordinary choices | `ThreadLocalRandom.current()` | Sharing an unsuitable generator across all threads |
| Parallel computation needing child generators | `SplittableRandom.split()` | Sharing a single `SplittableRandom` concurrently |
| Tokens, session IDs, reset links | `SecureRandom.nextBytes()` | `Random`, `ThreadLocalRandom`, `SplittableRandom` |
| OTPs or verification codes | `SecureRandom.nextInt(bound)` | Timestamps, counters, or modulo on ordinary PRNGs |
| Salts, nonces, or challenges | `SecureRandom` combined with algorithm rules | Self-seeding or `Math.random()` |
| Cryptographic keys | JCA/JCE APIs such as `KeyGenerator` with proper configuration | Assembling random numbers manually with wrong length/algorithm |

## 13. Security Checklist

- Determine whether the value is a secret or affects access control.
- Use `SecureRandom` for tokens, session IDs, OTPs, salts, nonces, and security challenges.
- Do not use `Random`, `ThreadLocalRandom`, `SplittableRandom`, or `Math.random()` for secrets.
- Do not self-seed `SecureRandom` with timestamps, counters, or predictable values.
- Use `nextBytes()` or bounded methods on `SecureRandom`; avoid modulo bias.
- Choose token length according to security requirements and store tokens securely.
- For OTPs, add expiration, rate limiting, and attempt limits.
- For nonces, obey the uniqueness requirements of the algorithm and key in use.
- Do not log tokens, secrets, or key material.
- Verify the provider/algorithm and measure behavior in the deployment environment.
- Reuse generators according to their thread-safety contract; never share non-thread-safe implementations across threads.

## 14. Design Principles

- Use `RandomGenerator` and PRNG implementations for simulations, tests, and non-sensitive selections.
- Use a fixed seed when reproduction is needed, while recording the algorithm and configuration.
- Use `ThreadLocalRandom` for concurrent tasks without security or custom-seed requirements.
- Use `SplittableRandom` and `split()` when partitioning parallel simulation work.
- Use `SecureRandom` for any value that must be unpredictable to an adversary.
- Do not infer security solely from the `RandomGenerator` interface or the random-looking appearance of an output sequence.
- Use bounded methods to generate numbers in a range; do not apply modulo manually or use `Math.abs`.
- Do not self-seed `SecureRandom` with weak data and do not call `getInstanceStrong()` out of habit without checking requirements and the provider.
- Separate test random sources from security random sources in dependency design.

Choosing the right random source starts with one question: must the result be reproducible, or must it resist prediction? PRNGs such as `SplittableRandom` and `ThreadLocalRandom` fit simulations and calculations; `SecureRandom` is for security data. Distinguishing these two goals keeps programs both testable and safe from weakening secret values.

## References

- [Java SE 21 API — `RandomGenerator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGenerator.html): common abstraction for pseudo-random number generators.
- [Java SE 21 API — `RandomGeneratorFactory`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGeneratorFactory.html): selecting and instantiating RandomGenerator algorithms.
- [Java SE 21 API — `SplittableRandom`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SplittableRandom.html): splittable generator for parallel computation.
- [Java SE 21 API — `ThreadLocalRandom`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): generator bound to the current thread.
- [Java SE 21 API — `SecureRandom`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographic random generator, providers, and strong algorithms.
- [Java SE 21 API — `UUID`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/UUID.html): `randomUUID()` for random UUIDs.
- [JEP 356 — Enhanced Pseudo-Random Number Generators](https://openjdk.org/jeps/356): the RandomGenerator API family and modern PRNG algorithms.
