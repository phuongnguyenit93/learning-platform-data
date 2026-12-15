# Revoking a Compromised Key

## 1. Exercise Objectives

This hands-on exercise simulates an encryption key exposure incident in a document storage service and requires the learner to execute an incident response workflow from detection, scoping, containment, key replacement, and data migration to validation and incident closure. Learners will see why simply creating a new key or switching an alias is insufficient to handle an exposed key.

After this hands-on exercise, learners will be able to:

- Distinguish exposed key material from compromised credentials, workload identities, or administrative privileges.
- Identify data, key versions, tenants, applications, and backups dependent on the affected key.
- Revoke key-usage permissions, sessions, and grants of suspicious principals.
- Choose the right action: disable, revoke grant, rotate, rewrap, re-encrypt, or destroy.
- Create a replacement key and switch workloads to the new key.
- Migrate data encrypted with the compromised key.
- Verify the new data using cryptographic operations and negative tests.
- Preserve audit evidence and assess the residual impact of the incident.

## 2. Scope and Safety Rules

This is a lab exercise in a local or approved sandbox environment. Use only synthetic data and keys created specifically for this exercise. Do not use production private keys, DEKs, KEKs, credentials, certificates, or data. Do not post key material to chat, tickets, logs, or source code repositories.

In the lab, the learner intentionally creates a copy of the old key to simulate a scenario where key material has been exposed. This action is solely to demonstrate the impact of compromise in a test environment. In production, never export a key merely to reproduce an incident.

Do not perform permanent key deletion in the lab until migration and verification are complete. With real KMS/HSMs, disable, schedule deletion, revoke grant, and destroy have distinct semantics; execute only according to organizational runbooks and approvals.

## 3. Incident Scenario

A Java service stores multi-tenant documents using envelope encryption. Each document is encrypted with its own Data Encryption Key (DEK); the DEK is wrapped with a Key Encryption Key (KEK) in KMS. Ciphertext and wrapped DEK are stored in object storage.

Monitoring detects a debug dump in the lab environment containing a copy of a test document's DEK. Investigation confirms that an application principal was able to read key material in memory and that copy may have been accessed without authorization.

Scenario details:

| Attribute | Lab value |
|---|---|
| Tenant | `tenant-lab-01` |
| Application | `document-service` |
| Object | `doc-lab-1001` |
| Key ID | `dek-lab-v1` |
| Key type | AES-256 DEK |
| Encryption mode | AES-256-GCM |
| KMS key | `kek-lab-v1` |
| Detection | Copy of DEK appeared in debug artifact |
| Suspected exposure | Plaintext DEK |
| Data class | Synthetic, non-sensitive data |

Learners are assigned to handle the incident as if the DEK were completely compromised. Assume the attacker may retain a copy of both the key and the ciphertext they obtained. Revoking permissions in the application cannot delete a copy that is already outside organizational control.

## 4. Distinguishing Types of Compromise

Before taking action, classify accurately what was exposed:

| Situation | What is compromised? | Primary remediation path |
|---|---|---|
| Plaintext DEK or private key exposed | Key material can be used independently to decrypt or sign. | Treat the key version as compromised; replace the key and re-encrypt/re-sign affected data. |
| Workload credential exposed, KMS key non-exportable | Attacker can call APIs using the hijacked principal. | Revoke sessions/credentials/grants, block principal, review API use; evaluate whether rekeying is needed. |
| KMS/HSM administrator compromised | Can alter policies, grants, disable, export, or destroy resources depending on permissions. | Isolate admin identity, restore trusted policies, inspect audits and modified permissions. |
| KEK material exposed outside KMS | Attacker can unwrap captured wrapped DEKs. | Replace KEK and evaluate re-encrypting data; rewrap alone does not revoke DEK copies the attacker already unwrapped. |
| Certificate private key exposed | Can impersonate identity or sign with the private key. | Create new key pair, issue new certificate, revoke old certificate, and update trust. |
| HMAC key exposed | Can forge valid MACs or tamper with messages. | Replace HMAC key, bound acceptance window for old MACs, and handle affected tokens/messages. |

A non-exportable KMS key generally cannot have raw key material extracted via normal APIs. A compromised IAM principal does not automatically prove KMS key material was exposed. However, if the attacker held `Decrypt` permission, they could ask KMS to unwrap DEKs and obtain plaintext DEKs; in that case, assess it as a DEK exposure across the accessed data scope.

## 5. Lab Preparation

### Tools

