# Testing Two-Way Exchange, Authentication Failures, and Boundary Data

> **Updated: 27-11-2026.** HPKE is specified in RFC 9180 and has a stable JCA API in Java SE 26 via `Cipher` with algorithm name `HPKE` and `HPKEParameterSpec` (`Since: 26`). This is not a Preview or Incubator API; `--enable-preview` is not needed. This lesson focuses on testing bidirectional exchange, multiple messages within one context, AEAD authentication failures, misconfigurations, and boundary data on JDK 26/27.

## 1. Testing objectives

An example that encrypts and decrypts a short string only proves the basic flow works. Before integrating HPKE into an application protocol, also verify that:

- Both sides can send data to each other in two independent directions.
- Each side uses the right public/private key, KEM encapsulation, and ciphersuite.
- `info`, PSK, PSK ID, and sender authentication keys match between both sides.
- AAD is generated and verified identically.
- Multiple messages within the same HPKE context are processed in exact order.
- Tampered, truncated, reordered, or replayed ciphertexts are all detected.
- Empty, very short, block-boundary, and large payloads are handled properly.
- Initialization, key-type, and unsupported-algorithm errors are distinguished from message authentication failures.
- The protocol does not confuse ciphertext integrity verification with sender identity authentication.

HPKE combines three components:

1. **KEM** produces a shared secret and encapsulation message.
2. **KDF** derives keys, nonces, and exporter secret.
3. **AEAD** encrypts plaintext and authenticates ciphertext along with AAD.

The KEM does not encrypt the entire payload directly. After setup, data is protected by AEAD.

## 2. API scope in Java 26

Java 26 adds the `HPKE` algorithm for `javax.crypto.Cipher` and class `javax.crypto.spec.HPKEParameterSpec`.

~~~java
Cipher cipher = Cipher.getInstance("HPKE");
HPKEParameterSpec parameters = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
);
~~~

The algorithm name must be exactly `HPKE`. Never use a transformation such as `HPKE/GCM/NoPadding`, because HPKE determines KEM, KDF, and AEAD through `HPKEParameterSpec`.

One ciphersuite in the examples consists of:

| Component | Value | Role |
|---|---|---|
| KEM | `DHKEM(X25519, HKDF-SHA256)` | Generates shared secret and encapsulation. |
| KDF | `HKDF-SHA256` | Derives the key schedule. |
| AEAD | `AES-128-GCM` | Encrypts and authenticates each message. |

JDK 26 Release Notes announce support for the KEM, KDF, and AEAD algorithm identifiers defined in RFC 9180. However, the `HPKEParameterSpec` contract allows providers to vary in support; verify the actual deployment provider/runtime. Do not pin a specific provider unless there is an explicit compatibility requirement.

## 3. Setup and one-way exchange flow

In HPKE, the sender encrypts using the recipient's public key. The recipient decrypts using the corresponding private key.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Recipient

    S->>S: Cipher.getInstance("HPKE")
    S->>S: init(ENCRYPT_MODE, recipientPublicKey, spec)
    S->>S: getIV() retrieves encapsulation enc
    S->>R: Send enc + ciphertext + metadata
    R->>R: Create HPKEParameterSpec with same suite/info
    R->>R: withEncapsulation(enc)
    R->>R: init(DECRYPT_MODE, recipientPrivateKey, spec)
    R->>R: doFinal(ciphertext)
    R-->>R: Receive plaintext if tag is valid
~~~

`Cipher.getIV()` has a special meaning in HPKE: the sender uses it to retrieve the KEM encapsulation message. It is not a per-message nonce for the application to manage manually as when using AES/GCM directly.

### 3.1. Single-send example

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeOneWay {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        byte[] info = "orders/v1".getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "order-123:accepted".getBytes(StandardCharsets.UTF_8);

        HPKEParameterSpec senderSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        ).withInfo(info);

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), senderSpec);

        // Encapsulation must be sent to recipient along with ciphertext.
        byte[] enc = sender.getIV();
        byte[] ciphertext = sender.doFinal(plaintext);

        HPKEParameterSpec recipientSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        ).withInfo(info).withEncapsulation(enc);

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(
                Cipher.DECRYPT_MODE,
                recipientKeys.getPrivate(),
                recipientSpec
        );

        byte[] recovered = recipient.doFinal(ciphertext);
        if (!Arrays.equals(plaintext, recovered)) {
            throw new AssertionError("HPKE round-trip failed");
        }

        System.out.println(new String(recovered, StandardCharsets.UTF_8));
        System.out.println("enc bytes = " + enc.length);
        System.out.println("ciphertext bytes = " + ciphertext.length);
    }
}
~~~

