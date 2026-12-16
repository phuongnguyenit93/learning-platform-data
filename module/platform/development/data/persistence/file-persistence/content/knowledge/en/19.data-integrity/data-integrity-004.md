# Distinguishing Corruption Detection from Tamper Resistance

A file can be altered for many reasons: a disk returns wrong bytes, a process crashes mid-write, software has a bug, a user accidentally edits contents, or an adversary intentionally modifies a record to alter application state. All of these can change bytes, yet the protection requirements differ.

**Corruption detection** focuses on recognizing when data differs from what was written or no longer conforms to the format. Checksums such as CRC32C are useful for detecting accidental errors. **Tamper resistance** requires verifying the origin and authenticity of data. An unkeyed checksum or hash can be recomputed after an attacker edits a file; therefore, it does not prove the file has not been forged.

To choose the right mechanism, define the threat model: who can modify the file, whether they can also modify metadata/checksums, whether they have access to secret keys, and whether they can replace the entire file with an older valid version. CRCs, hashes, HMACs, digital signatures, hash chains, Merkle trees, and authenticated encryption solve different parts of the problem. No single mechanism prevents all forms of sabotage such as deleting files or denial of service.

This lesson distinguishes those goals, designs an authenticated record format, presents Java examples, and shows how to combine integrity checks with append-only logs, snapshots, backups, and recovery.

## 1. Two Distinct Protection Goals

| Goal | Question to Answer | Common Mechanisms |
|---|---|---|
| Accidental error detection | Have bytes changed unexpectedly? | CRC32C, checksums, hashes |
| Consistency verification | Do parts of the file/record agree? | Length, sequence, checksum, invariants |
| Content authentication | Was data produced by a party holding a valid key? | HMAC, digital signatures |
| Detecting record reordering/deletion | Was the log modified, inserted into, reordered, or truncated? | Hash chain, MAC chain, signed checkpoint |
| Verifying a subset of large data | Does a block belong to a confirmed segment? | Merkle tree with authenticated root |
| Confidentiality and ciphertext tamper detection | Was content read or altered at rest? | Authenticated encryption (AEAD) |
| Rollback detection | Was the file replaced with an older yet valid snapshot? | Trusted monotonic checkpoint/anchor outside the file |

Checksums detect storage/transmission errors, but do not authenticate the creator. HMAC authenticates data using a shared secret. Digital signatures allow parties holding the public key to verify without having signing privileges. Hash chains link record order. Anti-rollback requires a trust anchor that cannot be replaced alongside the protected file.

## 2. Define the Threat Model Before Choosing an Algorithm

There is no single "integrity" algorithm for every risk. List the capabilities of actors who could cause errors:

| Scenario | What Can the Actor Do? | Protection Needed |
|---|---|---|
| Hardware or transfer error | Flip or alter some bits | Strong checksum, replicas/backups |
| Process crash | Leave incomplete header, payload, or final record | Framing, commit marker, recovery |
| User accidentally edits file | Alter bytes unaware of format | Checksum/hash and validation |
| Actor with write access to data directory | Modify payload, length, sequence, and checksum | HMAC/signatures, OS permissions, audit |
| Attacker edits both file and companion hash | Recompute hash after editing | Secret key or private signing key kept separate |
| Attacker replaces file with older valid copy | Replay previously signed snapshot/log | Trusted checkpoint or external monotonic counter |
| Secret key compromised | Forge tags or signatures depending on key type | Key rotation, revocation, incident recovery |
| Attacker deletes file or blocks I/O | Make data unavailable | Backups, replication, availability controls |

An application that only needs to detect disk errors can use CRC32C and backups. If someone with write access to the directory is also in scope as a threat actor, CRC or SHA-256 stored next to the file is insufficient. If an actor can delete or roll back the entire storage, copies and checkpoints kept in a separate trust domain are required.

## 3. Checksums: Detecting Accidental Errors

A checksum is a value computed from data bytes to check whether bytes read back match bytes written.

**CRC32C** is commonly used for accidental errors because it is fast and effective at detecting many bit/burst error patterns. It fits log records, pages, blocks, or frames requiring fast verification.

The `CRC32C` class has been in Java since JDK 9. If running on an older JDK, a provider or library with a compatible CRC32C implementation is required; never silently substitute CRC32 and treat both algorithms as the same format.

