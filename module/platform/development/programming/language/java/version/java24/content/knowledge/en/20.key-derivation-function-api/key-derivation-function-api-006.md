# Managing Input Keying Material, Salt, Info, and Key Usage Boundaries

> **Chapter:** Key Derivation Function API · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** Nov 29, 2026.  
> This lesson focuses on managing HKDF's three core inputs—**input keying material (IKM)**, **salt**, and **info**—to derive keys safely, separate usage purposes, manage versioning/rotation, and prevent key leakage. Practical examples use the **standard KDF API on JDK 25 and later**, still present in JDK 27; Java 24 is mentioned only as the **initial preview** milestone. The material applies to new applications and discourages keeping outdated Java 24 workarounds.

## 1. Status Java 24 → 27: Use the Currently Supported API

Java 24 introduced **JEP 478 — Key Derivation Function API (Preview)** with `javax.crypto.KDF`, `javax.crypto.KDFParameters`, and `javax.crypto.spec.HKDFParameterSpec`. By **Java 25**, **JEP 510** finalized the API into a **standard Java SE API**, no longer requiring preview flags. This API continues in Java 26 and 27.

| JDK Version | API Status | Coding Recommendation |
| --- | --- | --- |
| **Java 24 — JEP 478** | Initial preview | Only for reproducing legacy demos/code; compile/run strictly on JDK 24 with `--enable-preview` |
| **Java 25 — JEP 510** | **Final, standard API in `java.base`** | Use directly; no `--enable-preview` needed |
| **Java 26–27** | **Remains a standard API** | Use `javax.crypto.KDF` and `HKDFParameterSpec`; verify available providers and algorithms |
| Apps still on JDK 21 | This KDF API does not exist yet | Choose a maintained cryptographic solution suited to that version or upgrade toolchain/runtime |

**Choosing a runtime:** Java 24 is **non-LTS** and should not be chosen as the foundation for new cryptographic applications as of late 2026. **Java 25 LTS** is the right baseline when long-term support is required, and behavior can also be verified against Java 27.

The following examples target Java **25 or later**:

```text
java -version
javac --version
javac --release 25 DeriveKeysDemo.java
java DeriveKeysDemo
```

`--release 25` validates source/API against the Java 25 standard baseline; deploying on JDK 25+ satisfies it. No `--enable-preview` is needed to use the KDF API on Java 25–27. For Java 24 preview, the compile flag is `javac --enable-preview --release 24` and the runtime flag is `java --enable-preview`, **strictly on JDK 24**. Preview class files are tied to that exact release and must not be carried unmodified to a newer JDK without recompiling/upgrading.

