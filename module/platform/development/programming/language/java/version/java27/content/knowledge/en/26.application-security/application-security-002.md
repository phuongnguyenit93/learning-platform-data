# SecureRandom and Generating Random Values for Security

In Java 27, many security features require values that are **hard to predict**: password reset codes, session tokens, secret keys, password hashing salts, cryptographic protocol nonces, or one-time verification codes. Using a random number generator that merely “looks unpredictable” is not enough. If an attacker can deduce the next value, they can guess tokens, hijack sessions, or break the security assumptions of cryptographic mechanisms.

Java provides **java.security.SecureRandom** to generate pseudorandom bytes and numbers suitable for many security needs. It is a **cryptographically secure pseudorandom number generator (CSPRNG)** supplied through Java's cryptographic provider architecture. Implementations and entropy sources may vary by environment, but the API is designed for different requirements than **Random**, **ThreadLocalRandom**, or **SplittableRandom**.

This lesson belongs to the **Java Application Security** chapter, focusing on how to generate and use random data safely in modern Java applications. The examples are based on APIs current for Java 27, avoiding predictable seeding techniques or deprecated APIs.

After this lesson, you will be able to:

- Distinguish **statistical randomness** from **cryptographic unpredictability**.
- Use **SecureRandom.nextBytes()** and **nextInt(bound)** for their proper purposes.
- Generate **Base64url** tokens, numeric OTP codes, and salts of appropriate length.
- Understand the differences between **salt**, **nonce**, **IV**, **secret key**, and **authentication token**.
- Avoid **modulo bias**, weak seeds, nonce reuse, and leaking secrets through logs.
- Understand the role of **providers**, **getInstanceStrong()**, **DRBG**, performance, and testing.
- Design additional **expiration, brute-force resistance, access control, storage, and revocation** so random values genuinely serve system security.

## 1. Why Does Security-Grade Randomness Differ from Ordinary Randomness?

Two programs can both produce a sequence of numbers that appears uniformly distributed. However, for security purposes, attackers must **not be able to predict the next secret value**, even if they observe previously emitted values or know how the application generates numbers.

For example:

~~~java
import java.util.Random;

Random random = new Random();

int number = random.nextInt(1_000_000);
~~~

This snippet is valid for simulations, non-security games, or test data. **Random** is not designed to protect secrets against an adversary capable of analyzing output and PRNG state.

For OTPs or tokens, use:

~~~java
import java.security.SecureRandom;

SecureRandom secureRandom = new SecureRandom();

int code = secureRandom.nextInt(1_000_000);
~~~

It is the same **nextInt(bound)** call, but the data source differs: **SecureRandom** is designed with the security properties of a CSPRNG.

### Comparing the Criteria

| Criterion | Ordinary Randomness | Security-Grade Randomness |
|---|---|---|
| Goal | Simulation, load distribution tests, mock data | Preventing guessing of tokens, keys, or nonces when required |
| Uniform distribution | Usually needed | Also needed, but not sufficient |
| Unpredictability of next output | Not a guarantee of ordinary Random | A critical requirement |
| Seed can be public or fixed | Useful for reproducible testing | Unsuitable for production secrets |
| Java examples | Random, SplittableRandom, ThreadLocalRandom | SecureRandom |
| Reproducibility of sequence | Useful in tests | Usually undesirable in production |

**A sequence passing statistical tests does not prove it is cryptographically secure.** Choose the right generator from the start rather than checking whether values “look random” after generation.

## 2. SecureRandom in Java 27

**SecureRandom** resides in the **java.security** package:

~~~java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();
~~~

The no-argument constructor selects an appropriate implementation from the providers configured in the Java environment. It offers familiar APIs such as **nextInt()**, **nextLong()**, **nextBytes(byte[])**, and other methods inherited or implemented under their respective contracts.

~~~java
byte[] bytes = new byte[32];
random.nextBytes(bytes);

int index = random.nextInt(10);
long value = random.nextLong();
~~~

Here:

- **nextBytes(bytes)** fills the allocated byte array with cryptographically secure pseudorandom data.
- **nextInt(10)** returns a value from **0** to **9**.
- **nextLong()** returns a `long` value that may be negative or positive; it does not by itself produce a token structured for URLs.

SecureRandom is backed by the **Security Provider** system. The default algorithm, entropy sourcing, reseeding capability, initialization cost, or blocking behavior may depend on the provider and operating system. Do not assume all JVMs pick the exact same internal algorithm.

### Not Every RandomGenerator Is Meant for Cryptography

Java has random generator APIs aimed at performance, statistical quality, and reproducibility. A fast algorithm or one with a very long period **does not automatically satisfy CSPRNG requirements**. When an API says **security token**, **secret**, **salt**, **nonce**, or **key material**, require SecureRandom or a cryptographic API with an equivalent contract.

## 3. Starting with SecureRandom.nextBytes()