Process:

1. Serialize the record into bytes according to the defined format.
2. Compute CRC over the protected bytes.
3. Write the checksum alongside the record.
4. On read, recompute the checksum over the exact byte range.
5. Compare with the stored checksum; if different, mark the record corrupted.

Java example:

~~~java
import java.util.zip.CRC32C;

static int crc32c(byte[] bytes) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, bytes.length);
    return (int) crc.getValue();
}

static boolean verifyCrc32c(byte[] data, int storedCrc) {
    return crc32c(data) == storedCrc;
}
~~~

CRC is not an authentication mechanism. Someone editing the file can change the payload, recompute CRC32C, and write the new checksum. The forged record will still pass CRC verification. CRC also does not protect against replacing the entire file with an older copy.

Do not call CRC "tamper-proof". The accurate name is error checking or integrity checking against accidental errors.

## 4. Cryptographic Hashes: Recognizing Different Content

SHA-256 produces a fixed-size digest from content. If one byte changes, the digest almost certainly changes. Hashes are useful for:

- Verifying files after copy or restore.
- Comparing two backups.
- Verifying blocks or segments.
- Building hash chains or Merkle trees.

Example:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] data) throws NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    return digest.digest(data);
}
~~~

However, if the digest is stored right next to the file and an attacker can modify both, they simply recompute SHA-256. An unkeyed hash proves only that the content matches the provided digest; it does not prove that the digest came from a trusted source.

A hash can authenticate indirectly if the digest is protected independently—for example, if the digest is digitally signed or stored in an append-only audit system. The key requirement is that the source storing the digest lies outside the scope that can be modified alongside the file.

## 5. HMAC: Authentication with a Shared Secret Key

HMAC combines a cryptographic hash with a secret key. Both creator and verifier must possess the same secret. Without knowing the key, an attacker editing the file cannot compute a valid HMAC tag with any practical probability.

HMAC fits when:

- An application or trusted service group shares a secret.
- You need to detect records modified by someone who only has file write access.
- Third parties do not need to publicly verify who signed the data.

Example creating and verifying HMAC-SHA-256:

~~~java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;

static byte[] hmacSha256(SecretKey key, byte[] authenticatedBytes)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(authenticatedBytes);
}

static boolean verifyHmac(SecretKey key, byte[] authenticatedBytes,
                          byte[] storedTag)
        throws GeneralSecurityException {
    byte[] expectedTag = hmacSha256(key, authenticatedBytes);
    return MessageDigest.isEqual(expectedTag, storedTag);
}
~~~

`MessageDigest.isEqual` is preferred over hand-rolled byte comparison that exits at the first differing byte. Do not write a custom verifier with predictable timing behavior based on response duration.

This snippet receives a `SecretKey` already loaded from a key management source. Never hard-code secrets in source code, never log keys, and never store keys next to the protected files. File permissions restrict access but do not replace keeping secrets across a separate trust boundary.

HMAC does not provide non-repudiation: any party holding the secret can produce a valid tag. If a service should verify without having permission to create records, digital signatures are usually more suitable.

## 6. Digital Signatures: Public Verification

Digital signatures use a private key for signing and a public key for verification. Readers can verify the signature without having the ability to create new signatures.

Signatures fit when:

- A publisher emits snapshots, manifests, or data bundles.
- Multiple readers need to verify the publishing source.
- Readers should not hold a secret capable of producing accepted data.
- Data signed by different producers needs to be distinguished.

Ed25519 example on JDK 15 or later, where the standard JDK provider supports this algorithm:

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

static byte[] signEd25519(PrivateKey privateKey, byte[] message)
        throws GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initSign(privateKey);
    signature.update(message);
    return signature.sign();
}

static boolean verifyEd25519(PublicKey publicKey, byte[] message,
                             byte[] signedBytes)
        throws GeneralSecurityException {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initVerify(publicKey);
    signature.update(message);
    return signature.verify(signedBytes);
}
~~~

The private key resides only at the data publisher and must be strictly protected. Readers need only the public key. The public key must still be distributed over a trusted channel; if an attacker replaces both the file and the public key used for verification, the signature loses its meaning.

A signature proves the data was signed by the corresponding private key. It does not by itself prove the data is the latest, prevent file deletion, or prevent rollback to an older snapshot that still carries a valid signature.

