# Test key rotation

Test key rotation is the activity of testing the entire process of replacing an active cryptographic key with a new key or key version. Testing must confirm that the new key is generated and activated according to policy, applications transition to the new key for new operations, old data can still be processed per policy, access permissions remain properly scoped, and the system can recover if any rotation step fails.

In cryptographic key management, rotation directly affects both security and availability. A faulty transition can render data undecryptable, signatures unverifiable, services unavailable, or allow old keys to remain in use unintentionally. Therefore, key rotation tests must cover cryptographic algorithms, metadata, KMS/HSM, applications, backups, auditing, and operational procedures.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the purpose and types of key rotation in the key lifecycle.
- Distinguish rotation for DEKs, KEKs, signing keys, HMAC keys, and TLS private keys.
- Identify security and integrity invariants that must hold throughout the transition.
- Design test cases for key creation, switching the current version, reading old data, and writing new data.
- Test rewrap, re-encrypt, dual-read, cutover, rollback, and error handling.
- Verify permissions, audit events, backup/restore, and KMS/HSM behavior.
- Build repeatable automated tests without exposing key material.

## 2. What is key rotation?

Key rotation is the process of replacing a key in active use with new key material or switching to a new version of the same key resource. Rotation shortens the duration a single key is used, limits the blast radius if a key is exposed, and supports compliance with cryptographic policies.

A logical key may have multiple versions:

- An older version previously used for encryption or signing.
- A newer version selected for operations generating new data or signatures.
- Older versions potentially retained to decrypt historical data or verify old signatures.
- Versions that may be disabled, scheduled for destruction, or destroyed per policy.

Rotation does not necessarily mean re-encrypting all data immediately. For KEKs in envelope encryption, the system can rewrap encrypted DEKs with the new KEK version while leaving data ciphertext untouched. When a DEK is replaced, data encrypted under the old DEK typically needs to be decrypted and re-encrypted if the goal is migrating data to the new DEK.

Testing must start from the rotation policy: which key types rotate, what schedule or trigger applies, how long old versions are retained, and which versions consumers are permitted to use for each operation.

## 3. Why test rotation?

Rotation is a cross-cutting change affecting multiple components. A unit test verifying that a key generation function returns a result is insufficient to prove the system transitions safely.

Testing helps detect:

1. New keys generated with wrong algorithm, length, purpose, or protection level.
2. Metadata mislabeling the current version or updating non-atomically.
3. Applications continuing to encrypt with the old version after cutover.
4. Historical data becoming undecryptable because the old version was deleted or metadata was lost.
5. Encrypted DEKs not being rewrapped or ciphertexts being overwritten incorrectly.
6. Two concurrent rotation workers creating inconsistent states.
7. Retries creating multiple versions or non-idempotent repeated runs.
8. Rollbacks reverting the system to a compromised or incompatible key.
9. Backups lacking sufficient key references to recover data.
10. Audit logs missing events or recording the wrong principal, key ID, and version.

The objective is to prove the system transitions under control, preserves valid data access, and prevents out-of-policy key usage.

## 4. Distinguishing rotation types to test

| Rotation type | What is replaced | What to test |
|---|---|---|
| DEK rotation | Key directly encrypting data | New ciphertext uses new DEK; old data remains readable or is re-encrypted |
| KEK rotation | Key wrapping DEKs | Encrypted DEKs are rewrapped; application unwraps DEK using new KEK version |
| Signing key rotation | Private key generating signatures | Signer uses new key; verifier accepts valid signatures from old key during transition |
| HMAC key rotation | Secret used to create and verify MACs | Producer and verifier switch versions in sync; invalid MACs are rejected |
| TLS key rotation | Key pair bound to a certificate | Endpoint presents new certificate and matching private key; client/server authenticate |
| KMS automatic rotation | KMS creates new versions per policy | Rotation schedule, version states, encryption/decryption APIs, and audit events |
| Manual rotation | Operator or workflow requests a new version | Approvals, permissions, cutover, monitoring, and error handling |