With the X25519 KEM in this example, the encapsulation is 32 bytes long. With AES-128-GCM, a message's ciphertext adds a 16-byte tag relative to plaintext. The encapsulation is transmitted separately; it is not included in the output of `doFinal()`.

### 3.2. Conditions both sides must match

| Parameter | Sender | Recipient | If mismatched |
|---|---|---|---|
| KEM/KDF/AEAD IDs | Same ciphersuite | Same ciphersuite | May fail at `init`, or fail to decrypt. |
| Recipient key pair | Public key | Corresponding private key | AEAD verification fails on decryption. |
| Encapsulation | Obtained via `getIV()` | Passed to `withEncapsulation()` | Recipient cannot reconstruct the same shared secret. |
| `info` | Protocol value | Exact same bytes | Different key schedule, invalid tag. |
| PSK and `psk_id` | Same PSK/ID | Same PSK/ID | Different key schedule, invalid tag. |
| Auth key | Sender private key | Sender public key | Cannot authenticate sender or setup rejected. |
| AAD | Bytes sent with message | Exact bytes per message | Invalid tag. |

Never convert text strings arbitrarily on one side and use a different byte encoding on the other. HPKE matches bytes, not string semantics.

## 4. Testing two-way exchange

HPKE per RFC 9180 is **unidirectional per context**: a sender context only encrypts, and a recipient context only decrypts. Do not switch a `Cipher` from `ENCRYPT_MODE` to `DECRYPT_MODE` to build a bidirectional channel.

For Alice and Bob to communicate in both directions, create two independent setups:

- Alice → Bob: Alice uses Bob's public key; Bob uses Bob's private key.
- Bob → Alice: Bob uses Alice's public key; Alice uses Alice's private key.

Each direction has its own encapsulation, sender cipher, recipient cipher, and sequence counter.

~~~mermaid
flowchart TD
    A["Alice key pair"] 
    B["Bob key pair"]
    A --> C["Context Alice → Bob"]
    B --> C
    C --> D["Alice encrypts with Bob public key"]
    D --> E["Bob decrypts with Bob private key"]
    B --> F["Context Bob → Alice"]
    A --> F
    F --> G["Bob encrypts with Alice public key"]
    G --> H["Alice decrypts with Alice private key"]
~~~

Example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeTwoWay {
    private static final int KEM =
            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
    private static final int KDF = HPKEParameterSpec.KDF_HKDF_SHA256;
    private static final int AEAD = HPKEParameterSpec.AEAD_AES_128_GCM;

    private static HPKEParameterSpec spec(byte[] info) {
        HPKEParameterSpec result = HPKEParameterSpec.of(KEM, KDF, AEAD);
        return info.length == 0 ? result : result.withInfo(info);
    }

    private static byte[] send(
            java.security.PublicKey recipientPublicKey,
            java.security.PrivateKey recipientPrivateKey,
            byte[] info,
            byte[] plaintext) throws Exception {

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(Cipher.ENCRYPT_MODE, recipientPublicKey, spec(info));
        byte[] enc = sender.getIV();

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(
                Cipher.DECRYPT_MODE,
                recipientPrivateKey,
                spec(info).withEncapsulation(enc)
        );

        byte[] ciphertext = sender.doFinal(plaintext);
        return recipient.doFinal(ciphertext);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair alice = generator.generateKeyPair();
        KeyPair bob = generator.generateKeyPair();

        byte[] aliceToBobInfo =
                "chat/v1/alice-to-bob".getBytes(StandardCharsets.UTF_8);
        byte[] bobToAliceInfo =
                "chat/v1/bob-to-alice".getBytes(StandardCharsets.UTF_8);

        byte[] fromAlice = "Hello Bob".getBytes(StandardCharsets.UTF_8);
        byte[] fromBob = "Hello Alice".getBytes(StandardCharsets.UTF_8);

        byte[] bobReceived = send(
                bob.getPublic(), bob.getPrivate(), aliceToBobInfo, fromAlice);
        byte[] aliceReceived = send(
                alice.getPublic(), alice.getPrivate(), bobToAliceInfo, fromBob);

        if (!Arrays.equals(fromAlice, bobReceived)
                || !Arrays.equals(fromBob, aliceReceived)) {
            throw new AssertionError("Bidirectional exchange failed");
        }
    }
}
~~~

This snippet creates a fresh setup for each direction and demonstrates independent round-trips inside one JVM test harness. In real deployments, each endpoint holds only its own private key and retains each direction's sender/recipient ciphers for the lifetime of the context to send multiple messages without repeating KEM setup.

