# SecureRandom.getInstanceStrong and Entropy Source Configuration in Java

**Topic:** Java 8 → Application Cryptography → SecureRandom.getInstanceStrong and Entropy Source Configuration.

**`SecureRandom`** is the Java API for generating cryptographically suitable random data. Starting in **Java 8**, applications can call **`SecureRandom.getInstanceStrong()`** to obtain an implementation chosen according to the platform's security configuration. This API is appropriate when an application needs to generate high-value values such as keys, nonces, or secret tokens and wants to follow the strong `SecureRandom` list published by the JDK/provider.

What must be understood accurately is:

> `getInstanceStrong()` **selects an implementation according to the `securerandom.strongAlgorithms` security property**. It is not the name of a specific algorithm, does not automatically enforce 256-bit strength across all providers, and does not mean every returned byte is a fresh byte of physical entropy.

A `SecureRandom` implementation may use a **DRBG** (Deterministic Random Bit Generator): obtaining a seed from the operating system/provider's entropy source, then using a cryptographic algorithm to produce a secure pseudorandom byte stream. Thus, three layers must be distinguished:

1. **Entropy source:** provides an unpredictable seed, usually the operating system or a hardware/provider source.
2. **RNG/DRBG implementation:** mechanism that generates and optionally reseeds random data.
3. **`getInstanceStrong()`:** mechanism for selecting an implementation from the platform's configured list.

`SecureRandom.getInstanceStrong()` was introduced in **Java 8** and remains a current API. **DRBG**, `DrbgParameters`, `SecureRandom.getParameters()`, and parameterized `reseed`/`nextBytes` overloads were added in **Java 9**. This lesson clearly separates both version milestones and focuses on modern practices, discouraging legacy configuration tricks or manually fabricating entropy from system time.

Foundational examples run on Java 17+; basic `getInstanceStrong()` examples are also Java 8 compatible. DRBG examples require Java 9+ and a provider supporting the requested parameters.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `SecureRandom` differs from `Random`, `ThreadLocalRandom`, and `SplittableRandom`.
2. Use `SecureRandom.getInstanceStrong()` to pick an implementation according to security policy.
3. Distinguish **algorithm**, **provider**, **entropy source**, and **DRBG mechanism**.
4. Read `securerandom.strongAlgorithms`, `securerandom.drbg.config`, and `securerandom.source`.
5. Inspect the actual implementation via `getAlgorithm()`, `getProvider()`, and `getParameters()`.
6. Understand why `getInstanceStrong()` may select different algorithms on Windows, Linux, macOS, or different JDK vendors.
7. Recognize when `nextBytes()`, `generateSeed()`, or `reseed()` may block waiting for entropy.
8. Avoid manually seeding `SecureRandom` with timestamps, `System.nanoTime()`, process IDs, or predictable values.
9. Distinguish `nextBytes()` from `generateSeed()` and `setSeed()`.
10. Use a DRBG with required security strength, reseed capability, and prediction resistance.
11. Configure entropy sources within proper JDK/provider scope, avoiding mechanically copying OS-specific paths.
12. Generate secure tokens and select random integers in a range without modulo bias.
13. Reuse thread-safe `SecureRandom` instances and avoid instantiating generators on every request.
14. Write tests without demanding deterministic outputs from random calls or claiming an RNG is secure based solely on one statistical test.

## 2. What Is `SecureRandom`?

`java.security.SecureRandom` is the class for generating random numbers for cryptographic purposes. It provides familiar APIs:

- `nextBytes(byte[])`: fills an array with random bytes.
- `nextInt()`, `nextLong()`, `nextBoolean()`, and methods inherited from `Random`.
- `nextInt(bound)`: produces an integer within a bounded range.
- `generateSeed(int)`: extracts seed bytes, typically used to seed another RNG.
- `reseed()` (Java 9+): requests fresh entropy to reseed if supported by the implementation.
- `getAlgorithm()` and `getProvider()`: inspects the actual implementation.

Example:

~~~java
import java.security.SecureRandom;