## 7. Comparing CRC, Hash, HMAC, and Signatures

| Mechanism | Detects Accidental Errors | Prevents Tampering Without Key | Who Can Verify? | Who Can Produce Valid Values? |
|---|---|---|---|---|
| CRC32C | Yes | No | Anyone | Anyone |
| Unkeyed SHA-256 | Yes | No, if digest is also replaced | Anyone | Anyone |
| HMAC-SHA-256 | Yes | Yes, while secret stays safe | Parties holding the secret | Parties holding the secret |
| Digital signature | Yes | Yes, if public key is trusted and private key is safe | Any party with trusted public key | Party holding the private key |

You can combine CRC32C for fast error detection on hot read paths with HMAC/signatures at trust boundaries. However, do not layer multiple algorithms merely for a false sense of security; identify which threat each protection layer addresses.

## 8. Authenticate Both Header and Payload

A common design mistake is computing a MAC over only the payload while omitting metadata. An attacker can keep the payload intact while changing sequence, length, record type, file ID, or generation to alter the data's meaning.

An authenticated record format might look like:

~~~text
+-----------+---------+----------+----------+----------+---------+
| magic     | version | fileId   | sequence | length   | keyId   |
+-----------+---------+----------+----------+----------+---------+
| payload bytes ...                                      |
+--------------------------------------------------------+
| HMAC-SHA-256 tag (32 bytes)                             |
+--------------------------------------------------------+
~~~

The tag must cover all fields affecting record interpretation:

- Domain/purpose identifier so a tag from one data type cannot be reused for another.
- Magic, format version, and algorithm identifier.
- File/store ID and generation ID.
- Record type, sequence, and transaction ID.
- Payload length and required metadata.
- Exact payload bytes.

Do not include the tag itself inside the MAC scope. Encoding must specify byte order, field widths, string encoding, and null representation. If serializing objects to JSON, a canonical representation is required; two semantically equivalent JSON payloads with different field orders or whitespace produce different digests.

Conceptual example:

~~~text
authenticatedBytes =
    domain || version || fileId || generation ||
    sequence || recordType || payloadLength || keyId || payload

tag = HMAC(secretKey[keyId], authenticatedBytes)
~~~

The reader needs to parse a minimal header to know length and `keyId`, while bounding length before allocation. Then it reads the full payload and tag, reconstructs the exact `authenticatedBytes`, verifies the tag, and only then trusts metadata and passes the payload to business parsing.

## 9. HMAC Example for a File-Backed Record

The following example illustrates generating a tag for serialized bytes. The encoding logic must use a fixed format with length-prefixes and defined byte order. `keyId` is included in both the header and the authenticated region to prevent undetected key substitution or metadata alteration.

~~~java
import javax.crypto.SecretKey;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.security.GeneralSecurityException;

record RecordData(
        int formatVersion,
        String fileId,
        long generation,
        long sequence,
        String keyId,
        byte[] payload) {}

static byte[] authenticatedBytes(RecordData record)
        throws IOException {
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    try (DataOutputStream out = new DataOutputStream(bytes)) {
        out.writeUTF("DATA_PERSISTENCE_RECORD_V1");
        out.writeInt(record.formatVersion());
        out.writeUTF(record.fileId());
        out.writeLong(record.generation());
        out.writeLong(record.sequence());
        out.writeUTF(record.keyId());
        out.writeInt(record.payload().length);
        out.write(record.payload());
    }
    return bytes.toByteArray();
}

static byte[] createTag(RecordData record, SecretKey key)
        throws IOException, GeneralSecurityException {
    return hmacSha256(key, authenticatedBytes(record));
}

static boolean verifyRecord(RecordData record, SecretKey key,
                            byte[] storedTag)
        throws IOException, GeneralSecurityException {
    return verifyHmac(key, authenticatedBytes(record), storedTag);
}
~~~

`DataOutputStream.writeUTF` uses modified UTF-8 and has its own length limits; this example only illustrates creating a deterministic encoding. A production format should specify encoding explicitly, enforce per-string limits, and avoid relying on non-canonical serializers. Never use an unverified parsed object to reconstruct the header if the parser might normalize or drop unknown bytes.

