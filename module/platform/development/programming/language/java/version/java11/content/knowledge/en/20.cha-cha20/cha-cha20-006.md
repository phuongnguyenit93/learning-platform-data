# Associated Data and Authentication Tags in ChaCha20-Poly1305 (Java 11+)

**Parent topic: ChaCha20.** When encrypting a message, hiding its contents is not enough: applications must also detect if the ciphertext, nonce, or important metadata was modified in transit. Since Java 11, the JDK supports **ChaCha20-Poly1305**, an *Authenticated Encryption with Associated Data* (**AEAD**) algorithm combining ChaCha20 for encryption and Poly1305 for authentication. The two core concepts of this lesson are **Associated Data (AAD)**—data that is authenticated without being encrypted—and the **authentication tag**—a tag used to detect when data or metadata no longer matches.

**Core idea:** AAD protects the **meaning and context** of a message, while the tag verifies integrity and authenticity under a **symmetric secret key**. Never treat AAD as confidential data, a tag as a digital signature, or raw ChaCha20 as having built-in integrity verification. All APIs presented remain applicable in modern Java. Examples run on **JDK 11+ with a provider supporting ChaCha20-Poly1305**, typically SunJCE in OpenJDK/Oracle JDK.

## 1. Distinguishing Raw ChaCha20 from ChaCha20-Poly1305

| Property | `Cipher.getInstance("ChaCha20")` | `Cipher.getInstance("ChaCha20-Poly1305")` |
| --- | --- | --- |
| Nature | Stream cipher: generates keystream to encrypt/decrypt | AEAD: encrypts **and** authenticates |
| Key | 256 bits = 32 bytes | 256 bits = 32 bytes |
| IETF-style nonce | 96 bits = 12 bytes | 96 bits = 12 bytes |
| Java 11 parameter | `ChaCha20ParameterSpec(nonce, counter)` | `IvParameterSpec(nonce)` |
| Associated Data | **No AAD mechanism** in raw ChaCha20 | Yes, via `Cipher.updateAAD(...)` |
| Authentication tag | **None** | **128-bit = 16-byte** Poly1305 tag |
| If ciphertext is modified | Decrypted plaintext can change silently | Tag verification fails |
| Use for new application data | Only when the protocol has a properly designed separate authenticator | Prefer AEAD when confidentiality + integrity are needed |

ChaCha20-Poly1305 does not mean creating `Mac("Poly1305")` yourself and gluing things together arbitrarily. The standardized AEAD algorithm specifies how to derive a one-time Poly1305 key from ChaCha20, how to compute the tag over AAD/ciphertext, and the exact sizes. In Java, use the **single `"ChaCha20-Poly1305"` transformation** so the provider handles that mechanism properly.

Java 11 added both ChaCha20 and ChaCha20-Poly1305 via **JEP 329**. You do not need legacy experimental ChaCha20 libraries or hand-rolled cryptographic primitives to learn the API.

## 2. What Is AAD and How Is It Protected?

**Additional Authenticated Data (AAD)** consists of **unencrypted** bytes included in the message's authentication calculation.

Suppose a message represents a request:

```text
version = 1
tenant  = "team-blue"
message-id = 42
plaintext = "Approve invoice 819"
```

We can put the version, tenant, and message ID (after **encoding into bytes in a consistent format**) into AAD, and put the business payload into plaintext for encryption.

```text
                       key K + unique nonce N
                               |
plaintext P  ----------------> | ChaCha20 encrypt ----> ciphertext C
                               |
AAD A -------------------------+ Poly1305 authenticate ---> tag T (16 bytes)
ciphertext C ------------------+
                               |
              transmit [nonce N | ciphertext C | tag T]
              along with AAD A or a way to reconstruct exactly A
```

On the receiving side:

1. Obtain the matching **key**, **nonce**, and **ciphertext+tag**.
2. Reconstruct the **exact AAD bytes** used during encryption.
3. Call `Cipher.updateAAD(aad)` **before** `doFinal(ciphertextAndTag)`.
4. If authentication verification fails, **discard the message**; never use unauthenticated plaintext.

AAD may be public; ChaCha20 does not hide it. The tag protects AAD against **undetected modification** by an adversary lacking the key, rather than preventing others from *reading* AAD.

### What Can AAD Include?

