# Authenticity Checks When Detecting Intentional Tampering

A file can be readable, properly formatted, and have a valid checksum while still having been modified by someone else. If an application merely computes a SHA-256 hash over the contents and stores both the contents and the checksum side by side, an attacker with write access to the file can alter the payload and recompute SHA-256. The application will not detect the tampering.

When intentional tampering must be detected, the application needs to verify that data came from a party holding a trusted key. For Java file stores, you can use a message authentication code (MAC), digital signatures, or authenticated encryption depending on the threat model. These mechanisms must protect both payloads and metadata such as store ID, record ID, sequence, revision, format version, and key ID.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this lesson distinguishes checksums from cryptographic authentication, compares HMAC and digital signatures, integrates verification into record framing, protects WAL chains, covers key management and rotation, detects replay/rollback, verifies backups, and outlines tampering tests. The goal is for the application to reject unauthenticated data and preserve sufficient evidence for investigation.

## 1. How Do Integrity and Authenticity Differ?

Two questions are often conflated:

- **Integrity:** are the bytes still intact relative to a trusted reference value?
- **Authenticity:** was the data created or approved by a party the system trusts?

Unkeyed checksums and hashes detect accidental errors such as bit flips, bad sectors, or partial writes when the reference value is protected independently. They do not prove who created the data. If an attacker can modify both the file and its checksum, they can produce a new pair that still matches.

MACs and digital signatures bind data to a trusted key. When verification fails, the application has evidence that the contents or metadata no longer match authenticated information.

## 2. Threat Modeling Before Choosing an Algorithm

Write down clearly what an attacker can do:

| Attacker Capability | Risk | Mechanism to Consider |
|---|---|---|
| Read-only file access | Data disclosure | Encryption |
| Modify payload | Forged content | MAC or digital signature |
| Modify header/metadata | Alters ID, revision, sequence, or record type | Authenticate the header too |
| Copy record from another store | Cross-store record substitution | Bind store ID into authenticated data |
| Reorder records | Replay or history distortion | Sequence numbers and hash/MAC chaining |
| Delete trailing records | Truncation | Trusted checkpoint outside the store |
| Restore old store copy | Rollback | Monotonic anchor in a separate failure domain |
| Delete entire volume | Loss of availability | Independent backups and restore |
| Read authentication key | Can forge valid records | Key protection, access limits, rotation, and auditing |
| Compromise running process | Can misuse keys via the application | Privilege isolation, KMS/HSM, and incident response |

MACs cannot prevent an attacker from deleting files. Signatures also cannot prevent an attacker from deleting or replacing the entire store with an older validly signed copy. Authenticity, rollback protection, and availability are distinct goals.

## 3. Choosing an Authentication Mechanism

| Mechanism | Secret Key? | Who Can Verify? | Suitable When |
|---|---|---|---|
| SHA-256 | No | Anyone with data and hash | Detecting accidental corruption when hash is protected separately |
| HMAC-SHA-256 | Yes, symmetric key | Parties holding the HMAC key | A trusted group of services jointly verifies data |
| Ed25519 signature | Private key signs; public key verifies | Anyone holding the public key | Multiple parties must verify without holding signing rights |
| AES-GCM | Encryption key | Parties holding the decryption key | Both confidentiality and ciphertext/header authentication are needed |

Never pick an algorithm merely because its name sounds strong. Choose according to the privileges of writers, verifiers, operators, backup systems, and investigators.

## 4. SHA-256 Is Insufficient Against Intentional Tampering

Suppose a file contains:

~~~text
payload = "balance=100"
checksum = SHA-256(payload)
~~~

An attacker alters the payload to `balance=900` and recomputes the checksum. The reader computes SHA-256 over the new payload and sees a matching checksum. There is no secret key or trusted signature to distinguish the original file from the forged file.

SHA-256 remains useful for detecting accidental corruption, comparing copies, and verifying files after backup. When used in a security protocol, hashes must be protected by a MAC, signature, or trusted manifest.

## 5. How Does HMAC Work?

HMAC combines a hash function with a secret key. Writer and verifier use the same key to generate and check a tag:

~~~text
message + secret key
        |
        v
    HMAC-SHA-256
        |
        v
   32-byte tag
~~~

If the payload or any authenticated metadata changes, the recomputed tag will not match. An attacker can read the algorithm and data, yet cannot forge a valid tag without the key.

Key point to remember: any party holding the HMAC key can generate tags. Verifiers therefore also have the ability to forge records. When a third party must verify without signing rights, use digital signatures.

