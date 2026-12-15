# Never Reuse a Nonce with the Same Key

## 1. The Core Rule

In modern **AEAD (Authenticated Encryption with Associated Data)** encryption, a nonce/IV must be generated according to the algorithm's exact requirements. For popular algorithms such as **AES-GCM** and **ChaCha20-Poly1305**, the critical rule is:

> **Never reuse the same nonce with the same encryption key for two different encryption operations.**

More precisely, every invocation of an AEAD encryption operation using a specific key must have a valid nonce that is unique across all encryptions that have ever used that key, as required by the algorithm. That scope is not limited to a single method, a single `Cipher` object, a single thread, or a single process. If multiple servers, workers, regions, or services share the same key material, all of them must coordinate so they never produce duplicate nonces.

Example:

```text
Key K + Nonce N  -> Encrypt(message A)   OK
Key K + Nonce N  -> Encrypt(message B)   UNSAFE

Key K + Nonce N1 -> Encrypt(message A)   OK
Key K + Nonce N2 -> Encrypt(message B)   OK, if N1 != N2
Key K2 + Nonce N -> Encrypt(message C)   A new nonce space if K2 is genuinely a different key
```

The nonce **does not need to be secret**. It is normally stored or transmitted alongside the ciphertext so the receiver can decrypt. What must be protected is **uniqueness per key**, not hiding the nonce.

This rule is especially critical for AES-GCM and ChaCha20-Poly1305. Other algorithms have their own IV/nonce requirements; do not generalize that every encryption mode follows the exact same rule. The sections below focus on modern AEAD modes and currently supported Java APIs.

This lesson belongs to the parent topic **"Application Cryptography"**, with the direct topic **"Never reuse a nonce with the same key"**. It covers consequences of violations, nonce generation methods, counter management in concurrent/distributed systems, restarts and data recovery, key rotation, storing nonces alongside ciphertexts, and a runnable Java 17+ example.

## 2. Distinguishing Key, Nonce/IV, Plaintext, Ciphertext, and AAD

An AEAD call typically involves these components:

| Component | Role | Needs Secrecy? |
| --- | --- | --- |
| Key | Secret used to encrypt and authenticate | **Yes** |
| Nonce/IV | Parameter distinguishing each encryption, must satisfy algorithm requirements | Usually **no** |
| Plaintext | Original data to protect | Depends on data |
| Ciphertext | Encrypted data, usually with authentication tag | Does not need secrecy to decrypt, but integrity must be protected |
| AAD | Auxiliary data authenticated without encryption | Not necessarily secret |
| Authentication tag | Proof authenticating ciphertext and AAD | Does not need secrecy, but must be verified |

`Nonce` stands for *number used once*. For AES-GCM, Java documentation often calls this parameter **IV (Initialization Vector)**. In the context of GCM, the two names usually refer to the same input parameter. For ChaCha20-Poly1305, the RFC standard calls it a nonce.

**Do not confuse a nonce with a key:** a nonce is not a password, not a secret key, and cannot substitute for protecting the key. An attacker can see the nonce and still be unable to decrypt the ciphertext if the key and algorithm are properly managed.

### 2.1. The Nonce Must Accompany the Ciphertext for Decryption

When encrypting, the receiver needs to know the exact nonce that was used:

```text
Encrypt:
  key + fresh nonce + plaintext + AAD
                 |
                 v
       ciphertext + authentication tag

Stored / transmitted envelope:
  algorithm/version + key identifier + nonce + ciphertext/tag + needed metadata

Decrypt:
  same key + stored nonce + same AAD + ciphertext/tag
                 |
                 v
       plaintext only after authentication succeeds
```

Reusing the nonce to **decrypt that exact corresponding ciphertext** is normal and necessary. The prohibition against reuse applies to **new encryption operations** with the same key. Do not confuse "decryption reusing the nonce from the envelope" with "encrypting again using an old nonce."

### 2.2. AAD Is Different from a Nonce

AAD can be a record type, tenant ID, schema version, or metadata that needs authentication without encryption. For example:

```java
cipher.updateAAD("record-type:v1".getBytes(StandardCharsets.UTF_8));
```

AAD is authenticated alongside the ciphertext. Changing the AAD **does not make an old nonce safe to encrypt with again**. The key/nonce pair must still be unique per AEAD requirements.

## 3. Why Is Nonce Reuse Dangerous?

A nonce is not a decorative value. AEAD algorithms use it to derive per-message cryptographic state. Reusing the same nonce with the same key breaks the assumptions the algorithm relies on.

### 3.1. Consequences for AES-GCM

AES-GCM combines counter-mode encryption with GHASH authentication. When the same key and IV are reused:

- The counter keystream can repeat. Two ciphertexts stand in a direct XOR relationship to their two corresponding plaintexts; if one plaintext is known or guessed, an attacker can deduce the corresponding portion of the other plaintext.
- The GHASH authentication mechanism is placed under nonce-reuse conditions prohibited by its design. Relationships between authentication tags can leak information about the authentication key and open the door to tag forgery.
- The consequence can be **loss of confidentiality and loss of integrity/authenticity**, not merely two identical ciphertexts.

