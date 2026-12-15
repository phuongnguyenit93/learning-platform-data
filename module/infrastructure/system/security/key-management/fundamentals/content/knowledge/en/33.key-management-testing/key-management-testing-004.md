# Test encryption and decryption

## Learning Objectives

After this lesson, you will be able to:

- Design tests to verify encryption/decryption according to the proper algorithm and key policy.
- Distinguish round-trip tests, known-answer tests, negative tests, property tests, and integration tests.
- Test AES-GCM/AEAD, nonces, authentication tags, and Additional Authenticated Data (AAD).
- Detect bugs involving wrong key, wrong version, wrong algorithm, wrong encoding, or wrong encryption context.
- Test envelope encryption, KMS/HSM integration, key rotation, and reading historical ciphertexts.
- Write Java JCA and JUnit tests for success cases, tampered data, and invalid keys.
- Test failure handling, concurrency, auditing, backup/restore, and operational risks.
- Build a test suite without exposing raw keys, plaintext, or production data.

## 1. Why test encryption and decryption?

Encryption and decryption are core operations of data protection systems. A small mistake in key selection, nonce, AAD, encoding, or metadata can render data undecryptable, break integrity, or introduce a security vulnerability.

Tests must verify more than encrypting and decrypting back to the right plaintext. The system must also reject modified ciphertexts, use the right key and algorithm, validate metadata, handle key rotation, avoid leaking secrets, and behave properly when KMS/HSM experiences failures.

A good test suite provides evidence for both correctness and security properties. It also helps detect regressions when changing providers, libraries, configurations, storage formats, or key management workflows.

## 2. Required testing layers

| Test layer | Purpose | Example |
|---|---|---|
| Unit test | Test a single crypto function or class | AES-GCM encrypt/decrypt, input validation |
| Known-answer test (KAT) | Compare output against independent test vectors | NIST AES-GCM vectors |
| Negative/security test | Verify invalid data is rejected | Tampered tag, wrong key, wrong AAD |
| Property test | Verify properties across diverse inputs | Round-trip with varying data sizes |
| Integration test | Test provider/KMS/HSM boundaries | Wrap/unwrap DEK, permissions |
| System test | Test end-to-end flows | API storing and reading ciphertext |
| Operational test | Test operations and recovery | Rotation, backup/restore, outage |
| Performance/load test | Measure latency, throughput, and limits | Concurrent encrypt/decrypt |

Do not substitute one layer for another. Unit tests are fast but do not prove KMS policies are right; real integration tests verify providers but should not be the only way to test every edge case.

```mermaid
flowchart TD
    SPEC[Security properties and test plan] --> UNIT[Unit and known-answer tests]
    UNIT --> NEG[Negative and tampering tests]
    NEG --> INT[KMS/HSM integration tests]
    INT --> SYS[System and recovery tests]
    SYS --> GATE{All required checks pass?}
    GATE -->|No| FIX[Block release and investigate]
    GATE -->|Yes| REL[Approve release]
```

## 3. Defining security properties before writing tests

Before creating test cases, determine what the system must guarantee:

- **Confidentiality:** parties without the key cannot read the plaintext.
- **Integrity:** modified ciphertext or metadata must be detected when using AEAD.
- **Authenticity:** only authorized principals/keys can perform the corresponding operations.
- **Key separation:** a key for one purpose or tenant must not be used in place of a key for another purpose/tenant.
- **Correctness:** valid data is recovered intact.
- **Availability/recovery:** data remains readable per policy when rotating or restoring keys.
- **Auditability:** operations are recorded without leaking secrets.

Each property needs both positive and negative tests. For example, verifying successful decryption with the right key must be paired with verifying decryption failure with a different key.

## 4. Round-trip tests are not enough

A round-trip test encrypts plaintext, then decrypts it and compares the result:

```text
plaintext -> encrypt(key) -> ciphertext -> decrypt(key) -> plaintext'
assert plaintext' == plaintext
```

This test is useful for catching basic mistakes, but it can miss many bugs:

- Encrypt and decrypt both share the same broken implementation in the exact same way.
- The test does not detect that modified ciphertext might still be accepted.
- The test does not verify algorithm, key version, nonce, or AAD.
- The test does not detect keys shared improperly across tenants/purposes.
- The test does not cover rotation, serialization, or KMS permissions.

