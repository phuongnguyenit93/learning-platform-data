# Test key recovery: Testing cryptographic key recoverability

**Test key recovery** is the activity of verifying whether an organization can restore and reuse valid cryptographic keys after device loss, KMS/HSM failure, accidental deletion, backup corruption, or regional outage. A passing test must prove that the recovery procedure, access permissions, metadata, and dependencies all work; merely seeing a backup file or receiving a successful restore response is insufficient to conclude data can be decrypted.

Cryptographic keys often protect data longer than the lifetime of a single server or application. When a key is lost, ciphertext can become unreadable. When the wrong key version is restored, the application may run yet fail to decrypt historical data. Therefore, recovery tests must verify key material, key version, algorithm, policy, wrapping hierarchy, usage permissions, and encrypted data.

In cryptographic key management, recovery must follow approved mechanisms of the KMS/HSM, backup system, or key escrow. Sensitive keys should not be exported into test environments merely to compare bytes. Verify via appropriate cryptographic operations, such as decrypting a known fixture, verifying a signature, or unwrapping a test DEK.

## 1. Objectives of Test key recovery

A recovery test must answer these questions:

- Does the backup exist, remain intact, and belong to the exact key ID/version?
- Was the backup created from a trusted source and protected against tampering, deletion, or unauthorized access?
- Are sufficient metadata, algorithms, providers, wrapping keys, policies, and dependency info present for recovery?
- Can operators execute restore using the proper identity and approval workflow?
- Can the target HSM/KMS or system restore the key in the expected state and purpose?
- Can applications perform required cryptographic operations using the restored key?
- Do historical data, wrapped DEKs, signatures, or certificates continue working as required?
- Does recovery time meet RTO and data loss meet RPO?
- Do audit logs record who requested, approved, executed, and verified the process?

Recovery tests also uncover faulty assumptions: a backup containing only metadata without key material, a backup depending on another already-destroyed KEK, an HSM backup unable to restore to a target security domain, or decrypt permissions revoked after role changes.

## 2. Distinguishing recovery, restore, rotation, rekey, and regeneration

These operations have different objectives:

| Term | Meaning | Preserves ability to process historical data? |
|---|---|---|
| Backup | Create a protected copy of key material or state needed for recovery. | Does not prove itself; requires verifying backup and dependencies. |
| Restore | Load a key or key copy from backup into a target environment. | Possibly, if right key material/version and wrapping dependencies remain intact. |
| Recovery | End-to-end process to restore key and service usability. | Yes, if recovery succeeds and policy permits. |
| Rotation | Switch to a new key version per cryptoperiod or policy. | Usually still requires retaining old keys to process historical data. |
| Rekey | Generate a new key pair or key material, often due to policy changes or suspected compromise. | Does not auto-recover old data; requires re-encrypt/rewrap or keeping old key valid. |
| Regeneration | Recreate a key via the key generation process. | Equivalent to old key only if deterministic derivation preserves exact root secret/parameters; new random keys do not replace old keys. |

Generating a new AES key with the same algorithm and size will not decrypt ciphertext encrypted with the lost AES key. Similarly, generating a new RSA pair cannot produce valid signatures matching the lost private key. If original key material cannot be recovered and no valid copy exists, data access may be permanently lost.

## 3. Testing scope by key type

Each key type requires tailored recovery criteria:

| Key type | Common backup method | Recovery check |
|---|---|---|
| KEK in KMS | KMS-managed backup, replication, or supported export/backup mechanism. | Verify wrap/unwrap permissions and unwrap stored test DEK. |
| HSM key object | Vendor secure backup, cluster replication, or backup domain. | Restore to target HSM/partition and execute sign, verify, unwrap, or permitted operations. |
| DEK | Wrapped DEK stored alongside ciphertext and metadata. | Use recovered KEK to unwrap DEK and decrypt test fixture or data. |
| Signing private key | HSM secure backup or approved key escrow if policy permits. | Sign a fresh challenge with the recovered key and verify with stored public key. |
| HMAC key | KMS/HSM backup or protected backup package. | Compute/verify MAC for a known fixture using permitted APIs. |
| TLS private key | HSM backup or encrypted, controlled keystore backup. | Prove private key matches certificate, then test TLS handshake in an isolated environment. |
| CA key | HSM backup with quorum, split knowledge, and strict recovery procedures. | Test in an isolated PKI environment, verify CA signature and access control workflow. |