Do not use a single test suite for every key type. For instance, testing old data after DEK rotation differs from testing verification of signatures produced by an old signing key version.

## 5. Invariants that must hold

An invariant is a condition that must remain true before, during, and after rotation. Defining invariants before writing tests keeps the focus on security behavior rather than merely checking that workflow steps run to completion.

Common invariants:

- **No loss of valid decryption:** data created before rotation remains readable throughout the required retention period.
- **New writes use current version:** all new encryption operations after cutover use the policy-designated version.
- **No silent downgrade:** failures using the new version must not automatically revert the application to writing with the old version unless permitted by policy.
- **No purpose misuse:** key versions are used only for their configured purpose and algorithm.
- **No key material leakage:** tests, logs, reports, and fixtures contain no plaintext private keys or secrets.
- **No privilege escalation:** rotation does not grant extra permissions to unrelated principals.
- **No integrity breakage:** data, authentication tags, MACs, and signatures are verified properly.
- **Traceable state:** every version and transition has an ID, timestamp, actor, and outcome.
- **No premature destruction:** old versions are destroyed only after retention, backup, and data dependency conditions are met.
- **Distributed consistency:** all consumers update to verified state rather than assuming one node represents the entire fleet.

## 6. Building a test strategy

A complete testing strategy should span multiple layers:

| Test layer | Scope | Example |
|---|---|---|
| Unit test | Version management logic, policy, and metadata | Select right current version, reject disabled versions |
| Component test | KMS/HSM adapters, secret stores, and repositories | Create version, fetch metadata, verify permissions |
| Integration test | Application with KMS/HSM and database | Encrypt with new version, decrypt old data |
| Workflow test | End-to-end rotation pipeline | Create, validate, cutover, verify, and retire |
| Failure injection | Network errors, timeouts, quotas, worker crashes | Retries do not leave invalid state |
| Security test | Authorization, isolation, and audit | Unauthorized principal cannot rotate or decrypt |
| Recovery test | Backup, restore, and rollback | Recover data requiring old key versions |
| Performance test | Latency, throughput, and KMS load | Rotation does not overload KMS or services |

Unit tests should use interfaces or fake KMS implementations to test logic quickly. Integration tests must run against KMS/HSM test resources with policies and permissions close to production. Do not replace all integration tests with mocks, as mocks do not verify actual provider behavior, versioning, or authorization.

## 7. Preparing the test environment and data

Before running tests:

1. Use dedicated test projects, accounts, key rings, or HSM partitions.
2. Create keys with purpose, algorithm, and policy matching production, without production data.
3. Create synthetic datasets whose integrity can be verified after encrypt/decrypt.
4. Record initial key ID, version, and state prior to testing.
5. Configure dedicated permissions for test runners and operators.
6. Enable audit logging and identify where to query events.
7. Prepare test resource cleanup procedures aligned with environment retention.

Never use production keys just to test rotation. Never include private keys, plaintext DEKs, or real secrets in fixtures, snapshots, test reports, or repositories. If production-like data is needed, create synthetic data and independent test keys.

Clocks in the test environment must be synchronized if tests depend on effective dates, expiries, or rotation schedules. For time-based tests, prefer clock abstractions or simulated time instead of waiting for real calendar days.

## 8. Testing new key version creation

When rotation starts, the system must generate or request KMS to create new key material/versions per policy.

Required checks:

- The new version has an ID distinct from the old version.
- Key algorithm, size, curve, purpose, and protection level match configuration.
- The new key resides in the right project, key ring, HSM partition, or security domain.
- Exportability and policy are set accurately.
- Initial key state and post-creation state fit the workflow.
- Metadata accurately links the new version to the logical key.
- The creating principal holds appropriate permissions and an audit event is recorded.

Do not test randomness quality by demanding two consecutive keys differ across a small sample and treating that as proof of entropy. CSPRNG and entropy evaluation require specialized methodologies. In application testing, verify that the provider used an approved key generation mechanism and no code derives keys from timestamps or predictable data.

## 9. Testing switching the current version

