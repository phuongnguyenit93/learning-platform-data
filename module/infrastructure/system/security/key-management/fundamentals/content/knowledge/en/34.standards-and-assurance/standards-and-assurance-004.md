# OWASP Key Management Cheat Sheet

The **OWASP Key Management Cheat Sheet** is a practical guide helping development and operations teams securely manage cryptographic keys in applications. It covers the full key lifecycle: algorithm selection, key generation, storage, distribution, usage, rotation, backup, recovery, compromise handling, and key destruction.

The core principle is that a key must be managed as a security asset with a distinct identity, owner, intended purpose, access permissions, and lifecycle. A strong algorithm cannot compensate for a weakly generated key, a key stored alongside encrypted data, distribution over an insecure channel, or an inability to revoke a compromised key.

The OWASP Cheat Sheet provides technical and operational guidance for application builders. It is not a product certification, does not automatically prove compliance with a regulatory standard, and does not replace risk assessments, organizational requirements, or industry regulations. Use this guidance alongside cryptographic policies, applicable standards, and the actual capabilities of your KMS/HSM/provider.

## 1. Objectives and Scope of the Key Management Cheat Sheet

The goal of key management is to protect the confidentiality, integrity, authenticity, and availability of data throughout the key's usage lifecycle. For every key, an organization should be able to answer:

- What purpose is the key used for: encryption, decryption, signing, verification, MAC, or key agreement?
- Who or which workload owns and is permitted to use the key?
- Where is the key generated, using which provider, and with what parameters?
- Where is key material stored, and can it be exported?
- Which data, ciphertexts, signatures, or DEKs depend on the key?
- When must it be rotated, revoked, disabled, or destroyed?
- How is it backed up and recovered without creating uncontrolled copies?
- What evidence proves that key administration actions followed policy?

Management scope extends beyond private or symmetric keys. It also encompasses key-encryption keys (KEKs), data-encryption keys (DEKs), HMAC keys, signing keys, derived keys, session keys, and the metadata required to use them safely.

## 2. Establishing a Cryptographic Policy Before Generating Keys

Before calling key-generation APIs, establish a policy governing permitted algorithms and purposes. Policy must consider:

- Threat model and data sensitivity.
- Approved algorithms, key sizes, curves, and modes of operation.
- Intended key usage and prohibited operations.
- Permitted providers, KMS, or HSMs.
- Operational lifetime and rotation triggers.
- Backup, recovery, audit, and destruction requirements.
- Compatibility, regulatory, or environmental certification mandates.

Minimum computational resistance must consider adversary capabilities, how long data must remain protected, where data is stored, and likelihood of exposure. Data requiring secrecy for many years may demand stronger key choices than short-lived data. OWASP references NIST SP 800-131A for evaluating algorithm key lengths; when migrating to Elliptic Curve cryptography, compare equivalent security strengths using guidance such as NIST SP 800-57.

Do not select an algorithm simply because an API supports it or online examples use it. Avoid deprecated or unsuitable algorithms and modes for the use case, such as DES, 3DES for new designs, RC4, ECB for general data encryption, or RSA with key sizes failing current policy.

For application data encryption, prefer authenticated encryption such as AES-GCM or an organization-approved AEAD. For signatures, choose schemes with protocol-appropriate padding and parameters. For key agreement, use suitable mechanisms such as ECDH/X25519 and pass the shared secret through a KDF; never use a raw shared secret directly as an application key.

Values such as minimum key sizes, lifetimes, and allowed algorithms should be centrally managed and periodically reviewed. OWASP offers practical guidance; final policy must reflect applicable standards and deployment environment requirements.

## 3. Generating Keys with a Cryptographic Random Source

Keys must be generated using a cryptographically secure random number generator (CSPRNG) or a trusted key generation service. In Java, use **SecureRandom**, **KeyGenerator**, **KeyPairGenerator**, or a KMS/HSM. Never use **java.util.Random**, timestamps, standard UUIDs, counters, or developer-invented strings as key material.

