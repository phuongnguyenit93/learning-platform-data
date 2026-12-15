# Choosing Algorithms, Key Lengths, and Handling Invalid Inputs

Java 21 brings `javax.crypto.KEM` into the Java Cryptography Architecture (JCA), providing a unified API for two operations: encapsulating a shared secret on the sender side (*encapsulation*) and recovering the shared secret on the recipient side (*decapsulation*). This API enables two parties to establish a shared secret over a public channel; KEM itself does not encrypt application data.

When choosing a KEM, you must determine an algorithm supported by both sides, the key type and algorithm parameters, the encapsulation message size, the shared secret size, and how to handle malformed input data. In Java 21, the built-in SunJCE provider supplies `DHKEM`. Post-quantum ML-KEM standards were finalized after Java 21 was released and are supported in newer JDKs/providers; clearly distinguish the capabilities of the runtime currently running.

## 1. What Does KEM Do and Not Do?

A KEM involves three logical steps:

1. The recipient generates a KEM key pair and publishes the public key.
2. The sender uses that public key to produce a shared secret along with an encapsulation message; sends this message to the recipient.
3. The recipient uses its private key and the encapsulation message to recover the same shared secret.

```text
Recipient                                 Sender
   |                                         |
   |-- Publish public key ------------------>|
   |                                         |
   |                              Encapsulate(public key)
   |                              -> shared secret S
   |                              -> encapsulation E
   |<------------- send E -------------------|
   |                                         |
Decapsulate(private key, E)                  |
   -> shared secret S                        |
   |                                         |
   +----------- Both sides have same S ------+
```

The shared secret is usually passed through a key derivation function (KDF) to produce encryption keys, authentication keys, or other session keys. Application data is then protected using an authenticated symmetric algorithm (AEAD), such as AES-GCM or ChaCha20-Poly1305.

KEM does not by itself provide:

- Encryption and decryption of arbitrary payloads.
- Authentication of the public key owner's identity.
- Tamper protection for application data.
- Protocol session, nonce, replay, or message ordering management.

If a complete encryption protocol is needed, use an HPKE implementation per RFC 9180 or an evaluated protocol instead of combining KEM, KDF, and AEAD in a custom format.

## 2. The KEM API Available in Java 21

`KEM` is a class in the `javax.crypto` package, available since Java 21. Commonly used components:

| API | Role |
|---|---|
| `KEM.getInstance(algorithm)` | Obtains a KEM algorithm implementation from an available provider |
| `newEncapsulator(publicKey)` | Creates an encapsulator object on the sender side |
| `Encapsulator.encapsulate()` | Generates a shared secret and encapsulation message |
| `KEM.Encapsulated.key()` | Retrieves the shared secret as a `SecretKey` |
| `KEM.Encapsulated.encapsulation()` | Retrieves the byte array to send to the recipient |
| `newDecapsulator(privateKey)` | Creates a decapsulator object on the recipient side |
| `Decapsulator.decapsulate(encapsulation)` | Recovers the shared secret |
| `secretSize()` | Gets the number of bytes in the shared secret |
| `encapsulationSize()` | Gets the number of bytes in the encapsulation message |
| `providerName()` | Inspects the actual provider selected for the encapsulator/decapsulator |

The API also includes overloads for passing `SecureRandom`, `AlgorithmParameterSpec`, or requesting a slice of shared secret bytes with a key algorithm name. Not every provider supports every combination of parameters; only use combinations documented as supported by the target provider and protocol.

## 3. Selecting an Algorithm in Java 21

The standard algorithm name published by JDK 21 for `KEM` is `DHKEM`, meaning DH-Based KEM per RFC 9180. In Oracle JDK 21, the SunJCE provider implements `DHKEM` and accepts the following key types:

- EC on the curves `secp256r1`, `secp384r1`, `secp521r1`.
- XDH on Curve25519 (`X25519`) and Curve448 (`X448`).