- JDK 17 or higher.
- An IDE or terminal capable of compiling and running a Java class.
- A temporary lab directory not synced to cloud drives or repositories.
- Synthetic data, such as non-sensitive plain text content.

The Java lab below uses JCA and keys generated in memory. No KMS account is needed. KMS/HSM operations in later sections are described as a runbook to apply in an appropriately authorized sandbox.

### Artifacts to Produce

Learners need to produce:

- A ciphertext created with the old DEK.
- A copy of the old key simulating key exposure.
- Evidence that the copy of the old key can decrypt the old ciphertext.
- A new ciphertext created with a replacement DEK.
- Evidence that the new key decrypts the new ciphertext.
- Evidence that the old key cannot decrypt the new ciphertext.
- Containment, migration, validation, and cleanup records.

## 6. Step 1 — Create Test Data and Keys

Create a Java program with these capabilities:

1. Generate an AES-256 DEK using `KeyGenerator` and `SecureRandom`.
2. Encrypt a test document using `AES/GCM/NoPadding`.
3. Store the nonce and ciphertext along with the authentication tag.
4. Attach AAD containing tenant ID, object ID, and format version.
5. Create an in-memory copy of the DEK to simulate a leaked key.

Foundation code:

~~~java
import java.security.GeneralSecurityException;
import java.security.KeyGenerator;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class CompromisedKeyLab {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public record Envelope(
            byte[] nonce,
            byte[] ciphertextAndTag,
            String keyId) {
    }

    public static SecretKey newDek()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    public static Envelope encrypt(
            byte[] plaintext,
            SecretKey key,
            String keyId,
            byte[] aad) throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        return new Envelope(
                nonce,
                cipher.doFinal(plaintext),
                keyId);
    }

    public static byte[] decrypt(
            Envelope envelope,
            SecretKey key,
            byte[] aad) throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                key,
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        cipher.updateAAD(aad);
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    public static byte[] copyKeyForLabOnly(SecretKey key) {
        return key.getEncoded().clone();
    }
}
~~~

This is a simple fixture for the lab. In production, do not call `getEncoded()` to extract a DEK from KMS/HSM if the key is designed to be non-exportable. Byte arrays returned from `SecretKey` and the record above also require defensive copying in a real application.

### Execution

- Generate a key with ID `dek-lab-v1`.
- Create fixed AAD for the test document: `tenant-lab-01`, `doc-lab-1001`, format version 1.
- Encrypt synthetic content, e.g., `"Lab document for tenant-lab-01"`.
- Hold the envelope in memory or a temporary lab directory.
- Create a copy of the DEK using `copyKeyForLabOnly` to simulate the leaked artifact.

**Expected result:** the program creates an envelope containing nonce, ciphertext/tag, and key ID. No plaintext key is written to the console.

## 7. Step 2 — Confirm the Impact of Key Exposure

In a test method, initialize the fixture, construct a `SecretKeySpec` from the leaked DEK copy, and try decrypting the old envelope with the right AAD:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.spec.SecretKeySpec;
import javax.crypto.SecretKey;
import java.util.Arrays;

SecretKey oldDek = CompromisedKeyLab.newDek();
byte[] originalPlaintext =
        "Lab document for tenant-lab-01".getBytes(StandardCharsets.UTF_8);
byte[] aad =
        "tenant-lab-01|doc-lab-1001|format-v1"
                .getBytes(StandardCharsets.UTF_8);
CompromisedKeyLab.Envelope oldEnvelope =
        CompromisedKeyLab.encrypt(
                originalPlaintext, oldDek, "dek-lab-v1", aad);

byte[] leakedKeyBytes = CompromisedKeyLab.copyKeyForLabOnly(oldDek);
SecretKey leakedDek =
        new SecretKeySpec(leakedKeyBytes, "AES");

byte[] attackerPlaintext =
        CompromisedKeyLab.decrypt(oldEnvelope, leakedDek, aad);

boolean exposureConfirmed =
        Arrays.equals(originalPlaintext, attackerPlaintext);

System.out.println("Old ciphertext readable with leaked key: "
        + exposureConfirmed);
Arrays.fill(attackerPlaintext, (byte) 0);
~~~

**Expected result:** the comparison returns `true`. This proves that once an attacker has both the ciphertext and a copy of the DEK, deleting the DEK from the application or revoking KMS permissions cannot revoke that copy's ability to decrypt.

Variables `oldDek`, `originalPlaintext`, `aad`, and `oldEnvelope` will be reused in the migration step. This test runs within the same lab process; do not write `leakedKeyBytes` or `leakedDek` to a file.