Creating a new version does not mean applications are using it yet. The system needs an explicit cutover step to determine which version is used for new operations.

Tests should verify:

1. Before cutover, new encryption operations use the old version.
2. After successful cutover, new encryption operations use the new version.
3. Current version metadata updates with the exact key ID and version ID.
4. Consumers observe updated metadata once caches refresh per policy.
5. There is no window where applications fail to find a valid version.
6. If cutover fails, the current version is not partially updated.
7. Different nodes converge on the same state within the allowed synchronization window.

If the system uses an alias or key reference pointing to the current version, test alias updates and cache invalidation. Do not assume changing an alias makes every process immediately observe the change if applications cache locally.

## 10. Testing old data and new data

This is the most critical test group for encryption keys.

Creating data before rotation:

1. Generate synthetic plaintext.
2. Encrypt with the old version.
3. Store ciphertext along with key ID, version, nonce/IV, and required encryption context.
4. Execute rotation and switch current version.
5. Read back old data using the version-aware mechanism.
6. Verify recovered plaintext matches the original data.

Creating data after rotation:

1. Send a new encryption request after cutover.
2. Verify ciphertext metadata points to the new version.
3. Decrypt new data with the new version.
4. Verify plaintext matches and the authentication tag is valid.
5. Verify there is no fallback to the old version when the new version encounters an error.

Example matrix:

| Data | Version creating ciphertext | Expected outcome |
|---|---|---|
| Record A before rotation | v1 | Readable with v1 per policy |
| Record B after rotation | v2 | Readable with v2 |
| Record A after migration | v2 if re-encrypted | Readable with v2; metadata updated consistently |
| Modified ciphertext | v1 or v2 | Decryption fails due to integrity check |
| Ciphertext missing version metadata | Unknown | Handled per explicit policy; no version guessing or privilege widening |

If the application must support multiple versions on read, tests must verify that the version is read from trusted ciphertext or record metadata. Never iterate sequentially through every key in a key ring to "find whichever key decrypts," as this widens access and masks metadata bugs.

## 11. Testing DEK rotation

Since a DEK directly encrypts data, rotation may require transforming ciphertexts.

Two common implementations:

- **Lazy migration:** old data continues using the old DEK version on read; new data uses the new DEK. Old data is re-encrypted upon access or in batches.
- **Bulk re-encryption:** a worker reads old ciphertext, decrypts with the old DEK, encrypts with the new DEK, and updates metadata.

Testing lazy migration:

- Old data remains readable after cutover.
- New writes use the new DEK.
- When an old record is updated, verify whether the system migrates it to the new DEK per policy.
- Metadata is not altered before the new ciphertext is successfully persisted.

Testing bulk re-encryption:

- All records in the target set are processed or have an explicit error state.
- Retries do not corrupt already-converted records.
- Concurrent writes are not overwritten by older data.
- Checkpoints allow resuming after worker crashes.
- Failed records are isolated and can be reprocessed.
- Hashes/checksums or authentication tags are verified after conversion.

Do not delete old DEKs before all retained ciphertexts, backups, replicas, and archives have been converted or have an approved decryption plan.

## 12. Testing KEK rotation and rewrap

KEKs typically protect DEKs via envelope encryption. When replacing a KEK, DEKs can be rewrapped without re-encrypting all data.

Rewrap tests should confirm:

1. The original encrypted DEK is unwrapped using the old KEK version with granted permissions.
2. Plaintext DEK exists only within protected processing memory and is not logged.
3. The DEK is wrapped using the new KEK version.
4. The new encrypted DEK and key reference/version are persisted atomically.
5. Applications retrieve the new DEK and decrypt the original data ciphertext.
6. Unrewrapped records remain readable with the old version during transition.
7. Upon completion, no objects in the migration scope reference the old KEK outside approved exceptions.

Test mid-process rewrap failures. The system must retain the valid old encrypted DEK or have transaction/backup mechanisms to recover. Never overwrite the old encrypted DEK with an unverified new value.

If the old KEK was compromised, rewrapping is appropriate only if DEKs are assessed as still safe. If an attacker could have unwrapped or obtained DEKs, consider generating new DEKs and re-encrypting data.