Therefore, duplicate nonces in AES-GCM must be treated as a serious security incident. Do not continue encrypting under the same key hoping the tag still protects the data.

### 3.2. Consequences for ChaCha20-Poly1305

ChaCha20-Poly1305 derives a one-time Poly1305 key from the key and nonce. When a key/nonce pair is reused:

- The ChaCha20 keystream repeats, exposing relationships between plaintexts.
- The Poly1305 one-time key is also reused, breaking the MAC's authentication assumption.
- An attacker may gain the ability to forge messages or tags, depending on the observed data.

RFC 8439 requires a distinct nonce for each AEAD invocation with the same key; it also recommends using a counter and explicitly states nonces should not be generated randomly in the ChaCha20/Poly1305 construction it describes.

### 3.3. Changing Plaintext or AAD Does Not Solve Nonce Reuse

None of the following fixes the bug:

- Encrypting a different plaintext while reusing the nonce.
- Using different AAD while keeping the old nonce.
- Changing the filename or record ID without changing the nonce.
- Creating a new `Cipher` object while passing the same key and nonce.
- Running in a different thread or on a different server without a separate nonce namespace.

What matters is the **key material and nonce pair of each encryption operation**, not variable names or code location.

### 3.4. Duplicate Nonces Do Not Always Produce Identical Ciphertexts

If the plaintext differs, the ciphertext may differ; if the AAD differs, the tag may differ. That **does not prove safety**. The risk lies in reusing the underlying cryptographic state, not solely in whether the outputs look identical.

## 4. "Same Key" Scope Must Be Understood System-Wide

A common mistake is ensuring nonces do not repeat within a single object or a single process and assuming that is enough. The actual scope is broader.

The nonce must be unique across **all encryptions using the same key material**, including:

- Multiple calls to a method in the same thread.
- Multiple threads sharing a key.
- Multiple service instances inside the same JVM.
- Multiple processes/containers/VMs/workers.
- Multiple regions or clusters.
- Batch jobs, scheduled jobs, and API requests sharing the key.
- Old and new deployments running concurrently during rolling deployments.
- Systems restored from backups/snapshots that continue using the old key.

If two key aliases in KMS actually reference the **same key bytes**, they belong to the same nonce domain. Renaming an alias or key identifier does not automatically create a new key.

### 4.1. Key Scope by Algorithm and Purpose

If an application uses multiple algorithms or protocols, create separate keys per purpose/algorithm using a vetted key-management/KDF design. Do not take one raw key and arbitrarily reuse it across multiple protocols with unrelated nonce allocators.

### 4.2. Nonce Uniqueness Is an Encryption Requirement, Not Replay Protection

An attacker can re-send **an old valid ciphertext** without generating a new nonce. Nonce uniqueness does not automatically prevent replay. If business requirements call for replay protection, add a message ID/sequence number, verified timestamp, and protocol-level anti-replay state. Do not confuse these two goals.

## 5. Specific Requirements of AES-GCM

NIST SP 800-38D defines GCM and requires IVs to be unique per key. It recommends implementations support **96-bit (12-byte)** IVs for compatibility, efficiency, and simplicity.

Common application values:

- IV/nonce: **12 bytes**.
- Authentication tag: **128 bits (16 bytes)**.
- Java transformation: `AES/GCM/NoPadding`.
- Java parameter object: `GCMParameterSpec(128, iv)`.
- Random source if using a random construction: `SecureRandom`.

Do not replace the 12-byte nonce with a short arbitrary string, timestamp counter, truncated UUID, or fixed value. If a provider/standard permits other IV lengths, use them only under documented constructions and limits; 12 bytes is the common NIST-recommended choice.

### 5.1. Random IV Limits Under NIST

NIST SP 800-38D describes two IV construction categories: **deterministic** and **RBG-based (random-bit-generator-based)**. When using a construction based on random bits, the standard caps total GCM invocations with the same key; in the published SP 800-38D specification, the total limit is at most **2^32 invocations for a single key**, counted across all relevant instances per the standard's rules.

This is an **upper bound per construction**, not a default operational target. The system must comply with all constraints on IV length, IV generation method, invocation count, data size, and key policy—not just count nonces within a single JVM.

NIST has announced that SP 800-38D will be revised; when deploying new systems or needing standards compliance, check the latest official edition and organizational regulations at deployment time.

### 5.2. Random 96-Bit Nonces Do Not Provide an Absolute Mathematical Guarantee

`SecureRandom` produces unpredictable output suitable for security purposes. However, when drawing random 96-bit strings, there remains a mathematical probability of collision. The probability grows with the number of generations (birthday bound), approximately:

```text
P(collision) ≈ q * (q - 1) / 2^97
```

where `q` is the number of random IVs generated under the same key, in the regime where the probability is still small.

Therefore:
- Use `SecureRandom` instead of `Random`, `ThreadLocalRandom`, or `Math.random`.
- Count/cap encryptions according to NIST requirements and policy.
- Account for all instances sharing the key.
- If the system requires deterministic uniqueness, use a properly designed and durably persisted counter/allocator.
- Do not treat a test run that "generated 10,000 distinct nonces" as proof that future runs will never collide.

