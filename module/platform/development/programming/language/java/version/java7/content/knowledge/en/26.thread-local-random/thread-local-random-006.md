# ThreadLocalRandom: Distinguishing Ordinary Randomness from Cryptographic Randomness

## 1. Why can choosing the wrong random generator become a vulnerability?

Java provides multiple APIs for generating random values, yet **not every random generator is suitable for generating secrets**. A number that looks unpredictable when printed to the screen is not enough to stop an attacker from deducing subsequent values. Conversely, using a cryptographic generator for every minor UI choice can introduce unnecessary cost and complexity.

The lesson **"Distinguishing Ordinary Randomness from Cryptographic Randomness"** belongs to the **`ThreadLocalRandom`** topic of the Java 7 module. Its core concepts and APIs remain valid on **Java 17+**:

- **Ordinary randomness:** pseudorandom data used for load balancing in algorithms, simulations, non-sensitive sampling, dice numbers in non-wagering games, and retry jitter delays.
- **Cryptographic randomness:** data that must resist prediction by an adversary able to observe the system, used for access/reset tokens, session secrets, OTPs, nonces/IVs when required by a security protocol, and similar secrets.
- **`ThreadLocalRandom`:** fast and avoids contention when multiple threads need ordinary randomness; **not cryptographically secure**.
- **`SecureRandom`:** Java's API for a cryptographically strong random number generator; the default choice when generating values that **must resist prediction**.

**Decision rule:** ask "if an outsider can predict the next value, could it lead to unauthorized access, forgery, or financial gain?" If yes, the requirement is **security-sensitive**; do not use `ThreadLocalRandom`, `Random`, `Math.random`, or `SplittableRandom` as the source of secrets.

## 2. How do an ordinary PRNG and a CSPRNG differ?

### 2.1. Pseudorandom Number Generator (PRNG)

A pseudorandom number generator (PRNG) produces a sequence of numbers from internal state/seed via a deterministic algorithm. Values may be distributed well enough for statistical tasks or load distribution. However:

- Reasonable distribution **does not** prove unpredictability.
- An ordinary PRNG algorithm can leak its state or future sequence once part of its output is observed.
- Having an initial seed that "looks random" does not automatically turn an algorithm into a CSPRNG.
- Speed and contention when multiple threads share one instance vary across APIs.

### 2.2. Cryptographically Secure PRNG (CSPRNG)

A CSPRNG is designed to resist prediction even when an adversary knows the algorithm and can observe outputs. It also requires suitable entropy/seeding sources, algorithmic design, and proper execution mechanisms.

In Java, `java.security.SecureRandom` is the standard API for this need. Using it **does not automatically solve** other factors: token length, encoding, token storage, expiration, rate limiting, replay protection, session management, log protection, and user permissions.

### 2.3. Do not treat "statistically neat" as a security certificate

A die sequence showing nearly equal proportions across `1..6` over millions of samples **says nothing about** whether an outsider can accurately predict the next value. Distribution frequency tests do not substitute for cryptographic evaluation.

**Concept pair to remember:**

| Property | Ordinary PRNG | CSPRNG |
| --- | --- | --- |
| Primary goal | Efficiency, distribution suited to application | Unpredictability for security purposes |
| Output looks random | Yes | Yes |
| Designed to resist adversarial prediction | Not necessarily | Yes |
| Suitable for reset/session tokens | **No** | **Yes, with proper additional design** |
| Seed controllable in tests | Depends on implementation | Should not tie security tests to a fixed seed |
| Choices in Java | `ThreadLocalRandom`, `Random`, `SplittableRandom` depending on problem | `SecureRandom` |

## 3. `ThreadLocalRandom`: advantages and limits

### 3.1. Primary purpose

`java.util.concurrent.ThreadLocalRandom` was introduced in Java 7 and remains valid. The Java 17 Javadoc describes it as a random number generator **isolated to the current thread**. In a multithreaded program, typical calls are:

```java
int slot = ThreadLocalRandom.current().nextInt(0, 8);
long delayMs = ThreadLocalRandom.current().nextLong(100, 500);
double sample = ThreadLocalRandom.current().nextDouble();
```

This is a method-body snippet with `import java.util.concurrent.ThreadLocalRandom`; there is no fixed stdout because the results are random.