## 13. Testing signing key rotation

With asymmetric signing keys, rotation requires coordination between signers and verifiers.

Tests must cover:

- Signer uses the new private key version after cutover.
- New signatures verify with the new public key version.
- Signatures created prior to rotation continue verifying during the policy-permitted compatibility window.
- Verifier rejects invalid signatures, altered signatures, or signatures from untrusted key IDs.
- Key ID in tokens, signature envelopes, or metadata points to the right public key.
- JWKS or key registry updates with the new public key and has a cache refresh strategy.
- After retirement, the verifier no longer trusts the old key for new signatures or tokens per policy.

If the system issues JWTs, test kid and JWKS rotation. A verifier may cache JWKS; test cache duration, behavior upon seeing a new kid, and handling when the JWKS endpoint is temporarily unavailable.

Do not delete old public keys immediately if valid tokens or artifacts issued before rotation still need verification. Retention depends on token lifetimes, data retention, and verification policies.

## 14. Testing HMAC rotation

HMAC uses the same secret on both generation and verification sides. Therefore, both sides need a synchronized transition strategy.

A common pattern uses key IDs:

1. Producers begin signing new messages with the new key version.
2. Consumers receive the key ID and look up the corresponding secret from a protected store.
3. During transition, consumers can verify MACs using old and new versions per policy.
4. Once all producers have switched and old message lifetimes expire, retire the old key.

Tests:

- New MACs validate with the new key.
- Old MACs are accepted only during the defined transition window.
- Invalid MACs or non-existent key IDs are rejected.
- Consumers do not try all secrets when a key ID is invalid.
- Producers do not emit new messages with the old key ID after cutover.
- Secret caches are updated and do not retain revoked versions beyond limits.

Do not send HMAC secrets inside messages. Messages should carry only the public key ID or version; secrets are retrieved from a securely managed store.

## 15. Testing permissions and separation of duties

Rotation typically requires distinct permissions: creating versions, updating aliases, reading metadata, using keys, rewrapping, and disabling old versions. Tests must confirm the right principals perform each step.

| Principal | Allowed actions | Actions that must be denied |
|---|---|---|
| Rotation service | Create new version and update current version within assigned scope | Export key material or alter org-wide policies |
| Application workload | Encrypt with current version; decrypt permitted versions | Create keys, rotate, or destroy keys |
| Migration worker | Decrypt source data and encrypt/rewrap target within migration scope | Read keys outside project or tenant |
| Auditor | Read metadata, versions, and audit events | Decrypt, sign, export, or modify policies |
| Key administrator | Administer configuration per approval | Bypass dual control if required by policy |

Test both positive and negative authorization. A successful rotation is insufficient if application workloads inadvertently gain administrative privileges.

If policy requires dual control, tests must verify a single person cannot initiate and self-approve sensitive operations. Check inherited permissions from projects, groups, and service accounts as well.

## 16. Testing concurrency and distribution

Multiple nodes or workers may simultaneously detect that rotation is due. Without coordination, they can create multiple versions, overwrite current versions, or run parallel migrations on the same data.

Scenarios to test:

- Two rotation requests for the same logical key arriving nearly simultaneously.
- Worker restart after creating a version but before updating metadata.
- Worker losing connection after KMS completes the request but before receiving the response.
- Alias update succeeding in the control plane while some nodes still cache the old version.
- Migration worker and application updating the same record concurrently.
- Late or retried events causing workflow state reprocessing.

Expected outcomes:

- Only one rotation workflow holds ownership at a time, or workflows are safely coordinated.
- Duplicate requests do not spawn unintended versions.
- Metadata does not point to an unverified version.
- Records do not suffer lost updates from race conditions.
- Nodes converge on the current version within the designed timeframe.
- Audit trails distinguish attempts, retries, and final outcome.

## 17. Testing idempotency and retries

An operation may succeed at KMS while the client times out before receiving the response. If a retry creates another new version, the system may produce unnecessary versions.