## 6. Specific Requirements of ChaCha20-Poly1305

RFC 8439 defines AEAD ChaCha20-Poly1305 with:

- 256-bit key.
- **96-bit (12-byte)** nonce.
- The nonce must differ on every invocation with the same key.
- A counter is an appropriate implementation approach to ensure uniqueness; when multiple senders share a key, the nonce space must be partitioned among senders.

RFC 8439 describes nonce construction in a **non-random** manner; use a deterministic counter/namespace and ensure it never resets. Therefore, do not mechanically apply the "random IV with `SecureRandom`" guidance from the AES-GCM example to ChaCha20-Poly1305.

One partitioning approach described by the RFC reserves the leading portion of the nonce for a unique sender identifier and the remainder for a counter. Exact partitioning must follow the protocol and key scope; do not invent an ad-hoc nonce layout not agreed upon across senders.

## 7. Two Common Nonce Generation Strategies

No single strategy fits every algorithm. Choose based on the AEAD specification and system architecture.

| Strategy | Characteristics | Mandatory Conditions |
| --- | --- | --- |
| Random CSPRNG | Generates fresh IV via `SecureRandom`; commonly used for AES-GCM | Follows RBG construction, NIST limits; collision remains probabilistic |
| Deterministic counter | Combines namespace/fixed field with counter | Counter never repeats, synchronized, and durably persisted across restarts/restores |
| Per-node/per-sender namespace | Each sender gets a distinct nonce region with an internal counter | Namespaces do not collide within key scope; controlled allocation |
| Per-purpose derived key | Each instance/purpose has its own safely derived key | Proper KDF and context separation; never share the same raw key |

### 7.1. Random Nonce for AES-GCM

Pattern:

```java
byte[] nonce = new byte[12];
SecureRandom random = new SecureRandom();
random.nextBytes(nonce);

GCMParameterSpec parameters =
        new GCMParameterSpec(128, nonce);
```

This generates a random 96-bit IV for AES-GCM. Every encryption must obtain a fresh nonce. Do not generate one nonce at service startup and reuse it across all records.

**Important:** random does not mean guaranteed collision-free. Manage encryption counts according to GCM RBG-based limits across all instances using the key.

### 7.2. Deterministic Counter Nonce

A deterministic nonce can be formed as:

```text
nonce = fixed_namespace || invocation_counter
```

Where:
- `fixed_namespace` identifies an instance/sender/context uniquely allocated under the key.
- `invocation_counter` increments monotonically for each encryption by that instance.
- Concatenating both parts produces the exact nonce length of the algorithm.
- Never assign the same namespace to two senders sharing a key.
- The counter must be durably persisted and never revert to 0 after restart.

This is a conceptual model. For AES-GCM, follow IV construction in NIST SP 800-38D; for ChaCha20-Poly1305, follow RFC 8439. Do not treat arbitrary byte concatenation as a standard construction.

### 7.3. `AtomicLong` Only Solves Concurrency Within One JVM

`AtomicLong.getAndIncrement()` can hand out distinct counters to multiple threads within the **same process**. It does not guarantee that:
- Another process is not using the same counter.
- A new container does not start again from 0.
- A backup/restore does not roll the counter backward.
- Two regions do not allocate the same namespace.
- A key shared across multiple services shares a common allocator.

Thus, `AtomicLong` can be a component of a local allocator, but it is not a complete uniqueness solution for distributed systems.

## 8. Counters Must Outlive the Process

Nonce reuse frequently happens after operational events:

### 8.1. Application Restart

A process uses counters 0, 1, 2, 3 and stops. The new process restarts the counter from 0 while still using the same key. It will reuse old nonces.

**Solution:** persist the counter durably or allocate a guaranteed-unique new namespace for the new process. Do not reset the counter merely because the service restarted.

### 8.2. Two Instances Running Concurrently

Two pods sharing a key and both initializing counter 0 will produce duplicate nonces on their very first encryption.

**Solution:** use a centralized/atomic allocator, lease disjoint counter ranges, unique sender namespaces, or separate per-instance keys via a vetted key derivation design.

### 8.3. Restoring from Backup/Snapshot

A counter can be rolled back to an older state while the key remains unchanged. This is dangerous because the application may appear to run normally after restore while generating nonces that collide with messages encrypted before the backup.

**Solution:** after a rollback where you cannot prove the counter remains strictly above all previously used values, **stop encrypting with that key and switch to a new key** or assign a guaranteed-unused nonce namespace.

### 8.4. Pre-Allocating Counter Ranges

A distributed design can allocate disjoint ranges to each worker:

```text
Worker A: [0, 1_000_000)
Worker B: [1_000_000, 2_000_000)
Worker C: [2_000_000, 3_000_000)
```

Ranges must be **durably recorded before use** and must never be reassigned to another worker unless it is proven the previous worker used zero counters from that range. If a worker crashes, treat the unused portion of its range as consumed; wasting nonces is safer than reusing them.

### 8.5. Do Not Use Time as a Unique Nonce

Patterns like `System.currentTimeMillis()` or timestamp concatenated with process ID do not guarantee uniqueness:
- Two messages can be encrypted in the same tick.
- Clocks can jump backward on NTP adjustments or VM restores.
- Two machines can share clocks and IDs.
- Timestamp precision may be coarser than throughput.
- The system clock is not an atomic sequence allocator.