The ranges above are:
- `nextInt(0,8)`: integer values `0..7`, **8 excluded**.
- `nextLong(100,500)`: `100..499`, **500 excluded**.
- `nextDouble()`: in `[0,1)`.

The Java API also provides `nextInt(bound)`, `nextLong(bound)`, `nextDouble(origin,bound)`, and corresponding variants. Apply the **inclusive origin, exclusive bound** semantics accurately.

### 3.2. Why `current()`?

`ThreadLocalRandom.current()` retrieves the generator of **the thread executing the call**. Using `current().nextX(...)` right where a random number is needed allows threads to generate numbers without contending over a shared `Random` seed.

**Do not pass a `ThreadLocalRandom` instance obtained on thread A to thread B** and use it directly. The Javadoc states that instance methods should be invoked by the current thread; obtain `current()` at the point of use.

### 3.3. No manual seeding

Per the Java 17 Javadoc, calling:

```java
ThreadLocalRandom.current().setSeed(42L);
```

**always throws `UnsupportedOperationException`.** `ThreadLocalRandom` initializes its seed internally and does not support setting a thread's seed to replay the same sequence. This is not a JDK bug, nor a cue to use reflection on private fields.

If you want to test logic against a fixed sequence, the modern solution is to **extract the random source into a dependency** and supply a deterministic generator/fake in unit tests rather than "forcing a seed" onto `ThreadLocalRandom`.

### 3.4. No cryptographic guarantees

Oracle Java 17 explicitly states that `ThreadLocalRandom` is **not cryptographically secure**. Even when configuring a system property related to secure seeding, **do not mistake a regular PRNG's seed for a CSPRNG guarantee**. Values emitted by `ThreadLocalRandom` must not be used as secrets.

## 4. `SecureRandom`: for values that must be hard to guess

`java.security.SecureRandom` is Java's API for a cryptographically strong random number generator.

Example token creation:

```java
SecureRandom secure = new SecureRandom();
byte[] tokenBytes = new byte[32]; // 256 bits
secure.nextBytes(tokenBytes);

String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(tokenBytes);
```

This is a snippet importing `java.security.SecureRandom` and `java.util.Base64`. An unpadded URL-safe Base64 string of 32 bytes has **43 characters**, yet **the token must never be printed into logs** in a real system. A 32-byte length supplies **256 bits of random input data**; actual security still depends on entropy, system, and protocol rather than bit count alone.

### 4.1. Six-digit OTP

```java
int codeNumber = secure.nextInt(1_000_000);
String sixDigits = String.format("%06d", codeNumber);
```

There are exactly 1,000,000 possibilities from `000000` to `999999`. Using `String.format("%06d", ...)` preserves leading zeros. A six-digit code is **not strong enough to act as a long-lived bearer token**: it must have a short lifetime, attempt/rate limits, user/transaction binding, and replay protection.

### 4.2. Nonce, salt, and IV are not the same thing

- **Session/reset token:** needs unpredictability, sufficient entropy, limited lifecycle, and secure storage/comparison.
- **Password hashing salt:** usually needs uniqueness/non-repetition per value and is not secret; still normally generated randomly using a safe source and stored alongside the hash.
- **Encryption nonce/IV:** requirements **depend on the algorithm/mode**, sometimes demanding **uniqueness** more than mere "unpredictability." For example, AES-GCM must never reuse the same nonce with the same key; follow protocol and crypto library specifications rather than calling `nextBytes` and assuming all collision risk is gone.
- **Signing keys / encryption keys:** use `KeyGenerator`/`KeyPairGenerator` key-creation APIs with the right provider/algorithm, rather than slicing numbers from `ThreadLocalRandom`.

### 4.3. Provider/entropy and performance

`new SecureRandom()` picks a configured provider implementation per runtime. `SecureRandom.getInstanceStrong()` selects according to the platform's strong-algorithms policy, yet **can be slower or block depending on the entropy source/provider**; do not default to it for every UI effect.

Evaluate actual crypto/provider configuration and latency requirements rather than picking solely by method name. Avoid manually setting low-entropy seeds from constants, PIDs, or timestamps to "help security"; let `SecureRandom` initialize itself safely via the provider unless the system has a vetted dedicated entropy workflow.