In real implementations, verify the MAC over the exact original header and payload bytes read from disk, and only then parse the payload. Building a `RecordData` object from unverified input and re-serializing it can produce bytes different from the original and defeat the verification goal.

## 10. Hash Chains for Append-Only Logs

A hash chain links the current record to the previous record's digest:

~~~text
H0 = initial hash
H1 = SHA-256(domain || fileId || generation || sequence1 || length1 || payload1 || H0)
H2 = SHA-256(domain || fileId || generation || sequence2 || length2 || payload2 || H1)
H3 = SHA-256(domain || fileId || generation || sequence3 || length3 || payload3 || H2)
~~~

If a record is modified or reordered, subsequent digests no longer match. Hash chains are useful for audit logs and append-only journals because readers can verify continuity from start to finish.

However, an unkeyed hash chain can still be completely recomputed if an attacker has permission to rewrite the entire file. An attacker can also truncate a valid suffix and retain an old prefix. To resist tampering, use an HMAC chain; to resist rollback/truncation, store the final digest or checkpoint in a trusted location outside the file.

A chained record should include file ID, generation, sequence, length, payload, and the previous digest. Do not hash only the payload because sequence metadata and ordering also need protection.

## 11. External Checkpoints for Anti-Rollback

Suppose the current file has a valid hash chain up to sequence 500. An actor could replace the file with an old backup ending at sequence 450. The old copy's chain is still valid; an old snapshot's signature is also still valid.

To detect rollback, an independent anchor is needed recording at minimum:

- Logical store ID.
- Current generation/epoch.
- Highest accepted sequence or transaction watermark.
- Corresponding final digest or Merkle root.
- Timestamp/policy version if needed.

The anchor may live in a trusted management service, a remote append-only audit log, a hardware key-protection device, or a backup domain with separate write permissions. If the anchor sits in the same directory that an attacker can replace, it does not protect against rollback.

When opening the store, the reader compares the file's generation, watermark, and digest against the anchor. A file older than the anchor must be rejected or routed to controlled recovery. Never automatically lower the anchor to accept an older snapshot; that operation requires an authorized restore procedure and dedicated audit logging.

Publishing a file and updating an external anchor are two operations across two storage domains, so they are not automatically atomic together. A crash-window protocol is needed—for example, an anchor supporting a `PREPARED` state containing the expected-old and candidate-new digests: record `PREPARED`, publish the verified manifest, then commit the anchor to the new digest. After a restart, recovery reconciles the manifest with `PREPARED` to finish committing or discard the candidate per policy. If the anchor supports only single-step compare-and-set, define clearly how to handle a published manifest whose anchor has not yet advanced; never lower the anchor or accept a candidate solely because its signature is valid.

## 12. Merkle Trees for Large Segments

For large segments, verifying the entire file on every read can be expensive. A Merkle tree divides data into blocks, hashes each block, and combines hashes up to a root:

~~~text
             Merkle root
              /       \
          hash AB     hash CD
           /  \        /  \
         h(A) h(B)   h(C) h(D)
          |    |      |    |
        blockA blockB blockC blockD
~~~

A reader can verify a block using a Merkle proof consisting of sibling hashes along the path from leaf to root. However, the root must be authenticated with an HMAC, signature, or trusted anchor. An unauthenticated Merkle root stored alongside the file can be replaced together with the blocks.

Merkle trees fit immutable segments, backup chunks, object stores, or data requiring partial verification. Whenever a segment changes, the root and proofs must be regenerated; never reuse an old root for new contents.

## 13. Authenticated Encryption: Confidentiality and Ciphertext Authentication

If data must be kept confidential, use authenticated encryption such as AES-GCM. AEAD both encrypts and produces an authentication tag to detect tampering with ciphertext or associated data.

Associated data (AAD) is unencrypted yet authenticated metadata, such as file ID, generation, sequence, record type, and format version. This prevents an attacker from altering metadata without failing the tag check.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.GeneralSecurityException;

static byte[] encryptAesGcm(SecretKey key, byte[] nonce,
                            byte[] aad, byte[] plaintext)
        throws GeneralSecurityException {
    if (nonce.length != 12) {
        throw new IllegalArgumentException("GCM nonce must be 12 bytes");
    }
    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.ENCRYPT_MODE, key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(aad);
    return cipher.doFinal(plaintext); // ciphertext || authentication tag
}

