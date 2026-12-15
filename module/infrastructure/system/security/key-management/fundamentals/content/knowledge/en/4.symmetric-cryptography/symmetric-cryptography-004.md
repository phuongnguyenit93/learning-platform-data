# AES-CTR (Advanced Encryption Standard — Counter mode)

In the **Symmetric Cryptography** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, **AES-CTR** is the use of the AES block cipher in **Counter mode (CTR)** to produce a pseudorandom byte stream (*keystream*) and XOR it with data. AES is a symmetric block cipher; CTR is a **mode of operation** of AES, not a new key algorithm. With the same key and initial counter value, both parties generate the same keystream to encrypt and decrypt.

AES-CTR supports parallel processing and random access into encrypted data, but has two critical security conditions: **never reuse the same counter block sequence under the same key** and **never treat CTR as a data authentication mechanism**. Using CTR without a MAC allows an attacker to modify ciphertext to induce controlled changes in plaintext. This lesson explains the principles, IV/nonce, counter limits, Java implementation, relationship with KMS/HSM, envelope encryption, key lifecycle, and auditing.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain how AES-CTR turns AES from a 128-bit block cipher into a byte-stream encryption mechanism via XOR.
- Distinguish **AES key**, **initial counter block/IV**, **nonce**, **counter**, **keystream**, **ciphertext**, and **authentication tag**.
- Analyze the consequences of reusing an IV/counter, overflowing a counter, or modifying ciphertext.
- Use `AES/CTR/NoPadding` in Java JCA properly; combine **Encrypt-then-MAC** or choose an AEAD such as AES-GCM for integrity protection.
- Connect AES-CTR design with DEK/KEK, envelope encryption, KMS/HSM key lifecycle management, access control, and auditing.

## 2. How do AES and CTR differ?

**AES (Advanced Encryption Standard)** is a block cipher with a **fixed 128-bit = 16-byte block size** and key lengths of **128, 192, or 256 bits**. AES itself performs a transformation on exactly one 16-byte block. To encrypt messages of arbitrary length, systems use a **mode of operation** such as CTR or GCM.

In CTR, the application **does not pass plaintext blocks directly into AES**. Instead, it sequentially encrypts counter block values with AES, obtains the keystream, and XORs it with plaintext.

| Term | Role in AES-CTR | Needs to be secret? |
| --- | --- | --- |
| **Key `K`** | AES key, e.g., 32-byte AES-256. | **Yes.** Must be generated securely, stored, and strictly access-controlled. |
| **IV / initial counter block** | Initial value of the counter block sequence used to generate keystream. | Usually **does not need to be secret**, but repeating counter block sequences with the same key must be avoided. |
| **Nonce** | The "used once" portion in a counter-block layout convention, if the protocol splits nonce + counter. | Not necessarily secret, but must maintain per-key uniqueness. |
| **Counter** | Portion incremented per data block to produce distinct AES inputs. | Not secret; increment rules, byte ordering, and limits must agree. |
| **Keystream** | `AES_K(counterBlock_i)`, 16 bytes per block. | Must not be exposed, as corresponding plaintext can be deduced from ciphertext. |
| **Ciphertext** | `plaintext XOR keystream`. | Can be stored/transmitted, but requires authentication to prevent tampering. |
| **Authentication tag** | Tag from HMAC or external AEAD outside CTR. | Not part of raw CTR; used to detect tampering. |

An AES-CTR IV is typically **16 bytes** long because it represents the initial 128-bit counter block. **Nonce/counter formatting is not uniform across all protocols and providers**: some protocols split into 96-bit nonce + 32-bit counter; others treat all 128 bits as one integer. Both sides must agree on representation and counter increment rules, or decryption will fail.

## 3. How AES-CTR works

Suppose a message is divided into 16-byte chunks `P_0, P_1, ...` (the final chunk may be shorter). With a key `K` and a non-repeating sequence of counter blocks `T_0, T_1, ...`:

\[
S_i = \operatorname{AES}_K(T_i)
\]

\[
C_i = P_i \oplus S_i
\]