**Note:** the example uses `mode_base`. Anyone holding the recipient's public key can produce a valid ciphertext addressed to the recipient. The AEAD tag authenticates ciphertext and AAD, but does not prove the sender's identity.

## 5. AAD, info, and sender authentication

These three concepts address three distinct goals:

| Component | When applied | Encrypted? | Purpose |
|---|---|---|---|
| `info` | When setting up the HPKE context | Not a payload | Separates key schedules by application, protocol, version, or direction. |
| AAD | Before each `doFinal()` | No | Authenticates per-message metadata without encrypting that metadata. |
| Auth key / PSK | When setting up the context | No secret sent in packet | Proves the sender possesses the corresponding key or PSK. |

Example AAD fields:

- Protocol version.
- Message type.
- Conversation ID.
- Sequence number.
- Recipient key ID.
- Content type.

Sender and recipient must construct the exact same AAD bytes. AAD is not secret; never put data requiring encryption into AAD.

### 5.1. Four HPKE modes

| Mode | Purpose | Sender needs | Recipient needs |
|---|---|---|---|
| Base | Encrypts to recipient; does not authenticate sender identity. | Recipient public key. | Recipient private key. |
| PSK | Authenticates possession of pre-shared key. | PSK and `psk_id`. | Same PSK and `psk_id`. |
| Auth | Authenticates possession of sender asymmetric private key. | Sender private key. | Sender public key. |
| AuthPSK | Combines sender asymmetric key and PSK. | Sender private key, PSK, `psk_id`. | Sender public key, same PSK, `psk_id`. |

With Auth mode, the sender passes its own private key to `withAuthKey()`, and the recipient passes the sender's public key. If both directions require identity authentication, each direction must configure the sender key according to role.

Some KEMs do not support Auth/AuthPSK. If a mode is unsupported by the KEM/provider, `Cipher.init()` may throw `InvalidAlgorithmParameterException`. Read the Javadoc and test the provider on the target runtime; do not assume all KEM/mode combinations work.

### 5.2. A PSK is not a password

RFC 9180 requires a PSK to have at least 32 bytes of entropy. `psk` and `psk_id` must appear together. The Java API rejects PSKs shorter than 32 bytes and empty PSK IDs. The RFC recommends limiting PSK and PSK ID to at most 64 bytes for better interoperability.

Never use a user password directly as a PSK. HKDF is not a password hashing function and does not slow down password guessing. If password-based authentication is needed, design a separate password-based key derivation flow per appropriate standards with a salt and cost parameters; never feed a password straight into `withPsk()`.

## 6. Testing multiple messages and the sequence counter

After initialization, sender and recipient can call `doFinal()` multiple times on the same context. Each call encrypts/decrypts exactly one complete HPKE message and uses a distinct nonce based on the internal sequence counter.

Example:

~~~java
Cipher sender = Cipher.getInstance("HPKE");
sender.init(Cipher.ENCRYPT_MODE, recipientPublicKey, senderSpec);
byte[] enc = sender.getIV();

Cipher recipient = Cipher.getInstance("HPKE");
recipient.init(
        Cipher.DECRYPT_MODE,
        recipientPrivateKey,
        recipientSpec.withEncapsulation(enc)
);

for (int i = 0; i < messages.length; i++) {
    byte[] aad = headerFor(i);
    sender.updateAAD(aad);
    byte[] ciphertext = sender.doFinal(messages[i]);

    recipient.updateAAD(aad);
    byte[] plaintext = recipient.doFinal(ciphertext);

    if (!Arrays.equals(messages[i], plaintext)) {
        throw new AssertionError("Message " + i + " did not match");
    }
}
~~~

Mandatory rules:

- The number of `doFinal()` calls on sender and recipient must match.
- Each recipient `doFinal()` must receive exactly one complete ciphertext.
- Messages must be decrypted in the exact order they were encrypted.
- Never drop a message mid-stream.
- Per-message AAD must match.
- Never call `init()` again on an active context to "reset" the sequence mid-way.

If concurrent transmission is needed, you need framing and an ordering mechanism so the recipient processes in sequence. A `Cipher` is a stateful object; never share one HPKE context across multiple writing threads without serialization.

### 6.1. Sequence numbers belong in protocol framing

Example packet layout:

| Field | Role |
|---|---|
| Protocol version | Selects framing version. |
| Ciphersuite ID | Selects agreed KEM/KDF/AEAD. |
| Recipient key ID | Selects the right private key to decrypt. |
| Encapsulation (`enc`) | Establishes the shared secret for the context. |
| Message sequence | Detects dropped, duplicated, or out-of-order packets. |
| Message type / content type | Interprets the payload. |
| Ciphertext | Encrypted data with AEAD tag. |