`SecretKeySpec` keeps an internal copy of the key bytes, so clearing `leakedKeyBytes` does not erase the copy inside `leakedDek`. This is intentional to simulate the attacker retaining the key. End the lab by stopping the test process and deleting the temporary directory; do not treat filling a byte array as proof of absolute JVM zeroization.

Record findings:

- Key ID `dek-lab-v1` is marked `COMPROMISED`.
- Object `doc-lab-1001` has ciphertext protected by this key.
- A copy of the key has left the trust boundary under incident assumptions.
- Other ciphertexts using the same DEK must be searched in inventory.

Do not include `leakedKeyBytes` or `attackerPlaintext` values in the report.

## 8. Step 3 — Triage and Determine Blast Radius

Before revoking, compile a scope list:

| Question | Action required |
|---|---|
| Which key ID/version is affected? | Cross-check key registry, aliases, and ciphertext metadata. |
| Which tenants used the key? | Query server-side mapping by key ID. |
| How many objects/ciphertexts depend on it? | Scan databases, object metadata, backups, and archives. |
| Was the key ever used for multiple purposes? | Check purpose, operations, and key usage policy. |
| Where do copies exist? | Inspect debug artifacts, heap dumps, crash reports, CI artifacts, and backups. |
| Which principals accessed it? | Review IAM/KMS/HSM audits, application logs, and session history. |
| When did the initial exposure occur? | Establish timeline from logs and metadata. |
| Was any data exfiltrated? | Coordinate with incident response and data access monitoring. |

Look for ciphertext copies saved prior to detection as well. If the attacker captured both ciphertext and DEK at the same time, re-encrypting the current stored copy cannot revoke the old ciphertext copy the attacker already holds.

**Checkpoint:** proceed to containment only after recording key ID/version, owner, involved principals, dependent data, and evidence to preserve. In a real incident, emergency containment may start in parallel with scope collection.

## 9. Step 4 — Containment and Permission Revocation

Choose actions by compromise type:

### If Credential or Workload Identity Is Exposed

1. Disable or rotate the exposed credential per IAM process.
2. Revoke active sessions/tokens if supported by the platform.
3. Revoke KMS grants and permissions of the affected principal.
4. Check role assumptions, trust policies, and workload identity bindings.
5. Provision a replacement principal or newly approved credential.
6. Review API events during the suspected timeframe.

If the KMS key remains non-exportable and there is no evidence that DEKs/key material were returned or abused, you may retain the key material and resume operations via the new principal after verification. This decision must rely on audit evidence and threat assessment.

### If Plaintext DEK or Private Key Is Exposed

1. Mark the key version `COMPROMISED` in inventory.
2. Prevent applications from using that key to generate new ciphertexts, signatures, or MACs.
3. Revoke normal runtime grants.
4. Isolate where the leaked copy resided and preserve forensic evidence.
5. If legacy data migration is required, grant temporary decrypt permission to a dedicated migration identity, only in an isolated environment and with approval.
6. Block all other principals from decrypting/unwrapping with the old key.
7. Generate a new key and transition data to the new key.

Do not mechanically disable the key in KMS if doing so also blocks required migration decryption. One option is to keep the key enabled while restricting the policy exclusively to the incident migration principal for decrypting within a short window, while revoking all other runtime grants. If active abuse is ongoing and must stop immediately, you may have to disable the key and accept temporary service unreadability until a recovery path is established.

If key material has already been exported, disabling the KMS key only blocks operations through KMS; it does not invalidate the copy of key bytes the attacker already holds.

### If a KMS/HSM Administrator Is Compromised

- Isolate the admin identity, sessions, and credentials.
- Restore key policies from a controlled source if policies were altered.
- Inspect grants, aliases, key states, deletion schedules, exports/imports, and audit configurations.
- Determine whether the attacker only had administrative privileges or also obtained actual decrypt/sign permissions.
- Require independent approval before re-granting administrative privileges.

**Expected result:** the compromised principal or access path can no longer perform operations outside containment scope. Audits record actor, timestamp, key ID, revoked permissions, and approvals.

## 10. Step 5 — Create a Replacement Key

For the lab DEK:

1. Generate a new DEK with ID `dek-lab-v2` using `KeyGenerator`.
2. Use the new DEK for newly written data.
3. In a real KMS system, generate a data key using a new KEK or an approved key version.
4. Store the new wrapped DEK and version metadata.
5. Grant permissions only to necessary workloads and migration identities.
6. Test encrypt/decrypt with the new key before shifting traffic.