Sources: [JEP 478](https://openjdk.org/jeps/478), [JEP 510](https://openjdk.org/jeps/510), [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/), [`KDF` Java 27 Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html).

## 2. What Problem Does a KDF Solve? Distinguishing "Key Generation" from "Key Derivation"

A **Key Derivation Function (KDF)** takes a secret keying material source and contextual parameters to produce new keys or keying data. It enables **separating keys by purpose** rather than feeding the same root key directly into multiple algorithms.

For example, suppose a communication session has established a shared secret via key agreement or KEM:

```text
    Key agreement / KEM shared secret (IKM)
                    |
              HKDF-Extract  <- salt
                    |
                  PRK
                    |
               HKDF-Expand  <- info = "app/v1/send/aes-gcm"
                    |                -> AES-256 key for send direction
                    |
               HKDF-Expand  <- info = "app/v1/receive/aes-gcm"
                                     -> AES-256 key for receive direction
```

**Three boundaries that cannot substitute for one another:**

1. **Entropy of the IKM:** the root secret must be sufficiently unpredictable; HKDF cannot magically turn an overly weak secret into a high-entropy key.
2. **Context separation:** distinct `info` values yield derived keys bound to their respective purposes, assuming proper IKM and correct algorithm usage.
3. **Post-derivation usage permissions:** a key labeled "encrypt" is still secret data. The KDF API **does not stop** software from misusing a key if application code passes it elsewhere; permissions must be enforced through architecture, provider/KMS boundaries, ownership, and policies.

### Do Not Confuse HKDF with Other Mechanisms

| Problem | Mechanism to Consider | Can HKDF Replace It? |
| --- | --- | --- |
| Need to **generate a fresh secret** from randomness | `SecureRandom`/`KeyGenerator`, or KEM/KeyAgreement per protocol | HKDF **creates no new entropy** |
| Already have a **cryptographic-grade shared secret** and need multiple purpose-specific keys | HKDF (RFC 5869) | **Suitable** |
| Need to store **user passwords** securely | Cost-based password hashing like **Argon2id**, scrypt, or PBKDF2 per compliance requirements | **Never** use raw HKDF to store passwords |
| Need to turn a **low-entropy password** into a data-protection key | Password-based KDF with suitable work factor/memory cost and an explicit protocol | HKDF **does not resist bulk password guessing** |
| Need to encrypt/decrypt messages | `Cipher` with AEAD such as AES-GCM | HKDF only **derives keys**, not encrypt |
| Need to authenticate messages | `Mac`/AEAD | HKDF does not produce an authentication tag |
| Need an IV/nonce per message | AEAD/protocol nonce policy | HKDF `salt` **is not an AES-GCM nonce** |

Java 24 also introduced **ML-KEM (JEP 496)** and **ML-DSA (JEP 497)** for post-quantum cryptography; HKDF can participate in the **key schedule** after KEM or key agreement. However, **KEM, HKDF, encryption, and signatures are distinct steps**: a shared secret from KEM provides no peer identity authentication if the protocol lacks an authentication design.

## 3. HKDF Has Two Steps: Extract and Expand

RFC 5869 defines the HMAC-based Extract-and-Expand KDF:

```text
Extract: PRK = HMAC-Hash(salt, IKM)

Expand:  OKM = HKDF-Expand(PRK, info, L)
```

Here `Hash` is SHA-256/SHA-384/SHA-512 per the chosen algorithm, and `HashLen` is the digest byte length. `PRK` is the intermediate **pseudorandom key**, and `OKM` is the **output keying material**.

| Data | Usually Secret? | Role | Safety Rules |
| --- | --- | --- | --- |
| **IKM** | **Yes** | Input secret, e.g., KEM shared secret, DH shared secret, random master secret | Sufficient entropy; restrict where it is stored and who can read it |
| **salt** | **Not required to be secret** | Extract parameter increasing independence/resistance to undesired cross-context correlations | Choose randomly when the protocol permits; preserve exact value if re-derivation is needed |
| **PRK** | **Yes** | Intermediate key after Extract | Protect at least as strictly as master material; never log or export casually |
| **info** | **Normally non-secret** | Binds version, protocol, role, direction, purpose, epoch, etc., into Expand | Unambiguous encoding, consistent across parties, distinct per domain |
| **L** | No | Output length **in bytes** | Sized for the target algorithm, not arbitrarily huge |
| **OKM / derived key** | **Yes** | Output used for AES, HMAC, or other child keys | Never mix purposes; limit lifetime and guard against leakage |

### Output Length Limits

For HKDF-Expand, the RFC bounds **`L ≤ 255 × HashLen`**. For example, **HKDF-SHA256** has `HashLen = 32 bytes`, yielding at most **8,160 bytes** in a single Expand. Java's `HKDFParameterSpec` Javadoc requires `length > 0`, and providers enforce the algorithm's upper bound.

To derive **AES-256**, `L = 32`; AES-128 uses `L = 16`. `deriveKey("AES", spec)` sets the algorithm name on the `SecretKey`, but **does not choose the length itself**; the actual length comes from `thenExpand(info, length)`. Meanwhile, **HKDF-SHA256** contains "256" because the **underlying hash is HMAC-SHA256**, **not because the output must be 256 bits**.

### Extract-only and Expand-only

- **`ofExtract().addIKM(...).addSalt(...).extractOnly()`**: produces only the PRK; suited for key schedules running multiple Expands from a single PRK.
- **`HKDFParameterSpec.expandOnly(prk, info, length)`**: derives a child key from an existing PRK. Javadoc requires the PRK to be at least `HashLen` bytes long.
- **`ofExtract()...thenExpand(info, length)`**: executes both steps in a single derivation, suitable for most applications.

Do not skip Extract merely to save one call unless the IKM is proven to already be a **pseudorandom key with the exact properties** required by the RFC. RFC 5869 advises against using PRK directly as an application key so domain separation via `info` is not bypassed.

Sources: [RFC 5869 — Sections 2–3](https://www.rfc-editor.org/rfc/rfc5869), [`HKDFParameterSpec` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html).

## 4. Managing IKM: Sources, Entropy, Storage, and Ownership

**IKM is where the security boundary begins.** A modern HKDF cannot compensate if the IKM is a short password, a public token, a guessable hardcoded value, or leaked into logs.

### 4.1. Choosing a Proper IKM Source

| Source | Valid as HKDF IKM? | Conditions |
| --- | --- | --- |
| Random master secret from `SecureRandom` CSPRNG | **Yes** | Generated and stored in a protected boundary, sufficient entropy, managed rotation |
| Shared secret from X25519/ECDH | **Yes** | Validate peer key, authenticate protocol, avoid improper cross-protocol reuse |
| Shared secret from ML-KEM | **Yes** | Follow proper decapsulation/encapsulation and authenticated key exchange |
| Key already inside an HSM/KMS or non-extractable `SecretKey` | **Yes if supported by provider** | Do not force `getEncoded()`; test provider and boundary |
| `UUID.randomUUID()`, timestamp, email, tenantId | **Must not be treated as a master secret** | Public/identifier values are not high-entropy secrets |
| User password | **Do not use HKDF directly to protect passwords** | Needs a slow password KDF (e.g., Argon2id) and compliant design |
| Result of `SHA-256(password)` | **Does not fix the entropy problem** | Fast hashes still permit offline password guessing |

**How the secret source behaves matters more than the class name.** A `SecretKey` might be a raw key on the heap or an HSM handle. Determine who generates it, its reuse scope, who can export it, who manages rotation, and where the secret resides after the method returns.

### 4.2. The HKDF Builder Accepts Multi-Part IKM

`HKDFParameterSpec.Builder` Javadoc allows:

```java
HKDFParameterSpec.ofExtract()
    .addIKM(firstComponent)    // byte[] or SecretKey
    .addIKM(secondComponent)   // concatenated in call order
    .addSalt(salt)
    .thenExpand(info, 32);
```

This is especially useful for **labeled HKDF** constructions or IKM with a component stored non-extractably inside an HSM. However:

- **Component order is part of the protocol.** `A || B` differs from `B || A`.
- `addIKM(byte[])` makes a copy in a `SecretKeySpec` per the Javadoc; you can zero the input array early, yet **there is no guarantee every copy on the heap is erased**.
- The Builder is **not thread-safe**; never share the same builder across threads.
- `addIKM(SecretKey)` does not guarantee every provider understands every non-extractable key. You must select or let JCA find a provider **capable of operating on that key handle**, or derivation will fail.
- For multi-part constructions, **the protocol specification must define encoding and boundaries**; never assume concatenating arbitrary secrets constitutes an analyzed hybrid key-exchange scheme.

### 4.3. IKM Lifecycle and Secret Zeroization

Minimum application hygiene:

1. Obtain IKM from a trusted source (CSPRNG, KEM/KeyAgreement, HSM), never from hardcoded config or logs.
2. Restrict the scope of variables holding IKM and which threads/processes can access them.
3. Prefer **`SecretKey`/provider handles** over exporting raw bytes when the provider supports it and HSM boundaries are required.
4. When raw `byte[]` must be used, call `Arrays.fill(bytes, (byte) 0)` once done; this is only **best effort**. The JVM/JCA may retain copies, and GC does not guarantee immediate erasure of all copies.
5. Never place IKM in a `String`: immutable strings cannot be reliably cleared; never attach secrets to exception messages, logs, tracing baggage, or metrics labels.
6. Define rotation and revocation: if a master key is compromised, **all child keys** within that master and input context scope may be affected.

**Separating keys via `info` is cryptographic separation, not operational access control.** One master secret shared across thousands of tenants and all services can still be a **single point of failure** if KMS keys, trust domains, and access controls are not isolated.

## 5. HKDF Salt: Non-Secret, Yet Requires a Policy

In RFC 5869, **salt goes into Extract**, while `info` goes into Expand. Salt may be public; generally use a **random value independent of the IKM** when the protocol permits.

```java
byte[] salt = new byte[32];        // 32 bytes is a convenient choice for HKDF-SHA256.
new java.security.SecureRandom().nextBytes(salt);
```

**Why 32 bytes?** SHA-256 has `HashLen=32`; the RFC suggests a random salt approximately `HashLen` bytes long. This is not the only valid length; the target protocol dictates the exact policy.

### 5.1. Must Salt Differ Every Time?

**Do not equate HKDF salt with password-storage salt.** RFC 5869 permits omitting salt (defaulting to `HashLen` zero bytes) and permits **salt reuse** in some applications; salt need not be secret. However, **a random salt is recommended when possible**, as it strengthens security analysis and provides independent Extract contexts.

Applications should explicitly answer:

- Is salt generated **per session**, **per rotation epoch**, or **fixed by protocol definition**?
- How do sender and receiver obtain the **same salt**? When transmitted over a network, it must be sent/synchronized per protocol and authenticated when required.
- If a key must be recovered later, who stores the **salt and version**? Salt is non-secret, yet losing it prevents re-deriving the key.
- Should salt come from `SecureRandom` or from a protocol transcript per spec? **Do not replace a salt defined by RFC TLS/HPKE** with an arbitrary random value.
- When IKM changes, where does the protocol specify salt comes from, and must it be integrity-protected against tampering?

### 5.2. Dangerous Misconceptions

| Misconception | Reality |
| --- | --- |
| "Salt is secret like a key." | HKDF salt **can normally be public**; maintain **context correctness** and protocol-defined independence |
| "A 32-byte salt turns a weak password into a good master secret." | No. **HKDF is not slow password hashing** |
| "Salt replaces the AES-GCM IV." | Wrong: HKDF salt belongs in **Extract**; GCM IV/nonce must independently satisfy non-repetition under a key |
| "Same IKM with a new salt lets us skip authentication." | Wrong: HKDF does not authenticate the peer or transcript |
| "If salt is omitted, the provider generates a random salt." | Under RFC HKDF, omitted salt has **deterministic zero-salt semantics**; never assume randomness is generated |
| "Salt can be tweaked on one side without affecting anything." | No: changing salt changes the PRK/keys and will break interoperability |

**Do not store HKDF salt in secret-only vaults simply because it is a derivation input**, yet still treat it as metadata requiring integrity, versioning, and recoverability.

## 6. Info and Domain Separation: Setting Usage Boundaries at Derivation Time

**`info` is an input to Expand**, usually public, binding the output to an **application context**. RFC 5869 states `info` should be **independent of the IKM value**. `info` is not a "second password" and cannot compensate for a weak master secret.

For example, if one master secret is used in an internal protocol:

| Key to Derive | Illustrative `info` Content | Why It Must Differ |
| --- | --- | --- |
| AES-256-GCM from client to server | `app.example/v1/aes-gcm/client-to-server` | Separates by send direction |
| AES-256-GCM from server to client | `app.example/v1/aes-gcm/server-to-client` | Avoids using the same key in both directions |
| HMAC-SHA256 for internal tokens | `app.example/v1/hmac/token` | Separates MAC from encryption |
| AES-256-GCM for cache encryption | `app.example/v1/aes-gcm/cache` | Avoids reusing transport keys |
| Rotated session key | Label above + unambiguously encoded **epoch/session ID** | Separates lifecycle and rotation per protocol |
| Another tenant's key | Structurally encoded tenant/key-domain ID combined with KMS authorization | Reduces cross-context key confusion; **does not replace access control** |

### 6.1. Encode `info` Unambiguously

Simple delimiter concatenation can cause semantic collisions:

```text
("api|v1", "send")  => "api|v1|send"
("api", "v1|send")  => "api|v1|send"
```

Even with distinct logical labels, **identical `info` byte arrays still yield identical outputs** for the same IKM/salt/L. Use a canonical encoding with **length-prefixing** (or CBOR/ASN.1/a specified protocol format), standardizing byte order, charset, and version. Plain Java example:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ContextEncoding {
    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length); // 4-byte big-endian.
        out.write(bytes);
    }

    public static byte[] info(String purpose, String direction, long epoch)
            throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var out = new DataOutputStream(bytes)) {
            writeField(out, "com.example.billing");
            out.writeInt(1); // Key schedule version.
            writeField(out, purpose);
            writeField(out, direction);
            out.writeLong(epoch);
        }
        return bytes.toByteArray();
    }
}
```

Example call:

```java
byte[] sendInfo = ContextEncoding.info("AES-256-GCM", "client-to-server", 7);
byte[] recvInfo = ContextEncoding.info("AES-256-GCM", "server-to-client", 7);
byte[] macInfo  = ContextEncoding.info("HMAC-SHA256", "internal-tokens", 7);
```

`DataOutputStream.writeInt/writeLong` writes big-endian; `String.getBytes(UTF_8)` uses standard UTF-8; fields are length-prefixed to establish clear boundaries. **When a protocol specifies its own key schedule**, you must use that protocol's exact labels/encoding (such as TLS 1.3 or HPKE) rather than substituting the illustrative encoding above.

### 6.2. `info` Differs from AES-GCM AAD

- **HKDF `info`**: used **when deriving the key**, binding key context; must match across parties and across key reconstructions.
- **AES-GCM `AAD`**: authenticated **on each encryption**, alongside nonce and message payload. AAD may include message headers, sequence numbers, record types, etc.
- **AES-GCM nonce/IV**: must **never repeat under the same key**; typically 96 bits per AES-GCM design.
- **HKDF salt**: belongs in Extract, and does not replace any of the items above.

Using different salts for two sessions does not mean **nonces can be arbitrarily reused** within one session under the same derived key. Nonce uniqueness must be enforced independently by the AEAD protocol.

## 7. Self-Contained Example on JDK 25+: One IKM, Purpose-Separated Child Keys

The example below generates a **32-byte random IKM** as a test master secret. In a real protocol, IKM normally comes from KEM/KeyAgreement or KMS. `info` follows a consistent convention, and the code **never prints raw key bytes**.

Create `DeriveKeysDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class DeriveKeysDemo {
    private static byte[] label(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];     // Demo master key, never hardcode.
        byte[] salt = new byte[32];    // Salt is NOT an AES-GCM nonce.
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        try {
            KDF hkdf = KDF.getInstance("HKDF-SHA256");

            // Each derived key has a distinct purpose/domain.
            byte[] sendInfo = label("com.example/v1/aes-256-gcm/client-to-server");
            byte[] recvInfo = label("com.example/v1/aes-256-gcm/server-to-client");
            byte[] macInfo  = label("com.example/v1/hmac-sha256/token");

            SecretKey sendKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(sendInfo, 32));

            SecretKey receiveKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(recvInfo, 32));

            SecretKey tokenMacKey = hkdf.deriveKey(
                    "HmacSHA256",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(macInfo, 32));

            // Do not call getEncoded() and do not log keys.
            System.out.println("sendKey algorithm: " + sendKey.getAlgorithm());
            System.out.println("recvKey algorithm: " + receiveKey.getAlgorithm());
            System.out.println("macKey algorithm: " + tokenMacKey.getAlgorithm());
            System.out.println("Derived 3 keys with distinct domains.");
        } finally {
            Arrays.fill(ikm, (byte) 0); // Best effort: JCA may retain copies.
        }

        // Salt is non-secret, though it must be kept if re-derivation is required.
        // The demo does not persist salt because no key recovery is needed.
    }
}
```

```text
javac --release 25 DeriveKeysDemo.java
java DeriveKeysDemo
```

**Notes on the example:**

1. **One master secret → three distinct key roles**, via distinct `info` values and the same HKDF-SHA256 algorithm.
2. `"AES"` or `"HmacSHA256"` in `deriveKey(...)` is the **returned `SecretKey` algorithm**, not a domain separation label. **It is `info` and output length** that establish distinct contexts.
3. The example uses the **same salt** across all three derivations within **one key schedule**; this is valid when defined so by the protocol. Starting a **new session** requires explicit IKM/salt/epoch policies.
4. `Arrays.fill(ikm, 0)` does not guarantee erasing all copies in the JVM; stronger protection keeps the master key in an HSM/KMS and derives via a non-exporting provider where infrastructure supports it.
5. The 32-byte length equals **256 bits** for AES-256 or the demo HMAC key. Key lifecycle/permissions and AEAD nonces must still be enforced at the key-consuming layer.
6. The example does not issue certificates, authenticate peers, encrypt data, or persist long-term keys. It illustrates **the exact boundary of key derivation**, not a drop-in production protocol.

**On concurrency:** The `KDF` Javadoc notes instance methods are **not guaranteed thread-safe by default** unless documented otherwise by the provider. Across concurrent requests/virtual threads, create a **separate `KDF` instance** per operation/worker or synchronize properly rather than sharing an uncontrolled singleton `KDF`.

## 8. Two Separate Phases: Protect PRK as a High-Value Key

If a protocol must derive multiple keys from the same PRK, Extract and Expand can be separated:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

static SecretKey deriveWithSharedPrk(byte[] ikm, byte[] salt)
        throws Exception {
    KDF kdf = KDF.getInstance("HKDF-SHA256");

    // PRK is secret and capable of deriving further keys.
    SecretKey prk = kdf.deriveKey(
            "HmacSHA256",
            HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .extractOnly());

    byte[] info = "com.example/v1/aes-256-gcm/backup"
            .getBytes(StandardCharsets.UTF_8);

    return kdf.deriveKey(
            "AES",
            HKDFParameterSpec.expandOnly(prk, info, 32));
}
```