Not every key should be backed up or exported. Ephemeral session keys or temporary data keys may be designed to be unrecoverable; upon loss, corresponding data is discarded per policy. This decision must be documented in key policy and data retention policy.

## 4. Backup and recovery models

### KMS-managed backup and replication

KMS may manage durability, replication, multi-region keys, or internal backups. Understand service semantics:

- Does replication automatically propagate disable/delete operations?
- Do replicas share identical key material or only equivalent configuration?
- Are key ID, alias, version, and policy preserved in the target region?
- Can you restore after accidental deletion, or did replication propagate the deletion?
- Which accounts, projects, regions, tenants, or external key stores does recovery depend on?

Replication improves availability, but does not necessarily replace independent backups. If deletions or policy edits replicate across all replicas, an independent backup or alternative recovery mechanism may still be required.

### HSM secure backup

HSMs typically provide dedicated backup/restore mechanisms tied to backup keys, security domains, cloning domains, or specialized backup devices. Use only vendor-supported mechanisms. Never extract device memory or copy internal HSM files manually to create backups.

Checks required:

- Backups are encrypted and authenticated via HSM/vendor mechanisms.
- Backups restore only into permitted security domains or clusters.
- Backup keys and quorum components are protected independently.
- Required operators, smart cards, or hardware components are available.
- Firmware, model, partition, and policies are compatible with the target device.
- Recovery procedures enforce logging and dual control.

### Encrypted key backup and key escrow

Some systems permit backing up key packages encrypted under another wrapping key. Key escrow provides controlled custody for recovery under approved scenarios. Escrow increases recoverability while also creating an additional high-value target for attackers.

Backup packages, wrapping keys, recovery credentials, and escrow records must be protected separately. Never store backups alongside the key that opens them in the same location or under the same access permissions if doing so defeats separation.

### Split knowledge and M-of-N

For critical keys, recovery authority can be split across multiple individuals or components, requiring at least M of N shares. For example, 2 of 3 custodians must be present to complete recovery.

Split knowledge is an organizational and technical control. Never manually split key strings or write homegrown splitting scripts. Use backup/quorum mechanisms supported by your HSM or escrow solution, test share creation and reconstruction in a test environment, and ensure no individual share suffices to recover the key alone.

## 5. Designing a backup strategy before testing

Recovery tests are meaningful only when a backup strategy is clearly defined. For each key class, specify:

- Which keys require backup, which are non-exportable, and which can be safely regenerated.
- Backup frequency and triggering events, e.g., after creation, import, rotation, or wrapping hierarchy changes.
- Number of versions to retain and retention duration.
- Storage locations: offline, immutable storage, separate geographic region, or dedicated backup system.
- Encryption mechanisms, integrity checks, and source authentication.
- Principals authorized to create, read, restore, and destroy backups.
- Required custodians, quorum, and approval workflow.
- Dependencies: KEKs, backup keys, HSM domains, KMS accounts, metadata, certificate chains, and policies.
- RPO/RTO, accountable owners, and recovery sequence.

Backups must align with encrypted data retention. If the organization retains ciphertext for 10 years but retains DEKs/KEKs for only 2 years, data beyond the key lifetime may become undecryptable. Key version retention must be planned alongside data retention and legal/regulatory requirements.

## 6. Metadata and dependencies required to recover keys

Backing up key material alone may not be enough. A recovery record should preserve non-secret information needed to identify and use the key:

| Metadata | Why needed |
|---|---|
| Key ID, alias, version | Precisely identifies asset and version. |
| Algorithm, key size, curve | Selects compatible provider and operations. |
| Purpose/key usage | Prevents post-restore key misuse. |
| Owner, tenant, environment | Restores permissions and ownership boundaries. |
| Provider, HSM partition, KMS region/account | Identifies valid backend and restore target. |
| Exportability and protection level | Preserves key material protection requirements. |
| Wrapping hierarchy | Identifies prerequisite KEKs or backup keys. |
| Key version and rotation history | Supports legacy data, ciphertexts, and historical signatures. |
| Certificate, public key fingerprint | Verifies identity and key pair matching. |
| Policies, grants, and principal mappings | Restores scoped access permissions. |
| Nonce/IV, tag, AAD/encryption context metadata | Supplies parameters needed to decrypt data properly. |
| Backup ID, created_at, integrity result | Traces backup provenance and integrity verification. |

Never store plaintext key material, passwords, or recovery shares in metadata registries. If metadata reveals sensitive architectural details, apply appropriate access controls and auditing.

### Dependency graph

With envelope encryption, recovery order may follow:

~~~text
Backup key / HSM security domain
             |
             v
          KEK
             |
             v
     Wrapped DEK / key version
             |
             v
        Plaintext DEK
             |
             v
       Ciphertext data
~~~

If the KEK is wrapped or backed up by a higher-tier key, restore the chain top-down. You cannot unwrap a DEK if the required KEK or backup domain remains unavailable.

## 7. Preparing the recovery test environment

Prefer a DR or sandbox environment isolated from production. The test environment needs:

- Designated KMS/HSM test account, partition, or cluster.
- Restore permissions separated from production data access permissions.
- Approved backup fixtures or copies.
- Non-sensitive test data with ciphertexts and known expected results.
- Network connectivity, DNS, time synchronization, and compatible providers.
- Independent audit logs and synchronized clocks.
- Assigned operators, approvers, and verifiers.
- Isolation and post-test resource sanitization procedures.

Never restore production keys into weakly controlled environments just for testing. When verifying production backups, use approved backup copies, dedicated recovery accounts/devices, and restricted permissions. Never move plaintext keys outside their protection boundary.

Before testing, capture baseline state: key ID/version, backend status, public key fingerprint if any, backup ID, policy version, dependencies, and start time. Assign a correlation ID to tie all audit events together.

## 8. End-to-end recovery testing workflow

A recovery test can follow these steps:

1. **Select scenario:** define incident type, key class, scope, and success criteria.
2. **Verify backup:** check source, creation timestamp, version, integrity, and retention.
3. **Approve:** verify requester, custodians, quorum, and restore permissions.
4. **Prepare backend:** verify target HSM/KMS, security domain, provider, network, and capacity.
5. **Restore dependencies:** restore prerequisite backup keys, KEKs, or domains in order.
6. **Restore key:** use official KMS/HSM/escrow APIs or procedures.
7. **Restore metadata and policies:** register key ID/version, purpose, owner, grants, and required attributes.
8. **Check state:** verify key is usable/enabled and not unexpectedly revoked or pending deletion.
9. **Execute cryptographic tests:** sign/verify, decrypt fixture, unwrap DEK, or verify MAC.
10. **Check authorization:** authorized principals perform required operations; out-of-scope principals are denied.
11. **Measure RTO/RPO:** record elapsed duration and backup recovery point.
12. **Close test:** store evidence, revoke temporary privileges, and sanitize test resources per policy.

Never mark a key production-active merely because a test restore succeeded. Production recovery decisions require change/incident management, real dependency checks, and owner approval.

## 9. Verifying recovered keys via cryptographic operations

Do not export keys merely to compare bytes. Choose verification checks by key type:

| Key type | Verification check |
|---|---|
| Symmetric DEK | Decrypt a previously generated ciphertext fixture; verify plaintext and authentication tag. |
| KEK | Unwrap a test DEK previously wrapped by the KEK; use the DEK to decrypt a fixture. |
| RSA/EC signing key | Sign a random challenge after restore and verify with stored public key/certificate. |
| HMAC key | Verify MAC of a known fixture or compute a new MAC and verify on the verifier side. |
| TLS private key | Verify certificate public key matches key handle and run a handshake in a test environment. |
| CA key | Sign a test certificate in a test PKI hierarchy and verify the chain against a test trust anchor. |

For symmetric keys, ciphertext fixtures must retain nonce/IV, authentication tag, AAD/encryption context, algorithm, and version. Compare plaintext only after AEAD authentication succeeds; never ignore tag errors or disable authentication just to make a test pass.

For asymmetric keys, public key fingerprints are useful identification evidence. However, signing a challenge and verifying is the actual test proving the private key restored accurately and the provider can use it.

## 10. Testing recovery for envelope encryption

Envelope encryption introduces layered dependencies requiring end-to-end validation:

~~~text
Ciphertext + Wrapped DEK + Metadata
                 |
                 v
          Restored KMS/HSM
                 |
                 v
          Unwrap DEK via KEK
                 |
                 v
          Plaintext DEK in RAM
                 |
                 v
        AEAD decrypt + verify tag
                 |
                 v
          Expected plaintext
~~~

Verification steps:

1. Select a fixture encrypted with a DEK of the key version under test.
2. Confirm ciphertext, wrapped DEK, nonce, tag, AAD, and metadata are unaltered.
3. Restore the KEK or KMS/HSM resource capable of unwrapping the DEK.
4. Invoke unwrap using an authorized principal and exact encryption context.
5. Decrypt ciphertext using the DEK in memory.
6. Compare output against expected plaintext or fixture hash.
7. Zero/clear DEK buffers within runtime capabilities and close sessions.
8. Test negative cases: wrong context, wrong principal, wrong key version, or modified ciphertext must fail.

If the wrapped DEK was created with an encryption context, the context must match exactly per KMS semantics. Missing or altered context will cause unwrap rejection even if the KEK restored properly.

## 11. Testing recovery for HSMs and signing keys

For HSMs, recovery tests must verify device, domain, quorum, and key objects:

- Target HSM belongs to the matching security domain.
- Firmware, partition, backup format, and restore mechanism are compatible.
- Required custodians or quorum are present per procedure.
- Backup package is valid and authenticated.
- Key attributes such as sign, decrypt, wrap, unwrap, and extractability are preserved accurately.
- Key label/ID links accurately to the metadata registry.
- Device audit logs record operator, action, and outcome.

For signing keys:

1. Retrieve the pre-incident public key/certificate.
2. Restore the private key using the HSM/vendor mechanism.
3. Generate a fresh random challenge in the test harness.
4. Request the HSM to sign the challenge using the restored key handle.
5. Verify the signature with the archived public key.
6. Verify policy rejects private key export and unauthorized operations.

Do not rely solely on verifying an old signature: old signatures can be verified with the public key without needing the private key. Generate a fresh signature with the restored private key to prove signing works.

## 12. Testing recovery for Java KeyStore and applications

For software keys stored in JKS or PKCS#12, check:

- Backup file and checksum/integrity metadata match archived records.
- Files are protected with appropriate encryption and access permissions.
- Keystore type, provider, alias, and certificate chain are recognized accurately.
- Application can load the keystore using securely managed credentials.
- Private key entries carry matching certificate chains.
- Key pairs can execute test sign or decrypt operations.
- Application uses the exact alias/key version without inadvertently falling back to another key.

The Java example below demonstrates checking a certificate entry and validating its validity window. It does not read or export the private key:

~~~java
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.time.Instant;
import java.util.Date;

