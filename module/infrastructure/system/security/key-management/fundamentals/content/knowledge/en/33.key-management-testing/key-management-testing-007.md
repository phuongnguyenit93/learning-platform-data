# Test old key decryption

In the **Key management testing** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains how to test the ability to decrypt data encrypted with an old key after the system has rotated keys. A successful rotation does not mean historical ciphertext automatically remains decryptable. Applications, KMS/HSM, metadata, providers, backups, and policies must continue recognizing the old key version for as long as data still needs to be read or recovered.

## 1. What is test old key decryption?

**Test old key decryption** is the testing activity that confirms ciphertext created using previous key material or key versions can still be decrypted accurately under current policy.

This testing is especially important after:

- KEK rotation in KMS/HSM.
- Replacing a key resource or pointing an alias to a new key.
- DEK rotation and data migration.
- Upgrading the JDK, JCE provider, HSM firmware, or KMS client.
- Changing serialization, ciphertext envelope, or metadata formats.
- Migrating data to a new storage, region, account, or system.
- Changing key policies, grants, IAM roles, or encryption contexts.
- Restoring a backup created prior to the most recent rotation.

The goal is not merely testing the decryption algorithm. Tests must confirm the application selects the right key ID/version, uses the right algorithm and parameters, recovers the exact plaintext, passes integrity verification, and complies with access permissions for the old key.

## 2. Why test decryption with old keys?

After rotation, old data may still depend on old keys. If an old key is deleted, wrongly disabled, loses its mapping, or is no longer supported by the provider, data may become unrecoverable even though encrypting new data works normally.

Testing old key decryption helps:

- Detect missing or inaccessible old key versions.
- Confirm ciphertext metadata still points to the right key.
- Verify KMS/HSM still supports decrypt/unwrap using old versions.
- Catch policies that accidentally block decrypt or unwrap.
- Verify backups and archives remain recoverable.
- Check compatibility of new providers/JDKs with legacy ciphertext formats.
- Prove old keys have been properly transitioned to decrypt-only if required by policy.
- Prevent destruction before dependencies and retention periods end.

This testing is part of key lifecycle validation and disaster recovery testing. A passing check on one small file does not prove every partition, tenant, backup, or archive remains readable.

## 3. Distinguishing key rotation from historical decryption

Rotation typically changes the key version used for new operations. Historical decryption capability depends on retaining old key material and required metadata.

| Operation | Impact on old data |
|---|---|
| Creating a new key version under the same logical key | KMS may automatically select the appropriate old version on decrypt, depending on semantics |
| Pointing an alias to a new key resource | Old ciphertext may still require the old key resource |
| Rotating KEK | Old wrapped DEKs may need the old KEK version or must be rewrapped |
| Rotating DEK | Old data ciphertext typically still requires the old DEK until re-encryption finishes |
| Disabling old key | Can block historical decryption even if key material has not been destroyed |
| Destroying old key | Usually permanently eliminates the ability to decrypt ciphertext depending on that key |
| Transitioning old key to decrypt-only | Allows reading old data while preventing new ciphertext creation if supported by the platform |

Do not infer that because rotation completed, the old key can be deleted. Retire or destroy only after confirming all retained data, backups, replicas, archives, and historical signatures no longer need that key, or after a verified migration.

## 4. Layers that must be tested

A complete test should inspect multiple layers:

1. **Key material:** the old key version still exists and can be used per policy.
2. **Key identity:** key ID/version in metadata maps accurately to the old key.
3. **Cryptographic parameters:** algorithm, mode, padding, IV/nonce, tag, and AAD are accurate.
4. **Ciphertext format:** parsers read legacy envelopes or serialization formats properly.
5. **Authorization:** the workload holds the required decrypt/unwrap permissions.
6. **Provider compatibility:** JDK/provider/HSM supports the legacy operation and key type.
7. **Data integrity:** authentication tags, checksums, or signatures are verified.
8. **Application behavior:** the application reads old data through the right code path.
9. **Backup/restore:** old backups can be restored in the intended environment.
10. **Audit:** operations using old keys are logged properly without leaking key material.

A test that merely calls Cipher.doFinal() successfully may fail to test key version resolution, tenant context, backup metadata, or actual production workload permissions.