## 5. Purpose-driven API selection matrix

| Actual need | Common choice | Why |
| --- | --- | --- |
| Non-wagering dice demo | `ThreadLocalRandom.current().nextInt(1,7)` | Fast, bounded, non-secret |
| Internal task processing order | `ThreadLocalRandom` | Avoids contention among workers |
| Jitter for retries and backoff | `ThreadLocalRandom` | Usually only needs randomization to avoid synchronized load spikes |
| Non-sensitive data sampling | `ThreadLocalRandom`/`RandomGenerator` | Needs distribution and performance |
| Reproducible simulation | `Random(seed)` or seedable generator | Actively rerun the same case |
| Decoupled random generator dependency | `RandomGenerator` (Java 17+) | Testability, swappable algorithms |
| Session/access token | `SecureRandom` | Must resist prediction |
| Password reset / account verification secret | `SecureRandom` | Attackers have incentive to guess tokens |
| Six-digit OTP | `SecureRandom` + rate limiting/TTL | CSPRNG alone does not make an OTP strong enough |
| Encryption nonce | Crypto API + mode's nonce rules | **Uniqueness and key scoping** are critical |
| Symmetric/asymmetric keys | `KeyGenerator`/`KeyPairGenerator` | Use APIs designed for the algorithm |
| Randomness from untrusted user input | Validate input first | Random output does not replace validation |

**There is no single best random API for every problem.** Start from the threat model and business correctness, then consider performance.

## 6. Why don't `Random`, `Math.random`, and `SplittableRandom` replace `SecureRandom`?

`Random` can be initialized with a seed to produce a deterministic sequence; Java SE 17 notes it is not cryptographically secure. `Math.random()` likewise uses an ordinary generator suited to non-security needs. `SplittableRandom` is useful for splitting separate random streams in parallel processing/simulations; it also does **not** become a CSPRNG.

`java.util.random.RandomGenerator` is an **interface** added in Java 17 to unify many algorithms under one API. **Merely implementing `RandomGenerator` does not mean an object is a CSPRNG**. The injected source must be chosen by requirement: a deterministic seedable generator for tests/simulations; `SecureRandom` or an appropriate crypto API for security.

### 6.1. An anti-pattern example

```java
// WRONG for password-reset tokens:
long resetToken = ThreadLocalRandom.current().nextLong();
```

A 64-bit random-looking `long` still cannot substitute for a CSPRNG designed for the threat model. Never rely on "outsiders don't know the seed" as proof of security.

### 6.2. Does UUID solve everything?

`UUID.randomUUID()` generates a random v4 UUID and in Java SE 17 uses a cryptographically strong random source per the API description; however, **a UUID is also an identifier whose format and bit count are not purely dedicated to secrets**. Choose tokens with entropy, format, scope, and lifecycle tailored to security needs rather than using "UUID" as a rubber stamp. Avoid exposing structured/permission-bearing IDs: a random-looking ID does not replace authorization checks.

## 7. Proper bounded randomness

### 7.1. Do not use arbitrary modulo for security

Error-prone approach:

```java
int value = Math.abs(random.nextInt()) % 6;
```

This is a **counterexample**. `Math.abs(Integer.MIN_VALUE)` stays negative, and modulo can create uneven distributions when the range does not evenly divide the output space size. In cryptography, modulo bias can shrink security margins or leak information helpful to attacks.

Use the built-in bounded API:

```java
int dice = ThreadLocalRandom.current().nextInt(1, 7);
int otp = new SecureRandom().nextInt(1_000_000);
```

In a real service, a properly managed `SecureRandom` can be reused instead of allocating a new object on every request if provider and concurrency design permit.

### 7.2. Bound is exclusive

For `nextInt(origin, bound)`:
- `origin` is **inclusive**.
- `bound` is **exclusive**.
- `origin >= bound` is invalid input and throws `IllegalArgumentException`.
- `nextInt(bound)` requires `bound > 0`.

Contract tests check the range, not a specific random output.

### 7.3. Avoid arithmetic overflows

Writing `int range = max - min + 1` yourself can overflow if `min`/`max` are very wide. Use the JDK's `origin`/`bound` API overloads and validate inputs; if a range is invalid, fail clearly rather than taking modulo over negative values.

## 8. Compiled & run Java 17+ example: ordinary and security

