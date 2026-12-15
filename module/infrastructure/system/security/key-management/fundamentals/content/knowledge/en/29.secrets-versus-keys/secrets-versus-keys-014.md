# When to Move Secrets to KMS

Moving secrets to a Key Management Service (KMS) is an architectural decision to bring the protection and usage of certain secrets under a centrally controlled key management service. This decision fits best when a secret is actually a cryptographic key, when an application needs encryption/signing operations without directly holding key material, or when an organization requires platform-level key lifecycle management, authorization, and auditing.

Not every secret should be stored directly in a KMS. Database passwords, API tokens, OAuth client secrets, and application credentials typically require a Secret Manager or Vault for storage, distribution, and versioning. A KMS can protect the encryption key used to encrypt those secrets at rest, yet the two services solve different problems. User passwords, meanwhile, require password hashing; encrypting passwords and storing them in a KMS does not replace proper authentication design.

Within the cryptographic key management module, the core question is which secrets belong in KMS, which belong in a Secret Manager, when an HSM is needed, and how to combine them. This lesson provides decision criteria, reference architectures, migration workflows, Java examples, operational risks, and checklists to transition while maintaining availability, recoverability, and access control.

## 1. How Do Secrets, Cryptographic Keys, and Credentials Differ?

These terms are often used interchangeably yet carry distinct management requirements.

| Type | Examples | How Used | Typically Appropriate Management Location |
|---|---|---|---|
| Credential | Database password, API token, OAuth client secret | Authenticate a principal or workload to another service | Secret Manager/Vault; may be encrypted at rest using KMS |
| User password | User login password | Verify a user knows a secret | Password hashing database with salt and suitable KDF; never store plaintext or reversible encryption |
| Cryptographic key | AES key, HMAC key, RSA/EC private key | Encrypt, decrypt, sign, verify, MAC, key agreement, or key wrapping | KMS/HSM or purpose-controlled key store |
| DEK | Data Encryption Key | Encrypt data via AEAD or an appropriate scheme | Generated at application/KMS; protected by KEK and stored wrapped if needed |
| KEK | Key Encryption Key | Wrap/unwrap DEKs or other keys | KMS/HSM with strict policy and separate lifecycle |
| Recovery material | HSM backup shares, recovery phrases, bootstrap tokens | Recover access or keys | Dedicated recovery procedure, controlled secret store, and separation of duties |
| Configuration | Hostnames, feature flags, non-sensitive settings | Control application behavior | Config store; KMS unnecessary unless carrying secrets or special integrity requirements |

A secret can be a key, yet not every secret is a key. A KMS typically manages key objects and provides cryptographic operations; a Secret Manager typically manages arbitrary secret values and distributes them to workloads. Choosing the wrong service can add complexity without meaningfully improving protection.

## 2. What Do KMS, Secret Manager, Vault, and HSM Solve?

Products may integrate or bundle certain features, yet their architectural roles should be distinguished.

| Component | Primary Responsibility | Example Functions |
|---|---|---|
| KMS | Manage cryptographic keys and control cryptographic operations | Create/import keys, encrypt/decrypt, sign/verify, wrap/unwrap, rotation, disable, audit |
| Secret Manager | Store, version, and distribute string/byte secrets | Store DB passwords, API tokens, certificate bundles; retrieve secrets via workload identity |
| Vault/secrets platform | Centralized secret management, potentially issuing dynamic credentials and offering encryption services | Dynamic database credentials, lease/renew/revoke, policies, secret rotation, transit encryption |
| HSM | Hardware security boundary to generate/store/use keys and execute operations | Non-exportable private keys, key ceremonies, crypto operations, backup domains |
| IAM/workload identity | Determine who or which workload may request secret/key operations | Roles, policies, service identities, federation, short-lived credentials |

A KMS may use an HSM at its key storage layer depending on service and configuration. An HSM is the hardware foundation; a KMS is the higher-level management and policy service. Not every KMS provides the same level of control, not every KMS key is non-exportable with the same semantics, and not every HSM natively provides secret distribution to applications.

### 2.1. Two Common Combined Patterns

**Secret Manager using KMS for encryption at rest:** Secret Manager stores DB passwords or API tokens by version. KMS protects Secret Manager's internal encryption key. Applications retrieve plaintext secrets via API when permitted by IAM. Applications do not need to call KMS directly for each credential fetch.

**Applications using KMS directly for cryptographic keys:** Applications call KMS to generate data keys, encrypt data, or request signatures via key handles. Secret/key references are governed by policy; raw keys may never leave the security boundary if supported by the service.