## 6. How Do Digital Signatures Differ from HMAC?

Digital signatures use a key pair:

- The private key is held by the writer or a signing service.
- The public key is distributed to readers and auditors.
- The writer signs the data bytes.
- Readers verify the signature using the public key.

With Ed25519, verifiers do not hold the private key and cannot create new signatures. This fits scenarios where backup verifiers, auditors, or independent services need to verify record provenance.

A digital signature does not by itself prove which business user submitted a request. It proves the data was signed by the entity holding the corresponding private key. Linking to a business user requires authenticated identities, audit trails, and approval policies.

## 7. Specifying the Exact Bytes to Protect

For a record in a WAL, do not authenticate only the payload. The header also determines the meaning of the payload.

For example, a header may contain:

| Field | Why Authenticate |
|---|---|
| Magic and format version | Prevents altering frame interpretation |
| Store UUID | Prevents copying records across stores |
| Segment UUID | Binds the record to a segment |
| Record type | Prevents changing `UPDATE` into `TOMBSTONE` or vice versa |
| Sequence | Detects reordering and duplicates |
| Request ID | Preserves idempotency identity |
| Profile ID | Prevents swapping payloads into another profile |
| Revision | Detects version-history tampering |
| Payload length | Detects framing boundary changes |
| Authentication algorithm ID | Prevents downgrading from HMAC/signatures to weaker mechanisms |
| Key ID | Selects the verification key and detects key-reference tampering |
| Previous tag | Links the record to the preceding record |

The tag must cover the entire serialized header and payload in the exact byte order stored on disk. Never authenticate only a few fields while leaving control fields unprotected.

## 8. Canonicalization and Byte Encoding

MACs or signatures operate on bytes, not abstract JSON concepts. Two semantically identical JSON documents can differ in bytes due to field order, whitespace, Unicode escaping, or number formatting.

There are two approaches:

1. Authenticate the exact payload bytes stored in the file. On read, verify the tag first before decoding.
2. Define versioned canonical serialization and require every writer to emit identical byte sequences.

Never parse JSON and re-serialize it with default settings to verify a tag. Library upgrades or serializer configuration changes can change bytes even for identical business data. When using canonicalization, document rules in the format version and maintain compatibility tests.

Character encoding must be specified explicitly, such as UTF-8. Decoders should reject invalid UTF-8 byte sequences rather than silently substituting replacement characters and verifying over altered content.

## 9. Adding Domain Separation to MACs

Never reuse the same MAC input layout across unrelated data types. A tag generated for a backup manifest must not be valid if replayed as a WAL record tag.

Prepend a fixed context string to the authenticated data, such as:

~~~text
PROFILE-STORE-RECORD-V1
PROFILE-STORE-MANIFEST-V1
PROFILE-STORE-SNAPSHOT-V1
~~~

This is domain separation: each artifact type has its own authentication namespace. The context must be a code-defined constant, never taken from unauthenticated input.

## 10. HMAC-SHA-256 in Java

The following example computes a tag over the previous tag, header bytes, and payload bytes. The header must include store UUID, segment UUID, sequence, record type, request ID, record ID, revision, payload length, format version, and key ID.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

final class RecordAuthenticator {
    private static final byte[] DOMAIN =
            "PROFILE-STORE-RECORD-V1"
                    .getBytes(StandardCharsets.US_ASCII);
    private static final int TAG_BYTES = 32;