public static X509Certificate loadAndCheckCertificate(
        KeyStore keyStore,
        String alias) throws Exception {

    Certificate certificate = keyStore.getCertificate(alias);
    if (!(certificate instanceof X509Certificate x509)) {
        throw new IllegalStateException(
                "X.509 certificate not found for alias");
    }

    x509.checkValidity(Date.from(Instant.now()));
    return x509;
}
~~~

Checking the certificate does not prove the private key can sign. In integration tests, execute a challenge sign/verify through the provider or HSM handle. Keystore passwords should come from a secret manager or approved credential mechanism, never hardcoded in source code or logs.

The following example illustrates testing a restored signing key. The backend returns a PrivateKey handle from the provider; with an HSM provider, the handle can represent a non-exportable key and signing executes inside the device:

~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;

public static void verifyRestoredSigningKey(
        PrivateKey restoredKeyHandle,
        PublicKey archivedPublicKey,
        String signatureAlgorithm) throws GeneralSecurityException {

    byte[] challenge = new byte[32];
    new SecureRandom().nextBytes(challenge);

    Signature signer = Signature.getInstance(signatureAlgorithm);
    signer.initSign(restoredKeyHandle);
    signer.update(challenge);
    byte[] signatureBytes = signer.sign();

    Signature verifier = Signature.getInstance(signatureAlgorithm);
    verifier.initVerify(archivedPublicKey);
    verifier.update(challenge);
    if (!verifier.verify(signatureBytes)) {
        throw new GeneralSecurityException(
                "Restored key does not match archived public key");
    }
}
~~~

signatureAlgorithm must come from an approved profile compatible with the key pair, such as SHA256withRSA or SHA256withECDSA. Do not take arbitrary algorithms from unauthenticated requests. This example checks only signing capability and public key match; backend restore, policies, permissions, and audits still require separate verification.

## 13. Testing permissions and separation of duties

Recovery is a sensitive operation because an operator can bring a high-value key back into active use. Testing must include:

- Principals lacking restore permission must be denied.
- A single custodian cannot bypass an M-of-N quorum.
- Requesters cannot self-approve if policy requires independent approval.
- Operators may restore only into permitted backends/partitions.
- Post-restore workloads receive only necessary operations.
- Export, grant, policy modification, and destroy permissions remain restricted.
- Temporary permissions are revoked after testing.
- Audit events capture actor, approval, backup ID, key ID, version, and outcome.

Do not use full administrator accounts to simplify recovery tests. Testing with overly broad permissions does not prove production procedures can operate safely under least privilege.

## 14. Testing failure scenarios and negative cases

A thorough test intentionally verifies failure scenarios:

| Scenario | Expected outcome |
|---|---|
| Tampered backup or checksum mismatch | Reject restore and emit audit event/alert. |
| Backup belongs to wrong key ID or version | Halt workflow, do not overwrite other assets. |
| Missing one recovery share in quorum | Restore cannot complete. |
| Wrong wrapping key or backup domain | Controlled restore/unwrap failure. |
| Incompatible target HSM | Halt before irreversible state modifications. |
| Unauthorized principal | Request denied and audited. |
| Expired or out-of-scope approval | Do not execute restore. |
| Metadata missing algorithm or purpose | Keep workflow pending, do not activate key. |
| Revoked key version | Do not auto-reactivate; require policy/incident decision. |
| Modified ciphertext or AEAD tag | Decryption must fail authentication. |
| Mismatched encryption context | Unwrap/decrypt rejected. |
| Backup older than allowed RPO | Report RPO violation and require recovery decision. |
| Audit sink unavailable | Buffer events durably or hold workflow incomplete per policy. |
| Restore succeeds yet application cannot use key | Do not mark recovery complete; investigate provider, policy, and dependencies. |

Never corrupt or destroy production backups to test negative cases. Use fixture copies and approved environments.

## 15. RPO, RTO, and success criteria

**RPO (Recovery Point Objective)** defines the maximum data or change loss tolerable during recovery. For key management, determine whether the latest backup includes all necessary key versions, metadata, policies, and wrapping dependencies.