Therefore, round-trip testing is only one part of a test suite. Known-answer, tampering, wrong-key, metadata, integration, and operational tests are also needed.

## 5. Test vectors and known-answer tests

Known-answer tests use a published or independently verified set of inputs/outputs. For AES-GCM, vectors may include key, nonce, plaintext, AAD, ciphertext, and authentication tag.

KATs help detect implementations or providers that do not conform to the expected algorithm. Use test vectors from standard sources such as NIST and verify the library's exact serialization/encoding.

Do not generate expected ciphertext using the function under test and then use that output as the expected value. That approach merely repeats the same bug if the implementation is wrong. When comparing results, distinguish ciphertext from tag and know whether the library appends the tag to the ciphertext or returns it separately.

## 6. Testing AES-GCM/AEAD

AES-GCM is authenticated encryption with associated data (AEAD). It provides confidentiality and integrity/authenticity for ciphertext along with AAD.

A single encryption typically uses:

- An AES key of a profile-allowed length, typically 128 or 256 bits.
- A 96-bit nonce/IV per common GCM profiles.
- Plaintext to protect.
- Optional AAD, which is authenticated but not encrypted.
- An authentication tag, typically 128 bits.

Tests must verify decryption succeeds with the right key, nonce, and AAD, and is rejected when ciphertext, tag, nonce, or AAD mismatches. With GCM, never reuse a nonce under the same key. Nonce reuse can severely compromise both confidentiality and integrity.

## 7. Nonce and IV tests

Nonces do not need to be secret, but must satisfy mode requirements. For AES-GCM, every encryption under the same key must have a unique nonce.

Tests should verify:

- Nonce length conforms to the selected profile.
- The nonce is stored with the ciphertext for decryption.
- Nonces are not reused when encrypting multiple messages with the same key.
- The nonce generator handles concurrency and restarts as designed.
- Upon key rotation, the nonce namespace/counter does not collide with another key version if design requires global uniqueness.
- The nonce is not truncated, endian-swapped, or mis-encoded during serialization.

Random 96-bit nonce generation has a non-zero collision probability. At high volumes, set an invocation limit per key and evaluate collision risk; a durably managed counter/sequence strategy may be required. Testing a few hundred iterations does not prove uniqueness in production.

## 8. AAD tests

AAD is data that is authenticated but not encrypted. It is well-suited for binding ciphertext to metadata such as tenant ID, record ID, schema version, or purpose.

Example AAD:

```text
tenant=tenant-42
record=invoice-9001
purpose=invoice-data
format=v2
```

Tests must verify:

- Decryption succeeds with the right AAD.
- Decryption fails when tenant, record, purpose, or version changes.
- AAD serialization remains stable across application versions.
- AAD is not skipped when a field is missing.
- Sensitive metadata is not unnecessarily placed into AAD since AAD is unencrypted.

Both sides must construct the exact same AAD byte sequence. Use canonical encoding with version, length, or unambiguous formatting; arbitrary string concatenation can allow different structures to produce identical byte representations.

## 9. Testing authentication tags

With AEAD, the tag confirms that ciphertext and AAD have not been modified under the corresponding key/nonce. If the tag is invalid, decryption must fail and plaintext must not be returned to the caller.

Cases to test:

- Tag modified by one bit.
- Tag truncated or missing.
- Ciphertext modified.
- Nonce modified.
- AAD modified.
- Tag from a different message.
- Ciphertext/tag spliced from two different records.

Do not handle tag errors by returning partial plaintext or falling back to unauthenticated decryption. Application-layer APIs should translate errors into a safe failure outcome and avoid fine-grained error distinctions that help attackers build an oracle.

## 10. Wrong-key and key-selection tests

Decryption with a different key must fail for AEAD. Tests should use two independent keys, not the same key bytes under a different alias.

Also test key selection:

- The resolver selects the right key matching the ciphertext's `keyId`/`keyVersion`.
- Unknown key IDs must be rejected.
- Disabled/revoked keys must not be used contrary to policy.
- Tenant A's key must not decrypt Tenant B's records.
- Signing keys must not be used as encryption keys when policy separates purposes.
- Do not fall back to a default key when metadata is missing or invalid.