The name `DHKEM` is the KEM service name. The curve of the public/private keys determines the specific Diffie-Hellman group used. Therefore, both sides must agree on the same algorithm, the same group/curve, and the same encapsulation format.

### Selecting a Key Group

| Key Group | Shared Secret (`Nsecret`) | Encapsulation (`Nenc`) | Notes |
|---|---:|---:|---|
| `secp256r1` / P-256 | 32 bytes | 65 bytes | Suitable when systems already use EC P-256 |
| `secp384r1` / P-384 | 48 bytes | 97 bytes | EC option with higher security margin than P-256 |
| `secp521r1` / P-521 | 64 bytes | 133 bytes | Larger message size; compatibility must be verified |
| `X25519` | 32 bytes | 32 bytes | Compact choice defined by RFC 9180 |
| `X448` | 64 bytes | 56 bytes | XDH group with larger size and cost than X25519 |

The sizes in the table are the shared secret and encapsulation message lengths for the corresponding DHKEM suites in RFC 9180. They are neither security bit levels nor AES key sizes. For example, a 64-byte shared secret does not mean the algorithm has a 512-bit security level.

For a new application on Java 21, `X25519` is often a practical choice if both sides support it and the protocol permits. If compatibility with existing EC infrastructure is needed, choose P-256 or P-384 per organizational cryptographic policy. Do not select a group based solely on byte length; consider security level, interoperability, certification requirements, performance, and key formats on both ends.

### Checking Providers Before Deployment

JCA allows multiple providers to supply the same service. Request the algorithm by its standard name and let JCA choose an appropriate provider unless deployment policy mandates a specific provider:

```java
KEM kem = KEM.getInstance("DHKEM");
KEM.Encapsulator encapsulator = kem.newEncapsulator(recipientPublicKey);

System.out.println("KEM: " + kem.getAlgorithm());
System.out.println("Provider: " + encapsulator.providerName());
System.out.println("Secret bytes: " + encapsulator.secretSize());
System.out.println("Encapsulation bytes: " + encapsulator.encapsulationSize());
```

`KEM.getInstance("DHKEM")` only succeeds if a provider supports the algorithm. `newEncapsulator` also checks whether the public key is valid and accepted by the implementation. Do not only check the algorithm name at compile time; verify on the exact JDK, provider, and key types of the deployment environment.

## 4. Shared Secret Length and Symmetric Keys

The shared secret size is determined by the KEM and parameter set. Do not arbitrarily assume every KEM returns 32 bytes. You can query this before encapsulating:

```java
KEM kem = KEM.getInstance("DHKEM");
KEM.Encapsulator encapsulator = kem.newEncapsulator(recipientPublicKey);

int sharedSecretLength = encapsulator.secretSize();
int messageLength = encapsulator.encapsulationSize();
```

The shared secret should not be used directly as an arbitrary key for every algorithm. Use a protocol-specified KDF to derive keys of the exact length and purpose required:

| Symmetric Key to Derive | Key Length |
|---|---:|
| AES-128 | 16 bytes |
| AES-256 | 32 bytes |
| ChaCha20 | 32 bytes |

A KDF also provides domain separation and context binding: the same shared secret can be derived into separate keys for encryption, authentication, or the two transmission directions without reusing the same key bytes arbitrarily. The context should be defined by the protocol, such as session identifier, party roles, and negotiated suite.

Java 21's `KEM` API returns the shared secret as a `SecretKey`, and the API documentation notes it is typically used as input keying material for a KDF. If HPKE is needed, use an RFC 9180-compliant implementation. Do not write your own HKDF or key schedule format in production applications without expert cryptographic review.

## 5. Encapsulation and Decapsulation Example with X25519