**RTO (Recovery Time Objective)** defines the target duration to restore service usability. This includes detection, approval, HSM/KMS preparation, restore, metadata registration, permission grants, testing, and application switchover.

Example criteria for a recovery exercise:

| Metric | Example target |
|---|---|
| Backup integrity | 100% of selected backups validate intact. |
| Key identity | Exact key ID/version or approved mapping if backend assigns a new resource ID. |
| Cryptographic validation | 100% of fixtures verify accurately; negative cases are rejected. |
| Authorization | Only approved principals and operations work. |
| RTO | Completed within the agreed window for the key class. |
| RPO | Within the policy-permitted backup/version point. |
| Audit | Captures request, approval, actor, backup reference, result, and evidence. |
| Cleanup | Temporary privileges revoked and test environment sanitized per policy. |

Timing targets and percentages must be defined by the organization based on criticality. Do not treat table examples as universal SLAs across all KMS/HSMs or key types.

## 16. Recovery across incident scenarios

### Loss or failure of an HSM

1. Identify affected devices, partitions, clusters, and key classes.
2. Check replica status and service continuity capability.
3. Initiate vendor HSM backup/restore procedure.
4. Verify quorum, security domain, and target device.
5. Restore key objects and required metadata.
6. Run cryptographic tests and policy checks.
7. Shift traffic or applications to the recovered device.
8. Monitor audits, latency, errors, and synchronization status.

### Accidental key deletion or scheduled deletion

If the key is in pending deletion and the platform supports canceling the schedule, execute the approved cancel/restore procedure. Verify the backend returned the key to an appropriate state and test cryptographic operations. If key material has been permanently destroyed, recovery is possible only from valid backups if dependencies remain intact and usage is permitted.

### Loss of KEK or wrapping dependencies

Restore higher-tier backup keys or parent KEKs first, then restore the KEK and unwrap DEKs. Verify all versions, encryption contexts, wrapping algorithms, and metadata. Never generate a new KEK and assume it can unwrap old DEKs.

### Regional disaster recovery

1. Identify target DR region/account/project and DR access permissions.
2. Verify KMS/HSM, networking, identity provider, and audit pipeline.
3. Restore the wrapping hierarchy in order.
4. Restore key metadata, policies, grants, and alias mappings.
5. Verify applications can decrypt/sign in the DR region.
6. Shift traffic per DR plan and record RTO/RPO.
7. When the primary region returns, reconcile versions and prevent split-brain or overwriting newer state.

## 17. Handling compromised keys

Not every incident warrants restoring an old key. If key material is suspected exposed, restoring that key into production may reintroduce the risk.

In a compromise scenario:

- Isolate suspected compromised principals, devices, or access paths.
- Preserve audit evidence and scope affected key versions/copies.
- Do not restore suspected compromised backups into production without assessment.
- Generate new key pairs or key versions per policy.
- Rewrap DEKs or re-encrypt data as appropriate.
- Revoke related certificates, grants, and credentials.
- Check whether backups, escrow, and recovery shares were accessed without authorization.
- Explicitly document the decision not to restore the old key and the rationale.

Recovery tests should include at least one scenario distinguishing **key loss** from **key compromise**. Key loss may require restoring original key material; compromise typically requires replacing keys and migrating data to new keys while preserving forensic evidence.

## 18. Auditing, evidence, and recovery test reporting

A test report should record:

- Test ID, timestamp, environment, and participants.
- Key class, key ID/version, or post-restore mapping.
- Backup ID, timestamp, source, integrity result, and retention.
- Source and target KMS/HSM/partition/region.
- Approvals, quorum/custodians, and executing principal.
- Step-by-step status and encountered errors.
- Cryptographic tests run, fixture IDs, and outcomes; no key material or sensitive plaintext.
- Positive/negative authorization tests.
- Actual RTO, RPO, and variance from targets.
- Missing dependencies, exceptions, and remediation actions.
- Evidence references from KMS/HSM, audit system, and test harness.