Both patterns can coexist in one system. For example, Secret Manager stores database passwords and references a KMS key encrypting secrets at rest, while applications simultaneously call KMS to wrap DEKs for transaction data.

## 3. When Should a Secret or Key Move to KMS?

KMS is worth considering when one or more of the following conditions arise and benefits outweigh integration overhead.

### 3.1. The Secret Is High-Value Cryptographic Key Material

Examples include AES KEKs, HMAC keys authenticating critical messages, artifact-signing private keys, CA signing keys, or private keys authenticating privileged workloads. Exposure of these keys can impact broad datasets or identities. KMS/HSM reduces raw key distribution, restricts operations, and centralizes auditing.

### 3.2. Non-Exportable Keys or Remote Crypto Operations Are Needed

If a private key must never leave a security boundary, applications should hold a key handle and call `Sign`, `Decrypt`, `WrapKey`, or equivalent operations via KMS/HSM. This pattern is especially valuable for code signing, CAs, signing services, and certain HSM-integrated TLS/mTLS workloads.

Non-exportable does not mean a key cannot be abused. An attacker compromising a workload with `Sign` permission can still request signatures over malicious data. Therefore, restrict principals, purposes, message context, rates, and approvals, and audit every operation.

### 3.3. Governed Lifecycle and Rotation Are Needed

When keys need owners, versions, cryptoperiods, active/decrypt-only/disabled states, rotation schedules, and evidenced destruction, KMS standardizes governance. This is particularly important if keys are currently copied manually across servers, files, CI variables, or container images.

### 3.4. Privilege Separation and Separation of Duties Are Needed

One team may be permitted to deploy applications without exporting or deleting keys. Security teams may manage policies without using keys to decrypt business data. KMS supports separating key administration, key usage, audit viewing, and backup/recovery when the service offers sufficient policy granularity.

### 3.5. Centralized Auditing and Investigation Capabilities Are Needed

If you need to answer which principal decrypted/signed, using which key version, from which service, at what time, and with what outcome, KMS audit events offer more consistent evidence than per-application custom logs. Verify that events include actor identity, key ID, operation, timestamp, outcome, and request ID.

### 3.6. Envelope Encryption at Scale Is Needed

When data is large or multi-tenant, you typically do not want one KMS key encrypting every payload byte. KMS manages KEKs; applications or services encrypt data with DEKs; DEKs are wrapped by KEKs. This pattern suits protecting many DEKs, rotating the KEK layer, and isolating data scopes.

### 3.7. Compliance or Contractual Mandates Require It

Certain standards, industries, or contracts mandate key custody controls, separation of duties, auditing, HSMs, or certified cryptographic modules. In those cases, KMS/HSM may be a required design element. Verify the exact module, version, region, operational mode, and certification scope; merely "using KMS" does not prove compliance.

## 4. When Is Moving a Secret to KMS Not Yet Needed?

Not every secret requires a dedicated KMS key or direct KMS API calls.

- Low-risk, narrow-scope secrets already managed securely in a Secret Manager may not need an extra KMS layer called directly by applications.
- Database passwords or API tokens require distribution/versioning; Secret Manager is usually better suited for storing values and delivering them to workloads.
- User passwords must be hashed with a password hashing KDF. Never send user passwords to KMS to encrypt and store reversibly.
- Secrets read frequently with ultra-low latency may suffer if applications call KMS per request; use TTL-bounded caches and policies or Secret Manager depending on the threat model.
- A simple application lacking owners, inventory, IAM, or a recovery plan may not benefit from adding KMS before addressing foundational governance.
- If KMS lacks required algorithms, key types, regions, throughput, or integrations, choose another approved architecture instead of forcing KMS adoption.

Never migrate a secret solely because "KMS is more secure". Identify the specific risk being reduced: raw key exposure, overly broad access, missing audits, manual rotation, key reuse, or non-exportability requirements. If no concrete risk reduction and new controls can be stated, migration may only add cost and failure points.

You can use the following initial decision tree as a classification step, then still evaluate threat model, IAM, availability, and recovery:

```mermaid
flowchart TD
    A[Classify confidential data] --> B{User password?}
    B -->|Yes| C[Password hashing with salt/KDF]
    B -->|No| D{String credential?}
    D -->|Yes| E[Secret Manager or Vault]
    E --> F[KMS may protect secret store at rest]
    D -->|No| G{Cryptographic key?}
    G -->|No| H[Config store or appropriate store]
    G -->|Yes| I{Need non-exportable, crypto ops, audit, or central key lifecycle?}
    I -->|Yes| J[KMS/HSM per capability and policy]
    I -->|No| K[Protected keystore/secret platform may suffice]
```

