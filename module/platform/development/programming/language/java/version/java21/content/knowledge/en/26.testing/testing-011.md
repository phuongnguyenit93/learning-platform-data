# Testing KEM by Comparing Shared Secrets and Handling Invalid Encapsulations

## Objective

When using a Key Encapsulation Mechanism (KEM), the most important test verifies that the sender and recipient derive the same shared secret from a key pair and the corresponding encapsulation message. Beyond the happy path, applications must test handling of malformed encapsulation inputs, mismatched keys, and security provider errors.

Java 21 introduces the `javax.crypto.KEM` API. This API delegates concrete algorithms to security providers, so tests must be explicit about which algorithms and key types the runtime/provider supports. This lesson uses DHKEM with X25519 and JUnit Jupiter to verify round-trips, compare secrets, handle invalid encapsulation lengths, and avoid the mistaken assumption that every altered payload must throw an exception.

## 1. Properties to Test

A KEM test suite should verify the following behaviors:

- The sender can encapsulate using the recipient's public key.
- The recipient can decapsulate the message using the corresponding private key.
- Sender and recipient shared secrets contain identical key material.
- The encapsulation message passes intact across the transport boundary.
- Input invalid under the algorithm's structure is treated as an error rather than allowing the application to continue using an invalid key.
- The actual provider supports the selected algorithm, key type, and parameters.
- Secrets and private keys are never logged or included in assertion output.

Do not test by expecting a hardcoded shared secret. KEM uses randomness, so each valid encapsulation normally produces a fresh secret and encapsulation message. Tests should check the relationship between both parties within the same run.

## 2. Defining the Test Environment and Provider

The examples in this lesson use:

- Java 21.
- KEM algorithm `DHKEM`.
- Key pair algorithm `X25519`.
- JUnit Jupiter.

Oracle JDK 21 provides DHKEM via the `SunJCE` provider and supports X25519. Other JDK distributions or providers may have different support scopes. Do not hardcode provider names in portable tests unless the deployment contract mandates a specific provider.

If CI runs across multiple JDKs/providers, you can use a JUnit assumption to mark tests as aborted when the algorithm is unavailable. That way, test reports distinguish unsupported environments from genuine round-trip bugs.

```java
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.security.NoSuchAlgorithmException;
import javax.crypto.KEM;

final class KemTestSupport {
    private KemTestSupport() {
    }

    static KEM dhkemOrSkip() throws NoSuchAlgorithmException {
        try {
            return KEM.getInstance("DHKEM");
        } catch (NoSuchAlgorithmException e) {
            assumeTrue(false, "Runtime lacks a provider supporting DHKEM: " + e.getMessage());
            throw e; // Only to satisfy compiler control flow.
        }
    }
}
```

In a real project, this helper can live in a shared test source set. If the CI environment is required to support DHKEM, configure the appropriate runtime and let tests fail instead of skipping when the provider is missing.

## 3. Testing Round-Trip: Both Parties Derive the Same Shared Secret

The recipient generates a key pair. The sender uses the public key to encapsulate; the recipient uses the matching private key to decapsulate. Both results must contain the same key material.

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