## 5. Identifying the scope of data dependent on old keys

Before writing tests, determine what types of data the old key protects:

- Database columns, tables, partitions, or snapshots.
- Object storage, archive files, or documents.
- Backups, replicas, exports, and offline copies.
- DEKs wrapped by an old KEK.
- JWTs, webhook signatures, or documents signed by an old signing key.
- Historical TLS certificates/keys and trust chains.
- Encrypted secrets, credentials, or configurations.
- Log archives and audit evidence.

Inventories must link data objects or data classes to key ID, version, algorithm, encryption timestamp, and decryption metadata. If the system does not store version explicitly, determine how KMS or the key resolver locates the right version.

Do not scope tests solely around recently accessed data. Long-term archives, inactive tenants, and DR-only backups may be the sole places still relying on old keys.

## 6. Managing test fixtures and golden ciphertexts

A **test fixture** is sample data prepared to verify known behavior. For old key decryption, good fixtures should be generated by an older release or documented compatible process, then preserved intact along with required metadata.

A fixture may include:

- Original ciphertext.
- Key ID and key version.
- Algorithm, mode, and padding.
- IV/nonce and authentication tag if stored separately.
- AAD or encryption context.
- Format/schema version.
- Expected plaintext or verification digest.
- Application/provider version that generated the fixture.
- Timestamp and purpose of fixture creation.

Fixtures must be protected commensurately with the data they represent. If a fixture contains real ciphertext, classification, access control, and retention still apply. Expected plaintext can be sensitive; prefer synthetic, harmless data or digests when only content verification is needed.

Do not place raw production keys in source code or test resources. For KMS/HSM integration tests, use test keys in an isolated environment with least privilege. If testing readability of production data is required, perform it through an approved procedure with selected records and full auditing.

## 7. Why round-trip tests are insufficient

A standard round-trip test does:

~~~text
plaintext -> encrypt with current key -> decrypt with current key
~~~

It proves the current encrypt/decrypt pair works, but does not prove:

- New code can read ciphertext created by older releases.
- The key resolver selects the right old version.
- Legacy metadata parses accurately.
- KMS/HSM still allows decrypting with the old key.
- Old backups retain all required IVs, tags, AAD, and wrapped DEKs.
- New providers are compatible with legacy formats or parameters.

Therefore, **cross-version tests** are needed: generate fixtures with a previous implementation/version and decrypt with the current implementation. When multiple historical formats exist, maintain representative fixtures for each still-supported format.

## 8. Basic testing workflow

A test plan can follow this sequence:

1. Select the old key and identify its owner, purpose, version, and state.
2. Select a ciphertext fixture generated prior to rotation.
3. Read metadata from the exact source used by the production application.
4. Verify the key resolver returns the exact old key ID/version.
5. Check that the test principal has appropriate decrypt/unwrap permissions.
6. Perform decryption using the right provider and parameters.
7. Compare plaintext against the expected result or check the digest.
8. Verify authentication tag/AAD/integrity.
9. Record audit result and operation timing.
10. Run negative tests with wrong key/version/context.
11. Repeat across critical data types and backups.
12. Document whether the old key must be retained, can be retired, or meets destruction criteria.

Tests must run in an environment matching production across JDK, provider, policy, identity, network, KMS/HSM, and storage. Mocks are useful for unit tests, not as substitutes for integration tests.

## 9. Testing key version resolution

A common bug occurs when ciphertext stores a key ID without a version, or the application uses an alias already pointed to a new key. If the resolver selects the wrong key, decryption can fail or the application might try multiple keys uncontrollably.

Tests must verify:

- Old ciphertext metadata contains the right key identifier.
- Explicit versions take precedence when required by the format.
- Alias resolution follows KMS semantics.
- The key resolver does not substitute the current key for the old key when decryption fails.
- Key ID belongs to the right tenant, purpose, and environment.
- No arbitrary list of keys or cross-tenant keys is tried.
- When a key version does not exist, the application returns a clear error and audits it.

If KMS manages multiple material versions under a logical key, tests must verify the service selects the right old material from ciphertext metadata. If the platform does not expose versions, document the semantics and test using real ciphertexts generated prior to rotation.

## 10. Testing decrypt-only permissions for old keys