For a **secret token with sufficient entropy**, the simplest initial representation is usually a byte array:

~~~java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();

byte[] tokenBytes = new byte[32];  // 32 bytes = 256 bits.
random.nextBytes(tokenBytes);
~~~

If 32 bytes are generated independently and approximately uniformly under the CSPRNG contract, the value space is:

\[
2^{32\times 8}=2^{256}
\]

This is **256 bits of random data length**, commonly chosen for bearer tokens with high security requirements. Overall security still depends on how tokens are generated, stored, transmitted, and verified.

### Byte Length Differs from String Length

- **16 bytes** correspond to 128 bits.
- **24 bytes** correspond to 192 bits.
- **32 bytes** correspond to 256 bits.

Encoding into a **hex** or **Base64url** string does not create extra entropy; it only changes how the same number of bytes is represented.

A 32-byte value encoded in unpadded Base64url typically yields a **43-character** string, but that does not mean those 43 characters carry 43 times the entropy of an independent random character. The entropy source remains the 32 bytes.

Do not convert arbitrary bytes directly to a `String` using a text charset and treat it as a token: a random byte sequence may contain invalid sequences or characters awkward to pass in URLs and text protocols.

## 4. Generating URL-Safe Tokens with Base64url

Tokens used in URLs or HTTP headers should have a representation composed solely of characters easy to transmit. **URL-safe Base64** uses a URL-friendly alphabet and can omit padding characters when the protocol permits.

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class SecureTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SecureTokens() {}

    public static String createToken() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

Usage:

~~~java
String token = SecureTokens.createToken();

System.out.println(token.length()); // 43
~~~

The program **does not print the token value** so it does not encourage logging secrets. In development, if you need to test the format, check length and valid characters rather than writing real tokens to persistent logs.

### Base64url Is Not Security Encryption

Base64url is merely a reversible encoding. Anyone possessing the token string can decode it back to the original byte sequence.

**A token is secure because its underlying bytes were generated unpredictably, not because Base64url hides its contents.**

### Do Not Generate Tokens from Timestamps or Sequential IDs

Unsuitable examples for bearer tokens:

~~~java
// DO NOT use for authentication secrets:
String token = Long.toString(System.currentTimeMillis());

// DO NOT use for authentication secrets:
String another = "session-" + userId;
~~~

Timestamps, sequential IDs, and predictable strings do not provide the necessary search space. If you only need a non-secret display identifier, design requirements may differ; do not apply the same criteria to every kind of code.

## 5. Bearer Tokens: Entropy Is Only the Starting Condition

A **bearer token** is a secret whose holder can use it to perform an operation or access a resource under the system contract.

Examples:

- Email address verification tokens.
- Password reset tokens.
- Server-issued random session tokens.
- System invitation tokens or limited shared-link access tokens.
- Anti-request-forgery values generated via an appropriate mechanism.

SecureRandom solves **unpredictability** for the token. It **does not automatically solve** other requirements:

| Requirement | Application-Layer Design |
|---|---|
| Expiration | Store and check expiration timestamps on the server |
| Single use | Mark as used or delete/revoke atomically |
| Permission scoping | Bind the token to a purpose and target subject/object |
| Revocation | Maintain a status record or invalidation mechanism |
| Brute-force resistance | Rate limiting, abuse detection, and appropriate log analysis |
| Exposure prevention | HTTPS, never log tokens, protect cookies/headers |
| Cross-context prevention | Classify tokens by **purpose**, audience, and scope |
| Protection if DB leaks | Consider storing only a hash of high-entropy tokens |

A token with 256 random bits can still be insecure if exposed in URLs saved in access logs, transmitted over an unencrypted connection, or left unrevoked after use.

### What Are the Risks of Tokens in URLs?

URLs can end up in browser history, proxy logs, server logs, analytics systems, or other places. For one-time tokens in URLs, you need at minimum: HTTPS, short TTL, single-use semantics, log-minimization design, and an appropriate policy for pages loading third-party resources.

Cookie-based solutions should set protective attributes such as **Secure**, **HttpOnly**, and **SameSite**, while also considering corresponding CSRF protections. Random tokens do not replace cookie configuration and authorization checks.

## 6. Storing Token Hashes Instead of Plaintext

For random tokens **with high entropy**, a common design returns only the **raw token** to the user while the server stores a **digest** to match against when the token is submitted back.

Example using **SHA-256** for a CSPRNG-generated token:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256Token(String token)
        throws NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");

    return digest.digest(
            token.getBytes(StandardCharsets.US_ASCII));
}
~~~

At issuance time:

1. Generate the secret token from `SecureRandom`.
2. Send the raw token to the recipient over a protected channel.
3. Store only the digest, purpose, user/target, TTL, and usage status.
4. When the user submits the token back, compute its digest and look up/compare the corresponding record.
5. Check expiry, purpose, permissions, and single-use state atomically before accepting.