Tests should simulate:

- Timeout before the request reaches KMS.
- Timeout after KMS processes it but before the client receives the response.
- Transient error while updating metadata.
- Error writing the new encrypted DEK.
- Worker termination after each workflow step.
- Retry after state has already transitioned to completed.

The system must use operation IDs, idempotency tokens, or provider status lookup mechanisms where supported. Before repeating a mutation, inspect actual state and resume the workflow from a checkpoint.

Retries need backoff, jitter, retry limits, and error classification. Never retry infinitely on authorization, policy, or configuration errors.

## 18. Testing rollback and recovery

Rollback during rotation does not always mean reverting to the old key for every operation. If rotation was triggered by suspected compromise, do not restore use of a confirmed compromised key.

Rollback tests should be split by scenario:

- Cutover not yet occurred: keep old current version, discard unactivated new version per policy.
- New version active but app deployment failed: restore compatible app configuration while preserving safe key states.
- Incomplete re-encryption: resume from checkpoint or restore records from a valid copy.
- Incomplete rewrap: unconverted records remain readable via old encrypted DEKs during the permitted window.
- Backup restore: required metadata and key versions remain intact, enabling decryption of restored data.

Do not destroy the old version in the same step as cutover. Retirement and destruction require separate conditions, proof of migration completion, and policy approval.

## 19. Testing backup and restore after rotation

Backups may contain ciphertext encrypted with older versions, key reference metadata, and encrypted DEKs. Backing up data alone without retaining access to needed key versions can cause restores to fail.

Restore tests:

1. Create test data and take a backup prior to rotation.
2. Execute rotation per procedure.
3. Restore the backup into an isolated test environment.
4. Verify metadata points to the right key ID/version.
5. Verify KMS/HSM retains the required version and policy permits the restore workload to use it.
6. Decrypt data and verify checksums or contents.
7. Verify audit events record restore/decrypt operations.

Test both older backups and backups created after rotation. Clearly define how long old versions must be retained based on backup retention, archives, and recovery requirements.

## 20. Testing version states and lifecycle

KMS may manage version states such as enabled, disabled, primary, pending destruction, or destroyed. Exact state names and capabilities vary across providers.

Tests must verify:

- The new version is created in the expected state.
- Only one version is marked primary/current if the model requires it.
- Old versions are no longer used for new encryption after cutover.
- Old versions remain usable for decrypt or verify if permitted by policy.
- Disabled versions are rejected properly for prohibited operations.
- Scheduled destruction does not occur prior to retention or approval.
- Destroyed versions cannot be restored or used as if still present.

Do not assume every provider permits the exact same set of operations on a disabled version. Tests must match the actual API contract and policies of the KMS/HSM.

## 21. Testing auditing and monitoring

Rotation must produce a traceable audit trail:

- Who or which workload initiated rotation?
- What are the key ID and old/new versions?
- Who approved and which policy applied?
- When was the new version created, validated, set current, and first used?
- How many consumers have switched over?
- When was the old version disabled, retired, or scheduled for destruction?
- Did any errors, retries, or rollbacks occur?

Tests should verify events contain principal, operation, key ID/version, timestamp, request ID, and outcome per source capabilities. Never log plaintext key material, DEKs, private keys, or secrets.

Monitoring should alert on:

- Rotation due but workflow has not started.
- Rotation failed or stuck in pending state.
- Old version still used for encrypt/sign after cutover.
- New version showing no expected activity after deployment.
- A consumer that has not updated.
- Missing audit events or ingestion lag exceeding thresholds.
- Disable, export, or destroy operations occurring outside a change record.

## 22. Testing KMS/HSM integration

KMS/HSM is the component enforcing policies and cryptographic operations. Integration tests must verify real provider behavior:

- Key versions are created in the right resource and security boundary.
- API returns exact key ID/version and metadata.
- Encrypt/decrypt/sign/verify permissions are enforced per policy.
- Key material is non-exportable if required by policy.
- Rotation APIs or schedulers execute on schedule.
- HSM partitions and quorum/dual control are enforced where applicable.
- Provider errors, quotas, throttling, and service outages are handled properly.
- Audit events are emitted and queryable.