In many systems, old keys must remain able to decrypt historical data while being barred from encrypting new data. This is the decrypt-only or retired-use policy model.

Positive tests:

- Workloads reading old data are permitted to decrypt.
- Backup recovery roles are permitted to unwrap within their granted scope.
- KMS/HSM selects the right old key version.

Negative tests:

- Workloads cannot encrypt new data with the old key.
- Workloads cannot sign new messages with a retired signing key.
- Workloads cannot export key material.
- Out-of-scope principals cannot decrypt.
- Tenant A cannot use Tenant B's context.
- Disabled or revoked keys must be denied per policy.

Specific action names and states depend on the platform. Some KMS providers only have enabled/disabled states at the logical key level and do not support per-version decrypt-only directly. In those cases, enforce restrictions at the policy, grant, alias, key version, or application layer as appropriate.

## 11. Testing legacy AES-GCM ciphertext in Java

With AES-GCM, decryption requires the right key, nonce, authentication tag, and AAD. Java JCA typically accepts ciphertext concatenated with the authentication tag in doFinal; nonce is passed via GCMParameterSpec, and AAD via updateAAD.

Example decryption method:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class LegacyAesGcmDecryptor {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public static byte[] decrypt(
            SecretKey oldKey,
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] aad) throws GeneralSecurityException {

        if (oldKey == null || nonce == null
                || nonce.length != NONCE_BYTES
                || ciphertextAndTag == null
                || ciphertextAndTag.length < TAG_BITS / 8) {
            throw new IllegalArgumentException("Invalid encrypted payload");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                oldKey,
                new GCMParameterSpec(TAG_BITS, nonce));

        if (aad != null && aad.length > 0) {
            cipher.updateAAD(aad);
        }

        // doFinal verifies the authentication tag before returning plaintext.
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

This illustrative code assumes the fixture format stores the nonce separately and concatenates ciphertext with tag. If a legacy format stores nonce/tag differently, the adapter must parse that exact format before calling decrypt. Never infer nonce or AAD from ciphertext.

With GCM, if the tag is invalid or AAD is wrong, doFinal typically throws AEADBadTagException. Never return partial plaintext, ignore tag failures, or try another key without trusted metadata.

## 12. JUnit example for fixtures created by older releases

Tests should obtain key versions from an explicitly configured test resolver. Do not hardcode raw key bytes in tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import org.junit.jupiter.api.Test;
import javax.crypto.SecretKey;

class LegacyAesGcmDecryptorTest {
    private final TestKeyResolver keyResolver =
            TestKeyResolver.fromTestKeyStore();

    @Test
    void decryptsFixtureCreatedBeforeRotation() throws Exception {
        LegacyFixture fixture =
                LegacyFixture.load("fixtures/aes-gcm-v1.bin");

        SecretKey oldKey = keyResolver.resolve(
                fixture.keyId(),
                fixture.keyVersion());

        byte[] actual = LegacyAesGcmDecryptor.decrypt(
                oldKey,
                fixture.nonce(),
                fixture.ciphertextAndTag(),
                fixture.aad());

        assertArrayEquals(fixture.expectedPlaintext(), actual);
    }
}
~~~

TestKeyResolver and LegacyFixture are illustrative abstractions, not built-in JUnit or JCA APIs. In real projects, the resolver may call a KMS/HSM integration test service or read test keys from a protected keystore.

This test is valuable when the fixture was produced by an older release and kept unchanged. If the test generates the fixture right before decrypting with the same new implementation, it is merely a round-trip test.

## 13. Testing negative cases and tampering

Old key decryption tests must prove the system rejects invalid data:

- Wrong key version or key ID.
- Wrong key material.
- Wrong nonce/IV.
- Modified ciphertext.
- Modified or truncated authentication tag.
- Mismatched AAD/encryption context.
- Unsupported ciphertext format version.
- Disabled, revoked, or unauthorized key.
- Principal from a different tenant.
- Algorithm or parameters altered outside permitted metadata.

With AEAD such as AES-GCM, modifying ciphertext, nonce, or AAD must fail tag verification. For unauthenticated modes like CBC, separate integrity protection is required and tests must check the MAC/signature before trusting plaintext; valid padding alone does not prove ciphertext was untampered.

Negative tests must never turn into a mechanism that tries every key until one decrypts. Select keys based on authenticated metadata and policy, not on whether plaintext "looks right."

## 14. Testing envelope encryption and old KEKs

In envelope encryption, data is encrypted with a DEK and the DEK is wrapped with a KEK. After KEK rotation, data ciphertext may remain unchanged while the wrapped DEK still depends on the old KEK version.

Tests should verify:

1. The fixture contains ciphertext, wrapped DEK, KEK ID/version, and encryption context.
2. The resolver selects the right old KEK or logical key with matching version semantics.
3. KMS/HSM unwraps the old DEK.
4. The DEK is used to decrypt the ciphertext.
5. AEAD tag/AAD or integrity metadata is verified.
6. Plaintext matches the expected result.
7. The principal only has unwrap permission within the required scope.
8. The old key cannot wrap new DEKs once policy has switched to the new version.

If workflows have rewrapped DEKs with the new KEK, retain pre-rewrap fixtures to test historical recovery paths. Also verify updated metadata accurately links the wrapped DEK to the new KEK version.

Do not log plaintext DEKs, KEK bytes, or wrapped key bytes. Test reports should contain only fixture ID, key ID/version, operation, outcome, and correlation reference.

## 15. Testing backup and restore with old keys

Backups may be created before multiple rotations and only restored months later. Therefore, restore tests must simulate full historical metadata:

- Backup manifest and format version.
- Ciphertext or snapshot.
- Wrapped DEK and KEK ID/version.
- IV/nonce, tag, and AAD/encryption context.
- Provider/JDK compatibility.
- Key policy and recovery workload identity.
- Tenant, region, and storage location mappings.

Test procedure:

1. Select old backups representing each era/format.
2. Restore into an isolated environment.
3. Use a recovery identity with least privilege.
4. Decrypt/unwrap through the old key path.
5. Verify integrity, checksums, and business data.
6. Record recovery duration against RTO/RPO.
7. Verify audit logs and the key version actually used.
8. Delete test data per retention and sanitization policy.

Do not check only that a backup file exists or that KMS reports the key enabled. Only an actual restore verifies the entire dependency chain works.

## 16. Testing after JDK or provider upgrades

A JDK/provider upgrade can change allowed algorithms, transformation support, key formats, parameter handling, or security constraints.

The regression suite must:

- Decrypt golden fixtures from every still-supported legacy format.
- Verify exact transformations and parameter specs.
- Confirm the right provider is selected per policy.
- Verify key types, sizes, and encodings.
- Check certificate paths or signature verification if applicable.
- Verify crypto policies do not block historical algorithms needed for reading.
- Confirm clear errors are reported when algorithms are banned by policy.

Do not weaken algorithm constraints just to make old tests pass. If data uses an algorithm no longer approved, plan migration/re-encryption in a controlled environment with documented exceptions and deadlines.

## 17. Testing old signing key verification

For asymmetric signing keys, historical data often needs old public keys to verify signatures. Tests must:

- Retain old public keys/certificates or corresponding trust metadata.
- Verify signatures created prior to rollover.
- Check issuer, certificate chain, validity, and timestamps under historical policy.
- Verify key ID/kid maps to the right public key.
- Reject invalid signatures, altered payloads, or untrusted keys.
- Ensure old private keys no longer hold signing permissions for new data once retired.

With HMAC, verifiers need the old shared secret and therefore also possess MAC creation capability. You cannot separate verify permission from sign permission merely by naming operations differently if the same secret is shared. Policy must restrict consumers and consider moving to asymmetric signatures when multiple parties only need verification.

## 18. Testing policy, authorization, and key state

Cryptographic decryptability is insufficient if authorization is wrong. Test as well:

| Scenario | Expected outcome |
|---|---|
| Recovery workload within scope, old key retains decrypt permission | Allow |
| Application without historical data read permission | Deny |
| Principal from another tenant | Deny |
| Old key in decrypt-only state per policy | Decrypt allow, encrypt deny |
| Key disabled or revoked | Deny per key state/policy |
| Non-existent key version | Clear error, no arbitrary fallback |
| Wrong encryption context | Deny or authentication failure |
| Export old key material | Deny if policy prohibits export |
| Audit sink unavailable | Handle per operational policy, do not silently drop audits |

Tests must run with workload identities similar to production. Using administrator credentials in tests can mask errors because admins typically hold broader privileges than real applications.

## 19. Testing key retention and destruction guards

One purpose of old key decryption tests is preventing keys from being destroyed before dependencies end.

Automated guards can include:

1. Inventory listing ciphertexts, backups, and archives still dependent on the key version.
2. Test suite decrypting representative fixtures using that key version.
3. Recovery owner confirming backup/restore passed.
4. Consumer telemetry showing no out-of-policy operations.
5. Retention/legal holds checked.
6. Only when all conditions pass is retire/destroy permitted upon approval.

Passing tests alone do not prove no dependent data remains. Fixtures only represent the selected sample set. Combine inventory scans, dependency mapping, backup records, and owner attestation.

Do not auto-destroy old keys simply because the test suite passed. Destruction is a separate lifecycle decision requiring policy and complete evidence.

## 20. Safe management of test data and test keys

Tests must use appropriate data and keys:

- Prefer synthetic plaintext and dedicated test keys.
- Never copy production keys into unit tests or CI environments.
- Never store passwords, raw keys, DEKs, or private keys in repositories.
- Protect fixture ciphertexts if they contain real data or sensitive metadata.
- Restrict access to test KMS/HSM and isolate environments.
- Delete test plaintexts and temporary files per policy.
- Do not write plaintext to test failure outputs or CI artifacts.
- Use a secret manager or HSM test partition for integration tests.
- Avoid reusing the same test key across unrelated pipelines if it increases blast radius.

If tests must verify production data is decryptable, use an approved procedure, limit records, avoid exporting plaintext, and log audits. Never turn test runners into repositories of key material copies.

## 21. Metrics and evidence to retain

A test report should record:

- Test suite/build ID and code version.
- Fixture ID and ciphertext format version.
- Requested key ID/version and actual key version used if provided by source.
- Algorithm, provider, and JDK version.
- Environment, region, and workload identity.
- KMS/HSM request/correlation ID.
- Decryption, integrity verification, and plaintext comparison outcomes.
- Execution duration and error codes.
- Positive/negative/restore test results.
- Reviewer and timestamp.

Do not store raw key material, passwords, plaintext, or wrapped DEKs in reports. To prove plaintext matched, compare in memory and store only a boolean result or a threat-model-appropriate digest.

## 22. Example test matrix

| Test case | Input | Expected outcome |
|---|---|---|
| Legacy fixture decrypt | Ciphertext from old release, old key version | Exact plaintext |
| Current implementation compatibility | Old fixture read by current JDK/provider | Succeeds per supported format |
| Wrong key version | Metadata points to wrong version | Rejected or clear error |
| Wrong AAD | Valid ciphertext, wrong context | Authentication failure |
| Tampered ciphertext | One ciphertext byte altered | Authentication failure |
| Tampered tag | Tag altered | Authentication failure |
| Old key decrypt-only | Decrypt legacy data | Allow |
| Old key encrypt | Create new ciphertext using retired key | Deny |
| Tenant isolation | Context from another tenant | Deny/failure |
| KMS permission revoked | Workload loses decrypt permission | Deny and audit |
| Backup restore | Pre-rotation backup | Restore and integrity check pass |
| Old signing key verify | Historical signature | Verifies per policy |
| Destroy guard | Dependency still present in inventory | Destruction blocked |
| Missing key metadata | Ciphertext missing required key ID/version | Fail closed, do not try arbitrary keys |

Adjust the matrix by key type, algorithm, format, and storage requirements. Not every test case applies to every system; document exclusion reasons to avoid test gaps.

## 23. Troubleshooting when old key decryption fails

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Key not found | Version/resource retired or wrong metadata | Check key inventory, ID/version mapping, and retention |
| Access denied | Principal, grant, or key policy denies decrypt | Check workload identity, action, context, and audit decision |
| InvalidKeyException | Incompatible key type/size/format | Check provider, key encoding, and key metadata |
| NoSuchAlgorithm/NoSuchPadding | JDK/provider dropped transformation support | Check provider and crypto policy; plan migration if algorithm is weak |
| AEADBadTagException | Wrong key, nonce, tag, AAD, or modified ciphertext | Verify fixture metadata and integrity; never ignore tag failures |
| Padding error | Wrong key, corrupted ciphertext, or mismatched parameters | Check format, IV, padding, and ciphertext source |
| Decrypts but data garbled | Metadata/encoding or application parsing bug | Compare fixture version, encoding, and checksums |
| Backup restore fails | Missing wrapped DEK, old KEK, or context | Check manifest, backup metadata, and key retention |
| Fails in one region only | Differing replicas, policies, or providers | Compare key versions, IAM, KMS endpoints, and configuration |

When failures occur, preserve the original ciphertext and metadata for investigation. Never overwrite data with a trial encryption or try different keys until plaintext looks plausible.

## 24. Sequential investigation procedure

1. Confirm fixture/object ID and ciphertext source.
2. Read format version, key ID/version, and algorithm metadata.
3. Check whether the old key still exists, is enabled, and grants decrypt permission.
4. Confirm workload identity and authorization context.
5. Confirm provider, JDK, transformation, nonce/IV, tag, AAD, and encoding.
6. Compare against golden fixtures or test vectors from the release that created the data.
7. Check KMS/HSM audit logs to see which key version was actually invoked.
8. Check backups/replicas and recovery capability if a key/resource is missing.
9. Document findings and open an incident if there are signs of integrity failure or key loss.

Do not log plaintext or key bytes during investigation. If inspecting contents is required, use a controlled environment, synthetic data, or in-memory comparisons.

## 25. Common mistakes

- **Testing only round-trip with new keys:** fails to verify reading historical ciphertexts.
- **Generating fixtures with current code:** does not prove backward compatibility with legacy formats.
- **Not storing key version in metadata:** resolver may choose the wrong key after rotation.
- **Using the new alias to decrypt all ciphertexts:** the alias may no longer point to the old key resource.
- **Deleting old keys right after rotation:** backups and archives may become unrecoverable.
- **Mocking KMS/HSM everywhere:** misses real policy, identity, provider, and network behavior.
- **Using admin credentials in tests:** hides missing permissions on real application workloads.
- **Skipping AAD or encryption context:** ciphertext may not authenticate tenant/purpose accurately.
- **Ignoring AEAD tag failures:** risks accepting tampered data.
- **Trying multiple keys until one decrypts:** masks bad metadata and widens access scope.
- **Using production keys in CI:** increases key material exposure risk.
- **Testing only active data:** misses backups, archives, and low-traffic tenants.
- **Assuming passing tests justify key destruction:** fixtures do not prove absence of all dependencies.
- **Not testing after JDK/provider upgrades:** can break historical data readability.

## 26. Old key decryption testing checklist

- [ ] Inventory established for data still dependent on old key versions.
- [ ] Fixtures created by legacy releases/formats with clear provenance.
- [ ] Fixtures retain key ID/version, algorithm, nonce/IV, tag, AAD, and format metadata.
- [ ] Tests use the target implementation, JDK, and provider.
- [ ] Resolver selects the exact old key/version; no arbitrary fallback.
- [ ] Positive tests verify exact plaintext or digest.
- [ ] Negative tests cover wrong key, wrong AAD, tampering, and authorization denial.
- [ ] Old key decrypt-only tested for both allowed and denied operations.
- [ ] Envelope encryption tests verify unwrapping DEK with old KEK.
- [ ] Backup/restore tests run against pre-rotation backups.
- [ ] Signing/certificate history verified if dependencies exist.
- [ ] Tests run with production-like workload identities.
- [ ] No raw keys, secrets, or plaintext in source, logs, or CI artifacts.
- [ ] Audits log key ID/version, provider, request ID, and outcome.
- [ ] Dependency checks performed before retiring/destroying old keys.
- [ ] Test results reviewed and linked to change/rotation records.

Test old key decryption proves the system can still read data created prior to rotation within the tested fixture and dependency scope. A valuable test uses historical ciphertext, complete metadata, the exact key version, the right provider, and realistic workload identities, while also verifying integrity, backup/restore, and denied cases. Retain old keys until data, archives, and backups no longer depend on them or have undergone a verified migration. Never use a single successful round-trip as evidence that an old key can be destroyed.