Here `S_i` is the keystream, `C_i` is ciphertext, and `⊕` is XOR. Decryption reuses the same keystream:

\[
P_i = C_i \oplus \operatorname{AES}_K(T_i)
\]

Because `(P_i \oplus S_i) \oplus S_i = P_i`, the decrypting side **does not call the AES block decryption function**; both directions use the AES encryption operation on the counter block, then XOR.

```mermaid
flowchart LR
    subgraph Encrypt["Encryption"]
      IV1["IV / Counter i"] --> AES1["AES Encrypt with K"]
      AES1 --> S1["Keystream block"]
      P["Plaintext block"] --> XOR1["XOR"]
      S1 --> XOR1
      XOR1 --> C["Ciphertext block"]
    end
    subgraph Decrypt["Decryption"]
      IV2["Same IV / Counter i"] --> AES2["AES Encrypt with K"]
      AES2 --> S2["Same keystream"]
      C2["Ciphertext block"] --> XOR2["XOR"]
      S2 --> XOR2
      XOR2 --> P2["Plaintext block"]
    end
```

### 3.1. A byte-level XOR example

Imagine a plaintext byte is `0x41` (character `A`), and the corresponding keystream byte is `0x55`:

```text
Encrypt:  0x41 XOR 0x55 = 0x14
Decrypt:  0x14 XOR 0x55 = 0x41
```

This is purely an illustration of XOR. Byte `0x55` is not an actual AES-CTR test vector. In a real system, the keystream must be generated by AES using the proper key and counter block.

### 3.2. Why does CTR not need padding?

CTR generates keystream in 16-byte blocks, but can take **only as many bytes as needed** for the final block. If plaintext is 37 bytes, ciphertext is also 37 bytes; no PKCS#5/PKCS#7 padding is added to reach a multiple of 16.

Example:

```text
Plaintext       : 16 bytes | 16 bytes | 5 bytes
Counter blocks  : T0       | T1       | T2
Keystream used  : 16 bytes | 16 bytes | first 5 bytes of AES_K(T2)
Ciphertext      : 16 bytes | 16 bytes | 5 bytes
```

In Java JCA, the transformation name is typically `AES/CTR/NoPadding`. Having no padding **does not imply** integrity verification; raw CTR produces no authentication tag.

### 3.3. Parallelism and random access

Each `S_i = AES_K(T_i)` can be computed **independently**. Therefore CTR offers:

- **Parallelism:** multiple workers can process blocks as long as allocated counter-block ranges do not overlap.
- **Random access:** given a byte offset, the corresponding counter block is `floor(offset/16)`, skipping the first `offset mod 16` bytes of its keystream.
- **No CBC-style error propagation:** flipping one bit in raw CTR ciphertext flips the exact corresponding bit in plaintext after XOR (which is also a security risk).

If building a service to read a slice of an encrypted file, manage offsets, counter increment order, and data authentication. A single HMAC over **the entire file** usually requires verifying the whole ciphertext before trusting any slice; to read chunks independently with authentication, design chunked encryption with per-chunk IV/tag or per-chunk AEAD.

## 4. IV, nonce, and counter: critical boundaries

In CTR, **the AES input value for every block must be distinct under the same key**. Reusing the same counter block under the same `K` means reusing a keystream segment, breaking confidentiality.

An illustrative design layout:

```text
CounterBlock(128 bits) = Nonce(96 bits) || BlockCounter(32 bits)
                          [12 bytes]    || [4 bytes]

Message A: nonce_A || 00000001, nonce_A || 00000002, ...
Message B: nonce_B || 00000001, nonce_B || 00000002, ...
Condition: nonce_A != nonce_B if using same key K
```

This is **one convention**, not a universal CTR format requirement. Some libraries, including JCA providers, may increment the entire 128-bit counter block per their own rules. If a program must interoperate with a 96-bit nonce + 32-bit counter protocol, verify exact provider behavior or use an implementation matching the protocol contract.

### 4.1. Counter limits

