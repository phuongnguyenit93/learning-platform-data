# HPKEParameterSpec and Ciphersuite Selection

## Objectives

After this lesson, you will be able to:

- Explain how HPKE combines KEM, KDF, and AEAD to encrypt data for a recipient's public key.
- Create an HPKEParameterSpec using of() and select a compatible algorithm suite.
- Distinguish the roles of KEM, KDF, and AEAD; pick a KEM matching the recipient's key type.
- Choose base, PSK, auth, or auth_psk mode using the corresponding configuration methods.
- Configure info, PSK, authentication keys, and encapsulation on the proper sender/recipient side.
- Use Cipher.getInstance("HPKE") to encrypt and decrypt.
- Transmit the key encapsulation message, ciphertext, and required metadata between both sides.
- Understand how HPKE manages nonces via sequence counters when processing multiple messages.
- Check initialization errors, Provider support, and HPKE's security boundaries.

## 1. What is HPKE and how does Java 26 support it?

HPKE (Hybrid Public Key Encryption) is a mechanism for encrypting data to a recipient's public key. It combines three components:

1. **KEM – Key Encapsulation Mechanism:** establishes a shared secret for the sender and recipient. The sender uses the recipient's public key; the recipient uses the corresponding private key to recover the shared secret.
2. **KDF – Key Derivation Function:** derives keys and nonces from the shared secret and context information.
3. **AEAD – Authenticated Encryption with Associated Data:** encrypts plaintext and protects the integrity of ciphertext along with additional authenticated data.

Starting in Java 26, JCA/JCE provides a Cipher algorithm with the standard name HPKE and the immutable configuration class HPKEParameterSpec in package javax.crypto.spec. This is a stable Java SE API, not a preview or incubator feature; neither --enable-preview nor extra modules are needed. The API has been available since Java 26.

Unlike AES/GCM, HPKE is not requested using a transformation of the form "algorithm/mode/padding". Obtain the Cipher using the exact single name:

~~~java
Cipher cipher = Cipher.getInstance("HPKE");
~~~

HPKE is not a TLS protocol and does not automatically define packet formats or version negotiation for an application. The application must still specify how encapsulation, ciphertext, key identifiers, and protocol parameters are exchanged.

The word "hybrid" in HPKE refers to combining public-key cryptography with efficient symmetric encryption. It does not mean the DHKEM suites in RFC 9180 are post-quantum mechanisms.

## 2. HPKEParameterSpec describes the suite and context

HPKEParameterSpec is a final, immutable class implementing AlgorithmParameterSpec. It describes the parameters needed to initialize an HPKE Cipher:

- KEM algorithm identifier.
- KDF algorithm identifier.
- AEAD algorithm identifier.
- Application-supplied info.
- Pre-shared key and PSK identifier if using PSK mode.
- Authentication key if using auth mode.
- Encapsulation message on the recipient side.

Create a basic configuration with the factory:

~~~java
HPKEParameterSpec parameters = HPKEParameterSpec.of(
    HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
    HPKEParameterSpec.KDF_HKDF_SHA256,
    HPKEParameterSpec.AEAD_AES_128_GCM
);
~~~

of(kem_id, kdf_id, aead_id) creates a configuration in mode_base with empty info. The three arguments are numeric identifiers defined by RFC 9180, not String algorithm names.

Additional parameters are added via with...() methods. Each method returns a new HPKEParameterSpec; the original object is unchanged. Calls can be chained:

~~~java
HPKEParameterSpec parameters = HPKEParameterSpec.of(
    HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
    HPKEParameterSpec.KDF_HKDF_SHA256,
    HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo("orders/v1".getBytes(StandardCharsets.UTF_8));
~~~

Algorithm IDs must be within the range 0 to 65535. of() validates the numeric range of the identifiers; whether a combination is accepted by a Provider with a specific key is determined when calling Cipher.init().

## 3. Choosing a KEM based on the recipient's key type

The KEM determines how the sender creates the shared secret and encapsulation message for the recipient's public key. The KEM also dictates the key type required by the HPKE Cipher.

JDK 26 defines the DHKEM identifiers per RFC 9180:

| HPKEParameterSpec constant | KEM ID | Recipient key type |
|---|---:|---|
| KEM_DHKEM_P_256_HKDF_SHA256 | 0x0010 | EC on secp256r1 / P-256 |
| KEM_DHKEM_P_384_HKDF_SHA384 | 0x0011 | EC on secp384r1 / P-384 |
| KEM_DHKEM_P_521_HKDF_SHA512 | 0x0012 | EC on secp521r1 / P-521 |
| KEM_DHKEM_X25519_HKDF_SHA256 | 0x0020 | XDH X25519 |
| KEM_DHKEM_X448_HKDF_SHA512 | 0x0021 | XDH X448 |

The KEM names include HKDF because each DHKEM uses an internal KDF to derive the shared secret from the Diffie-Hellman output. That is an internal KEM step.

**The HPKE suite's KDF is a separate choice.** Do not assume the KDF in the KEM's name must match the KDF identifier passed to of(). RFC 9180 defines two key-derivation layers: DHKEM's internal KDF and the KDF used in the HPKE key schedule. For example, the RFC includes suites that use DHKEM(P-256, HKDF-SHA256) while selecting HKDF-SHA512 as the HPKE KDF.

### Generating an X25519 key pair

Example generating recipient keys:

~~~java
KeyPairGenerator keyPairGenerator = KeyPairGenerator.getInstance("X25519");
KeyPair recipientKeys = keyPairGenerator.generateKeyPair();
~~~

The sender only needs the public key. The recipient keeps the corresponding private key for decryption. Never send the private key over the network or embed it in public configuration.

If using P-256, P-384, or P-521, generate an EC key pair on the corresponding named curve and ensure the public/private keys actually belong to the curve required by the KEM identifier.

Do not pick a KEM by name alone without checking the key type. If the key type or curve mismatches, Cipher.init() may throw InvalidKeyException or InvalidAlgorithmParameterException.

## 4. Choosing the HPKE suite's KDF

JDK 26 defines three KDF identifiers:

| HPKEParameterSpec constant | KDF ID | Underlying hash |
|---|---:|---|
| KDF_HKDF_SHA256 | 0x0001 | HKDF-SHA256 |
| KDF_HKDF_SHA384 | 0x0002 | HKDF-SHA384 |
| KDF_HKDF_SHA512 | 0x0003 | HKDF-SHA512 |

The KDF uses the shared secret to derive values for the encryption context. The choice must match a profile supported by both sides and the protocol's security requirements.

Do not pick KDFs independently on the two ends. Sender and recipient must use the same KEM ID, KDF ID, and AEAD ID. HPKE does not negotiate a common suite automatically when initializing the Cipher.

A common profile in RFC 9180 examples is:

- DHKEM(X25519, HKDF-SHA256).
- HPKE KDF HKDF-SHA256.
- AEAD AES-128-GCM.

This profile is used in official RFC test vectors, making it convenient for compatibility testing. In deployment, you must still adhere to the cryptographic policy and profile agreed upon by the system's protocol.

## 5. Choosing AEAD

AEAD encrypts plaintext and authenticates ciphertext along with additional data. JDK 26 defines:

| HPKEParameterSpec constant | AEAD ID | Role |
|---|---:|---|
| AEAD_AES_128_GCM | 0x0001 | AES-128-GCM |
| AEAD_AES_256_GCM | 0x0002 | AES-256-GCM |
| AEAD_CHACHA20_POLY1305 | 0x0003 | ChaCha20-Poly1305 |
| EXPORT_ONLY | 0xFFFF | For HPKE exporter flows only, not regular payload encryption AEAD |

Choose AES-GCM or ChaCha20-Poly1305 based on compatibility requirements, cryptographic policy, and measured performance on the deployment platform. No single choice is fastest on every CPU.

EXPORT_ONLY is a special RFC 9180 identifier for applications that only use the Export interface to derive secrets. Do not choose it for normal message encryption/decryption flows with Cipher.doFinal().

## 6. Process for selecting a ciphersuite

An HPKE suite is a triple:

~~~text
(KEM ID, KDF ID, AEAD ID)
       |       |       |
       v       v       v
   Shared   Key      Payload
   secret   schedule encryption
~~~

You can choose in this order:

1. **Identify the recipient's key type.** Is the public key X25519, X448, or which EC curve? Select the corresponding KEM.
2. **Determine the KDF profile.** Select HKDF-SHA256, SHA384, or SHA512 according to the protocol and security requirements.
3. **Select AEAD.** Choose AES-GCM or ChaCha20-Poly1305 per policy and implementation capabilities.
4. **Determine the mode.** Do you only need to encrypt to the recipient, require a PSK, need key-based sender authentication, or combine both?
5. **Verify the Provider.** Confirm the HPKE Cipher and parameter combination are supported in the actual JDK/runtime.
6. **Freeze the protocol profile.** Both sides must use the same identifiers and identical rules for exchanging encapsulation, info, PSK, or auth keys.

Do not let each request arbitrarily select an ad-hoc suite. Define approved profiles, version those profiles, and establish a controlled migration path for upgrades.

## 7. The four HPKE modes

of() creates mode_base. Additional configuration methods determine the mode to use:

| RFC 9180 Mode | Configuration | What is authenticated |
|---|---|---|
| mode_base (0x00) | Do not call withPsk() or withAuthKey() | Does not authenticate sender identity |
| mode_psk (0x01) | withPsk(psk, psk_id) on both sides | Sender proves possession of a shared PSK |
| mode_auth (0x02) | withAuthKey(key) on both sides | Sender proves possession of an authentication private key |
| mode_auth_psk (0x03) | Both withPsk() and withAuthKey() on both sides | Provides both PSK and asymmetric authentication |

### Base mode

Base mode fits when the goal is encrypting data for the recipient's public key. Anyone holding the recipient's public key can produce valid ciphertext. AEAD protects message integrity, but does not prove who the sender is.

If the application needs sender authentication, base mode is insufficient. Use auth/PSK mode or add a separate protocol-level authentication mechanism.

### PSK mode

PSK mode uses a pre-shared secret. Both sender and recipient must configure the same PSK and PSK identifier:

~~~java
HPKEParameterSpec parameters = HPKEParameterSpec.of(kemId, kdfId, aeadId)
    .withPsk(preSharedKey, pskId);
~~~

PSK and psk_id must either both be present or both be absent. Never use a low-entropy user password as a PSK. RFC 9180 requires a PSK to have at least 32 bytes of entropy; the JDK API also rejects PSKs shorter than 32 bytes. The API only checks length and cannot measure actual key entropy.

### Auth mode

Auth mode authenticates the sender using an asymmetric key. The sender provides its own private key; the recipient provides the sender's corresponding public key:

~~~java
// Sender: sender's private key
HPKEParameterSpec senderParameters =
    HPKEParameterSpec.of(kemId, kdfId, aeadId)
        .withAuthKey(senderKeyPair.getPrivate());

// Recipient: sender's public key
HPKEParameterSpec recipientParameters =
    HPKEParameterSpec.of(kemId, kdfId, aeadId)
        .withAuthKey(senderKeyPair.getPublic())
        .withEncapsulation(encapsulation);
~~~

The sender's public key must be bound to a trusted identity per application policy. Merely receiving a public key in the same message is not enough to authenticate identity.

### AuthPSK mode

AuthPSK combines asymmetric authentication and PSK. Both sides must configure the proper authentication key pair and identical PSK/PSK ID. Use this only when the protocol genuinely requires both authentication factors and specifies how keys are managed.

Some KEMs might not support AuthEncap/AuthDecap. In that case, only base and PSK modes are supported. The DHKEMs defined in RFC 9180 support Auth; for other KEMs, check the implementation documentation.

## 8. Meaning of info and AAD

HPKE has two places for supplying additional data, serving two different scopes.

### info – contextual data when creating an encryption context

Use withInfo(byte[]) to feed contextual data into the key schedule:

~~~java
byte[] info = "com.example.orders/v1".getBytes(StandardCharsets.UTF_8);

HPKEParameterSpec parameters = HPKEParameterSpec.of(kemId, kdfId, aeadId)
    .withInfo(info);
~~~

Both sides must provide the exact same byte sequence. info can bind the context to a protocol name, version, data type, or application context. It is not a secret key and not per-message AAD data.

RFC 9180 recommends limiting info to at most 64 bytes for better interoperability. The Java API copies the input array; info() also returns a copy. withInfo(null) throws NullPointerException and empty info is rejected with IllegalArgumentException. If info is not needed, keep the default configuration from of().

### AAD – per-message additional authenticated data

AAD is passed via Cipher.updateAAD() after init and before processing message data:

~~~java
cipher.updateAAD(aad);
byte[] ciphertext = cipher.doFinal(plaintext);
~~~

AAD is not encrypted, but is authenticated. The recipient must supply the exact same AAD when decrypting. AAD fits metadata that must be protected from tampering without needing confidentiality, such as content type, message version, or record identifier.

Do not confuse info and AAD: info is tied to the encryption context; AAD can change for each message within the same context.

## 9. How is the encapsulation message transmitted?

In the KEM step, the sender produces a shared secret and a key encapsulation message, commonly called enc.

After initializing the Cipher on the sender side, retrieve enc with:

~~~java
byte[] encapsulation = senderCipher.getIV();
~~~

In HPKE, getIV() here returns the KEM's key encapsulation message. It is not an AEAD nonce that the application has to generate or manage itself.

The recipient must put enc into HPKEParameterSpec using withEncapsulation(byte[]):

~~~java
HPKEParameterSpec recipientParameters = HPKEParameterSpec.of(
    kemId, kdfId, aeadId
).withInfo(info)
 .withEncapsulation(encapsulation);
~~~

Encapsulation is public data that must be transferred to the recipient along with the ciphertext. Do not mistake it for a private key or shared secret. The API copies the input encapsulation array and returns a copy when calling encapsulation().

The sender must not supply withEncapsulation(). If the sender includes an encapsulation in its configuration, Cipher.init() may throw InvalidAlgorithmParameterException. Conversely, the recipient must provide the encapsulation to recover the shared secret.

## 10. Complete example: X25519 + HKDF-SHA256 + AES-128-GCM

The example below uses base mode to encrypt a message for a recipient. The sender uses the recipient's public key; the recipient uses the corresponding private key. AAD is passed identically on both sides.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public final class HpkeExample {
    private static final int KEM =
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
    private static final int KDF =
        HPKEParameterSpec.KDF_HKDF_SHA256;
    private static final int AEAD =
        HPKEParameterSpec.AEAD_AES_128_GCM;

    public static void main(String[] args) throws Exception {
        // Recipient creates and holds the key pair.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info =
            "com.example.orders/v1".getBytes(StandardCharsets.UTF_8);
        byte[] aad =
            "type=invoice;version=1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext =
            "Invoice #2026-001".getBytes(StandardCharsets.UTF_8);

        // Sender: encrypts using the recipient's public key.
        HPKEParameterSpec senderParameters =
            HPKEParameterSpec.of(KEM, KDF, AEAD).withInfo(info);

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(
            Cipher.ENCRYPT_MODE,
            recipientKeys.getPublic(),
            senderParameters
        );

        // This is the KEM encapsulation message to send to the recipient.
        byte[] encapsulation = sender.getIV();

        sender.updateAAD(aad);
        byte[] ciphertext = sender.doFinal(plaintext);

        // Recipient: uses its private key and the same parameters.
        HPKEParameterSpec recipientParameters =
            HPKEParameterSpec.of(KEM, KDF, AEAD)
                .withInfo(info)
                .withEncapsulation(encapsulation);

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(
            Cipher.DECRYPT_MODE,
            recipientKeys.getPrivate(),
            recipientParameters
        );

        recipient.updateAAD(aad);
        byte[] recovered = recipient.doFinal(ciphertext);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new AssertionError("HPKE round trip failed");
        }

        System.out.println(new String(recovered, StandardCharsets.UTF_8));
    }
}
~~~