OWASP recommends generating keys inside a cryptographic module meeting FIPS 140-2 or FIPS 140-3 requirements suitable for the environment; the random bit generator producing random values should also reside inside that module. Hardware cryptographic modules are preferred when high protection is needed. Module selection must examine standard version, certification scope, and actual applicability requirements rather than relying solely on product labels.

Example of AES key generation using JCA:

~~~java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyGeneration {
    private KeyGeneration() {
    }

    public static SecretKey generateAesKey() throws Exception {
        SecureRandom random = new SecureRandom();

        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, random);

        return generator.generateKey();
    }
}
~~~

The 256-bit length in this example is appropriate only when permitted by the provider and environment policy. If policy mandates a different configuration, supply settings from approved policy. Never self-seed `SecureRandom` with a fixed value in production; improper seeding can reduce output unpredictability.

This example uses the default JCA provider to illustrate the API. If the environment requires FIPS, configure an approved provider and cryptographic module, verify the validation scope, and ensure both key generation and the random bit generator operate inside the compliant module.

For asymmetric keys, explicitly specify the algorithm and parameters. For instance, RSA requires a policy-compliant key size; EC requires an approved named curve. With an HSM/KMS, prefer generating keys directly within the protection boundary when keys do not need to be exported.

Never write custom key generation algorithms or synthesize entropy by concatenating environment values. Use maintained, security-reviewed, organization-approved APIs and providers.

## 4. Storing Keys Separately from Protected Data

A core principle is never to store decryption keys in the same location or under the same access permissions as ciphertext such that a single data breach also exposes the key. If an attacker obtains both encrypted data and the key, encryption no longer provides a security boundary.

Common storage options:

| Mechanism | Role | Suitable Use Cases |
|---|---|---|
| KMS | Manage key resources, policies, versions, and cryptographic operations via API | Cloud applications or systems integrated with a key management service |
| HSM | Protect key material in hardware and execute operations inside the device | Critical keys, signing keys, non-exportable requirements |
| Java KeyStore | Store key entries and certificates by provider | Java applications or on-premises deployments |
| Secret manager | Store and distribute passwords, tokens, API credentials, and certain secrets | Application configuration and credentials |
| OS/platform keystore | Store keys using operating system or platform protection mechanisms | Desktop, mobile, or supported workloads |

Do not treat these options as completely interchangeable. Secret managers suit various credentials; KMS provides key lifecycle and operations; HSM protects key material with a hardware boundary. Applications should use key references or service APIs whenever possible instead of reading raw key bytes.

Avoid hardcoding keys in source code, committing them to Git, baking them into container images, writing them to logs, or storing them in broadly readable config files. Encrypting a key file with another key is meaningful only if the protecting key is stored and controlled independently.

Never store plaintext keys on persistent storage. If a key must be exported to an offline device or database, wrap it with a KEK of equal or greater algorithm strength than the protected key, and apply integrity protection to detect substitution or tampering. Whenever possible, perform access and cryptographic operations inside the vault instead of letting application code read raw keys.

When establishing or receiving keys over a protocol, key confirmation may be needed to verify both sides actually hold the expected key. Verifying key-wrapping integrity and the binding between key and metadata also helps detect swapped keys or tampered metadata.

## 5. Envelope Encryption: Separating DEKs and KEKs

Envelope encryption separates the data encryption key from the key used to protect it:

1. Generate a random DEK for the data or an appropriate data scope.
2. Encrypt the data with the DEK using AEAD.
3. Use a KEK in KMS/HSM to wrap or encrypt the DEK.
4. Store the ciphertext, encrypted DEK, and required metadata together.
5. For decryption, ask KMS/HSM to unwrap the DEK and use it to decrypt the data.

This approach avoids storing a master key inside the application with power to decrypt all data. KEKs can be centrally managed, permission-scoped per workload, and used to re-wrap DEKs during rotation.