## 5. Decision Matrix by Secret Type

| Data Type | Typically Appropriate Option | KMS Role |
|---|---|---|
| User login password | Password hashing database with Argon2id/scrypt/PBKDF2 per policy | May hold a pepper in KMS/HSM if design requires and service supports HMAC; apps never extract raw pepper. Never store decryptable passwords in KMS |
| Application database password | Secret Manager/Vault or dynamic credential service | Encrypt secret at rest or protect bootstrap credentials; KMS does not replace DB user provisioning/rotation |
| Partner API key/token | Secret Manager/Vault, per-workload permissions | May protect the secret store's encryption key; KMS does not distribute tokens |
| OAuth client secret | Secret Manager and workload identity | May encrypt at rest; rotation must synchronize with the authorization server |
| AES DEK for data | `GenerateDataKey` or generated at a controlled service; store wrapped DEK | KMS wraps/unwraps or encrypts/decrypts under envelope encryption |
| AES KEK | KMS/HSM | Manage keys, policies, rotation, disabling, and auditing |
| HMAC key | KMS/HSM if custody, auditing, or central operations needed | May compute MACs directly if supported; or manage key inside an appropriate boundary |
| Artifact-signing private key | KMS/HSM with sign operation, non-exportable if required | Remote signing, authorization, and auditing |
| TLS private key | HSM/KMS when TLS stack/load balancer supports it; otherwise secret manager + protected keystore | Protect key custody or execute signing; evaluate latency and TLS integration |
| CA root/intermediate private key | HSM and PKI ceremonies per policy | Protect signing keys, quorum, auditing, and lifecycle |
| SSH deploy key | Secret Manager or SSH CA/certificate-based access; consider HSM for signing CA | KMS may protect SSH CA keys if integration exists |
| Non-sensitive config | Config service/repository as appropriate | Typically no KMS needed |

This matrix is guidance, not an absolute rule. Products can combine KMS and Secret Manager; choices depend on APIs, IAM, key custody, latency, backups, recovery, and compatibility requirements.

## 6. Signs the Current Model Needs to Change

Common signs appearing before deciding to migrate:

- The same private key or symmetric key is copied to multiple hosts, repositories, or pipelines.
- Passwords/credentials are shared over chat, tickets, email, or config files.
- Owners, purposes, key versions, creation times, or rotation schedules are unknown.
- Nobody knows which workloads use a key; deletion/rotation risks unexpected outages.
- Operations staff can read raw keys even though they only need to request signing or decryption.
- Audits cannot tell who used a key or which service invoked operations.
- One key serves multiple tenants, environments, or purposes.
- Backups hold uncontrolled keys, lack restore testing, or have unknown recovery-share holders.
- When personnel leave or a workload is compromised, usage rights cannot be revoked immediately.
- Compliance requires key custody or HSMs that file-based architectures cannot satisfy.

These signs indicate key governance needs improvement. KMS is an option when it addresses the actual root cause; for string credentials, Secret Manager/Vault may be the better step.

## 7. Reference Architecture: Secret Manager Protected by KMS

For database passwords or API tokens, a common pattern has Secret Manager store secrets by version and use a KMS key to encrypt stored data. Workloads authenticate with distinct identities and retrieve permitted secrets.

```mermaid
flowchart TD
    A[Operator or rotation workflow] --> B[Secret Manager: create secret version]
    B --> C[KMS: protect secret store encryption key]
    D[Java workload identity] --> E[Secret Manager API]
    E --> F{IAM policy allows?}
    F -->|No| G[Access denied + audit]
    F -->|Yes| H[Return permitted secret version]
    H --> I[Application uses credential in memory]
    E --> J[Audit secret access]
    C --> K[Audit KMS operation]
```

In this pattern, applications typically do not need permission to decrypt Secret Manager's internal KMS key. Granting that extra permission could let a workload bypass Secret Manager's policy layer and decrypt data directly if it accesses ciphertext. Keep KMS permissions on the proper service principal per provider architecture.

When rotating database passwords, the rotation workflow must update both the database credential and the Secret Manager version consistently. Creating a new secret version in the store without changing the password in the database will prevent applications from logging in.

## 8. Reference Architecture: KMS Managing KEKs for Envelope Encryption