The packet's sequence number should be authenticated with AAD. If the application does not authenticate sequence metadata, an attacker could swap or alter framing before ordering logic runs.

HPKE's sequence counter detects replayed or out-of-order ciphertexts within the same context. However, HPKE does not define application-level replay policies across sessions, reconnects, or business transactions; the application still needs session IDs, message IDs, and delivery policies.

### 6.2. Packet loss, duplication, and reordering

Suppose the sender produces `ct0`, `ct1`, `ct2`:

- If the recipient receives `ct0`, then `ct1`, then `ct2`, the sequence stays synchronized.
- If `ct1` arrives before `ct0`, the recipient expects sequence 0's nonce, so decrypting `ct1` fails.
- If `ct0` is decrypted and then re-sent, the recipient is at sequence 1, so the old ciphertext is invalid.
- If `ct0` is lost, the recipient cannot skip ahead to decrypt `ct1` with the same context.

RFC 9180 requires applications to detect message loss and preserve order. When a context cannot safely recover synchronization, establish a new context per protocol instead of guessing nonces or sequences.

## 7. Testing boundary data

Using AES-128-GCM in these examples, the tag is 16 bytes long. With X25519, the encapsulation is 32 bytes long. Both lengths belong to this specific ciphersuite; do not apply them to all KEMs/AEADs.

### 7.1. Plaintext lengths

You should test at least these lengths:

| Plaintext length | What to verify |
|---:|---|
| 0 bytes | Ciphertext must still include the authentication tag. |
| 1 byte | Smallest non-empty payload. |
| 15 bytes | Just below one AES block. |
| 16 bytes | Exactly one AES block. |
| 17 bytes | Crosses a block boundary. |
| 31/32/33 bytes | Next block boundary. |
| 255/256/257 bytes | Common buffer-size boundaries. |
| 4 KiB / 64 KiB | Payloads larger than small buffers. |
| 1 MiB or larger | Checks throughput, memory, and practical limits. |

With AES-GCM in the selected ciphersuite, ciphertext is 16 bytes longer than plaintext because the tag is appended at the end. HPKE adds no AES block padding.

### 7.2. AAD lengths

Test empty AAD, 1 byte, 16 bytes, 64 bytes, 65 bytes, and larger metadata. AAD may be empty; when empty, skip `updateAAD()` or pass an empty array as supported by the provider.

AAD does not increase ciphertext length. Changing one byte of AAD must cause tag verification to fail on decryption.

### 7.3. info lengths

`HPKEParameterSpec.of(...)` builds a base-mode spec with empty `info`. This is the proper way when no context string is needed:

~~~java
HPKEParameterSpec spec = HPKEParameterSpec.of(kem, kdf, aead);
~~~

Never call `withInfo(new byte[0])`: the Java API throws `IllegalArgumentException` if `info` is empty. When using `info`, supply the same byte array on both sides. The RFC recommends keeping `info` at most 64 bytes for better interoperability.

### 7.4. PSK and PSK ID lengths

- PSKs must have at least 32 bytes of entropy.
- PSK ID must not be empty.
- The RFC recommends PSK and PSK ID be at most 64 bytes.
- Never use an all-zero byte array or a short password string as a PSK.
- PSK and PSK ID must be managed as controlled secrets/configuration, never logged.

### 7.5. Encapsulation and ciphertext

With X25519:

- A valid encapsulation is 32 bytes long.
- `withEncapsulation(null)` throws `NullPointerException`.
- Malformed or incompatible encapsulations may be rejected during `Cipher.init()` or during decryption, depending on the specific error.
- AES-GCM ciphertext must contain at least the 16-byte tag, even when plaintext is empty.
- Ciphertext with a truncated tag must be rejected.

Never slice, concatenate, or reinterpret `enc` as a regular AES-GCM IV.

## 8. Initialization error test matrix

Configuration errors caught before processing plaintext/ciphertext generally differ from AEAD authentication failures.

| Case | When detected | Expected result |
|---|---|---|
| Omitting `HPKEParameterSpec` | `Cipher.init()` | `InvalidKeyException` per HPKE Javadoc. |
| Key type unsupported by implementation | `Cipher.init()` | `InvalidKeyException`. |
| Unsupported KEM/KDF/AEAD ID or mismatched key type | `Cipher.init()` | `InvalidAlgorithmParameterException`. |
| Sender configured with `withEncapsulation()` | `Cipher.init()` | `InvalidAlgorithmParameterException`. |
| Recipient missing encapsulation | `Cipher.init()` | `InvalidAlgorithmParameterException`. |
| `withInfo(null)` | Creating spec | `NullPointerException`. |
| `withInfo(empty)` | Creating spec | `IllegalArgumentException`; use `of()` to keep empty default info. |
| PSK shorter than 32 bytes | `withPsk()` | `IllegalArgumentException`. |
| Empty PSK ID | `withPsk()` | `IllegalArgumentException`. |
| `withEncapsulation(null)` | Creating spec | `NullPointerException`. |
| `withAuthKey(null)` | Creating spec | `NullPointerException`. |
| Auth mode unsupported by KEM | `Cipher.init()` | `InvalidAlgorithmParameterException`. |