    static byte[] computeTag(
            SecretKey key,
            byte[] previousTag,
            byte[] encodedHeader,
            byte[] payload) throws GeneralSecurityException {

        if (key == null || previousTag == null
                || previousTag.length != TAG_BYTES
                || encodedHeader == null || payload == null) {
            throw new IllegalArgumentException("Invalid MAC input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        mac.update(DOMAIN);
        mac.update((byte) 0);
        mac.update(previousTag);
        mac.update(encodedHeader);
        mac.update(payload);
        return mac.doFinal();
    }

    static boolean verifyTag(
            SecretKey key,
            byte[] previousTag,
            byte[] encodedHeader,
            byte[] payload,
            byte[] suppliedTag) throws GeneralSecurityException {

        if (suppliedTag == null || suppliedTag.length != TAG_BYTES) {
            return false;
        }

        byte[] expected = computeTag(
                key, previousTag, encodedHeader, payload);
        return java.security.MessageDigest.isEqual(
                expected, suppliedTag);
    }
}
~~~

`MessageDigest.isEqual` is used to compare tags rather than short-circuiting on the first mismatched byte. This example does not store keys in files or derive keys from passwords. Keys come from a trusted key provider such as a secret manager, KMS, or HSM.

In production, validate header/payload sizes before allocating memory, verify `keyId` against an allowlist, and construct domain objects only after tag verification passes.

## 11. Including Key ID in Records

Every record should include a key ID or key version so readers know which key to request. The key ID is not secret; it is an identifier used to select the right key.

Read workflow:

1. Parse the minimal header under strict length limits.
2. Read the key ID and check its format/allowlist.
3. Fetch the corresponding key from the key provider.
4. Recompute the MAC across all specified bytes.
5. Compare tags.
6. Only upon successful verification, decode the payload and apply the record.

Unauthenticated headers may be used only to select candidate keys/algorithms within an allowlist and check bounds. Never trust IDs, sequences, or lengths prior to verification; lengths must be bounded safely to prevent allocation attacks. Never fall back to SHA-256 or ignore tags when HMAC/signature verification fails.

## 12. Ed25519 Signatures in Java

Example signing and verifying a byte array serialized in a fixed format:

~~~java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

static byte[] sign(byte[] message, PrivateKey privateKey)
        throws java.security.GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initSign(privateKey);
    signature.update(message);
    return signature.sign();
}

static boolean verify(
        byte[] message,
        byte[] signatureBytes,
        PublicKey publicKey)
        throws java.security.GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initVerify(publicKey);
    signature.update(message);
    return signature.verify(signatureBytes);
}
~~~

Ed25519 signatures have a fixed length of 64 bytes. The private key must reside in an appropriately protected boundary; the public key can be distributed to verifiers. The JDK must support Ed25519. When deploying across multiple Java versions, verify providers and key formats on the target runtime.

The signed message array must include domain context, store UUID, segment ID, sequence, key ID, and payload/header bytes in a versioned encoding. Verifiers must fetch public keys from an independently configured trust store or trust root; never accept a public key supplied inside an unauthenticated manifest itself.

Signing every individual record carries higher computational and size overhead than MACs in some workloads. One option is using HMAC for internal records and digital signatures for manifests/checkpoints that external auditors must verify independently. HMAC does not provide non-repudiation among parties sharing the secret: anyone holding the key can produce valid tags.

## 13. When to Use AES-GCM?

When data needs both confidentiality and authenticity, use authenticated encryption with associated data (AEAD) such as AES-GCM.

- Plaintext is encrypted into ciphertext.
- An authentication tag is generated alongside ciphertext.
- Unencrypted headers can be passed as Additional Authenticated Data (AAD).
- On decryption, an invalid tag causes the operation to fail.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static byte[] newNonce(SecureRandom random) {
    byte[] nonce = new byte[12];
    random.nextBytes(nonce);
    return nonce;
}