class KemRoundTripTest {
    @Test
    void encapsulationAndDecapsulationProduceSameSecret() throws Exception {
        KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        KEM kem = KemTestSupport.dhkemOrSkip();
        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(recipientKeys.getPublic())
                .encapsulate();

        SecretKey senderSecret = encapsulated.key();
        byte[] encapsulationMessage = encapsulated.encapsulation();

        SecretKey receiverSecret = kem
                .newDecapsulator(recipientKeys.getPrivate())
                .decapsulate(encapsulationMessage);

        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();

        try {
            assertNotNull(senderBytes,
                    "Test provider must allow exporting secret to compare key material");
            assertNotNull(receiverBytes,
                    "Test provider must allow exporting secret to compare key material");
            assertTrue(MessageDigest.isEqual(senderBytes, receiverBytes),
                    "Both parties must recover the same shared secret");
        } finally {
            if (senderBytes != null) {
                Arrays.fill(senderBytes, (byte) 0);
            }
            if (receiverBytes != null) {
                Arrays.fill(receiverBytes, (byte) 0);
            }
        }
    }
}
```

The test generates a fresh key pair and encapsulation on each run. `MessageDigest.isEqual()` compares the two byte arrays without exposing secret bytes in assertion messages. Byte array copies obtained from `getEncoded()` are cleared in `finally` after comparison.

`SecretKey.getEncoded()` can return `null` if a provider manages keys in a non-exportable fashion, such as keys inside an HSM. The test above targets software providers that export key material. For non-exportable providers, verify that both parties can use the key through a KDF or cipher in an appropriate integration test instead of requiring secret export as a byte array.

## 4. Testing Intact Transfer of the Encapsulation Message

The encapsulation message is public data that must be sent from the encapsulating party to the decapsulating party. The shared secret is confidential and must never be transmitted. Tests should take the byte array returned by `encapsulate()` and pass it to the recipient.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.KEM;
import org.junit.jupiter.api.Test;

class KemEncapsulationMessageTest {
    @Test
    void encapsulationMessageCanBePassedToRecipient() throws Exception {
        KeyPair recipientKeys = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
        KEM kem = KemTestSupport.dhkemOrSkip();

        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(recipientKeys.getPublic())
                .encapsulate();

        byte[] messageForRecipient = encapsulated.encapsulation();
        byte[] secondCopy = encapsulated.encapsulation();

        assertEquals(messageForRecipient.length, secondCopy.length);
        org.junit.jupiter.api.Assertions.assertArrayEquals(
                messageForRecipient, secondCopy);
    }
}
```

This example verifies the API returns identical message contents when read back from `KEM.Encapsulated`. In real protocol tests, serialize the message into the exact wire format, parse it on the receiving side, and decapsulate the parsed bytes. That additionally tests framing, length prefixes, versions, and protocol algorithm identifiers.

Never include `encapsulated.key()` in messages sent to the recipient. The recipient independently recovers the secret using its private key and the encapsulation message.

## 5. Testing Encapsulations of Invalid Length

Malformed input must be rejected. With DHKEM using X25519, the encapsulation message holds an X25519 ephemeral public key of 32 bytes. A shorter message, such as 31 bytes, is not a valid encoding for this configuration.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;
import org.junit.jupiter.api.Test;

class InvalidKemEncapsulationTest {
    @Test
    void truncatedDHKemX25519MessageIsRejected() throws Exception {
        KeyPair recipientKeys = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
        KEM kem = KemTestSupport.dhkemOrSkip();
        KEM.Decapsulator decapsulator = kem
                .newDecapsulator(recipientKeys.getPrivate());

        byte[] truncatedMessage = new byte[31];

        assertThrows(DecapsulateException.class,
                () -> decapsulator.decapsulate(truncatedMessage));
    }
}
```

`DecapsulateException` signals an error when the provider cannot decapsulate the input. This test is specific to the DHKEM/X25519 profile with a fixed encapsulation length; do not treat 31 bytes as a universal rule across all KEM algorithms. For other algorithms, derive message formats and sizes from the specific algorithm and protocol specifications.

In production, validate message lengths and structure in the parser layer before calling the provider, while still handling exceptions from `decapsulate()` since inputs can be invalid in other ways.

## 6. Do Not Assume Every Altered Message Throws `DecapsulateException`

A common misconception is that KEM automatically provides integrity or authentication for the encapsulation message. If a byte of the message is modified and the resulting data still forms a valid encoding, decapsulation may yield a different shared secret instead of throwing an exception.

With DHKEM/X25519, another valid ephemeral public key can produce a different shared secret. Therefore, do not write generic tests asserting "flipping a bit must throw `DecapsulateException`." Expected behavior depends on message structure and the algorithm's validation rules.

Similarly, using a different recipient's private key does not necessarily throw an exception. The decapsulator can run a valid computation with that private key and obtain a secret different from the sender's. KEM itself does not authenticate the recipient's identity.

If the protocol must detect tampering or authenticate peers, apply appropriate authentication and data protection at the protocol layer—typically combining KEM with a KDF and AEAD. Integration tests should verify that the AEAD tag or authentication step fails when ciphertext, context, or binding data is altered.

## 7. Testing With the Wrong Recipient Key

The following test illustrates that a different private key can produce a different secret. Because this test uses DHKEM/X25519 on a software provider supporting secret export, it compares key material within a single run.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KEM;
import org.junit.jupiter.api.Test;

class WrongRecipientKeyTest {
    @Test
    void differentRecipientPrivateKeyDoesNotRecoverSenderSecret() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair intendedRecipient = generator.generateKeyPair();
        KeyPair otherRecipient = generator.generateKeyPair();
        KEM kem = KemTestSupport.dhkemOrSkip();

        KEM.Encapsulated encapsulated = kem
                .newEncapsulator(intendedRecipient.getPublic())
                .encapsulate();

        byte[] senderBytes = encapsulated.key().getEncoded();
        byte[] otherBytes = kem
                .newDecapsulator(otherRecipient.getPrivate())
                .decapsulate(encapsulated.encapsulation())
                .getEncoded();

        try {
            assertNotNull(senderBytes);
            assertNotNull(otherBytes);
            assertFalse(MessageDigest.isEqual(senderBytes, otherBytes));
        } finally {
            if (senderBytes != null) {
                Arrays.fill(senderBytes, (byte) 0);
            }
            if (otherBytes != null) {
                Arrays.fill(otherBytes, (byte) 0);
            }
        }
    }
}
```

