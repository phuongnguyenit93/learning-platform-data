# Signature.getInstance and Provider Selection in Java: Signing and Verifying EdDSA Properly

> **Context:** This content belongs to the **Signing and Verification** section of the Java 15 module. The lesson focuses on `java.security.Signature.getInstance(...)`, algorithm names, the **security provider** selection mechanism, how to verify which provider is actually used, and handling provider selection errors. `Ed25519`/`Ed448` are EdDSA algorithms introduced in Java 15 and remain available in modern Java APIs (JDK 17, 21, 25...). Examples use **Java 17+**, without preview features or deprecated APIs.

## 1. Distinguishing Algorithm, Engine, and Provider

The Java Cryptography Architecture (**JCA**) separates code that uses cryptography from the algorithm implementation. When calling:

```java
Signature signature = Signature.getInstance("Ed25519");
```

three concepts appear together:

1. **Algorithm** (`"Ed25519"`): the name requesting a **specific digital signature variant**.
2. **Engine class** (`Signature`): a unified API to initialize with a key, feed message bytes, and sign/verify. It provides an interface without forcing the application to depend on a specific cryptographic implementation class.
3. **Security provider**: an implementation registered with JCA or passed directly, supplying the `Signature` service for that algorithm. For example, in Oracle/OpenJDK, the `SunEC` provider supports EdDSA.

Diagram:

```text
Application
    |
    |  Signature.getInstance("Ed25519")
    v
JCA engine: java.security.Signature
    |
    |  find service type = "Signature"
    |  algorithm = "Ed25519"
    v
Selected Security Provider
    |
    |  provider's SignatureSpi / implementation
    v
initSign(privateKey) -> update(messageBytes) -> sign() -> signatureBytes
initVerify(publicKey) -> update(messageBytes) -> verify(signatureBytes)
```

**Key point:** `Signature.getInstance` **does not sign by itself** and **does not generate keys**. It creates an **engine object** to be used in the subsequent steps. To generate a key pair, use `KeyPairGenerator`; to sign, call `initSign`/`update`/`sign`; to verify, call `initVerify`/`update`/`verify`.

A provider is **not** a private key or public key. A provider can handle keys, supply algorithms, and interact with security hardware, but obtaining a `Signature` does not mean you have been granted a key to sign with.

### Examples of Name Distinctions

| Kind | Example | What does it mean? |
| --- | --- | --- |
| Engine | `Signature` | The type of service to use |
| Algorithm | `Ed25519` | The EdDSA variant to execute |
| Algorithm | `Ed448` | Another EdDSA variant; do not mix keys with Ed25519 |
| Algorithm family | `EdDSA` | Algorithm family name; does not pin a curve by that name alone |
| Provider | `SunEC` | ECC/EdDSA provider in Oracle/OpenJDK builds that include it |
| Private key | `KeyPair.getPrivate()` | Used to initialize signing |
| Public key | `KeyPair.getPublic()` | Used to initialize verification |
| Message | `byte[]` | The **exact** bytes being signed and verified |

**Do not** write `Signature.getInstance("SunEC")` to request Ed25519. `SunEC` is a **provider name**, not a signature algorithm name.

## 2. Three Forms of `Signature.getInstance(...)` and Selection Semantics

The official API has three common overloads.

### 2.1. Algorithm Name Only: Let JCA Choose

```java
Signature signer = Signature.getInstance("Ed25519");
```

- JCA searches among the **registered security providers** that support the `Signature` service for `Ed25519`, according to the runtime's priority rules.
- If no suitable implementation exists, it may throw `NoSuchAlgorithmException`.
- In the JDK Reference Implementation, provider selection for certain engines, including `Signature`, may be **delayed until initialization with a key**. Therefore, you should not assume the provider is permanently locked in immediately after `getInstance`.
- This approach is **usually best suited** for ordinary application code: it avoids depending on a specific provider name and lets the runtime choose an implementation capable of handling the key when available.

A typical signing step:

```java
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(messageBytes);
byte[] signed = signer.sign();
```

This is a snippet, assuming `privateKey` and `messageBytes` already exist; it needs to be placed inside a method with appropriate exception handling. A runnable program is in Section 6.

### 2.2. Specifying a Provider Name: Force a Registered Provider

```java
Signature signer = Signature.getInstance("Ed25519", "SunEC");
```

- `"SunEC"` is a **registered provider name** in the running runtime, not a mandatory Java SE choice across all distributions.
- JCA looks up `Signature` for `Ed25519` **only in the specified provider**, without automatically falling back to another provider if that provider does not offer the algorithm or does not accept the key.
- If a provider with that name is **not registered**, it throws `NoSuchProviderException`.
- If the provider is registered but **does not have** a `Signature` service for the requested algorithm, it throws `NoSuchAlgorithmException`.
- If the provider name is `null` or an empty string, it throws `IllegalArgumentException` per the overload contract.

**When to use:** when there is a specific operational requirement such as a policy-approved FIPS provider, a specific PKCS#11/HSM, or running in an environment where the provider set is well known and compatibility-tested. Do not choose a provider name simply because an online example uses that name.

### 2.3. Passing a `Provider` Object: Use a Specific Instance