- Protocol version and negotiated algorithm/cipher suite.
- Session ID, message sequence number, and direction (client→server or server→client).
- Tenant ID or target recipient, **if** the receiver must cryptographically bind the ciphertext to that tenant.
- Message type, resource identifier, and non-secret metadata affecting how content is interpreted.
- Any fields that must not be altered while the ciphertext remains valid.

**Never put secrets into AAD** expecting protection from eavesdropping. AAD **is not encrypted**; if tokens or personal data must be concealed, place them inside the encrypted plaintext or protect them with an appropriate protocol.

## 3. What Is the Poly1305 Tag?

In IETF-style ChaCha20-Poly1305:

- ChaCha20 key: **32 bytes**.
- Nonce: **12 bytes** (96 bits), must be **unique per encryption under the same key**.
- Authentication tag: **16 bytes** (128 bits).
- `Cipher.doFinal(plaintext)` on encryption returns **ciphertext with tag**, where the tag sits at the **end of the output**.
- `Cipher.doFinal(ciphertextAndTag)` on decryption verifies the tag and returns plaintext if successful.

For an encryption of `n`-byte plaintext `P`:

```text
encrypted = C || T
length(encrypted) = n + 16
```

If the application prepends the 12-byte nonce before this output:

```text
wire = nonce (12) || ciphertext (n) || tag (16)
length(wire) = n + 28
```

The **28-byte** overhead in this example is **12 nonce + 16 tag**, excluding version, key ID, AAD, framing, or other metadata. The JDK does not automatically embed the nonce inside `doFinal` when initialized with `IvParameterSpec`; the caller is responsible for constructing an envelope or protocol to convey the nonce.

A tag is **not** a digital signature and does **not** replace sender identity authentication. Both parties holding the symmetric key can produce valid tags; the tag only proves the content matches the key, nonce, and AAD used. Knowing which peer owns the key requires an authentication/key-distribution layer elsewhere.

## 4. Provisioning Keys and Configuring ChaCha20-Poly1305 in Java 11

Example generating a suitable `SecretKey`:

```java
KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
generator.init(256);
SecretKey key = generator.generateKey();
```

This is an illustrative snippet requiring `javax.crypto.KeyGenerator` and `javax.crypto.SecretKey` imports. **The `KeyGenerator` name is `"ChaCha20"`**, whereas the AEAD `Cipher` transformation is `"ChaCha20-Poly1305"`.

Or, when you already have **exactly 32 secret key bytes** from a KDF/keystore:

```java
SecretKey key = new SecretKeySpec(rawKey, "ChaCha20");
```

This is also an illustrative snippet; ensure `rawKey` comes from a secure key source and has the exact length—never use a user password directly as `rawKey`. When the source is a password, use an appropriate password-based KDF; when the source is a shared secret from key agreement, use a protocol-appropriate KDF.

Generating a fresh nonce for one encryption:

```java
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);
```

**Nonces do not need to be secret** and may be sent alongside ciphertext, but **must never repeat with the same key**. Random 96-bit nonces are simple for demos and moderate volumes. For high message counts, multiple emitters, retries, or long-lived keys, design a unique nonce allocation strategy (e.g., session-scoped counters, per-sender prefix partitioning, and rekeying); never assume randomness cannot collide.

Use **`IvParameterSpec`** for the AEAD transformation:

```java
Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
cipher.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
```

This is an illustrative snippet importing `javax.crypto.Cipher` and `javax.crypto.spec.IvParameterSpec`. **Never pass `ChaCha20ParameterSpec(nonce, counter)` to `ChaCha20-Poly1305`** on the SunJCE provider; that class is for raw `"ChaCha20"`. In AEAD, the counter and Poly1305 key derivation are managed by the algorithm, not manually set via arbitrary counter values.

## 5. Java 11 Example: AAD + Tag and Successful Decryption

This is a standalone program with no Internet access. It generates a fresh key and nonce, protects the plaintext `"hello"` along with AAD carrying context, and decrypts using the **exact three inputs**: key, nonce, and AAD.