static byte[] decryptAesGcm(SecretKey key, byte[] nonce,
                            byte[] aad, byte[] ciphertextAndTag)
        throws GeneralSecurityException {
    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(aad);
    return cipher.doFinal(ciphertextAndTag);
}
~~~

If the authentication tag is wrong, decryption typically throws `AEADBadTagException`. Never pass plaintext to a parser or trigger side effects before `doFinal` verifies successfully. GCM nonces must be unique per encryption under the same key; nonce reuse can break security guarantees. Use a standard 96-bit nonce and a mechanism ensuring uniqueness across restarts and backups, such as a durably managed counter or random nonces with suitably evaluated collision probability.

Encryption does not automatically solve rollback. An old ciphertext with a valid tag can still be replayed. Authenticated sequence/generation numbers and an external anti-rollback anchor are still needed if the threat model requires them.

## 14. Choosing HMAC, Signatures, or AEAD

| Requirement | Choice |
|---|---|
| Detect bit flips, no intentional tampering actor | CRC32C or checksum |
| Compare content against a digest received via trusted channel | SHA-256 |
| Group of services both authenticating and creating records | HMAC-SHA-256 |
| Readers verify but must not be allowed to create records | Digital signature |
| Both confidentiality and record authentication needed | AES-GCM or suitable AEAD |
| Large segment needing per-block proofs | Merkle tree with authenticated root |
| Prevent replacement with valid older version | Trusted monotonic checkpoint/anchor |

Mechanisms can be combined: CRC32C for fast error detection on block reads, HMAC for record authentication, and signed checkpoints for rollback detection. Each mechanism needs a clear purpose rather than treating them as drop-in substitutes for one another.

## 15. Protecting Metadata and Manifests

If only record payloads are authenticated, an attacker can alter:

- Generation ID to point back to an old snapshot.
- Sequence to make a new record look like an old one or vice versa.
- Length to shift record boundaries.
- File/partition ID to transplant a record into another store.
- Algorithm ID or key ID to force the reader to choose the wrong verifier.
- Manifest to point to segments or indexes from a different generation.

Therefore, manifests and coordination metadata must be authenticated just like data records. A manifest should cover generation, segment list, schema version, sequence range, index generation, and component digests/roots. Sign or MAC the entire canonical manifest.

Readers verify the manifest before opening segments, then verify that segments match the store/generation and sequence range declared in the manifest. Never trust filenames or timestamps alone.

## 16. Secret Key Management

HMAC is strong only as long as the secret stays secret. Key principles:

- Never hard-code keys in source code, scripts, or committed config files.
- Never write keys or raw secret material to logs.
- Keep keys outside the data directory they protect.
- Use Java KeyStore, OS credential stores, KMS, or HSM appropriate for the environment.
- Restrict which processes/users have permission to read keys.
- Maintain separate key backup and restore procedures; data backups without their keys may be unreadable.
- Log `keyId`, never the secret itself.
- Separate keys used for encryption, HMAC, and signing if policy requires.

A KeyStore file placed next to data files and protected with a hard-coded password does not establish a meaningful trust boundary. Consider where the keystore resides, how passwords are provisioned, and process permissions.

## 17. Key Rotation and Revocation

Records should include a `keyId` and algorithm/version so readers know which key to use. During rotation:

1. Generate a new key and register it in the trusted key registry.
2. Writers begin creating new records with the new key.
3. Readers continue verifying older records with the old key during retention.
4. Older backups continue needing the old key until their recovery retention expires.
5. Old data can be re-MACed or re-signed via an audited migration process.
6. Retire the old key only when no files or backups still require verification with it.

If a key is compromised, stop accepting new records signed with the compromised key per policy, rotate keys, and reassess data signed during the exposure window. Rotating the key alone cannot prove that records altered before compromise detection are authentic.

## 18. Handling Invalid MACs or Signatures

A MAC/signature mismatch can be caused by:

- Altered payload or metadata.
- Accidental file corruption.
- Reader using the wrong key or `keyId`.
- Canonicalization/format version mismatch.
- Key rotated out without keeping the old key in the registry.
- Truncated record or incomplete tag write.

Never auto-repair tags or recompute tags with the current key. Doing so turns unauthenticated data into data accepted by the application. Instead:

1. Stop using the affected record/generation.
2. Preserve the original or quarantine per policy.
3. Log file ID, generation, sequence, `keyId`, and error category without logging secrets or sensitive payloads.
4. Inspect the key registry and format version.
5. Compare with backups or independently verified copies.
6. Restore/rebuild via an authorized procedure.

A wrong key does not automatically mean an attack occurred; however, until the cause is verified, the record must not be treated as trustworthy.

## 19. Preventing Insertion, Reordering, and Log Truncation

Per-record HMACs authenticate each record's contents, but without authenticating sequence/chaining, an attacker can reorder or drop records while each remaining record still carries a valid MAC.

To detect log manipulation:

- MAC/sign each record together with its sequence and log ID.
- Ensure sequences obey the protocol.
- Chain each record to the previous record's digest/MAC if deletion/reordering detection is needed.
- Store the final checkpoint in an external trust domain.
- Use transaction commit markers to identify complete transaction boundaries.

A record with a valid MAC whose sequence is duplicated or has an invalid gap per protocol must still be rejected. Authentication proves bytes were produced by a key holder; sequence and transaction rules prove the record belongs at that exact place in the accepted history.

## 20. Atomic Writes and Integrity

Atomic replacement ensures readers see either the old file version or the new file version instead of a truncated, half-rewritten file. Yet atomic move does not authenticate content. An attacker can craft a new file with forged payload and checksum and atomically replace the target.

A snapshot/manifest workflow might be:

1. Serialize canonical contents.
2. Compute checksum or MAC/signature over header and payload.
3. Write data, tag, and footer to a temp file on the same filesystem.
4. Call `FileChannel.force(true)` per durability policy.
5. Re-read and verify temp file contents.
6. Publish via atomic move if supported by the provider.
7. Update the trusted checkpoint/anchor after publication per protocol.

If atomic move is unsupported, provide a clearly designed fallback or fail loudly. Never silently fall back to truncate-and-write when atomicity is part of the contract. When `ATOMIC_MOVE` is specified, other options are ignored per the API contract; if the target exists, whether the provider replaces it or throws is implementation-dependent. Test replacement semantics on the target filesystem, especially for a `CURRENT` manifest pointer. Directory entry durability also depends on the filesystem; Java does not provide a portable directory `fsync` across all platforms.

## 21. Recovery Must Verify Before Replaying

After a crash, do not replay records merely because framing and length look valid. Safe read sequence:

1. Check file type, size, and limits.
2. Parse minimal header to identify version/length/`keyId`.
3. Check length before allocation.
4. Read complete payload, tag/checksum, and trailer.
5. Verify CRC/hash to detect accidental errors.
6. Verify HMAC/signature/AEAD if required by the threat model.
7. Verify generation, sequence, transaction markers, and anti-rollback anchor.
8. Only then parse the payload deeply and apply business logic.

If the final record lacks a full tag, it may be a partial write. If the full tag is present yet invalid, the record is suspect; never recompute the tag. If a record mid-log fails authentication, stop replay rather than skipping over it as if history remained continuous.

Recovery may truncate the tail only when format and policy permit, under an exclusive recovery lock, after preserving required evidence and identifying the last committed offset. Never truncate mid-log corruption.

## 22. Integrity Does Not Replace Authorization and Access Control

HMACs or signatures detect content not produced by a key holder. They do not prevent a user with write permissions from deleting files, filling the disk, locking processes, or deleting backups. Combine them with:

- Least-privilege directory and file permissions.
- Separation between application runtime users and admin/backup users.
- Stable lock files and writer coordination protocols.
- Backups stored outside the storage root or write permission domain.
- External append-only audit logs in another trust domain if needed.
- Storage quotas and I/O error monitoring.
- Key provisioning/revocation and incident response procedures.

File permissions, ACLs, and `FileLock` are access-control and coordination layers. They are useful, yet not cryptographic proof that bytes have not been altered.

## 23. Limitations to Understand Clearly