Mocks can simulate errors to test retry logic, but at least one integration test group against the provider's test environment is necessary to confirm semantics for versioning, aliases, disabling, and rotation.

Do not run destroy operations on production keys for tests. If destruction workflows need testing, use test resources with synthetic data and confirm before executing.

## 23. Testing performance and scalability

Rotation can place heavy load on KMS/HSM and storage systems when many keys come due simultaneously. Tests must measure:

- Time to create a new version.
- Encrypt/decrypt/sign latency before and after rotation.
- KMS/HSM throughput when running multiple rotations concurrently.
- Retry counts and throttling rates.
- Metadata update and cache propagation time.
- Total time to rewrap or re-encrypt the full dataset.
- Impact on business requests and p95/p99 latency.

Load-test controlled scenarios: many keys due concurrently, migration running alongside normal traffic, and a slow KMS region. Define concurrency limits, batch sizes, rate limits, and staggered schedules to prevent overload.

Do not run load tests using production keys or production data without an approved plan. Use test resources and enforce cost/quota limits.

## 24. Java integration testing example

The example below illustrates verifying that data encrypted before rotation remains readable and new data uses the current version. The interfaces are hypothetical models; actual adapters must implement against your KMS or key service.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class KeyRotationIntegrationTest {

    private final TestKeyService keys = TestKeyService.createIsolated();
    private final TestEncryptedRepository repository =
            new TestEncryptedRepository(keys);

    @Test
    void oldDataRemainsReadableAndNewWritesUseCurrentVersion() {
        byte[] oldPlaintext = "record-before-rotation".getBytes();
        EncryptedRecord oldRecord = repository.write(oldPlaintext);
        String oldVersion = oldRecord.keyVersion();

        String newVersion = keys.rotateAndActivate(oldRecord.keyId());

        assertNotEquals(oldVersion, newVersion);

        byte[] newPlaintext = "record-after-rotation".getBytes();
        EncryptedRecord newRecord = repository.write(newPlaintext);

        assertEquals(newVersion, newRecord.keyVersion());
        assertArrayEquals(oldPlaintext, repository.read(oldRecord));
        assertArrayEquals(newPlaintext, repository.read(newRecord));
    }
}
~~~

This test must run in an isolated environment. TestKeyService and TestEncryptedRepository are illustrative abstractions, not a vendor API. Production tests should add assertions on audit events, authorization, ciphertext integrity, and resource cleanup.

## 25. Example test for cutover failures

A critical scenario is when creating a new version succeeds but updating the current version fails. The system must not leave metadata half-old and half-new.

~~~text
given:
  currentVersion = v4
  createVersion(v5) succeeds
  activateVersion(v5) returns temporary failure

when:
  rotation workflow retries

then:
  currentVersion remains v4 until activation succeeds
  no new writes reference an unvalidated version
  retry resumes or safely repeats using the same operation identity
  audit records the failed attempt and final result
~~~

Also test when activation succeeded at the provider but the response timed out. On retry, the workflow must query provider state and recognize v5 is already active instead of creating an unnecessary v6.

## 26. Comprehensive test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| KR-001 | Create valid new version | New version ID and accurate metadata |
| KR-002 | Wrong algorithm or purpose | Rotation rejected before cutover |
| KR-003 | Cutover succeeds | New writes use new version |
| KR-004 | Read old ciphertext | Decryption succeeds per policy |
| KR-005 | Read new ciphertext | Decryption succeeds using new version |
| KR-006 | Old version disabled | Operation denied per policy |
| KR-007 | Two concurrent rotation requests | No conflicting current version state |
| KR-008 | Timeout after provider processed | Retry does not create duplicate rotation |
| KR-009 | Rewrap DEK | DEK unwraps with new KEK and old data stays readable |
| KR-010 | Re-encrypt DEK | New ciphertext uses new DEK with valid integrity |
| KR-011 | Signing key rotation | New signatures verify with new public key |
| KR-012 | HMAC key rotation | Producer and verifier switch versions properly |
| KR-013 | Unauthorized principal | Rotation or decryption denied |
| KR-014 | Pre-rotation backup | Restore and decryption succeed |
| KR-015 | Worker crashes mid-migration | Resumes from checkpoint with no data loss |
| KR-016 | Old version still has consumers | Not destroyed before dependencies are handled |
| KR-017 | Audit event | Records accurate actor, key ID, version, and outcome |
| KR-018 | KMS throttling | Backoff and concurrency limits operate properly |
| KR-019 | Current version not yet propagated | Consumers converge or report clear errors |
| KR-020 | Tampered ciphertext | Integrity verification fails |