In the example:

- The KEM identifier matches the X25519 key pair.
- KDF and AEAD are the same on both sides.
- info is the same when creating both encryption contexts.
- enc is retrieved from the sender and passed into the recipient.
- AAD is supplied during each encryption/decryption operation.
- The recipient decrypts the ciphertext using its own private key.

This is an in-process exchange example to demonstrate the API. In a real system, the recipient private key must be stored and protected separately; the sender receives only an authenticated public key. Never send private keys or PSKs inside the envelope.

## 11. Packaging exchanged data between both sides

HPKE does not define a wire format. The application must package the required fields so the recipient can reconstruct the right configuration, for example:

~~~text
Envelope
  protocolVersion
  suiteId:
    kemId
    kdfId
    aeadId
  recipientKeyId
  encapsulation
  ciphertext
  applicationMetadata
~~~

Depending on the mode, the protocol also needs to supply psk_id and how the recipient obtains the PSK, or identify the sender public key to verify auth mode. info must be reconstructed identically on both ends; it does not necessarily have to be sent directly if already fixed by the protocol context.

Suite identifiers and versions must be selected by explicit protocol rules. If suite metadata could be altered by an adversary, bind it with authenticated protocol data, such as placing the appropriate metadata into AAD. Never allow one side to silently downgrade the suite to a weaker algorithm without the other side checking.