A timestamp can be part of metadata, but it does not replace a nonce allocator with a clear uniqueness contract.

## 9. Key Rotation and a New Nonce Scope

Nonce uniqueness is tied to the **actual key material**.

- When a genuinely independent new key is created, the nonce space can start fresh according to the chosen construction.
- If only a key alias/version label changes while the key bytes remain identical, it is still the same key and the nonce must not be reset.
- If an old key is still used to encrypt in one service, every other service must continue avoiding nonce collisions with it.
- Once an old key transitions to decrypt-only, it must not be used to encrypt again.
- If a counter/namespace cannot be safely recovered after an incident, the safe option is to generate a new key per key management procedures.

Key rotation must update metadata so decryption knows which key version produced a ciphertext. Do not put secret keys in the envelope. Store a non-sensitive key identifier, nonce, and ciphertext/tag.

### 9.1. Do Not Rotate Keys by Renaming

A rename/alias operation in KMS does not necessarily create new key bytes. Before resetting a counter, verify that it is genuinely new key material.

### 9.2. Do Not Derive Keys via String Concatenation

If each sender needs its own key, use a standard KDF with carefully designed context separation (such as HKDF per RFC 5869 or a key management library mechanism). Do not write a custom KDF, use ad-hoc concatenated hashes, or store master keys in source code.

## 10. Handling Retries and Mid-Operation Failures

Each new encryption attempt requires a new nonce. If an encryption attempt already allocated a nonce and then failed, the safe approach is to **mark that nonce as consumed**. Do not return the nonce to a pool for reuse because it is hard to know how far the provider or pipeline got with it.

If the application retries the same plaintext:
- It may re-encrypt using a fresh nonce.
- Never re-encrypt with the old nonce just because the previous attempt timed out or returned no response.
- If the first ciphertext may already have been sent/saved and only the ACK was lost, prefer retrying **re-sending the already-created envelope/ciphertext** if the protocol allows; do not perform a new encryption with the same nonce.

This is the distinction between transport retry and encryption retry. **Re-sending the same valid ciphertext** is not a new encryption operation. Generating a new ciphertext requires a new nonce.

## 11. Storing and Transmitting Nonces Properly

A practical envelope may include:

```text
format_version
algorithm_id
key_id
nonce_or_iv
ciphertext_and_authentication_tag
authenticated_metadata (if required by the protocol)
```

With AES-GCM in Java JCA, `Cipher.doFinal()` returns ciphertext together with the authentication tag per provider output. Store all of those bytes alongside the nonce. Do not strip the tag, omit the nonce, or store only the ciphertext hoping decryption can infer the IV.

### 11.1. Nonces Do Not Need Encryption

The nonce can usually sit alongside the ciphertext as raw bytes. The receiver needs to read the nonce before initializing the decryption `Cipher`. Protect envelope integrity via the AEAD tag and protocol format; if a metadata field needs authentication, include it in AAD.

### 11.2. Authentication Must Complete Before Trusting Plaintext

With AEAD, the tag must be verified. In Java, authentication failures surface at `Cipher.doFinal()` as `AEADBadTagException`. Do not use unauthenticated intermediate plaintext as business data or emit it to clients before tag verification completes.

### 11.3. AAD Must Be Reconstructed Identically

If encryption used AAD, decryption must supply the exact same AAD. For instance, tenant ID, record type, or format version needs consistent canonical encoding. Wrong AAD causes tag verification to fail; it is not a way to legitimize nonce reuse.

## 12. Java JCA: AES-GCM with a Fresh Random Nonce