The following example illustrates one shared secret exchange round using `DHKEM` over X25519. The recipient creates a key pair; the sender only needs the public key; the recipient uses the corresponding private key to decapsulate.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class DhkemExample {
    public static void main(String[] args) throws Exception {
        // Recipient generates a key pair and publishes the public key over an authenticated channel.
        KeyPairGenerator keyPairGenerator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = keyPairGenerator.generateKeyPair();

        // Sender encapsulates using the recipient's public key.
        KEM kem = KEM.getInstance("DHKEM");
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipientKeys.getPublic());

        KEM.Encapsulated result = encapsulator.encapsulate();
        byte[] encapsulation = result.encapsulation();
        SecretKey senderSecret = result.key();

        // Recipient decapsulates using the corresponding private key.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(recipientKeys.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(encapsulation);

        // Round-trip check for illustrative example only.
        if (!Arrays.equals(senderSecret.getEncoded(),
                           receiverSecret.getEncoded())) {
            throw new IllegalStateException("Shared secrets do not match");
        }

        System.out.println("KEM: " + kem.getAlgorithm());
        System.out.println("Encapsulation size: " + encapsulation.length);
        System.out.println("Shared secret size: " + encapsulator.secretSize());
    }
}
```

Never transmit the private key or shared secret over the network. Send only the encapsulation message along with required protocol information. In a real application, `recipientKeys.getPublic()` must be authenticated as belonging to the intended recipient; if an attacker substitutes the public key with their own, KEM can still produce a shared secret, but there is no longer any guarantee the secret is shared with the right party.

The `Arrays.equals` comparison in the example is solely for checking both outputs in a demo article. Never write shared secrets to logs, console output, telemetry, or exception messages. When building real protocols, use a KDF and AEAD/HPKE to verify the integrity of encrypted data rather than comparing or transmitting raw secrets.

## 6. ML-KEM and Current Post-Quantum Requirements

`DHKEM` in Java 21 relies on Diffie-Hellman with EC/XDH. It is a current choice for compatible protocols, but it is not a post-quantum KEM. If a system requires resistance against an adversary with a sufficiently powerful quantum computer, ML-KEM per NIST FIPS 203 must be considered.

FIPS 203 was issued by NIST on August 13, 2024 and defines three parameter sets:

| Parameter Set | Public Encapsulation Key | Private Decapsulation Key | Ciphertext | Shared Secret |
|---|---:|---:|---:|---:|
| ML-KEM-512 | 800 bytes | 1,632 bytes | 768 bytes | 32 bytes |
| ML-KEM-768 | 1,184 bytes | 2,400 bytes | 1,088 bytes | 32 bytes |
| ML-KEM-1024 | 1,568 bytes | 3,168 bytes | 1,568 bytes | 32 bytes |

These parameter sets correspond to security categories 1, 3, and 5. When selecting among them, weigh security level, public key/ciphertext sizes, bandwidth, performance, and interoperability requirements. ML-KEM-768 is a balanced choice often provided as the default in Oracle JDK 24, though the final decision must follow the system's policy and protocol.

**Distinguishing Java versions:** Oracle JDK 21 ships with `DHKEM` in SunJCE; Java 21's KEM standard names list does not yet include `ML-KEM`. Oracle JDK 24 adds `ML-KEM`, `ML-KEM-512`, `ML-KEM-768`, and `ML-KEM-1024` in SunJCE. Consequently, Java 21 code cannot call `KEM.getInstance("ML-KEM")` by default without installing a supporting external provider. If post-quantum resistance is mandatory, upgrade the runtime or use a vetted provider confirmed to be compatible with FIPS 203.

Do not use draft Kyber names or older experimental formats in place of final ML-KEM. For new deployments, consult FIPS 203, current errata, and KEM usage guidance in NIST SP 800-227.

## 7. Validating Inputs Before Calling KEM

Invalid inputs can enter at several layers. Validate data at the request boundary and continue letting the provider verify cryptographic validity.

### Algorithm Name and Provider

- Do not accept an arbitrary algorithm name from users and pass it straight into `KEM.getInstance`.
- Use an allowlist of suites defined by the protocol, such as `DHKEM` in Java 21 environments.
- If no provider supports it, `KEM.getInstance` throws `NoSuchAlgorithmException`.
- If `null` is passed as the algorithm name, the method throws `NullPointerException`.
- Avoid pinning a provider name in cross-platform applications unless required by operational/certification rules; inspect the actual provider with `providerName()`.

### Public Key and Private Key

`newEncapsulator(publicKey)` requires a non-null public key valid for the selected KEM/provider. `newDecapsulator(privateKey)` likewise requires a valid private key. The API may throw `InvalidKeyException` if the key is null or rejected.

Checks to perform:

1. Confirm the public key comes from a certificate, key directory, or authenticated source.
2. Confirm the algorithm and curve/parameter set match the agreed suite.
3. When importing keys from files or an HSM, verify format, origin, revocation status, and access permissions.
4. Ensure the public key and private key belong to the same key pair. Ideally generate them in the same key generation workflow; if imported separately, verify consistency during provisioning using an approved procedure.
5. Protect the private key using an appropriate keystore/HSM; never place private keys in logs, source code, or unprotected configurations.

Do not accept a public key merely because it parses into a `PublicKey`. Being parseable does not prove the key belongs to the intended recipient.

### Encapsulation Message

On the receiver side, you can check length before decapsulating:

```java
KEM.Decapsulator decapsulator = kem.newDecapsulator(recipientPrivateKey);