Place this method **inside a Java class** when running. `extractOnly()` creates a PRK of size `HashLen`; `expandOnly(prk, info, 32)` uses the PRK to output material for one defined purpose. With **HKDF-SHA256**, PRK is 32 bytes per the RFC.

**PRK boundaries are critical:**

- If an attacker obtains PRK and knows `info`, they can compute any child keys in that key schedule. **Never log or store PRK as metadata.**
- Do not distribute PRK to multiple microservices so each can branch off its own keys. Instead, enforce authorization/provision only the **required child keys** or appropriate KMS operations.
- When differing lifetimes are needed, build an **explicit key hierarchy**: e.g., root → environment key → session key, defining the context and privileges at each tier.
- Never use PRK directly as an AES key simply because it is 32 bytes long. Even though both can be 32 bytes, they play **different roles in security analysis**.

For HSMs or non-extractable providers, `addIKM(SecretKey)` and `expandOnly(SecretKey, ...)` support key handles, **but only compatible providers can execute this**. `SecretKey.getEncoded()` may return `null` on non-exportable keys; avoid trying to "force" extraction of raw key bytes.

Sources: [`HKDFParameterSpec` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [`SecretKey` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKey.html).

## 9. Key Usage Boundaries After `deriveKey`

Successful derivation is only the **starting point** of key usage. Afterward, the application must constrain algorithm, purpose, lifetime, execution location, and destruction policy.

### 9.1. Responsibility Matrix

| Key / Secret | Authorized Principal | Must Not Be Used For | Lifecycle Policy |
| --- | --- | --- | --- |
| **IKM / root** | Authorized KDF service or KMS/HSM | Direct payload encryption, logs/telemetry | Root rotation schedule; limit blast radius |
| **PRK** | Internal key scheduler | Exposing over public APIs or using as an application key | Shortest practical lifetime; protect like root |
| **AES send key** | Sender-direction encoder | Receiver-direction decoder when protocol separates directions, HMAC tokens | Per session/epoch, non-repeating nonces |
| **AES receive key** | Receiver-direction decoder | Arbitrary reuse for unrelated encryption | Per session/epoch, verify context |
| **HMAC token key** | Authorized MAC/verify component | AES encryption or unrelated signing purposes | Rotation + expired token handling |
| **Salt / info / version** | Integrity-checked protocol metadata | Treated as the secret protecting root | Persist/exchange sufficiently to reconstruct derivations accurately |

A key label **is not an ACL system**. If a single process holds both the root secret and every derived key, it still retains broad secret access. Isolate by service/tenant, KMS permissions, restricted logging, and an explicit threat model.

### 9.2. AES-GCM: Distinct Keys Still Require Distinct Nonces per Key

Example illustrating **using a derived AES key** on one message. `iv` is generated **fresh for each encryption** and transmitted alongside ciphertext and tag:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static byte[][] encryptRecord(SecretKey aesKey, byte[] plaintext, byte[] aad)
        throws Exception {
    byte[] iv = new byte[12];         // 96-bit GCM nonce.
    new SecureRandom().nextBytes(iv); // Must never repeat under the same key.

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.ENCRYPT_MODE, aesKey, new GCMParameterSpec(128, iv));
    cipher.updateAAD(aad);
    byte[] ciphertextAndTag = cipher.doFinal(plaintext);

    return new byte[][] {iv, ciphertextAndTag};
}
```

Place this method inside a class. `aad` is **authenticated but unencrypted** data (e.g., record type or headers) and must match identically during decryption. This snippet uses a random 96-bit nonce for illustration; high-volume systems need a **protocol-level nonce strategy** (e.g., a persistently tracked counter), tracking message-per-key limits and rotating to keep collision probabilities negligible.

**Never reuse a nonce with the same AES-GCM key**: doing so severely compromises security even when IKM/salt/info were managed properly. HKDF `salt` does not replace IV; HKDF `info` does not replace AAD; `deriveKey("AES", ...)` does not pick a cipher mode, IV, or nonce.

## 10. Providers, Key Handles, and Handling Sensitive Bytes

JCA/JCE follows the **provider** model. The `KDF` Javadoc notes:

- When no provider is specified in `KDF.getInstance(...)`, the JVM may **delay provider selection** until `deriveKey` or `deriveData` to accommodate the supplied IKM type, especially hardware-backed keys.
- Calling `getProviderName()` or `getParameters()` **before deriving** can lock in a provider prematurely that subsequently **cannot process a non-extractable key**.
- Once a provider is selected, it never automatically switches to another provider.
- `KDF` objects are not thread-safe by default; handle concurrency per Javadoc/provider docs.

### 10.1. When to Use `deriveKey` vs. `deriveData`?

| API | Output | Recommendation |
| --- | --- | --- |
| `kdf.deriveKey("AES", spec)` | `SecretKey` tagged with algorithm `AES` | **Preferred** when the next consumer is `Cipher` |
| `kdf.deriveKey("HmacSHA256", spec)` | `SecretKey` for `Mac` | Suitable for MAC keys |
| `kdf.deriveData(spec)` | `byte[]` raw output | Only when a protocol or target API **mandates raw bytes** and raw-secret policies are in place |

`deriveData` may throw `UnsupportedOperationException` if derived keying material is non-extractable. This is **not an error to fix by disabling HSM security**. Architecture should keep key handles inside the provider whenever feasible.

**Checking the output algorithm** does not equate to checking access policies or key length. Verify algorithm, key size, provider capabilities, usage permissions, and protocol rules. Standard HKDF names per Java Security Standard Names are **`HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`**. Vendors may support additional algorithms; never hardcode an assumption that every provider ships all of them.

### 10.2. Wiping and Logging

- Never print `SecretKey.getEncoded()`, Base64/hex key bytes, `PRK`, or IKM to logs, exceptions, crash reports, audit payloads, or traces.
- `Arrays.fill` can clear raw `byte[]` copies owned by your code, yet **does not guarantee clearing internal copies inside providers/immutable objects or existing heap dumps**.
- Never rely on GC collecting an object as proof that a secret was erased promptly.
- Use TLS to protect metadata/message exchange, HSM/KMS for root keys where possible, and restrict permissions on files, core dumps, heap dumps, and incident response artifacts.
- For non-encodable secret keys, do not conclude from `getEncoded() == null` that "it cannot be abused": leaking access to the handle still allows unauthorized cryptographic operations.

Sources: [`KDF` Java 27 Javadoc — Delayed Provider Selection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html), [Oracle JDK 27 Security Provider Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html).

## 11. RFC 5869 Test Vectors: Verifying Configuration and Output Rather Than Just "It Runs"

Tests must separate **cryptographic correctness** from key-usage access policies. RFC 5869 Appendix A provides **official test vectors**. For instance, *Test Case 1* uses HMAC-SHA256:

- IKM: 22 bytes of `0b`.
- Salt: `00 01 02 03 04 05 06 07 08 09 0a 0b 0c`.
- Info: `f0 f1 f2 f3 f4 f5 f6 f7 f8 f9`.
- Output length `L = 42 bytes`.
- Expected OKM is published in the RFC.

Create `HkdfRfc5869Test.java`:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfRfc5869Test {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);

        byte[] salt = HexFormat.of().parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HexFormat.of().parseHex(
                "f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        if (!MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError("RFC 5869 test vector mismatch");
        }
        System.out.println("RFC 5869 HKDF-SHA256 Test Case 1: PASS");

        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(actual, (byte) 0);
    }
}
```