Do not repoint an alias to the new key and assume old ciphertexts will automatically decrypt. Old ciphertexts must retain mapping to the exact key version that created them.

For signing keys, generate a new key pair in the HSM/KMS, test sign/verify, issue a new certificate if needed, and update client/trust configurations. For HMAC, generate a new secret and deploy versioning so the system can verify data during the transition window.

## 11. Step 6 — Re-encrypt Affected Data

When a DEK is compromised, rewrapping the old DEK with a new KEK does not remediate the incident: the attacker already holds the old DEK. You must create a new DEK and re-encrypt the plaintext with the new key.

Migration flow:

~~~text
Old ciphertext + old DEK
          |
          v
 Controlled migration worker
          |
          v
   Decrypt old ciphertext
          |
          v
   Validate old AEAD tag
          |
          v
   Plaintext in memory
          |
          v
 Encrypt with new DEK
          |
          v
New ciphertext + new wrapped DEK
          |
          v
 Verify + atomic metadata switch
~~~

Steps:

1. The migration worker runs under a dedicated identity with restricted decrypt access on the old key.
2. Read the ciphertext and metadata by key ID/version.
3. Reconstruct the exact AAD and context; verify tenant/object mapping.
4. Decrypt and verify the AEAD tag. If the tag fails, halt on that record and log an integrity failure.
5. Generate a new DEK for the object or designed scope.
6. Encrypt plaintext using AES-GCM with a new nonce and AAD per the current schema.
7. Wrap the new DEK with the new KEK through KMS.
8. Write the new ciphertext and metadata to a staging area.
9. Test-read the staged copy through the normal decryption path and compare hash/expected result.
10. Commit the metadata pointer via an atomic operation or optimistic locking.
11. Mark the object migrated and record old/new key references in the audit trail.
12. Clear plaintext/DEK buffers per runtime capability; do not log data.

Migration must be idempotent. Use object ID, source version, and migration ID to prevent duplicate processing. If a worker crashes after writing staging but before committing, the next run must recognize the staged record and resume or clean up per policy.

### Java Example: Re-encrypting with a New DEK

~~~java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.SecretKey;

public static CompromisedKeyLab.Envelope reencrypt(
        CompromisedKeyLab.Envelope oldEnvelope,
        SecretKey oldDek,
        SecretKey newDek,
        byte[] aad,
        String newKeyId) throws GeneralSecurityException {

    byte[] plaintext =
            CompromisedKeyLab.decrypt(oldEnvelope, oldDek, aad);
    try {
        return CompromisedKeyLab.encrypt(
                plaintext, newDek, newKeyId, aad);
    } finally {
        Arrays.fill(plaintext, (byte) 0);
    }
}

public static boolean oldKeyRejected(
        CompromisedKeyLab.Envelope newEnvelope,
        SecretKey oldDek,
        byte[] aad) throws GeneralSecurityException {

    try {
        byte[] unexpected =
                CompromisedKeyLab.decrypt(newEnvelope, oldDek, aad);
        Arrays.fill(unexpected, (byte) 0);
        return false;
    } catch (AEADBadTagException expected) {
        return true;
    }
}
~~~

This snippet illustrates migration for a single object in memory. Production requires safe streaming for large files, transactions/staging, retries, versioned metadata, authorization, auditing, and memory management. Do not use this code to migrate production data directly.

After placing the `reencrypt` and `oldKeyRejected` helpers into the test harness, run the verification snippet:

~~~java
SecretKey newDek = CompromisedKeyLab.newDek();
CompromisedKeyLab.Envelope newEnvelope =
        reencrypt(oldEnvelope, oldDek, newDek, aad, "dek-lab-v2");

byte[] recovered = CompromisedKeyLab.decrypt(newEnvelope, newDek, aad);
if (!Arrays.equals(originalPlaintext, recovered)) {
    throw new AssertionError("New key failed to recover the right plaintext");
}

if (!oldKeyRejected(newEnvelope, oldDek, aad)) {
    throw new AssertionError("Old key still opened the new ciphertext");
}

System.out.println("New key decrypts migrated data: true");
System.out.println("Old key rejected for new ciphertext: true");
Arrays.fill(recovered, (byte) 0);
~~~

Expected result: DEK v2 decrypts the new envelope and DEK v1 is rejected by the GCM authentication tag. This test only proves that the new ciphertext is protected by the new key; it does not prove that the old ciphertext copy the attacker already extracted has become safe.