**SHA-256 here is appropriate for hashing high-entropy random tokens**, not as a recommendation to hash user passwords directly with SHA-256. Human-chosen passwords have much lower entropy and require **password hashing** with appropriate computational cost/parameters, such as Argon2id via a trusted library or another suitable mechanism per system policy.

### Comparing Digests

If you need to compare two existing digests directly:

~~~java
boolean match = MessageDigest.isEqual(
        presentedDigest,
        storedDigest);
~~~

**MessageDigest.isEqual(...)** is designed to reduce comparison timing dependence on secret data within the byte comparison itself. However, a system can still leak state via database query timing, returned messages, or other processing steps. A single byte-comparison call should not be viewed as a complete side-channel defense.

## 7. Generating Six-Digit OTPs with SecureRandom

Numeric OTPs typically have a fixed length so users can enter them easily. For a six-digit code:

~~~java
import java.security.SecureRandom;
import java.util.Locale;

SecureRandom random = new SecureRandom();

String otp = String.format(
        Locale.ROOT,
        "%06d",
        random.nextInt(1_000_000)
);
~~~

**nextInt(1_000_000)** produces a number from 0 to 999999. **%06d** pads leading zeros so the result is always six digits long, for example **000042**.

### Common Bug: Losing Leading Zeros

~~~java
// Fails the requirement that codes always be six digits:
String otp = Integer.toString(random.nextInt(1_000_000));
~~~

The number **42** becomes **"42"**, not **"000042"**. For user-entered codes, preserve a consistent format.

### Six Digits Do Not Have 256 Bits of Entropy

A six-digit code space has exactly **1,000,000 possibilities**, equivalent to approximately:

\[
\log_2(1{,}000{,}000)\approx 19{,}93\text{ bits}
\]

Because the space is relatively small, **six-digit OTPs are insecure if unlimited attempts are allowed**. SecureRandom keeps the next code unpredictable from previous ones, but it does not make a six-digit code resistant to online brute force if the server fails to limit attempts.

A practical OTP mechanism needs:

- A short TTL per business policy.
- Failed-attempt limits per user/session/device and anti-abuse controls.
- Issuing a new code and invalidating old codes according to contract.
- Single-use enforcement if it is a one-time verification code.
- Never logging the code or returning it in APIs to unauthenticated callers.
- Protecting the delivery channel while accounting for email/SMS risks.
- Handling races when multiple verification requests arrive concurrently.

**Server-issued random OTPs** differ from **time-based TOTP**: TOTP is computed via HMAC from a shared secret and timestamp rather than calling SecureRandom to generate a fresh code each time. SecureRandom still plays a role when generating the initial TOTP secret.

## 8. Avoiding Modulo Bias When Choosing Within a Range

A seemingly simple approach:

~~~java
// Do not use when uniform distribution across a range is required:
int choice = Math.abs(random.nextInt()) % 10;
~~~

There are two problems:

1. **Math.abs(Integer.MIN_VALUE)** remains negative because its positive counterpart cannot be represented in an **int**.
2. Using **% bound** over a random number space whose size is not divisible by `bound` can introduce **modulo bias**, causing some outcomes to occur more often than others.

The right way for a range from **0 (inclusive)** to **bound (exclusive)**:

~~~java
int choice = random.nextInt(10); // 0..9
~~~

The **nextInt(bound)** method performs the necessary steps to produce an appropriate distribution within the range per the API contract, rather than forcing numbers through a biased modulo operation.

### Choosing an Element from a List

~~~java
import java.util.List;

List<String> options = List.of("A", "B", "C");

String selected = options.get(random.nextInt(options.size()));
~~~

Apply this only when the list is non-empty; when **size() == 0**, **nextInt(0)** throws **IllegalArgumentException**.

If a selection grants privileges or has security value, do not use `ThreadLocalRandom` merely for speed.

## 9. Shuffling a List with SecureRandom

Java provides **Collections.shuffle(List, Random)**, which accepts **SecureRandom** because `SecureRandom` extends `Random`.

~~~java
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

SecureRandom random = new SecureRandom();

List<String> codes = new ArrayList<>(
        List.of("A1", "B2", "C3", "D4"));

Collections.shuffle(codes, random);
~~~

This pattern is useful when shuffling a list with a CSPRNG source. However, the library's shuffle algorithm and the characteristics of each list type must still fit your specific requirements; **shuffling does not encrypt data** and does not replace access control.

If used to issue coupons or distribute rewards from a list, you also need duplicate-issuance prevention, single-use tracking, and server-side controls. Randomness only handles selection/ordering, not the entire set of business rules.

## 10. What Is a Salt in Password Storage?

A **salt** is a per-password/per-record random value supplied to an appropriate **password hashing / KDF** algorithm.

Purpose:

- Ensures records sharing the same password do not automatically produce the same hash output.
- Limits the usefulness of precomputed tables when an attacker obtains hash data.
- Isolates password guessing across different records.

Generating a salt:

~~~java
import java.security.SecureRandom;

SecureRandom random = new SecureRandom();

byte[] salt = new byte[16];
random.nextBytes(salt);
~~~

This is **16 bytes = 128 bits** of random salt, a length commonly used in many password hashing configurations. Final parameters must fit the chosen algorithm/KDF and security policy.

### A Salt Is Not a Secret

A salt normally **does not need to be kept secret**. It can be stored alongside the password hash and algorithm parameters. What matters is that each record has an appropriate, independently generated salt.

### A Salt Does Not Replace Password Hashing

Example **not to use** as a password storage solution:

~~~java
// Insufficient for storing user passwords:
// SHA-256(password + salt)
~~~

A fast hash still allows an attacker to test vast numbers of passwords over time if the database leaks. Use a password hashing mechanism designed for this purpose with appropriate compute/memory cost and a parameter upgrade policy.

Java SE provides cryptographic APIs such as **SecretKeyFactory** and **PBKDF2WithHmacSHA256** on supporting providers; options like **Argon2id** typically require a vetted external library. Never invent your own password hashing scheme by combining ordinary hash functions.

## 11. Secret Keys: Use KeyGenerator When Possible

When a symmetric encryption key is needed, **KeyGenerator** is usually a more suitable API than manually turning a string into bytes:

~~~java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

SecureRandom random = new SecureRandom();

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, random);

SecretKey key = generator.generateKey();
~~~

In this example:

- **KeyGenerator** provides a key for the chosen algorithm.
- **256** is the key length in bits, suitable when the provider and environment support it.
- `SecureRandom` supplies the secure randomness source for key generation.

**Do not print, log, commit to a repository, or directly return keys** through unprotected APIs. Key management, access control, rotation, backup, and revocation are just as important as key generation.

If a key must persist across runs, store it via a proper secrets/key management mechanism. Generating a new key on every restart and then trying to decrypt old data will fail without a key storage policy.

### Do Not Create Keys from Passwords via getBytes()

~~~java
// Do not treat this as a safe AES key:
// byte[] key = password.getBytes(StandardCharsets.UTF_8);
~~~

Human passwords do not have the uniform distribution of a random key and are unlikely to have an appropriate AES byte length. If deriving a key from a password is required, use an appropriate KDF with properly managed parameters and salt.

## 12. IVs and Nonces: Randomness Is Not the Entire Contract

In authenticated encryption such as **AES-GCM**, the **nonce/IV** must satisfy a critical condition: **never reuse the same nonce with the same key**.

A common configuration is a **12-byte (96-bit)** IV:

~~~java
SecureRandom random = new SecureRandom();

byte[] nonce = new byte[12];
random.nextBytes(nonce);
~~~

However, **a 12-byte random length does not guarantee absolute uniqueness**. As the number of ciphertexts under the same key grows, the probability of a nonce collision increases due to the birthday effect. In systems producing very large numbers of ciphertexts, evaluate per-key message limits, rotation policies, and the possibility of using a safely managed nonce counter according to the specific protocol.

### Example Initializing AES-GCM

~~~java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static byte[] encrypt(
        byte[] plaintext,
        SecretKey key,
        SecureRandom random) throws Exception {

    byte[] nonce = new byte[12];
    random.nextBytes(nonce);

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce));

    byte[] ciphertextAndTag = cipher.doFinal(plaintext);

    // In a real protocol, store/transmit the nonce alongside ciphertextAndTag.
    // Never reuse this nonce with the same key.
    return ciphertextAndTag;
}
~~~

The snippet above **only illustrates generating and using a nonce**, not an encryption function with a complete contract, because it does not return the nonce required for decryption. In real implementations, define a ciphertext format with version, nonce, ciphertext, and authentication tag; use AAD when metadata binding is needed, and handle authentication errors on decryption.

**Never reuse a nonce under the same GCM key**, even when the plaintext differs. That mistake can break critical GCM security guarantees.

### Must a Nonce Be Secret?

In many protocols, a nonce/IV **does not need to be secret**, but it must meet the uniqueness or unpredictability requirements for the algorithm. **Salt**, **nonce**, **key**, and **bearer token** have distinct requirements: they cannot be interchanged simply because they are all “random values.”

## 13. Distinguishing Token, Key, Salt, Nonce, and OTP

| Value | Needs Secrecy? | Key Requirements | Typical Lifetime |
|---|---|---|---|
| Bearer token | Yes | Unpredictable, scoped, TTL, revocable | Per session or purpose |
| Encryption/HMAC key | Yes | Proper length/format, secure generation, key management | Per key lifecycle |
| Password hashing salt | Usually no | Appropriately random/unique per record | Stored with the record |
| AES-GCM nonce/IV | Usually no | Never reused with the same key, proper format | Per encryption operation |
| Six-digit OTP | Yes while valid | Unpredictable, TTL, brute-force resistance, single-use | Short |
| Non-secret record ID | Not necessarily | Uniqueness and system compatibility | Depends on data |