Audit logs must be tamper-protected, stored independently of key resources, and contain no passwords, recovery shares, private keys, DEKs, or data plaintext. Test fixtures should use synthetic data managed under appropriate retention.

## 19. Common mistakes

**Checking only that backup files exist.** Files may be corrupted, wrong version, or missing dependencies. Test restoring and performing cryptographic operations.

**Treating a successful restore API call as complete recovery.** The key may still lack metadata, policies, grants, or proper permissions. Test applications and authorization.

**Generating a new key to replace a lost key.** A new random key cannot decrypt legacy ciphertext. Recover original key material or accept data unrecoverability per policy.

**Failing to back up the wrapping hierarchy.** DEK or KEK backups are useless if the key needed to unwrap them is gone.

**Storing backups and recovery keys in the same place.** A single incident or compromised account can destroy or expose both copies and the means to open them. Separate storage and permissions.

**Not testing quorum.** Recovery might only work when one individual holds all components. Test M-of-N procedures and verify each individual share cannot recover alone.

**Restoring a compromised key into production.** Restores availability while reintroducing exposure risk. Distinguish key loss from key exposure and decide on rekeying.

**Not testing old versions.** Archived data may need old key versions years after newer versions became active. Retain mappings and backups per retention.

**Not testing deny permissions.** A principal able to restore might also inadvertently gain export or destroy rights. Test both allow and deny.

**Not measuring RTO/RPO.** A procedure may work yet be too slow or restore an overly stale backup for business requirements.

## 20. Test key recovery checklist

**Before testing**

- [ ] Identify key class, key ID/version, owner, purpose, and data scope.
- [ ] Choose scenario: key loss, backend failure, accidental deletion, or DR.
- [ ] Identify backup ID, timestamp, retention, and dependencies.
- [ ] Confirm backup integrity and trusted source.
- [ ] Prepare isolated environment, fixtures, and success criteria.
- [ ] Obtain approvals, custodians/quorum, and independent verifier.

**During restore**

- [ ] Use supported KMS/HSM/vendor mechanisms.
- [ ] Restore wrapping hierarchy in proper order.
- [ ] Restore necessary metadata, versions, policies, and grants.
- [ ] Do not export or log key material.
- [ ] Emit audit events for each critical step.
- [ ] Verify backend status and key ID mappings.

**After restore**

- [ ] Execute cryptographic tests matching the key type.
- [ ] Verify fixture data and authentication tags.
- [ ] Verify sign/verify or MAC per key type.
- [ ] Confirm authorized principals succeed and out-of-scope principals are denied.
- [ ] Measure RTO/RPO and compare against targets.
- [ ] Revoke temporary permissions, close sessions, and clean up test environment.
- [ ] Archive reports, evidence, and remediation actions.

## 21. Frequency and recovery exercise program

Frequency depends on key criticality, rate of change, retention, and recovery requirements. A program may include:

- Automated integrity and metadata readability checks after every backup.
- Periodic restore tests for each critical key class.
- Recovery exercises after changing KMS/HSM, firmware, backup formats, or wrapping hierarchies.
- Testing after changes to quorum, custodians, IAM policies, or DR regions.
- Drills for accidental deletion and device loss recovery.
- Periodic testing of recovering legacy data using old key versions.

Do not test only the newest key. Sample older key versions still required to decrypt archived data. Across multiple regions, accounts, HSM partitions, or CAs, sample every failure domain.

After each test, update runbooks, inventories, dependency graphs, RTO/RPO figures, and lists of authorized recovery personnel. Recurring failures need owners, deadlines, and re-verification after remediation.

Test key recovery proves an organization can restore key usability per policy and required timelines. The strongest evidence is a successful real cryptographic operation on the restored key, combined with checks on permissions, metadata, dependencies, and negative cases. Conducting recovery exercises regularly in isolated environments reduces the risk of discovering too late that backups cannot restore or old keys can no longer unlock data.