For application data, KMS typically manages the KEK while DEKs encrypt payloads. KMS can return both a plaintext DEK and a wrapped DEK from a `GenerateDataKey` operation; the application uses the plaintext DEK briefly and stores ciphertext alongside the wrapped DEK. On read, the application requests unwrap/decrypt of the DEK under policy.

```mermaid
sequenceDiagram
    participant App as Java application
    participant KMS as Key Management Service
    participant DB as Data store
    App->>KMS: GenerateDataKey(KEK reference, context)
    KMS-->>App: Plaintext DEK + wrapped DEK
    App->>App: Encrypt payload with AEAD and AAD
    App->>DB: Store ciphertext + wrapped DEK + metadata
    App->>DB: Read ciphertext + wrapped DEK
    App->>KMS: Decrypt/Unwrap(wrapped DEK, context)
    KMS-->>App: Plaintext DEK
    App->>App: Verify tag and decrypt payload
```

Applications must perform best-effort clearing of plaintext DEKs in memory after operations, never log DEKs, and never store plaintext DEKs in databases/caches. Nonce, tag, algorithm ID, key ID/version, and AAD schema must be stored alongside ciphertext for accurate decryption. AAD should bind tenant, record ID, or purpose to prevent ciphertexts from being moved across contexts.

When KMS returns a plaintext DEK, KMS does not make the DEK permanently non-exportable. It protects the KEK and wrap/unwrap operations; the plaintext DEK still passes through application memory. If data must never be decrypted inside application processes, an architecture processing data inside an appropriate security boundary is required—something not all KMS platforms support.

## 9. Reference Architecture: Signing with a Private Key in KMS/HSM

For code signing, document signing, or signing critical events, applications can hold a key reference and call KMS/HSM to sign. The private key never needs to be downloaded into application processes if the service supports asymmetric signing.

```mermaid
flowchart LR
    A[Release service] --> B[Verify artifact and approval]
    B --> C[Workload identity]
    C --> D[KMS/HSM Sign API]
    D --> E[Key policy + authorization]
    E --> F[Private key operation inside boundary]
    F --> G[Signature + operation reference]
    G --> H[Artifact repository]
    D --> I[Audit event]
```

`Sign` permissions should be restricted by key ID, algorithm, principal, environment, and artifact type if the service supports context policies. Never grant `GetPrivateKey`/export to a workload that only needs to sign. Verify the corresponding certificate and public key; a valid signature from the wrong identity still poses risk.

## 10. Evaluation Criteria Before Migration

Before migrating, build an evaluation table per secret/key rather than deciding by system name.

| Criterion | Question | Signal to Use KMS |
|---|---|---|
| Sensitivity/impact | If exposed, what can an attacker do? | Can decrypt large datasets, forge identities, sign artifacts, or access critical systems |
| Key purpose | Is this a cryptographic key? | Requires encrypt/decrypt/sign/MAC/wrap or key agreement |
| Exportability | Can the key leave the boundary? | Policy requires non-exportable keys or remote operations |
| Access control | Must administration and usage be separated? | Requires key-level IAM/policies and separation of duties |
| Auditing | Is per-key operation evidence needed? | Requires actor, key version, operation, timestamp, and outcome |
| Rotation | Is current rotation risky or uncontrolled? | Needs versions, state transitions, disabling, and centralized auditing |
| Scale | Do many apps/tenants/regions use it? | Requires consistent policies and key hierarchy |
| Compliance | Are specific KMS/HSM or certifications mandated? | Explicit requirement in standards/contracts |
| Performance | Are latency/throughput met? | Supports remote operations or appropriate envelope/caching |
| Availability | How do KMS outages impact services? | HA, quotas, retries, caches, and recovery are designed |
| Recovery | Who can recover keys and backups? | Proper quorum, backup domains, and restore tests exist |
| Cost/complexity | Do benefits outweigh cost and lock-in? | Owner, budget, runbooks, and integration support exist |

Avoid inventing false-precision numeric scores without data. High/Medium/Low assessments work well when backed by evidence and an owner accountable for risk acceptance.

## 11. Migration Process from File Secrets to a Managed Platform

Migration must govern secret values, permissions, consumers, versions, and cutover. Recommended sequence:

1. **Discover:** locate existing secrets/keys across files, environments, CI variables, keystores, databases, container images, and backups.
2. **Classify:** determine secret type, purpose, owner, sensitivity, consumers, environment, and exposure impact.
3. **Choose service:** select Secret Manager, KMS, HSM, or a combination; document rationale and required capabilities.
4. **Design policy:** define workload identities, least privilege, key purpose, encryption context, versions, rotation, auditing, and recovery.
5. **Provision:** create the new key or secret store; configure IAM and network boundaries before loading secrets.
6. **Migrate securely:** transfer secrets over protected channels without printing to logs/terminals; minimize copies and lifetimes.
7. **Integrate:** update applications to fetch secrets or call key operations by reference, avoiding hardcoded values.
8. **Validate:** verify positive/negative permissions, operations, latency, audits, backup/restore, and failure modes.
9. **Canary rollout:** switch one workload or small group; compare error rates, latency, and key versions.
10. **Complete cutover:** migrate remaining consumers, verify all instances use the new secret/key version.
11. **Revoke old path:** revoke old credentials, remove keys from unauthorized locations, and handle copies.
12. **Close migration:** update inventory, owner, runbooks, evidence, and retirement/destruction states.

Never delete old secrets before confirming consumers have transitioned and an approved rollback exists. Upon key compromise, rolling back to an old key can be unsafe; incident response must prioritize containment over routine availability.

## 12. Handling Active Secrets Without Additional Exposure

The migration process itself can create extra copies of secrets. Avoid:

- Printing secrets to terminals to copy/paste into a KMS console.
- Passing secret values via command-line arguments, shell history, or environment dumps.
- Saving temporary files in shared directories or unencrypted workspaces.
- Sending secrets over chat, email, tickets, or clipboard history.
- Using debug logs to confirm a secret loaded.
- Putting secrets into migration scripts committed to repositories.
- Allowing build pipelines to download full secrets when only references are needed.

Prefer API-to-API transfers or provider-supported secret import channels. If temporary files are unavoidable, restrict permissions, lifetime, location, backups/snapshots, and securely delete per procedure. Deleting a file does not guarantee all copies are gone; if a secret ever touched an untrusted location, consider rotating rather than merely deleting.

## 13. IAM and Policies When Using KMS

Policies must separate key administration permissions from key usage permissions. Permissions commonly separated:

| Permission | Examples | Typical Holder |
|---|---|---|
| Create/manage key | Create keys, configure policies, aliases, tags | Key administrator/security platform |
| Use key | Encrypt/decrypt/sign/wrap/unwrap | Approved workload identity |
| Grant/delegate | Issue temporary grants or delegate to other services | Administrator per workflow |
| Disable/enable | Pause or restore a key | Security/key operations with approval |
| Schedule deletion | Schedule key deletion | Privileged role, with dual control if needed |
| Backup/restore | Create or restore copies | Separate custodian/recovery role |
| Audit/read events | View usage and policy-change events | Auditor/SOC |

Avoid `*` policies across all keys or operations. A workload needing only `Decrypt` should not hold `ScheduleDeletion`; an application needing only `Sign` should not hold `GetPrivateKey`/export. Admins managing keys do not necessarily need permission to use keys to decrypt business data.

If KMS supports encryption context or grant constraints, use context to bind tenant, application, environment, or resource. Context is typically non-secret; it verifies data is used in the right context. Avoid placing PII or secrets in context unnecessarily.

## 14. Rotation: KMS Does Not Automatically Rotate Every Credential

KMS key rotation and password/API token rotation are two different processes.

- **KMS key rotation:** swaps internal key material or versions per service mechanics. Understand which version decrypts legacy ciphertexts and whether key IDs change.
- **Secret rotation:** changes the actual password/token at the target system, creates a new secret version, and updates consumers.
- **Key rewrapping:** uses a new KEK to re-wrap DEKs; payload ciphertexts can remain unchanged if DEKs remain safe.
- **Data re-encryption:** creates a new DEK and re-encrypts payloads; needed upon DEK compromise or algorithm/mode/format changes.
- **Asymmetric key rotation:** creates a new key pair, issues a new certificate or public key, updates verifiers, and handles old keys per dependencies.

If KMS provides automatic rotation, it does not automatically change database passwords, API tokens, or certificates used by other systems. Verify service semantics and update secrets/consumers separately.

## 15. Availability, Latency, and Quotas

KMS is an out-of-process dependency. Calling KMS on every request means latency, quotas, or outages directly affect the service. Decide which operations must be online, which can be cached or batched, and which data can continue serving if KMS is temporarily unavailable.

Operational controls:

- Select regions/endpoints, HA, and failover aligned with data requirements.
- Use reasonably short timeouts and bounded retries with backoff and jitter.
- Implement circuit breakers and queues/backpressure for deferrable operations.
- Monitor request quotas, throttling, latency percentiles, and error codes.
- Consider caching plaintext secrets or DEKs in memory with explicit TTL, scope, and threat model; caching reduces dependency yet extends how long secrets reside in process memory.
- Never cache key admin credentials or raw private keys if policy mandates non-exportability.
- Design startup/readiness and degraded modes based on how critical KMS is.
- Test outages, region failovers, network partitions, and token expirations.