**Incorrect example**: using a single random value simultaneously as a **salt**, **nonce**, **key**, and **token** just to save a `SecureRandom` call. These roles must remain separate; in particular, key secrets must be managed independently.

## 14. Do Not Choose Predictable Seeds Yourself

Some practices unsuitable for security:

~~~java
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;

// DO NOT use time as a security seed:
SecureRandom weakIdea = new SecureRandom();
weakIdea.setSeed(System.currentTimeMillis());

// DO NOT use a fixed password as a security seed:
SecureRandom anotherWeakIdea = new SecureRandom(
        "fixed-seed".getBytes(StandardCharsets.UTF_8));
~~~

The code above illustrates **designs to avoid**, not how to configure `SecureRandom`. Depending on the provider, **setSeed(...)** may supplement existing seed state rather than replacing it entirely. Thus, you cannot conclude that such a call always makes the generator predictable, yet **it is not a reliable way to create entropy**, and you certainly should not use a fixed seed to try to reproduce secret sequences in production.

### Recommended Default Approach

~~~java
SecureRandom random = new SecureRandom();

byte[] secret = new byte[32];
random.nextBytes(secret);
~~~

Normally, `SecureRandom` and its provider handle initializing state from an appropriate entropy source. You do not need to manually grab current time, PID, hostname, or a hardcoded string to “add extra security.”

### setSeed() Is Not a Promise of Reproducibility

Even if a provider exhibits deterministic behavior when given a specific seed, **Java does not guarantee the same fixed SecureRandom sequence across all providers/versions for the same seed**. This differs from generating reproducible test data with a non-cryptographic generator.

If an environment has specific cryptographic mandates, configure and verify the provider/algorithm per policy rather than building your own seeding protocol.

## 15. Is getInstanceStrong() Always Better?

Java provides:

~~~java
import java.security.SecureRandom;

SecureRandom strong = SecureRandom.getInstanceStrong();
~~~

**getInstanceStrong()** selects an implementation according to the Java environment's strong-algorithm configuration. It can throw **NoSuchAlgorithmException** if no configuration/algorithm satisfies it.

**Do not assume `getInstanceStrong()` is always the best choice for tokens generated continuously in a web service.** Some implementations/configurations may block while gathering random data or incur significant initialization/generation overhead. Even ordinary `SecureRandom` can block depending on the provider and entropy state in certain environments.

For most applications, **new SecureRandom()** is a sensible starting point. When certification, algorithm, or provider mandates exist, the choice should be decided by system security policy and tested in the real runtime environment.

### Distinguishing “Strong” from “Never Blocks”

The method name **getInstanceStrong** does not promise non-blocking behavior or higher throughput. Cryptographic strength, entropy availability, and availability under heavy load are separate properties that must be evaluated.

## 16. DRBG, Algorithms, and Security Providers

**DRBG** stands for **Deterministic Random Bit Generator**, a type of CSPRNG driven by internal state initialized from appropriate entropy. Modern Java provides APIs for DRBG configurations when supported by the provider.

Example explicitly selecting an algorithm:

~~~java
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;

static SecureRandom createDrbg()
        throws NoSuchAlgorithmException {
    return SecureRandom.getInstance("DRBG");
}
~~~

Whether **getInstance("DRBG")** succeeds depends on the installed and configured providers. Do not assume every customized Java environment or runtime includes the exact same algorithm.

When fine-grained configuration is needed, Java also offers **java.security.DrbgParameters** with options related to strength, capabilities, and appropriate parameters, depending on provider support.

### When Should You Specify a Concrete Algorithm?

- Organizational policy mandates a specific algorithm/provider.
- The system requires certification or a configured FIPS environment.
- Real benchmarks/tests exist for latency or availability.
- A protocol requires specific generator capabilities.

Absent such requirements, hardcoding provider/algorithm names can make code less portable across runtimes. What matters is ensuring a **suitable CSPRNG source and verified configuration**, not writing an algorithm name that looks strong.

### Avoid Estimating Randomness Quality from the Algorithm Name

Code that prints **random.getAlgorithm()** only observes the selected algorithm configuration; it does not prove the system has good entropy or that the entire secret lifecycle is secure.

## 17. generateSeed(), nextBytes(), and reseed()

`SecureRandom` offers several operations whose purposes can be confused:

| API | Primary Meaning | Typical Use |
|---|---|---|
| **nextBytes(byte[])** | Generates cryptographically secure pseudorandom bytes into an array | Default choice for tokens, salts, nonces |
| **generateSeed(int)** | Generates seed bytes, typically for seeding another generator or special seed needs | Unnecessary for most tokens |
| **setSeed(byte[]/long)** | Supplies supplemental/contractual seed material to the provider | Do not invent seeds from time, PID, or passwords |
| **reseed()** / DRBG config | Requests reseeding in supporting environments/implementations | Only when policy and provider require it |

A design mistake is calling **generateSeed(32)** on every request under the impression that “seed bytes must be stronger than `nextBytes`.” **nextBytes()** is the appropriate API for generating standard security-grade pseudorandom data; **generateSeed()** may tap entropy sources via a different path and carry different costs.

There is no need to manually call **setSeed(System.nanoTime())** before every **nextBytes()**. Doing so has no proven security benefit and can complicate generator behavior.

## 18. Reusing SecureRandom and Thread Safety

A single `SecureRandom` instance can be shared across threads under its implementation's synchronization contract. The `SecureRandom` API handles thread safety at the provider/JDK level; if a provider declares a non-thread-safe SPI implementation, Java applies appropriate synchronization to the corresponding calls.

Simple application pattern:

~~~java
import java.security.SecureRandom;

public final class TokenSource {
    private static final SecureRandom RANDOM = new SecureRandom();

    private TokenSource() {}

    public static byte[] newSecret() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return bytes;
    }
}
~~~

Benefits:

- Avoids unnecessarily creating a new `SecureRandom` for every token.
- Centralizes entropy/generation policy in one component.
- Makes it easier to control generation sites and test formats.

However, a shared instance can create **contention** under very high load depending on the provider. If high throughput is needed, measure on the real runtime and consider configuring or partitioning instances per provider documentation; never switch to an insecure PRNG as a security “optimization.”

### Avoid Unnecessary Manual Synchronization

If you only call **nextBytes()** on `SecureRandom`, you usually do not need to manually lock the entire service around it. Conversely, using a thread-safe `SecureRandom` **does not make the surrounding maps, token stores, or business issuance rules thread-safe**.

## 19. Do Not Turn a Small Number into a High-Entropy Token

Unsuitable example:

~~~java
SecureRandom random = new SecureRandom();

String token = Integer.toHexString(random.nextInt());
~~~

Even though the source is a CSPRNG, the result here holds at most around **32 bits of random data**—converting it to hex does not turn it into a 256-bit token.

Similar mistakes:

- Using only **nextInt(1_000_000)** for a session ID.
- Generating 10 characters from an alphabet using a biased modulo or weak seed.
- Taking a very short slice of a 32-byte token as the real secret.
- Combining a timestamp with a small random number and assuming the resulting string length provides enough security.

**Displayed string length does not equal entropy.** Start from an appropriate number of random bytes and encode without arbitrarily truncating.

### Is UUID.randomUUID() Suitable?

**UUID.randomUUID()** generates a version 4 UUID using a random number source conforming to Java's contract. It is useful for many collision-resistant identifier needs, but a v4 UUID reserves bits for version/variant, so it does not contain 128 pure random bits (typically **122 random bits** remain).

For bearer tokens where policy calls for **256 bits of entropy**, a clearer choice is generating **32 bytes with SecureRandom**. A UUID can serve as a public ID while the bearer token remains a separate secret.

## 20. Generating Codes from an Alphabet: Understand the Sample Space

Sometimes a protocol mandates alphanumeric-only tokens. You can pick each character with **nextInt(alphabet.length())**:

~~~java
import java.security.SecureRandom;

static String randomCode(
        SecureRandom random,
        int length) {

    String alphabet =
            "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";

    if (length <= 0) {
        throw new IllegalArgumentException("length must be positive");
    }

    StringBuilder result = new StringBuilder(length);

    for (int i = 0; i < length; i++) {
        int index = random.nextInt(alphabet.length());
        result.append(alphabet.charAt(index));
    }

    return result.toString();
}
~~~

This example omits easily confused characters like `I`, `O`, `0`, and `1` to make the code easier for users to read.

The **maximum entropy** of a code with **N** characters, each chosen uniformly from an alphabet of **A** characters, is:

\[
H=N\times \log_2(A)
\]

For example, a 32-character alphabet provides **5 bits per character** when chosen uniformly; a 12-character code provides at most **60 bits**, far less than a 32-byte token.

Do not use small alphabets and short codes for session tokens requiring strong resistance against guessing. Short user-entered codes must be paired with TTLs, rate limits, and tight permission scopes.

## 21. How Should SecureRandom Be Tested?

Useful test types:

1. **Format tests:** Base64url tokens contain only characters from the valid alphabet and match the expected length.
2. **Boundary tests:** `nextInt(bound)` never returns numbers outside the requested range.
3. **No intentional reuse tests:** secrets are not hardcoded and the same nonce is not reused within a stateful processing unit.
4. **Lifecycle tests:** expired, already-used, or revoked tokens are rejected.
5. **Error-handling tests:** unavailable provider/algorithm, expired connections, token store failures.
6. **Concurrency tests:** multiple threads issuing tokens without sharing unsafe business state.
7. **Authorization tests:** user A's or purpose X's token cannot be used for user B or purpose Y.