The test does not expect `DecapsulateException` when using a different, structurally valid private key. Since the two key pairs are generated independently, the secret recovered with the mismatched private key will differ from the sender's secret, with negligible collision probability under the algorithm.

## 8. Checking the Actual Provider Without Locking to a Default Name

`KEM.getInstance("DHKEM")` asks JCA to select an appropriate provider. The actual provider used for the encapsulator and decapsulator can be observed once those objects are constructed:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.KEM;
import org.junit.jupiter.api.Test;

class KemProviderTest {
    @Test
    void selectedProvidersAreAvailableForBothOperations() throws Exception {
        KeyPair recipientKeys = KeyPairGenerator.getInstance("X25519")
                .generateKeyPair();
        KEM kem = KemTestSupport.dhkemOrSkip();

        KEM.Encapsulator encapsulator = kem.newEncapsulator(recipientKeys.getPublic());
        KEM.Decapsulator decapsulator = kem.newDecapsulator(recipientKeys.getPrivate());

        assertNotNull(encapsulator.providerName());
        assertNotNull(decapsulator.providerName());
    }
}
```

Do not assert that the provider must be named `SunJCE` in portable tests. Another runtime might install a different provider, such as an HSM-backed provider. If compliance requires a specific provider, check the provider name according to deployment policy and run the test on that target environment.

Providers may choose implementations based on key type and parameters. Therefore, confirming `KEM.getInstance()` succeeds does not prove a provider can instantiate an encapsulator or decapsulator for the application's actual keys.

## 9. Testing Unsupported Algorithm Handling

When the application requests an algorithm absent from registered providers, `KEM.getInstance()` throws `NoSuchAlgorithmException`. You can test how the configuration layer translates this error into a clear startup failure:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.security.NoSuchAlgorithmException;
import javax.crypto.KEM;
import org.junit.jupiter.api.Test;

class UnsupportedKemAlgorithmTest {
    @Test
    void unknownAlgorithmIsReported() {
        assertThrows(NoSuchAlgorithmException.class,
                () -> KEM.getInstance("NO-SUCH-KEM-ALGORITHM"));
    }
}
```

In production, do not wait until the first request to discover a provider lacks an algorithm. Verify KEM creation and required keys/parameters during service initialization or an appropriate health check.

## 10. Inspecting `SecretKey` Without Leaking Key Material

Guidelines when writing tests and logs:

- Never write `SecretKey.getEncoded()` into logs, exception messages, or test reports.
- Do not assert a fixed shared secret value because encapsulation uses randomness.
- Do not compare `SecretKey` by object identity; two distinct objects can hold identical key material.
- Use `MessageDigest.isEqual()` when tests need to compare two exportable key byte copies.
- Clear byte copies in `finally` after the test finishes using them.
- For non-exportable keys, test using the key in downstream cryptographic APIs instead of attempting to extract byte arrays.

