# Practicing KEM with Supported Providers and Key Pairs on Java 21

In this lab, you use Java 21's `javax.crypto.KEM` API to establish a shared secret between two parties. The lab discovers which security provider supplies the KEM algorithm, generates an X25519 key pair using `KeyPairGenerator`, performs encapsulation on the sender side and decapsulation on the receiver side, and verifies that both parties derive the same secret.

The module scope is `JAVA_VERSION_JAVA21` (Java 21), under integrated practical exercises. The lab uses the `DHKEM` algorithm with X25519 keys, a combination supported by standard providers in common OpenJDK/Oracle JDK 21 builds. The KEM provider and the key-pair generator provider may differ; the program discovers providers with the required services rather than assuming all cryptographic services come from a single provider. Only finalized Java 21 APIs are used, with no preview features required.

## Lab Objectives

After completing this lab, you will be able to:

- Enumerate security providers and locate a provider registering a `KEM` service for the `DHKEM` algorithm.
- Obtain a `KEM` instance from a specific provider.
- Generate an X25519 key pair with `KeyPairGenerator` and identify the key-generation provider.
- Use a public key to encapsulate and obtain a shared secret along with encapsulation bytes.
- Use the corresponding private key to decapsulate and recover the shared secret.
- Verify two secrets are identical without logging key contents.
- Test with an unrelated private key to observe a different outcome.
- Recognize KEM's scope boundaries: establishing a secret does not imply peer identity authentication or payload encryption.

## Prerequisites and Lab Setup

You need JDK 21 to compile and run the example. `javax.crypto.KEM` is provided in the `java.base` module, so the lab requires no extra modules or external libraries.

Create `KemProviderLab.java` using the code in the next section. Compile with `javac --release 21` to confirm the code uses Java 21 APIs:

```bash
javac --release 21 KemProviderLab.java
java KemProviderLab
```

Do not pass `--enable-preview`. If `javac` or `java` points to a different JDK, verify `java -version` and `javac -version` before running.

## Step 1: Discover Providers Supporting DHKEM

Java Security uses providers to supply implementations for cryptographic APIs. `KEM.getInstance("DHKEM")` locates a registered implementation; the overload accepting a `Provider` lets you explicitly pick a provider after inspecting its services.

The following snippet lists providers offering a KEM service named `DHKEM`:

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    Provider.Service service = provider.getService("KEM", "DHKEM");
    if (service != null) {
        System.out.println("DHKEM provider: " + provider.getName());
        System.out.println("Implementation: " + service.getClassName());
    }
}
```

On common OpenJDK/Oracle JDK 21 builds, `SunJCE` provides the `DHKEM` service. Actual output depends on the JDK build and installed providers. If no provider appears, do not assume the algorithm is automatically available; inspect the runtime or install an organization-approved provider.

The provider supplying KEM does not have to be the same provider that generates key pairs. For instance, `DHKEM` may come from `SunJCE`, whereas `KeyPairGenerator` for `X25519` typically comes from `SunEC`. Your program should inspect and record both providers separately.

## Step 2: Run the Complete Encapsulation/Decapsulation Program

Create `KemProviderLab.java`:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.Provider;
import java.security.Security;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class KemProviderLab {
    public static void main(String[] args) throws Exception {
        Provider kemProvider = findProvider("KEM", "DHKEM");
        KEM kem = KEM.getInstance("DHKEM", kemProvider);

        KeyPairGenerator keyPairGenerator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();

        // Sender side: use recipient's public key to encapsulate.
        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(recipientKeyPair.getPublic())
                .encapsulate();

        SecretKey senderSecret = encapsulated.key();
        byte[] encapsulation = encapsulated.encapsulation();

        // Receiver side: use corresponding private key to decapsulate.
        SecretKey recipientSecret = kem
                .newDecapsulator(recipientKeyPair.getPrivate())
                .decapsulate(encapsulation);

        // Export only in this lab to verify both sides derived the same secret.
        byte[] senderBytes = exportForLab(senderSecret);
        byte[] recipientBytes = exportForLab(recipientSecret);
        boolean sameSecret = MessageDigest.isEqual(senderBytes, recipientBytes);

        if (!sameSecret) {
            throw new IllegalStateException("Both sides did not derive the same shared secret");
        }

        System.out.println("KEM algorithm: " + kem.getAlgorithm());
        System.out.println("KEM provider: " + kem.getProvider().getName());
        System.out.println("KeyPairGenerator: " + keyPairGenerator.getAlgorithm());
        System.out.println("KeyPair provider: " + keyPairGenerator.getProvider().getName());
        System.out.println("Recipient public key algorithm: "
                + recipientKeyPair.getPublic().getAlgorithm());
        System.out.println("Encapsulation length: " + encapsulation.length);
        System.out.println("Shared secrets match: " + sameSecret);

        // Try decapsulating with a different X25519 private key.
        KeyPair unrelatedKeyPair = keyPairGenerator.generateKeyPair();
        SecretKey unrelatedSecret = kem
                .newDecapsulator(unrelatedKeyPair.getPrivate())
                .decapsulate(encapsulation);

        boolean unrelatedSecretMatches = MessageDigest.isEqual(
                senderBytes, exportForLab(unrelatedSecret));
        System.out.println("Unrelated private key matches: " + unrelatedSecretMatches);

        if (unrelatedSecretMatches) {
            throw new IllegalStateException("Unexpected test result");
        }

        // Never print senderBytes, recipientBytes, or SecretKey contents.
        Arrays.fill(senderBytes, (byte) 0);
        Arrays.fill(recipientBytes, (byte) 0);
    }

    private static Provider findProvider(String type, String algorithm)
            throws NoSuchAlgorithmException {
        return Arrays.stream(Security.getProviders())
                .filter(provider -> provider.getService(type, algorithm) != null)
                .findFirst()
                .orElseThrow(() -> new NoSuchAlgorithmException(
                        "No provider supports " + type + "/" + algorithm));
    }

    private static byte[] exportForLab(SecretKey key) {
        byte[] encoded = key.getEncoded();
        if (encoded == null) {
            throw new IllegalStateException(
                    "Provider does not allow exporting secret; use a provider-appropriate verification");
        }
        return encoded;
    }
}
```