```text
javac --release 25 HkdfRfc5869Test.java
java HkdfRfc5869Test
```

These bytes are **public test vectors**, not real keys. `MessageDigest.isEqual` avoids writing a custom byte-by-byte comparison that exits on the first mismatch, though **that alone does not make the entire application side-channel resistant**. Passing an RFC test verifies the algorithm/parameters on the current provider, and does not replace checks on authorization, lifecycle, nonces, and handshake authentication.

### 11.1. Testing Domain Separation and Determinism

Use **fixed IKM/salt strictly in tests** to verify:

1. **Identical IKM, salt, info, length** → identical output (HKDF is deterministic).
2. **Changing info** → output changes with overwhelming probability; confirms distinct labels per role/direction.
3. **Changing salt** → output changes with overwhelming probability; confirms both sides use the proper salt.
4. **Changing IKM** → output changes; do not assume changing IKM alone equals identity authentication.
5. **Changing length** → exact output size. For different output lengths, the prefix of HKDF-Expand output can match because HKDF outputs an extensible byte stream; **never rely on length changes as domain separation**.
6. **Choosing length = 0 or exceeding limit** → fails per API/provider contract.
7. **Omitting salt** → if allowed by protocol, compare against RFC zero-salt semantics rather than expecting the provider to generate randomness.
8. **Omitting info** → has empty-info semantics; prevent accidentally dropping labels in production code paths.