## 12. One Cipher context can process multiple messages

Once an HPKE Cipher is initialized, sender and recipient can call doFinal() multiple times on the same context. Each doFinal() completes a separate HPKE message and uses a different nonce derived from the internal sequence counter.

Example:

~~~java
byte[] ciphertext1 = sender.doFinal(message1);
byte[] ciphertext2 = sender.doFinal(message2);

byte[] plaintext1 = recipient.doFinal(ciphertext1);
byte[] plaintext2 = recipient.doFinal(ciphertext2);
~~~

Important conditions:

- The count and order of doFinal() calls must match between sender and recipient.
- Each doFinal() on the receiving side corresponds to exactly one complete ciphertext.
- If using updateAAD(), each message's AAD must match on both sides.
- Do not skip, reorder, or merge ciphertexts from multiple messages into one decryption call.
- Do not manually generate or reuse AEAD nonces; HPKE manages sequence and nonces internally.

This differs from using an AES/GCM Cipher directly, where the application must manage IVs and reinitialize the cipher properly for each message. HPKE manages nonces inside the context to avoid nonce reuse per the RFC 9180 specification.

If a message is split into chunks, use update() for parts of the same message and call doFinal() only when finishing that message. The protocol must define message boundaries so both sides stay on the same sequence.

Do not share the same Cipher instance across multiple threads sending messages concurrently. Manage contexts per protocol stream and guarantee consistent operation ordering.

