# DHKEM and Preparing Compatible Key Pairs

In Java 21, the `javax.crypto.KEM` API provides a Key Encapsulation Mechanism. With DHKEM, the sender uses the **recipient's public key** to generate a shared secret and an encapsulation message; the recipient uses the **corresponding private key** along with that message to recover the exact same shared secret.

The decisive factor for compatibility is that both parties must agree on the same Diffie-Hellman group and the same DHKEM variant. For example, an X25519 public key must be paired with an X25519 private key; an EC public key on `secp256r1` must be paired with an EC private key on `secp256r1` itself. You cannot arbitrarily pair key pairs just because they are asymmetric keys.

## 1. What Does DHKEM Do?

DHKEM is a Diffie-Hellman-based KEM defined in RFC 9180. It turns a Diffie-Hellman exchange into a mechanism that produces a shared secret and an encapsulation message.

Basic workflow:

~~~text
RECIPIENT                                     SENDER
Generate static key pair
(privateR, publicR)
      |
      +---- publish publicR -------------------->
                                                 |
                                      Receive authenticated publicR
                                                 |
                                      Generate ephemeral key pair
                                      (privateE, publicE)
                                                 |
                                      DH(privateE, publicR)
                                                 |
                                      DHKEM's KDF
                                                 |
                                      sharedSecret + enc
                                                 |
      <------------- enc ------------------------+
      |
Use privateR and enc
to compute DH(privateR, publicE)
      |
Use the same KDF and context
      |
sharedSecret matches sender
~~~

In base mode:

- The recipient generates and holds a long-term key pair: `privateR` and `publicR`.
- The sender receives the recipient's public key.
- When `encapsulate()` is called, the implementation generates a new ephemeral key pair for that encapsulation.
- The sender retains the shared secret; the encapsulation message `enc` is sent to the recipient.
- The recipient uses its own private key and `enc` to regenerate the shared secret.

The recipient's private key and the shared secret are never sent over the network. Nor does the sender need to generate and transmit an ephemeral private key itself; DHKEM generates the ephemeral key pair internally during encapsulation.

DHKEM only produces a shared secret and an encapsulation message. It does not encrypt the application payload on its own. In HPKE, DHKEM is combined with a KDF and AEAD to form a complete encryption/decryption workflow.

## 2. DHKEM Groups Defined by RFC 9180

RFC 9180 defines the following DHKEM variants:

| DH Group | Internal KDF of DHKEM | KEM ID | `enc` Size |
|---|---|---:|---:|
| X25519 | HKDF-SHA256 | 0x0020 | 32 bytes |
| X448 | HKDF-SHA512 | 0x0021 | 56 bytes |
| P-256 (secp256r1) | HKDF-SHA256 | 0x0010 | 65 bytes |
| P-384 (secp384r1) | HKDF-SHA384 | 0x0011 | 97 bytes |
| P-521 (secp521r1) | HKDF-SHA512 | 0x0012 | 133 bytes |

The KEM ID identifies the exact DHKEM variant in the HPKE protocol. The length of `enc` is the serialized size of the ephemeral public key according to the group's rules, not the size of a full X.509 public key.

In Oracle JDK 21, SunJCE's provider documentation states that DHKEM accepts:

- EC keys on the curves `secp256r1`, `secp384r1`, and `secp521r1`.
- XDH keys on `Curve25519` and `Curve448`, corresponding to the Java choices `X25519` and `X448`.

When deploying on another JDK or security provider, check the list of algorithms and key types that the actual provider supports. The standard name DHKEM does not mean every provider must support every group.

## 3. Generating an X25519 Key Pair in Java 21

X25519 is a concise choice for Java 21 examples. The recipient generates a key pair using KeyPairGenerator:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator keyPairGenerator =
    KeyPairGenerator.getInstance("X25519");

KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();

var recipientPublicKey = recipientKeyPair.getPublic();
var recipientPrivateKey = recipientKeyPair.getPrivate();
~~~