Do not write tests like:

~~~java
// Do not turn these into cryptographic criteria:
// assert token1 != token2 on every test run
// assert numeric distribution across 1000 samples is perfectly uniform
~~~

Random values **can collide probabilistically**; small sample counts do not prove a CSPRNG is secure. Collision-probability guarantees must be evaluated by value space, generation count, and threat model, not by expecting “tests always produce distinct values.”

### Testability and Dependency Injection

You can design a class that accepts **SecureRandom** from outside:

~~~java
import java.security.SecureRandom;
import java.util.Objects;

public final class RandomTokenIssuer {
    private final SecureRandom random;

    public RandomTokenIssuer(SecureRandom random) {
        this.random = Objects.requireNonNull(random);
    }

    public byte[] issue() {
        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        return bytes;
    }
}
~~~

This allows tests to pass a controllable component, but in production, **never let a weak deterministic generator or fixed seed be accidentally injected into the secret-issuing system**. You can isolate tests through a token issuer abstraction to test business logic without trying to reproduce cryptographic outputs.

## 22. Complete Standalone Example

The following program **SecureRandomDemo.java** demonstrates:

- Generating a 32-byte Base64url-encoded bearer token.
- Generating a zero-padded six-digit OTP.
- Generating a 16-byte salt for a subsequent password hashing step.
- Generating a 12-byte nonce for AES-GCM and an AES key using `KeyGenerator`.
- Generating an in-range value with **nextInt(bound)**.
- Computing the SHA-256 digest of a high-entropy token and comparing with **MessageDigest.isEqual**.
- Never printing actual values of tokens, OTPs, keys, salts, or nonces.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class SecureRandomDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SecureRandomDemo() {}

    static byte[] randomBytes(int length) {
        if (length <= 0 || length > 1024) {
            throw new IllegalArgumentException("Invalid byte length");
        }

        byte[] bytes = new byte[length];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    static String bearerToken() {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes(32));
    }

    static String sixDigitOtp() {
        return String.format(
                Locale.ROOT,
                "%06d",
                RANDOM.nextInt(1_000_000));
    }

    static byte[] tokenDigest(String token)
            throws GeneralSecurityException {

        MessageDigest digest =
                MessageDigest.getInstance("SHA-256");

        return digest.digest(
                token.getBytes(StandardCharsets.US_ASCII));
    }

    static SecretKey generateAesKey()
            throws GeneralSecurityException {

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        String token = bearerToken();
        String otp = sixDigitOtp();

        byte[] salt = randomBytes(16);
        byte[] nonce = randomBytes(12);

        SecretKey key = generateAesKey();

        byte[] storedDigest = tokenDigest(token);
        byte[] presentedDigest = tokenDigest(token);

        boolean valid = MessageDigest.isEqual(
                storedDigest, presentedDigest);

        System.out.println("tokenChars=" + token.length());
        System.out.println("otpDigits=" + otp.length());
        System.out.println("saltBytes=" + salt.length);
        System.out.println("nonceBytes=" + nonce.length);
        System.out.println("aesAlgorithm=" + key.getAlgorithm());
        System.out.println("digestMatches=" + valid);

        int index = RANDOM.nextInt(10);

        System.out.println(
                "indexInRange=" + (index >= 0 && index < 10));
    }
}
~~~

Sample output:

~~~text
tokenChars=43
otpDigits=6
saltBytes=16
nonceBytes=12
aesAlgorithm=AES
digestMatches=true
indexInRange=true
~~~

Explanation:

1. **RANDOM** is a `SecureRandom` reused across the example.
2. **bearerToken()** generates 32 unpredictable bytes and encodes them as unpadded Base64url; the result contains no authentication info derived from user ID or time.
3. **sixDigitOtp()** uses **nextInt(1_000_000)** to avoid manual modulo and formats to six digits; there is no server-side TTL/rate limit yet because this is only a code-generation demo.
4. **randomBytes(16)** and **randomBytes(12)** illustrate random data at common lengths for salts and nonces; do not turn salts/nonces into secrets that must be treated like keys.
5. **generateAesKey()** uses `KeyGenerator`; it never derives keys from user strings.
6. **tokenDigest()** hashes the high-entropy token to illustrate storing a hash instead of the plaintext token.
7. **MessageDigest.isEqual(...)** compares the two digests. In practice, externally submitted tokens must also undergo checks for expiry, purpose, revocation status, and anti-abuse protection.
8. **indexInRange** only checks the bounds of a single draw; it is not a test proving cryptographic quality.
9. The actual token, OTP, and key values **are never printed**. Real applications also need proper secrets management, access controls, and lifecycle handling.