## 13. Errors when choosing a suite or initializing the Cipher

Errors typically appear when key types, modes, or parameters are incompatible:

| Scenario | Possible outcome | Resolution |
|---|---|---|
| Provider lacks HPKE Cipher | NoSuchAlgorithmException | Use a JDK/Provider with HPKE or select a compatible implementation |
| Initializing without providing HPKEParameterSpec | InvalidKeyException | Pass HPKE parameters to init |
| KEM does not match public/private key type | InvalidKeyException or InvalidAlgorithmParameterException | Check curve/key type and KEM ID |
| Unsupported KDF or AEAD identifier | InvalidAlgorithmParameterException | Pick a suite supported by the Provider |
| Sender supplies encapsulation | InvalidAlgorithmParameterException | Provide enc only on the recipient side |
| Recipient missing encapsulation | InvalidAlgorithmParameterException | Pass enc received from sender |
| withAuthKey uses incompatible key | InvalidAlgorithmParameterException on init | Verify key type and that KEM supports auth mode |
| Missing PSK or wrong PSK ID | Initialization or decryption fails | Both sides use the same PSK and psk_id |
| Different AAD or info | Decryption fails or incompatibility | Synchronize context and metadata per protocol |
| Tampered or out-of-order ciphertext | Authentication/decryption error | Reject message and log error safely |