## 12. Rotation, Persistence, Key IDs, and Data Recovery

Because KDF is deterministic on its inputs, if an application must decrypt persisted data months later, it must retain enough **metadata to identify the right root key and derivation parameters**.

Example metadata record **containing no raw secrets**:

```json
{
  "keyScheduleVersion": 3,
  "masterKeyId": "kms-key-2026-q4",
  "purpose": "record-aes-256-gcm",
  "keyEpoch": 42,
  "hkdfAlgorithm": "HKDF-SHA256",
  "hkdfSaltBase64": "<public-salt-value>",
  "contextEncoding": "length-prefixed-v1",
  "nonceBase64": "<gcm-nonce>",
  "ciphertextBase64": "<ciphertext-and-tag>"
}
```

These JSON fields illustrate **structure**, not live values. `nonceBase64` and `hkdfSaltBase64` serve **different roles**. This metadata is not secret, yet it should be **integrity-protected or bound into ciphertext/AAD** per protocol to prevent context swapping.

### 12.1. When Rotating the Master Key

- Old keys are not automatically replaced by new ones simply by incrementing `keyEpoch`. Every derived key depends on the **actual root IKM** and parameters.
- For long-lived encrypted data, retain key version/id and controlled decryption capability for legacy data, or **re-encrypt** on a planned schedule. Never delete an old root key before migrating data or reaching retention expiry.
- For ephemeral session keys, terminate the session, close key handles, and wipe buffers best-effort. Track session/epoch so endpoints do not drift onto mismatched key schedules.
- If a root key is compromised, every child key across all contexts derived from it may need replacement: **`info` does not restrict someone who knows the root**. Track blast radius via KMS key IDs, service boundaries, and incident response.