```java
Provider p = Security.getProvider("SunEC");
if (p == null) {
    throw new IllegalStateException("SunEC is not registered");
}
Signature signer = Signature.getInstance("Ed25519", p);
```

This is a snippet placed in a method that may throw `NoSuchAlgorithmException`. `Security.getProvider` may return `null`; the example checks the state before passing it to `getInstance`.

Differences from the name-based overload:

- `Signature.getInstance(String algorithm, Provider provider)` uses a **specific provider object**.
- Per the API, this object **is not required to be registered** in the system provider list.
- If the provider object is `null`, it throws `IllegalArgumentException`.
- If that provider object itself has no implementation for the algorithm, it throws `NoSuchAlgorithmException`.
- It does not automatically "jump" to another provider when a specific object has been supplied.

Using a `Provider` object is appropriate when the provider has been configured/initialized by the application or a security library/system through a trusted process. Avoid registering a provider globally just for a single call when the overload accepting `Provider` already fits.

### Summary Table of the Three Overloads

| Call | Provider Selection Scope | Notable Conditions | Recommended Usage |
| --- | --- | --- | --- |
| `getInstance("Ed25519")` | Registered providers; chosen automatically by runtime | May use key-based delayed selection in JDK RI | **Default** for ordinary applications |
| `getInstance("Ed25519", "SunEC")` | Registered provider named `SunEC` | Name must exist in registry; no fallback | Managed environments requiring a specific provider |
| `getInstance("Ed25519", providerObject)` | The exact `Provider` object passed | Does not require object to be registered, but it must support the algorithm | Provider configured at the application/HSM/framework layer |

**Clearly separate "algorithm" from "provider":** Java code must state the algorithm matching the signature contract; the provider name/object only decides **who executes that algorithm**.

## 3. Choosing the Algorithm: `Ed25519`, `Ed448`, or `EdDSA`?

Java provides standard names in the **Java Security Standard Algorithm Names** list:

- `"Ed25519"`: EdDSA signatures with the Ed25519 parameter set.
- `"Ed448"`: EdDSA signatures with the Ed448 parameter set.
- `"EdDSA"`: the algorithm **family** name.

Choose the algorithm **according to the protocol and key type**. For example, if the application specifies Ed25519, write it consistently:

```java
KeyPairGenerator kpg =
        KeyPairGenerator.getInstance("Ed25519");
Signature signer = Signature.getInstance("Ed25519");
Signature verifier = Signature.getInstance("Ed25519");
```

**Do not** choose `Ed448` on one side and use an Ed25519 key/signature on the other. A provider rejecting a key may be reported via `InvalidKeyException` in `initSign`/`initVerify`; when signature bytes do not match, `verify` may return `false` or report an appropriate format error.

### Why Does the Name `EdDSA` Sometimes Cause Confusion?

`EdDSA` is a generic algorithm name. A provider may select the parameter set based on the **key** or supplied parameters, but **do not assume every provider applies the same default to every command**.

With well-defined protocol requirements, explicitly choosing `Ed25519` or `Ed448` helps:

1. Make the required variant immediately clear when reading the code.
2. Avoid accidentally picking a provider's default parameters during key generation.
3. Write accurate tests for signature length and format.
4. Bind key/protocol policy to an explicitly stated choice.

Per RFC 8032, an Ed25519 signature is **64 bytes** long; an Ed448 signature is **114 bytes** long. Those are the lengths of the **raw algorithm signature**, not the length of an X.509 SubjectPublicKeyInfo public key or a PKCS#8 private key.

### Do Not Invent Signature Algorithm Names

Do not use strings outside the provider contract such as `"SHA512withEd25519"` thinking Ed25519 is a hash-combined variant following RSA naming patterns. `Ed25519` already defines the entire signature procedure per RFC 8032; the standard JCA name is `"Ed25519"`.

Similarly, do not hash the message yourself and call `Ed25519.sign` on the digest treating it as `Ed25519ph`: you are simply signing **a different message**. If the protocol requires standard prehash/context, you must use a mechanism/provider that genuinely supports the corresponding contract.

## 4. How to Know Which Providers the Runtime Supports?

The list of registered providers can be accessed via:

```java
Provider[] registered = Security.getProviders();
```

For each `Provider`, an individual service can be checked with:

```java
Provider.Service service =
        provider.getService("Signature", "Ed25519");
```

If `service != null`, the provider **advertises a Signature service** for the requested algorithm name. However, this **does not automatically guarantee** the provider accepts every key type or satisfies every configuration policy: to know whether signing/verification works with a **real key**, perform `initSign`/`initVerify` and an appropriate test.

### Runnable Example: Inspecting Providers Without Hard-Coding Names

Create the file **`ProviderDiscoveryDemo.java`**:

```java
import java.security.GeneralSecurityException;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;

public class ProviderDiscoveryDemo {
    public static void main(String[] args)
            throws GeneralSecurityException {
        String algorithm = "Ed25519";
        Provider first = null;
        int candidates = 0;

        for (Provider provider : Security.getProviders()) {
            if (provider.getService("Signature", algorithm) != null) {
                candidates++;
                if (first == null) {
                    first = provider;
                }
            }
        }

        System.out.println("provider.found=" + (candidates > 0));
        if (first == null) {
            System.out.println("Ed25519 unavailable");
            return;
        }

        Signature named =
                Signature.getInstance(algorithm, first.getName());
        Signature object =
                Signature.getInstance(algorithm, first);
        Signature automatic = Signature.getInstance(algorithm);

        System.out.println("byName.same="
                + named.getProvider().getName()
                        .equals(first.getName()));
        System.out.println("byObject.same="
                + object.getProvider().getName()
                        .equals(first.getName()));
        System.out.println("automatic.algorithm="
                + automatic.getAlgorithm());
    }
}
```

Run on **JDK 17+**:

```bash
javac -encoding UTF-8 ProviderDiscoveryDemo.java
java ProviderDiscoveryDemo
```

When the runtime has a provider supporting `Ed25519` (such as standard Oracle/OpenJDK with `SunEC`), stdout is:

```text
provider.found=true
byName.same=true
byObject.same=true
automatic.algorithm=Ed25519
```

If no provider supports the algorithm, the program **does not attempt to create `Signature`**, and instead prints:

```text
provider.found=false
Ed25519 unavailable
```

**Do not hard-code provider names or provider counts into expected output**, because they are **runtime configuration** and vary by JDK distribution, available modules, and installed provider list.

### How to Print the Actual List When Diagnosing

If you want to know the names of the current providers, use the following snippet **inside a method**, after importing `java.security.*`:

```java
for (Provider provider : Security.getProviders()) {
    Provider.Service service =
            provider.getService("Signature", "Ed25519");
    if (service != null) {
        System.out.println(provider.getName()
                + " -> " + service.getAlgorithm());
    }
}
```

The output is **environment data**, with no single fixed string across all machines. For instance, on an Oracle/OpenJDK build you typically see the name `SunEC`, but that name should not be treated as a Java SE standard guarantee across all runtimes.

**Note:** The order from `Security.getProviders()` reflects normal registration order; the JDK Reference Implementation also supports the security property `jdk.security.provider.preferred` to adjust priority for specific algorithms. Therefore, do not always infer the final provider merely by taking the first element in a list and ignoring the key.

## 5. Delayed Provider Selection: Why Call `getProvider()` After Initialization?

The JDK Reference Implementation has a **delayed provider selection** mechanism for certain JCA engines. With `Signature.getInstance(algorithm)` without specifying a provider, the JDK may **defer locking in the provider at object creation time**.

Why?

- A private key may reside in an **HSM, PKCS#11 token**, or a specific provider and be **non-exportable**.
- Software provider A may support `Ed25519` but **be unable to use** token B's non-exportable private key.
- If a provider were selected too early based on the priority list without inspecting the key, `initSign(privateKey)` could fail unnecessarily.
- By delaying until initialization, the JDK can use key information to choose an implementation that accepts the key, **within the limits of available providers/capabilities**.

### Recommended Pattern

```java
Signature signer = Signature.getInstance("Ed25519");
// Do not rush to call signer.getProvider() here.
signer.initSign(privateKey);
Provider selected = signer.getProvider();
// selected reflects the provider chosen after the initSign step.
```

**Rule:** If you do not need to pin a provider, **initialize with the key first**, and only then query `getProvider()` to observe the provider actually serving the operation. This code is a snippet assuming a valid `privateKey`, with `java.security.*` imports and checked exceptions handled.

### What to Avoid

```java
Signature signer = Signature.getInstance("Ed25519");
Provider tooEarly = signer.getProvider(); // May force provider selection.
signer.initSign(privateKey);              // May no longer be re-selected.
```

In the JDK RI, calling `getProvider()` **before delayed selection completes** can cause the first provider to be fixed; that provider might not be able to handle the key you pass afterward.

Once a provider has been chosen (for example, after the first initialization), the JDK does not automatically switch to another provider for subsequent initializations on the **same instance**. If you need selection based on a **new key**, call `Signature.getInstance(...)` to create a new engine and then `initSign(newKey)`, rather than reusing an instance with a fixed provider.

**Scope of this rule:** this is documented behavior for the **JDK Reference Implementation**; do not assert that every security provider, every JVM, and every engine has the exact same provider selection timing. With overloads specifying `providerName` or `Provider`, the application has **pinned the provider upfront**, with no automatic selection of another provider.

### Inspecting `getProvider()` and `getAlgorithm()` for the Right Purpose

| Method | Question Answered |
| --- | --- |
| `signature.getAlgorithm()` | What algorithm/algorithm name was requested for this engine object? |
| `signature.getProvider()` | Which provider object was used/selected by the engine? |
| `signature.getProvider().getName()` | Registered name or name declared by the provider |
| `Security.getProviders()` | Providers currently registered with the runtime |
| `provider.getService("Signature", algorithm)` | Does the provider advertise the corresponding signature service? |

`getAlgorithm()` is **not** a way to find the provider name. `getProvider()` also does **not** verify that a private key resides in a secure keystore or is authorized for use; that is a separate key-governance and provider-configuration concern.

## 6. Complete Java Example: JCA Automatically Selecting a Provider to Sign/Verify