of() only builds the configuration and validates the identifier numeric range. Whether a Provider accepts a specific combination is typically determined only at Cipher.init().

Never catch a decryption error and return an empty plaintext or unauthenticated data. If the AEAD tag is invalid, treat the message as untrusted and never process the plaintext.

## 14. Provider support and compatibility

Oracle JDK 26 Release Notes confirm support for the KEM, KDF, and AEAD identifiers defined in RFC 9180. Oracle JDK 26 provides the HPKE Cipher via SunJCE; DHKEM supports EC on secp256r1, secp384r1, secp521r1 and XDH Curve25519/Curve448.

Nevertheless, the HPKEParameterSpec Javadoc warns that an HPKE Cipher implementation may support all, some, or none of the identifiers defined in the class; Providers may also support proprietary identifiers. Therefore, code targeting multiple JDK vendors or Providers must be tested on the actual deployment runtime.

For general-purpose applications, let JCA locate a suitable Provider:

~~~java
Cipher cipher = Cipher.getInstance("HPKE");
System.out.println(cipher.getProvider().getName());
~~~

Specify a concrete Provider only when there is an explicit operational or certification requirement. Calling Cipher.getInstance("HPKE", "SunJCE") binds the application to a specific Provider and may reduce portability to other implementations.

Actual support can be verified by generating key pairs, initializing the Cipher with the intended suite, and running test vectors or a two-party round-trip. Do not check only that Cipher.getInstance("HPKE") succeeds; a Provider may offer HPKE yet reject certain KEMs/key types/modes.

## 15. Security limitations to understand

HPKE provides message encryption and authentication according to the chosen mode, but does not replace the entire security protocol.

### Base mode does not authenticate the sender

Anyone holding the recipient's public key can craft a ciphertext in base mode. If proving who the sender is matters, choose an appropriate auth/PSK mode or add protocol-layer signatures and authentication.

### Auth mode requires authenticating the sender's public key

withAuthKey() on the recipient takes the sender's public key. The application must verify this public key belongs to the right identity through PKI, pinning, or the protocol's trust mechanism. HPKE does not verify certificates or sender identity by itself.

### PSK must have high entropy

Never use short passwords or guessable secrets as PSKs. HKDF is not a password hashing function and is not designed to resist dictionary attacks against low-entropy secrets. Obtain PSKs from a secure secret management system or a properly specified key derivation process.

### Private key management and recipient key rotation

If the recipient's private key is compromised, previously stored ciphertexts can be decrypted if an attacker captured both the encapsulation and ciphertext. HPKE with a static recipient key does not inherently offer forward secrecy against future private key compromise. Manage key lifecycles, key rotation, and data retention policies per security requirements.

### Replay protection and version management

The internal sequence counter within a context helps keep per-context nonces unique; it does not replace application-layer replay protection across sessions or re-sent envelopes. Applications need message IDs, timestamps, counters, or appropriate replay state if business rules require it.

### Do not build an under-constrained protocol format

HPKE does not negotiate suites, manage certificates, define envelopes, or authenticate arbitrary metadata. The protocol must clearly specify version, recipient key ID, suite, mode, info, PSK ID, and how metadata is authenticated. Use AAD to bind fields requiring integrity protection.

## 16. Compatibility and safety testing

A test suite should cover:

- Sender and recipient using the same suite, mode, and info.
- Varying each KEM/KDF/AEAD allowed by the profile.
- Mismatching KEM ID with key type.
- Missing or wrong encapsulation.
- Wrong PSK or psk_id.
- Wrong sender authentication key.
- Tampered or mismatched AAD.
- Tampered, truncated, or reordered ciphertext.
- Calling multiple consecutive doFinal() operations and checking sequence synchronization.
- Testing across the Providers/JDKs the system needs to interoperate with.
- Checking envelope data and key IDs when the recipient has multiple active keys.

Use official RFC 9180 test vectors when building an implementation or testing interoperability. Round-trip tests within the same Provider are necessary but insufficient to prove compatibility with another HPKE system.

Do not reimplement KEM, KDF, or AEAD in application code when JCA already supplies HPKE. Use vetted implementations, keep the JDK/Provider updated, and conduct security reviews.

## 17. API status in Java 26 and JDK compatibility

| Component | Status in JDK 26 |
|---|---|
| Cipher algorithm "HPKE" | Stable Java SE API, available since JDK 26 |
| HPKEParameterSpec | Stable Java SE API, available since JDK 26 |
| KEM/KDF/AEAD identifiers | Per RFC 9180 and constants in HPKEParameterSpec |
| Provider implementation | Depends on JDK vendor/Provider; Oracle JDK 26 supplies via SunJCE |
| Preview/incubator flag | Not required |

The APIs live in module java.base, packages javax.crypto and javax.crypto.spec. Neither --enable-preview nor --add-modules is required.

If compiled directly with JDK 26 referencing HPKEParameterSpec, runtimes older than Java 26 lack this class/method and cannot run the binary as if the API existed. If older runtimes must be supported, use a vetted adapter or alternative implementation and an agreed protocol.

JDK 26 Release Notes record HPKE as a new security feature tracked under JDK-8325448. It is not a preview feature. However, Java API stability does not guarantee every Provider or partner system supports the exact same set of algorithms; compatibility must be verified on both ends.

## 18. Checklist for selecting HPKEParameterSpec

- [ ] Recipient key type and curve are identified.
- [ ] KEM ID matches the public/private key.
- [ ] KDF and AEAD belong to a profile agreed upon by both sides.
- [ ] Mode is chosen according to sender authentication requirements.
- [ ] withInfo() is used only when both sides share identical context bytes.
- [ ] PSK and psk_id are always configured together.
- [ ] PSK has at least 32 bytes of entropy; never use a password directly.
- [ ] Auth mode uses sender private key on the sending side and sender public key on the receiving side.
- [ ] Encapsulation is obtained via senderCipher.getIV() and passed to recipient via withEncapsulation().
- [ ] Identical AAD is passed for each message.
- [ ] Message boundaries and doFinal() order are synchronized between both sides.
- [ ] Ciphertext, encapsulation, suite ID, and key ID are packaged per a versioned protocol.
- [ ] Target Provider and JDK have been tested with test vectors and integration tests.
- [ ] Processes exist for private key management, key rotation, replay protection, and identity authentication.

## Conclusion

HPKEParameterSpec is the immutable configuration class for the HPKE Cipher in Java 26. of(kem_id, kdf_id, aead_id) selects the KEM, KDF, and AEAD suite in base mode; withInfo(), withPsk(), withAuthKey(), and withEncapsulation() supply context, authentication, and KEM data according to each side's role. The KEM must match the recipient's key type, while KDF and AEAD must be agreed upon by both sides. The sender retrieves the encapsulation via Cipher.getIV(); the recipient passes it with withEncapsulation(). An HPKE Cipher can handle multiple messages using internal sequence numbers, but sender and recipient must call doFinal() the same number of times and in the same order. In Java 26, HPKE is a stable API in java.base requiring no preview flags; suite selection, identity authentication, data framing, key management, and replay protection remain the responsibility of the application protocol.

## References

- [Java SE 26 API – HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 26 API – Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
- [Oracle JDK 26 Release Notes – Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Java Cryptography Architecture Reference Guide – Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [JDK 26 Providers Documentation – SunJCE](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html)
- [RFC 9180 – Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html)