### 12.2. Tenant/Environment Isolation Choices

Including a `tenantId` or `environment` in `info` helps **separate key derivation contexts**, yet **does not provide true tenant isolation** if the same service still holds the root key. When reliable isolation is needed, use separate root keys/KMS policies per trust domain rather than merely placing `tenantId` in a public label.

Good practice: each consumer receives only the **derived key for its authorized role**, never the PRK/IKM. A system is harder to compromise when **key derivation authority and key usage authority** are separated by service boundaries, providers/HSMs, and auditing.

## 13. Checking Deployment Requirements on Java 25–27

### Build and Runtime

- **Maven/Gradle:** use a JDK compiler/toolchain of **25 or newer** for standard `javax.crypto.KDF`; if targeting Java 25, set `--release 25` on the compiler. **Do not** enable preview just for KDF.
- **JPMS:** `KDF` resides in **`java.base`**, not an incubator module; no extra `--add-modules` is needed. Any module reading `java.base` can import `javax.crypto.KDF`.
- **Providers:** `KDF.getInstance("HKDF-SHA256")` can throw `NoSuchAlgorithmException` if the runtime/security policy/provider lacks support. When using HSM/PKCS#11 or custom providers, test with actual non-extractable keys.
- **Concurrency:** never share `KDF` or `HKDFParameterSpec.Builder` across threads without a thread-safety contract; create per-request instances/builders or synchronize.
- **Java 24 preview:** if legacy build tooling remains, compile/test on exact JDK 24 and plan migration to Java 25+; never ship Java 24 preview binaries expecting Java 27 to load them.