An encrypted DEK is not raw key material, yet remains sensitive because it provides a path to the data key while the KEK is active. Metadata must record the KEK key version ID, algorithm, nonce/IV, and AAD in a standardized format.

Never reuse a DEK beyond its designed scope. For AES-GCM, ensure nonces never repeat under the same key. If a single DEK covers multiple records, implement a nonce strategy and enforce appropriate operation limits.

## 6. Secure Key Distribution

Keys and credentials must be delivered to consumers over authenticated channels protecting confidentiality and integrity. Never send key material over email, chat, tickets, logs, or uncontrolled shared files.

Principles:

- Authenticate both sender and receiver.
- Use TLS with proper endpoint authentication mechanisms.
- Provision keys or credentials based on workload identity, not solely on IP address.
- Restrict consumers, environments, and operations.
- Prefer short-lived credentials or dynamic secrets.
- Avoid exporting raw keys if the KMS/HSM can execute operations on the application's behalf.
- Log provisioning and access without logging secret values.

When key material must cross trust boundaries, use key wrapping or a key-exchange protocol designed for that purpose. Never encrypt a key with an arbitrary key or send it over the same channel as decryption details.

When keys must be transferred, use an authenticated, integrity-protected secure channel. Distributed keys must subsequently be used inside a cryptographic module matching the system's assurance requirements. OWASP references NIST SP 800-133 for additional guidance on generating and managing keying material.

## 7. Access Control and Separation of Duties

Key access permissions must follow the principle of least privilege. A principal should hold only the exact operations and key scope required:

- A service encrypting data may need only `Encrypt` or `GenerateDataKey`.
- A service reading data may need `Decrypt` on a specific set of keys.
- A signing service may sign only with its designated signing key.
- Operations teams may manage metadata without automatically holding key export rights.
- Permissions to modify key policies, grants, rotate, and destroy must be separated by responsibility.

For sensitive actions, enforce separation of duties, independent approval, or quorum per policy. Never allow a single principal to create a key, grant itself broad permissions, export the key, and delete audit records.

JIT access can grant temporary elevated privileges for a ticket or incident. Grants must bind principal, key ID, operation, expiration, and justification. Once work finishes, revoke the grant or let it expire per policy.

## 8. Using Keys Strictly for Their Intended Purpose

Do not use a single key for unrelated cryptographic purposes without proper design and analysis. Separating keys by purpose limits blast radius when a key is exposed or a policy is misconfigured.

Per principles referenced by OWASP from NIST, a key should generally serve a single purpose: encryption, authentication, key wrapping, random number generation, or digital signatures. Purpose separation simplifies policy auditing and prevents out-of-context misuse.

Examples:

- AES key for data encryption.
- HMAC key for message authentication.
- Private key for digital signing.
- Public key for signature verification or encryption per the respective protocol.
- Key agreement private key for key agreement.
- KEK for wrapping DEKs, not for encrypting data directly.

Key usage and algorithm must be compatible. Never use an RSA signing key for arbitrary encryption; never use X25519 as a signing key; never trust a peer using an unverified public key.

In key exchange protocols, ephemeral keys can provide Perfect Forward Secrecy (PFS): later compromise of long-term keys does not automatically compromise past sessions if the protocol and session-secret erasure are properly implemented. Use standardized key agreement mechanisms and never reuse ephemeral private keys outside protocol limits.

In Java, avoid converting raw keys into `String`, logging `getEncoded()`, or placing them into exceptions. For HSM-backed keys, the `Key` object may be only a handle and `getEncoded()` may return `null`; this can be expected behavior for non-exportable keys.

## 9. Rotation and Version Management

Rotation replaces one key version with a new version on a schedule or upon an event. Immutable key version IDs are needed so older ciphertexts can always identify the right key.

A common strategy is **single-write, multi-read**:

- Encrypt new data using the current version.
- Continue decrypting old data using older permitted versions.
- Re-encrypt old data or re-wrap DEKs according to plan.
- Retire/destroy old versions only after no dependencies remain and backups are verified.

Never merely repoint an alias and assume all data has migrated. An alias may point to the new version while older ciphertexts still depend on prior versions. Ciphertext/envelope metadata must record the exact version ID.

Rotation may be triggered by schedule, policy change, personnel or workload changes, suspected compromise, algorithm changes, or operational events. When a key is compromised, execute emergency incident response rather than waiting for routine rotation.

The time span a key may be used is its **cryptoperiod**. Duration must consider algorithm, key strength, environment, threat model, data sensitivity, and protected data volume. Distinguish the period for creating new protection (originator usage) from the period for processing old data (recipient usage). Do not apply one fixed schedule to every key type.

OWASP cites reference benchmarks from NIST SP 800-57: symmetric encryption keys for low-volume workloads might have an originator usage period of up to roughly two years; high-volume or link encryption systems may require limits of a day or a week. Recipient usage is typically capped at no more than three years after originator usage ends. Private signing keys typically have an originator cryptoperiod of roughly one to three years, while public verification keys may be kept longer to verify archived signed data. Static key-agreement pairs may have shorter lifetimes; ephemeral pairs are typically used for a single key-agreement transaction. These are illustrative benchmarks, not mandatory schedules for all systems.

Rotation must factor in usage volume, not just elapsed time. For example, with AES-GCM using random 96-bit IVs, encryption counts under one key must follow NIST SP 800-38D; OWASP cites a reference limit of at most $2^{32}$ encryption operations across all devices sharing a key to limit IV collision risk. High-traffic systems may need to rotate earlier based on usage counters.

Renewing a certificate does not necessarily replace the underlying key pair. Manage certificate renewal and key replacement schedules separately. Prefer automating rotation via KMS or appropriate certificate management protocols; if manual rotation is required, record timestamp, operator identity, and change/authorization reference.

## 10. Backup and Recovery

Key backups must be protected at a level equal to or higher than active keys. Losing a decryption key can render data inaccessible; exposing a backup allows attackers to recover key material.

Determine:

- Which keys may be backed up and which must remain non-exportable.
- Where backups reside, how they are encrypted, and who is permitted to restore.
- Whether dual control or quorum is required for recovery.
- Whether backups contain sufficient version and metadata to restore the exact key identity.
- How backup retention and destruction work.
- Whether service can be restored within committed RTO/RPO.

Never back up keys by exporting raw bytes to arbitrary files. Use provider-supported backup/replication features while preserving protective boundaries. Backups must be tested periodically via isolated restores; a backup never successfully restored has not proven recoverability.

Never let restoring an old backup resurrect a revoked or destroyed key. The control plane needs tombstones or reliable revocation state to prevent restored older metadata from reactivating a key outside policy.

**Escrow** is controlled retention of a key copy for recovery or investigation. OWASP notes never to escrow digital signing keys; for encryption keys, organizations may weigh escrow needs for recovering data if a key is lost or corrupted. If used, escrow must be approved, access-restricted, protected by an appropriate cryptographic module, audited, and restore-tested. Escrow is not an excuse to create uncontrolled copies.

Backup/escrow inventories should uniquely identify each key, the user or workload utilizing it, usage timestamps, protected data, and other keys wrapped by it. These relationships help scope impact during compromises and identify which copies require revocation or destruction.

## 11. Handling Exposed or Suspected Compromised Keys

Upon signs of key compromise, prioritize restricting key usage and scoping impact:

1. Identify key ID/version, key type, owner, and dependent systems.
2. Revoke suspicious grants, credentials, or access permissions.
3. Disable the key if appropriate for the situation and policy.
4. Issue a new key version from a trusted source.
5. Switch writers and consumers to the new key.
6. Re-encrypt data or re-wrap DEKs where needed.
7. Inspect usage logs, signatures, ciphertexts, and potentially accessed data.
8. Evaluate backups, replicas, and exported raw key copies.
9. Notify and preserve evidence per incident response procedures.
10. Destroy compromised material once dependencies and legal requirements are satisfied.