Calling `Arrays.fill()` only zeroes the byte copy held by the test. It does not guarantee clearing any internal copies inside the provider, JVM, or hardware. Do not interpret this operation as full key-material zeroization.

## 11. Separating Unit Tests, Provider Tests, and Interoperability Tests

KEM depends on algorithms and providers, so divide test responsibilities:

| Test type | Scope | Example |
|---|---|---|
| Protocol logic unit tests | Message framing/parsing, algorithm ID selection, error handling | Rejecting messages missing fields or having invalid versions |
| Provider tests | Whether the target runtime supports the algorithm, key type, and parameters | DHKEM/X25519 round-trip on the deployment JDK |
| Negative provider tests | Provider rejects invalid encodings or keys | Wrong encapsulation length, incompatible key type |
| Interoperability tests | Whether two independent implementations exchange messages and recover matching secrets | Different sender vs. recipient provider/JDK |
| Protocol integration tests | Whether KEM integrates properly with KDF, AEAD, and authentication | Modifying encapsulation/context causes data authentication to fail |

Do not use a unit test with the default provider to claim compatibility across all JDKs or HSMs. Interoperability must be tested against the actual runtimes and providers deployed in production.

## 12. Common Testing Mistakes

| Mistake | Why it is wrong | Appropriate approach |
|---|---|---|
| Comparing shared secrets against a fixed value | Encapsulation uses randomness | Compare sender and recipient secrets within the same run |
| Comparing `SecretKey` objects with `==` | Two distinct objects can represent the same key material | Compare key bytes in exportable-provider tests or use keys in subsequent operations |
| Assuming `getEncoded()` is always non-null | HSMs/providers may disallow key export | Select an exportable test provider or test via KDF/cipher |
| Flipping a bit and always expecting `DecapsulateException` | An altered but structurally valid message may yield a different secret | Test malformed encodings separately; verify integrity at the AEAD/protocol layer |
| Using a different private key and always expecting an exception | Decapsulation with another valid key may return a different secret | Compare secrets or authenticate at the protocol layer |
| Hardcoding the default provider | Tests break on runtimes with different providers | Inspect the actual provider; assert a name only when policy requires |
| Using one bad length for all algorithms | Encapsulation length depends on the KEM and key type | Derive formats from the specific algorithm specification |
| Checking only `KEM.getInstance()` | Does not confirm keys and parameters are supported by the provider | Create encapsulators/decapsulators with real keys |
| Logging shared secrets for debugging | Can leak key material in CI/logs | Log only non-sensitive algorithm, provider, and error states |

## 13. Checklist for KEM Tests

Before finalizing the test suite, verify:

1. Are tests running on a JDK/provider that supports the required algorithm and key type?
2. Does the round-trip use matching public/private keys from the same key pair?
3. Are shared secrets compared by key material rather than object identity?
4. Do tests handle the case where `getEncoded()` returns `null`?
5. Are malformed inputs based on the format of the exact algorithm under test?
6. Do tests distinguish malformed inputs from altered messages that remain structurally valid?
7. Have you avoided assuming KEM itself authenticates peers or protects protocol integrity?
8. Are the actual providers of the encapsulator and decapsulator observed when needed?
9. Are secrets and private keys kept out of logs and assertion output?
10. Are interoperability and protocol integration tested separately on the target deployment environment?

## References

- [Java SE 21 API: `javax.crypto.KEM`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API: `javax.crypto.DecapsulateException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/DecapsulateException.html)
- [Java Security Standard Algorithm Names — Java 21](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [Oracle Providers Documentation — Java 21](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html)

## Conclusion

Testing KEM must demonstrate that sender and recipient recover the same shared secret from a matching key pair and encapsulation message. For DHKEM/X25519, you can verify round-trips with JUnit Jupiter, compare key material when the provider allows export, and confirm truncated messages are rejected with `DecapsulateException`. Never assume every byte modification or mismatched private key must throw an exception: KEM does not by itself provide authentication or protocol integrity. Inspect the actual provider, protect key material, and test KDF/AEAD along with protocol authentication steps separately.
