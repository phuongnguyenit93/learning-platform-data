# Cryptography Usage Requirements

## 1. Cryptographic Requirements Start from Assets and Risks

Cryptography provides mechanisms such as encryption, message authentication, digital signatures, hash functions, and random value generation. In security requirements design, the first task is not choosing an algorithm name, but identifying the data that needs protection, what capabilities the adversary has, and which properties must be preserved.

A requirement such as "the system must use AES-256" does not answer which data is encrypted, where the key is stored, who is allowed to decrypt, how tampered data is handled, or whether data can be recovered if the key is lost. One could satisfy those exact words by encrypting a file with a hard-coded key stored right next to the file, yet completely fail to achieve the desired risk reduction goal.

Conversely, a meaningful requirement can start like this:

> Learning outcome exports must remain confidential if a database backup is read without authorization, under the assumption that the reader does not have permission to use the application's key service.

From this goal, one can then determine the encryption layer, key permission separation, storage format, and acceptance evidence. If an adversary has already compromised a process granted decryption permissions, that same mechanism does not on its own protect the plaintext that the legitimate process can read.

OWASP recommends starting from a threat model and choosing the appropriate encryption layer; encryption at the hardware, filesystem, database, or application layer protects different boundaries. [OWASP: Cryptographic Storage](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#architectural-design).

This lesson focuses on how to specify and verify the use of cryptography in a system. Illustrative algorithm names and limits must be placed into the project's approved profile before actual use, rather than being treated as ready-made production configurations from the learning module.

## 2. Building an Asset, Adversary, and Required Property Matrix

For a learning platform, the following cases can be analyzed:

| Asset or flow | Adversary capability in the scenario | Property to preserve |
| --- | --- | --- |
| Credentials over the network | Observing or interfering with the transmission path | Confidentiality, integrity, and peer authentication per protocol |
| Learning outcome export in backup | Reading the backup without permission to use keys | Content confidentiality |
| Encrypted report in storage | Modifying bytes or swapping blobs between records | Tamper and context-mismatch detection |
| Account password | Reading the verifier store | Increasing offline guessing cost; not storing recoverable passwords |
| Course certificate issued externally | Able to modify file contents | Signature verification and linkage to a trusted issuer |
| Reset token | Able to guess or try multiple tokens | Unpredictability, time limits, and business-level anti-reuse |
| Connection between service and KMS | Able to call from an unauthorized workload | Workload authentication and restriction of key operations |

Each row must also state its assumptions. For example, "storage is read" is different from "the application is compromised," and "a file has a valid signature" is different from "the private key holder has never been compromised." Do not use a single mechanism to claim guarantees that fall outside its boundaries.

Before protecting data with cryptography, one should ask whether the data needs to be stored at all, and whether its granularity or retention period can be reduced. Not storing an unnecessary secret usually reduces risk and key management cost better than keeping it and adding an encryption layer.

## 3. Choosing Mechanisms by Objective, Not Using One Tool for Everything

| Mechanism | Suitable objective | What it does not provide on its own |
| --- | --- | --- |
| TLS | Protecting the transmission channel between endpoints authenticated per configuration | Does not automatically encrypt data in the database or enforce business authorization |
| Authenticated encryption, such as an approved AEAD profile | Confidentiality and tamper detection of data, plus associated data if present | Does not automatically prevent replay or grant decryption permission to an actor |
| Cryptographic hash function | Digests and constructions requiring appropriate hash properties | An unprotected digest does not prove who created the message |
| Dedicated password hashing / KDF | Storing password verifiers with salt and appropriate guessing cost | Does not replace rate limiting, MFA, or password quality |
| MAC/HMAC | Integrity and message authentication among parties sharing a key | Does not keep content confidential and cannot distinguish which key-holding party created the MAC |
| Digital signature | Verifying a message with a public key under an established trust model | Does not automatically hide content or prove current business permissions |
| Cryptographic random generator | Keys, tokens, or nonces as required by the protocol | A random value does not automatically carry a TTL, scope, or usage permission |
| Base64, hex, data encoding | Changing byte representation | Not security encryption and does not preserve confidentiality |

### 3.1. Plain Hashes Do Not Replace MACs

If an attacker who alters data can also alter the digest stored next to the data, comparing a newly computed hash with that digest provides no evidence of origin authenticity. A MAC uses a shared secret key for a different objective. Do not invent a custom MAC by concatenating a key with data and calling a hash; use a standard mechanism with an approved profile. [RFC 2104: HMAC](https://www.rfc-editor.org/rfc/rfc2104.html).

Similarly, an email address or identifier with a small value domain can be guessed by computing hashes in bulk. Hashing a value does not by default turn it into a hard-to-recover secret.

### 3.2. Passwords Require a Dedicated Mechanism

For password-based login, the usual objective is verification without needing to recover the original password. OWASP recommends adaptive password hashing such as Argon2id, with appropriate alternatives when different deployment constraints apply. Do not use a plain fast hash as a password storage mechanism. [OWASP: Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Requirements must lock down how parameters are chosen based on resources, current policy, login load, and verifier upgrade plans. Do not merely state "salted" while ignoring computational cost or rehash behavior when the profile changes.

### 3.3. A Signature Does Not Mean Content Is Hidden

A document or token that is only signed can still have its content read if there is no separate encryption layer. A valid signature also needs to be verified against the right public key, issuer, context, and validity period trusted by the application.

Do not describe a signature as absolute proof that an individual understood or approved a transaction. Private key management, subject identification, confirmation flows, and operational evidence all affect how the system interprets verification results.

## 4. Defining Protection Boundaries: In Transit, at Rest, and in Use

### 4.1. In Transit

TLS requirements must describe each hop: browser to edge, edge to service, service to database, object storage, or KMS. The edge using HTTPS does not by itself prove that downstream hops have appropriate protection.

A TLS profile must specify allowed protocols/cipher suites, certificate and hostname checks, trust store management, renewal, and behavior when verification fails. Do not disable certificate verification to work around an integration error. Current OWASP guidance recommends TLS 1.3 and maintaining TLS 1.2 only when needed for compatibility with an appropriate configuration. [OWASP: Transport Layer Security](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).

For operations with side effects, characteristics such as replay of early data must be evaluated according to the protocol and endpoint behavior. Do not assume that "over TLS" means every request is processed only once.

### 4.2. At Rest

Disk encryption can be suitable for device loss risks. Database encryption can protect data files or backups depending on the deployment model. Application-level encryption can keep ciphertext in the database and separate key usage permissions from database read permissions.

The choice of encryption layer must match the adversary in the asset matrix. If the database decrypts transparently for a query account, that layer does not by itself prevent the query account from reading the content. If the application is allowed to decrypt every tenant, a compromised application process remains a major risk boundary.

### 4.3. In Use

To process a report, a legitimate process typically needs plaintext in memory. Requirements must restrict where plaintext appears, temporary retention duration, and copies via logs, traces, crash dumps, caches, or temporary files.

Do not claim a guarantee that every copy in memory is wiped simply because a variable was set to null. Runtime, library, and infrastructure characteristics must be considered if the threat model requires deeper protection of data in use.

## 5. What Components Does a Complete Cryptographic Requirement Need?

A specification template may include:

```text
Objective: security property and risk to reduce
Asset/scope: data, flows, and applicable environment
Assumptions: what permissions the adversary does and does not have
Crypto profile: approved protocol/algorithm, mode, parameters, and library
Keys: generation source, owner, usage permissions, lifecycle, backup, and compromise handling
Format/context: version, metadata, AAD, or verified content
Errors: behavior on authentication failure, unavailable keys, or unknown format
Operations: usage limits, rotation, migration, and recoverability
Evidence: configuration, testing, effective permissions, and drills
```

Example requirement for learning reports:

> Reports belonging to classified data must be protected with authenticated encryption under an approved profile before being stored in the report repository. Plain database read permission must not grant key usage permission. When data or authentication context is invalid, the system must not return plaintext and must not write an unencrypted fallback copy.

This requirement must be supplemented with the specific profile, data store scope, KMS permissions, and error criteria. It is better than an algorithm slogan because it links the objective to enforcement boundaries and evidence to be collected.

Operational clauses such as incident response timelines, RTO/RPO, or cryptoperiod must be finalized by the project based on risk and system capability. Do not apply a single generic number to every key just to fill out a form.

## 6. For AEAD, Nonce, Associated Data, and Errors Must All Be Specified

AEAD combines encryption with data authentication and can additionally authenticate unencrypted associated data. When authentication fails, the consumer must not receive plaintext as a valid result. [RFC 5116: Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116.html).

A sample profile might use AES-GCM with a 256-bit key, 96-bit nonce, and 128-bit tag. This is an illustrative choice that must be confirmed in the project's crypto standard, not a conclusion that every system is forced to use that exact parameter set. NIST SP 800-38D describes GCM as an authenticated encryption with associated data mechanism. [NIST: SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final).

### 6.1. A Nonce Is Not Just a Field of Sufficient Length

With GCM, nonce uniqueness under the same key is a critical condition. Requirements must state the generation strategy and profile usage limits, covering multiple processes, multiple nodes, retries, and snapshot restores. Never reuse a key–nonce pair to re-encrypt merely because the record or plaintext is identical.

If using random nonces, key usage limits and collision probability must be evaluated under the approved design. If using a counter, uniqueness must be preserved across concurrency, restarts, and restores. A test that generates a few thousand unique values does not by itself prove the invariant for the entire system.

### 6.2. Binding Ciphertext to the Correct Resource

Suppose the same service encrypts reports for multiple tenants. If only the blob contents are authenticated without binding context, a valid ciphertext could be copied to another location and decrypted under an unintended meaning.

AAD for the scenario may include tenant ID, report ID, purpose `learning-report`, and format version. These values must be obtained from or checked against authoritative server context, rather than merely trusting metadata accompanying the blob. AAD serialization must be stable and unambiguous; do not concatenate strings with arbitrary delimiters while ignoring representation collisions.

AAD is authenticated, not kept confidential by AEAD. If metadata itself is sensitive, decide how to place or protect the metadata as a separate decision.

### 6.3. Cryptographic Integrity Is Not Business Anti-Rollback

An old valid ciphertext can still pass authentication if resubmitted in the right context. If reverting to an older report must be detected, the system must have an authoritative version, expiration, or anti-replay/rollback state.

Simply placing a version inside the blob is insufficient if an adversary can roll back both the blob and the version the system uses as its source of truth. The threat model must indicate which state is trusted and how data freshness is verified.

## 7. Java Example: Separating Business Authorization from the Cryptographic Service

The following Java 17 example illustrates the boundary of cryptography usage without implementing algorithms directly. The `ReportCrypto` interface must be implemented using an approved library/service and fulfill the contract documented in the comments.

```java
import java.util.Objects;
import java.util.UUID;

public final class ProtectedReports {
    public record Actor(UUID subjectId, UUID tenantId) {
        public Actor {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
        }
    }

    public record Context(
            UUID tenantId,
            UUID reportId,
            String purpose,
            int formatVersion
    ) {}

    public record Envelope(
            int formatVersion,
            String suiteId,
            String keyRef,
            byte[] payload
    ) {
        public Envelope {
            Objects.requireNonNull(suiteId);
            Objects.requireNonNull(keyRef);
            payload = Objects.requireNonNull(payload).clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }
    }

    public interface AccessPolicy {
        void requireRead(Actor actor, UUID reportId);
        void requireWrite(Actor actor, UUID reportId);
    }

    public interface ReportCrypto {
        // Use only allowed profile/key; bind Context into AAD.
        // Fail on error; do not return a plaintext payload fallback.
        Envelope seal(Context context, byte[] plaintext);

        // Restrict format/suite/keyRef against trusted registry.
        // Return plaintext only after full authentication succeeds.
        byte[] open(Context expectedContext, Envelope envelope);
    }

    public interface Repository {
        void save(UUID tenantId, UUID reportId, Envelope envelope);
        Envelope load(UUID tenantId, UUID reportId);
    }

    private final AccessPolicy access;
    private final ReportCrypto crypto;
    private final Repository repository;

    public ProtectedReports(
            AccessPolicy access,
            ReportCrypto crypto,
            Repository repository
    ) {
        this.access = Objects.requireNonNull(access);
        this.crypto = Objects.requireNonNull(crypto);
        this.repository = Objects.requireNonNull(repository);
    }

    public void write(Actor actor, UUID reportId, byte[] plaintext) {
        access.requireWrite(actor, reportId);
        Objects.requireNonNull(plaintext);
        if (plaintext.length > 1_048_576) {
            throw new IllegalArgumentException("Report exceeds example limit");
        }
        Context context = context(actor, reportId);
        Envelope envelope = Objects.requireNonNull(crypto.seal(context, plaintext));
        repository.save(actor.tenantId(), reportId, envelope);
    }

    public byte[] read(Actor actor, UUID reportId) {
        access.requireRead(actor, reportId);
        Envelope envelope = repository.load(actor.tenantId(), reportId);
        return crypto.open(context(actor, reportId), envelope);
    }

    private static Context context(Actor actor, UUID reportId) {
        return new Context(actor.tenantId(), reportId, "learning-report", 1);
    }
}
```

`Actor` must originate from server-side authentication context and must not be deserialized arbitrarily from the request. `AccessPolicy` remains responsible for checking object, tenant, and operation; possession of a ciphertext or key reference does not grant permission to read a report.

The one-MiB limit is an illustrative policy for small reports, not a universal security threshold. `Repository` must enforce tenant scoping and necessary concurrency/transactional conditions. The code above does not replace those domain constraints.

`Envelope.payload` is a representation defined by the crypto provider containing necessary components such as ciphertext/nonce/tag according to the approved format. Metadata in the envelope must not be allowed to arbitrarily choose an unfamiliar algorithm, fetch a key from an arbitrary URL, or enable an unauthenticated fallback.

These interfaces help tests clearly verify: an unauthorized actor cannot invoke the decryption path; a seal failure does not lead to storing plaintext; and an authentication failure does not return a partial report. They do not by themselves prove the cryptographic implementation is correct—that part requires separate provider configuration, review, and evidence.

## 8. Key Management Is Part of the Requirement, Not a Secondary Implementation Detail

A key needs an owner, purpose, and lifecycle from generation to retirement or destruction. OWASP emphasizes protecting key material, binding keys to their intended purpose, and planning for key compromise. [OWASP: Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

### 8.1. Distinguishing Values Often Lumped Together as Secrets

| Value | Role | Requirements to establish |
| --- | --- | --- |
| Symmetric key / private key | Perform privileged cryptographic operations | Confidentiality, entropy, usage scope, and lifecycle |
| Public key | Verify or participate in a protocol per key type | Authenticity of the key–subject/purpose binding |
| Password verifier salt | Differentiate processing of passwords | Generation/storage rules per password hashing scheme; usually does not need confidentiality |
| Nonce/IV | Mode or protocol parameter | Uniqueness, unpredictability, or other conditions per the exact mechanism |
| Authentication tag/MAC | Keyed integrity verification evidence | Proper verification before accepting data |
| Key reference/version | Select an allowed key in the registry | Prevent metadata from expanding key usage permissions |

Do not replace a nonce with a salt merely because both contain random bytes. Do not use a user's password directly as an AES key. If a design genuinely needs to derive a key from a password, it must have a dedicated KDF and profile for that goal rather than reusing a hash slice from the login flow.

### 8.2. Key Usage Permissions and Storage Read Permissions Must Be Separated

In the report backup scenario, permission to download a backup must not imply permission to unwrap or decrypt. Separate service identities, KMS policies, environments, and usage purposes so a single operational permission does not automatically hold full plaintext-reading capability.

Do not store plaintext keys alongside ciphertext, in source code, or in artifacts sharing the same read permissions as the data store. An environment variable can also be exposed via configuration, dumps, or operational tools; it is not by default equivalent to a KMS/HSM with controlled usage permissions and auditing.

A KMS/HSM does not automatically enforce business authorization for every request. A workload allowed to decrypt too broadly can still become a read path for multiple tenants. Identity, key scope, purpose, context, and caller permissions must be restricted at the application layer.

### 8.3. Sample Registry Lifecycle

An application registry may represent usage states as follows:

| State in sample design | Allowed behavior |
| --- | --- |
| Prepared | Generated, verified, and permissions configured; not yet used for new data |
| Active for write/read | Allowed to protect new data and open valid data per policy |
| Read-only historical | No new encryption; only decrypts old data that must be retained |
| Suspended/restricted | Operations halted or restricted for investigation per policy |
| Compromised | Handled under incident plan; no longer treated as a normal active key |
| Destroyed | Key material no longer exists to perform operations within the verified destruction scope |

This is an illustrative registry behavior model, not a list replacing every state in key management standards. Each deployment must map accurately to provider states and organizational policy.

Cryptoperiod and key usage limits should depend on sensitivity, profile, data volume, compromise risk, and operational capability. Do not wait for a scheduled rotation date if mode usage limits have been reached or there are signs of key exposure.

## 9. Envelope Encryption and Recoverability

A common architecture separates the data encryption key (DEK) from the key encryption key (KEK):

```text
Report plaintext
  └── AEAD using DEK + context
      └── ciphertext and authentication parameters

DEK
  └── protected by approved key wrapping mechanism under KEK
      └── wrapped DEK

Data store holds ciphertext, parameters, wrapped DEK, and key reference.
Authoritative KEK/key material is managed outside data store read permissions.
```

The diagram is a conceptual model. How a KMS specifically generates, unwraps, or uses a DEK depends on the chosen API and profile. Do not use having two key names to infer that data is protected if unwrap permissions remain open to any database reader.

### 9.1. Rotation Is Not Always the Same Operation

Changing a KEK may allow rewrapping DEKs without re-encrypting all content, depending on architecture/provider. Changing a DEK or changing a cipher profile usually requires reprocessing ciphertext according to a corresponding migration plan.

Requirements must specify which key version new data uses, which versions old data can still be opened with, how migration progress is measured, and when permissions on old keys can be retired. "Rotation succeeded" is not enough if it is still unknown how many blobs depend on the key version about to be destroyed.

A batch migration must preserve context, tenant permissions, and integrity. Write new ciphertext together with metadata consistently; on failure, never leave a record pointing to the new key version while the payload remains in the old format.

### 9.2. Key Backups Must Match Data Recovery Needs

Backing up encrypted data while losing the key recovery path can lead to losing the ability to read valid data. Conversely, an unprotected copy of keys can defeat the security objective of backups.

Restore drills must be conducted in an authorized environment with separated permissions: load the proper data snapshot, restore the necessary registry/key references, validate control data, and prove that a party holding only the backup does not automatically have decryption permission.

If nonces rely on state that can roll back upon restore, the recovery plan must prevent subsequent repetition of a key–nonce pair. Recovering old plaintext is not enough to prove the system can continue encrypting new data safely.

### 9.3. Key Destruction Does Not Automatically Erase All Traces of Data

Cryptographic erasure must describe which key copies, cached/wrapped DEKs, replicas, and backups are in scope. Plaintext already exported, logged, or sent to recipients does not disappear simply because a key in KMS is deleted.

Do not destroy a key version still needed for data that must be retained before completing dependency checks and processing approvals. Data deletion, retention, and legal holds for a project require separate procedures; a crypto migration job does not automatically have authority to decide those obligations.

## 10. Cryptographic Errors Must Not Degrade into Plaintext or Skip Verification

Errors requiring deterministic behavior include: invalid tag, AAD mismatch, unauthorized key reference, unsupported format, KMS timeout, invalid certificate, and key in a disallowed state.

| Error | Behavior to preserve in the scenario |
| --- | --- |
| Ciphertext authentication failure | Do not return plaintext or partial plaintext; external error does not leak sensitive details |
| Key reference outside registry | Do not fetch out-of-policy keys/URLs and do not try arbitrary keys |
| Crypto provider unavailable | Do not store plaintext fallback, do not report false success |
| Invalid certificate/hostname | Do not disable verification or switch to an unprotected channel |
| Unknown format or suite | Reject per contract; do not guess a weaker mode |
| Restricted/revoked key | Enforce state policy, including related caches or background workers |

Fail-closed does not mean ignoring availability requirements. Timeouts, bounded retries, circuit breakers, RTO/RPO, and appropriate recovery mechanisms must be settled. A temporary queue holding plaintext outside policy is not an acceptable availability workaround just because KMS is failing.

If key/DEK caching is used, scope, lifetime, size limits, appropriate memory protection, and behavior when key permissions change must be specified. Do not promise "immediate revocation takes effect" if the cache path continues using key material under an unexamined TTL.

External messages can be grouped under an error contract to reduce sensitive state exposure; internal auditing still needs sufficient reason codes for investigation. Do not put key bytes, passwords, report plaintext, or full sensitive payloads into logs to diagnose errors.

## 11. Crypto Agility Needs Control

Algorithms, protocols, providers, or operational constraints can change. The system needs to know which profile data uses, where it resides, and which key versions it still depends on in order to change in a planned manner.

An envelope with a version and suite ID helps select an approved implementation. However, it is not license for a client to arbitrarily supply algorithm names, tag lengths, or key URLs. Readers need a format/profile allowlist and a deprecation plan for old formats, without falling back automatically after authentication failures.

When transitioning profiles, distinguish "stop writing new data with the old profile" from "stop reading old data." A bounded read period may be needed for migration, but its deadline, owner, and risk must be known; do not keep old parsers indefinitely just because one metadata version remains.

For data requiring long-term confidentiality or signatures needing verification for many years, the protection lifetime is an input for specialists and owners to choose an appropriate technology roadmap, including evaluating standard changes. Do not invent algorithms or combine primitives on your own to solve an unanalyzed future requirement.

Approved profiles should record revision, selection rationale, provider, parameters, usage limits, and review schedule. A long-term requirement referencing a profile through a clear governance mechanism is usually easier to maintain than scattering algorithm constants with no owner across multiple services.

## 12. Verifiable Security Requirements Set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-CR-01 | Each cryptographic use case has explicitly documented assets, objectives, adversaries, and trust boundary assumptions | Threat model matrix and architecture links |
| SR-CR-02 | Data requiring protection at rest is handled at a layer addressing the identified adversary | Data flow review, storage/backup inspection, and effective permissions |
| SR-CR-03 | Protocols, algorithms, parameters, and libraries follow the approved crypto profile; no client-supplied choices outside the registry | Configuration/provider readback and unknown metadata cases |
| SR-CR-04 | Keys and tokens requiring unpredictability are generated with a CSPRNG per scheme; no hard-coded key material | Generation source review and provisioning path |
| SR-CR-05 | Keys do not share read permissions with ciphertext; identities have only necessary key operations | Storage/KMS permission matrix and denied workload tests |
| SR-CR-06 | AEAD authenticates ciphertext and context before returning plaintext; errors have no unprotected fallback | Payload, tag, nonce, or AAD tampering cases and side-effect checks |
| SR-CR-07 | Per-key nonce invariant holds across concurrency, retries, restarts, and restores | Nonce source design, usage limits, and lifecycle checks |
| SR-CR-08 | Passwords use an appropriate password hashing profile with salt/parameters and a verifier upgrade path | Configuration and policy-based verifier/rehash checks |
| SR-CR-09 | KMS/provider/TLS failures do not lead to plaintext storage or skipped verification | Controlled fault injection and state readback |
| SR-CR-10 | Keys have an owner, purpose, status, cryptoperiod, usage limits, and compromise plan | Registry and corresponding procedures/drills |
| SR-CR-11 | Backup/restore preserves legitimate readability without breaking cryptographic conditions after recovery | Data restore drill, key dependencies, and continued writes |
| SR-CR-12 | Rotation/migration has versioning, progress tracking, and gates before retiring/destroying old keys | Envelope/key version reconciliation and migration results |
| SR-CR-13 | Plaintext, passwords, and key material do not enter logs/traces/temp files outside policy | Observability channel checks using canary data |
| SR-CR-14 | Authorization, replay/rollback, and business invariants are handled separately from cryptographic verification | Unauthorized actor, context swap, and valid data replay cases |

Requirements must tie to actual scope. If an endpoint does not use passwords, SR-CR-08 does not force adding a password flow. If a use case only needs signatures rather than confidentiality, specify proper signing/verification permissions instead of adding pointless encryption.

A requirement such as "all data is encrypted" must be broken down by where it appears: database, object storage, cache, exports, backups, and telemetry. Each location has its own permissions and lifecycle; a single database encryption setting does not automatically cover all of them.

## 13. Designing Verification Evidence

This section describes how to verify a product implementation; it does not claim that the tests below have been run in this lesson.

### 13.1. Proving Objectives and Limits

For sample reports, a non-sensitive canary string can be placed in test data, and its representation observed across in-scope stores. Canaries help locate unintended plaintext storage or logging, but "canary not found" does not replace reviewing key permissions and profile correctness.

A successful encrypt-then-decrypt test only proves the happy path recovers that data. It does not prove the system detects tampering, binds tenants, or keeps key material outside storage read permissions.

### 13.2. Test Case Matrix

| Case | Condition/operation | Expectation |
| --- | --- | --- |
| K1 | Authorized actor writes and reads report | Data recovers accurately; storage holds protected representation |
| K2 | Actor from a different tenant requests read | Blocked by permissions; does not get plaintext merely by having report ID |
| K3 | Alter part of ciphertext or tag | Authentication fails; no partial data returned |
| K4 | Change nonce or expected context | Not accepted as a valid report |
| K5 | Copy tenant A's envelope into tenant B's slot | Does not decrypt as valid data under context B |
| K6 | Return unauthorized keyRef or suiteId | Rejected; does not access arbitrary endpoint/key |
| K7 | KMS timeout or operation denied | Does not store plaintext; does not report false update success |
| K8 | Multiple nodes/retries/restarts generate data concurrently | Per-key nonce invariant preserved per design strategy |
| K9 | Restore snapshot then write new data | Does not roll back nonce source into a state causing reuse |
| K10 | Rotate profile/key per plan | New data uses new version; old data reads/migrates per policy |
| K11 | Key disabled or revoked | Direct/cache/worker paths behave per established gates |
| K12 | Resubmit old yet valid envelope | Outcome follows replay/rollback policy, not inferred from valid tag |

For K3–K6, distinguish format errors, integrity errors, and authorization errors in internal telemetry while maintaining the external error contract. Do not put raw payloads or key bytes into broadly stored test reports.

### 13.3. Checking Authoritative Permissions

Test with representative identities: a backup-only reader, a service with properly scoped crypto permissions, a workload in the wrong environment, and an application actor lacking read permission on the object. Checking a config file that says "least privilege" does not replace verifying that KMS actually denies the service when called out of scope.

If the system manages keys per tenant or purpose, permission cases must also verify key/context mapping, not just permission to call a general KMS API. An identity permitted to use all keys remains a risk scope that must be documented and justified.

### 13.4. Limits of Randomness and Algorithm Evidence

No nonce collisions in a sample is only a signal of that sample. Primary evidence also includes the nonce generation strategy, state distribution, key usage limits, and recovery method. Similarly, checking that ciphertext looks "unreadable" does not show whether it uses AEAD or verifies tags properly.

Do not build a test suite to prove a homegrown algorithm is secure. Choose standard primitives/protocols, use managed implementations, and test how the application configures/uses them. If certification or specific environmental requirements apply, evidence must match the relevant module/provider and operating mode.

## 14. Assumptions to Eliminate When Writing Requirements

**"A strong algorithm makes the system strong automatically."** Hard-coded keys, repeated nonces, ignored tags, or overly broad decryption permissions can defeat the objective even when the primitive is chosen correctly.

**"It is encrypted, so database users cannot read it."** That depends on the encryption layer and key usage path. Encryption transparent to the query account itself does not stop that account from reading the data.

**"A valid MAC/signature means authorization is unnecessary."** Cryptographic results are meaningful only within the established context and key model; object and operation permissions must still be checked.

**"Rotation fixes all exposed data."** A new key can protect future data, but it cannot recall plaintext or copied ciphertext/keys. Incident scope and corresponding recovery actions must be determined.

**"Hashing or Base64 is anonymization/encryption."** Base64 only changes representation; hashes of predictable data can be brute-forced in bulk. Decisions to reduce identifiability require separate analysis by data and adversary.

**"If KMS is down, temporarily store plaintext so requests aren't lost."** Failure behavior must not violate security goals. Availability requires controlled, bounded solutions, not protection-bypassing fallbacks.

**"Deleting a key erases all data."** All key copies, wrapped keys, caches, backups, and plaintext already outside the encryption boundary must be considered.

## 15. Applied Exercise

A learning platform needs to store grade exports, verify passwords, issue externally verifiable certificates, and protect connections to an email provider. The development team proposes using a single hard-coded secret key for all needs to simplify operations.

Design an alternative set of requirements:

1. Build an asset–adversary–property matrix for the four needs, specifying each appropriate mechanism.
2. Choose protection boundaries for grade exports, including storage, backup, context, and key usage permissions.
3. Specify key lifecycles for data keys and certificate signing keys without assuming both purposes share the same policy.
4. Write failure requirements for KMS unavailability, invalid tags, and invalid certificates.
5. Propose three acceptance cases proving authorization, integrity, and restore capability rather than only an encrypt/decrypt round-trip.
6. Identify residual risks when a legitimate process already authorized to view plaintext is compromised.

The output must link risk objectives, mechanisms, key permissions, and verification evidence. A complete cryptography requirement describes both what is protected, the conditions for protection to hold, and how the system behaves when those conditions no longer hold.