With a 32-bit counter running from `1` to `2^32 - 1`, there are at most `2^32 - 1` distinct blocks before exhausting the counter space under this convention. Each AES block is 16 bytes, so the theoretical limit is roughly **64 GiB minus 16 bytes** per nonce; practical systems normally set lower thresholds to leave a safety margin.

Never let a counter **wrap around to previously used values**, even if an API continues returning ciphertext. Actual limits depend on counter formatting and library behavior; do not blindly apply a 32-bit limit to systems incrementing all 128 bits.

### 4.2. Safe IV allocation strategies

| Strategy | Pros | Requirements to guarantee |
| --- | --- | --- |
| **Dedicated DEK per record/message**, fresh IV | Isolates scope and reduces IV collision risk within a key when encrypted only once per DEK. | DEK must be generated securely; each DEK is truly used only for its intended scope; persist sufficient metadata for decryption. |
| **Sequentially allocated nonce/counter under same key** | Provably unique if coordinated properly. | Counter must be durable, atomically allocated across nodes, and protected against reuse after restart/rollback/restore. |
| **Random nonce via CSPRNG** | Simple for bounded workloads. | Never confuse low collision probability with absolute guarantee; evaluate collision odds, total message counts, and key scope. |
| **Node-partitioned nonce space** | Useful when multiple services encrypt concurrently. | Partitioning rules, node IDs, and private counters must never collide during scaling or snapshot restores. |

**IVs do not need to be hidden**: they can usually be stored alongside ciphertext. However, **never use a fixed IV such as 16 zero bytes across multiple messages under one AES key**, never copy an IV from a previous record, and never rely on timestamps alone. For random IVs in Java, use `SecureRandom`, not `Random`.

### 4.3. Why does keystream reuse expose data?

Suppose two plaintexts `P_1` and `P_2` are encrypted with **the same key and the same counter block sequence**, yielding the same keystream `S`:

\[
C_1 = P_1 \oplus S, \qquad C_2 = P_2 \oplus S
\]

Then:

\[
C_1 \oplus C_2 = P_1 \oplus P_2
\]

The keystream cancels out. An attacker can exploit plaintext structure, predictable content, or one known plaintext to deduce substantial information about the other plaintext. **HMAC does not repair confidentiality exposure that already occurred due to nonce/counter collision.**

Note further: the risk also arises if two messages start at different IVs whose **counter block sequences overlap** (for example, one counter advances far enough to collide with the range allocated to another message).

## 5. Raw AES-CTR does not authenticate ciphertext

CTR is **malleable**: flipping bits in ciphertext flips the exact corresponding bits in decrypted plaintext, even when an attacker **does not know the AES key**. If an attacker modifies a ciphertext byte from `C` to `C XOR Δ`, the resulting plaintext becomes `P XOR Δ`.

Therefore, **do not use raw AES-CTR alone for data where an attacker can tamper with ciphertext or metadata**. Protection options:

1. **Prefer AEAD**, such as AES-GCM or ChaCha20-Poly1305 where supported by platform and requirements. AEAD protects confidentiality and integrity via an authenticated tag protocol.
2. When compatibility forces CTR usage, pair with **Encrypt-then-MAC (EtM)**: encrypt with CTR using one key, then compute HMAC over **IV + ciphertext + AAD + version/structure to authenticate** using an independent MAC key. **Verify the tag before decrypting** and reject if invalid.
3. Build unambiguous serialization: when feeding multiple fields into MAC input, use length prefixes or canonical formats so two different sets of metadata cannot yield the same byte string.
4. Add **anti-replay/rollback checks** if an attacker can resubmit an old valid message: MAC/AEAD does not by itself forbid replaying a previously valid message.

```mermaid
flowchart LR
    P["Plaintext"] --> CTR["AES-CTR with K_enc, IV"]
    IV["Fresh IV, unique per K_enc"] --> CTR
    CTR --> C["Ciphertext"]
    C --> MAC["HMAC with K_mac"]
    IV --> MAC
    A["AAD: tenant, recordId, format version"] --> MAC
    MAC --> TAG["Authentication tag"]
    C --> STORAGE["Store/transmit envelope"]
    TAG --> STORAGE
    IV --> STORAGE
    A --> STORAGE
```