Never catch all exceptions and treat them all as "authentication failed". Separate setup errors, framing errors, and tag errors for accurate diagnostics.

## 9. Testing authentication and integrity failures

Once a context is successfully initialized, changes that cause both sides to derive different keys/nonces or yield different AEAD inputs will cause `doFinal()` to fail.

Cases to test:

| Scenario | How to induce error | Result |
|---|---|---|
| Wrong recipient private key | Sender encrypts for public key A; recipient uses private key B. | Invalid tag. |
| Wrong `info` | Sender and recipient use different context strings. | Invalid tag. |
| Wrong AAD | Recipient alters message type or sequence in AAD. | Invalid tag. |
| Tampered ciphertext | Flip one bit in the ciphertext body. | Invalid tag. |
| Tampered tag | Flip one bit in the last byte. | Invalid tag. |
| Truncated ciphertext | Drop one or more tag bytes. | Decryption fails. |
| Wrong PSK | Both sides use different secrets. | Invalid tag. |
| Wrong PSK ID | Different PSK IDs. | Different key schedule, invalid tag. |
| Wrong sender auth public key | Sender uses private key A; recipient verifies with public key B. | Authenticated setup/decryption fails. |
| Wrong `enc` | Modify encapsulation before recipient initializes. | KEM/AEAD setup or decryption fails. |
| Wrong order | Feed sequence-1 ciphertext before sequence 0. | Invalid tag. |
| Replayed ciphertext | Resend a ciphertext after sequence has advanced. | Invalid tag. |

For AEAD, Java provides `AEADBadTagException`, a subclass of `BadPaddingException`. This is the right exception for identifying tag mismatches. Framing or malformed encapsulation errors may occur at initialization rather than in `doFinal()`.

### 9.1. Example testing tampered ciphertext

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeTamperTest {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();

        HPKEParameterSpec senderSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        );

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), senderSpec);

        byte[] enc = sender.getIV();
        byte[] ciphertext = sender.doFinal(
                "sensitive payload".getBytes(java.nio.charset.StandardCharsets.UTF_8)
        );

        // Make a copy to tamper with the tag while keeping the original for comparison.
        byte[] tampered = ciphertext.clone();
        tampered[tampered.length - 1] ^= 0x01;

        HPKEParameterSpec recipientSpec = HPKEParameterSpec.of(
                HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                HPKEParameterSpec.KDF_HKDF_SHA256,
                HPKEParameterSpec.AEAD_AES_128_GCM
        ).withEncapsulation(enc);

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(
                Cipher.DECRYPT_MODE,
                recipientKeys.getPrivate(),
                recipientSpec
        );

        try {
            recipient.doFinal(tampered);
            throw new AssertionError("Tampered ciphertext was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Authentication failure detected");
        }

        // Create a fresh context to verify the valid decryption path.
        Cipher freshRecipient = Cipher.getInstance("HPKE");
        freshRecipient.init(
                Cipher.DECRYPT_MODE,
                recipientKeys.getPrivate(),
                HPKEParameterSpec.of(
                        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
                        HPKEParameterSpec.KDF_HKDF_SHA256,
                        HPKEParameterSpec.AEAD_AES_128_GCM
                ).withEncapsulation(enc)
        );

        byte[] recovered = freshRecipient.doFinal(ciphertext);
        if (recovered.length == 0) {
            throw new AssertionError("Unexpected empty plaintext");
        }
    }
}
~~~

In real applications, never return stack traces or details distinguishing wrong keys, wrong AAD, and wrong tags to untrusted callers. Return a uniform protocol error and log safely on the server side to avoid creating an oracle that helps attackers probe decryption state.

## 10. Testing multiple messages with boundary data

The snippet below tests multiple sizes on the same sender/recipient context. It uses sequence numbers in AAD to bind application metadata to each message.

~~~java
import java.nio.ByteBuffer;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import javax.crypto.Cipher;
import javax.crypto.spec.HPKEParameterSpec;

public class HpkeBoundaryTest {
    private static final int KEM =
            HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
    private static final int KDF = HPKEParameterSpec.KDF_HKDF_SHA256;
    private static final int AEAD = HPKEParameterSpec.AEAD_AES_128_GCM;