### Observing and Handling Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `cannot find symbol KDF` compiling on JDK 21 | Standard KDF API arrived only in Java 25 | Upgrade toolchain/runtime or use a library suited for older JDKs |
| Java 24 reports preview disabled | Forgot `--enable-preview` on **JDK 24** | Prefer upgrading to Java 25+, where no flag is needed |
| Java 27 rejects Java 24 preview class file | Preview binaries are tied to release 24 | Recompile source on JDK 25+ |
| `NoSuchAlgorithmException` | Algorithm/provider unsupported or invalid name | Check HKDF standard names and provider policies |
| `InvalidAlgorithmParameterException` | Invalid HKDF length, spec shape, or provider rejects key | Validate IKM/salt/L, provider, and key format |
| `UnsupportedOperationException` on `deriveData` | Keying material cannot be exported raw | Prefer `deriveKey` with a compatible provider/HSM |
| Two sides derive different keys | Mismatched salt, info encoding, IKM, algorithm, or length | Log **non-secret metadata**, compare versions/canonical encoding, never log secrets |
| AES-GCM encrypt/decrypt tag error | Mismatched key/nonce/AAD or tampered ciphertext | Check authenticated metadata to isolate root causes; never blindly retry with a reused nonce |
| Multiple consumers unexpectedly share a derived key | Reused info/epoch/salt/IKM or concatenation collision | Use versioned domain separation, length-prefixed encoding, and tests |
| Client can decrypt another tenant's message | Confused cryptographic separation with authorization | Isolate KMS roots/ACLs and enforce tenant identity in the protocol |
| Key leaked via log/heap dump | Raw secret converted to String/hex or exported | Strip logging, tighten secret lifecycle, rotate keys |
| Same `KDF` instance used across threads | API is not guaranteed thread-safe | Do not share, or synchronize per provider docs |

**Never dump salt/IKM/PRK/OKM into logs to "debug mismatches."** Compare **hashes of public metadata, key IDs, version numbers, and algorithm names**; if you need to check whether two endpoints hold the same key, design an authenticated key-confirmation protocol (challenge/response or encrypted test message) instead of transmitting key bytes.

## 14. Key Design Checklist for New Projects