**Never use the same key bytes for both AES-CTR and HMAC.** Generate two independent keys or use a KDF such as HKDF with domain-separation labels like `enc`/`mac` from a sufficiently high-entropy root DEK. With KMS, a root DEK can be generated and two child keys derived using a defined, tested format.

**Safe decryption order for EtM:** read metadata → check permissions and scope → compute HMAC over the exact specified bytes → compare tags using a timing-leak-resistant check → only when the tag is valid, perform AES-CTR decryption. Never use plaintext before verification succeeds.

## 6. Java 17 example: AES-CTR combined with HMAC-SHA256

The following code illustrates **one encryption using newly generated keys** and decryption after tag verification. For clarity, each run generates **independent** AES-256 and HMAC-SHA256 keys instead of fetching from KMS. Encrypting **only one message per AES key in this example** avoids counter-sequence reuse under the same key; if a single AES key encrypts multiple messages, the system must enforce controlled IV/counter uniqueness.

```java
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;

public class AesCtrEtmDemo {
    record Envelope(byte[] iv, byte[] ciphertext, byte[] tag) {}

    static byte[] hmac(SecretKey macKey, byte[] aad, byte[] iv, byte[] ct)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(macKey);
        mac.update((byte) 1); // Format version 1
        mac.update(ByteBuffer.allocate(4).putInt(aad.length).array());
        mac.update(aad);
        mac.update(iv); // IV is always 16 bytes in this format
        mac.update(ByteBuffer.allocate(4).putInt(ct.length).array());
        mac.update(ct);
        return mac.doFinal();
    }

    static Envelope encrypt(
            byte[] plaintext, byte[] aad,
            SecretKey encKey, SecretKey macKey, SecureRandom random)
            throws GeneralSecurityException {
        byte[] iv = new byte[16];
        random.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/CTR/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, encKey, new IvParameterSpec(iv));
        byte[] ct = cipher.doFinal(plaintext);
        byte[] tag = hmac(macKey, aad, iv, ct);
        return new Envelope(iv, ct, tag);
    }

    static byte[] decrypt(
            Envelope envelope, byte[] aad,
            SecretKey encKey, SecretKey macKey)
            throws GeneralSecurityException {
        if (envelope.iv().length != 16 || envelope.tag().length != 32) {
            throw new SecurityException("Invalid envelope");
        }
        byte[] expected = hmac(macKey, aad, envelope.iv(), envelope.ciphertext());
        if (!MessageDigest.isEqual(expected, envelope.tag())) {
            throw new SecurityException("Authentication failed");
        }

        Cipher cipher = Cipher.getInstance("AES/CTR/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, encKey, new IvParameterSpec(envelope.iv()));
        return cipher.doFinal(envelope.ciphertext());
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        KeyGenerator aesGenerator = KeyGenerator.getInstance("AES");
        aesGenerator.init(256, random);
        SecretKey encKey = aesGenerator.generateKey();

        byte[] macSecret = new byte[32];
        random.nextBytes(macSecret);
        SecretKey macKey = new SecretKeySpec(macSecret, "HmacSHA256");

        byte[] plaintext = "Hồ sơ thanh toán nội bộ".getBytes(StandardCharsets.UTF_8);
        byte[] aad = "schema=v1|tenant=t42|record=r7"
                .getBytes(StandardCharsets.UTF_8);

        Envelope envelope = encrypt(plaintext, aad, encKey, macKey, random);
        byte[] recovered = decrypt(envelope, aad, encKey, macKey);
        System.out.println(new String(recovered, StandardCharsets.UTF_8));

        // Intentionally modify ciphertext: HMAC must reject before CTR decrypt.
        byte[] tampered = envelope.ciphertext().clone();
        tampered[0] ^= 0x01;
        try {
            decrypt(new Envelope(envelope.iv(), tampered, envelope.tag()),
                    aad, encKey, macKey);
            throw new AssertionError("Tampering was not detected");
        } catch (SecurityException expected) {
            System.out.println("Tampered ciphertext rejected");
        }
    }
}
```