The key ID in a ciphertext envelope is untrusted metadata until authenticated and checked against inventory/policy.

## 11. Input validation and boundary tests

Crypto APIs must handle invalid inputs clearly:

- `null` key, nonce, ciphertext, or metadata.
- Keys with unsupported algorithms or sizes.
- Incorrect nonce lengths.
- Ciphertext shorter than the minimum tag size.
- Oversized AAD or invalid encoding.
- Empty payloads, single-byte payloads, large payloads, and payloads near limits.
- Truncated ciphertext or trailing bytes outside the format.
- Non-existent key IDs/versions.
- Unsupported metadata versions.

Enforce size limits before allocating buffers or calling KMS. Oversized inputs can cause memory exhaustion, CPU exhaustion, or abnormal KMS costs.

## 12. Encoding and serialization tests

Ciphertext is often stored in binary fields or encoded as Base64URL/Base64. Serialization bugs can prevent decryption or alter bytes.

Tests must include:

- Binary round-trip through databases/files/message brokers.
- Base64URL padding and alphabet per the chosen format.
- UTF-8 plaintext with Vietnamese characters, emojis, and combining characters.
- Null bytes and arbitrary binary data.
- JSON/CBOR/protobuf field mapping and versioning.
- Ensuring nonce, tag, wrapped DEK, and key ID fields are not swapped.
- Backward compatibility when reading older format versions.

Do not convert binary plaintext to a default String. Decode UTF-8 only when plaintext is actually text and the encoding is defined.

## 13. Testing key length and algorithm policy

Tests must verify keys are generated or loaded with the right type:

| Algorithm | Typical checks |
|---|---|
| AES | Key length 128/192/256 bits per policy/provider |
| HMAC-SHA-256 | Secret key with baseline entropy/length |
| RSA | Modulus size and public exponent per profile |
| EC | Allowed curve and valid key pair |
| EdDSA | Key type/profile and provider support |

Do not check only `key.getAlgorithm()`. Check key type, size/curve, and provider metadata where supported by the API. Tests must reject algorithms outside the allowlist, weak key sizes, or keys unsuitable for the operation.

## 14. Testing key separation and purpose binding

One key should not be used for multiple purposes simply because the API permits it. Tests should verify:

- Encryption keys are distinct from signing keys.
- KEKs are distinct from DEKs.
- Production and staging keys are independent.
- Keys across tenants or data domains are isolated as designed.
- Purpose in metadata matches policy and AAD/encryption context.
- Key aliases do not accidentally point to a different key resource.

Test cross-tenant, cross-environment, and cross-purpose access. All must be denied or restricted per policy.

## 15. Envelope encryption tests

Envelope encryption typically uses a DEK to encrypt data and a KEK to wrap the DEK. Tests must verify the entire chain:

1. Generate a random DEK.
2. Encrypt plaintext using the DEK and AEAD.
3. Wrap the DEK with the KMS/HSM KEK.
4. Store ciphertext, nonce, tag, AAD, wrapped DEK, and key reference.
5. On read, unwrap the DEK with the right KEK and encryption context.
6. Decrypt the payload with the DEK and verify AAD.
7. Clear/release plaintext DEK references as supported by the runtime.

Tests must verify ciphertext cannot be decrypted if the wrapped DEK, KEK, context, or AAD is wrong. Distinguish KMS-authenticated encryption context from AAD used in AES-GCM; both may contain similar information, but they are verified at different boundaries.

## 16. KMS/HSM integration tests

Integration tests must verify actual provider behaviors:

- Workload identity is authenticated properly.
- The principal has permissions for the right operation on the right key.
- `GenerateDataKey`, `Encrypt`, `Decrypt`, `WrapKey`, `UnwrapKey`, or `Sign` are called with accurate semantics.
- Key policies and encryption contexts are enforced.
- Disabled, pending deletion, or revoked keys are handled per policy.
- Timeouts, throttling, and service unavailability do not leak plaintext.
- Audit events contain principal, key ID, operation, and request ID.

Use sandbox accounts, test partitions, or test keys. Do not run destructive tests on production keys or production data.

## 17. Rotation and backward decryption tests

When rotating keys, systems often must read ciphertext created by old key versions for a period of time. Tests must verify:

- New ciphertext uses the new key version.
- Old ciphertext remains decryptable with the old key version while permitted.
- Metadata resolvers select the right version for each record.
- New data is not accidentally written using a retired key.
- Once policy revokes the old key, the system denies it as planned.
- Rewrapping the DEK does not alter plaintext or AAD.
- Backups/restores retain sufficient key versions to read retained data.

Do not delete an old key immediately when a new key is created. Retirement must be based on dependency scans, retention, and recovery evidence.

## 18. Backup and restore tests

Ciphertext backups lacking necessary keys or metadata may make data unrecoverable. Recovery tests must cover:

- Backing up ciphertext, nonce, tag, AAD, and wrapped DEK.
- Backing up/replicating key metadata and version references.
- KMS/HSM key backup or recovery via supported mechanisms.
- Restoring to permitted environments/regions.
- Verifying authorization and encryption context after restore.
- Decrypting sample records and comparing against test fixture hashes/plaintexts.
- Verifying the audit trail for restore and key access.

A successful backup job does not prove data can be decrypted. Only periodic restore tests verify the actual dependency chain.

## 19. Java JCA: AES-GCM implementation for testing

The Java 17 example below models AES-GCM. Nonces are supplied via `NonceSource` so tests can control them; production must implement an appropriate nonce source and guarantee nonces are never reused under the same key.

```java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

interface NonceSource {
    byte[] nextNonce();
}

record Ciphertext(byte[] nonce, byte[] value) {
    Ciphertext {
        nonce = nonce.clone();
        value = value.clone();
    }

    @Override
    public byte[] nonce() {
        return nonce.clone();
    }

    @Override
    public byte[] value() {
        return value.clone();
    }
}

final class AesGcm {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private AesGcm() {}

    static Ciphertext encrypt(SecretKey key, byte[] plaintext,
                              byte[] aad, NonceSource nonceSource)
            throws GeneralSecurityException {
        byte[] nonce = nonceSource.nextNonce();
        if (nonce == null || nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid GCM nonce length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        if (aad != null) {
            cipher.updateAAD(aad);
        }
        return new Ciphertext(nonce, cipher.doFinal(plaintext));
    }

    static byte[] decrypt(SecretKey key, Ciphertext encrypted,
                          byte[] aad) throws GeneralSecurityException {
        byte[] nonce = encrypted.nonce();
        byte[] value = encrypted.value();
        if (nonce.length != NONCE_BYTES || value.length < TAG_BITS / 8) {
            throw new IllegalArgumentException("Malformed GCM payload");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        if (aad != null) {
            cipher.updateAAD(aad);
        }
        return cipher.doFinal(value);
    }
}
```

`Cipher.doFinal` verifies the tag before returning plaintext on success. Applications must handle `AEADBadTagException` as an authentication error and not fall back to unauthenticated modes. Defensive copying in the record prevents callers from mutating stored arrays after object creation. This is an illustrative example; production also requires nonce uniqueness management, input limits, metadata versioning, and error handling.

## 20. Java JUnit: round-trip and tampering tests

The JUnit 5 example below tests round-trip, wrong key, modified AAD, and altered ciphertext/tag. The counter nonce source is used only in tests for repeatability; never use a per-process resetting counter as a production nonce without a durable uniqueness mechanism.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HexFormat;
import java.util.concurrent.atomic.AtomicLong;
import javax.crypto.AEADBadTagException;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

final class AesGcmTest {
    private SecretKey key;
    private SecretKey otherKey;
    private NonceSource nonceSource;

    @BeforeEach
    void setUp() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        key = generator.generateKey();
        otherKey = generator.generateKey();