The program performs the following steps:

1. Finds a provider with the `KEM/DHKEM` service and creates a `KEM` instance from it.
2. Generates the recipient's X25519 key pair.
3. The sender calls `newEncapsulator(publicKey).encapsulate()` to obtain a `SecretKey` and encapsulation bytes.
4. The recipient calls `newDecapsulator(privateKey).decapsulate(encapsulation)` to recover the secret.
5. Compares both encoded secrets using `MessageDigest.isEqual()`.
6. Tests a different X25519 private key; the resulting secret must not match the original secret.

`getEncoded()` is used only in this lab to verify both sides. In production, avoid exporting the shared secret; pass `SecretKey` directly into a key-derivation step or an appropriate cryptographic API. Never print secrets, private keys, or key byte arrays to consoles, logs, or telemetry.

## Step 3: Interpreting the Output

Typical output on a JDK 21 build with standard DHKEM providers looks like:

```text
KEM algorithm: DHKEM
KEM provider: SunJCE
KeyPairGenerator: X25519
KeyPair provider: SunEC
Recipient public key algorithm: XDH
Encapsulation length: <length returned by provider>
Shared secrets match: true
Unrelated private key matches: false
```

Provider names and public key algorithm names should be read from the actual runtime. `XDH` is the key algorithm name that an implementation may return even when the generator was requested by the name `X25519`. Encapsulation length should not be hardcoded in generic tests; it depends on the algorithm and encoding supported by the provider.

If the program reports no provider found, inspect `Security.getProviders()` and the `KEM/DHKEM` service. If a provider is found but `newEncapsulator()` reports an invalid key, check the public key type and algorithm combinations supported by that provider. Do not randomly substitute a different key type; choose a key pair within the set supported by the provider.

## Step 4: Understanding the Roles of Public and Private Keys

In KEM:

- The recipient generates a key pair and keeps the private key secret.
- The recipient distributes the public key over an authenticated channel.
- The sender uses the public key to encapsulate, producing a shared secret and encapsulation bytes.
- The sender transmits the encapsulation bytes to the recipient.
- The recipient uses the corresponding private key to decapsulate and obtain the shared secret.

Encapsulation bytes are not a private key and do not require secrecy, though they must be transmitted intact per the protocol format. The private key must be protected according to the application's key-management policy.

The experiment with an unrelated private key demonstrates that KEM does not itself authenticate the recipient's identity. Decapsulating with a different key can still produce a different secret instead of throwing an authentication error. Therefore, applications must authenticate the public key before encapsulating; never treat decapsulation succeeding without an exception as proof of peer identity.

## Step 5: Testing Provider Errors and Incompatible Keys

Apply the following changes one by one and record the actual exception types observed:

| Experiment | How to Execute | What to Observe |
|---|---|---|
| KEM algorithm without a provider | Call `KEM.getInstance()` with an unregistered service name | `NoSuchAlgorithmException` |
| Missing X25519 generator | Call `KeyPairGenerator.getInstance("X25519")` on an unsupported runtime | `NoSuchAlgorithmException` |
| Key of an algorithm unsupported by KEM | Pass an incompatible public key into `newEncapsulator()` | Invalid-key error per provider/API |
| Different private key | Decapsulate encapsulation using an independent X25519 private key | May yield a different secret; do not treat this as an authentication failure signal |
| Malformed encapsulation | Modify or truncate the byte array before decapsulation | Provider rejects invalid input with the corresponding decapsulation error |

Do not assert on exception message text, as wording varies across JDKs and providers. Tests should assert exception/cause types per the API contract and should not assume every provider handles corrupted input identically.

## Step 6: Practicing Explicit Provider Selection

In the main program, `findProvider()` picks the first provider with the `KEM/DHKEM` service. In deployment, you can select a provider by an organization-approved name:

```java
Provider approvedProvider = Security.getProvider("SunJCE");
if (approvedProvider == null
        || approvedProvider.getService("KEM", "DHKEM") == null) {
    throw new NoSuchAlgorithmException("Provider does not provide DHKEM");
}

KEM kem = KEM.getInstance("DHKEM", approvedProvider);
```

This snippet illustrates policy-based provider selection. If your application runs on a JDK or environment with a different provider, replace the name with your vetted and approved provider. Never dynamically install unfamiliar providers in production just to make an example run.

The key-generation provider can be chosen independently:

```java
KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
System.out.println(keyPairGenerator.getProvider().getName());
```

What matters is that the public/private key pair is compatible with the KEM implementation; the KEM provider and KeyPairGenerator provider do not need to share the same name.

## Step 7: Extension Exercises

1. **List providers:** print all providers offering the `KEM/DHKEM` service, recording their names and implementation classes.
2. **Select a specific provider:** modify the program to accept a provider name as a command-line argument and report a clear error if the provider does not exist or does not support DHKEM.
3. **Separate the two sides:** write two methods `encapsulate(PublicKey)` and `decapsulate(PrivateKey, byte[])`; pass only the encapsulation bytes between them.
4. **Verify key mismatch:** generate another independent X25519 key pair and verify the decapsulated secret does not equal the sender's secret.
5. **Verify malformed encapsulation data:** flip one byte or truncate the data; record the error returned by the provider without relying on message strings.
6. **Test supported key types:** if your provider documents additional DHKEM key types, write separate tests for each type and record only combinations that run successfully.
7. **Write JUnit tests:** verify matching secrets, key mismatch producing a different secret, nonexistent providers, and malformed encapsulations being rejected.

## Security Boundaries to Maintain

This example uses DHKEM with X25519 to illustrate the KEM API and provider support for a specific key pair. X25519 is classical Diffie–Hellman, not a post-quantum KEM. Having the `KEM` API in Java 21 does not make every KEM algorithm post-quantum; if ML-KEM is required, you must verify that the installed provider actually supplies that algorithm and parameter set on your deployment runtime.

KEM is also not a payload encryption algorithm and does not authenticate public keys. In real applications, a security workflow requires:

- A public-key/peer authentication mechanism, such as certificates or a standardized handshake protocol.
- A KDF to derive keys from the shared secret bound to session context.
- An AEAD cipher such as AES-GCM or ChaCha20-Poly1305 to protect application data.
- Protocol-level handling of nonces, key rotation, private key protection, decapsulation errors, and downgrade prevention.

Do not invent custom cryptographic protocols by transmitting shared secrets or concatenating arbitrary bytes into encryption keys. Prefer standardized protocols and vetted providers.

## Completion Criteria

- [ ] Program runs on JDK 21 without enabling preview features.
- [ ] Discovers and prints a provider supporting `KEM/DHKEM`.
- [ ] Generates an X25519 key pair using a runtime-supported `KeyPairGenerator`.
- [ ] Encapsulates with the public key and obtains encapsulation bytes and `SecretKey`.
- [ ] Decapsulates with the corresponding private key.
- [ ] Verifies both sides share the same secret without printing secret contents.
- [ ] Tests a different private key and observes the secret does not match.
- [ ] Can explain why the KEM provider and key-pair generator provider may differ.
- [ ] Can explain that DHKEM/X25519 is classical and that KEM does not authenticate peers or encrypt payloads.

## References

- [Oracle Java 21 API: KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Oracle Java 21 API: KEM.Encapsulated](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [Oracle Java 21 API: KeyPairGenerator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyPairGenerator.html)
- [Oracle Java 21 API: Provider](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Provider.html)
- [JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