The program uses `AES/CTR/NoPadding` with `HmacSHA256` and protects IV, AAD, and ciphertext in the tag. Flipping one bit in ciphertext causes HMAC verification to fail **before returning plaintext**.

This is an **educational example**, not a complete library layer. Real applications need proper serialization and data size limits (including overflow checks when handling lengths), defensive copying of byte arrays against unintended mutation, clearing secrets in memory where practical, per-key unique IV management, avoiding logging plaintext/secrets, and a key storage/recovery strategy. The `Envelope` record in the example holds references to mutable byte arrays; production code should copy and guard data needing immutability. The example also does not address streaming, distribution, or backups.

When encrypting multiple records, **do not keep one AES key and call `encrypt` indefinitely with random IVs without assessing collision risk and volume limits**. Either allocate a fresh DEK per record wrapped by KMS, or use a provably non-repeating IV/counter allocator.

## 7. AES-CTR in KMS/HSM and envelope encryption architectures

A system can store CTR-encrypted data using a **Data Encryption Key (DEK)**, while a **Key Encryption Key (KEK)** wraps the DEK in **envelope encryption**. KMS/HSM handles KEK management, authorization for DEK creation/unwrapping, rotation, and auditing; the application executes AES-CTR and HMAC within a protected runtime, or uses provider cryptographic APIs if suitable.

Illustrative flow when each record has its own root DEK:

```mermaid
sequenceDiagram
    participant S as Application Service
    participant KMS as KMS/HSM
    participant DB as Storage
    S->>KMS: GenerateDataKey(KEK, encryptionContext)
    KMS-->>S: Plaintext rootDEK + wrappedRootDEK + key metadata
    S->>S: HKDF(rootDEK) -> independent K_enc, K_mac by purpose
    S->>S: AES-CTR encrypt with fresh IV
    S->>S: HMAC(AAD, IV, ciphertext)
    S->>DB: ciphertext, IV, tag, wrappedRootDEK, schema
    Note over S: Minimize lifetime of rootDEK and child keys in memory
    S->>DB: Read envelope and verify application permissions
    DB-->>S: Metadata + wrappedRootDEK + ciphertext
    S->>KMS: Decrypt/Unwrap(wrappedRootDEK, context)
    KMS-->>S: rootDEK if policy allows
    S->>S: Re-derive K_enc/K_mac; verify HMAC
    S->>S: Perform AES-CTR decrypt only if HMAC is valid
```

Metadata should include **protocol format/version, key ID or KEK reference when needed, wrapped DEK, IV, algorithm, tag, and AAD info**. Some KMSs embed key info inside the wrapped DEK; key selection on unwrap must follow the provider's API. HKDF requires consistent `salt`/`info` and encoding; if salt varies per record, persist it to re-derive child keys.

Operational principles:

- **Key separation:** KEK wraps DEKs; `K_enc` only does CTR encryption, `K_mac` only does HMAC. Never use one key for all purposes.
- **Authorization:** writing workloads can call DEK-issuance APIs; reading workloads need unwrap/decrypt permissions; policy updates and KEK destruction belong to separate roles.
- **AAD and scope:** include `tenantId`, `recordId`, data type, and version in authenticated data via an unambiguous format. Beyond HMAC, KMS can enforce `encryptionContext` during DEK generation/unwrapping.
- **Auditing:** record who called KMS, which key ID/version, which operation, when, and outcome; never log plaintext, plaintext DEKs, child keys, or tags/IVs unnecessarily.
- **Availability:** if KMS is unavailable, unwrapping may fail; caching policies must restrict duration and scope without broadening permissions or storing DEKs indefinitely.

### 7.1. Rotating KEKs and rotating DEKs are not the same