The test matrix should map to requirements and risk levels. Not every system uses all key types, but relevant scenarios must have expected outcomes and test evidence.

## 27. Rotation completion criteria

A workflow should only be marked complete when all applicable conditions hold:

- The new version has been created, verified, and activated.
- Write consumers are already using the new version.
- Old data remains readable or migration has completed within scope.
- No unintended consumers continue using the old version for new operations.
- Backup/restore and historical data still satisfy retention.
- Permissions of rotation services and applications have not broadened outside policy.
- Audit trails capture all steps and outcomes.
- Monitoring shows no unresolved migration or version mismatch alerts.
- The old version is retained, disabled, or scheduled for destruction per approved decision.

If some data remains unconverted with a plan to process later, the workflow must reflect a partial or pending status instead of reporting completed.

## 28. Common mistakes

- Checking only that KMS returned a new version without verifying applications use it.
- Deleting the old version immediately after cutover, making historical data or backups undecryptable.
- Assuming KEK rotation always requires re-encrypting all data or conversely assuming rewrap always suffices when a DEK was exposed.
- Failing to store key version alongside ciphertext or record metadata.
- Using mocks for all tests and overlooking real KMS/HSM behavior.
- Failing to test timeouts occurring after the provider completed the operation.
- Allowing multiple rotation workers to run concurrently without coordination.
- Non-idempotent retries creating multiple versions or overwriting metadata.
- Rolling back to a compromised key.
- Failing to test deny permissions and inherited permissions.
- Failing to test backup/restore after changing key versions.
- Failing to check audit events, cache propagation, and un-updated consumers.
- Putting real key material into test fixtures or logs.

## 29. Pre-release checklist for rotation workflows

- [ ] Policy defines triggers, schedules, key types, and old version retention.
- [ ] Invariants defined for reading old data, writing new data, and access permissions.
- [ ] Tests run against dedicated KMS/HSM test resources.
- [ ] New key version has right algorithm, purpose, scope, and protection level.
- [ ] Current version updates only after the new version is verified.
- [ ] New ciphertexts reference the exact key ID/version.
- [ ] Old data remains decryptable or has been re-encrypted and verified.
- [ ] Rewrap and re-encryption are distinguished based on DEK exposure status.
- [ ] Signing key/HMAC rotation tested across producers and verifiers.
- [ ] Concurrency, retries, timeouts, and worker crashes tested.
- [ ] Positive/negative authorization and separation of duties pass.
- [ ] Backup/restore works with both old and new versions.
- [ ] Audit events and monitoring reflect accurate states.
- [ ] Rollback cannot revert the system to a compromised key.
- [ ] Explicit criteria met before disabling or destroying old versions.
- [ ] No real key material or secrets in test artifacts.

## Conclusion

Test key rotation must prove the system replaces keys while preserving confidentiality, integrity, and access to valid data. Tests must confirm new versions are generated per policy, activated consistently, and used for new operations, while old versions continue serving historical data during the permitted window. For envelope encryption, distinguish KEK rewrap from data re-encryption when DEKs are affected. Tests must cover access control, concurrency, retries, rollbacks, backup/restore, audits, and KMS/HSM performance. Only retire or destroy old versions after consumers, data, backups, and retention requirements have been verified. A strong test suite makes rotation a predictable, observable, and recoverable change rather than a risky operation in production.