The Java 17+ example below:
- Generates an ephemeral AES key for the run.
- Uses `SecureRandom` to generate a 96-bit IV for **each encryption**.
- Uses AES-GCM with a 128-bit tag.
- Stores the nonce alongside the ciphertext in an envelope object.
- Supplies the right nonce and AAD on decryption.
- Verifies data round-trip.
- Modifies one ciphertext byte and confirms tag verification fails.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class NonceReuseDemo {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    static final class EncryptedMessage {
        private final byte[] nonce;
        private final byte[] ciphertextAndTag;

        EncryptedMessage(byte[] nonce, byte[] ciphertextAndTag) {
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }

        byte[] nonce() {
            return nonce.clone();
        }

        byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    static final class AesGcm {
        private final SecretKey key;
        private final SecureRandom random;

        AesGcm(SecretKey key, SecureRandom random) {
            this.key = key;
            this.random = random;
        }

        EncryptedMessage encrypt(byte[] plaintext, byte[] aad)
                throws GeneralSecurityException {
            // Every encryption must generate a fresh IV.
            byte[] nonce = new byte[NONCE_BYTES];
            random.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    key,
                    new GCMParameterSpec(TAG_BITS, nonce));

            if (aad != null) {
                cipher.updateAAD(aad);
            }

            byte[] ciphertextAndTag = cipher.doFinal(plaintext);
            return new EncryptedMessage(nonce, ciphertextAndTag);
        }

        byte[] decrypt(EncryptedMessage message, byte[] aad)
                throws GeneralSecurityException {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    key,
                    new GCMParameterSpec(TAG_BITS, message.nonce()));

            if (aad != null) {
                cipher.updateAAD(aad);
            }

            return cipher.doFinal(message.ciphertextAndTag());
        }
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(128, random);
        SecretKey key = generator.generateKey();

        AesGcm gcm = new AesGcm(key, random);
        byte[] aad =
                "record-type:v1".getBytes(StandardCharsets.UTF_8);

        byte[][] plaintexts = {
            "alpha".getBytes(StandardCharsets.UTF_8),
            "beta".getBytes(StandardCharsets.UTF_8),
            "gamma".getBytes(StandardCharsets.UTF_8)
        };

        Set<String> observedNonces = new HashSet<>();
        boolean roundTrip = true;
        EncryptedMessage first = null;

        for (int i = 0; i < plaintexts.length; i++) {
            EncryptedMessage message =
                    gcm.encrypt(plaintexts[i], aad);

            if (first == null) {
                first = message;
            }

            byte[] nonce = message.nonce();
            check(nonce.length == NONCE_BYTES, "nonce length");

            check(
                    observedNonces.add(
                            HexFormat.of().formatHex(nonce)),
                    "nonce repeated in this sample");

            byte[] recovered = gcm.decrypt(message, aad);
            roundTrip &= Arrays.equals(plaintexts[i], recovered);
        }

        check(roundTrip, "round trip");

        byte[] tamperedCiphertext = first.ciphertextAndTag();
        tamperedCiphertext[0] ^= 1;

        EncryptedMessage tampered =
                new EncryptedMessage(
                        first.nonce(), tamperedCiphertext);

        boolean tamperRejected = false;
        try {
            gcm.decrypt(tampered, aad);
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }

        check(tamperRejected, "tampered ciphertext");

        System.out.println("algorithm=AES/GCM/NoPadding");
        System.out.println("nonceBytes=" + NONCE_BYTES);
        System.out.println("tagBits=" + TAG_BITS);
        System.out.println("messagesEncrypted=" + plaintexts.length);
        System.out.println("roundTrip=" + roundTrip);
        System.out.println("uniqueNoncesInSample="
                + (observedNonces.size() == plaintexts.length));
        System.out.println("tamperRejected=" + tamperRejected);
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run with JDK 17+:

```bash
javac NonceReuseDemo.java
java NonceReuseDemo
```

Stdout:

```text
algorithm=AES/GCM/NoPadding
nonceBytes=12
tagBits=128
messagesEncrypted=3
roundTrip=true
uniqueNoncesInSample=true
tamperRejected=true
ALL CHECKS PASSED
```

### 12.1. Explaining the Output

- `nonceBytes=12`: IV is 96 bits per the example configuration.
- `tagBits=128`: 128-bit tag.
- `messagesEncrypted=3`: three independent encryptions, each calling `SecureRandom.nextBytes`.
- `roundTrip=true`: decrypting with the right key, nonce, and AAD recovers plaintext.
- `uniqueNoncesInSample=true`: the three nonces in this run did not collide; this is a small sanity check, **not proof of system-wide uniqueness or a mathematical guarantee**.
- `tamperRejected=true`: modifying ciphertext invalidates the authentication tag, and the provider throws `AEADBadTagException`.
- `ALL CHECKS PASSED`: all assertions in the demo passed.

### 12.2. Intentional Limitations of the Demo

The key in the program is newly generated on each run and no counter is durably persisted. This is a **single-JVM AES-GCM demo**, not a production nonce service for a fixed key across restarts or multiple nodes.

When moving to production, you must explicitly choose random IV construction or deterministic IV construction, per-key usage limits, cross-instance coordination, and where nonces/ciphertexts are stored. Do not copy demo code while ignoring those conditions.

### 12.3. Do Not Reuse a `Cipher` with an Old Nonce

A `Cipher` object can be reinitialized for a new operation, but every encryption under the same key must have a fresh IV. Creating a new `Cipher` object **does not guarantee** a new nonce if the caller still passes an old nonce. In the demo, each operation uses a fresh `Cipher` and fresh nonce for clear lifecycle readability.

## 13. Counter Design for Distributed Systems

If choosing a deterministic nonce, a design typically requires these parts:

```text
per-key nonce allocator
  +-- unique sender/instance namespace
  +-- durable invocation counter
  +-- atomic reservation
  +-- exhaustion limit
  +-- crash/restore policy
  +-- key rotation integration
```

### 13.1. Namespaces Are Allocated, Not Randomly Chosen and Assumed Unique

If two instances independently pick the same prefix, their counters can produce colliding nonces. Namespaces must be allocated or derived via a mechanism designed to avoid collisions within the key's scope.

One option is using a separate key per instance via a KDF with unique context; nonce uniqueness is then managed within each key domain. Key creation and distribution must still follow a vetted key-management design.

### 13.2. Reserve Counter Ranges Before Use

An allocator can lease counter blocks to each worker. The allocated range must be durably recorded **before the worker uses it**. When a process crashes, do not reassign that range merely because part of it may remain unused; wasting counters is safer than reusing them.

### 13.3. Never Wrap Counters

When a counter nears exhaustion:
- Stop issuing nonces under the current key.
- Do not wrap back to 0.
- Do not wipe state to "start fresh."
- Execute key rotation per policy.
- Ensure the new key is genuinely new key material.

### 13.4. Atomic and Durable Are Two Different Properties

`AtomicLong.getAndIncrement()` gives threads distinct values within one process. It does not ensure the counter survives a crash. Database transactions, durable sequences, or a central allocator can provide durability, but you must verify isolation/rollback behavior and ensure snapshot restores cannot rewind the counter.

## 14. What to Do If Nonce Reuse Is Suspected?

Never treat a nonce collision as a harmless display bug. Incident response should include:

1. **Stop new encryptions using the affected key** until the allocator is contained.
2. Identify the encryptions, ciphertexts, and instances that may have reused a key/nonce pair.
3. Inspect nonce logs/metadata if stored; avoid collecting unnecessary sensitive plaintext.
4. Generate and deploy a new key via approved key management.
5. Mark the old key decrypt-only where legacy data must be read; never use it to encrypt again.
6. Assess potential plaintext exposure/tag forgery and notify per organizational security incident procedures.
7. Fix the root cause: allocator, restart/restore, concurrency, key sharing, or key rotation.
8. Add regression tests and telemetry to detect nonce collisions/allocator rollbacks.

**You cannot "fix" an old ciphertext by changing the nonce in metadata.** The nonce must match the encryption operation that generated the ciphertext/tag. To re-secure data, decrypt and re-encrypt with a new key/nonce inside a protected procedure.

## 15. Common Mistakes

### Mistake 1. Creating a fixed IV for all records

For example, `byte[] iv = new byte[12]` and reusing it. An all-zero array is not a fresh nonce. **Fix:** allocate a new nonce for each encryption per the chosen construction.

### Mistake 2. Using the same nonce because the plaintext is identical

Identical plaintext does not make reuse safe. **Fix:** still allocate a fresh nonce for each encryption invocation.

### Mistake 3. Thinking different AAD is enough

AAD does not create a new nonce space. **Fix:** uniqueness still applies per key/nonce.

### Mistake 4. Creating a new `Cipher` while passing the old IV

A new object does not alter cryptographic inputs. **Fix:** every encryption needs a fresh nonce.

### Mistake 5. Using `java.util.Random` or `ThreadLocalRandom`

These RNGs are not CSPRNGs for security purposes. **Fix:** use `SecureRandom` when the algorithm/IV construction permits random generation.

### Mistake 6. Assuming a random 96-bit nonce can never collide

Collision probability remains nonzero. **Fix:** enforce GCM RBG construction limits across all instances sharing the key.

### Mistake 7. Using random nonces for ChaCha20-Poly1305 following a GCM example

RFC 8439 requires unique nonces and describes a counter-based construction, not random generation. **Fix:** follow the RFC/protocol nonce allocator.

### Mistake 8. Using timestamps as nonces

Clocks do not guarantee uniqueness/monotonicity. **Fix:** counter or CSPRNG construction appropriate to the algorithm.

### Mistake 9. Counter resets after restart

The new process can reuse old nonces. **Fix:** durable counter or guaranteed newly allocated namespace.

### Mistake 10. Using `AtomicLong` as a global allocator

`AtomicLong` synchronizes only within one process. **Fix:** coordinate across processes/regions or use per-instance keys with proper KDF design.

### Mistake 11. Backup restore rewinds the counter

The old key stays active while the counter goes backward. **Fix:** do not encrypt with that key unless uniqueness is proven; rotate keys.

### Mistake 12. Giving the same sender ID/prefix to multiple workers

Separate counters still collide when prefixes match. **Fix:** namespaces must be unique under the same key.

### Mistake 13. Retrying encryption with the just-used nonce

May reuse a nonce after timeout/error. **Fix:** burn the allocated nonce; retry encryption with a new nonce or resend the old envelope.

### Mistake 14. Confusing resending ciphertext with re-encrypting

Resending the same envelope retransmits an old result; producing a new ciphertext is a new encryption invocation. **Fix:** separate transport retries from crypto retries.

### Mistake 15. Not storing the nonce with the ciphertext

The receiver cannot recover decryption parameters. **Fix:** envelope includes algorithm/version, key ID, nonce, ciphertext/tag.

### Mistake 16. Keeping the nonce secret while leaving the key unprotected

A nonce does not replace a key. **Fix:** protect the key in KMS/HSM/secret management; the nonce can sit alongside the ciphertext.

### Mistake 17. Counting nonces only within one JVM

Other services may share the key. **Fix:** inventory all producers/instances holding that key material.

### Mistake 18. Renaming an alias and resetting the counter

A different alias may point to the same key bytes. **Fix:** verify genuinely new key material before starting a new nonce space.

### Mistake 19. Rotating keys without storing a key ID in the envelope

Decryption may pick the wrong key or brute-force keys uncontrollably. **Fix:** store a non-sensitive key identifier/version and manage key rotation.

### Mistake 20. Omitting AAD during decryption

Tag verification fails or code inadvertently fails to authenticate protected metadata. **Fix:** reconstruct the exact AAD used at encryption time.

### Mistake 21. Using plaintext before GCM tag verification completes

Intermediate data may be unauthenticated. **Fix:** accept plaintext only after `doFinal` completes successfully.

### Mistake 22. Assuming nonce uniqueness prevents replay

Nonces do not prevent re-sending an old ciphertext. **Fix:** use message ID/sequence state and a separate replay policy.

### Mistake 23. Mixing nonces across algorithms without a protocol

Nonce lengths and requirements differ by algorithm. **Fix:** manage per AEAD algorithm and format version.

### Mistake 24. Sharing one raw key across multiple protocols

A flaw in one protocol's nonce allocator can compromise another. **Fix:** key separation via KDF/context and vetted key management.

### Mistake 25. Checking nonce non-duplication only in a small unit test

A small sample does not prove distributed uniqueness. **Fix:** test allocator restarts/concurrency/ranges and perform operational audits.

### Mistake 26. Having no per-key usage limits

A system may exceed IV construction or algorithm bounds. **Fix:** enforce invocation/data-volume limits and rotation policies.

### Mistake 27. Reusing an old key after losing counter state

You do not know how far the counter was consumed. **Fix:** new key; never guess the old counter.

### Mistake 28. Manually editing the nonce in ciphertext metadata

The tag will no longer match. **Fix:** keep the original nonce; if transformation is needed, decrypt and re-encrypt.

## 16. Practice Exercises and Answers

**Exercise 1.** With AES-GCM, can the same key and same IV be used to encrypt two different plaintexts?

**Answer:** No. The IV must be unique for every encryption under that key.

**Exercise 2.** Does a nonce need to be kept secret like an AES key?

**Answer:** No. The nonce is usually stored/transmitted with the ciphertext; the key is what must remain secret.

**Exercise 3.** When decrypting a ciphertext, do you reuse the nonce from encryption?

**Answer:** Yes. Decryption must use the exact nonce stored with that ciphertext. The forbidden action is reusing a nonce for a **new encryption** under the same key.

**Exercise 4.** Does changing AAD allow reusing a nonce?

**Answer:** No. Different AAD does not fix a key/nonce uniqueness violation.

**Exercise 5.** How many bytes is the AES-GCM IV typically recommended by NIST?

**Answer:** 12 bytes (96 bits).

**Exercise 6.** What does `GCMParameterSpec(128, nonce)` mean?

**Answer:** A 128-bit authentication tag and the IV supplied by the `nonce` array.

**Exercise 7.** Should `new Random()` be used to generate security IVs?

**Answer:** No. Use `SecureRandom` when random IV construction suits the algorithm.

**Exercise 8.** Does a random 96-bit nonce guarantee zero collisions ever?

**Answer:** No. It makes the probability very small; invocation limits and key scope must still be respected.

**Exercise 9.** What global limit does NIST SP 800-38D set for RBG-based IV construction?

**Answer:** The published standard specifies a total of at most 2^32 invocations with a single key across relevant instances; additional detailed conditions also apply.

**Exercise 10.** Can random nonces be used in ChaCha20-Poly1305 following AES-GCM guidance?

**Answer:** You should not. RFC 8439 requires unique nonces and describes deterministic/counter construction, not random generation.

**Exercise 11.** Does `AtomicLong` guarantee uniqueness across two pods?

**Answer:** No. It is only atomic within a single JVM/process.

**Exercise 12.** Can a counter reset after a service restart if the key stays the same?

**Answer:** No. The counter/namespace must continue durably or use a guaranteed newly allocated namespace.

**Exercise 13.** If a backup restore rewinds the counter while the old key is still active, what should you do?

**Answer:** Stop encrypting with that key until uniqueness is proven; usually rotate to a new key.

**Exercise 14.** Do two key aliases backed by the same key bytes share the same nonce domain?

**Answer:** Yes. Different aliases do not create different key material.

**Exercise 15.** Is it acceptable to waste a counter range when a worker crashes?

**Answer:** Yes. Wasting counters is safer than reassigning a range that may have been partially used.

**Exercise 16.** If an encryption times out, can you retry with the same nonce?

**Answer:** No. Use a fresh nonce for a new encryption, or re-send the already-generated envelope/ciphertext if it is strictly a transport retry.

**Exercise 17.** Should the nonce be stored in the DB next to the ciphertext?

**Answer:** Yes, or carried in another envelope structure so decryption receives the right nonce.

**Exercise 18.** Does nonce uniqueness prevent replaying an old ciphertext?

**Answer:** No. Message ID/sequence state and replay detection at the protocol/application layer are required.

**Exercise 19.** If a nonce is repeated while the plaintext is also identical, is it safe?

**Answer:** No. It still violates uniqueness and risks leaking structure or undermining authentication.

**Exercise 20.** What error does GCM tag verification typically report in Java?

**Answer:** `AEADBadTagException` when the authentication tag is invalid, such as ciphertext/AAD/nonce/key mismatch or data tampering.

**Exercise 21.** Can changing AAD recover a ciphertext encrypted with a duplicate nonce?

**Answer:** No. AAD does not fix nonce reuse.

**Exercise 22.** Is creating a new `Cipher` object each time enough to avoid nonce reuse?

**Answer:** No, if the code still passes the same key and nonce. A proper nonce allocator is required.

**Exercise 23.** If a genuinely independent new key is created, can the nonce counter start over?

**Answer:** Yes, within the new key's nonce domain, according to the construction and key-management policy. Renaming an alias for the same bytes does not count.

**Exercise 24.** Do a 12-byte GCM IV and a 12-byte ChaCha20-Poly1305 nonce mean the two algorithms can share an arbitrary nonce allocator?

**Answer:** No. They have distinct construction rules; manage them separately by algorithm/protocol and key separation.

**Exercise 25.** In the Java demo, why is `nonce` cloned when stored in `EncryptedMessage`?

**Answer:** To prevent the caller from mutating the byte array after creating the envelope, which would make the decryption nonce differ from the encryption nonce.

## 17. Production Checklist

- [ ] Identify the specific AEAD algorithm and exact nonce/IV requirements from its standard.
- [ ] For AES-GCM, use a valid IV construction; 96-bit is the common NIST recommendation.
- [ ] For ChaCha20-Poly1305 per RFC 8439, use a unique 96-bit nonce and proper counter/deterministic allocation.
- [ ] Do not apply GCM's random-IV strategy to ChaCha20-Poly1305.
- [ ] Every encryption under the same key gets a fresh nonce per contract.
- [ ] Account for uniqueness across all threads/processes/instances/regions sharing the key material.
- [ ] Do not treat different aliases/key IDs as different keys if the raw bytes are identical.
- [ ] If using random GCM IVs, use `SecureRandom` and enforce NIST RBG-based limits across the entire key scope.
- [ ] Never use `Random`, `ThreadLocalRandom`, `Math.random`, timestamps, or fixed nonces in place of a valid construction.
- [ ] If using counters, ensure a unique namespace, atomic counter, and durable persistence.
- [ ] Counters never reset on restart, deploy, failover, backup restore, or rollback.
- [ ] Ranges leased to workers are treated as consumed unless unused portions are strictly proven.
- [ ] Enforce an exhaustion policy; never wrap counters.
- [ ] Each key rotation creates genuinely new key material; old keys become decrypt-only if needed.
- [ ] Separate keys per algorithm/purpose via standard key management/KDF, not custom designs.
- [ ] Every encryption retry uses a new nonce; transport retries may resend the old envelope.
- [ ] Store the nonce alongside ciphertext/tag and key identifier/version.
- [ ] Canonicalize AAD and reconstruct it identically during decryption.
- [ ] Accept plaintext only after authentication tag verification succeeds.
- [ ] Implement separate replay protection if the protocol requires defense against ciphertext replay.
- [ ] Emit telemetry on invocation counts, allocator state, key version, and exhaustion; never log sensitive keys/plaintext.
- [ ] Unit/integration tests cover concurrency, restarts, multi-process allocation, range reservation, rollback, and key rotation.
- [ ] If nonce reuse is suspected, halt encryption with the affected key, investigate, and rotate per incident procedures.
- [ ] Never alter nonce metadata of already-created ciphertexts; if changes are needed, decrypt and re-encrypt.

## 18. Standards and Current References

1. [NIST SP 800-38D — Galois/Counter Mode (GCM) and GMAC: IV uniqueness, 96-bit recommendation, deterministic/RBG constructions, and limits](https://csrc.nist.gov/pubs/sp/800/38/d/final)
2. [NIST SP 800-38D, Appendix A — Importance of the Uniqueness Requirement on IVs](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=51288)
3. [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols: 96-bit nonce and uniqueness-per-key requirement](https://datatracker.ietf.org/doc/rfc8439/)
4. [Oracle Java SE 26 — Java Cryptography Architecture Reference Guide: `AES/GCM/NoPadding`, AAD, and no key/IV reuse](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html)
5. [Oracle Java SE 26 — Cipher: cipher initialization, parameter generation, and IV retrieval](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html)
6. [Oracle Java SE 26 — GCMParameterSpec: IV and authentication tag length](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html)
7. [Oracle Java SE 26 — SecureRandom: cryptographically strong random number generator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html)
8. [Oracle Java SE 26 — AEADBadTagException: tag verification error](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/AEADBadTagException.html)
9. [OWASP Cryptographic Storage Cheat Sheet: authenticated encryption, secure randomness, IV/nonce handling, and key rotation](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
10. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF): context-separated key derivation](https://datatracker.ietf.org/doc/html/rfc5869)

**Final takeaway:** A nonce is not secret, but **it must never be reused with the same key in AEAD encryptions requiring uniqueness**. The verification scope is the entire system using that key material. For AES-GCM, a random 96-bit IV via `SecureRandom` is a common construction, yet carries collision probability and invocation limits; a deterministic allocator must preserve uniqueness across threads, processes, restarts, and restores. For ChaCha20-Poly1305, follow RFC 8439 using unique/counter nonces rather than GCM's random-IV recipe. Whenever you cannot prove a nonce allocator continues from a safe state, stop encrypting with the old key and transition to a new key per key management procedures.