| Scenario | Common handling | Impact on CTR ciphertext |
| --- | --- | --- |
| **Scheduled KEK rotation** | KMS rewraps the same root DEK under the new KEK version (*rewrap*) if policy allows. | No need to re-encrypt ciphertext if root DEK and child keys stay unchanged; update metadata/wrapped DEK properly. |
| **Replacing root DEK due to compromise or end of lifecycle** | Generate new DEK, derive new child keys, and re-encrypt + generate new HMAC tag (*re-encrypt*). | Must reprocess ciphertext; rewrapping alone does not invalidate a leaked DEK. |
| **Suspected IV/counter collision** | Isolate ciphertexts under the same key, assess exposure; re-encrypt with a new key and fresh IVs. | A valid HMAC does not prove plaintext remained confidential. |
| **Destroying old KEK** | Check live data, backups, and wrapped DEKs still depending on that KEK. | Deleting too early can render data undecryptable. |

If policy requires protecting/checking KEK metadata during rewrap, remember to **update the corresponding authentication tag** or use a separate metadata protection mechanism; designs should not accidentally bind a mutable KEK reference into immutable ciphertext AAD and expect rewrapping to be completely transparent.

## 8. Comparing AES-CTR with other modes

| Criterion | AES-CTR | AES-GCM | AES-CBC |
| --- | --- | --- | --- |
| Encryption style | Keystream XOR plaintext | CTR-style keystream combined with GCM authentication | Chained dependent blocks |
| Ciphertext length | Equal to plaintext, no padding needed | Usually equal to plaintext, plus tag and nonce metadata | Usually requires padding if plaintext is not block-aligned |
| Integrity | **Not built in** | **Has AEAD tag** when used and verified properly | **Not built in**; requires safe MAC mechanism |
| Nonce/IV | Must avoid repeating counter blocks under same key | Nonce must be unique per key; reuse has severe consequences | Random/unpredictable IV per safe CBC rules |
| Parallelism / random access | Good; chunk authentication requires extra design | Efficiently parallelizable; chunk authentication must follow proper protocol | Encryption is chained sequentially, limited random access |
| When to use | CTR protocol compatibility, with properly designed EtM | **Usually the sensible default** for authenticated application data encryption | Legacy compatibility or protocols specifically requiring CBC with proper MAC |

This table states only high-level properties. Real choices must weigh key management, IV/nonce handling, ciphertext length, library capabilities, and tampering risk. If APIs already support AES-GCM well and no special constraint applies, building custom CTR + HMAC is usually unnecessary.

## 9. Design scenario: encrypting data slices in object storage

A document management service stores large files on object storage. The team selects CTR to read file slices without decrypting the entire file. Security requirements to address:

1. **Split file into independent chunks:** each chunk has its own `chunkIndex`, per-key non-repeating IV/counter, ciphertext, and authentication tag, or uses a distinct DEK per chunk.
2. **AAD binding:** at minimum include tenant, file ID, chunk index, version, and agreed size or format. This prevents chunk swapping across files/tenants.
3. **Authenticate before use:** verify the read chunk's tag rather than CTR-decrypting and immediately returning unauthenticated data to the user.
4. **Anti-rollback:** a valid HMAC alone does not prevent an attacker from replacing an entire chunk with a previously valid older version. Require a versioned metadata manifest, consistency controls, and system anti-replay/rollback checks.
5. **Key management and recovery:** store wrapped DEK, key reference, format version, and info needed to decrypt after KEK rotation. Test backups and recovery workflows.
6. **Authorization and monitoring:** only workloads authorized for the tenant/file may unwrap; audit anomalous access/decryption calls.

Unless technical constraints mandate CTR, a **chunked AEAD design** is generally easier to evaluate for security than layering custom CTR + HMAC. Either way, ensure no nonce collisions across the entire key lifetime, including under concurrent multi-node processing.

## 10. Common mistakes