Appropriate actions depend on key type. If a private signing key is exposed, certificates may need revocation, key pairs replaced, and signatures during the risk window evaluated. If a KEK is exposed, encrypted DEKs may require re-wrapping under a new KEK; if a DEK is also exposed, data may need re-encryption with a new DEK.

The compromise recovery plan must be documented and readily accessible during an incident. It should state who to notify and who executes recovery, re-keying methods, key inventory and usage locations, staff training, revocation-status verification procedures, end-to-end monitoring of re-keying activities, and how to identify potentially affected data or signatures. Depending on the incident, inspecting devices, identifying untrusted signatures, and distributing new keying material may be required.

Do not merely delete a file or secret from a store and consider the incident resolved. If a value has been exposed, it must be treated as untrusted and revoked/rotated across all systems that actually accept it.

## 12. Destruction and Crypto-Erasure

When a key is no longer needed, destroy it per policy and verify exact provider semantics. Distinguish:

- Disable: prevents certain operations, but can be re-enabled.
- Revoke access: removes principal permissions; key material still exists.
- Delete alias/entry: deletes a reference; does not necessarily destroy material.
- Schedule deletion: schedules destruction after a waiting window.
- Destroy/zeroize: destroys key material per KMS/HSM guarantees.
- Crypto-erasure: renders data undecryptable by destroying all copies of required keys.

Crypto-erasure is meaningful only if no decryption key copies, exports, DEKs, backups, or plaintext remain in other systems. Destroying a KEK is insufficient if DEKs are stored separately elsewhere. Destroying a private key does not require deleting the public key used to verify older signatures.

Do not use a unit test or single decryption failure as proof that all copies were zeroized. Reconcile metadata, audits, replicas, backups, and provider evidence; limitations of proving physical erasure must be documented.

## 13. Auditing and Traceability

Critical lifecycle operations must be audited: create, import, export, use, grant, rotate, disable, revoke, backup, restore, and destroy.

An audit event should contain:

- Actor or workload identity.
- Key ID and version.
- Operation and purpose.
- Timestamp, request ID, and correlation ID.
- Policy/approval context.
- Outcome: success, denial, or error.
- Provider, KMS/HSM resource, and environment.
- Reason or change/incident reference.

Never log raw keys, secrets, tokens, plaintext, or sensitive data. Audit logs should be shipped to a centralized store with segregated access, synchronized clocks, and suitable tamper-resistance mechanisms.

Monitoring must detect out-of-baseline access, repeated `AccessDenied` events, off-hours sensitive operations, anomalous policy changes, failed rotations, expiring keys, and backup/recovery failures. Alerts should reflect key criticality and operation rather than raw event counts alone.

Accountability must cover humans and workloads authorized to view, use, or control keys, even when key material is held in ciphertext form. At minimum, the system must know who can view plaintext symmetric/private keys; a stronger goal is tracking every principal authorized to access or administer keys. OWASP recommends periodically reviewing both security plans/procedures and the effectiveness of protective controls; operator and maintainer activity should also be reviewed to spot anomalous behavior.

## 14. Java Example: Generating and Using Keys Without Exporting Key Material

The following example demonstrates generating an AES key and encrypting with AES-GCM. The key stays inside a `SecretKey` object; the application does not call `getEncoded()` and does not log key material.