Never retry `GenerateKey`, `CreateKey`, or `ScheduleDeletion` indefinitely upon timeouts; the initial request may have succeeded. Use idempotency tokens/request IDs if supported by the service and verify status before retrying.

## 16. Cost and Vendor Lock-In

KMS may bill by key, operation, request volume, HSM capacity, or region. Costs grow with key versions, decrypt/sign throughput, cross-region replication, and audit volume. Measure real load and forecast rotation/recovery workloads.

Vendor lock-in can arise from:

- Key material generated inside HSMs and non-exportable.
- Provider-specific APIs, policies, encryption context, grants, and key states.
- Ciphertexts/wrapped DEKs tied to specific key IDs or wrapping formats.
- Audit schemas and automation coupled to one platform.
- Region, residency, recovery, and backup domains.

Exporting keys is not always the right way to avoid lock-in; exporting can defeat the protection goal. Design portability at the application layer: algorithm IDs, ciphertext formats, metadata versions, abstraction APIs, and migration plans. Accept that some keys cannot be moved; switching platforms may require controlled decrypt/rewrap/re-encrypt workflows.

## 17. Backup and Recovery Before Migrating

Before placing critical keys into KMS, determine how recovery works if a key is disabled, accidentally deleted, a region fails, or an account is locked.

- What backup/replication mechanisms exist and who controls them?
- Can a KMS key be recovered after scheduled deletion; how long is the grace period?
- Does imported key material have separate backups?
- What security domains, quorums, or backup appliances does the HSM cluster use?
- What synchronization and failover semantics do multi-region keys have?
- Can wrapped DEKs and legacy ciphertexts still be decrypted after rotation?
- Who can restore and who approves?
- What did the most recent recovery test prove?

Key backup is not simply copying files. Some KMS platforms prohibit exporting key material; recovery relies on replication, provider-managed durability, or HSM backup procedures. Never migrate production keys before understanding recovery capabilities and provider responsibility boundaries.

## 18. Java Integration: Fetching Credentials from Secret Manager

For database passwords or API tokens, Java applications typically call a Secret Manager client using workload identity. The API below is an illustrative abstraction, not a specific cloud provider SDK.

```java
public interface SecretStore {
    SecretVersion read(String secretRef, String version)
        throws SecretAccessException;
}

public record SecretVersion(
    String versionId,
    char[] value,
    java.time.Instant createdAt
) implements AutoCloseable {
    public SecretVersion {
        if (value == null) {
            throw new IllegalArgumentException("Secret value is required");
        }
    }

    @Override
    public void close() {
        java.util.Arrays.fill(value, '\0');
    }
}

public final class DatabaseCredentialLoader {
    private final SecretStore secretStore;

    public DatabaseCredentialLoader(SecretStore secretStore) {
        this.secretStore = secretStore;
    }

    public SecretVersion load() throws SecretAccessException {
        return secretStore.read(
            "prod/orders/database-password", "current"
        );
    }
}
```

This is a conceptual contract. In production, `SecretStore` must use workload identity, TLS, timeouts, bounded retries, auditing, and secret version validation. `SecretVersion.close()` zeroes the array owned by the object; callers must transfer ownership of the array to the object and not reuse it after closing. Records do not automatically clone input arrays or shield accessors, so production implementations should use an encapsulated class, control copies, and return only temporary copies for callers to clear after use. If an SDK returns `String`, its contents cannot be reliably cleared; minimize copies and lifetime.

Applications do not need internal KMS decrypt permissions if Secret Manager already performs decryption and returns secrets under IAM policy. Grant additional KMS rights only when the architecture explicitly demands it and security review approves.

## 19. Java Integration: Envelope Encryption with KMS

The following example describes abstract interfaces for KMS data key generation and unwrapping. Concrete APIs vary across providers; do not use this snippet as a directly compilable SDK.

```java
public interface DataKeyService {
    DataKey generate(String kekId, Map<String, String> context)
        throws KeyServiceException;

    byte[] decrypt(byte[] wrappedDek, Map<String, String> context)
        throws KeyServiceException;
}

public record DataKey(byte[] plaintext, byte[] wrapped) implements AutoCloseable {
    @Override
    public void close() {
        java.util.Arrays.fill(plaintext, (byte) 0);
    }
}

public record EncryptedRecord(
    String algorithm,
    String kekId,
    String keyVersion,
    byte[] nonce,
    byte[] ciphertextAndTag,
    byte[] wrappedDek,
    Map<String, String> context
) {}
```