The program assumes the provider supports 256-bit AES as in typical modern Java environments. If an environment has restricted cryptographic policy, **KeyGenerator.init(256, ...)** may not be accepted; applications must test against actual target policy/providers.

## 23. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Using **Math.random()**, **Random**, **ThreadLocalRandom** for tokens | No CSPRNG contract | Use **SecureRandom** |
| Generating tokens from timestamps or sequential IDs | Predictable | Generate secret bytes with sufficient entropy |
| Generating 32 random bits and encoding into a long string | Entropy remains at most ~32 bits | Choose an appropriate source byte length |
| Converting random bytes directly to UTF-8 | Can produce invalid characters or transport issues | Use Base64url or hex |
| Using **Math.abs(random.nextInt()) % bound** | Modulo bias and `Integer.MIN_VALUE` bug | Use **nextInt(bound)** |
| Fixing the seed to make tokens reproducible | Unsuitable for issuing secrets | Let `SecureRandom`/provider initialize safely |
| Using **getInstanceStrong()** on every request without measuring | May be slow or block depending on environment | Evaluate provider and select per requirements |
| Calling **generateSeed()** instead of `nextBytes` for every token | Hard-to-control cost, unnecessary | Use **nextBytes()** for normal generation |
| Using an AES-GCM nonce multiple times with the same key | Can break GCM security guarantees | Guarantee per-key uniqueness |
| Treating salt like a password or key | Confuses roles and handling | Salt can be public; password hashes/keys need protection |
| Hashing passwords directly with SHA-256 | Vulnerable to password-guessing attacks | Use password hashing with suitable cost parameters |
| Six-digit OTP tokens without rate limiting | Can be brute-forced online | TTL, attempt limits, single-use |
| Writing tokens, OTPs, or keys to logs | Secret leakage | Log safe metadata instead of secrets |
| Using public UUIDs as session secrets for all needs | May not meet entropy policy or permission separation | Create dedicated bearer tokens when needed |
| Using random tokens without scoping permissions | Tokens can be abused outside intended scope | Bind purpose, audience, and expiry |
| Comparing tokens while ignoring used status | Tokens can be replayed | Revoke or mark single-use atomically |
| Checking only format in unit tests and declaring security | Ignores lifecycle and threat model | Evaluate system risks alongside cryptographic policy |
| Choosing provider/DRBG without testing production | Differences in algorithm, entropy, or blocking | Test target environment and policy configuration |

## 24. Security Checklist Before Issuing Random Values

Before using `SecureRandom` in a Java 27 application, ask:

1. Is the generated value a **token**, **OTP**, **salt**, **nonce**, **key**, or merely a **non-secret ID**?
2. Is the generation source **SecureRandom** or a trusted cryptographic API?
3. Does the **actual random bit count** match the purpose and threat model?
4. Are manual modulo operations, fixed seeds, or predictable data being used anywhere?
5. If encoded as a string, is the format URL/header/DB compatible without arbitrarily reducing entropy?
6. If it is a token, does it have **TTL**, purpose, subject/target, permissions, state, and revocation?
7. If it is a short OTP, does it have brute-force protection, failed-attempt limits, and single-use enforcement?
8. When storing tokens, can you store only a **digest of the high-entropy token** instead of the plaintext value?
9. If it is a salt, is a fresh one generated appropriately per record and paired with proper password hashing?
10. If it is a key, is **KeyGenerator/KDF** used and is the secret managed under proper procedures?
11. If it is a nonce/IV, is the **no-reuse with the same key** rule enforced, especially for AES-GCM?
12. Have you avoided logging keys, tokens, or OTPs in logs, metrics, traces, and error messages?
13. Is it clear who generates, stores, verifies, and has permission to revoke the secret?
14. Are the provider/algorithm suitable for the deployment environment, organizational policy, and continuous operation?
15. Has the system been tested for errors, overload, concurrency, secret lifecycle, and database-leak scenarios?

## Conclusion

**SecureRandom** is the standard API to prefer when generating unpredictable bytes and numbers for security in Java 27. Use **nextBytes()** for tokens, salts, and values needing byte sequences; use **nextInt(bound)** to choose uniformly within a range, avoiding manual modulo on CSPRNG output. When text tokens are needed, **Base64url** is an appropriate encoding that preserves the original entropy.

However, **good randomness alone does not build a secure system**. Bearer tokens require TTLs, permissions, revocation, and leak protection; short OTPs require rate limiting; salts must accompany proper password hashing; AES-GCM nonces must be guaranteed never to repeat under the same key; and keys need an independent secret-management lifecycle.

Proper security design means **choosing a reliable generation source, determining the necessary bit strength, and protecting the value's entire lifecycle**, from issuance through verification, expiration, or revocation.