    private static HPKEParameterSpec spec(byte[] info) {
        HPKEParameterSpec result = HPKEParameterSpec.of(KEM, KDF, AEAD);
        return info.length == 0 ? result : result.withInfo(info);
    }

    private static byte[] aad(int sequence, int length) {
        return ByteBuffer.allocate(8)
                .putInt(sequence)
                .putInt(length)
                .array();
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("X25519");
        KeyPair recipientKeys = generator.generateKeyPair();
        SecureRandom random = new SecureRandom();

        byte[] info = "files/v1/upload".getBytes(StandardCharsets.UTF_8);

        Cipher sender = Cipher.getInstance("HPKE");
        sender.init(Cipher.ENCRYPT_MODE, recipientKeys.getPublic(), spec(info));
        byte[] enc = sender.getIV();

        if (enc.length != 32) {
            throw new AssertionError("Unexpected X25519 encapsulation length");
        }

        Cipher recipient = Cipher.getInstance("HPKE");
        recipient.init(
                Cipher.DECRYPT_MODE,
                recipientKeys.getPrivate(),
                spec(info).withEncapsulation(enc)
        );

        int[] lengths = {0, 1, 15, 16, 17, 31, 32, 33, 255, 256, 257, 4096, 65536, 1 << 20};

        for (int sequence = 0; sequence < lengths.length; sequence++) {
            int length = lengths[sequence];
            byte[] plaintext = new byte[length];
            random.nextBytes(plaintext);

            byte[] aad = aad(sequence, length);

            sender.updateAAD(aad);
            byte[] ciphertext = sender.doFinal(plaintext);

            // AES-GCM in this ciphersuite adds a 16-byte authentication tag.
            if (ciphertext.length != plaintext.length + 16) {
                throw new AssertionError("Unexpected ciphertext length");
            }

            recipient.updateAAD(aad);
            byte[] recovered = recipient.doFinal(ciphertext);

            if (!Arrays.equals(plaintext, recovered)) {
                throw new AssertionError("Mismatch at sequence " + sequence);
            }
        }

        System.out.println("All boundary messages passed");
    }
}
~~~

This is an in-memory test with payloads up to 1 MiB. When testing larger data, you can feed multiple chunks via `Cipher.update()` and call `doFinal()` once to finish the message. The receiving side must still supply one complete ciphertext per `doFinal()` call.

## 11. Testing PSK and Auth modes

### 11.1. PSK mode

PSK mode requires the same PSK and same PSK ID on both sides. Generate PSKs from a cryptographic random source; never use a password directly:

~~~java
import java.security.SecureRandom;
import javax.crypto.spec.SecretKeySpec;

byte[] pskBytes = new byte[32];
new SecureRandom().nextBytes(pskBytes);

int kem = HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256;
int kdf = HPKEParameterSpec.KDF_HKDF_SHA256;
int aead = HPKEParameterSpec.AEAD_AES_128_GCM;
var psk = new SecretKeySpec(pskBytes, "RAW");
byte[] pskId = "service-key-2026".getBytes(java.nio.charset.StandardCharsets.UTF_8);
byte[] info = "service/v1".getBytes(java.nio.charset.StandardCharsets.UTF_8);

HPKEParameterSpec senderPskSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withPsk(psk, pskId);

Cipher senderCipher = Cipher.getInstance("HPKE");
senderCipher.init(Cipher.ENCRYPT_MODE, recipientPublicKey, senderPskSpec);
byte[] enc = senderCipher.getIV();

HPKEParameterSpec recipientPskSpec = HPKEParameterSpec.of(kem, kdf, aead)
        .withInfo(info)
        .withPsk(psk, pskId)
        .withEncapsulation(enc);
~~~

The snippet above demonstrates attaching a PSK to the parameter spec; `kem`, `kdf`, `aead`, `enc`, and `psk` must be values agreed upon by both sides. Confirm the provider supports the chosen KEM/mode before using it in production.

PSK test cases:

- Valid PSK and valid PSK ID: round-trip succeeds.
- Different PSK: decryption fails.
- Different PSK ID: decryption fails.
- PSK shorter than 32 bytes: `withPsk()` throws `IllegalArgumentException`.
- Empty PSK ID: `withPsk()` throws `IllegalArgumentException`.
- Low-entropy PSK: test may run, but the design is insecure; reject in production.

### 11.2. Auth mode

In Auth mode:

- Sender calls `withAuthKey(senderPrivateKey)`.
- Recipient calls `withAuthKey(senderPublicKey)`.
- Recipient still uses its own private key to decrypt.
- Encapsulation must still be transmitted as in Base mode.