~~~java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class SecureDataEncryption {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_LENGTH_BITS = 128;

    private SecureDataEncryption() {
    }

    public static SecretKey createKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, new SecureRandom());
        return generator.generateKey();
    }

    public static byte[] encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] aad) throws Exception {

        byte[] nonce = new byte[NONCE_LENGTH];
        new SecureRandom().nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_LENGTH_BITS, nonce)
        );
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Illustrative format: nonce || ciphertext || authentication tag.
        byte[] result = new byte[nonce.length + ciphertextAndTag.length];
        System.arraycopy(nonce, 0, result, 0, nonce.length);
        System.arraycopy(
            ciphertextAndTag, 0, result, nonce.length,
            ciphertextAndTag.length
        );

        return result;
    }
}
~~~

This illustrates JCA APIs, not a complete key management system. In a real application:

- Keys should be stored or referenced in a KeyStore/KMS/HSM per policy.
- Nonces must be unique per key; at high volume or across multiple instances, use a provably non-repeating nonce strategy.
- AAD should be built from stably encoded metadata such as record ID, tenant, and format version.
- Ciphertext must store nonce, key version ID, and metadata required for decryption.
- When using a KMS/HSM, prefer envelope encryption and wrap/unwrap DEK operations via the service.
- Never return raw key material to callers merely for integration convenience.

## 15. Protecting Keys in Memory

Keys can be exposed while in plaintext in RAM, even if stored securely in an HSM or KMS. Understand where processes hold key material, for how long, and which components can read that memory region.

- Minimize the duration keys remain in plaintext in memory.
- Limit copy counts and avoid passing key material unnecessarily through multiple application layers.
- Never put keys in `String`s, logs, exceptions, heap dumps, or telemetry.
- Restrict permissions to read process memory, debug interfaces, crash dumps, and swap per platform policy.
- Prefer executing operations inside a KMS/HSM or secure cryptographic module rather than loading raw keys into the application.
- Use platform zeroization or secure-memory APIs where available; understand the limitations of managed runtimes.

In Java, overwriting a `byte`/`char` array is strictly best-effort. The garbage collector may relocate objects, libraries may make internal copies, and `String` is immutable. Never claim all copies have been erased simply because `Arrays.fill` was called on a buffer. For keys that do not require export, retain them as provider-managed handles.

## 16. Trust Stores and Certificates

A trust store holds certificates, public keys, and trust anchors used by an application to authenticate peers or certificate chains. A trust store is not a place to blindly trust every added certificate. Inserting an untrusted root certificate can cause the application to accept spoofed endpoints or identities.

Required controls:

- Restrict which users and applications may update the trust store.
- Protect the integrity of stored certificates and objects.
- Prohibit exporting key entries without authentication and authorization.
- Enforce strict policies on exporting key material between applications and network components.
- Use a secure trust-store update process with review, auditing, and rollback capability.
- Distinguish distributable public certificates from corresponding private keys that must stay secret.

Trust store testing should cover valid certificates, expired certificates, untrusted chains, substituted root certificates, and unauthorized update attempts. Do not test merely whether the trust store file opens.

## 17. Selecting Key Management and Cryptographic Libraries

Use only reputable, actively maintained, and updated cryptographic libraries. Prefer implementations that have been independently tested or evaluated/validated for environmental requirements, such as FIPS-compliant modules when required by policy or regulation.

When selecting a library/provider, examine:

- Maintenance history, patching process, and JDK compatibility.
- Algorithms, parameters, and key usages actually supported.
- How key material, memory, exceptions, and logs are handled.
- Integration capabilities with KeyStore, PKCS#11, KMS, or HSM.
- Testing/validation evidence and exact certification scope.
- Error handling, rotation, non-exportable keys, and auditing capabilities.

Do not assume a library carrying a FIPS label or a familiar provider name proves every application configuration is compliant. Identify which module is validated, which version, which operating mode, and which operations fall within that scope.

## 18. OWASP Key Management Cheat Sheet Application Checklist

Use the following checklist when designing or reviewing a system:

| Category | Verification Question |
|---|---|
| Policy | Are algorithms, key sizes, usages, and providers approved? |
| Generation | Are keys generated using CSPRNG, `KeyGenerator`, `KeyPairGenerator`, or a trusted KMS/HSM? |
| Storage | Is key material separated from ciphertext and protected by an appropriate KMS/HSM/KeyStore? |
| Distribution | Are keys/credentials distributed over authenticated and protected channels? |
| Access control | Do permissions follow least privilege, workload identity, JIT, and separation of duties? |
| Usage | Are keys used strictly for their intended purpose, algorithm, and protocol? |
| Rotation | Are version IDs, write versions, read compatibility, and migration plans in place? |
| Backup | Are backups protected, restore-tested, and access-controlled? |
| Compromise | Does a playbook exist for revocation, rotation, re-encryption, and investigation? |
| Destruction | Are replicas, backups, caches, exports, and dependencies handled prior to destruction? |
| Audit | Are lifecycle operations audited and logs free of key material? |
| Testing | Are unit, integration, negative, recovery, and provider/HSM tests in place? |

A checklist does not replace inspecting evidence. For every "Yes" answer, identify the supporting artifact or evidence: policy, KMS configuration, test report, audit event, recovery exercise, change record, or provider attestation.

## 19. Common Mistakes When Applying the Guidance

| Mistake | Consequence | Prevention |
|---|---|---|
| Choosing a strong algorithm while ignoring key management | Keys may be exposed or lose control | Manage the entire lifecycle |
| Hardcoding keys in source or images | Keys spread into Git, artifacts, and copies | Fetch key references/secrets at runtime |
| Storing keys next to ciphertext | A single data breach exposes the key | Separate permissions and key storage locations |
| Using one key for multiple purposes | Increases blast radius and complicates rotation | Separate keys by usage |
| Exporting raw keys unnecessarily | Creates hard-to-control copies | Use KMS/HSM operations and non-exportable keys |
| Rotating only by changing an alias | Old ciphertexts may fail to identify the right version | Store key version ID in metadata |
| Not testing backup restores | Risk losing decryptability during incidents | Conduct periodic recovery drills |
| Declaring destruction merely by deleting an alias | Key material still exists | Verify object state and provider evidence |
| Lacking an incident playbook | Slow and inconsistent compromise response | Rehearse revoke/rotate/re-encrypt workflows |
| Treating the Cheat Sheet as compliance certification | Misjudges actual assurance level | Cross-reference specific applicable standards and requirements |

## 20. Secure Implementation Principles

- Establish cryptographic policy before creating keys; specify algorithms, parameters, key usages, providers, and lifecycle.
- Use a CSPRNG or trusted KMS/HSM to generate keys; never roll your own RNG.
- Separate key material from ciphertexts, source code, images, and logs.
- Prefer KMS/HSM and envelope encryption where architecturally suitable.
- Grant least-privilege access by principal, key, operation, and environment.
- Separate duties for creation, import, export, rotation, policy changes, and destruction.
- Attach key version IDs to ciphertexts/envelopes and maintain readability of old data during transitions.
- Protect backups, test restores, and inventory all copies.
- Maintain a compromise handling playbook and verify dependent data scope.
- Destroy only after resolving dependencies, backups, replicas, and retention.
- Audit thoroughly without logging key material, tokens, or plaintext.
- Test providers, KMS/HSM, rotation, recovery, access denials, and destruction in isolated environments.
- Use the OWASP Cheat Sheet as practical guidance; cross-reference regulations, standards, and internal policies before claiming assurance or compliance.

The OWASP Key Management Cheat Sheet emphasizes that data protection depends on managing keys across their entire lifecycle. Suitable algorithms, trusted key generation, protected storage, least-privilege access, controlled rotation, backup/recovery, and evidenced destruction must be engineered as a unified system. Only with corresponding policies, testing, and auditing can an organization assess the actual assurance level of its key management.

References:

- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management.
- NIST SP 800-38D — Galois/Counter Mode (GCM) and GMAC.
- NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization.
- NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths.
- NIST SP 800-133 — Recommendation for Cryptographic Key Generation.