`recipientPublicKey` is published to the sender over an authenticated channel. `recipientPrivateKey` is kept secret on the recipient side.

Do not generate a public key and private key independently and pair them together. Obtain both from the same KeyPair or load an exact pair that was generated and stored together.

## 4. Generating a Compatible EC Key Pair

If the protocol requires the NIST P-256 curve, generate an EC key with the exact named curve:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.spec.ECGenParameterSpec;

KeyPairGenerator keyPairGenerator =
    KeyPairGenerator.getInstance("EC");

keyPairGenerator.initialize(
    new ECGenParameterSpec("secp256r1")
);

KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();
~~~

For the remaining EC groups supported by Oracle JDK 21 SunJCE, use the exact curve name:

~~~java
keyPairGenerator.initialize(new ECGenParameterSpec("secp384r1"));
// If choosing P-521, use "secp521r1" instead of "secp384r1" above.
~~~

Do not rely solely on `getAlgorithm()` returning `EC`: P-256, P-384, and P-521 can all share the general algorithm name `EC`, while having different curve parameters. Both parties must use the same named curve.

## 5. Pairing Key Pairs with DHKEM

The table below suggests how to generate key pairs for the groups supported by Oracle JDK 21 SunJCE:

| DHKEM Group | KeyPairGenerator | Parameters |
|---|---|---|
| X25519 | KeyPairGenerator.getInstance("X25519") | No additional initialization needed |
| X448 | KeyPairGenerator.getInstance("X448") | No additional initialization needed |
| P-256 | KeyPairGenerator.getInstance("EC") | ECGenParameterSpec("secp256r1") |
| P-384 | KeyPairGenerator.getInstance("EC") | ECGenParameterSpec("secp384r1") |
| P-521 | KeyPairGenerator.getInstance("EC") | ECGenParameterSpec("secp521r1") |

The following pairings are incompatible:

- An X25519 public key with an X448 private key.
- A P-256 public key with a P-384 private key.
- An EC public key with an X25519 private key.
- An Ed25519 signing key with DHKEM X25519.

In particular, Ed25519 and X25519 have similar names but different purposes. Ed25519 is used for digital signatures; X25519 is used for Diffie-Hellman key exchange. Do not use them interchangeably or convert keys manually without a standardized conversion procedure and explicit requirement.

RSA is also not a key type for DHKEM. DHKEM requires a key pair belonging to a Diffie-Hellman group supported by the provider.

## 6. Encapsulating and Decapsulating with the KEM API

Java 21 includes `javax.crypto.KEM`. The following example uses X25519 on the recipient side and performs a round of encapsulation/decapsulation:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

// The recipient generates an X25519 key pair.
KeyPairGenerator keyPairGenerator =
    KeyPairGenerator.getInstance("X25519");

KeyPair recipientKeyPair = keyPairGenerator.generateKeyPair();

// The sender encapsulates using the recipient's public key.
KEM senderKem = KEM.getInstance("DHKEM");

KEM.Encapsulated encapsulated = senderKem
    .newEncapsulator(recipientKeyPair.getPublic())
    .encapsulate();

SecretKey senderSecret = encapsulated.key();
byte[] enc = encapsulated.encapsulation();

// Send enc to the recipient via the application protocol.
// Do not send senderSecret.

// The recipient decapsulates using the corresponding private key.
KEM receiverKem = KEM.getInstance("DHKEM");

SecretKey receiverSecret = receiverKem
    .newDecapsulator(recipientKeyPair.getPrivate())
    .decapsulate(enc);

// For example verification only: both sides must obtain the same shared secret.
if (!MessageDigest.isEqual(
        senderSecret.getEncoded(),
        receiverSecret.getEncoded())) {
    throw new IllegalStateException("DHKEM shared secrets do not match");
}
~~~

In the example:

- `newEncapsulator` takes the recipient's public key.
- `encapsulate()` generates the shared secret and `enc`.
- `encapsulated.key()` returns the shared secret as a `SecretKey`.
- `encapsulated.encapsulation()` returns the byte array containing the encapsulation message.
- `newDecapsulator` takes the recipient's private key.
- `decapsulate(enc)` recovers the corresponding shared secret.

Each call to `encapsulate()` generates a new shared secret and encapsulation message. Do not reuse an old `enc` as if it were a fresh key exchange.

Verification using `getEncoded()` is suitable for exportable keys in a demo environment. In an HSM environment or with a provider producing non-exportable keys, do not assume `getEncoded()` always returns a byte array; use the key object through the APIs supported by the provider.

## 7. The Shared Secret Is Not the Encapsulation Message

The two returned values serve different roles:

| Value | Meaning | Sent to Recipient? |
|---|---|---|
| encapsulated.key() | Shared secret generated by the sender | No |
| encapsulated.encapsulation() | Encapsulation message carrying the ephemeral public key representation | Yes |
| Application ciphertext | Data encrypted with a symmetric key after establishment | Yes, if the application encrypts payloads |

Never send the shared secret or private key over the network. The recipient only needs `enc`, the corresponding private key, and the suite information agreed upon by the protocol.

Also do not confuse `enc` with `recipientPublicKey.getEncoded()`:

- `PublicKey.getEncoded()` typically returns the public key in X.509 SubjectPublicKeyInfo format.
- `enc` is the representation of the ephemeral public key according to DHKEM's serialization rules.
- For EC, RFC 9180 uses the uncompressed elliptic curve point representation for encapsulation.
- For X25519/X448, encapsulation uses the fixed-length public key byte sequence.

Therefore, do not take the X.509 bytes of the recipient's public key and treat them as `enc`.

## 8. KDF and AEAD: DHKEM Is Not All of HPKE

DHKEM produces a shared secret. Under the Java 21 KEM API, the returned shared secret is typically used as input keying material for a KDF.

HPKE per RFC 9180 combines three components:

1. **KEM:** produces the shared secret and encapsulation message.
2. **KDF:** derives keys and nonces according to the suite/context.
3. **AEAD:** encrypts and authenticates the payload.

Therefore, merely calling `KEM.getInstance("DHKEM")` does not implement full HPKE. If the system requires RFC 9180 compatibility, both parties must agree on the KEM, KDF, AEAD, mode, and context; use a tested HPKE implementation rather than assembling the cryptographic steps into a custom protocol.

Java 21 provides the KEM API, but does not have a complete HPKE API in `javax.crypto.KEM`. The KEM API also does not authenticate the sender's identity or guarantee that a received public key genuinely belongs to the right server.

## 9. Authenticating Public Keys and Protecting Private Keys

DHKEM base mode assumes the sender already holds the recipient's genuine public key. If an attacker replaces the recipient's public key with their own public key, the sender can end up encapsulating to the attacker's key.

Therefore, the public key must be authenticated before use, for example through:

- X.509 certificates and proper certificate chain/hostname verification.
- An authenticated, access-controlled public key directory.
- Public key fingerprint pinning with an update/rotation policy.
- A key distribution channel protected by authentication.

The recipient's private key must be protected using an appropriate key management mechanism, such as password-protected PKCS#12, a secrets management system, or an HSM. Do not log private keys or shared secrets, embed private keys in source code, or send the private key alongside the public key.

When storing or exchanging keys in standard formats:

- Public keys are usually encoded as X.509 SubjectPublicKeyInfo.
- Exportable private keys usually use PKCS#8.
- If a key resides in an HSM or a non-exportable provider, keep the key as a provider handle/key object.
- Store metadata identifying the key, algorithm, and named curve so the right private key is selected during decapsulation.

## 10. Selecting the Right Key Pair When Multiple Recipient Keys Exist

A system may have multiple recipient keys due to rotation, multiple tenants, or multiple devices. In that case, the application message should carry enough metadata for the recipient to locate the right private key:

~~~text
protocolVersion
kemId / group
recipientKeyId
encapsulation (enc)
ciphertext
~~~

`enc` does not by itself tell the application which private key in its keystore to pick. `recipientKeyId` routes to the right key pair; `kemId` or suite information identifies the exact group and variant.

When rotating keys:

1. Generate a new key pair on the agreed group.
2. Publish the new public key along with the key ID and suite information.
3. Senders begin encapsulating for the new key ID after authentication.
4. The recipient retains the old private key for as long as valid data still needs to be decrypted.
5. Once the compatibility period expires, revoke or delete the old private key according to the retention policy.

Do not delete the old private key before verifying that stored ciphertexts or active sessions no longer need it.

## 11. Common Compatibility Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| NoSuchAlgorithmException when getting DHKEM | Current provider does not implement DHKEM | Check JDK/provider and supported KEM list |
| InvalidKeyException when creating encapsulator | Public key is wrong type, wrong group, or invalid | Check key algorithm and named curve |
| Decapsulation fails | Mismatched private key, invalid enc, or wrong suite | Check key ID, DHKEM group, and transmitted data |
| Two parties do not derive the same secret | Parties use different key pairs or variants | Check group, provider, and encapsulation transmission |
| Cannot decrypt ciphertext | Treating KEM as if it were full HPKE, or mismatched KDF/AEAD/context | Align the entire HPKE suite and use a compatible HPKE implementation |

With `KEM.getInstance("DHKEM")`, the provider is selected based on the keys and parameters passed to `newEncapsulator`/`newDecapsulator`. If no provider is specified, the encapsulator and decapsulator can even be supplied by different providers. You can check `providerName()` on both objects when diagnosing environmental differences. General-purpose applications should use the default provider selection mechanism instead of hard-coding `SunJCE`, so as not to lock the application to a specific provider.

## 12. DHKEM and Post-Quantum Requirements

DHKEM is based on Diffie-Hellman over EC or XDH groups. This is classical public-key cryptography, not a post-quantum KEM.

Java 21 standardizes the KEM API and Oracle JDK 21 provides DHKEM in SunJCE. ML-KEM per FIPS 203 was added as a built-in implementation in JDK 24 via JEP 496. If a system has quantum-resistance requirements, do not treat DHKEM as a post-quantum solution; evaluate ML-KEM or an appropriate hybrid design based on the actual JDK/provider and interoperability requirements.

## 13. Checklist for Preparing Compatible Key Pairs

- [ ] Choose a DHKEM group ahead of time that both endpoints and providers support.
- [ ] Generate the key pair using the matching KeyPairGenerator: X25519/X448 or EC with the agreed named curve.
- [ ] Pass the recipient's public key to `newEncapsulator`.
- [ ] Pass the recipient's corresponding private key to `newDecapsulator`.
- [ ] Do not pair a public key and private key from two different groups.
- [ ] Do not use RSA or Ed25519/Ed448 as a DHKEM key pair.
- [ ] Authenticate the public key before sending confidential data.
- [ ] Protect the private key and never transmit the shared secret over the network.
- [ ] Send `enc` along with the key ID and necessary suite metadata.
- [ ] Distinguish KEM from full HPKE; align KDF and AEAD if encrypting payloads.
- [ ] Verify the provider/curve on the exact JDK that will be deployed.
- [ ] If post-quantum requirements apply, evaluate ML-KEM/hybrid instead of treating DHKEM as quantum-safe.

## Official References

- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Java SE 21 API — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulator.html)
- [Java SE 21 API — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Decapsulator.html)
- [Java SE 21 API — KEM.Encapsulated](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.Encapsulated.html)
- [Oracle JDK 21 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/21/security/oracle-providers.html)
- [Java SE 21 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [RFC 9180 — Hybrid Public Key Encryption, Section 4.1 and Section 7.1](https://www.rfc-editor.org/rfc/rfc9180.html)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
- [JEP 496 — Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496)