| Mechanism | Does Not Solve on Its Own |
|---|---|
| CRC32C | Attacker edits payload and recomputes CRC |
| SHA-256 next to file | Attacker edits both file and digest |
| HMAC | Key compromise; file deletion; rollback without an anchor |
| Digital signature | Private key compromise; rollback to an older validly signed copy |
| Hash chain | Rewriting the entire chain if no trusted anchor exists |
| Merkle tree | Replacing the root if the root is unauthenticated |
| AES-GCM | Nonce reuse; key compromise; replaying older ciphertexts |
| Atomic move | Forged content published atomically; directory durability nuances |
| File permissions/locks | Privileged attackers or actors ignoring advisory locks |

Good design states explicitly which guarantees are provided and which actors lie outside the threat model.

## 24. Testing Corruption Detection and Tamper Resistance

Tests should separate two groups of objectives:

| Test | Expected Outcome |
|---|---|
| Flip one bit in payload, keep old CRC | CRC mismatch |
| Flip one bit in header | Checksum/MAC/signature mismatch or format validation fail |
| Edit payload and recompute CRC | CRC passes, but HMAC/signature fails |
| Edit payload and recompute companion SHA-256 | Companion hash passes; test proves unkeyed hash does not authenticate origin |
| Edit payload without HMAC key | HMAC verification fails |
| Wrong `keyId`/key used | Clear verification failure, no auto-repair |
| Edit sequence while keeping payload | MAC/signature fails if sequence is protected |
| Swap order of two records | Chain/sequence validation fails |
| Truncate log suffix | External checkpoint/anchor detects rollback/truncation |
| Restore old validly signed snapshot | Anti-rollback anchor rejects it |
| Edit Merkle block while keeping signed root | Merkle proof fails |
| Edit AAD or AES-GCM ciphertext | `AEADBadTagException` |
| Reuse nonce in test harness | Verify nonce allocator rejects reuse |
| Key rotation | Reader verifies old and new records using the right `keyId` |
| Crash while writing temp file | Old target stays valid; partial temp is not published |
| Crash after publish before anchor update | Recovery reconciles manifest and anchor per protocol |

Include known-answer tests for CRC, SHA, HMAC, Ed25519, and AES-GCM using standard test vectors. Do not rely solely on calling the same implementation twice for equality, since a shared bug in writer and reader could still pass that test.

## 25. Observability and Operations

Useful metrics and audit events:

- Checksum mismatch counts per file/segment.
- MAC/signature/AEAD verification failures.
- Records with sequence gaps, duplicates, or chain mismatches.
- Current generation and trusted watermark.
- Active `keyId` for writes and active verification key set.
- Restore, quarantine, and rebuild counts.
- Segment/Merkle proof verification latency.
- Anti-rollback rejections of stale snapshots.

Never log secrets, private keys, HMAC keys, or sensitive payloads. On verification failure, log error code, file ID, generation, sequence, and `keyId` for investigation. Avoid infinite automatic retries on a record with an invalid MAC.

## 26. Design Checklist

Before deploying integrity protection, confirm:

- Threat model defines who can modify files, hashes, keys, and backups.
- CRC/checksums are used only for accidental errors.
- Unkeyed hashes are not confused with origin authentication.
- HMAC or signatures cover headers, metadata, and payloads.
- Encoding/canonicalization has a fixed specification.
- Lengths are bounded before allocation.
- Tags are verified before consuming payloads or triggering side effects.
- MAC comparison does not use a hand-written early-exit loop.
- Keys live outside the data files' trust boundary.
- `keyId`, rotation, backup, and revocation policies exist.
- Hash chains/Merkle roots are anchored by MAC, signature, or trusted anchor.
- Anti-rollback checkpoints live outside the domain replaceable alongside the file.
- AEAD nonces are never reused under the same key.
- Manifests and generation metadata are also authenticated.
- Recovery preserves evidence and never auto-repairs bad tags.
- Atomic replace, force, and directory durability are tested on the target filesystem.
- Tests distinguish accidental errors, intentional tampering, replay, and rollback.

Corruption detection and tamper resistance are related but distinct goals. CRC32C and hashes detect altered bytes; HMACs and digital signatures authenticate origin; hash chains and Merkle trees protect relationships across records/blocks; AEAD protects ciphertext and metadata; trusted checkpoints detect rollback. By choosing mechanisms according to the threat model, authenticating both metadata and payloads, keeping keys outside the data boundary, and verifying before recovery/replay, file persistence can reliably detect tampering while maintaining a clear recovery process.