| Mistake | Impact | Prevention |
| --- | --- | --- |
| Using **the same AES key and IV** for two records. | Keystream reuse; XORing two ciphertexts reveals relationship between plaintexts. | Per-message DEK or per-key unique IV/counter allocation with collision controls. |
| Using an all-zero fixed IV across encryptions with the same key. | Keystream repeats from the first block. | Never reuse counter blocks; never rely solely on `Random` or timestamps. |
| Letting counter exceed its allocated range, wrap around, or overlap another range. | Keystream repeats within a message or across messages. | Enforce block limits and validate before processing; partition counter ranges among workers. |
| Using raw AES-CTR to store data exposed to tampering. | Bit-flipping alters plaintext silently without errors. | AES-GCM or CTR + EtM with a separate HMAC key; verify tag before decryption. |
| Using **one key byte array** for both AES-CTR and HMAC. | No domain separation, hard to reason about key security. | Generate independent keys or derive via HKDF with distinct labels. |
| Computing MAC over ciphertext only, omitting IV/AAD/metadata. | Attacker can alter unauthenticated fields to change plaintext meaning. | MAC all security-relevant fields using an unambiguous format. |
| Skipping tag checks or returning plaintext before verification. | Tampered data enters business processing. | Fail closed; verify MAC/tag before using plaintext. |
| Rotating only KEK after DEK exposure. | Anyone holding the DEK can still decrypt matching ciphertexts. | Generate a new DEK, re-encrypt, and assess exposure scope. |
| Omitting IV/version metadata from ciphertext. | Unable to decrypt after system upgrades or provider changes. | Write an envelope with version, IV, keyRef, wrapped DEK, algorithm, tag, and AAD format. |
| Assuming HMAC prevents replaying old messages. | Old messages with valid MACs are still accepted again. | Attach versions, sequence/timestamps/business nonces, and replay checks. |

## 11. Checklist before using AES-CTR

1. **Rationale for CTR:** is there a specific requirement for interoperability, random access, or platform? Would AEAD like AES-GCM be safer and simpler?
2. **Keys:** is the AES key generated by CSPRNG/KMS, managed for its dedicated purpose, and of policy-approved length?
3. **Counter block:** are the 128-bit format, nonce/counter layout, byte order, increment rule, and length limits specified?
4. **Uniqueness:** is non-repeating counter-block behavior guaranteed per key across all instances, restarts, and backups?
5. **Authentication:** are IV, ciphertext, AAD, and sensitive metadata protected by AEAD or Encrypt-then-MAC with a separate MAC key?
6. **Error handling:** does the system reject modified ciphertext and avoid returning plaintext before verification succeeds?
7. **Envelope:** are key reference, wrapped DEK, IV, tag, format version, and key-derivation info stored to read historical data?
8. **IAM/KMS:** do workloads have least privilege, separation of rotation/deletion duties from decryption, and auditing?
9. **Rotation:** is it clear when KEK rewrap suffices versus when generating a new DEK and re-encrypting is required?
10. **Recovery/destruction:** has reading backup data been tested and all key copies inventoried before destruction?

## 12. Self-check questions

1. Why does AES-CTR use the **AES encryption** primitive in both encryption and decryption directions? What is the role of XOR?
2. How many counter blocks does a 37-byte plaintext require? How many bytes long is the ciphertext if using raw CTR?
3. What happens if two ciphertexts use the same key and IV? Why can `C1 XOR C2 = P1 XOR P2` be computed?
4. Why can an attacker alter decrypted plaintext when CTR lacks authentication? In what order must Encrypt-then-MAC verify?
5. In an envelope encryption design, when is only rewrapping the root DEK sufficient and when must data be re-encrypted?
6. If a file can be read in chunks using CTR, can whole-file or per-chunk authentication be skipped? Why or why not?
7. What must a system using a 32-bit counter in a 96+32 IV layout control when handling large data or after a worker restarts?

**Key takeaway:** AES-CTR is a fast, highly parallelizable symmetric encryption mode that requires no padding, but its security depends critically on **non-repeating counter blocks under the same key**. CTR by itself **does not protect integrity**. When designing long-term data protection systems, prefer AEAD or pair CTR with a safe authentication scheme while managing DEKs/KEKs, access control, auditing, rotation, and recoverability across the full key lifecycle.