If the sender uses private key A while the recipient configures public key B, authenticated setup or AEAD decryption fails. Key-possession verification does not replace verifying that the public key belongs to an authorized identity. Applications need a trusted mechanism mapping sender public keys to identities/permissions.

With DHKEM, RFC 9180 also notes a key-compromise impersonation (KCI) limitation: if the recipient's private key is compromised, the guarantee that the sender possessed the matching private key no longer holds. Therefore, Auth mode does not replace protecting the recipient private key or designing application-layer authentication.

Not all KEMs support Auth/AuthPSK. Check for `InvalidAlgorithmParameterException` on initialization and verify the specific provider before putting that mode into a protocol.

Example setting authentication keys for X25519 Auth mode:

~~~java
HPKEParameterSpec senderAuthSpec = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo(info).withAuthKey(senderKeyPair.getPrivate());

Cipher sender = Cipher.getInstance("HPKE");
sender.init(Cipher.ENCRYPT_MODE, recipientKeyPair.getPublic(), senderAuthSpec);
byte[] enc = sender.getIV();

HPKEParameterSpec recipientAuthSpec = HPKEParameterSpec.of(
        HPKEParameterSpec.KEM_DHKEM_X25519_HKDF_SHA256,
        HPKEParameterSpec.KDF_HKDF_SHA256,
        HPKEParameterSpec.AEAD_AES_128_GCM
).withInfo(info)
 .withEncapsulation(enc)
 .withAuthKey(senderKeyPair.getPublic());

Cipher recipient = Cipher.getInstance("HPKE");
recipient.init(
        Cipher.DECRYPT_MODE,
        recipientKeyPair.getPrivate(),
        recipientAuthSpec
);
~~~

In the example, `senderKeyPair` is the key pair used to authenticate the sender; `recipientKeyPair` is the key pair used to decrypt. Each endpoint must verify the sender's public key per application trust policy.

## 12. Distinguishing error categories

| Error category | Examples | Where to handle |
|---|---|---|
| Configuration/API | Wrong algorithm ID, missing params, wrong key type. | Validate on initialization; report configuration or compatibility error. |
| Framing/transport | Missing enc, packet missing fields, truncated payload. | Protocol parser before calling HPKE. |
| KEM/setup | Invalid encapsulation, wrong recipient key, unsupported mode. | `Cipher.init()` or decapsulation step. |
| AEAD authentication | Wrong AAD, tampered ciphertext/tag, wrong PSK/info/key. | `doFinal()` fails. |
| Sequence/protocol | Dropped, duplicated, or out-of-order messages. | Sequence framing and context management. |
| Resource/limit | Payload too large, out of memory, AEAD/context usage limit exceeded. | Size limits and session lifecycle. |

Never write a single `catch (Exception)` and treat every failure as "wrong password". HPKE does not use passwords by default; each error category has distinct causes and handling.

## 13. Testing interoperability and RFC 9180

A strong test suite has three layers:

1. **Unit tests:** round-trips, boundary data, AAD, tampering, sequences, and misconfigurations.
2. **Provider tests:** run against the real production provider/JDK; check algorithm support and exception behavior.
3. **Interoperability tests:** exchange packets with an independent HPKE implementation and RFC 9180 test vectors.

Never compare ciphertexts byte-for-byte across two normal HPKE runs. The sender generates random ephemeral KEM material, so encapsulation and ciphertext can differ even with identical plaintext, keys, and ciphersuite. The proper test is that the peer decrypts the exact plaintext and verifies AAD.

RFC 9180 supplies test vectors for KEM, KDF, AEAD, key schedules, and multiple sequence numbers. JCA provides a `Cipher.init(..., SecureRandom)` overload to pass a randomness source; you can supply a deterministic source strictly inside a vector test harness if the provider consumes that randomness properly. Never use deterministic randomness in production. If provider randomness cannot be controlled, prioritize interoperability tests and protocol invariants instead of byte-for-byte ciphertext comparison.

### 13.1. Do not confuse HPKE with TLS or digital signatures

HPKE protects payloads according to the chosen public key and ciphersuite. It does not by itself fully provide:

- Certificate chain or PKI trust verification.
- TLS handshakes and negotiation.
- Application-layer replay protection.
- Reliable delivery or retransmission.
- User/tenant authorization.
- Total ordering for distributed messages.

When transport protection and server/client authentication are needed, continue using TLS appropriately. HPKE can add end-to-end encryption to a recipient, yet needs a surrounding protocol to manage identity, framing, sequences, and key rotation.

## 14. Test suite checklist