## 12. Step 7 — Post-Rotation Validation

Verify both permitted and rejected cases:

| Check | Expected result |
|---|---|
| Decrypt new ciphertext with DEK v2 | Succeeds; plaintext matches original fixture. |
| Decrypt new ciphertext with DEK v1 | AEAD authentication fails. |
| Decrypt old ciphertext within migration scope | Succeeds within approved migration window. |
| Runtime principal uses DEK v1 | Rejected per policy. |
| Runtime principal uses DEK v2 | Succeeds for right tenant and operation. |
| Another tenant uses `tenant-lab-01` context | Rejected by authorization/KMS policy. |
| Modify nonce, ciphertext, tag, or AAD | Decryption fails; no plaintext returned. |
| Unauthorized principal | KMS denies and audit event is created. |
| Key v1 used to encrypt new data | Blocked after cutover. |

Additional checks:

- Object count in inventory equals migrated succeeded, failed, and pending objects.
- No production records are being newly written with the compromised key version.
- Backups, archives, replicas, and snapshots have been assessed.
- Dashboard displays key v2 as the current encryption version.
- Alerts detect if key v1 continues to be used outside migration scope.

Note: if the attacker captured the old ciphertext and old DEK prior to migration, they can still decrypt the exfiltrated copy. Re-encryption protects data under organizational control from the point of transition onward; it cannot recall plaintext/ciphertext the attacker already possesses.

## 13. Step 8 — Handle the Old Key and Close Migration Permissions

Retire/destroy the old key only after:

- All online data requiring continued access has been migrated or has a separate handling decision.
- Backups/archives have been appropriately re-encrypted, rewrapped, or have an approved retention/exception.
- No valid workloads still need the old key version.
- Temporary decrypt permissions of the migration identity have been revoked.
- Inventory, metadata, and audits reflect `COMPROMISED`/`RETIRED`/`DESTROYED` states with proper semantics.
- Owner and security approver confirm scope completion.

In KMS, `disable` prevents cryptographic operations via the key per service semantics; `schedule deletion` typically enforces a recovery window; `destroy`/`deletion` may be irreversible. Do not treat `disable` as zeroization. If key material leaked outside KMS, deletion does not erase the attacker's copy.

Do not delete incident evidence, audit records, backups needed for investigation, or data under legal hold. Key destruction must comply with retention and approval. For key compromise, retain the old key in an isolated vault only if required for investigation or migration and under strict access controls.

## 14. Handling Branch for Compromised Certificate Private Key

If the incident involves a private key used for TLS or signing:

1. Identify certificate serial, fingerprint, SANs, issuer, and using endpoints/clients.
2. Generate a new key pair in an HSM/KMS or approved protection boundary.
3. Create a new CSR and request the CA to issue a new certificate.
4. Deploy the new certificate across all relevant nodes, ingresses, regions, and clients.
5. Revoke the old certificate via the CA; verify CRL/OCSP or the status mechanism used by clients.
6. Verify endpoints serve the new certificate and clients validate the chain/hostname successfully.
7. Inspect signing logs, TLS handshakes, and private key access during the suspected compromise period.
8. Revoke permissions and destroy the old private key per policy after resolving dependencies.

Revoking a certificate does not automatically stop all clients from trusting it immediately. Check client caching behavior, CRL/OCSP checks, and trust policies. Issuing a new certificate while keeping the old private key does not resolve a key material compromise.

## 15. Handling Branch for Compromised HMAC Key

If an HMAC key used to sign tokens or messages is exposed:

- Create a new HMAC key version and store it in a secret manager/KMS/HSM per policy.
- Switch issuers to generate MACs using the new version.
- Verifiers accept the old version only during a short, defined transition window.
- Tokens may need revocation or re-issuance if the attacker could forge tokens with the old key.
- Track key ID/version in token headers or metadata; do not expose the secret.
- Close the transition window, reject old MACs, and destroy the old key per retention.

Do not keep verifying with the old key indefinitely merely for backward compatibility. Set a deadline, control replay, and prepare a plan to revoke issued tokens.

## 16. Audit and Evidence

The incident record should include:

- Incident ID, detection timestamp, and estimated exposure timestamp.
- Key ID/version, key type, owner, purpose, and tenant.
- Dependent data, ciphertexts, backups, replicas, and applications.
- Involved principals, credentials, sessions, or devices.
- Evidence of whether key material was exposed or only credentials/permissions were hijacked.
- Containment actions: revoked grants, disabled principals, denied operations, or disabled keys.
- New key ID/version and cutover timestamp.
- Counts of migrated succeeded/failed/unprocessed objects.
- Positive/negative test results.
- RTO, exposure duration, and residual impact.
- Retire/destroy decision, approvers, and evidence references.

Audit logs must not contain key bytes, plaintext DEKs/KEKs, private keys, tokens, or document contents. Use fingerprints, key IDs, request IDs, principal IDs, and references to protected evidence.

## 17. Extension Exercises

After completing the compromised DEK scenario, practice the following scenarios in a sandbox:

### Scenario A — Workload Credential Exposed

The KMS key is non-exportable, yet the access token of `document-service` was written into test logs.

Requirements:

- Revoke tokens/sessions and issue new credentials.
- Revoke old grants or role bindings.
- Inspect KMS `Decrypt` events during the suspected period.
- Determine whether any DEKs were returned outside legitimate workloads.
- Decide whether data re-encryption is needed and justify using evidence.

### Scenario B — KEK Exposed

Assume an attacker obtained the KEK material and a set of wrapped DEKs.

Requirements:

- Identify DEKs and ciphertexts dependent on the KEK.
- Explain why merely rewrapping DEKs with a new KEK does not revoke DEKs the attacker already unwrapped.
- Generate new DEKs and re-encrypt at-risk data.
- Inspect backups and archives.
- Propose a retirement sequence for the old KEK.

### Scenario C — Private Signing Key Exposed

Assume an artifact-signing private key was copied out of the build environment.

Requirements:

- Generate a new key pair and certificate.
- Revoke the old certificate.
- Identify artifacts needing re-signing or heightened verification.
- Update trust policies and signer identity.
- Preserve evidence of new signatures and revocation status.

## 18. Grading Rubric

| Criterion | Points |
|---|---:|
| Correctly classify key material compromise vs. principal compromise | 15 |
| Scope key ID/version, tenants, and dependencies | 10 |
| Containment and permission revocation in proper order | 15 |
| Generate new key and distinguish rewrap from re-encrypt | 15 |
| Safe, idempotent, and recoverable migration | 15 |
| Positive/negative cryptographic validation | 10 |
| Audit evidence and impact report | 10 |
| Cleanup, revocation of temporary permissions, and incident closure | 10 |
| **Total** | **100** |

Passing conditions:

- Total score of 80/100 or higher.
- No key material logged or included in reports.
- Compromised key not used to encrypt new data.
- Migration not marked complete while dependent objects remain unprocessed.
- Evidence that the new key decrypts new data and the old key is blocked from the runtime path.

## 19. Incident Closure Checklist

- [ ] Accurately classified the type of compromise.
- [ ] Identified key ID/version, owner, principal, and blast radius.
- [ ] Preserved audit evidence and related artifacts.
- [ ] Revoked compromised credentials, sessions, grants, or permissions.
- [ ] Stopped using the old key version for new protection operations.
- [ ] Created a new key version/key pair per policy.
- [ ] Re-encrypted data if key material was exposed.
- [ ] Verified new ciphertexts and negative cases.
- [ ] Reviewed backups, archives, replicas, and snapshots.
- [ ] Revoked temporary migration permissions.
- [ ] Updated inventory, alerts, owners, and audits.
- [ ] Obtained approval before disabling/destroying the old key.
- [ ] Documented data the attacker may have taken prior to containment.
- [ ] Planned root-cause remediation and recurrence prevention.

## 20. Deliverables to Submit

Learners submit a short report containing:

1. Incident summary and compromise type.
2. List of affected key IDs/versions, tenants, and objects.
3. Containment plan and revoked permissions.
4. Diagram or description of the migration flow to the new key.
5. Java lab results: attacker reads old ciphertext, new key reads new ciphertext, old key fails to read new ciphertext.
6. Table of positive/negative tests and evidence.
7. Handling plan for backups, archives, certificates/HMAC if applicable.
8. Audit evidence, cleanup, and retire/destroy decision.
9. Residual impact, especially ciphertext data the attacker may have exfiltrated prior to rotation.

Revoking a compromised key is a controlled incident response process. Revoking permissions prevents principals from continuing to use the service; rotating the key stops new data from depending on the old key; re-encryption protects data still under organizational control; auditing and validation prove the process is complete. No operation can make an attacker forget key material or plaintext they captured before containment, so early detection and blast radius limitation remain decisive factors.