The program below **never prints real tokens, salts, or OTPs**. Instead it prints stably verifiable traits: values within bounds, sample counts, `setSeed` being unsupported, token length, and OTP formatting.

Save the full file **`RandomPurposeDemo.java`**:

```java
import java.security.SecureRandom;
import java.util.Base64;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RandomPurposeDemo {
    static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
    }

    static void ordinaryRandom() throws Exception {
        int bounded = ThreadLocalRandom.current().nextInt(10, 20);
        check(bounded >= 10 && bounded < 20, "exclusive bound");
        System.out.println("ordinary.boundValid=true");
        AtomicBoolean good = new AtomicBoolean(true);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            Future<?>[] results = new Future<?>[4];
            for (int i = 0; i < results.length; i++) {
                results[i] = pool.submit(() -> {
                    for (int j = 0; j < 1_000; j++) {
                        int dice = ThreadLocalRandom.current().nextInt(1, 7);
                        if (dice < 1 || dice > 6) good.set(false);
                    }
                });
            }
            for (Future<?> result : results) result.get(5, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
            check(pool.awaitTermination(5, TimeUnit.SECONDS), "pool shutdown");
        }
        check(good.get(), "invalid sample");
        System.out.println("ordinary.parallelSamples=4000");
        System.out.println("ordinary.parallelBoundsValid=true");

        boolean unsupported = false;
        try {
            ThreadLocalRandom.current().setSeed(42L);
        } catch (UnsupportedOperationException expected) {
            unsupported = true;
        }
        check(unsupported, "setSeed should be unsupported");
        System.out.println("ordinary.setSeedUnsupported=true");
    }

    static void securityRandom() {
        SecureRandom secure = new SecureRandom();
        byte[] bytes = new byte[32];
        secure.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
        check(bytes.length == 32, "token bytes");
        check(token.matches("[A-Za-z0-9_-]{43}"), "token encoding");
        System.out.println("security.tokenBytes=32");
        System.out.println("security.tokenUrlSafeLength=43");

        int otp = secure.nextInt(1_000_000);
        String sixDigits = String.format("%06d", otp);
        check(sixDigits.matches("[0-9]{6}"), "otp digits");
        System.out.println("security.otpSixDigits=true");

        byte[] salt = new byte[16];
        secure.nextBytes(salt);
        check(salt.length == 16, "salt length");
        System.out.println("security.saltBytes=16");
    }

    public static void main(String[] args) throws Exception {
        ordinaryRandom();
        securityRandom();
        System.out.println("checks=PASS");
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac -encoding UTF-8 RandomPurposeDemo.java
java RandomPurposeDemo
```

**Exact verified stdout:**

```text
ordinary.boundValid=true
ordinary.parallelSamples=4000
ordinary.parallelBoundsValid=true
ordinary.setSeedUnsupported=true
security.tokenBytes=32
security.tokenUrlSafeLength=43
security.otpSixDigits=true
security.saltBytes=16
checks=PASS
```

### 8.1. Reading the output accurately

- `ordinary.boundValid=true`: a value with random origin 10 and bound 20 satisfies `10 <= x < 20`.
- `ordinary.parallelSamples=4000`: four workers each generate 1,000 values; `Future.get` ensures `main` waits for each worker to finish or propagates exceptions.
- `ordinary.parallelBoundsValid=true`: all values fall in `1..6` per contract; **this does not prove they are hard to predict**.
- `ordinary.setSeedUnsupported=true`: `ThreadLocalRandom.current().setSeed(42)` throws `UnsupportedOperationException` per the Javadoc.
- `security.tokenBytes=32`: the CSPRNG buffer is filled with 32 bytes, and the Base64URL token string has 43 characters; actual bytes/token change every run.
- `security.otpSixDigits=true`: the code has exactly six digits, including leading zeros; **the real OTP is not printed**.
- `security.saltBytes=16`: a 16-byte salt buffer is generated; one cannot infer from this alone that any given password-hashing protocol is secure.
- `checks=PASS`: the program checks the stated contracts; **it is not a security-audit certification**.

### 8.2. Why not assert fixed random values?