### File `ChaChaAadBasics.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaAadBasics {
    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "v1|tenant=blue|seq=7"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "hello"
                .getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("ChaCha20-Poly1305");
        encrypt.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        encrypt.updateAAD(aad);
        byte[] ciphertextAndTag = encrypt.doFinal(plaintext);

        Cipher decrypt = Cipher.getInstance("ChaCha20-Poly1305");
        decrypt.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        decrypt.updateAAD(aad);
        byte[] recovered = decrypt.doFinal(ciphertextAndTag);

        System.out.println("key bytes: " + key.getEncoded().length);
        System.out.println("nonce bytes: " + nonce.length);
        System.out.println("plaintext bytes: " + plaintext.length);
        System.out.println("ciphertext+tag bytes: "
                + ciphertextAndTag.length);
        System.out.println("recovered: "
                + new String(recovered, StandardCharsets.UTF_8));
    }
}
```

Compile and run:

```bash
javac --release 11 -encoding UTF-8 ChaChaAadBasics.java
java ChaChaAadBasics
```

Stdout on the JDK's default ChaCha20 provider:

```text
key bytes: 32
nonce bytes: 12
plaintext bytes: 5
ciphertext+tag bytes: 21
recovered: hello
```

**Why is the encrypted length 21?** 5 plaintext bytes plus 16 trailing tag bytes. The nonce is not included in `ciphertextAndTag`. Because both key and nonce are randomly generated, **ciphertext bytes differ on every run**, even though the stdout lines above stay identical.

**What does this prove?** AEAD works when the decryptor has the right key/nonce/AAD/tag and receives the complete ciphertext. It does **not** prove the sender is a specific user or server; symmetric key provenance must be authenticated by the key-distribution/protocol layer.

## 6. Modifying AAD or Ciphertext Causes Tag Verification to Fail

`Cipher.doFinal(...)` on decryption performs authentication. On mismatch, JDK providers supporting ChaCha20-Poly1305 typically throw `AEADBadTagException` (a subclass of `BadPaddingException`). Never proceed with treating that message as valid, even if intermediate bytes were processed.

All of the following changes must be detected, with negligible forgery probability per the algorithm's security properties:

- **Modified AAD:** altering tenant ID, sequence, version, or any byte used as AAD.
- **Modified ciphertext:** altering a byte of encrypted content.
- **Modified or truncated tag:** tag value no longer matches.
- **Modified nonce:** keystream/tag computation sees different input; tag mismatches.
- **Wrong key:** tag fails verification under another key.

### Standalone Runnable Example: `ChaChaAadTamperDemo.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaAadTamperDemo {
    static byte[] encrypt(SecretKey key, byte[] nonce,
                          byte[] aad, byte[] plaintext)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static boolean rejected(SecretKey key, byte[] nonce,
                            byte[] aad, byte[] ciphertextAndTag)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        cipher.updateAAD(aad);

        try {
            cipher.doFinal(ciphertextAndTag);
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();
        SecretKey wrongKey = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "tenant=alice|seq=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] wrongAad = "tenant=bob|seq=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "PAYLOAD"
                .getBytes(StandardCharsets.UTF_8);

        byte[] sealed = encrypt(key, nonce, aad, plaintext);

        System.out.println("correct inputs accepted: "
                + !rejected(key, nonce, aad, sealed));
        System.out.println("wrong AAD rejected: "
                + rejected(key, nonce, wrongAad, sealed));

        byte[] tamperedCiphertext = sealed.clone();
        tamperedCiphertext[0] ^= 1;
        System.out.println("ciphertext tamper rejected: "
                + rejected(key, nonce, aad, tamperedCiphertext));

        byte[] tamperedTag = sealed.clone();
        tamperedTag[tamperedTag.length - 1] ^= 1;
        System.out.println("tag tamper rejected: "
                + rejected(key, nonce, aad, tamperedTag));

        byte[] changedNonce = nonce.clone();
        changedNonce[0] ^= 1;
        System.out.println("wrong nonce rejected: "
                + rejected(key, changedNonce, aad, sealed));

        System.out.println("wrong key rejected: "
                + rejected(wrongKey, nonce, aad, sealed));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ChaChaAadTamperDemo.java
java ChaChaAadTamperDemo
```

Expected output:

```text
correct inputs accepted: true
wrong AAD rejected: true
ciphertext tamper rejected: true
tag tamper rejected: true
wrong nonce rejected: true
wrong key rejected: true
```

Each `rejected(...)` call creates **a new `Cipher`** so test states do not bleed across checks. This example encrypts **only once**; the wrong-nonce/wrong-key checks perform **decryption** to test failure detection rather than erroneously encrypting two messages with the same key/nonce.

With 128-bit authentication, the chance of a forged modification passing verification is minuscule rather than mathematically impossible. Never build real security around allowing millions of repeated attempts or leaking detailed authentication error internals to attackers.

## 7. API Call Ordering: AAD Must Be Supplied Before Data

The proper sequence for both encryption and decryption is:

```text
Cipher.getInstance("ChaCha20-Poly1305")
       |
       v
init(ENCRYPT_MODE or DECRYPT_MODE, key, IvParameterSpec(nonce))
       |
       v
updateAAD(aadBytes)   [may be called multiple times before data]
       |
       v
update(data)          [optional]
       |
       v
doFinal(...)          [finishes; creates/verifies tag]
```

If AAD must be supplied in multiple pieces, all calls must happen **before processing plaintext/ciphertext**:

```java
cipher.updateAAD(versionBytes);
cipher.updateAAD(headerBytes);
byte[] output = cipher.doFinal(messageBytes);
```

This is an illustrative snippet requiring both sides to supply the **same order and exact same bytes**. Adding AAD after calling `update(data)` is an invalid state transition and can throw `IllegalStateException`. AAD is not a "self-synchronizing" string; the algorithm operates on **bytes** and does not understand UTF-8, JSON key ordering, whitespace, timezones, or number formatting.

**If there is no AAD:** you can omit `updateAAD(...)`, in which case AAD is treated as empty. The message is still protected by the tag over ciphertext and algorithm parameters. However, if the application has metadata dictating processing context that is left out of AAD, it is **not cryptographically bound** to the ciphertext.

### Caution When Streaming with update()/doFinal()

AEAD authenticates the entire message only when **the tag is verified successfully**. Never emit partial plaintext to downstream systems before `doFinal` completes and the tag validates. Providers may buffer ciphertext/plaintext differently; security code must depend on authentication **upon completion**, not on when `update` happens to return bytes.

For very large data, never split into independent AEAD pieces while **reusing the same key/nonce**. If a chunked encryption protocol is needed, each chunk must have a unique nonce, authenticated sequence/position, a final-chunk indicator, and protection against truncation/reordering/splicing. Pick an evaluated streaming AEAD protocol or library rather than assembling one yourself.

## 8. Designing AAD So Both Sides Produce Identical Bytes

A common mistake is writing:

```java
String aad = tenant + "|" + seq + "|" + messageType;
```

This is illustrative only. Concatenating with `|` can be **ambiguous** if a field itself contains `|`, or diverge due to Unicode normalization, number formatting, letter casing, whitespace, or field order. Two semantically different inputs could yield the same AAD byte sequence, or both sides could understand the same input yet serialize different bytes.

**Better practice:**

1. Define a stable, versioned AAD format.
2. Fix field order; for variable-length fields, use **length-prefixes** or canonical standard encoding.
3. Specify the charset (typically UTF-8) and numeric representation (endianness, width).
4. Include **purpose/domain separation** and direction if multiple message types or purposes share a key.
5. The receiver reconstructs the exact AAD before calling `doFinal`, without "flexibly" dropping fields or trimming whitespace upon receipt.
6. Use metadata for sensitive decisions **only after verifying the tag**, except for the minimal steps needed to look up keys or route the message to decryption safely under policy.

### Canonical AAD Example with Version + Tenant + Sequence

A simple educational format:

```text
version:   1 byte
tenantLen: 2 bytes unsigned, big-endian
tenant:    tenantLen UTF-8 bytes
sequence:  8 bytes signed long, big-endian
```

This is an **application-defined** format, not a built-in ChaCha20-Poly1305 wire standard. It lets the receiver determine exact field boundaries and reconstruct bytes unambiguously. Production requires input validation, length limits, nonce/sequence policies, and cross-language consistency.

## 9. Java 11 Example: Binding Ciphertext to Tenant and Sequence

This example encrypts `"order-42"`, then tries opening the envelope with the **same tenant/sequence** and with altered metadata. Metadata serves as AAD: it stays outside the ciphertext, yet altering it triggers authentication failure.

Wire format in the example: **12-byte nonce + (ciphertext || 16-byte tag)**. Tenant/sequence are transmitted or known via a separate metadata channel; they **do not reside inside the demo's wire array**, yet must be reconstructed accurately by the receiver.

### File `CanonicalAadEnvelopeDemo.java`

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class CanonicalAadEnvelopeDemo {
    static byte[] aad(String tenant, long sequence) {
        byte[] name = tenant.getBytes(StandardCharsets.UTF_8);
        if (name.length > 65535) {
            throw new IllegalArgumentException("Tenant ID too long");
        }
        return ByteBuffer.allocate(1 + 2 + name.length + 8)
                .order(ByteOrder.BIG_ENDIAN)
                .put((byte) 1)
                .putShort((short) name.length)
                .put(name)
                .putLong(sequence)
                .array();
    }

    static byte[] seal(SecretKey key, String tenant,
                       long sequence, byte[] plain) throws Exception {
        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        Cipher enc = Cipher.getInstance("ChaCha20-Poly1305");
        enc.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(nonce));
        enc.updateAAD(aad(tenant, sequence));
        byte[] sealed = enc.doFinal(plain);

        return ByteBuffer.allocate(12 + sealed.length)
                .put(nonce).put(sealed).array();
    }

    static byte[] open(SecretKey key, String tenant,
                       long sequence, byte[] wire) throws Exception {
        if (wire.length < 12 + 16) {
            throw new IllegalArgumentException("Envelope too short");
        }

        byte[] nonce = Arrays.copyOfRange(wire, 0, 12);
        byte[] sealed = Arrays.copyOfRange(wire, 12, wire.length);

        Cipher dec = Cipher.getInstance("ChaCha20-Poly1305");
        dec.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(nonce));
        dec.updateAAD(aad(tenant, sequence));
        return dec.doFinal(sealed);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();

        byte[] plaintext = "order-42".getBytes(StandardCharsets.UTF_8);
        byte[] wire = seal(key, "team-A", 42, plaintext);

        byte[] restored = open(key, "team-A", 42, wire);
        System.out.println("valid record: "
                + new String(restored, StandardCharsets.UTF_8));
        System.out.println("wire overhead: "
                + (wire.length - plaintext.length));

        boolean wrongTenantRejected = false;
        try {
            open(key, "team-B", 42, wire);
        } catch (AEADBadTagException expected) {
            wrongTenantRejected = true;
        }
        System.out.println("wrong tenant rejected: "
                + wrongTenantRejected);

        boolean wrongSequenceRejected = false;
        try {
            open(key, "team-A", 43, wire);
        } catch (AEADBadTagException expected) {
            wrongSequenceRejected = true;
        }
        System.out.println("wrong sequence rejected: "
                + wrongSequenceRejected);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 CanonicalAadEnvelopeDemo.java
java CanonicalAadEnvelopeDemo
```

```text
valid record: order-42
wire overhead: 28
wrong tenant rejected: true
wrong sequence rejected: true
```

**Key points:**

- `wire overhead: 28` = 12-byte nonce + 16-byte tag. The `"order-42"` payload is 8 ASCII bytes.
- Tenant/sequence are placed in AAD. Changing either during decryption causes the tag to mismatch.
- This is only an **example of explicit serialization**. It lacks multi-key governance, replay protection, cross-machine nonce reuse prevention, and user/server authentication.
- Before handling real data, validate field lengths, supported versions, valid sequences, key ID/tenant policy, and maximum ciphertext size.
- **AAD does not prevent replay on its own:** an attacker can replay the exact `(nonce, AAD, ciphertext, tag)` tuple of a valid message and still pass tag verification. The system must track sequences/replay windows or business state separately.

### A Valid AAD Is Not Enough for Multi-Tenant Systems

If an application holds data for tenants A and B, it is not enough to blindly accept `"tenant=A"` from external input and pass it to AAD. You need explicit policy on **who is authorized to select which tenant**, key mapping, and authorization. Only after AEAD verifies successfully can the metadata be trusted as **bound to the ciphertext and key**; it does not prove the requester is authorized for that tenant.

## 10. A Bad Tag Must Make the System Fail Closed

In message-receiving code, treat `AEADBadTagException` as an **authentication failure**:

```java
try {
    byte[] plain = decryptCipher.doFinal(ciphertextAndTag);
    // Only use plain after doFinal succeeds.
} catch (AEADBadTagException invalid) {
    // Discard message; do not fall back to unauthenticated decryption.
}
```

This is an illustrative snippet with a properly initialized `Cipher decryptCipher` and AAD already supplied.

**Do NOT:**

- Return unauthenticated plaintext produced by an intermediate `update` step.
- Strip the last 16 bytes of ciphertext to match length and decrypt with raw ChaCha20.
- Skip tag verification after multiple retries, or treat `AEADBadTagException` as just a warning.
- Log keys, sensitive nonces/ciphertexts, or full plaintext when debugging authentication failures.
- Return overly distinct error messages for "wrong tenant", "bad tag", or "wrong key" if that creates an oracle for attackers.

For safe exception handling, return a generic error for unauthenticated data and log an internal reason code **containing no secrets**. Separate **envelope syntax errors** (too few bytes, unsupported version) from **invalid tag** errors internally, without over-exposing internals externally.

## 11. Nonce and Key Management: Conditions for Tags to Have Security Meaning

Even though Poly1305 uses a 128-bit tag, AEAD security still depends on **never repeating a nonce with the same key**. ChaCha20 is a stream cipher; if two messages share the same key/nonce, they reuse the keystream, leaking plaintext relationships. Simultaneously, Poly1305 confidentiality/integrity can be severely compromised because the one-time authentication key is regenerated identically.

**For real applications:**

1. Generate 256-bit keys via a CSPRNG or proper KDF; never use `String.getBytes()` of a password as a key.
2. Each encryption with the same key uses a **unique** 96-bit nonce. The receiver needs that nonce to decrypt; the nonce may be sent publicly.
3. If using a counter, specify byte order, value range, thread/machine-safe allocation, and non-repetition across restarts; a counter is a **protocol policy**, not a built-in auto-incrementing field inside `IvParameterSpec`.
4. If multiple parties encrypt, partition the nonce space by sender/direction/session or assign separate keys per direction; avoid two parties picking the same nonce under one key.
5. Upon reaching design limits, rotate/rekey properly; store keys in a keystore/HSM or proper secret management system.
6. Never reuse a `Cipher` instance that already encrypted with a key/nonce to encrypt a second message. Create or initialize a `Cipher` per message with a different nonce.
7. When splitting files into chunks, give each chunk its own nonce/key and AAD including chunk index, file ID, end-of-stream flag, and total chunk count/length per an analyzed protocol.

**A nonce is not a tag.** Two **different keys** may share identical nonce values, though operational policies should still avoid confusion; the crucial cryptographic prohibition is that the **`(key, nonce)` pair** must never repeat during encryption.

## 12. AAD, Tags, and Digital Signatures: Comparing Guarantees

| Mechanism | Secret or public? | Purpose | What it cannot do alone |
| --- | --- | --- | --- |
| AAD | Usually public | Binds metadata into AEAD authentication | Hide metadata |
| Poly1305 tag in AEAD | May be sent publicly with ciphertext | Verifies key/nonce/AAD/ciphertext consistency | Asymmetric signing, independent identity proof |
| 256-bit ChaCha20 key | **Secret** | Enables encryption/decryption and tag computation/verification | Prove which specific identity sent the message |
| 96-bit nonce | Public, but **unique per key** | Separates encryptions; prevents keystream repetition | Act as a secret/key |
| Digital signature (e.g., Ed25519) | Private signing key secret; public verification key public | Authenticates messages via trusted public key | Conceal the message |
| TLS 1.3/HTTPS | Protocol using multiple primitives | Establishes keys, authenticates peers, protects data in transit | Automatically encrypt data stored long-term |

**Clear distinction:** A valid tag only proves the message was created by some party knowing the **same key** (or unaltered relative to parties without the key). A digital signature allows **verification using a public key** of an identity, provided the public key's origin is authenticated. Never treat a symmetric tag as proof that "server Bob signed this message".

## 13. Common API and Business-Logic Mistakes

| Mistake | Symptom / Consequence | Right way |
| --- | --- | --- |
| Using `Cipher.getInstance("ChaCha20")` and calling it AEAD | No authentication tag | Use `"ChaCha20-Poly1305"` |
| Passing `ChaCha20ParameterSpec` to AEAD Cipher on SunJCE | Incompatible parameter spec | Use 12-byte `IvParameterSpec` |
| Using a key shorter than 256 bits | `InvalidKeyException` or init failure | 32-byte key from `KeyGenerator`/KDF |
| Nonce not exact 12 bytes | `InvalidAlgorithmParameterException` | Allocate a 96-bit nonce |
| Passing AAD after `update(data)` | Invalid state | Call `updateAAD` before processing data |
| Sender and receiver pass different AAD bytes | `AEADBadTagException` | Canonical serialization and identical context |
| Stripping the 16-byte tag before `doFinal` | Cannot authenticate | Pass complete `ciphertext || tag` |
| Reusing key/nonce across two encrypts | Leakage and forgery risk | Unique nonce per key |
| Treating AAD as secret | Leaks sensitive metadata | Never put secrets into public AAD |
| Treating a tag as a signature | Wrong identity trust model | Use proper signatures/certificates/handshakes |
| Using plaintext before verification succeeds | Acting on untrusted data | Release only after `doFinal` succeeds |
| Omitting replay protection | Old valid messages can be replayed | Authenticated sequence/window/state |
| Sharing mutable `Cipher` across threads | Race / corrupted crypto state | Separate `Cipher` per operation or synchronized lifecycle |
| Encrypting unbounded huge payloads | Memory/disk pressure, DoS | Bound resources; standard streaming AEAD protocol |
| Building non-canonical JSON AAD ad hoc | Sides produce different AAD bytes | Specify encoding, field order, field lengths, version |

**Note on exceptions:** exact exception classes can vary by provider and failure cause. For instance, Java 11 SunJCE typically throws `AEADBadTagException` on tag mismatch; for other providers, follow the JCA contract, inspect the exception chain, and never convert a security failure into success.

## 14. Java 11 Regression Test Suite (11 Checks)

To avoid depending on random ciphertext bytes, we assert **properties**: key/nonce/tag sizes, round-trip correctness, and that modifications are rejected. This program needs no network/JUnit, prints no secrets to stdout, and needs no `-ea` JVM flag because it throws `AssertionError` directly.

### File `ChaChaAeadRegression.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class ChaChaAeadRegression {
    private static int checks = 0;

    static void check(String name, boolean condition) {
        checks++;
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    static byte[] seal(SecretKey key, byte[] nonce,
                       byte[] aad, byte[] plaintext)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static byte[] open(SecretKey key, byte[] nonce,
                       byte[] aad, byte[] ciphertextAndTag)
            throws Exception {
        Cipher cipher = Cipher.getInstance("ChaCha20-Poly1305");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new IvParameterSpec(nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextAndTag);
    }

    static boolean rejects(SecretKey key, byte[] nonce,
                           byte[] aad, byte[] ciphertextAndTag)
            throws Exception {
        try {
            open(key, nonce, aad, ciphertextAndTag);
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("ChaCha20");
        generator.init(256);
        SecretKey key = generator.generateKey();
        SecretKey wrongKey = generator.generateKey();

        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);

        byte[] aad = "v1|tenant=A|seq=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] wrongAad = "v1|tenant=B|seq=1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plain = "record-1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] sealed = seal(key, nonce, aad, plain);

        check("32-byte key", key.getEncoded().length == 32);
        check("12-byte nonce", nonce.length == 12);
        check("16-byte tag", sealed.length == plain.length + 16);
        check("roundtrip",
                Arrays.equals(plain, open(key, nonce, aad, sealed)));

        check("wrong AAD rejected",
                rejects(key, nonce, wrongAad, sealed));

        byte[] badCiphertext = sealed.clone();
        badCiphertext[0] ^= 1;
        check("ciphertext tampered",
                rejects(key, nonce, aad, badCiphertext));

        byte[] badTag = sealed.clone();
        badTag[badTag.length - 1] ^= 1;
        check("tag tampered",
                rejects(key, nonce, aad, badTag));

        byte[] wrongNonce = nonce.clone();
        wrongNonce[0] ^= 1;
        check("wrong nonce",
                rejects(key, wrongNonce, aad, sealed));

        check("wrong key",
                rejects(wrongKey, nonce, aad, sealed));

        byte[] nonce2 = new byte[12];
        new SecureRandom().nextBytes(nonce2);
        while (Arrays.equals(nonce2, nonce)) {
            new SecureRandom().nextBytes(nonce2);
        }

        byte[] emptySealed = seal(key, nonce2, aad, new byte[0]);
        check("empty plaintext produces tag",
                emptySealed.length == 16);
        check("empty plaintext roundtrip",
                open(key, nonce2, aad, emptySealed).length == 0);

        System.out.println("PASS: " + checks + " checks");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 ChaChaAeadRegression.java
java ChaChaAeadRegression
```

```text
PASS: 11 checks
```

**Count:** 3 size checks, 1 round-trip, 5 wrong key/nonce/AAD/ciphertext/tag cases, 2 empty-plaintext cases = **11**.

**Why does empty plaintext still produce a tag?** AEAD protects the AAD and the fact of an "empty body" via the authentication tag. Never omit the tag just because `plaintext.length == 0`. For the second encryption, the program picks a **different nonce** to follow the rule against repeating key/nonce.

**Limitations:** This is a unit test for the JCA API and selected AEAD properties; it does not prove the application properly handles key management, nonces, replay protection, tenant access control, or network attacks. Integration tests and protocol reviews are still needed before real deployment.

## 15. Secure Implementation Checklist

1. **Use the right transformation:** `ChaCha20-Poly1305` when AAD and an authentication tag are needed; never use raw ChaCha20 thinking you already have a MAC.
2. **Keys and nonces:** 32-byte key, 12-byte nonce; nonce must be unique per encryption under the same key.
3. **Transmit complete data:** ciphertext **with 16-byte tag** and nonce; AAD either sent alongside or reconstructed identically per protocol.
4. **Structured AAD:** version, domain separation, tenant/session/sequence as needed; unambiguous canonical byte format.
5. **Correct API order:** `init` → `updateAAD` → `update`/`doFinal`.
6. **Fail closed:** never let unauthenticated plaintext enter caches, databases, or processors; reject on bad tag.
7. **Replay protection:** track sequences and state; a valid tag does not mean the message is fresh.
8. **No secret leaks:** never log keys, put them in URLs, or place them in AAD; nonces may be public but must never repeat.
9. **Resource limits:** max ciphertext/AAD, total message caps, timeouts, and streaming policy for large payloads.
10. **Long-term key management:** proper keystore/KMS and KDF; rotate/rekey before reaching limits.
11. **Do not invent protocols:** to protect HTTP over a network, prefer HTTPS/TLS 1.3, which already provides standardized AEAD and peer authentication.
12. **Negative testing:** tamper with AAD, ciphertext, tag, nonce; test wrong key, missing tag, wrong version, replay, and invalid inputs.

## 16. Practice Questions

**A.** Is AAD encrypted inside the ciphertext? If not, what is its purpose?

**B.** Does raw ChaCha20 automatically detect modified ciphertext?

**C.** For 9 bytes of plaintext, how many bytes does `doFinal` typically return when encrypting with ChaCha20-Poly1305 without prepending the nonce?

**D.** Why must the receiver pass the exact AAD bytes rather than merely "the same JSON content" as a human reads it?

**E.** When `doFinal(ciphertextAndTag)` throws `AEADBadTagException`, should you return the plaintext already received from `update`?

**F.** If a tag verifies, does that prove specifically that "user Alice signed this message"?

**G.** Can an attacker replay the exact same `(nonce, AAD, ciphertext, tag)` tuple and pass tag verification again? What else is needed?

**H.** When using `Cipher.getInstance("ChaCha20-Poly1305")` on Java 11 SunJCE, do you use `ChaCha20ParameterSpec` or `IvParameterSpec`?

**Answers:**

1. **A:** No; AAD is **authenticated but not encrypted**, used to bind metadata/context to the ciphertext.
2. **B:** No; you need a properly designed AEAD/MAC, commonly ChaCha20-Poly1305.
3. **C:** **25 bytes** (9 ciphertext + 16 tag); the 12-byte nonce is not automatically included in `doFinal` when initialized with the parameters shown here.
4. **D:** AEAD operates over **bytes**; changing field order, charset, whitespace, or encoding changes the tag input.
5. **E:** No; release plaintext only when tag verification succeeds.
6. **F:** No; a symmetric tag is not a digital signature, and identity depends on how keys are distributed and authenticated.
7. **G:** Yes; you need state/counters/replay windows at the protocol layer.
8. **H:** **`IvParameterSpec` with a 12-byte nonce**; `ChaCha20ParameterSpec` is for raw ChaCha20.

## Official References

- [OpenJDK JEP 329 — ChaCha20 and Poly1305 Cryptographic Algorithms (Java 11)](https://openjdk.org/jeps/329).
- [Java SE 11 — Java Security Standard Algorithm Names: ChaCha20, ChaCha20-Poly1305](https://docs.oracle.com/en/java/javase/11/docs/specs/security/standard-names.html).
- [Java SE 11 — Cipher: AEAD, updateAAD, tag, nonce uniqueness](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/Cipher.html).
- [Java SE 11 — ChaCha20ParameterSpec (for raw ChaCha20)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/ChaCha20ParameterSpec.html).
- [Java SE 11 — IvParameterSpec](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/spec/IvParameterSpec.html).
- [Java SE 11 — AEADBadTagException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/javax/crypto/AEADBadTagException.html).
- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://www.rfc-editor.org/rfc/rfc8439).
- [RFC 5116 — Authenticated Encryption with Associated Data (AEAD)](https://www.rfc-editor.org/rfc/rfc5116).