- [ ] Confirm **Java 24 JEP 478 preview** vs. **Java 25 JEP 510 final**; new production apps use the standard API on a supported JDK.
- [ ] Ensure IKM originates from a **high-entropy source**; never use timestamps, account IDs, UUIDs, or weak passwords as HKDF master secrets.
- [ ] Assign clear ownership for IKM/PRK, storage/KMS policy, key lifecycle, and rotation.
- [ ] If IKM is an HSM key handle, use `addIKM(SecretKey)` with a supporting provider; avoid `getEncoded`/raw export.
- [ ] Generate or obtain salt per protocol, independent of IKM, with explicit length/format, and persist it when re-derivation is needed.
- [ ] Do not confuse HKDF salt with **password salt** or **AEAD nonce**.
- [ ] Include **domain/protocol name, version, purpose, direction, and key epoch/tenant scope where needed** in `info`, canonically encoded without boundaryless string concatenation.
- [ ] Assign distinct labels per **cryptographic role** (send vs. receive, AES vs. HMAC, token vs. storage).
- [ ] Never rely on **output length** or `"AES"` algorithm strings as the sole domain-separation mechanism.
- [ ] Request exact output lengths, such as 32 bytes for AES-256, respecting `L ≤ 255 × HashLen`.
- [ ] Prefer `deriveKey`/`SecretKey`; use `deriveData` only when raw bytes are mandatory and handling policies exist.
- [ ] Never store/emit PRK, IKM, or derived keys in logs/metrics/exception messages; wipe raw arrays best-effort.
- [ ] Ensure AES-GCM has a **non-repeating nonce strategy per key**, accurate AAD, and authentication checks independent of HKDF.
- [ ] Authenticate peers/key agreement/KEM protocols: **HKDF does not prevent MITM by itself**.
- [ ] Include RFC 5869 test vectors, domain-separation tests, and restore/rotation tests per key-schedule version.
- [ ] Verify providers/ciphers/key formats on the real target JDK, including non-extractable key handles.
- [ ] Never share `KDF`/builders across virtual threads without synchronization; tightly scope secrets.
- [ ] If a root leaks, assess blast radius across **all derived keys** and execute rekey/re-encryption procedures.
- [ ] For password storage, use slow password hashing such as Argon2id/scrypt/PBKDF2 per policy, never single-step HKDF.

## 15. Review Questions

**1. Why can `salt` usually be stored publicly, while IKM must remain secret?** Salt improves the quality/independence of Extract but is not meant to supply secret entropy; IKM holds the core secret entropy of the key schedule.

**2. Why is changing `info` from "send" to "receive" useful?** Both key outputs are bound to separate contexts, reducing cross-direction key reuse. Still, usage permissions for each direction must be enforced in code/protocol.

**3. Can the same derived AES-GCM key be used with multiple nonces?** Yes, provided **no nonce ever repeats under that same key**, within AEAD data-volume limits and rotation rules. HKDF salt does not alter this requirement.

**4. A master secret leaks, though the `info` labels did not leak; are child keys still safe?** No. `info` is normally public and must never substitute for protecting the root; assess compromise and rotate across the affected scope.

**5. Does `deriveKey("AES", ...thenExpand(info, 32))` create an AES-256 or HKDF-SHA256 key?** The KDF uses **HKDF-SHA256** to generate **32 output bytes**, then returns a `SecretKey` tagged with algorithm **AES** (256 bits). The two names describe two different layers.

**6. If two sides use the same IKM/salt but their `info` encodings differ by one byte, will they derive the same key?** No, due to HKDF's determinism. You must standardize protocol, charset, byte order, field boundaries, and version.

**7. Why not pass a user password to HKDF and store the output as a password hash?** HKDF is too fast and lacks a work factor or memory-hardness to resist offline password guessing. A dedicated password-hashing algorithm is required.

**8. When a provider returns `getEncoded() == null`, should you switch to another provider to extract raw bytes?** Not by default. That may be an intentional HSM security boundary; the design should work with `SecretKey` handles and appropriate usage permissions.

**9. If `deriveData` returns bytes successfully, is the key protected?** Not yet. The bytes live on the heap and can be copied/logged/exported; lifecycle management, ACLs, best-effort zeroization, and monitoring are still required.

**10. Does Java 27 require `--enable-preview` for `javax.crypto.KDF`?** No. The KDF API was finalized in **Java 25**; the preview flag applied only to the earlier Java 24 stage.

## Official References

1. [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): **Java 24** preview milestone.
2. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): finalized the API in **Java 25**.
3. [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): confirms finalization unchanged from preview and HKDF in the JDK.
4. [Oracle Java 27 Javadoc — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): `deriveKey`/`deriveData`, concurrency, and delayed provider selection.
5. [Oracle Java 27 Javadoc — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) and [`HKDFParameterSpec.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): multi-part IKM/salt, extract/expand, and output limits.
6. [RFC 5869 — HMAC-based Extract-and-Expand KDF](https://www.rfc-editor.org/rfc/rfc5869): HKDF definition, salt/info roles, Appendix A test vectors.
7. [Oracle JDK 27 — JCA Reference Guide, KDF](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): API usage, HKDF, and providers.
8. [Oracle JDK 27 — Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): HKDF-SHA256/SHA384/SHA512 and provider support.
9. [Oracle Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): standardized KDF, SecretKey, and cipher names.
10. [Oracle Java 27 — `SecretKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKey.html): key handles and why `getEncoded` may return `null`.
11. [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): distinguishing dedicated password hashing from HKDF.
12. [NIST SP 800-38D — GCM/GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): nonce/IV security requirements when using derived AES-GCM keys.

> **Remember:** In HKDF, **IKM is secret**, **salt is typically non-secret yet must follow the protocol**, and **`info` binds the purpose and context of child keys**. Keep **Extract → PRK → Expand** distinct, restrict access to PRK and derived keys, use versioned labels with unambiguous encoding, and verify nonces/AEAD, authentication, and key lifecycle where keys are consumed. For new applications, use the **standard KDF API from Java 25 onward**, without carrying Java 24 preview flags into current production guides.