- [ ] Run on JDK 26+; no Preview flags enabled for HPKE.
- [ ] Use exact algorithm name `HPKE`.
- [ ] Confirm provider supports the chosen KEM/KDF/AEAD.
- [ ] Sender uses recipient public key and `ENCRYPT_MODE`.
- [ ] Recipient uses recipient private key and `DECRYPT_MODE`.
- [ ] Pass `enc` from `sender.getIV()` to `withEncapsulation()`.
- [ ] `info`, PSK, PSK ID, and authentication keys match.
- [ ] Per-message AAD matches byte-for-byte.
- [ ] Test 0-, 1-, 15-, 16-, 17-, 31-, 32-, and 33-byte plaintexts plus large payloads.
- [ ] Test empty, short, and large AAD.
- [ ] Test multiple `doFinal()` calls in order.
- [ ] Test dropped, duplicated, and reordered messages.
- [ ] Test wrong recipient private key.
- [ ] Test wrong `info`, AAD, PSK, PSK ID, and sender auth key.
- [ ] Tamper with ciphertext, tamper with tag, and truncate ciphertext.
- [ ] Test missing, empty, wrong-length, and tampered encapsulation.
- [ ] Verify configuration errors in `init()` are separated from tag errors in `doFinal()`.
- [ ] Verify both directions use separate contexts.
- [ ] Explicitly decide whether Base mode's lack of sender authentication is acceptable.
- [ ] Cap message/byte limits per context and plan for establishing fresh contexts.
- [ ] Never log private keys, PSKs, sensitive plaintexts, or shared secrets.
- [ ] Include interoperability tests with another implementation or RFC test vectors.

## 15. Practice exercises

1. Run the Alice → Bob one-way example and verify identical plaintext.
2. Create two independent contexts to test Alice → Bob and Bob → Alice.
3. Send 100 consecutive messages on the same context; verify sender/recipient stay in sequence.
4. Put sequence number and message type into AAD; test flipping individual bytes.
5. Test payloads of length 0, 1, 15, 16, 17, 255, 256, and 1 MiB.
6. Test empty AAD and AAD with metadata.
7. Test empty `info` by omitting `withInfo()`, then test `withInfo(new byte[0])` and observe `IllegalArgumentException`.
8. Flip the last byte of ciphertext and confirm tag failure.
9. Truncate 1 byte from ciphertext and confirm decryption fails.
10. Use a different private key to decrypt ciphertext created for the original recipient.
11. Change `info`, AAD, PSK, or PSK ID on one side; confirm failure.
12. Test dropped, duplicated, and reordered messages.
13. Test Auth mode if supported by KEM/provider; swap sender public key to confirm failure.
14. Test PSK with fewer than 32 bytes of entropy and empty PSK ID; verify API rejection.
15. Run tests on the exact production JDK/provider and record supported algorithms.
16. Exchange packets with another RFC 9180 implementation; verify `enc`, AAD, and ciphertext.
17. Design packet framing containing version, ciphersuite, recipient key ID, enc, sequence, AAD, and ciphertext.

Sample result table:

| Group | Test case | Expected result | Pass |
|---|---|---|---|
| Round-trip | Normal single message | Plaintext recovered accurately | |
| Two-way | Alice→Bob and Bob→Alice | Both directions succeed with separate contexts | |
| Boundary | Payload 0/1/15/16/17 bytes | Succeeds, ciphertext carries proper tag | |
| Large payload | 1 MiB or larger | Succeeds within environment limits | |
| AAD | Identical AAD | Succeeds | |
| AAD tamper | Different AAD | Tag failure | |
| Ciphertext tamper | Modified ciphertext/tag | Tag failure | |
| Wrong key | Different recipient private key | Decryption failure | |
| Context mismatch | Different `info` or suite | Setup/decryption failure | |
| PSK | Matching PSK/ID | Succeeds if mode is supported | |
| PSK mismatch | Different secret or ID | Decryption failure | |
| Sequence | Multiple messages in order | Succeeds | |
| Replay/order | Duplicated, dropped, or reordered | Detected and rejected | |
| Provider | Production runtime | Matches chosen ciphersuite/mode | |
| Interop | Other implementation | Decrypts same plaintext and AAD | |

## Official references

- [RFC 9180: Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html)
- [Java SE 26 — HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 27 — HPKEParameterSpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html)
- [Java SE 26 — Cipher API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
- [Java Cryptography Architecture Reference Guide — Securely Exchanging Messages with HPKE](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
- [JDK 26 Release Notes — Hybrid Public Key Encryption](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html)
- [Java SE 26 — Oracle JDK Providers](https://docs.oracle.com/en/java/javase/26/security/oracle-providers.html)