In real usage, `DataKeyService.generate` returns a plaintext DEK in memory and a wrapped DEK for storage. The application encrypts the payload using AEAD, closes `DataKey` in `try-with-resources` for best-effort plaintext DEK clearing, and stores ciphertext, nonce, tag, wrapped DEK, key reference, and metadata. On read, the application sends the wrapped DEK with context to KMS, receives the plaintext DEK, and decrypts after verifying the tag.

Never log `DataKey.plaintext`, `wrappedDek`, or payloads. `context` must be canonicalized and validated; if context mismatches, KMS or the application layer must reject unwrapping. In production code, records containing `byte[]` need access and copy controls; records do not automatically zero arrays upon garbage collection.

## 20. Java Integration: Signing via KMS Instead of Loading Private Keys

For signing keys managed in KMS/HSM, applications only need a key reference and a signing API. Example interface:

```java
public interface SigningService {
    SignatureResult sign(
        String keyId,
        String algorithm,
        byte[] messageDigest,
        String requestId
    ) throws KeyServiceException;
}

public record SignatureResult(
    byte[] signature,
    String keyVersion,
    String operationId
) {}
```

API names and whether the service expects raw messages or digests depend on the scheme/provider. Never pre-hash data before calling KMS if the API expects raw messages; likewise, never send a digest if the service will hash it again. Match exact signature algorithms, pre-hash behavior, PSS parameters, encodings, and certificate profiles.

Applications must enforce business authorization before signing, attach request IDs, verify key ID/version, and retain operation IDs. Never grant private key export rights to a workload that only needs `Sign`. Output signatures should be verified against the right public key/certificate trust chain during release qualification.

## 21. Migration by Category: Three Examples

### 21.1. Database Passwords

Current state: password sits in `application-prod.yml` and is copied into container images. Migration path: place the password in Secret Manager, grant read access to the service's workload identity, mount or fetch via API at startup, support secret versions, and design rotation to update both database and consumers. KMS can protect the secret at rest inside Secret Manager. There is no need to turn a database password into a KMS key.

### 21.2. Artifact-Signing Private Keys

Current state: a PKCS12 file and password sit in CI variables; multiple runners can download the file. Migration path: create a signing key in KMS/HSM, issue the corresponding certificate, restrict `Sign` to the release workload identity, require release approvals, and audit operations. CI sends only digests/messages per the scheme-accurate API; private keys are never exported.

### 21.3. AES Keys Encrypting Tenant Data

Current state: an AES key sits in environment variables across many instances. Migration path: KMS manages KEKs per tenant or domain; applications use DEKs to AEAD-encrypt payloads; wrapped DEKs and metadata are stored alongside ciphertexts. Designs must determine tenant isolation, context binding, DEK caching, quotas, and rewrapping during KEK rotation.

## 22. Questions to Answer Before Choosing KMS

- Does KMS manage raw keys or only protect Secret Manager's encryption keys?
- Does the workload need plaintext secrets, key handles, or remote cryptographic operations?
- Is true non-exportability required, or only encryption at rest?
- Who holds `Create`, `Use`, `Decrypt`, `Sign`, `Disable`, `Delete`, `Backup`, and `Restore` permissions?
- Are keys separated by environment, tenant, region, and purpose?
- Does KMS support the exact algorithms, parameters, key sizes, throughput, and APIs?
- How do consumers load and reload secret versions?
- Does rotation replace key material, secret values, certificates, or only rewrap DEKs?
- How does a KMS outage impact in-flight requests and startups?
- How are backups, recovery, deletion windows, and account recovery designed?
- Do audit events include actor, key ID/version, operation, outcome, and request ID?
- Can we migrate or re-encrypt if switching providers?
- Have operation, key, HSM, replication, and logging costs been forecasted?
- Who is the operational owner, on-call responder, and exception approver?

## 23. Common Mistakes When Moving Secrets to KMS