if (encapsulation == null
        || encapsulation.length != decapsulator.encapsulationSize()) {
    throw new IllegalArgumentException("Encapsulation has an invalid size");
}

SecretKey sharedSecret = decapsulator.decapsulate(encapsulation);
```

Having the right length is only an initial structural check; it does not prove the contents are valid. With the Java KEM API, null data can trigger `NullPointerException`; wrong-sized data or decapsulation failures may be reported by the provider via `DecapsulateException`.

Do not assume all KEMs handle invalid ciphertexts identically. For instance, ML-KEM per FIPS 203 uses *implicit rejection*: if re-encryption checks fail, the algorithm returns a pseudorandom shared secret derived according to standard rules rather than raising a direct decapsulation error signal. Therefore, with ML-KEM, an invalid ciphertext may proceed to the KDF step and produce a different key; the failure is then detected during AEAD authentication verification. Applications must not attempt to distinguish the implicit rejection branch via timing, logs, or network responses.

### Parameters and Lengths When Requesting a Specific `SecretKey`

The `encapsulate(from, to, algorithm)` and `decapsulate(encapsulation, from, to, algorithm)` overloads extract a byte slice of the shared secret and assign an algorithm name to the returned `SecretKey`. Ensure `0 <= from <= to <= secretSize()`; out-of-bounds indices cause `IndexOutOfBoundsException`. A provider may throw `UnsupportedOperationException` if it does not support the requested length and algorithm name combination.

Do not use this overload to invent a custom key schedule. Follow the KDF and key lengths prescribed by the protocol; ensure both sides use the exact same offset, length, and algorithm.

## 8. Error Handling and Preventing Information Leaks

| Scenario | Typical API Outcome | Handling |
|---|---|---|
| No provider supports the KEM algorithm | `NoSuchAlgorithmException` | Verify JDK/provider and suite allowlist |
| Null algorithm name | `NullPointerException` | Validate configuration before calling |
| Null or invalid public/private key | `InvalidKeyException` | Verify origin, key type, and parameter set |
| Wrong or missing KEM parameters | `InvalidAlgorithmParameterException` | Align parameters between encapsulation and decapsulation |
| Null encapsulation | `NullPointerException` | Validate data at the receiving boundary |
| Wrong-sized encapsulation or decapsulation failure | `DecapsulateException` for implementations raising explicit errors | Log error safely; do not reveal details to untrusted peers |
| Offset/length outside shared secret | `IndexOutOfBoundsException` | Validate `from` and `to` against `secretSize()` |
| Provider does not support requested slice/SecretKey name | `UnsupportedOperationException` | Choose a provider-supported derivation method or use a protocol-specific KDF |

Never return stack traces, private key types, secret data, or internal validation details to untrusted clients. External responses should follow a uniform error policy; internal logs should record only necessary metadata such as suite, provider, correlation ID, and normalized error category. Do not log the encapsulation byte array if the protocol or security policy forbids it.

With ML-KEM, implicit rejection means `decapsulate()` can return a different secret instead of throwing an exception when ciphertext is modified. Do not treat `decapsulate()` returning normally as proof that application data is valid; you must complete AEAD authentication and accept plaintext only after tag verification succeeds.

## 9. Safe Principles When Integrating KEM

- Authenticate the recipient's public key prior to encapsulating; KEM does not authenticate identity by itself.
- Use a cryptographic randomness source managed by the provider; never build randomness from timestamps, counters, or regular `Random`.
- Do not reuse encapsulation messages or manually reuse ephemeral secrets outside protocol rules.
- Use standardized KDF and AEAD/HPKE; never use raw shared secrets to encrypt arbitrary data.
- Bind context, protocol version, both party identities, and the negotiated suite into the key schedule per protocol rules to prevent context confusion or downgrade attacks.
- Protect private keys and zero/release secret copies where allowed by the API and environment.
- Do not reimplement KEM algorithms yourself, modify ciphertexts before decapsulating, or skip AEAD tag checks.
- Test interoperability using the exact providers/JDKs of both endpoints; matching algorithm names do not guarantee every provider supports the same key encoding or parameter set.

## 10. Checklist for Choosing KEM and Handling Data

- [ ] Determined whether requirements call for classical KEM or quantum resistance.
- [ ] For built-in Java 21, verified that the provider supports `DHKEM` and the required key/curve types.
- [ ] If ML-KEM is needed, selected a JDK/provider supporting FIPS 203; not assuming Java 21 ships it out of the box.
- [ ] Both sides agree on KEM, curve/parameter set, key format, and enveloping protocol.
- [ ] Authenticated that the public key belongs to the intended recipient.
- [ ] Verified shared secret and encapsulation sizes via `secretSize()`/`encapsulationSize()`.
- [ ] Not confusing shared secret byte count with security level or AEAD key size.
- [ ] Using KDF and AEAD/HPKE to derive session keys and protect data.
- [ ] Validated null values, key types, parameter sets, encapsulation lengths, and offsets/lengths.
- [ ] Understood the difference between `DecapsulateException` and ML-KEM's implicit rejection.
- [ ] Ensured decapsulation errors do not leak information via timing, logs, or network responses.
- [ ] Tested round-trip and interoperability with the exact deployment JDK/provider.

## References

- [KEM — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html): KEM API, provider selection, encapsulator/decapsulator, and X25519 example.
- [KEM.Encapsulator — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html): `encapsulate`, `secretSize`, `encapsulationSize`, and invalid input cases.
- [KEM.Decapsulator — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): `decapsulate`, encapsulation size, and `DecapsulateException`.
- [Java Security Standard Algorithm Names — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html): standard name `DHKEM` per RFC 9180.
- [JDK Providers Documentation — Java SE 21](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html): SunJCE support for `DHKEM` and accepted EC/XDH curves.
- [RFC 9180: Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html): DHKEM, shared secret/encapsulation sizes, and combining KEM, KDF, and AEAD in HPKE.
- [NIST FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final): ML-KEM-512, ML-KEM-768, and ML-KEM-1024; key/ciphertext sizes and implicit rejection.
- [Oracle JDK 24 Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): ML-KEM standard names supported in JDKs newer than Java 21.
- [NIST SP 800-227: Recommendations for Key-Encapsulation Mechanisms](https://csrc.nist.gov/pubs/sp/800/227/final): current NIST guidance on secure KEM deployment and usage.