`ThreadLocalRandom` disallows setting a seed, and `SecureRandom` should likewise never have tests relying on a fixed secret sequence. Unit tests should check **range, length, format, exception behavior, thread-safety contracts, and random-consuming logic**, rather than demanding `nextInt` return a specific number.

If logic needs deterministic branch coverage, **inject a controllable random source in tests**. That is a separate testability concern; avoid trying to hack `ThreadLocalRandom`'s internal seed.

## 9. Decoupling the random source from business logic

### 9.1. Wrapper for ordinary purposes

```java
import java.util.function.IntUnaryOperator;
import java.util.concurrent.ThreadLocalRandom;

public final class SimpleChooser {
    static int pickIndex(int size, IntUnaryOperator nextBoundedInt) {
        if (size <= 0) throw new IllegalArgumentException("empty");
        return nextBoundedInt.applyAsInt(size);
    }

    public static int pickProduction(int size) {
        return pickIndex(
                size, bound -> ThreadLocalRandom.current().nextInt(bound));
    }
}
```

This is a standalone example class without `main`, so it has no fixed stdout. In unit tests, pass stubs `bound -> 0` or `bound -> bound - 1` to test first/last branches **without controlling any seed**. In production, trust the source to satisfy the contract or validate results when accepting an untrusted dependency.

For Java 17+, `RandomGenerator` can provide a richer API abstraction than `IntUnaryOperator`. Use an appropriate factory/supplier so a `ThreadLocalRandom` object is never wrongly shared across threads.

### 9.2. For security, never casually inject a weak PRNG

When generating access tokens, type signatures should explicitly express a `SecureRandom` dependency or a **security-mandated crypto random abstraction**. A generic interface that allows passing `new Random(1)` into reset-token generation leaves the system vulnerable to misconfiguration.

You may mock/test a crypto-random boundary at the unit level, yet **production wiring must enforce a CSPRNG source**. Important security tests should run against real `SecureRandom` and evaluate policy/protocol, not only deterministic fakes.

## 10. Misconceptions to eliminate

| Misconception | Reality |
| --- | --- |
| "`ThreadLocalRandom` has ThreadLocal in its name so output is cryptographically harder to predict." | It targets multithreaded efficiency, **not a CSPRNG** |
| "The seed is generated automatically so it's safe for password resets." | Automatic seeding differs from crypto unpredictability; do not use for tokens |
| "`setSeed` helps unit-test `ThreadLocalRandom`." | Javadoc specifies `UnsupportedOperationException` |
| "Just calling `Random(System.nanoTime())` is secure." | Timestamps do not create a CSPRNG |
| "`Math.random()` is good enough because the output looks random." | No guarantee of prediction resistance |
| "`SplittableRandom` is crypto because it has splittable." | Not an API for generating secrets |
| "`RandomGenerator`'s generic name means safe for all use cases." | The interface does not guarantee cryptographic strength |
| "`SecureRandom` guarantees tokens never collide." | Collisions remain possible; handle uniqueness if the protocol demands it |
| "`SecureRandom.getInstanceStrong` is always faster or better for every app." | Depends on provider, entropy, latency, and policy |
| "A 6-digit token is strong enough if generated by `SecureRandom`." | No; needs rate limiting, TTL, binding, and replay protection |
| "A random UUID replaces authorization." | ID format does not grant permissions |
| "Using modulo after `nextInt` is always fair." | Can introduce modulo bias and `Integer.MIN_VALUE` bugs |
| "If a chi-square test passes, security is achieved." | Distribution tests do not prove unpredictability |
| "Printing tokens for debugging is harmless." | Logging tokens can expose access rights |
| "A fixed seed makes randomness truly random." | Fixed seeds provide reproducibility, not security |

## 11. Frequently asked questions

**1. When should `ThreadLocalRandom.current()` be used?**  
When each worker in a multithreaded program needs ordinary, non-secret randomness.

**2. When is `SecureRandom` mandatory?**  
When an adversary could exploit predicting the value: session/reset/access tokens, OTPs, protocol-mandated secret nonces/IVs, or equivalent secrets.

**3. What if we only randomize UI or retry timing?**  
`ThreadLocalRandom` is usually appropriate; cryptographic tokens are unnecessary for ordinary jitter.

**4. Does `ThreadLocalRandom` allow calling `setSeed`?**  
No; the method throws `UnsupportedOperationException`.