        AtomicLong counter = new AtomicLong(1);
        nonceSource = () -> {
            byte[] nonce = new byte[12];
            long value = counter.getAndIncrement();
            for (int i = 0; i < 8; i++) {
                nonce[11 - i] = (byte) (value >>> (8 * i));
            }
            return nonce;
        };
    }

    @Test
    void roundTripPreservesPlaintext() throws Exception {
        byte[] plaintext = "Invoice data".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] aad = "tenant-42|invoice-9|v1".getBytes(java.nio.charset.StandardCharsets.UTF_8);

        Ciphertext encrypted = AesGcm.encrypt(key, plaintext, aad, nonceSource);
        byte[] recovered = AesGcm.decrypt(key, encrypted, aad);

        assertArrayEquals(plaintext, recovered);
    }

    @Test
    void matchesNistAesGcmEmptyPlaintextVector() throws Exception {
        SecretKey vectorKey = new SecretKeySpec(new byte[16], "AES");
        NonceSource zeroNonce = () -> new byte[12];

        Ciphertext encrypted = AesGcm.encrypt(
                vectorKey, new byte[0], new byte[0], zeroNonce);

        assertArrayEquals(
                HexFormat.of().parseHex("58e2fccefa7e3061367f1d57a4e7455a"),
                encrypted.value());
        assertArrayEquals(new byte[0],
                AesGcm.decrypt(vectorKey, encrypted, new byte[0]));
    }

    @Test
    void wrongKeyIsRejected() throws Exception {
        Ciphertext encrypted = AesGcm.encrypt(
                key, new byte[] {1, 2, 3}, null, nonceSource);

        assertThrows(AEADBadTagException.class,
                () -> AesGcm.decrypt(otherKey, encrypted, null));
    }

    @Test
    void changedAadIsRejected() throws Exception {
        byte[] aad = "tenant-A".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Ciphertext encrypted = AesGcm.encrypt(
                key, new byte[] {4, 5, 6}, aad, nonceSource);

        assertThrows(AEADBadTagException.class,
                () -> AesGcm.decrypt(key, encrypted,
                        "tenant-B".getBytes(java.nio.charset.StandardCharsets.UTF_8)));
    }

    @Test
    void modifiedCiphertextIsRejected() throws Exception {
        Ciphertext encrypted = AesGcm.encrypt(
                key, new byte[] {7, 8, 9}, null, nonceSource);
        byte[] changed = encrypted.value();
        changed[0] ^= 0x01;
        Ciphertext tampered = new Ciphertext(encrypted.nonce(), changed);

        assertThrows(AEADBadTagException.class,
                () -> AesGcm.decrypt(key, tampered, null));
    }

    @Test
    void modifiedTagIsRejected() throws Exception {
        Ciphertext encrypted = AesGcm.encrypt(
                key, new byte[] {10, 11, 12}, null, nonceSource);
        byte[] changed = encrypted.value();
        changed[changed.length - 1] ^= 0x01;
        Ciphertext tampered = new Ciphertext(encrypted.nonce(), changed);

        assertThrows(AEADBadTagException.class,
                () -> AesGcm.decrypt(key, tampered, null));
    }

    @Test
    void modifiedNonceIsRejected() throws Exception {
        Ciphertext encrypted = AesGcm.encrypt(
                key, new byte[] {13, 14, 15}, null, nonceSource);
        byte[] changedNonce = encrypted.nonce();
        changedNonce[0] ^= 0x01;
        Ciphertext tampered = new Ciphertext(changedNonce, encrypted.value());

        assertThrows(AEADBadTagException.class,
                () -> AesGcm.decrypt(key, tampered, null));
    }
}
```

The test uses `AEADBadTagException` for wrong key/AAD/tag under standard providers. Some providers may wrap different exceptions at a higher layer; application tests should check the adapter's public error contract rather than relying on provider messages.

## 21. Testing nonce uniqueness and concurrency

Nonce reuse is a critical vulnerability for GCM. Tests should focus on the actual nonce allocation mechanism, not merely its length.

Verification approaches:

- For counter-based nonces, verify the counter increments monotonically and does not reset on restart/scale-out.
- For distributed workers, verify each worker has a dedicated namespace/prefix or uses a safe shared allocator.
- For random nonces, track usage counts per key and adhere to the profile's collision risk limit.
- Run concurrency tests to detect race conditions in the allocator.
- Test overflow and behavior when nonce space is exhausted: must stop or rotate the key, never wrap the counter.
- Verify backup/restore does not roll back the counter to an older value while the key remains in use.

A concurrency test can collect nonces across multiple threads and verify zero duplicates within the test set. That result provides evidence for the implementation during the test window, not a mathematical proof for every run.

## 22. Testing empty, binary, and large payloads

AES-GCM can process empty plaintext and still produces an authentication tag. Tests should include:

- Empty plaintext and empty AAD.
- Single byte, block boundaries, and non-block-aligned data sizes.
- Vietnamese UTF-8 text, emojis, and combining characters.
- Binary data containing `0x00`, `0xFF`, and all byte values.
- Payloads near application limits.
- Large payloads via chunking/streaming APIs if supported.

If using streaming encryption, tests must verify chunk ordering, final tag, mid-stream abort, and ensuring unauthenticated plaintext is never released. With GCM, decrypted data must not be processed until the final tag is verified.

## 23. Testing deterministic vectors and randomized properties

These two test groups serve different purposes:

- **Deterministic vector:** uses fixed key, nonce, plaintext, and AAD to compare output against an independent expected value.
- **Randomized/property test:** generates diverse plaintexts, AADs, and keys to verify round-trip, crash resistance, and boundary handling.

KATs must be strictly reproducible. Property tests can log their seed to reproduce failures. Never substitute random tests for KATs, and never treat a passing random test suite as proof that an algorithm is secure.

Randomness tests should verify that APIs invoke the right CSPRNG/provider and do not use `java.util.Random` to generate keys/nonces. Statistical tests over small output samples do not prove entropy or CSPRNG quality.

## 24. Serialization, schema versions, and metadata migration

Ciphertext is typically stored with metadata such as:

- Format version.
- Algorithm and tag length.
- Key ID/version.
- Nonce/IV.
- AAD or metadata needed to reconstruct AAD.
- Ciphertext and authentication tag.
- Wrapped DEK and KEK reference if using envelope encryption.

Migration tests must read legacy formats, write new formats, and reject unsupported versions. Do not take `alg` or `keyId` from an untrusted payload and execute arbitrarily; check an allowlist and bind against the key inventory.

If AAD is constructed from metadata, verify metadata cannot be modified outside the authenticated boundary. Canonical metadata may need to be included in AAD and re-checked after decryption.

## 25. Testing key rotation and key revocation

Rotation tests must verify writer/reader flows across multiple versions:

1. Create ciphertext with key version 1.
2. Create key version 2 and switch writers to version 2.
3. Decrypt version 1 ciphertext with key version 1 while permitted by policy.
4. Decrypt version 2 ciphertext with key version 2.
5. Rewrap/re-encrypt data as planned.
6. Disable/revoke version 1 and verify rejection behavior matches policy.
7. Restore backups and verify necessary key versions remain available.

Do not test revocation by destroying the sole key holding critical data. Use dedicated test keys and a recoverable environment.

## 26. Negative tests for authorization and tenant isolation

Encryption can be algorithmically sound yet wrong in authorization. Tests should verify:

- Principals without decrypt permission are denied.
- Tenant A workloads cannot decrypt Tenant B ciphertexts.
- Staging identities cannot access production keys.
- Read-only/auditor identities cannot invoke decrypt.
- Disabled, scheduled for deletion, or revoked keys are not used outside policy.
- Wrong encryption contexts are rejected by KMS.
- Spoofed or unknown key references are rejected without fallback.
- Permission caches do not continue granting access after revocation beyond the policy window.

Do not assert only HTTP 403/exceptions; verify no plaintext is returned, no side effects occur, and audits log the right principal/action/decision.

## 27. Failure injection and resilience tests

KMS/HSM or providers can time out, throttle, experience network partitions, or return transient errors. Tests must simulate:

- KMS unavailable before encrypt/decrypt.
- Timeout after the server executed the operation but before the client received the response.
- Repeated request retries.
- Expired HSM sessions or unavailable slots/partitions.
- Expired credentials or broken workload identity federation.
- Audit sink failing to receive events.
- Keys disabled while workloads are running.
- Provider changes or missing algorithm support after upgrades.

Retries must distinguish transient errors from authentication/tag/policy errors. Do not retry infinitely on wrong key or tag; never automatically fall back to another key. For encryption, retrying after a timeout must address nonce reuse risk and duplicate records via an idempotent design.

## 28. Concurrency and performance tests

Load tests should measure latency, throughput, allocations, queueing, and KMS request rates. In Java, verify that `Cipher` instances are created per operation/thread since `Cipher` is not designed for concurrent sharing across threads.

Measure separately:

- Local AES-GCM encrypt/decrypt.
- KMS wrap/unwrap or GenerateDataKey.
- Network latency and retries.
- Serialization/deserialization.
- Cold start/provider initialization.
- Concurrent nonce allocation.

Do not trade off nonce uniqueness, tag length, or key strength for throughput. Apply quotas/rate limits and backpressure to prevent KMS cost spikes or denial of service.

## 29. Provider, FIPS, and compatibility tests

Java JCA may choose different providers depending on runtime and configuration. Tests should verify the actual provider:

- `Cipher.getInstance` selects the expected provider.
- AES key sizes and GCM parameters are supported.
- Providers do not silently fall back to a different transformation.
- JDK/provider upgrades do not alter ciphertext format.
- HSM-backed key handles work through the right provider.
- FIPS mode uses a validated module/provider within the required scope.

An algorithm name appearing in JCA does not prove a provider is FIPS validated. If compliance requires it, verify certificates, module versions, operating modes, and deployment boundaries.

## 30. Testing logging, error handling, and side-channel behavior

Tests must ensure cryptographic errors do not expose plaintext or key material:

- Logs contain no raw keys, passwords, plaintext DEKs, or bearer tokens.
- Exceptions do not return sensitive ciphertext/tag/AAD outside policy.
- APIs do not leak overly granular errors that help attackers probe ciphertexts or keys.
- No partial plaintext is returned before AEAD tag verification.
- Decrypted data is not written to unprotected temporary files.
- Metrics do not use raw key IDs or tenant secrets as high-cardinality labels.

Timing behavior of cryptographic providers is generally hard to verify with ordinary unit tests. Use evaluated primitives and providers, avoid rolling your own constant-time crypto, and conduct security reviews for APIs that could expose oracles.

## 31. Testing backups, recovery, and disaster recovery drills

Disaster recovery drills must prove the organization can recover both ciphertext and valid key access.

A drill may:

1. Restore the database/object store to a test environment.
2. Restore key references, wrapped DEKs, and metadata.
3. Verify KMS/HSM key backups/replicas per supported procedures.
4. Grant least-privilege workload identity to the recovery service.
5. Decrypt sample records with the right context/AAD.
6. Compare plaintext with test fixtures or stored digests.
7. Verify audits and approvals for the restore operation.
8. Revoke temporary permissions after the drill.

Do not export private keys or KEKs outside their boundaries just to make DR tests easier if architecture requires keys to be non-exportable.

## 32. Test data and test key management

Tests must use dedicated keys and data fixtures. Do not copy production keys or personal data into local tests, CI artifacts, or bug reports.

Principles:

- Generate fresh test keys via CSPRNG or a KMS test account.
- Use synthetic plaintext structured similarly to real data.
- Set owners, purposes, and expirations for test keys.
- Isolate keys per CI job/environment when needed.
- Delete/disable test keys after tests per lifecycle policy.
- Do not commit fixed key bytes into repositories.
- For KATs, use controlled public vectors strictly for testing.
- Restrict read access to test artifacts and logs.

If a test requires fixed keys/nonces to reproduce vectors, use them only in isolated test fixtures; never reuse those fixtures to encrypt real data.

## 33. Case study: AAD failure after schema change

An invoice service stores invoices encrypted with AES-GCM. Version 1 constructed AAD from `tenantId + "|" + invoiceId`. A later version changed the serializer and added a schema version, but an older node still built AAD in the previous format. New ciphertexts were written successfully, but some nodes could not decrypt due to mismatched AADs.

Existing tests only ran round-trips within the same version and missed the issue. The team added cross-version compatibility tests, stored the AAD format version alongside ciphertext, adopted canonical encoding, and created KATs for metadata. Negative tests verified that changing tenant or invoice ID causes decryption to fail. Rollout kept readers supporting the old format during migration; writers switched to the new format only after all readers were ready.

The lesson is that AAD is part of the authenticated contract. It requires versioning and backward compatibility just like the ciphertext format, and must not be treated as an arbitrary auxiliary string.

## 34. Encryption and decryption testing checklist

- [ ] Round-trip tests with both text and binary plaintexts.
- [ ] Known-answer tests from independent test vectors.
- [ ] Tests for wrong key, wrong nonce, wrong AAD, and modified tag/ciphertext.
- [ ] Tests for nonce length, uniqueness, concurrency, and restart behavior.
- [ ] Tests for key size, algorithm allowlist, and provider selection.
- [ ] Tests for empty, boundary, large, and malformed inputs.
- [ ] Tests for serialization, encoding, and metadata version migration.
- [ ] Tests for key separation, tenant isolation, and purpose binding.
- [ ] Tests for envelope encryption wrap/unwrap and encryption context.
- [ ] Tests for KMS/HSM permissions, timeouts, throttling, and unavailability.
- [ ] Tests for rotation, old ciphertext decryption, revocation, and rewrap.
- [ ] Tests for backup/restore and disaster recovery.
- [ ] Tests for concurrent load, nonce allocator, and rate limits.
- [ ] Tests ensuring logs/errors do not expose keys or plaintext.
- [ ] Tests for audit events and correlation IDs.
- [ ] Dedicated test keys/data used, no production secrets.
- [ ] CI gates for KATs, negative security tests, and integration tests.
- [ ] Compatibility tests before changing providers/JDKs/schemas.

## 35. Self-check questions

**1. What does a round-trip test verify?**

It verifies that data encrypted and then decrypted with the right configuration is recovered intact.

**2. Why are round-trip tests not enough?**

They can miss shared encrypt/decrypt bugs, tampering, key selection, AAD, rotation, and provider issues.

**3. What are known-answer tests used for?**

Comparing an implementation against independent expected outputs from trusted test vectors.

**4. What properties does AES-GCM provide?**

Confidentiality and integrity/authenticity for ciphertext along with AAD.

**5. Does a GCM nonce need to be secret?**

No, but it must be unique under the same key per the GCM profile.

**6. Is AAD encrypted?**

No. AAD is authenticated but remains readable.

**7. What must decryption do if the tag is invalid?**

Reject and return no plaintext to the caller.

**8. Why are wrong-key tests needed?**

To verify proper key selection and ensure ciphertext cannot be decrypted using unrelated keys.

**9. What should nonce generator tests cover?**

Uniqueness, concurrency, restarts, overflow, and per-key usage limits.

**10. How does KMS encryption context differ from GCM AAD?**

They are verified at different boundaries; encryption context binds to the KMS operation, whereas GCM AAD binds to the AEAD payload.

**11. What should envelope encryption tests verify?**

DEK generation, payload encryption, DEK wrap/unwrap, context, AAD, and accurate decryption.

**12. Why are key rotation tests needed?**

To ensure old data remains readable during migration and the new key is used properly.

**13. Should old keys be destroyed immediately after rotation?**

No. Dependencies, backups, retention, and recovery must be handled first.

**14. What should serialization tests cover?**

Binary, Base64, UTF-8, nonce/tag mapping, and format version compatibility.

**15. Why shouldn't `java.util.Random` be used to generate nonces/keys?**

It is not a CSPRNG and is unsuitable for generating cryptographic material.

**16. Do random tests prove a CSPRNG is secure?**

No. Providers/APIs must be verified and implementations evaluated; small statistical tests do not prove entropy.

**17. Why shouldn't a `Cipher` be shared across multiple threads?**

`Cipher` is stateful and is not designed for concurrent use across threads.

**18. Does a successful backup test prove restore works?**

No. A restore drill and sample data decryption with full key dependencies are required.

**19. Should plaintext be logged on decryption errors for debugging?**

No. Use correlation IDs, key references, and error categories; keep plaintext out of logs.

**20. Why is AAD compatibility testing needed?**

Changing how AAD is constructed causes tag verification to fail even if ciphertext and keys remain unchanged.

## 36. Conclusion

Encryption and decryption tests must prove both the ability to recover valid data and the ability to reject invalid or modified data. Round-trip tests are a starting point; known-answer, tampering, wrong-key, nonce/AAD, serialization, key separation, envelope encryption, KMS/HSM, rotation, and recovery tests form a test suite with sufficient depth.

In Java, use trusted JCA/providers and explicitly test AEAD contracts. With AES-GCM, ensure nonces are never reused under the same key, verify tags before releasing plaintext, and bind metadata via AAD. Test keys, test data, audits, and CI pipelines must be managed separately from production secrets. A system should only be deployed to production once correctness, authorization, lifecycle, and recoverability have all been verified.