Create the file **`Ed25519AutoProviderDemo.java`**. The example avoids hard-coding a provider name and uses only `Ed25519` as the algorithm contract. It demonstrates the proper sequence **generate key → create Signature → initSign → get provider → update → sign → initVerify → update → verify**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class Ed25519AutoProviderDemo {
    public static void main(String[] args)
            throws GeneralSecurityException {
        String algorithm = "Ed25519";

        KeyPairGenerator kpg =
                KeyPairGenerator.getInstance(algorithm);
        KeyPair pair = kpg.generateKeyPair();

        byte[] original = "order=501;amount=100"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changed = "order=501;amount=101"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance(algorithm);
        signer.initSign(pair.getPrivate());
        // Get provider AFTER initSign, avoiding premature selection.
        System.out.println("sign.provider.selected="
                + (signer.getProvider() != null));
        signer.update(original);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance(algorithm);
        verifier.initVerify(pair.getPublic());
        verifier.update(original);
        System.out.println("original.valid="
                + verifier.verify(signature));

        Signature altered = Signature.getInstance(algorithm);
        altered.initVerify(pair.getPublic());
        altered.update(changed);
        System.out.println("changed.valid="
                + altered.verify(signature));

        System.out.println("algorithm=" + signer.getAlgorithm());
        System.out.println("signature.length=" + signature.length);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Ed25519AutoProviderDemo.java
java Ed25519AutoProviderDemo
```

On **Oracle/OpenJDK 17+ with Ed25519 support and compatible default providers**, expected stdout is:

```text
sign.provider.selected=true
original.valid=true
changed.valid=false
algorithm=Ed25519
signature.length=64
```

**Explanation:**

1. `KeyPairGenerator.getInstance("Ed25519")` finds a suitable provider to generate the key pair.
2. `Signature.getInstance("Ed25519")` creates an engine with the same algorithm name, though **not necessarily choosing the same provider as the generator**.
3. `initSign(pair.getPrivate())` supplies the private key, initializing the engine/provider for signing.
4. `signer.getProvider() != null` verifies a provider was selected; the exact name is not printed because it is environment-dependent.
5. `signer.sign()` returns the signature bytes; standard Ed25519 is 64 bytes long.
6. `verifier.initVerify(pair.getPublic())` uses the matching public key and the same original bytes, so `verify` returns `true`.
7. Using a different message with the same public key/signature causes `verify` to return `false`.

This example **does not prove** every provider can share the same key object. In environments with non-exportable tokens, HSMs, or special policies, the provider set may require different selection or configuration. The program is expected to run on a JDK that supports `Ed25519` via a compatible provider, as in standard Oracle/OpenJDK environments.

## 7. Complete Java Example: Forcing `SunEC` by Name and by Object

Create the file **`Ed25519PinnedProviderDemo.java`**. This example transparently demonstrates **the two provider-pinning overloads**. The code checks whether `SunEC` is registered and advertises both `Signature.Ed25519` and `KeyPairGenerator.Ed25519`; if not, the program reports it and exits.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;

public class Ed25519PinnedProviderDemo {
    public static void main(String[] args)
            throws GeneralSecurityException {
        final String algorithm = "Ed25519";
        Provider provider = Security.getProvider("SunEC");

        boolean available = provider != null
                && provider.getService("Signature", algorithm) != null
                && provider.getService("KeyPairGenerator", algorithm) != null;

        System.out.println("SunEC.available=" + available);
        if (!available) {
            return;
        }

        KeyPair keys = KeyPairGenerator
                .getInstance(algorithm, provider)
                .generateKeyPair();

        byte[] message = "account=42;status=OK"
                .getBytes(StandardCharsets.UTF_8);
        byte[] modified = "account=42;status=NO"
                .getBytes(StandardCharsets.UTF_8);

        // Pin SunEC using a Provider object.
        Signature signer = Signature.getInstance(
                algorithm, provider);
        signer.initSign(keys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // Pin SunEC using a registered provider name.
        Signature verifierByName = Signature.getInstance(
                algorithm, "SunEC");
        verifierByName.initVerify(keys.getPublic());
        verifierByName.update(message);

        // Pin SunEC again using the same Provider object.
        Signature verifierByObject = Signature.getInstance(
                algorithm, provider);
        verifierByObject.initVerify(keys.getPublic());
        verifierByObject.update(message);

        System.out.println("name.provider="
                + verifierByName.getProvider().getName());
        System.out.println("object.provider="
                + verifierByObject.getProvider().getName());
        System.out.println("provider.same="
                + verifierByName.getProvider().getName()
                        .equals(verifierByObject.getProvider().getName()));

        System.out.println("byName.valid="
                + verifierByName.verify(signature));
        System.out.println("byObject.valid="
                + verifierByObject.verify(signature));

        Signature changed = Signature.getInstance(
                algorithm, provider);
        changed.initVerify(keys.getPublic());
        changed.update(modified);
        System.out.println("changed.valid="
                + changed.verify(signature));

        System.out.println("signature.length="
                + signature.length);
    }
}
```

Run:

```bash
javac -encoding UTF-8 Ed25519PinnedProviderDemo.java
java Ed25519PinnedProviderDemo
```

On Oracle/OpenJDK 17+ with a `SunEC` provider supporting Ed25519, stdout is:

```text
SunEC.available=true
name.provider=SunEC
object.provider=SunEC
provider.same=true
byName.valid=true
byObject.valid=true
changed.valid=false
signature.length=64
```

If `SunEC` is absent or lacks the required services, stdout is simply:

```text
SunEC.available=false
```

In the success branch, all three engines (signer, verifier by name, verifier by object) use the same provider. **The provider name is intentionally printed** in this example because `"SunEC"` was explicitly chosen. That differs from the `getInstance(algorithm)` example **without provider pinning**, which must allow the JDK to pick a compatible implementation.

### Why Generate the Key Pair Using the Same Provider in This Example?

`KeyPairGenerator` is also a separate JCA engine. If you let the generator choose a different provider automatically, the generated private/public key objects **might** not be compatible with the `SunEC` provider you pinned for `Signature` in certain special systems.

To keep the example reproducible, the code chooses the **same `Provider`** for key-pair generation and signing/verification. In a real environment using an HSM, you should generate or look up keys **through the authoritative provider/token**, and then use a compatible signature provider. **Do not** export a private key just to move it to another software provider unless permitted by policy.

**Recognizing the limit of availability checks:** `provider.getService(...) != null` only tells you the service is registered; initializing and using it with a **real key** can still fail due to token permissions, configuration, key attributes, or provider implementation.

## 8. When to Pin a Provider vs. Let JCA Choose Automatically?

**Automatic selection is usually a good default** if:

- The application simply needs standard-compliant `Ed25519`, without vendor lock-in.
- The organization wants to switch JDK/providers or add providers via deployment configuration without modifying code.
- Key formats are compatible and the algorithm is supported by the runtime's providers.
- A specific token/HSM device is not required for signing.

Example:

```java
Signature s = Signature.getInstance("Ed25519");
s.initSign(privateKey);
```

This is a snippet. `initSign` may throw `InvalidKeyException` if **no provider** can use the signing key in the current configuration; that is not a reason to silently generate a replacement private key.

**Pinning a provider has valid reasons** if:

- The private key must stay in an **HSM/PKCS#11 token** and only a specific provider has permission to use the private key.
- FIPS/internal policy requires an approved implementation.
- You are testing a specific provider (compatibility, correctness, performance, or configuration).
- The protocol depends on specialized capabilities explicitly supported by a provider.

When pinning:

1. Identify the exact provider (by registered name or object created from valid configuration).
2. Verify the provider supplies **`Signature` for the exact algorithm**.
3. Verify the key to be used is accepted by the provider.
4. Verify security attributes and actual capabilities in the deployment environment.
5. Verify the provider name **after initialization** and log appropriate metadata; never log the private key.
6. Design an explicit policy for when the provider is unavailable: **refuse to sign** or switch to another provider **only if policy permits**. Do not silently fall back in a way that breaks HSM/FIPS guarantees.

### Why Is Arbitrary Fallback Risky?

Suppose a system has a policy: "every payment signature must use a private key inside the HSM." If the HSM provider is unavailable, automatically generating a new software key pair or switching to an unapproved provider can **violate the trust boundary**, even though `sign()` produces a mathematically valid signature.

Conversely, if the application has no provider constraint, hard-coding `"SunEC"` makes the system harder to run on other JDKs/vendors without delivering business value. Algorithm selection and provider policy should be designed **separately**.

## 9. Provider Selection Errors and Exceptions to Recognize

Errors from `getInstance` differ from errors when using keys and signatures. The following table lists notable cases:

| Operation | Situation | Typical Exception/Result | How to Handle |
| --- | --- | --- | --- |
| `getInstance("UnknownAlgorithm")` | No provider has that algorithm | `NoSuchAlgorithmException` | Fix the algorithm name or provider configuration |
| `getInstance("Ed25519", "MissingProvider")` | Provider name is not registered | `NoSuchProviderException` | Check `Security.getProvider(...)` and deployment configuration |
| `getInstance("Ed25519", name)` | Provider is registered but does not support `Ed25519` | `NoSuchAlgorithmException` | Choose a provider that has the service or configure properly |
| `getInstance("Ed25519", (Provider) null)` | Provider object is `null` | `IllegalArgumentException` | Initialize/validate the object before passing it |
| `getInstance(null)` | Algorithm name is `null` | `NullPointerException` | Ensure the algorithm is validly configured |
| `initSign(privateKey)` | Key is not accepted by the provider | `InvalidKeyException` | Use the right key type and suitable provider/token |
| `initVerify(publicKey)` | Public key is invalid or incompatible | `InvalidKeyException` | Check key source/algorithm |
| `sign()` or `update(...)` before initialization | Engine is in the wrong state | `SignatureException` | Initialize with `initSign` or `initVerify` first |
| `verify(bytes)` | Signature bytes are wrong or do not match | `false` or `SignatureException` depending on data/provider | Distinguish an invalid signature from a format error |
| `Security.getProvider("SunEC")` | No provider with that name | Returns `null` | Do not dereference if `null` |

**Do not conflate them:** `NoSuchAlgorithmException` means missing **algorithm implementation**, `NoSuchProviderException` means missing **provider with the requested name**, and `InvalidKeyException` means the **key cannot be used** in the specific operation. If `getInstance` succeeds and `initSign` fails, do not jump to the conclusion "Java does not support Ed25519."

### Example Distinguishing the Two Name/Provider Errors

The following fragments are snippets illustrating **deliberately requesting non-existent names**; place them inside a method permitted to handle checked exceptions:

```java
try {
    Signature.getInstance("Ed25519", "NoProviderForTraining");
} catch (java.security.NoSuchProviderException e) {
    System.out.println("missing provider");
}

try {
    Signature.getInstance("NotARealSignatureAlgorithm");
} catch (java.security.NoSuchAlgorithmException e) {
    System.out.println("missing algorithm");
}
```

In a runtime that has neither a provider with the training name nor this fictional algorithm, stdout is:

```text
missing provider
missing algorithm
```

Do not use intentionally wrong names in real applications. They only help identify the error types you need to catch and log.

### When `getProvider()` Returns an Unexpected Result

Check in order:

1. Which overload was called? Was a provider name/object specified?
2. If auto-selected, was `getProvider` called **before `initSign`** or after?
3. Is the provider registered, active, and equipped with an implementation for the algorithm?
4. Is the private key an ordinary software key or a non-exportable token key?
5. Was a `Signature` object previously initialized with an earlier key/provider reused?
6. Does the runtime set `jdk.security.provider.preferred`, provider ordering, or a custom crypto policy?
7. Is there a provider selection mechanism at the framework layer or a library outside JCA?

Do not alter the JVM-wide provider order just to "fix" one call if you do not understand the security consequences of that change.

## 10. Reading the Actual Provider and Securing Diagnostic Information

A safe logging pattern after initialization:

```java
Signature s = Signature.getInstance("Ed25519");
s.initSign(privateKey);

String algorithm = s.getAlgorithm();
String providerName = s.getProvider().getName();

System.out.println("algorithm=" + algorithm);
System.out.println("provider=" + providerName);
```

This is a **snippet** with a prepared private key. The line `algorithm=Ed25519` is the fixed requested name; the line `provider=...` **depends on the runtime** and **should not have its value hard-coded in tests across multiple JDKs**.

Information safe to log when diagnosing:

- The requested algorithm and protocol version.
- The actual provider via `getProvider().getName()` and, when needed, `getVersionStr()`.
- Signing/verification status and exception type (without leaking sensitive messages).
- **Non-secret** key ID identifier per system policy, if applicable.

**Do not log:**

- Private key values or bytes from `getEncoded()`.
- Keystore/token access passwords, HSM PINs, or credentials.
- Entire sensitive transaction payloads solely to compare providers.
- Secret provider cryptographic parameters or information not permitted for disclosure.

The provider name is diagnostic **metadata**, not sole proof that a signature complies with a specific security policy. You must also verify the key source, provider policy, configuration, and operational procedures.

## 11. Provider and Key Lifecycle: Subtle Differences Easy to Miss

### 11.1. Key Pair and Signature Engine Can Come from Different Providers

`KeyPairGenerator.getInstance("Ed25519")` and `Signature.getInstance("Ed25519")` are **two independent engine selections**. In standard JDKs, interoperability between the key implementation and the signature provider is designed to work together. However, in an HSM, the key object may be non-exportable and only one provider will accept it.

If you explicitly chose a provider when generating keys:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("Ed25519", provider);
Signature signer = Signature.getInstance("Ed25519", provider);
```

These two snippets assume the `provider` object is configured and genuinely supports both services. Using the same provider aids configuration consistency, but **does not replace policy checks and key usability verification**.

### 11.2. The Public Key Does Not Have to Use the Same Provider as the Signer

Digital signatures are designed so a recipient can verify using the **same standard algorithm and corresponding public key**, without necessarily being on the same machine or using the same provider. Practical interoperability also depends on:

- Matching algorithm and parameters (`Ed25519` or `Ed448`).
- How the public key is serialized/deserialized (for example, `X.509 SubjectPublicKeyInfo` if supported by the provider).
- The exact message bytes that both sides signed and verified.
- Signature format per the algorithm rules.
- Public key type and input checks supported by the verifying provider.

Do not assume that having any `PublicKey` means every provider accepts it; test `initVerify` in the real environment. **Do not** export a private key just to make things convenient for the verifier: the public key is sufficient for verification.

### 11.3. Do Not Switch Providers to Make Invalid Signature Errors Disappear

If `verify` returns `false`, before blaming the provider, check:

1. Does the public key match the private key that signed?
2. Did signer and verifier use the same Ed25519/Ed448 variant?
3. Are the message bytes **byte-for-byte** identical (charset, newlines, spaces, JSON serialization)?
4. Were the signature bytes altered while passing through Base64/HTTP/JSON?
5. Has the public key's origin been authenticated?

Switching providers will not make a signature over a **modified message** valid, and it is not a way to bypass public key authentication.

### 11.4. Do Not Recklessly Reuse a `Signature` Instance Across Threads

`Signature` holds internal state: signing/verification mode, key, data from `update`, and algorithm parameters. Do not share a single mutable instance across multiple threads without an appropriate contract and synchronization mechanism. Typically, creating a **separate instance per operation/request** makes state and provider management easier.

After `sign()` or `verify()`, the engine's message state is reset per the API contract, but do not turn the object into an arbitrarily shared multi-threaded resource. When you need to change keys/providers, explicitly instantiating a new engine is usually safer and more readable.

## 12. Provider Selection Workflow for Production Projects

Below is a concise yet rigorous workflow:

1. **Lock the algorithm at the protocol level:** for example, sign operational data with `Ed25519`. Do not let the algorithm name be taken arbitrarily from untrusted input.
2. **Identify where the private key lives:** software keystore, HSM, or KMS supporting Ed25519; this is a key input that determines the provider.
3. **Choose the provider policy:** if there is no specific requirement, let JCA choose automatically; if a policy exists, configure the approved provider and use the corresponding overload.
4. **Check the service:** use `Security.getProviders()`, `Provider.getService(...)`, or the provider's algorithm list; do not look at the name alone.
5. **Initialize with the real key:** test `initSign(privateKey)`/`initVerify(publicKey)` to determine actual usability.
6. **Read the selected provider after initialization:** `signature.getProvider()`. With delayed selection, this avoids forcing selection too early.
7. **Test round-trip:** sign message bytes and verify with the corresponding public key; try modifying one byte and confirm the check rejects it.
8. **Apply an explicit failure policy:** missing provider/HSM or invalid key must **refuse processing**, never silently fall back to an unapproved key.
9. **Test on the exact deployment runtime:** JDK vendor/version, operating system, modules, provider configuration, tokens, certificates/keystores, and security policies.
10. **Monitor environment changes:** adding/removing providers or changing order/priority can alter the selected implementation even if Java code does not change.

### Decision Matrix

| Context | Suggested Call | Rationale |
| --- | --- | --- |
| Ordinary Java service with no specific provider requirement | `Signature.getInstance("Ed25519")` | Less vendor coupling; lets JCA find an implementation |
| Oracle/OpenJDK in a lab exercise specifically testing `SunEC` | `Signature.getInstance("Ed25519", "SunEC")` | Explicitly names the implementation for demonstration |
| Custom-configured provider returning a `Provider` object | `Signature.getInstance("Ed25519", provider)` | Uses the exact configured object without requiring registry membership |
| Non-exportable private key in a specific token/HSM | Select compatible provider/token per HSM policy | Preserves key boundary and capabilities |
| Application needing portability across multiple runtimes | Keep `Ed25519` algorithm as the contract; test keys/serialization | Avoids unnecessary provider-name coupling |
| Runtime lacks Ed25519 | Configure/install a supported modern provider or adjust approved environment | Do not arbitrarily switch algorithms or keys just to "make it run" |

## 13. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Calling `Signature.getInstance("SunEC")` | `SunEC` is a provider, not a signature algorithm | Use `getInstance("Ed25519", "SunEC")` if pinning the provider |
| Hard-coding `SunEC` across all JDKs | Provider names are not guaranteed by Java SE across every runtime | Use automatic selection, or check the provider and configure explicitly |
| Calling `getProvider()` before `initSign` and being surprised when an HSM key is rejected | May pin the provider early, losing delayed selection | Initialize with the key first, query the provider afterward |
| Assuming the first provider in `Security.getProviders()` is always the actual provider | Preferred properties and delayed selection exist | Read the provider from the initialized instance |
| Thinking `getInstance` succeeding guarantees signing will work | Provider may have the algorithm but still be unable to use the private key | Call `initSign` and run real tests |
| Pinning a provider while expecting automatic fallback | Overloads taking a provider do not fall back to another provider | Handle fallback explicitly per policy, or use the no-provider overload |
| Using `EdDSA` and implicitly assuming it is always Ed25519 | The family name does not pin the variant across all providers/configs | Choose `Ed25519` or `Ed448` per protocol |
| Mixing an Ed448 key with `Signature("Ed25519")` | Algorithm/key mismatch | Use the same EdDSA variant |
| Confusing `NoSuchProviderException` with `NoSuchAlgorithmException` | One is a missing named provider; the other is a missing algorithm implementation | Diagnose by overload and exception type |
| Calling `getAlgorithm()` to print the provider name | Returns the algorithm name, not the provider name | Use `getProvider().getName()` |
| Registering an untrusted provider in the JVM-wide registry | Alters the trust scope and crypto choices of many components | Manage providers via proper configuration/vetting |
| Exporting an HSM private key so software can sign | Breaks non-exportable key protection | Keep the private key in the token and use a supporting provider |
| Treating `verify=true` as complete identity/authorization proof | Only proves correlation between the signature and the chosen public key | Authenticate public key origin, check permissions, and prevent replay |
| Ignoring exact message bytes | Changing newlines, encoding, or serialization changes the message | Sign and verify the exact specified byte sequence |

## 14. Exercises with Answers

**Exercise 1.** Classify the components in the call:

```java
Signature s = Signature.getInstance("Ed25519", "SunEC");
```

**Answer:** `Signature` is the engine class; `"Ed25519"` is the algorithm name; `"SunEC"` is the provider name that must be **registered** in the runtime. If the provider is not registered, `NoSuchProviderException` may be thrown.

**Exercise 2.** You want to deploy the same program across multiple JDKs without forcing a specific provider. Which overload should you choose?

**Answer:** `Signature.getInstance("Ed25519")`, followed by `initSign(privateKey)` or `initVerify(publicKey)` as appropriate. Read `getProvider()` after initialization if diagnostics are needed.

**Exercise 3.** When can `Signature.getInstance("Ed25519", Provider p)` use a provider that is not registered?

**Answer:** The overload taking a **`Provider` object** does not require that object to be in the registry. However, the object itself must still provide a `Signature` service for the algorithm and be compatible with the actual key.

**Exercise 4.** Why is calling `getProvider()` before `initSign` not the best way to verify provider selection for an HSM private key?

**Answer:** The JDK Reference Implementation has key-based delayed selection. Calling `getProvider` too early can lock in a provider before the engine inspects the key. Initialize first, then query the provider afterward.

**Exercise 5.** What does `Security.getProvider("SunEC") == null` tell you?

**Answer:** No provider is **registered under the name `SunEC`** in that runtime. It does not by itself prove every Ed25519 implementation is absent; another provider might support it.

**Exercise 6.** What error does `Signature.getInstance("Ed25519", "NonExisting")` report if the name is not registered?

**Answer:** `NoSuchProviderException`. If the provider name exists but the provider does not support `Ed25519`, the proper error is `NoSuchAlgorithmException`.

**Exercise 7.** A provider has a `Signature.Ed25519` service. Can you assert it can always use any HSM private key?

**Answer:** No. Algorithm service support is a necessary condition, but keys/tokens can be bound to specific providers/capabilities. You must test with `initSign` using the real key.

**Exercise 8.** A key pair is generated with `KeyPairGenerator.getInstance("Ed25519")`. Must the generator's provider be the same as the provider of `Signature.getInstance("Ed25519")`?

**Answer:** No. The two engines select implementations independently; they are usually compatible in standard JDKs, but that cannot be treated as a universal law for every HSM/third-party provider.

**Exercise 9.** Verifying a modified message returns `false`. Should you switch to a different provider so it returns `true`?

**Answer:** No. You must inspect the message bytes, public key, and signature used. A compliant provider must reject a signature that does not match the message/key.

**Exercise 10.** A system uses `Ed25519` and wants to switch to `Ed448`. Is changing only the string passed to `Signature.getInstance` enough?

**Answer:** No. You must also update key pairs/serialization, signature format expectations, `KeyPairGenerator`/`KeyFactory` selection, the protocol contract, public keys distributed to verifiers, and compatibility tests.

### Knowledge Checklist

- [ ] I distinguish **algorithm**, **JCA engine**, and **security provider**.
- [ ] I know the three overloads of `Signature.getInstance` and when to use each.
- [ ] I specify `Ed25519`/`Ed448` explicitly per contract rather than relying on `EdDSA` defaults.
- [ ] I know how to discover providers via `Security.getProviders` and `Provider.getService`.
- [ ] I do not assume `SunEC` is present in every JDK.
- [ ] I understand delayed provider selection in the JDK Reference Implementation and the risk of calling `getProvider` too early.
- [ ] I read the provider **after `initSign`/`initVerify`** when observing which implementation was used.
- [ ] I know `KeyPairGenerator` and `Signature` are engines with separate provider selection.
- [ ] I do not mix private/public keys or the two EdDSA variants.
- [ ] I distinguish `NoSuchAlgorithmException`, `NoSuchProviderException`, and `InvalidKeyException`.
- [ ] I can run both the automatic-selection example and the pinned-`SunEC` example with expected stdout.
- [ ] I know how to handle provider/HSM unavailability according to **security policy**, without silent fallback.

## Official, Currently Applicable References

1. [Java SE 25 — `java.security.Signature`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): the three `getInstance` overloads, `getProvider`, `initSign`, `initVerify`, `sign`, `verify`, and exceptions.
2. [Java SE 25 — `java.security.Security`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Security.html): managing and querying providers, `getProviders`/`getProvider`.
3. [Java SE 25 — `java.security.Provider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Provider.html): service catalog and `getService`.
4. [Java SE 25 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): `Ed25519`, `Ed448`, and `EdDSA` names for `Signature` and `KeyPairGenerator`.
5. [Oracle JDK 25 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): EdDSA services provided by `SunEC` in Oracle/OpenJDK.
6. [Oracle JDK 25 — PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/25/security/pkcs11-reference-guide1.html): **delayed provider selection**, non-exportable token key capabilities, and notes on calling `getProvider` after initialization.
7. [OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)](https://openjdk.org/jeps/339): EdDSA mechanism introduced in Java 15.
8. [RFC 8032 — EdDSA](https://www.rfc-editor.org/rfc/rfc8032): Ed25519 and Ed448 specification.

**Conclusion:** `Signature.getInstance("Ed25519")` specifies **the algorithm to use**; the provider is the **implementation** selected by JCA or specified by the application. For ordinary applications, letting JCA choose and checking `getProvider()` **after initializing with the key** is the least environment-coupled approach. Pin a provider by name or object only when there is a clear key, HSM, compliance, or operational requirement; even when `getInstance` succeeds, you must still verify key compatibility and verify signatures over the **exact same message bytes**.