static byte[] encrypt(
        SecretKey key,
        byte[] authenticatedHeader,
        byte[] plaintext,
        byte[] nonce) throws GeneralSecurityException {

    if (key == null || authenticatedHeader == null || plaintext == null
            || nonce == null || nonce.length != 12) {
        throw new IllegalArgumentException("GCM nonce must be 12 bytes");
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(authenticatedHeader);
    return cipher.doFinal(plaintext);
}
~~~

The 96-bit nonce in this example must be generated uniquely for every encryption under the same key. You can use `SecureRandom` with properly designed usage limits or a durably allocated nonce counter that never repeats after crash/restore. Never reuse a nonce with the same AES-GCM key.

AAD should include store ID, record ID, sequence, revision, format version, and relevant metadata. Never alter headers after encryption. On decryption, supply the exact stored AAD and nonce; an invalid tag must cause the record to be rejected.

AEAD provides confidentiality and integrity/authenticity for holders of the key. It does not automatically prevent rolling back to an older valid ciphertext, nor does it replace key management.

## 14. Preventing Cross-Store Record Substitution

An attacker can copy an entire valid frame from store A into store B. If the tag covers only the payload, the record could still verify successfully.

Include `storeUuid` and `segmentUuid` in the authenticated header. Readers compare the frame's `storeUuid` against the trusted store identity. Never use directory names as identity because directories can be renamed or symlinked.

For records that can move across segments, authenticate `segmentId` and `sequence` so the tag is valid only in its intended position.

## 15. Preventing Reordering and History Tampering with Tag Chains

A WAL can chain each record to the previous record's tag. For the first record, use a fixed 32-byte genesis value defined by the format; the segment header must authenticate `storeUuid`, `segmentUuid`, starting sequence, and the previous segment's final tag:

~~~text
tag[0] = HMAC(key, domain || segment-header || genesis-value)
tag[1] = HMAC(key, domain || tag[0] || header[1] || payload[1])
tag[2] = HMAC(key, domain || tag[1] || header[2] || payload[2])
...
~~~

If an attacker alters, deletes, or reorders a record in the middle, the subsequent record's tag no longer matches the stored previous tag. Sequences must advance according to rules; segment headers must be authenticated and chained to the prior segment's final tag. Never reinitialize a fresh genesis value when reopening an existing segment.

During key rotation, the first tag of the new chain must still chain from the verified final tag of the preceding chain. The key ID and key-transition rule must reside inside authenticated metadata.

## 16. Tag Chains Do Not Automatically Prevent Tail Truncation

If an attacker deletes all trailing records, the remaining prefix can still possess a valid tag chain. There is no subsequent record to reveal that data was truncated.

To detect truncation/rollback, create checkpoints containing:

- Store UUID.
- Manifest generation.
- Last committed sequence.
- Last record tag.
- Snapshot sequence.
- Segment ranges and digests.

Checkpoints must be authenticated and stored in a separate trust domain, such as a remote append-only audit service or immutable versioned/retention-locked storage. If the manifest and MAC are placed alongside the WAL on the same volume, an attacker can restore both the old WAL and the old manifest together.

## 17. Rollback Protection Aligned with Commit Guarantees

A remote anchor detects rollback only up to the sequence it has recorded. If the anchor updates every 5 minutes, newer transactions may not yet be protected by the anchor.

There are two choices:

**Synchronous anchor before ACK:** after forcing the WAL, the service writes the checkpoint sequence/tag to a trusted witness and waits for confirmation before acknowledging. This increases latency and ties availability to the witness, yet binds ACKs to the checkpoint.

**Periodic anchor:** write checkpoints on a time interval or transaction count. This reduces overhead yet detects rollbacks only older than the latest checkpoint; document the exposure window clearly.

Never claim absolute rollback resistance unless checkpoints are stored where an attacker cannot alter or replay them alongside the store.

## 18. Authenticated Manifests for Snapshots and Backups

Manifests should include store UUID, format version, snapshot sequence, WAL high-water mark, file list, sizes, digests, key ID, and generation. Authenticate the manifest with an HMAC or digital signature.

A backup verifier must:

1. Verify the manifest before trusting the file list.
2. Check filenames stay strictly within the configured backup root.
3. Verify the size and digest of every artifact.
4. Verify record tag chains or signatures.
5. Check sequence continuity and store UUID.
6. Check the anchor/checkpoint per rollback policy.
7. Mark the backup usable only when all dependencies verify.

Digests inside a manifest protect against intentional tampering only when the manifest itself is authenticated by a trusted key or signature.

## 19. Key Management Is Part of Storage Design

Never store HMAC keys, private signing keys, or encryption keys alongside the WAL, snapshots, or backups they protect. If an attacker obtains both data and key, MACs can no longer detect forgery.

Prefer:

- KMS/HSM or a secret manager with access controls.
- Separate service identities for reading, writing, and key administration.
- Auditing every key fetch, creation, rotation, or disablement.
- Explicit key IDs/versions.
- Key material backups or key wrapping metadata under approved recovery procedures.
- Separating MAC keys, signing keys, and encryption keys by purpose.

Never hard-code keys in source code, commit them to repositories, print them to logs, or pass them on command lines that may be logged in history.

## 20. Generating HMAC Keys

For tests or controlled bootstrapping, Java can generate random keys via `KeyGenerator`:

~~~java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

static SecretKey generateHmacKey()
        throws java.security.GeneralSecurityException {
    KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
    generator.init(256);
    return generator.generateKey();
}
~~~

This example creates a key in memory only. Production must persist keys via a key management system with corresponding key backup/restore procedures. Never generate a new key on every service restart if older records still need verification.

## 21. Key Rotation

Old records can live for years. When rotating:

1. Create a new key version in KMS/HSM.
2. Grant readers permission to verify with the new key.
3. Update writers to use the new key ID.
4. Record the key ID inside authenticated headers.
5. Keep older keys in verify-only mode.
6. Re-authenticate legacy data or retain older keys through the retention/restore window.
7. Retire old keys only after all required WALs, snapshots, and backups have migrated or expired.

Never delete old keys immediately once writers switch to a new key. If older backups still require an old key and that key is destroyed, restores cannot be verified.

## 22. Handling Key Compromise

If a key is suspected compromised:

- Stop issuing new data under that key.
- Preserve artifacts for investigation.
- Revoke or disable the key per incident policy.
- Create a new key and establish a trusted boundary timestamp.
- Verify records written since the suspected compromise window using independent sources.
- Create a fresh checkpoint/manifest under the new key.
- Audit the old key ID, timestamps, scope, and remediation actions.

Valid records cannot be distinguished from forged records if an attacker possessed the key and could compute valid MACs. You need an independent trust anchor such as a signing service's signature, immutable audit logs, or protected backup checkpoints.

## 23. HMAC and Signatures Do Not Protect Availability by Themselves

An attacker with permission to delete files can prevent a store from starting even if every remaining record has a valid tag. MACs cannot restore deleted data.

Combine with:

- Strict permissions and ownership on roots, ancestors, and files.
- Immutable backups in a separate failure domain.
- Protected snapshots/retention.
- Alerts when segments or manifests are missing.
- Periodic restore drills.
- Quarantining rather than automatically deleting suspected tampered artifacts.

Never auto-repair tags or recompute MACs for unauthenticated files. Doing so turns attacker-crafted data into system-accepted data.

## 24. Safe Reading Workflow

Readers should follow this sequence:

1. Verify the storage root and store identity.
2. Read headers under hard bounds without allocating from untrusted lengths.
3. Check format version, key ID, and sizes.
4. Fetch the key from the configured provider.
5. Verify the MAC/signature/AEAD tag over the raw bytes.
6. Verify sequence, previous tag, and segment chaining.
7. Check trusted checkpoints to detect rollback.
8. Decode UTF-8 and payload.
9. Validate business schema.
10. Only then add the record to indexes or return it to callers.

If authentication fails, fail closed: never apply the record and never continue writing to the store as though the data were valid.

## 25. Safe Writing Workflow

Writers:

1. Validate the request and domain data.
2. Serialize the payload under the selected format version.
3. Build the header with complete metadata.
4. Fetch the active key for the current key ID.
5. Compute the MAC/signature or AEAD tag.
6. Append the frame through the write loop.
7. Force the file per the durability contract.
8. Update the trusted checkpoint per policy.
9. Acknowledge only after the published commit point.

If `force` or anchor update fails, the outcome may be indeterminate. Never re-create the transaction under a new request ID. Reconcile the WAL and anchor under the writer lock before retrying.

## 26. Responding When Tampering Is Detected

When a tag is wrong, key ID is missing, signature is invalid, sequence repeats, or anchor trails trusted state:

- Prevent the store from entering a writable state.
- Record a security event including store ID, segment, sequence, key ID, and failure category.
- Never log secrets, raw keys, or sensitive payloads.
- Keep original artifacts read-only/quarantined.
- Alert operators/security teams.
- Verify against backups or independent checkpoints.
- Restore into a new directory without overwriting original evidence.

Distinguish authentication errors from ordinary I/O errors. A bad checksum may indicate media corruption; a bad HMAC indicates contents are no longer endorsed by the trusted key. Both require investigation, though root causes may differ.

## 27. Testing Tampering Detection

Create valid store fixtures with records and checkpoints, then alter each byte category:

| Test | Modification | Expected Outcome |
|---|---|---|
| Payload bit flip | Alter one payload byte | MAC/signature fails |
| Header bit flip | Alter record type or revision | MAC/signature fails |
| Sequence edit | Alter sequence | MAC fails or sequence validation fails |
| Store substitution | Copy frame to another store UUID | Authentication fails |
| Segment substitution | Copy frame to another segment | Authentication fails |
| Reorder | Swap two frames | Chain/sequence fails |
| Middle deletion | Remove a middle frame | Previous-tag chain fails |
| Tail truncation | Remove trailing frames | Anchor/checkpoint detects if behind anchored point |
| Replay | Restore old snapshot/manifest | External monotonic anchor detects |
| Wrong key | Verify with a different key | MAC fails |
| Unknown key ID | Replace key reference | Key lookup rejects or MAC fails |
| Key rotation | Read old and new records | Verifies properly with respective key versions |
| Signature replacement | Alter signature bytes | Signature verification fails |
| Backup tampering | Alter file or manifest | Backup verification fails |
| Missing segment | Remove segment referenced by manifest | Backup/store marked incomplete |

Tests must confirm the service neither ACKs new writes nor silently rebuilds tags for tampered data.

## 28. Testing Key Lifecycles

- Startup when KMS is unreachable.
- Reader holds verify permission only, not sign permission.
- Writer lacks permission to delete old keys.
- New key activated while old keys continue verifying.
- Restoring old backups while old keys remain valid.
- Disabling a key and confirming the service transitions to a safe state.
- Auditing all key accesses in logs.
- Recovering keys per disaster recovery procedures.

Never share keys between tests and production. Never embed real keys in test fixtures or artifacts.

## 29. Monitoring and Auditing

Monitor these metrics/events:

- MAC/signature verification failure counts.
- Quarantined record counts.
- Unknown key IDs and key provider errors.
- Checkpoint sequence and anchor lag.
- Manifest generation and last verified sequence.
- Key rotation age and count of records still relying on old keys.
- Backup integrity verification results.
- Restore verification results.

Security events should include timestamp, store UUID, segment UUID, sequence, key ID, algorithm, failure category, and correlation ID. Never log tag inputs, private keys, secret keys, or sensitive payloads.

## 30. Common Mistakes

| Mistake | Why It Is Unsafe | Fix |
|---|---|---|
| Storing SHA-256 alongside files | Attackers can recompute hashes | HMAC or digital signatures |
| Authenticating only payloads | Headers can be swapped | Authenticate all metadata |
| Sharing HMAC keys with all verifiers | Verifiers can forge records | Digital signatures when verify-only is required |
| Comparing tags with early-exit loops | Can leak timing information | `MessageDigest.isEqual` |
| Placing keys next to the WAL | Attackers take both data and keys | KMS/HSM/secret manager |
| Omitting key IDs | Cannot tell which key verifies old records | Versioned key IDs |
| Deleting old keys too soon | Old backups cannot restore | Retain verify-only per retention |
| Skipping previous tags | Allows reordering/inserting records | Authenticated chaining |
| Storing manifests only beside the store | Allows replaying old manifests | External monotonic anchors |
| Recomputing MACs on verify failure | Validates forged data | Fail closed and quarantine |
| Assuming MAC prevents file deletion | MAC does not ensure availability | Backups and permissions |
| Reusing AES-GCM nonces | Can break confidentiality and authenticity | Unique nonces per key |

## 31. Design Checklist

- [ ] Threat model identifies whether attackers can read, modify, delete, or roll back files.
- [ ] Distinguishes checksums, integrity, and authenticity.
- [ ] Selects HMAC, digital signatures, or AEAD according to writer/verifier permissions.
- [ ] Authenticates payload together with all critical headers.
- [ ] Byte encoding and canonicalization have explicit versions.
- [ ] MACs include domain separation.
- [ ] Store ID, segment ID, sequence, and previous tag are protected.
- [ ] Replay and rollback protections are defined.
- [ ] Trusted checkpoints live outside the same failure domain.
- [ ] Key ID and key version are present in the format.
- [ ] Authentication algorithm ID is authenticated and allowlisted; no downgrade fallback.
- [ ] Keys are managed outside the data store.
- [ ] Key rotation, retention, and compromise procedures exist.
- [ ] Verification uses constant-time tag comparison.
- [ ] Authentication failures cause the store to fail closed.
- [ ] Backup manifests and all artifacts are verified.
- [ ] Tampering tests and restore tests are implemented.
- [ ] Logs/audits never expose secrets or sensitive payloads.

## 32. Self-Check Questions

1. Why does SHA-256 fail to prove a file was created by a trusted writer?
2. How does HMAC differ from Ed25519 signatures regarding verifier privileges?
3. Which metadata fields must be included in the authenticated scope?
4. Why is domain separation necessary?
5. How does a MAC chain detect reordering and mid-log record deletion?
6. Why does a MAC chain not automatically detect trailing record deletion?
7. How does an external monotonic anchor help detect rollbacks?
8. Why must key IDs be authenticated and old keys retained for restores?
9. What nonce requirement does AES-GCM enforce?
10. How should a service respond when a record fails authentication?

Authenticity verification requires a root of trust outside the data being checked. SHA-256 works for accidental checksums, yet cannot defeat attackers able to modify both files and hashes. HMAC authenticates data using a shared secret; digital signatures allow verifiers to check without signing privileges; AEAD adds content confidentiality. Authenticate metadata as well, chain records sequentially, and use external checkpoints to detect rollbacks. Keys must be managed, rotated, and recovered as part of the storage architecture. When verification fails, preserve evidence, fail closed, and recover from trusted sources instead of validating tampered files.