- **Treating KMS as a Secret Manager:** trying to store every credential string as a key object, losing proper versioning/distribution.
- **Moving user passwords into KMS for encryption:** wrong replacement for password hashing.
- **Granting broad decrypt permissions:** workloads can decrypt any ciphertext under a key instead of only permitted secrets.
- **Granting key admin rights to applications:** workloads can disable, rotate, or delete keys.
- **Assuming non-exportable means unabusable:** attackers can still invoke operations if they compromise an identity.
- **Calling KMS on every request without caching/HA:** increases latency, quota pressure, and network dependency.
- **Caching secrets indefinitely:** defeats revocation/rotation and extends exposure windows.
- **Confusing automatic key rotation with secret rotation:** database passwords or API tokens at target systems do not change automatically.
- **Omitting encryption context:** wrapped DEKs could be misused across tenants/resources if the application layer fails to bind context.
- **Skipping restore testing:** new keys get created while backup/recovery paths do not work.
- **Lacking a migration inventory:** unknown which consumers still rely on old keys.
- **Deleting old keys too early:** historical data cannot be decrypted or signatures cannot be verified.
- **Not forecasting quotas/costs:** workloads hit throttling or unexpected expenses.
- **Ignoring vendor lock-in:** ciphertexts/backups depend on non-portable keys.
- **Assuming using KMS equals automatic compliance:** overlooking module validation, policies, evidence, and operational modes.

## 24. Decision and Implementation Checklist

- [ ] Classify data as user password, credential, cryptographic key, DEK, KEK, recovery material, or config.
- [ ] Identify threat model, impact, owner, consumers, and environment.
- [ ] Select the right roles: KMS, Secret Manager/Vault, HSM, or a combination.
- [ ] Hash user passwords with a password hashing function; never store reversible secrets.
- [ ] Version and distribute string credentials via an appropriate Secret Manager.
- [ ] Define purpose, algorithm, key size, owner, and cryptoperiod for cryptographic keys.
- [ ] Mandate non-exportable/remote operations when justified by specific rationale.
- [ ] Use IAM to separate key administration, key usage, auditing, and recovery.
- [ ] Apply least-privilege workload identities; avoid broad static credentials where possible.
- [ ] Bind encryption context to tenant/resource/purpose when needed.
- [ ] Specify DEK, KEK, nonce, AAD, wrapped key, and format version for envelope encryption.
- [ ] Distinguish rotation semantics across keys, secrets, certificates, rewrapping, and re-encryption.
- [ ] Test latency, quotas, availability, cache TTLs, and outage behavior.
- [ ] Define backups, restore, deletion windows, quorum, and recovery owners.
- [ ] Keep secrets out of logs, shell history, tickets, or unprotected temporary files during migration transfers.
- [ ] Plan canary rollouts, rollbacks, and revocation of old credentials.
- [ ] Ensure audits include actor, key ID/version, operation, provider, outcome, and request ID.
- [ ] Assess cost, regions, compliance, vendor lock-in, and exit plans.
- [ ] Confirm inventory shows all consumers migrated before retiring/destroying old secrets/keys.
- [ ] Ensure runbooks and on-call operational owners are ready.

## 25. Self-Check Questions

1. How do secrets differ from cryptographic keys? Why shouldn't every secret be stored directly in KMS?
2. How do the responsibilities of KMS and Secret Manager differ?
3. How does an HSM differ from KMS in key custody architecture?
4. When are non-exportable keys needed and when are remote cryptographic operations useful?
5. Why doesn't non-exportability stop an attacker from abusing `Sign` permissions?
6. Why must user passwords be hashed rather than encrypted with KMS?
7. Which component should provision and rotate database passwords?
8. How can KMS protect Secret Manager at rest without workloads holding decrypt permissions?
9. What roles do DEKs and KEKs play in envelope encryption?
10. When rotating a KEK, why might only rewrapping DEKs suffice?
11. When must payloads be re-encrypted with a new DEK?
12. Which permissions must be separated among key administrators, workloads, and auditors?
13. How does encryption context help bind ciphertexts to tenants/resources?
14. Why can calling KMS on every request create latency and quota issues?
15. Caching secrets/DEKs reduces outages, yet increases what risk?
16. How does automatic KMS key rotation differ from database password/API token rotation?
17. Which consumers and dependencies must be inventoried prior to migration?
18. Why is backup/restore testing required before placing critical keys into KMS?
19. How can vendor lock-in manifest in key material, ciphertexts, and policies?
20. Which conditions must be satisfied before retiring or destroying old secrets/keys?

Moving secrets to KMS is an architectural decision driven by the type of secret and the risks to mitigate. KMS is suited for managing cryptographic keys and executing controlled operations; Secret Manager/Vault is suited for storing and distributing string credentials; HSMs provide a hardware security boundary when required. With accurate classification, complete IAM/lifecycle/recovery design, and consumer-by-consumer migration, organizations can reduce raw key distribution and strengthen auditing and rotation while preserving availability and data recoverability.