public class SecureRandomBasicsDemo {
    public static void main(String[] args) {
        SecureRandom random = new SecureRandom();

        byte[] bytes = new byte[16];
        random.nextBytes(bytes);

        System.out.println("byteCount=" + bytes.length);
        System.out.println("algorithm=" + random.getAlgorithm());
        System.out.println("provider=" + random.getProvider().getName());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 SecureRandomBasicsDemo.java
java SecureRandomBasicsDemo
~~~

`byteCount=16` is fixed. `algorithm` and `provider` depend on the JDK, operating system, security providers, and environment configuration. Do not hard-code a provider name as an expected assertion in cross-platform tests.

**Never print token/secret contents in production logs.** Log only lengths or non-sensitive metadata when diagnostics are needed.

### 2.1. How Does `SecureRandom` Differ from `Random`?

| API | Primary Purpose | Use for Cryptographic Secrets? |
|---|---|---|
| `java.util.Random` | Pseudorandom numbers for general logic | No |
| `ThreadLocalRandom` | High-performance random for multi-threaded tasks | No |
| `SplittableRandom` | Random for simulation/computation, supports splitting | No |
| `java.security.SecureRandom` | Random for keys, nonces, tokens, and security-sensitive data | Yes |

General generators prioritize convenience or throughput. Never use them for session IDs, reset tokens, API keys, cryptographic nonces, or secret values.

**Note:** `SecureRandom` extends `Random`, so `nextInt()` or `nextLong()` can be called on it. Sharing the superclass **does not strip `SecureRandom` of its security properties**; `SecureRandom`'s implementation supplies an appropriate source of randomness.

### 2.2. Cryptographic Randomness Can Still Be Pseudorandom

The word "pseudo-random" does not mean weak. A DRBG uses a cryptographic algorithm to produce deterministic output from a secret seed that is unpredictable to anyone lacking the internal state/seed. The entropy source supplies the initial seed and can provide fresh input during reseeding.

Dedicated hardware producing "true random" bits for every single token byte is unnecessary. A properly seeded and operated DRBG is the standard model across cryptographic systems.

## 3. What Does `SecureRandom.getInstanceStrong()` Do?

Signature:

~~~java
public static SecureRandom getInstanceStrong()
        throws NoSuchAlgorithmException
~~~

Introduced in **Java 8**, this method returns a `SecureRandom` selected based on the security property:

~~~text
securerandom.strongAlgorithms
~~~

This property belongs to `java.security.Security`, not ordinary system properties. JDK distributions declare the implementations considered strong for that platform. Java SE requires every implementation to provide at least one strong implementation.

**"Strong" here means selected per platform configuration.** The method accepts no parameter requesting 256 bits, does not enforce specific prediction resistance, and does not force every OS to use the same algorithm.

### 3.1. Java 8 Example: Obtaining a Strong Implementation and Generating Bytes

Save as **`StrongRandomDemo.java`**:

~~~java
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;

public class StrongRandomDemo {
    public static void main(String[] args)
            throws NoSuchAlgorithmException {

        SecureRandom random =
                SecureRandom.getInstanceStrong();

        byte[] secret = new byte[32];
        random.nextBytes(secret);

        System.out.println("algorithm="
                + random.getAlgorithm());

        System.out.println("provider="
                + random.getProvider().getName());

        System.out.println("bytes=" + secret.length);
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 StrongRandomDemo.java
java StrongRandomDemo
~~~

**Verified stdout on JDK 24.0.2 / Windows:**

~~~text
algorithm=Windows-PRNG
provider=SunMSCAPI
bytes=32
~~~

The algorithm and provider names may differ on other machines. This example demonstrates how to invoke and inspect the implementation; **it does not claim `Windows-PRNG` is the default on Linux/macOS or every JDK**.

### 3.2. When to Choose `getInstanceStrong`?

Suitable when:

- The application has an explicit policy requiring an implementation from `securerandom.strongAlgorithms`.
- Generating high-value items such as long-lived key material, sensitive tokens, or nonces requiring cryptographic quality.
- You want to follow the strong choice provisioned by the deployment environment's JDK/provider.

For many applications, `new SecureRandom()` is also a valid CSPRNG defined by the API to generate strong random data. Do not infer that every call to `new SecureRandom()` is insecure.

**Choose `getInstanceStrong` when policy requires the configured strong choice**, not merely because the method name sounds stronger.

### 3.3. `NoSuchAlgorithmException` Error

`getInstanceStrong()` can throw `NoSuchAlgorithmException` if no available implementation is found in the configured list. This can occur when:

- The security property is misconfigured.
- The specified provider is not installed.
- The provider does not offer the listed algorithm.
- The JDK environment was altered or provider configurations are inconsistent.

Never silently fall back to `Random`, `ThreadLocalRandom`, or a weaker algorithm. If the application requires a strong generator, **fail startup or reject the security operation**, log a secret-free configuration error, and fix the deployment environment.

## 4. `securerandom.strongAlgorithms`: The Implementation Selection List

`getInstanceStrong()` reads the list of algorithms/providers from the `securerandom.strongAlgorithms` security property.

For example, an environment may show:

~~~text
securerandom.strongAlgorithms=Windows-PRNG:SunMSCAPI,DRBG:SUN
~~~

This is an example configuration specific to a Windows/JDK environment, **not a universal value across operating systems**.

Meaning of each part:

- `Windows-PRNG`: `SecureRandom` algorithm name.
- `SunMSCAPI`: provider name.
- `DRBG`: another `SecureRandom` algorithm.
- `SUN`: corresponding provider.
- Commas separate the listed options.

`getInstanceStrong()` resolves an implementation from the platform's list. Which algorithm/provider is actually chosen must be checked at runtime via `getAlgorithm()` and `getProvider()`.

### 4.1. Do Not Confuse Algorithm Names with Provider Names

~~~java
SecureRandom random = SecureRandom.getInstanceStrong();

System.out.println(random.getAlgorithm());
System.out.println(random.getProvider().getName());
~~~

`getAlgorithm()` returns the algorithm name. `getProvider().getName()` returns the provider supplying the implementation. These two names are not the same concept.

### 4.2. Do Not Hard-Code Providers Without a Requirement

Providers can vary by:

- JDK vendor and version.
- Operating system.
- Bundled providers.
- Configured hardware/PKCS#11 providers.
- Organizational security policy.

Hard-coding `SunMSCAPI`, `SUN`, or a specific provider reduces portability and may bypass hardware providers installed by administrators.

Specify an explicit provider only when there is a verified deployment/compliance requirement and the environment guarantees that provider exists.

## 5. Inspecting Entropy Configuration with `Security.getProperty`

Key properties:

| Security Property | Role |
|---|---|
| `securerandom.strongAlgorithms` | List of algorithm/provider pairs used by `getInstanceStrong()` |
| `securerandom.drbg.config` | Configuration for the `SUN` provider's DRBG; can select mechanism, algorithm, and default instantiation parameters |
| `securerandom.source` | Default entropy source used by certain implementations, including the `SUN` provider's DRBG |

Read security properties using **`Security.getProperty(...)`**:

~~~java
import java.security.Security;

public class SecureRandomPropertyProbe {
    public static void main(String[] args) {
        String[] keys = {
                "securerandom.strongAlgorithms",
                "securerandom.drbg.config",
                "securerandom.source"
        };

        for (String key : keys) {
            System.out.println(
                    key + "=" + Security.getProperty(key));
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 SecureRandomPropertyProbe.java
java SecureRandomPropertyProbe
~~~

**Observed stdout on JDK 24.0.2 / Windows:**

~~~text
securerandom.strongAlgorithms=Windows-PRNG:SunMSCAPI,DRBG:SUN
securerandom.drbg.config=
securerandom.source=file:/dev/random
~~~

This reflects the configuration observed in one specific runtime. The value of `securerandom.source` can be implementation/provider-dependent and must not be interpreted in isolation as proof that every provider on Windows opens a Unix file. Read the deployed JDK/provider documentation and inspect the active implementation.

**Do not use `System.getProperty("securerandom.strongAlgorithms")` to read Security properties.** `System` properties and `Security` properties are two separate configuration namespaces.

### 5.1. Viewing Security Settings from the Command Line

On JDKs supporting this option, security settings can be viewed via:

~~~bash
java -XshowSettings:security -version
~~~

Output depends on the JDK, providers, and runtime configuration. This is an environment inspection tool, not an output to assert as identical across all machines.

## 6. Configuring Entropy Sources: Three Properties That Do Different Things

A common misconception is that changing `securerandom.source` automatically changes the algorithm chosen by `getInstanceStrong()`. The two are independent.

### 6.1. `securerandom.strongAlgorithms`

Determines **which implementations are considered strong for selection**.

For instance, the list may contain `DRBG:SUN` or another native/hardware implementation. Adding an algorithm name does not make that algorithm stronger; the provider must actually supply the implementation and satisfy policy.

### 6.2. `securerandom.drbg.config`

Configures the `SUN` provider's DRBG. In the JDK reference implementation, this property can specify:

- DRBG mechanism, such as `Hash_DRBG` or `CTR_DRBG`.
- DRBG algorithm, such as `SHA-256` or `AES-256`.
- Default security strength.
- Default capabilities regarding reseeding and prediction resistance.

According to Oracle Java SE 26 documentation, `SUN` DRBG defaults to **Hash_DRBG with SHA-256** when unconfigured; default instantiation requests **128 bits**, does not require prediction resistance, and has no personalization string. This describes the reference JDK `SUN` implementation, not a commitment across all providers.

### 6.3. `securerandom.source`

Specifies the default entropy source used by certain implementations. In `SUN` DRBG, JDK documentation explicitly states the system entropy source is determined by this property. That implementation's `generateSeed(int)` also reads directly from this system entropy source.

**This is not a portable API for an application to inject an arbitrary byte array of entropy.** Value interpretation and OS source access depend on the JDK/provider and operating system.

### 6.4. Where Configuration Lives in Modern JDKs

Security properties are typically loaded from:

~~~text
<JAVA_HOME>/conf/security/java.security
~~~

This is the standard location in modern JDKs; exact paths may vary by vendor/package.

Oracle allows security properties to be configured statically in the security properties file or modified dynamically via `Security.setProperty(...)`. However, these settings are JVM-wide and affect many components.

**Do not mutate global properties per request.** If an organization needs to change them:

1. Identify security requirements and permitted providers.
2. Read the corresponding JDK/provider documentation.
3. Update configuration in a managed deployment environment.
4. Restart processes if configurations/implementations were already initialized and need reloading.
5. Verify actual properties and algorithm/provider after deployment.
6. Run latency, entropy readiness, and security acceptance tests on the exact target OS/JDK.

Never blindly copy a `securerandom.source` line from a Linux machine to Windows or vice versa.

## 7. Entropy Source and DRBG: Operational Model

A conceptual model:

~~~text
OS / hardware / environmental noise
              |
              v
       Entropy source
              |
       seed / reseed input
              |
              v
          DRBG
     (Hash_DRBG, CTR_DRBG...)
              |
        nextBytes(...)
              |
              v
        random bytes
      for application
~~~

**The entropy source** provides an unpredictable seed. **The DRBG** uses the seed to produce large volumes of pseudorandom output via a cryptographic algorithm. Upon reseeding, the DRBG absorbs fresh entropy according to provider mechanisms.

Do not treat 32 bytes of DRBG output as 32 bytes of independent physical entropy sampled straight from a sensor. Security depends on the seed source, DRBG, reseeding behavior, provider, and configuration.

### 7.1. Operating System Entropy Sources

Modern operating systems typically provide a kernel CSPRNG fed by entropy gathered from devices and environmental noise sources. JDK/providers may use native OS APIs, entropy devices, or hardware providers.

For example, on Linux:

- `/dev/urandom` provides output from the kernel CSPRNG.
- `/dev/random` has its own blocking semantics.
- `getrandom()` defaults to the urandom source and waits for the entropy pool to initialize before returning data in default blocking mode.

Per current Linux man-pages, for most applications use `/dev/urandom` or `getrandom()` without `GRND_RANDOM`; reading `/dev/random` or using `GRND_RANDOM` can block for long periods and add complexity. Exact details still depend on kernel/version.

**Do not apply Linux rules to Windows/macOS**, and do not assume every JDK provider invokes the same OS interface.

### 7.2. Never Fabricate Entropy from Timestamps

The following values are not trustworthy entropy sources for seeding a cryptographic generator:

~~~java
System.currentTimeMillis();
System.nanoTime();
new Random().nextLong();
Thread.currentThread().getId();
ProcessHandle.current().pid();
~~~

They can be guessed, have small ranges, or correlate with system state. Combining multiple predictable values does not create strong entropy.

Let `SecureRandom`/the provider obtain seeds from the platform-configured and managed entropy source.

### 7.3. Entropy Does Not Equal Throughput

True entropy may be harvested more slowly than a DRBG produces output. A DRBG allows generating many bytes from an initial seed and reseeding per appropriate mechanisms. It is unnecessary to ask the kernel for fresh bytes on every `nextBytes` call.

## 8. Why Can `SecureRandom` Block?

`SecureRandom` documentation notes that depending on implementation, the following methods may block while gathering entropy:

- `generateSeed(int)`.
- `reseed()`.
- `nextBytes(byte[])`.

A new `SecureRandom` PRNG can be lazily seeded. The first `nextBytes` call may trigger self-seeding from the implementation's chosen entropy source.

**Not every `getInstanceStrong()` call blocks**, and not every strong implementation uses a blocking source. Actual behavior depends on provider, OS, configuration, and entropy source readiness.

### 8.1. Separate Instantiation Time from Byte Generation Time

When investigating slowness:

1. Time `SecureRandom.getInstanceStrong()`.
2. Time the first `nextBytes()` call separately.
3. Time subsequent `nextBytes()` calls.
4. If using `generateSeed` or `reseed`, time them separately.
5. Record JDK version, provider, algorithm, OS/kernel, and entropy configuration.

If you only measure object instantiation time, you may miss lazy seeding overhead on first use.

### 8.2. Handling Applications Requiring Stable Latency

- Initialize and warm up `SecureRandom` during controlled startup if appropriate for the system.
- Measure real latency inside containers/VMs and production-equivalent hosts.
- Ensure the OS entropy pool is ready when the service begins serving requests.
- Inspect provider and entropy source configurations rather than switching to a weak RNG.
- Monitor initialization latency and provider errors.
- Never silently fall back to `Random` when `SecureRandom` is slow or fails.

Warm-up shifts waiting time from the first request to startup; it does not eliminate the entropy requirement.

### 8.3. Do Not Assume "Blocking" Means "More Secure"

An implementation named `NativePRNGBlocking` may use a blocking source on its platform, yet the name does not replace evaluating the provider, OS, and security policy. Select a specific algorithm only when there is a confirmed requirement and matching implementation documentation.

## 9. Never Manually Seed `SecureRandom` with Predictable Data

This is a very serious security flaw:

~~~java
// DO NOT use:
SecureRandom random = new SecureRandom();
random.setSeed(System.currentTimeMillis());
~~~

`setSeed(...)` **supplements caller-provided seed material**; it is not an "enable security mode" command. If `setSeed` is called before the first `nextBytes`/`reseed`, a `SecureRandom` PRNG will skip its default self-seeding. The caller becomes responsible for ensuring the seed has sufficient entropy.

### 9.1. Anti-Patterns

~~~java
random.setSeed(System.nanoTime());
random.setSeed(new Random().nextLong());
random.setSeed(userId);
random.setSeed(processId);
random.setSeed(123456789L);
~~~

These sources are predictable or too narrow in range. Never use them to replace the platform's entropy source.

### 9.2. Is Calling `setSeed` Manually Needed?

In ordinary applications, **no**. Create `SecureRandom` via the appropriate constructor or factory, then call `nextBytes`/`nextInt`.

If a system has a specialized seed management design, use an evaluated entropy source and follow provider documentation. Never mix self-constructed predictable data into a generator and claim it is secure.

### 9.3. `setSeed(byte[])` vs `setSeed(long)`

- `setSeed(byte[])`: mixes a seed byte array into the state.
- `setSeed(long)`: uses eight bytes from a `long`; exists for `Random` compatibility.
- Neither proves the input seed contains entropy.
- If called before the first generation, the caller is responsible for ensuring the seed is sufficiently unpredictable.

Never call `setSeed(long)` with a clock, counter, or ID.

### 9.4. `SecureRandom(byte[] seed)`

The seed-accepting constructor also requires a proper seed from the caller. Never use fixed seeds in production code:

~~~java
// Do not use for production secrets:
new SecureRandom(new byte[] {1, 2, 3, 4});
~~~

Fixed seeds destroy required unpredictability. For cryptographic randomness, use self-seeding constructors/factories or configured providers.

## 10. `nextBytes`, `generateSeed`, and `reseed` Differ

| Method | Purpose | Notes |
|---|---|---|
| `nextBytes(byte[])` | Generate random bytes for application use | Used for tokens/nonces/secret bytes |
| `generateSeed(int)` | Generate seed bytes to seed another RNG | May read entropy source directly and block |
| `setSeed(...)` | Supplement with caller-provided seed | Caller must supply sufficient entropy |
| `reseed()` | Pull fresh entropy from entropy source to reseed | Java 9+, provider may not support it |
| `getSeed(int)` | Static API to obtain seed bytes | Kept only for backward compatibility; prefer instance + `generateSeed` |

### 10.1. Generating Tokens with `nextBytes`

~~~java
byte[] tokenBytes = new byte[32];
random.nextBytes(tokenBytes);
~~~

This is the standard way to generate 32 random bytes for a token. `32` bytes correspond to 256 bits of output data; ultimate security still depends on generator security strength and how the token is managed.

### 10.2. When to Use `generateSeed`?

For example, when implementing another RNG and needing seed bytes from `SecureRandom`'s seed source:

~~~java
byte[] seed = random.generateSeed(32);
~~~

Do not call `generateSeed` in place of `nextBytes` everywhere. The two methods have different purposes and may take different entropy paths depending on the provider.

### 10.3. Reseeding Is Not Required After Every Request

DRBGs can reseed automatically based on seed-age limits/provider mechanisms. Applications can call `reseed()` when required, if supported by the implementation. Do not call `reseed` indiscriminately on every request, as it can increase latency or consume entropy unnecessarily.

`reseed()` was added in Java 9 and can throw `UnsupportedOperationException` if unsupported by the provider.

## 11. DRBG in Java 9+: Requesting Strength and Capabilities

Java 9 introduced `DrbgParameters` to describe instantiation and byte-generation requirements for a DRBG.

Three key concepts:

- **Security strength:** required strength in bits.
- **Capability:** requirement for reseeding and/or prediction resistance support.
- **Personalization string:** data distinguishing purpose/instance; it does not replace an entropy source.

Common capabilities:

| Capability | Meaning |
|---|---|
| `NONE` | No extra reseed/prediction resistance capabilities required |
| `RESEED_ONLY` | Requires reseeding support |
| `PR_AND_RESEED` | Requires prediction resistance and reseeding |

`PR_AND_RESEED` expresses required/supported capability. To request prediction resistance for a specific generation call, pass `DrbgParameters.NextBytes` with `predictionResistance=true`.

### 11.1. Creating a DRBG with 256-Bit Strength

Save as **`ConfiguredDrbgDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.DrbgParameters;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;

public class ConfiguredDrbgDemo {
    public static void main(String[] args)
            throws GeneralSecurityException {

        byte[] personalization =
                "application-token-v1".getBytes(
                        StandardCharsets.UTF_8);

        SecureRandom drbg = SecureRandom.getInstance(
                "DRBG",
                DrbgParameters.instantiation(
                        256,
                        DrbgParameters.Capability.PR_AND_RESEED,
                        personalization));

        byte[] output = new byte[32];

        drbg.nextBytes(
                output,
                DrbgParameters.nextBytes(-1, true, null));

        DrbgParameters.Instantiation actual =
                (DrbgParameters.Instantiation)
                        drbg.getParameters();

        System.out.println("algorithm="
                + drbg.getAlgorithm());

        System.out.println("provider="
                + drbg.getProvider().getName());

        System.out.println("strength="
                + actual.getStrength());

        System.out.println("reseed="
                + actual.getCapability().supportsReseeding());

        System.out.println("predictionResistance="
                + actual.getCapability()
                        .supportsPredictionResistance());

        System.out.println("bytes=" + output.length);
    }
}
~~~

Compile and run on Java 9+:

~~~bash
javac -encoding UTF-8 ConfiguredDrbgDemo.java
java ConfiguredDrbgDemo
~~~

**Verified stdout on JDK 24.0.2 / `SUN` provider:**

~~~text
algorithm=DRBG
provider=SUN
strength=256
reseed=true
predictionResistance=true
bytes=32
~~~

### 11.2. A Request Does Not Mean Every Provider Can Satisfy It

`getInstance("DRBG", params)` requires a provider supporting at least the specified parameters. If no provider can satisfy them, instantiation can fail with an appropriate security exception.

Do not catch the exception and silently create a weaker DRBG. Decide explicitly:

- Does the application strictly require 256 bits?
- Is prediction resistance required?
- Does the deployed provider/device support it?
- If unsupported, must the system reject the operation or use another approved configuration?

### 11.3. Inspecting Effective Parameters

After instantiation, call `getParameters()` to read the **effective parameters**. Passed requests and effective parameters need not have identical objects/representations, but the implementation must meet at least the accepted request.

For non-DRBG implementations or providers that do not use parameters, `getParameters()` may be `null`. Never cast blindly:

~~~java
if (random.getParameters()
        instanceof DrbgParameters.Instantiation) {

    DrbgParameters.Instantiation actual =
            (DrbgParameters.Instantiation)
                    random.getParameters();

    System.out.println(actual.getStrength());
}
~~~

### 11.4. Personalization Strings Are Not Passwords or Secret Seeds

A personalization string distinguishes purpose/instance during DRBG instantiation. For example, `"application-token-v1"` is merely a context label.

Never put passwords, private keys, secret tokens, or sensitive data into the personalization string. It is not an entropy source and does not turn a weak seed into a strong one.

## 12. `getInstanceStrong()` vs Explicit DRBG: Which to Choose?

| Need | Appropriate API |
|---|---|
| Use strong implementation per platform policy | `SecureRandom.getInstanceStrong()` |
| Use JDK default CSPRNG | `new SecureRandom()` |
| Explicitly request DRBG family and parameters | `SecureRandom.getInstance("DRBG", params)` (Java 9+) |
| Inspect selected implementation | `getAlgorithm()`, `getProvider()` |
| Inspect DRBG effective strength/capability | `getParameters()` (Java 9+) |
| Obtain bytes for tokens | `nextBytes(byte[])` |
| Obtain seed for another RNG | `generateSeed(int)` |

**Do not equate these two calls:**

~~~java
SecureRandom a = SecureRandom.getInstanceStrong();
SecureRandom b = SecureRandom.getInstance("DRBG");
~~~

`a` is chosen according to `securerandom.strongAlgorithms`. `b` requests the algorithm named `DRBG` by provider order. A DRBG instance is not automatically the implementation selected by the strong property; conversely, `getInstanceStrong()` may return an algorithm not named `"DRBG"`.

If you want both DRBG and specific strength/capability, request `getInstance("DRBG", DrbgParameters...)` and inspect effective parameters. If organizational policy mandates the property-selected strong implementation, do not bypass policy by asking for a different algorithm.

## 13. Generating URL-Safe Tokens with `SecureRandom`

Tokens typically need:

- Sufficient random bytes.
- No predictable seed.
- Safe encoding for URL/header transport.
- No token logging.
- Appropriate expiration, scope, and revocation mechanisms.

### 13.1. 32-Byte Token Demo

Save as **`SecureTokenDemo.java`**:

~~~java
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public class SecureTokenDemo {
    public static void main(String[] args)
            throws NoSuchAlgorithmException {

        SecureRandom random =
                SecureRandom.getInstanceStrong();

        byte[] bytes = new byte[32];
        random.nextBytes(bytes);

        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);

        System.out.println("rawBytes=" + bytes.length);
        System.out.println("tokenChars=" + token.length());
    }
}
~~~

~~~bash
javac -encoding UTF-8 SecureTokenDemo.java
java SecureTokenDemo
~~~

**Stdout:**

~~~text
rawBytes=32
tokenChars=43
~~~

The length is fixed because 32 bytes encoded in unpadded URL-safe Base64 always yields 43 characters. The token value changes on every run and **must not be printed to stdout**.

### 13.2. Token Length Must Be Based on the Threat Model

32 bytes is a practical choice for a bearer token with 256 bits of random data. Depending on the system, evaluate:

- Online guessing feasibility.
- Rate limiting.
- Token lifetime.
- Permission scope.
- Server-side token storage/hashing.
- Revocation and rotation mechanisms.
- Impact if the token leaks.

Do not treat a long string as secure if generated from timestamps, counters, or predictable data.

### 13.3. Do Not Use UUIDs as an Automatic Substitute

UUIDs have multiple versions and semantics. Never assume every UUID has entropy or unpredictability comparable to a 256-bit `SecureRandom` token. If a protocol requires a secret token, use `SecureRandom` bytes with proper encoding.

## 14. Integers in a Range: Avoiding Modulo Bias

If you need a random number from `0` to `bound - 1`, use:

~~~java
int value = random.nextInt(bound);
~~~

`nextInt(bound)` provides values in the valid range per the `Random`/`SecureRandom` API.

Never write:

~~~java
int value = Math.abs(random.nextInt()) % bound;
~~~

This has two problems:

1. `Math.abs(Integer.MIN_VALUE)` remains negative due to overflow.
2. Using `% bound` directly introduces **modulo bias** if the input value count is not divisible by `bound`.

When selecting a character from an alphabet:

~~~java
char selected = alphabet.charAt(
        random.nextInt(alphabet.length()));
~~~

Ensure the alphabet is non-empty. For Unicode strings with supplementary code points, use a code-point array if selecting by code point rather than UTF-16 code unit.

## 15. Is `SecureRandom` Thread-Safe?

API documentation confirms `SecureRandom` is safe for concurrent use by multiple threads. A provider may declare its service thread-safe; otherwise `SecureRandom` synchronizes relevant SPI calls per contract.

Thus a common pattern is:

~~~java
private static final SecureRandom RANDOM =
        new SecureRandom();
~~~

Or inject a `SecureRandom` instance into services for manageability and testability.

There is no need to instantiate a new `SecureRandom` for every token without clear reason. Repeated creation can repeat initialization/lazy-seeding costs and raise latency.

**Thread-safe does not mean zero synchronization overhead.** At high throughput, measure real workloads, inspect the provider, and consider per-service instance ownership designs. Never switch to `Random` just to avoid locks.

## 16. Testing `SecureRandom` Properly

No simple unit test proves an RNG is cryptographically secure merely by inspecting a few outputs. Quality depends on algorithm, seed, provider, configuration, and environment.

### 16.1. What to Test

- Instantiation succeeds per policy.
- `getAlgorithm()` and provider belong to the permitted set if the organization maintains an allowlist.
- `nextBytes` populates the exact number of bytes.
- Token encoding has the right length/format.
- `nextInt(bound)` always stays within the valid range.
- Configuration failures are not swallowed.
- If using DRBG, effective strength/capability meet requirements.
- If startup latency budgets exist, measure instantiation and first generation separately.

### 16.2. What Not to Test

- Never assert byte output equals a fixed string.
- Never assert two generations must differ as cryptographic proof.
- Never count 0/1 bits and declare the RNG secure.
- Never substitute homegrown statistical tests for algorithm/provider evaluation.
- Never use `setSeed(fixedValue)` to force `SecureRandom` to produce stable results in production-like tests.

### 16.3. Unit Testing Format via Dependency Injection

If your logic only needs to test token encoding, extract a byte-generation interface and supply a fake implementation for unit tests. When testing the actual generator, use a real `SecureRandom` in a separate integration test.

This keeps business-logic tests deterministic without injecting weak seeds into production code paths.

### 16.4. Testing Without Logging Secrets

When testing, log only:

- Byte length.
- Non-sensitive algorithm/provider names.
- Security strength/capability if exposed by the provider.
- Execution time.
- PASS/FAIL result.

Never log tokens, seeds, private keys, or raw output bytes just for debugging.

## 17. Diagnosing Entropy Starvation and Slow Startup

When `SecureRandom` is slow, investigate in order:

1. JDK vendor/version and provider.
2. Value of `securerandom.strongAlgorithms`.
3. Value of `securerandom.drbg.config`.
4. Value of `securerandom.source`.
5. OS/kernel and entropy source status.
6. Physical host, VM, or container environment.
7. Timing of `getInstanceStrong`, first `nextBytes`, `generateSeed`, and `reseed`.
8. Whether a hardware/PKCS#11 provider is in use.

On newly booted VMs/containers, host randomness quality and state can impact initialization latency. Ensure the runtime environment has a working kernel CSPRNG and supported provider configuration.

**Never work around slowness by seeding from the clock, skipping entropy initialization, or falling back to `Random`.** Fix the entropy source or pick an approved implementation per security policy.

### 17.1. Separating Entropy Latency from Provider Latency

A hardware provider, HSM, or PKCS#11 module can exhibit latency from device, network, or session overhead. Slowness does not necessarily mean entropy pool exhaustion.

Record the active provider and algorithm before concluding. If a provider is unavailable, handle the error per deployment policy rather than automatically picking an unapproved provider.

## 18. Configuration and Portability Across Operating Systems

Do not apply a single property value across every system without verification.

| Environment | What to Verify |
|---|---|
| Windows | Native/MSCAPI provider, DRBG, entropy source, and security properties |
| Linux | Kernel CSPRNG, `getrandom`, SUN/native provider, boot state |
| macOS | JDK provider and system entropy source |
| Container | Kernel/host, startup, entropy readiness, and runtime provider |
| VM | Hypervisor/guest OS, boot state, and supplied entropy source |
| HSM/PKCS#11 | Provider, device, policy, key generation, and latency |

Names like `NativePRNG`, `NativePRNGBlocking`, `NativePRNGNonBlocking`, `Windows-PRNG`, or `DRBG` are provider-dependent. Never hard-code a name simply because you saw it in one machine's output.

### 18.1. Do Not Mechanically Apply Legacy `/dev/random` and `/dev/urandom` Tricks

Older guides sometimes advise changing `securerandom.source` or passing a JVM flag to avoid blocking. Such advice can depend heavily on JDK version, kernel, and provider.

On modern Linux, the kernel CSPRNG and `getrandom()` have specific semantics; `/dev/urandom` should not be simplistically labeled "insecure," and `/dev/random` is not always necessary for every application.

Rely on current JDK/provider documentation and current Linux man-pages rather than copying configurations from old blog posts into production.

### 18.2. `securerandom.source` Is Not a Portable Path

A value like `file:/dev/random` is a Unix-like path. Windows lacks that filesystem path. Providers may ignore or interpret entropy sources in their own ways.

Do not change this property without knowing which implementation reads it and which algorithms the change affects.

## 19. APIs and Version Milestones

| API | Since | Notes |
|---|---:|---|
| `SecureRandom()` | Java 1.1 | Default `SecureRandom` implementation |
| `SecureRandom.getInstance(...)` | Java 1.2 | Select specific algorithm/provider |
| `SecureRandom.getInstanceStrong()` | **Java 8** | Select per `securerandom.strongAlgorithms` |
| `SecureRandom.nextBytes(byte[])` | Java 1.1 | Generate random bytes |
| `SecureRandom.generateSeed(int)` | Java 1.2 | Generate seed bytes |
| `Security.getProperty(...)` | Java 1.2 | Read security properties |
| `DrbgParameters` | **Java 9** | DRBG instantiation/generate/reseed parameters |
| `SecureRandom.getParameters()` | **Java 9** | Read effective parameters |
| `SecureRandom.reseed()` | **Java 9** | Request reseed |
| `nextBytes(byte[], SecureRandomParameters)` | **Java 9** | Generate bytes with additional parameters |

**If a project targets Java 8 only:** use `getInstanceStrong`, `nextBytes`, `getAlgorithm`, `getProvider`, `Security.getProperty`. Do not use `DrbgParameters`, `getParameters()`, or `reseed()` in Java 8 source code.

**If a project runs on Java 9+:** you can explicitly request DRBG and parameters, while still verifying provider support.

## 20. Common Security Pitfalls

1. **Using `Random` for secret tokens.** Standard `Random` is not a CSPRNG.
2. **Using `ThreadLocalRandom` for session IDs or reset tokens.** It serves concurrency/performance, not cryptographic randomness.
3. **Thinking `getInstanceStrong()` is an algorithm name.** It is a factory method selecting per security property.
4. **Assuming every OS selects the same provider.** Algorithm/provider depend on runtime.
5. **Thinking `getInstanceStrong()` automatically requests 256 bits.** It takes no strength parameter.
6. **Thinking strong always means non-blocking.** An implementation may wait for entropy.
7. **Timing only object creation.** Lazy seeding can happen on the first `nextBytes`.
8. **Calling `setSeed(System.nanoTime())`.** That is a predictable seed.
9. **Calling `setSeed(long)` before the first `nextBytes` without a strong-entropy seed.** Doing so can suppress automatic self-seeding.
10. **Using `new SecureRandom(constantSeed)`.** Fixed seeds are unsuitable for production secrets.
11. **Using `generateSeed` to generate every token.** `nextBytes` is the proper API for directly usable bytes.
12. **Calling `reseed()` on every request.** Offers no general benefit and can increase latency.
13. **Changing `securerandom.source` to fix slowness without identifying the provider.** May not affect the active implementation.
14. **Using `System.getProperty` to read security properties.** Must use `Security.getProperty`.
15. **Hard-coding a provider from a dev machine.** Breaks portability or bypasses managed providers.
16. **Falling back to `Random` when `getInstanceStrong()` fails.** Turns a security misconfiguration into a vulnerability.
17. **Assuming `DRBG` enables prediction resistance by default.** Must inspect effective capabilities and request it during generation.
18. **Equating `getInstanceStrong()` with `getInstance("DRBG")`.** They choose implementations in two different ways.
19. **Trying to craft entropy by combining timestamp, PID, UUID, and counter.** Multiple predictable values do not make a strong seed.
20. **Printing tokens/seeds to logs.** Leaks credentials.
21. **Testing for fixed outputs.** `SecureRandom` is not a deterministic generator for expected values.
22. **Using `% bound` to pick characters.** Introduces modulo bias and negative-index bugs.
23. **Creating a new `SecureRandom` inside every loop.** Repeats initialization and seeding costs.
24. **Assuming thread-safe means zero-cost.** Still measure performance and latency.
25. **Treating a short statistical test as proof of RNG security.** Must rely on algorithm/provider/entropy configuration.
26. **Thinking 32 bytes of output equals 256 bits of physical entropy.** DRBG output does not mean every byte came fresh from an entropy source.
27. **Mutating JVM-wide properties per request.** Security properties are global and impact other components.
28. **Picking an algorithm because its name sounds strong without reading provider docs.** Must understand semantics and environment.
29. **Adding providers of unknown origin.** Providers are part of the trusted computing base.
30. **Claiming FIPS compliance just because `getInstanceStrong` is called.** Requires validated modules/providers and compliant configuration.

## 21. Production Checklist

- [ ] Determined whether the random data is for cryptographic purposes.
- [ ] Avoided `Random`, `ThreadLocalRandom`, `SplittableRandom`, and `Math.random()` for secrets.
- [ ] Chose `getInstanceStrong()` when policy demands the platform's strong implementation.
- [ ] Recorded actual algorithm and provider.
- [ ] Checked `securerandom.strongAlgorithms`.
- [ ] Checked `securerandom.drbg.config` if using `SUN` DRBG.
- [ ] Checked `securerandom.source` for the running provider/OS.
- [ ] Did not copy properties from another machine without evaluation.
- [ ] Did not manually seed with timestamps, counters, PIDs, or constants.
- [ ] Used `nextBytes()` for token/secret bytes.
- [ ] Used `nextInt(bound)` instead of manual modulo.
- [ ] If using DRBG parameters, verified effective strength/capabilities.
- [ ] Did not assume prediction resistance is enabled unless requested and verified.
- [ ] Tested behavior when a provider does not support the requested parameters.
- [ ] Measured instantiation and first generation separately when startup latency matters.
- [ ] No fallback to weak RNGs when security configuration fails.
- [ ] Reused `SecureRandom` appropriately; the class is thread-safe.
- [ ] Never logged seeds, tokens, or private bytes.
- [ ] Tested format/length rather than fixed random outputs.
- [ ] Ensured CI/VM/container environments have an available OS CSPRNG.
- [ ] Used an approved provider/module separately if compliance requirements apply.

## 22. Practice Exercises

### Exercise 1 — Observing the Strong Implementation

Run `SecureRandom.getInstanceStrong()`, print `getAlgorithm()` and `getProvider().getName()`. Run on both Windows and Linux. Why does the output differ?

### Exercise 2 — Reading Security Properties

Write a program printing the three properties `securerandom.strongAlgorithms`, `securerandom.drbg.config`, and `securerandom.source`. Why must `Security.getProperty` be used?

### Exercise 3 — Generating Tokens

Generate 32 bytes with `nextBytes`, encode using unpadded URL-safe Base64. Why is the token 43 characters long?

### Exercise 4 — Comparing Default and Strong

Instantiate `new SecureRandom()` and `SecureRandom.getInstanceStrong()`. Print algorithm/provider. Why can you not conclude the default `SecureRandom` is insecure solely from the method name?

### Exercise 5 — Predictable Seeds

Explain what can happen if `setSeed(System.currentTimeMillis())` is called before the first `nextBytes()`. Why does this method not "add extra security"?

### Exercise 6 — 256-Bit DRBG

Use `DrbgParameters.instantiation(256, PR_AND_RESEED, personalization)`. Check effective strength and capability. If the provider does not support them, what should the system do?

### Exercise 7 — Prediction Resistance

Create a DRBG supporting PR. Call `nextBytes(..., DrbgParameters.nextBytes(-1, true, null))`. How does this differ from ordinary `nextBytes(byte[])`?

### Exercise 8 — Blocking

Measure instantiation time and the first `nextBytes()` time. Why separate the two measurements?

### Exercise 9 — Modulo Bias

Write two ways to select a character from an alphabet: `nextInt(length)` and `nextInt() % length`. Explain why the first is more correct.

### Exercise 10 — Unit Testing

Design a unit test for a token-generation service without asserting a specific token value. Separate format tests from generator/provider checks.

### Exercise 11 — Configuring Source

Read current JDK documentation and explain the role of `securerandom.source`. Why should `/dev/random` not be applied across every OS?

### Exercise 12 — Compliance

If an application must comply with FIPS, list what must be verified about the provider/module, operating mode, algorithms, and deployment configuration. Why is calling `getInstanceStrong()` alone insufficient to prove compliance?

## 23. Review Questions and Answers

**1. What is `SecureRandom` used for?** — Generating cryptographically suitable random data.

**2. Which Java version introduced `getInstanceStrong()`?** — Java 8.

**3. Which property does `getInstanceStrong()` select from?** — `securerandom.strongAlgorithms`.

**4. Is `getInstanceStrong()` an algorithm name?** — No, it is a factory method.

**5. What must every Java SE implementation support?** — At least one strong `SecureRandom` implementation.

**6. Why can algorithm/provider differ across OSes?** — Providers and security configurations differ.

**7. What is `Security.getProperty` used for?** — Reading security properties.

**8. What does `securerandom.drbg.config` control?** — DRBG configuration for providers supporting this property, such as `SUN`.

**9. What does `securerandom.source` control?** — The default system entropy source for certain implementations, such as `SUN` DRBG.

**10. What is a DRBG?** — Deterministic Random Bit Generator, generating pseudorandom output from a seed.

**11. Is every DRBG byte fresh physical entropy?** — No.

**12. What is `nextBytes` used for?** — Generating random bytes for application use.

**13. What is `generateSeed` typically used for?** — Obtaining seed bytes to seed another RNG.

**14. Should `setSeed(System.nanoTime())` be called?** — No.

**15. What effect does `setSeed` before the first `nextBytes` have?** — It can suppress automatic self-seeding; the caller must supply a seed with sufficient entropy.

**16. Which Java version introduced DRBG and `DrbgParameters`?** — Java 9.

**17. What does `getParameters()` return?** — Effective parameters if supported by the implementation; may be `null` for implementations not providing parameters.

**18. What does `PR_AND_RESEED` mean?** — Requests support for prediction resistance and reseeding.

**19. How do you request prediction resistance for a generation call?** — Use `nextBytes(bytes, DrbgParameters.nextBytes(-1, true, additionalInput))`.

**20. Is `SecureRandom` thread-safe?** — Yes, per the API contract.

**21. Should you create a new instance for every token?** — Usually no; reuse instances appropriately.

**22. Where can blocking occur?** — Depending on the implementation, `generateSeed`, `reseed`, or `nextBytes` may block when gathering entropy.

**23. Should you fall back to `Random` if `getInstanceStrong` fails?** — No, if the business logic requires strong randomness.

**24. How many characters is 32 random bytes encoded in unpadded URL-safe Base64?** — 43 characters.

**25. Should tokens be printed to logs?** — No.

**26. Should `nextInt() % bound` be used?** — No; use `nextInt(bound)` to avoid modulo bias.

**27. Does `getInstanceStrong()` automatically guarantee FIPS compliance?** — No; a validated provider/module and compliant configuration are required.

**28. Should `securerandom.source` be changed just to speed things up without understanding the provider?** — No.

**29. Should `SecureRandom` be tested against fixed outputs?** — No; test contracts, lengths, formats, provider policies, and errors.

**30. How do an entropy source and a DRBG differ?** — The entropy source supplies an unpredictable seed; the DRBG uses that seed to generate cryptographic output.

## 24. Summary

**`SecureRandom.getInstanceStrong()` obtains a `SecureRandom` implementation from the strong list configured by the JDK/provider.** It is useful for critical cryptographic data, but does not replace understanding providers, entropy sources, DRBGs, and deployment requirements.

Key points to remember:

- `SecureRandom` is the API for cryptographic randomness; never replace it with `Random`, `ThreadLocalRandom`, or `SplittableRandom`.
- `getInstanceStrong()` arrived in Java 8 and selects per `securerandom.strongAlgorithms`.
- The chosen algorithm/provider can vary by OS, JDK vendor, and security properties.
- `securerandom.strongAlgorithms`, `securerandom.drbg.config`, and `securerandom.source` serve different roles.
- An entropy source supplies seeds; a DRBG uses seeds to generate output. Output bytes do not equal per-byte fresh physical entropy.
- `nextBytes()` generates bytes for application use; `generateSeed()` produces seed material.
- Never manually seed using clocks, PIDs, counters, or constants.
- DRBG parameters from Java 9 allow requesting strength/capabilities; inspect effective parameters.
- Some implementations may block during initial seed/generate/reseed; measure latency separately and ensure OS entropy readiness.
- `SecureRandom` is thread-safe; reuse instances sensibly.
- Never silently fall back to weak RNGs, log tokens, or assume compliance from an API name.
- Test contracts and formats rather than requiring random outputs to repeat.

### Current Official Documentation

- [Oracle Java SE 26 — SecureRandom: `getInstanceStrong`, `nextBytes`, `generateSeed`, `reseed`, and thread safety](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html)
- [Oracle Java SE 26 — Security: `getProperty`, `setProperty`, and security properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Security.html)
- [Oracle Java SE 26 — DrbgParameters: strength, capability, personalization, and DRBG behavior](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/DrbgParameters.html)
- [Oracle Java SE 26 — DrbgParameters.Instantiation: effective strength/capability](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/DrbgParameters.Instantiation.html)
- [Oracle Java SE 26 — Security Developer’s Guide: SecureRandom, providers, `strongAlgorithms`, and DRBG configuration](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.pdf)
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using DRBGs](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final)
- [NIST SP 800-90B — Recommendation for the Entropy Sources Used for Random Bit Generation](https://csrc.nist.gov/pubs/sp/800/90/b/final)
- [NIST SP 800-90C — Recommendation for Random Bit Generator Constructions, Final 2025](https://csrc.nist.gov/pubs/sp/800/90/c/final)
- [Linux man-pages — random(7): kernel CSPRNG, `/dev/urandom`, `/dev/random`, and `getrandom`](https://man7.org/linux/man-pages/man7/random.7.html)