**5. Can ordinary random outcomes be tested via exact expected values?**  
Not with `ThreadLocalRandom`. Decouple the random source from logic and inject a deterministic source in unit tests.

**6. Is well-distributed randomness cryptographically secure?**  
No. Distribution is only one requirement and does not guarantee unpredictability against an adversary.

**7. Does `SecureRandom` produce strictly unique tokens?**  
No. If strong uniqueness is needed, add existence checks or uniqueness protocols in the consuming system.

**8. Does Base64URL-encoding a token increase entropy?**  
No. Encoding only changes representation without adding entropy to the input bytes.

**9. Why can't a six-digit OTP be a long-lived session token?**  
It has only one million possibilities; guessing must be rate-limited, with a TTL and proper context binding.

**10. Can `SecureRandom.nextInt(bound)` be used?**  
Yes. When a secret number in a range is needed, use the bounded API instead of homebrew modulo.

**11. Should actual reset tokens be logged for investigation?**  
No. Log appropriate ID/correlation metadata; keep secrets out of logs.

**12. Does a "cryptographic" seed in `ThreadLocalRandom` turn the class into a CSPRNG?**  
No. The Javadoc still states instances are not cryptographically secure.

**13. Can `Random` with a fixed seed be used to run simulations?**  
Yes, when reproducibility is required and there is no secret threat model.

**14. Does `SecureRandom` replace access-control checks?**  
No. Secrets are only one part of an authentication/authorization protocol.

**15. Is calling `current()` upfront in `main` and sharing across other threads valid?**  
Not the recommended pattern. Call `ThreadLocalRandom.current()` from the exact thread needing randomness.

## 12. Project selection checklist

- [ ] Identified who can observe outputs and the consequences if predicted.
- [ ] For non-sensitive data, considered `ThreadLocalRandom` and appropriate random generators.
- [ ] For secrets/security-sensitive values, selected `SecureRandom` or the corresponding crypto API.
- [ ] Avoided `Math.random`, `Random`, `SplittableRandom` for reset/session tokens.
- [ ] Avoided calling `setSeed` on `ThreadLocalRandom` to force reproducibility.
- [ ] Avoided sharing `ThreadLocalRandom` instances across threads; called `current` at point of use.
- [ ] Confirmed `origin` is inclusive and `bound` is exclusive.
- [ ] Avoided `Math.abs(nextInt()) % n` for bounded randomness.
- [ ] Avoided mistaking `SecureRandom` for an absolute duplicate-prevention guarantee.
- [ ] When generating OTPs, enforced TTL, rate limits, and replay protection.
- [ ] When generating nonces/IVs, followed uniqueness/size rules per algorithm and key.
- [ ] Kept real token/OTP values out of stdout, metrics, and logs.
- [ ] Evaluated deployment system entropy/provider/config.
- [ ] Decoupled the random source to test logic without hardcoding `ThreadLocalRandom` sequences.
- [ ] Never treated a distribution test as proof of security.
- [ ] Kept error handling and value processing separate from the random source.
- [ ] Compiled and verified Java 17+ examples using `javac`/`java`.

## 13. Conclusion and official documentation

**`ThreadLocalRandom` solves efficient randomness for multithreaded applications, not secret generation.** When safety depends on outsiders being unable to guess outputs, use **`SecureRandom`** and properly manage entropy, length, lifetime, guess limits, reuse/uniqueness, and logs according to protocol.

Do not mistake **clean distribution**, **lack of collisions in a single run**, **thread-local state**, **automatic seeding**, or **an API name containing "random"** for cryptographic security certification. Protection goals and the threat model dictate the randomness method.

Official Java SE 17 documentation:

- [`ThreadLocalRandom`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): `current()`, `setSeed` always rejected, bounded APIs, and non-cryptographic-security warning.
- [`SecureRandom`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): cryptographically strong random number generator, `nextBytes`, providers, and seeding.
- [`Random`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html): ordinary PRNG and seedability for tests.
- [`RandomGenerator`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGenerator.html): new random interface in Java 17.
- [`SplittableRandom`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html): PRNG source for simulation/parallel splitting.
- [`UUID`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/UUID.html): random v4 UUIDs and limitations when used as identifiers.
- [`Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): URL-safe/no-padding encoding.