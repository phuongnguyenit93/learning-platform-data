# Encryption Assurance: Evidence-Based Assessment of Encryption and Key Management Effectiveness

## 1. Why Is "Encryption Enabled" Not Enough to Conclude Security?

A company provides a SaaS invoicing application that stores customer data in a database, PDF files in object storage, and backups. The cloud console displays **Encryption: Enabled**. The product team therefore claims: "All customer data is protected by encryption."

However, several questions remain unanswered:

- The database has disk encryption, but does the **export worker** return files to the wrong tenant?
- The API uses HTTPS with clients, but does the **CDN or load balancer** terminate TLS before forwarding data over another connection segment?
- The encryption key resides in KMS, but which service accounts have **Decrypt** permission, and is it overly broad?
- Backup files are encrypted successfully, but when a restore is needed, the key has been disabled; can the system still recover?
- A data field is encrypted, but the **IV/nonce is reused**, leading to loss of confidentiality or integrity depending on the algorithm?
- Do application logs record plaintext content after decryption?

This is the domain of **encryption assurance**: a methodical, evidence-based assessment demonstrating that **cryptographic mechanisms, key management, protection boundaries, and actual operations** meet stated security objectives within the assessment scope and period.

In the **Encryption and Keys** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal does not stop at algorithm theory. Learners need to translate **risk scenario → security requirement → cryptographic control → verification → evidence → finding/remediation → residual risk** to build a continuous assurance program across development and operations.

> **Encryption enabled** is a configuration state. **Encryption effective for a stated threat and data flow** is a conclusion that must be proven. Encryption may function properly yet fail to stop an application authorized to decrypt from returning data to the wrong party.

## 2. Which Claims Does Encryption Assurance Verify?

A testable security claim must state **the data, the attacker or failure scenario, the boundaries, the desired state, and the limitations**.

**Weak claim:**

> "The system uses AES-256 and TLS, so data is secure."

**Testable claim:**

> "Within the in-scope production environments, all objects containing Confidential invoices are encrypted at rest using the approved storage configuration; non-authorized identities are not permitted to read objects or use decryption keys; connections from clients to registered endpoints verify TLS; permissions and control effectiveness have been tested against the listed assets and versions."

A program should separate claim categories:

| Claim Category | Verification Question | Example |
| --- | --- | --- |
| **Confidentiality** | Is data exposed to a described attacker? | Someone with a volume copy but without the key cannot read contents through intended mechanisms. |
| **Integrity/authenticity of encrypted data** | Is unauthorized modification of ciphertext or metadata detected? | Altering ciphertext or tag causes AEAD decryption to fail without returning plaintext. |
| **Cryptographic design** | Are algorithms, modes, parameters, and protocols appropriate for the use case? | AEAD with nonce management, current TLS per baseline. |
| **Key security** | Are keys generated, authorized, used, rotated, revoked, and destroyed securely? | Only authorized workloads may call KMS Decrypt within scope. |
| **End-to-end flow** | Does data traverse any unprotected segments or copies? | Client → gateway → service → queue → backup have separate inventories and controls. |
| **Availability/recovery** | When a key fails, is lost, or needs rotation, can data still be recovered per objectives? | Restore drill succeeds within RTO/RPO with appropriate KMS permissions. |
| **Operational assurance** | Are controls operating in production during the assessment period? | Config readback, KMS audit, negative tests, deployment and rotation records. |

### Claims Must Have Scope

A report stating "all buckets are encrypted" may only have checked buckets **within a single cloud account inventory**. It does not prove that files sent via an email vendor, local developer copies, or objects in another account are protected. **Do not extend conclusions beyond the scope of the evidence**.

## 3. What Properties Does Cryptography Provide and Not Provide?

### Encryption, Hashing, MAC, and Digital Signatures

| Mechanism | Primary Objective | Key Point for Assurance |
| --- | --- | --- |
| **Encryption** | Protects content confidentiality under assumptions about keys, algorithms, and systems. | Does not automatically verify that the application caller is authorized to obtain plaintext. |
| **Authenticated encryption / AEAD** | Protects confidentiality and detects modification of ciphertext or authenticated associated data. | Must manage nonce, tag, and AAD properly; never ignore authentication errors. |
| **Cryptographic hash** | Produces a digest for content, supporting change detection in appropriate designs. | Hashing **is not encryption** and has no decryption mechanism; a plain hash does not prove a trusted source. |
| **HMAC/MAC** | Authenticates messages and integrity using a shared secret key. | Any party holding the key can generate a MAC; requires key management and usage domain separation. |
| **Digital signature** | Verifies signatures using a public key, supporting source verification and integrity in a trust model. | Requires public key/certificate validation and key management processes; signatures do not keep content confidential. |
| **Dedicated KDF/password hashing** | Derives keys or stores password verifiers by design. | Do not store passwords using a simple fast hash function; use dedicated mechanisms and approved parameters. |

### Confidentiality Differs from Access Control

A database encrypts the entire disk. While the application is running, it can read data because the storage layer decrypts for the valid workload. If the API lacks object-level authorization, a tenant A user can receive tenant B's data. **Disk encryption may still be working properly under a lost-disk threat model**, yet it does not prevent application logic flaws.

### Encryption Does Not Solve Availability by Itself

Losing a key or losing KMS connectivity can render data undecryptable, causing an outage. Encryption does not replace backups, DR, authorization, data validation, deletion protection, and recovery capabilities.

**What must be determined first:** specifically who you are defending against — someone stealing a backup, staff with storage read access, a network-in-the-middle attacker, an operator at the destination, malware inside a process, or a legitimately logged-in user reading the wrong tenant?

## 4. Three Data States and Protection Boundaries

| State | Where Data Resides | Common Controls | What Is Not Automatically Guaranteed |
| --- | --- | --- | --- |
| **At rest** | Database files, object storage, snapshots, disks, backups, archives. | Storage/database encryption, envelope encryption, KMS/HSM, key access policies. | Does not stop someone already granted decryption by the app or read access by IAM. |
| **In transit** | Between clients, gateways, services, brokers, databases, and vendors. | TLS, mTLS where appropriate, certificate validation, endpoint authentication. | Does not protect plaintext after decryption at the endpoint/terminator. |
| **In use** | Process memory, CPU, cache, ETL workers, analytics jobs, and business logic. | Authorization, process isolation, secure coding, privilege limits; specialized technologies when required. | Encryption at rest and TLS do not keep data encrypted while the application must process it. |

### Describe by Boundaries, Not Just Product Names

A user request to Invoice SaaS may traverse:

**Browser → CDN/TLS terminator → API gateway → application → DB → broker → worker → object storage → download client.**

Each hop can have **different protocols, identities, privilege levels, and trust conditions**. A valid certificate at the CDN does not prove the CDN→backend segment uses TLS; database at-rest encryption does not prove exported files are protected; broker encryption does not prove messages do not contain exposed secrets for consumers.

### Choose Granularity Based on Risk

A system diagram does not need to depict every byte, but there must be a **data flow register** for sensitive assets and critical copies so each boundary can be mapped against objectives and evidence.

## 5. Threat Modeling Before Choosing Encryption Controls

| Threat Scenario | Attacker / Condition | How Encryption Helps | Other Controls Still Needed |
| --- | --- | --- | --- |
| Lost disk/snapshot | Attacker has a copy of the media without the appropriate key. | At-rest encryption can reduce the ability to read data. | Separate key management, snapshot controls, logging. |
| Network eavesdropping | Attacker observes/modifies packets between two parties. | Properly verified TLS can protect content and channel. | Endpoint verification, avoiding downgrade/cleartext fallback. |
| User A reads invoice B | Legitimate user exploits missing authorization. | DB encryption does not automatically stop the API from returning wrong-tenant plaintext. | Object-level authz, tenant scoping, tests. |
| Overbroad KMS principal | Compromised workload has Decrypt permission for many assets. | Keys in KMS can still be abused through the API. | Least privilege, encryption context, monitoring, isolation. |
| Ciphertext tampering in storage | Attacker modifies content prior to decryption. | AEAD can detect tampering when implemented properly. | Fail-closed handling, rollback/version checks if needed. |
| Nonce reuse | Same key and nonce used for multiple messages in a mode that forbids it. | Encryption is severely weakened. | Nonce uniqueness, limits, tests, rekey strategy. |
| Backup loses key access | KMS/key configuration is no longer accessible during restore. | Encryption can make data unrecoverable. | Key backup/recovery policy, DR tests, access continuity. |
| Debug log contains plaintext | Application logs data after decryption. | Storage encryption does not help with plaintext logs. | Data minimization, redaction, log IAM, retention. |
| Vendor receives plaintext | Vendor is permitted to receive a dataset but misuses it. | TLS only protects in transit, not the recipient's handling. | Contracts, purpose/recipient review, vendor assurance. |

### Threat Modeling Is the Basis for Strength and Scope

Encryption carries CPU, operational, key management, logging, and recovery costs. One cannot deduce that **"encrypting every field"** is always the best option. Organizations must choose controls protecting **the right assets, states, boundaries, and attackers**, while managing risks that cryptography alone cannot solve.

## 6. Turning Security Objectives into Testable Encryption Requirements

An effective encryption standard should describe **when to encrypt, what to use, who may decrypt, and how to verify**.

| Requirement ID | Illustrative Requirement | Observable Outcome |
| --- | --- | --- |
| **ENC-REST-01** | Confidential data in in-scope object storage must have at-rest encryption per the approved baseline. | Config/effective policy and tests for buckets/objects in inventory. |
| **ENC-TRAN-02** | Sensitive connections between in-scope endpoints must use TLS sessions with appropriate peer verification policies. | Handshake tests, TLS config, logs, and negative cases. |
| **ENC-ALG-03** | Applications encrypt content using approved algorithms/modes/parameters, with integrity checks where required. | Code/config review and tamper tests. |
| **ENC-NONCE-04** | AEAD requires a unique nonce per mode constraints for each encryption under the same key. | Design, duplicate tests, volume/rotation limits, and telemetry. |
| **ENC-KEY-05** | Keys are generated, stored, used, rotated, and destroyed according to a lifecycle with an assigned owner. | Key registry, KMS policy, usage audit, and runbooks. |
| **ENC-IAM-06** | Decrypt/Unwrap permissions are granted only to approved identities and contexts. | Effective policy and negative permission tests. |
| **ENC-ROT-07** | Rotation/compromise response plans exist without losing access to valid data. | Rewrap/re-encrypt design, key version tests, restore drills. |
| **ENC-BKP-08** | Encrypted backups remain restorable per approved recovery objectives. | Restore tests, KMS permissions, and data reconciliation. |
| **ENC-LOG-09** | Plaintext, keys, and secret tokens are not unnecessarily recorded in logs/traces. | Canary tests, redaction review, log permissions/retention. |
| **ENC-OBS-10** | Key, cert, decrypt errors, and permission anomalies are monitored. | Alert tests and audit events linked to incidents/findings. |

The ENC-* IDs are internal examples only. **Do not turn an illustrative table into a legal standard**; specific algorithm versions, key lengths, TLS versions, and FIPS/standard requirements must be determined by the actual applicable baseline and obligations.

## 7. Choosing Algorithms and Modes: Security Lies in Usage

### Symmetric vs. Asymmetric Cryptography

**Symmetric encryption** uses a secret key for both encryption and decryption, suited for large data volumes. For example, AES is a block cipher typically deployed in a mode with specific properties.

**Asymmetric cryptography** uses a public/private key pair, often supporting key exchange/wrapping or other purposes. You should not directly encrypt large volumes of data using a raw RSA operation, nor invent custom protocols combining RSA/AES. Use vetted libraries/protocols and key management services.

### Why Is AEAD Important?

With **Authenticated Encryption with Associated Data (AEAD)**, a single cryptographic operation can provide confidentiality and verify the integrity of the ciphertext along with authenticated associated data. Modes like **AES-GCM** are widely used when properly configured.

An example ciphertext record has these components:

| Component | Purpose | How to Manage |
| --- | --- | --- |
| **Algorithm/version** | Specifies how decryption is standardized. | Versioning and allowlisting; do not accept arbitrary algorithms from untrusted input. |
| **Key reference / key ID** | Identifies the appropriate key/version. | Trusted registry, KMS policy; avoid arbitrarily switching key sources. |
| **Nonce/IV** | Input parameter for the mode; has specific uniqueness requirements. | Generate and store properly; do not reuse in violation of mode rules. |
| **Ciphertext** | Content transformed by the algorithm. | Can be stored with metadata, but access must be restricted. |
| **Authentication tag** | Supports verifying ciphertext/AAD has not been altered. | Verify during decryption; never ignore tag errors. |
| **AAD** | Relevant metadata requiring authentication without necessarily being hidden. | Bind record/tenant/version via canonical representation from trusted sources. |

### Do Not Misuse Unauthenticated Encryption

Some modes provide confidentiality without integrity detection in the required sense. If an application needs protection against ciphertext or metadata tampering, select **authenticated encryption or a vetted encrypt-then-MAC design** according to requirements and trusted libraries. Do not assemble ad-hoc primitives or assume CBC with padding suffices for all requirements.

## 8. Nonce/IV, AAD, and Anti-Substitution of Ciphertext

### Nonce Uniqueness Is Not an Arbitrary Detail

With AES-GCM, **reusing the same nonce with the same key** for different content can severely compromise confidentiality and authenticity. A secure design must guarantee uniqueness within the mode's limits, such as using a managed nonce generator or random values aligned with **an encryption volume budget and collision probability**.

For GCM, a 96-bit nonce is a common standard choice; using a 96-bit random nonce does not mean **you can encrypt infinitely** under the same key. Organizations must establish traffic/cryptoperiod limits and a rekey strategy per algorithm guidance and system implementation.

### AAD Binds Context, But Is Not Authorization

An invoice record encrypted with AAD:

~~~text
tenant_id = "tenant-a"
record_type = "invoice"
record_id = "invoice-008"
schema_version = "v2"
~~~

When decrypting, the application reconstructs AAD from **verified context** and canonically defined metadata. If an attacker moves ciphertext to another record without the matching AAD, tag verification fails.

However, **AAD does not decide whether tenant A is allowed to read that invoice**. If an API decrypts using the right AAD and then returns it to user B due to missing authorization, cryptography did its job properly yet the system still leaked data.

### Error Handling Must Fail Closed

If the tag is invalid, the key is wrong, the nonce is wrong, or the AAD differs, decryption must **return no plaintext**, never fall back to a weak mode, never bypass integrity checks, and never write keys/secrets to logs. Error responses should be safe while providing signals for operations teams to investigate within scope.

## 9. Key Management Is a Control Independent of the Algorithm

**A key is a security asset**; the security of AES or TLS depends heavily on who can obtain or use the key, for how long, and under what context.

### Key Lifecycle

~~~mermaid
flowchart TD
    A["Risk, algorithm, and key-use requirements"] --> B["Generate from appropriate random source"]
    B --> C["Register: owner, purpose, key scope, and version"]
    C --> D["Protect: KMS/HSM, access policies, backup"]
    D --> E["Use: Encrypt/Decrypt/Wrap/Unwrap with proper permissions"]
    E --> F["Monitor: usage, anomalies, failures"]
    F --> G{"Rotate / revoke / retire?"}
    G -- "Rotate" --> H["Create new key version, rewrap/re-encrypt per plan"]
    H --> E
    G -- "Revoke" --> I["Restrict permissions + incident / recovery decision"]
    G -- "Retire" --> J["Retain old decrypt under control or destroy per retention"]
    I --> J
    J --> K["Destroy when authorized, log evidence + impact"]
~~~

### Attributes That Should Be in a Key Inventory

| Attribute | Purpose |
| --- | --- |
| **key_id / version** | Stable identifier and version history. |
| **owner / custodian** | Who holds business and operational accountability. |
| **algorithm / parameters** | Key type and intended use; not just length. |
| **data scope / classification** | Data types or tenants/services the key protects. |
| **state / cryptoperiod** | Active, retiring, disabled, scheduled destruction; usage limits. |
| **generate/import origin** | Where and through what process the key was generated/managed. |
| **allowed operations** | Encrypt, Decrypt, GenerateDataKey, WrapKey, or Verify as needed. |
| **principals / trust conditions** | Identities allowed to use the key, by resource, environment, context, and policy. |
| **backup/recovery dependencies** | Which old data requires which key for restore or decrypt. |
| **rotation/incident runbook** | Controlled procedures for changes, response, and rollback. |
| **audit/evidence reference** | Policies, tests, key events, and review outcomes. |

### Do Not Store Raw Keys in Repositories

Hardcoding keys into source code, images, shared config files, or CI output creates leakage exposure and makes revocation very difficult. Depending on design, applications should use **KMS/HSM/secret management and workload identity**. Using a managed service **does not automatically ensure permissions are properly restricted**; IAM and how the application invokes APIs must be reviewed.

## 10. KMS, HSM, and Envelope Encryption

### Core Concepts

A **Key Management Service (KMS)** supports key management, permission policies, cryptographic operations, and auditing depending on the provider. A **Hardware Security Module (HSM)** is a device/module providing protections for keys and cryptographic operations; the level of protection depends on configuration, standards, and system scope.

**Envelope encryption** typically distinguishes:

- **Data Encryption Key (DEK):** the key used to encrypt data content.
- **Key Encryption Key (KEK):** the key used to wrap/protect DEKs; may be managed via KMS/HSM.
- **Encrypted DEK (wrapped DEK):** the protected version of a DEK, which may be stored alongside encrypted data by design.

A typical structure:

~~~mermaid
sequenceDiagram
    participant App as Invoice Service
    participant KMS as Trusted KMS
    participant Store as Object Storage
    App->>KMS: Request data key / wrapping operation per policy
    KMS-->>App: Plaintext DEK over protected channel + wrapped DEK
    App->>App: AES-GCM encrypt with fresh nonce + AAD
    App->>Store: Ciphertext + nonce + tag + wrapped DEK + key ref
    Note over App: Plaintext DEK in memory needs limited lifetime/scope
    App->>Store: Read encrypted object and metadata
    Store-->>App: Ciphertext + wrapped DEK + metadata
    App->>KMS: Unwrap/Decrypt DEK with valid principal and context
    KMS-->>App: DEK if policy allows
    App->>App: Verify tag/AAD, return plaintext only after authz
~~~

This is a **conceptual** diagram, not a mandatory API of a specific cloud. Some platforms perform envelope encryption **at the storage layer**, and the application never directly sees the DEK. This model differs from **application-layer encryption**, so threat models and evidence must match the actual implementation.

### Why Not Use One Long-Lived Key for Every Record?

An indefinite key for all data creates a large **blast radius** if compromised and makes rotation difficult. Envelope encryption helps narrow the DEK's scope and separate privileges, though specific designs must still evaluate encryption counts, nonce management, speed, KMS limits, cost, backups, and recovery.

### A KMS Key Does Not Mean Plaintext Never Appears

If the application receives a plaintext DEK from KMS to encrypt at the application layer, the key can exist in RAM. KMS mitigates certain key management risks; it **does not eliminate process compromise, memory disclosure, or an application holding overly broad Decrypt permissions**.

## 11. Key Access Policies and Separation of Duties

A system should not allow every admin by default to read data by calling KMS Decrypt. **Least privilege** must be designed by business role and environment.

| Principal | Permissions Potentially Needed | Permissions to Consider Restricting |
| --- | --- | --- |
| **Invoice API runtime** | Encrypt/Decrypt keys/data contexts needed to serve the API. | Should not use backup keys or other tenants' keys unless needed. |
| **Export Worker** | Decrypt data within verified job/tenant scope. | Should not be able to modify key policies or decrypt arbitrary sources. |
| **Backup service** | Encrypt/wrap and perform appropriate backup operations. | Should not have default permission to read business plaintext. |
| **Recovery operator** | Permission to trigger recovery per runbook and approval. | Restrict Decrypt in normal environments; audit privilege elevation. |
| **KMS/key administrator** | Modify configuration/lifecycle per authority. | Avoid simultaneous access to view application data if unnecessary. |
| **Security assessor** | View policies/configs/evidence, run authorized tests. | Does not need permission to decrypt real data merely to inspect evidence. |

### Separation of Duties (SoD)

An applicable principle is that someone authorized to **modify key policies** does not by default have permission to **read all customer data**. However, SoD must evaluate inherited permissions, break-glass accounts, cloud owners, and identity federation; nice role names on paper do not prove effective permissions are right.

### Encryption Context Is Useful When Used Properly

Some KMS services support **encryption context/AAD** to bind operations to a service, dataset, or tenant within policies. This can reduce misuse, but you must verify **who determines the context**. If an attacker controls the context in a request while the principal has broad key access, the policy may not restrict as expected.

### Negative Tests

- Service A cannot use Service B's key.
- Tenant A workload cannot use Tenant B's key or context under the chosen key separation model.
- Developer accounts cannot self-grant production Decrypt permissions.
- KMS administration and data access are not combined outside authority.
- Exceptions/break-glass access have time limits, approvals, audits, and post-reviews.

**Caution:** a shared KMS key serving multiple tenants is not necessarily a flaw if the architecture has proper authorization and controls; the issue is the **actual risk scenario and boundary**, not a blanket rule that every tenant must have a separate key.

## 12. Encryption in Transit: Verifying the Entire Connection Path

TLS helps protect channel confidentiality and integrity when implemented properly. However, modern systems often involve **multiple TLS sessions and decryption points**.

### Actual Flow

~~~text
Browser --[TLS-1]--> CDN / WAF
CDN     --[TLS-2]--> Load balancer
LB      --[TLS-3]--> Application service
App     --[TLS-4]--> Database / Message broker
Worker  --[TLS-5]--> External vendor API
~~~

Successful TLS-1 should not be treated as proof that TLS-2 through TLS-5 are also valid. If any segment transmits in plaintext, it must be documented in the data flow and evaluated for risk, boundaries, and applicable policies; never assume an "internal" network is inherently trusted.

### Aspects to Verify

| Aspect | Question |
| --- | --- |
| **Protocol/cipher policy** | Are outdated or baseline-prohibited versions/cipher suites permitted? |
| **Certificate/hostname validation** | Does the client actually verify endpoint identity, certificate chain, and hostname? |
| **Mutual TLS** | If mutual authentication is required, does the server verify client certs against proper trust/scope? |
| **Termination/re-encryption** | Is TLS terminated at a proxy/gateway; is the segment to the backend separately protected? |
| **Redirect/downgrade** | Are there HTTP paths not forced to upgrade to TLS, open redirects, or weak fallbacks? |
| **Certificate lifecycle** | Do issuance, renewal, revocation/rotation, and expiration alerts have owners? |
| **API/vendor traffic** | Do outbound requests verify endpoints without disabling certificate verification? |
| **Logging** | Are headers containing Authorization/cookies logged at termination points? |

### TLS Does Not Protect Data After Termination

A CDN can legitimately receive plaintext data after decryption by design. At that point, the CDN vendor or authorized operators could process data at the termination point. **Processing locations and shared responsibility** must be included in protection objectives and contracts; do not use the term "end-to-end encrypted" when the encryption endpoint actually terminates before the destination users expect.

## 13. Encryption at Rest: Volume, Database, Object, and Application Layers

| Encryption Layer | Typically Protects Against | Assurance Limitations |
| --- | --- | --- |
| **Volume/disk encryption** | Media or snapshot exposure under the relevant threat model. | Workloads authorized to read the volume typically still receive plaintext. |
| **Managed database/storage encryption** | Data stored on infrastructure and copies within provider scope. | DB users, queries, caches, exports, and applications are not automatically protected. |
| **Object-level encryption** | Individual objects or groups per policy, potentially using KMS keys. | Metadata, access controls, CDN, signed URLs, and download paths must be evaluated separately. |
| **Application/field-level encryption** | Can restrict plaintext from certain storage layers/operators when the app holds separate keys. | Expands app responsibilities: nonce/key lifecycle, indexing/search, migration, access, and debugging. |
| **Backup/archive encryption** | Protects long-term copies if lost or improperly accessed. | Will keys still be usable in recovery environments and after rotation? |

### Key Consideration for TDE

**Transparent Data Encryption (TDE)** can encrypt database files at rest, but users permitted to query via the database engine can still receive plaintext. Evaluating TDE must be tied to **who the attacker is**, distinguishing database account compromise from physical media theft.

### Field-Level Encryption Changes Data Usability

If an application encrypts email addresses, search, sorting, and indexing capabilities may be affected. **Deterministic encryption** or tokenization to enable lookups can reveal duplicate patterns and carries distinct assumptions; do not treat it as a universally safe default. It requires review by specialists who understand cryptography, data, business logic, and privacy.

### Copied Data Is Also an Independent Asset

Proper database encryption does not prove that **CSV exports, search indexes, cache spills, event DLQs, logs, BI datasets, or test environments** are also compliant. Data inventory and lineage must be thorough enough to reconcile valuable copies.

## 14. In-Use Exposure: Encryption Is Not a "Shield" Against a Compromised Application

An application must decrypt to display an invoice. Inside the process, plaintext, temporary keys, or query results can exist. If an attacker compromises the process or misuses a legitimate API, encryption at rest will not prevent exposure.

Complementary controls:

- Object-level/tenant authorization on all read, edit, export, and batch paths.
- Least-privilege workload identities to KMS, databases, storage, and event brokers.
- Minimizing decrypted data, plaintext lifespan, and copies in RAM/caches.
- Preventing plaintext from entering logs, crash dumps, tracing, or out-of-scope debugging tools.
- Proper secrets handling, hardening, dependency management, and isolation.
- Monitoring unusual Decrypt volumes, mass data exports, and access patterns.
- For applicable use cases, technically evaluating specialized confidential computing/TEEs and actual trust assumptions.

### Do Not Confuse Confidential Computing with Absolute Guarantees

Hardware-protected processing environments can reduce certain attacker capabilities, yet they do not automatically eliminate bugs, key management flaws, side channels, access logic errors, or operational mistakes. Assurance must rely on **threat models, attestation/trust chains where applicable, and boundary-specific testing**.

## 15. Distinguishing Key Rotation, Rewrap, Re-encryption, and Crypto-Erasure

These operations have distinct objectives:

| Action | What Happens | What Is Not Guaranteed |
| --- | --- | --- |
| **Rotate KEK/KMS key version** | Changes the key version protecting new DEKs or updates new-key creation policy. | Previously encrypted data is automatically re-encrypted. |
| **Rewrap DEK** | Unwraps and rewraps the DEK with a new KEK via allowed mechanisms. | Underlying data ciphertext changes or a previously leaked DEK is replaced. |
| **Re-encrypt data with new DEK** | Content is decrypted and re-encrypted using a new key via a secure process. | All offline/backup/partner copies have been processed. |
| **Disable key** | Restricts key usage according to platform and state rules. | The key or cached DEKs/plaintext have been erased everywhere. |
| **Destroy key / crypto-erasure** | Can render ciphertext undecryptable if all key copies/decryption paths are genuinely gone. | Data has been removed from all copies or no plaintext was ever exported. |

### When a KEK Is Suspected of Compromise

Rewrapping wrapped DEKs under a new KEK is **not necessarily sufficient** if an attacker obtained plaintext DEKs or old ciphertext alongside decryption capability. You must investigate what could have been exposed, the timeframe, copies, and usage permissions; plans may require **re-encrypting with new DEKs**, revoking sessions/permissions, and assessing historical impact.

### Key Destruction Is a Destructive Change Requiring Control

Destroying a key while backups or records still require it can cause permanent data loss. Procedures must account for retention, legal holds, dependencies, approvals, and recovery capabilities; test within a safe scope before executing irreversible actions.

## 16. Architecture Case Study: Multi-Tenant SaaS Invoicing

The system provides:

- Invoice API receiving requests from users across multiple tenants.
- Database storing invoices and contact details.
- Worker generating PDF/CSV files in object storage.
- Broker and analytics warehouse storing transaction events.
- Backups storing snapshots for recovery.
- An email vendor delivering statements to recipients.

~~~mermaid
flowchart LR
    U["User / Browser"] -->|"TLS + AuthN/AuthZ"| GW["CDN / Gateway"]
    GW -->|"In-scope TLS"| APP["Invoice API"]
    APP -->|"DB auth + TLS"| DB[("Encrypted Database")]
    APP -->|"Job metadata"| Q[("Protected Queue")]
    Q --> WRK["Export Worker"]
    WRK -->|"Encrypted object + ACL"| OBJ[("Export Storage")]
    WRK -->|"Approved fields"| WH[("Analytics Warehouse")]
    DB --> BK[("Encrypted Backups")]
    APP -->|"Allowed payload / TLS"| V["Email Vendor"]
    KMS[("KMS / Key policies")] -. "Key use & audit" .-> DB
    KMS -. "Wrap/unwrap if design requires" .-> WRK
    KMS -. "Restore key dependencies" .-> BK
    APP --> LOG[("Security Logs / SIEM")]
~~~

### Issue 1: Good Database Config, Weak Export

The database has encryption at rest, but the Export Worker creates files in a bucket with a public download path. **Storage encryption may still exist**, yet unauthorized users can download files through an API/storage layer authorized to decrypt at the serving tier. You must verify **download authorization, bucket policies, signed URL scope/expiry, and audits**.

### Issue 2: Shared KMS Key and Cross-Tenant Risk

The worker uses a shared KMS key and has permission to decrypt data across multiple tenants. That is not automatically a violation if the design calls for a multi-tenant service identity, but it increases the blast radius if the worker is abused. You must test **tenant binding, job integrity, resource scoping, encryption context if used, and monitoring**, rather than assuming a shared key automatically equals a flaw without assessing the risk scenario.

### Issue 3: Backups Encrypted, But Unrestorable

The backup service creates encrypted copies daily, but the recovery environment lacks KMS permissions and older wrapped DEKs depend on a destroyed key. A backup job reporting success does not prove **RTO/RPO, integrity, and decryption capability**. Restore drills must be conducted with key history and permissions in the DR environment.

### Issue 4: TLS Only Up to the Gateway

The user endpoint has valid HTTPS, but the gateway sends plaintext across another network segment outside trust assumptions. You must document the actual flow and evaluate internal conditions, baselines, and risks; never write "encrypted end-to-end" based on an external domain scan.

## 17. Java: AEAD AES-GCM Example with AAD

The example below illustrates **the API and invariants** for application-layer encryption/decryption. It is **not a copy-paste production module**: real applications require KMS/DEK management, key versioning, safe serialization, concurrency/nonce limits, input limits, error handling, secrets lifecycle, test vectors, and security review.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AeadExample {
    private static final int NONCE_BYTES = 12; // 96-bit nonce
    private static final int TAG_BITS = 128;   // authentication tag
    private final SecureRandom random = new SecureRandom();

    public record Envelope(byte[] nonce, byte[] ciphertextWithTag) {}

    public Envelope encrypt(
            SecretKey dataKey, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce); // fresh for every encryption

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        return new Envelope(nonce, cipher.doFinal(plaintext));
    }

    public byte[] decrypt(
            SecretKey dataKey, Envelope envelope, byte[] trustedAad)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        cipher.updateAAD(trustedAad);

        // Fails on authentication/tag mismatch; do not return partial plaintext.
        return cipher.doFinal(envelope.ciphertextWithTag());
    }
}
~~~

### Items to Review in the Example

1. **DEK source:** `SecretKey` must not be hardcoded, arbitrarily reused, or sent to the client; it must be managed under an approved architecture.
2. **Uniqueness:** 96-bit random nonces are only suitable within evaluated usage limits; they **do not guarantee absolute uniqueness** at very high encryption counts. A volume budget, key segmentation/rekeying, and design tests are needed.
3. **AAD:** requires a canonical versioned structure derived from trusted context, such as tenant/record; do not simply accept raw strings supplied by the client.
4. **Serialization:** The envelope must store the algorithm/version, key reference, and nonce/ciphertext in an approved format; do not decrypt based on arbitrary caller choices.
5. **Integrity:** if the tag/AAD is wrong, `cipher.doFinal` throws an exception; the caller must **fail closed**, never return unauthenticated plaintext, and never fall back to an insecure mode.
6. **Input validation:** validate format, length, and request limits before operations to mitigate DoS; do not allow exceptions to contain secrets.
7. **Mutable arrays:** the example record holds `byte[]` which callers can mutate; production code needs defensive copying or suitable representations, and proper management of sensitive data in memory.
8. **Authorization:** whether the caller is allowed to decrypt the object is a separate security control that must be enforced before returning plaintext.

### Required Unit/Integration Tests

| Test | Expected |
| --- | --- |
| Encrypt→Decrypt with matching key, nonce, AAD. | Returns exact plaintext. |
| Modify one byte of ciphertext/tag. | Decrypt fails, no plaintext leaked. |
| AAD altered with different tenant/record ID. | Decrypt fails. |
| Wrong key. | Decrypt fails. |
| Malformed or missing nonce/ciphertext. | Safely rejected, no crash/excessive DoS. |
| Encrypt same data multiple times. | Nonce managed per policy; ciphertext does not default to identical output. |
| Service lacks permission to use DEK/KMS key. | Request denied and audited within scope. |

### Do Not Write Custom Cryptographic Protocols

For production, prioritize **maintained libraries and standard solutions**, accompanied by version/dependency checks and cryptographic review. Passing a round-trip unit test is insufficient to catch nonce collision flaws, side channels, or protocol design defects.

## 18. Sample Key/Evidence Register in YAML

The following learning example links requirements and verification records; it is **not a directly deployable KMS configuration file**:

~~~yaml
control_id: ENC-INVOICE-REST-001
control_name: "Protect confidential invoice storage"
owner_role: "Data Encryption Control Owner"
risk_owner_role: "Customer Data Risk Owner"
environment: production
data_scope:
  asset: invoice-objects
  classification: Confidential
  tenant_boundaries: application_authorization_required
security_claim: >
  In-scope objects are encrypted at rest and only approved
  workloads may use required cryptographic keys.
implementation:
  encryption_layer: object_storage_with_managed_kms
  algorithm_policy: approved_current_cryptography_baseline
  key_reference: example-key-alias-not-a-secret
  operations:
    - Encrypt
    - Decrypt
  principals:
    - invoice-service-workload
  key_rotation_policy: approved_key_lifecycle_standard
  backup_dependency: recovery_runbook_with_key_history
verification:
  - inventory_vs_encryption_policy
  - positive_authorized_decrypt
  - negative_unauthorized_decrypt
  - audit_key_usage_and_policy_changes
  - restore_with_required_key_versions
  - key_rotation_and_failure_simulation
evidence:
  - "restricted://assurance/encryption/storage-config-example"
  - "restricted://assurance/encryption/iam-negatives-example"
  - "restricted://assurance/encryption/recovery-drill-example"
known_limitations:
  - "Application authorization and export flows assessed separately"
  - "Legacy archive inventory requires reconciliation"
reassessment_triggers:
  - new_storage_account_or_region
  - key_policy_or_iam_change
  - algorithm_or_sdk_change
  - failed_decrypt_or_restore
  - suspected_key_compromise
~~~

All IDs, aliases, paths, and results in this sample are **hypothetical**, not real evidence. When used for an audit, they must be tied to actual **environment, source, timestamp, policy version, asset population, expected/observed, reviewer, and findings**.

## 19. Certificates, PKI, Signing Keys, and Certificate Lifecycle

Encryption assurance must distinguish **data encryption keys**, **signing keys**, **TLS certificate keys**, and **wrapping keys**. One undefined key should not be reused across multiple purposes contrary to design/standards.

### In TLS, Certificate Trust Involves Multiple Layers

- Certificates bind a public key to an endpoint identity under the chosen PKI/trust model.
- Clients check the hostname/service identity, trust chain, and relevant verification conditions.
- The TLS handshake establishes channel protection; actual enforcement depends on versions and configuration.
- A valid server certificate does not prove the **business backend** properly enforces authorization.
- A leaked private key or mis-issued certificate can undermine channel identity; incident/rotation runbooks are required.

### When Reviewing Certificate Lifecycle

| Event | What Must Be Clarified |
| --- | --- |
| **Issuance** | Who can request/issue, verify identity, and approve? |
| **Deployment** | Does the certificate reach the right service/endpoint? How is the private key protected? |
| **Renewal** | Are expiration outages prevented, and are tests run when new certs deploy? |
| **Revocation/compromise** | Can trust be restricted, rotated, and clients updated within the required timeframe? |
| **Inventory** | Does it cover internal, outbound, vendor connections, mTLS clients, and intermediate CAs? |
| **Evidence** | Configs, handshake tests, alerts, change records, checked for the right period. |

Do not conclude "PKI passed" just because a website shows a padlock icon. For mTLS, you must verify **client identity authorization**, not merely that the client holds any valid certificate from a broad CA.

## 20. Cryptographic Agility: Changing Algorithms/Keys Without Losing Data

**Cryptographic agility** is the ability to adjust algorithms, key sizes, protocols, or providers when new requirements/risks emerge while safely managing existing data.

Architectural components:

1. **Versioned encryption envelope:** allowlisted algorithm ID/key reference, defined format, and AAD.
2. **Centralized algorithm policy:** prevent individual services from choosing weak algorithms or parameters.
3. **Data/key inventory:** know which ciphertext depends on which key/version/algorithm.
4. **Rotation/migration orchestration:** plans for rewrap/re-encrypt, dual old/new support, and safe cutover.
5. **Controlled backward decryption:** if old data must be decrypted, permissions and timeframes must be governed; do not leave arbitrary fallbacks.
6. **Test vectors and regression tests:** ensure format, compatibility, integrity, performance, and recovery.
7. **Metrics/alerts:** track legacy algorithms, overdue keys, incomplete migrations, and decrypt errors.

### Impact of Using Outdated Algorithms

When standards or threat models change, migration may be required. **Do not just update dependencies and abandon old ciphertext**, nor leave "legacy mode" open indefinitely without an owner/expiry. Measure the records still using old modes, how they are read, the migration plan, and temporarily accepted risks.

### Post-Quantum Readiness at the Assurance Level

If data confidentiality lifespans are long and the organization assesses risks related to quantum computing, it may need to inventory **public-key dependencies** and plan migrations per approved standards. Do not assume "AES must be replaced immediately" or "every app needs a single post-quantum algorithm"; separate threat models, lifespans, interoperability, maturity, and applicable requirements.

## 21. Verifying Design Effectiveness and Operating Effectiveness

### Design Effectiveness

Ask **if the design operates as described**, can the controls address the identified risks?

- Are algorithms/protocols approved and fit for purpose?
- Are nonce/AAD/tag, key lifecycle, key scope, and permissions managed?
- Is encryption designed at **the necessary copies and transit segments**?
- Are plans in place for KMS failure, cert expiry, rotation, DR, key loss, and incident response?
- Are auditing, plaintext minimization, and key material handled properly?
- Are owners, exception conditions, review triggers, and verification methods defined?

### Operating Effectiveness

Ask **did the design actually operate during the assessed period/scope?**

- Is the asset inventory reconciled with cloud, DB, queues, storage, backups, and environments?
- Do actual runtime configurations match encryption/key policies?
- Do KMS/TLS logs, policy history, and positive/negative tests support the claim?
- Were failed decrypts, denied access, expired certificates, disabled keys, or rotation errors handled?
- Did restore drills succeed under realistic data conditions and recovery targets?
- Were changes to roles, keys, algorithms, or new storage reviewed and retested?

**Design PASS, Operating NOT TESTED** cannot be rolled up into an overall control PASS. A single successful deployment also does not prove key policies were right for the entire quarter.

### Evidence Matrix

| Claim | Design Evidence | Operating Evidence | Potential Remaining Gaps |
| --- | --- | --- | --- |
| Data at rest encrypted. | Standards, storage/IaC policies, key design. | Live config readback across population, object sampling. | Backups, developer copies, exports outside inventory. |
| Only approved services use keys. | IAM/KMS policies and SoD design. | Effective permissions, negative decrypt tests, usage audits. | Hidden roles, cross-account trusts, cached DEKs. |
| TLS on all in-scope endpoints. | Architecture, transport standard, certificate policy. | Handshake/config tests per hop, error paths. | Vendor/internal hops outside measurement scope. |
| AEAD protects integrity. | Mode/nonce/AAD design and SDK review. | Tamper/AAD mismatch tests, failure outcomes. | Nonce collisions at scale if only a few samples are tested. |
| Rotation without data loss. | Migration/runbooks, key history, retention analysis. | Canaries, key rotation drills, old data reads/restores. | Offline copies, un-updated services. |
| Encrypted backups can recover. | Backup policy, keys/DR design. | Restore drills, data reconciliation, measured RTO/RPO. | A limited test does not cover all failure types. |

## 22. Claim – Argument – Evidence (CAE) for Encryption Assurance

### Sample Claim

"Within the assessed production release and environment, inventoried invoice objects are encrypted at rest per the baseline; key access is restricted to approved services/operations; export files and backups have separate controls; the restore procedure has been verified."

### Argument

1. Inventory and data flows identify data, storage locations, copies, and boundaries.
2. The baseline specifies algorithms, storage controls, key lifecycle, and owners.
3. IaC/KMS policies and service identities restrict operations and assets.
4. Runtime configurations and negative tests demonstrate out-of-scope actors cannot use keys or read objects.
5. Backup/rotation/recovery tests demonstrate availability per objectives.
6. Findings/limitations are managed and retested upon changes or remediation.

### Evidence

Timestamped and sourced inventory, policy exports/versions, production KMS/storage configs, test reports with commit/release IDs, KMS audits (data-minimized), signed/managed config history where available, restore logs, key lifecycle events, exception/risk approvals, and retest results.

### Evidence That Can Refute the Claim

- A Confidential bucket outside inventory lacks appropriate encryption.
- An unapproved principal successfully calls KMS Decrypt.
- Decryption returns plaintext when the tag or AAD is invalid.
- DR restore cannot read data because the key was destroyed.
- TLS termination creates an unpermitted plaintext path.

When failing evidence exists, do not cherry-pick green screenshots to tell an "all encrypted" story. **Conclusions must reflect failures and limitations**, treat the risk, and re-verify.

## 23. Point-in-Time, Period-of-Time, and Population

A bucket snapshot on audit day proves **configuration at that point in time**; it does not prove the bucket never switched to another state during the preceding three months.

### Population for Encryption Assurance May Include

- Data assets: DB instances, specially protected tables/fields, object buckets, backup sets, snapshots, archives.
- Network flows: ingress, proxy, internal east-west, database, broker, third-party.
- Keys and certificates: owners, key versions, algorithms, trust stores, cryptoperiods.
- Principals and grants: workloads, admins, backup/recovery identities, service accounts.
- Cryptographic operations: KMS Encrypt/Decrypt/GenerateDataKey, rotation events, failures.
- Ciphertext samples/records: format, nonce/AAD/tag/version across selected groups.

### Sampling Requires Methodology

If there are 500 buckets, checking 50 buckets supports a claim **for that sample of 50** under the stated methodology; it does not automatically prove 500/500 pass. For cloud properties that can be checked automatically in full, prioritize appropriate full inventory/readback solutions while still verifying **inventory source completeness and collector reliability**.

An assessment should record:

1. Population source, period, and reconciliation method.
2. Sample selection (risk-based/random/canary), size, and rationale.
3. Expected/observed, environment, key version, and result.
4. Exceptions, failures, unobserved permissions, and out-of-scope items.
5. How testing expands if drift/failure is detected.

## 24. Encryption Controls Test Plan

Tests must prove **both expected behaviors and denied actions**, along with failure behavior. Prioritize **sandboxes/canaries and synthetic data** to avoid service disruption or exposing real data.

| Test ID | Scenario | Observable Criteria |
| --- | --- | --- |
| **ENC-T01** | Encrypt/decrypt data with valid key and AAD. | Round trip preserves content, valid format/version. |
| **ENC-T02** | Modify one byte of ciphertext or tag. | AEAD verification fails, no plaintext leaked. |
| **ENC-T03** | Alter AAD from tenant A to tenant B. | Decrypt rejected; authorization not bypassed. |
| **ENC-T04** | Use wrong key or unauthorized key version. | No plaintext returned, error safely logged. |
| **ENC-T05** | Nonce management under load/retry. | Uniqueness design verified within limits; no out-of-policy reuse. |
| **ENC-T06** | Unauthorized principal calls KMS Decrypt. | Denied at KMS, with appropriate audit/alert. |
| **ENC-T07** | A service attempts to use another service's/tenant's out-of-scope key. | Blocked by chosen policy/conditions. |
| **ENC-T08** | A bucket or snapshot lacks encryption config. | Gate/monitor detects it; no false PASS recorded. |
| **ENC-T09** | TLS connection to endpoint with wrong cert hostname. | Client rejects handshake. |
| **ENC-T10** | An internal hop fails to meet transport baseline. | Scan/config/test identifies exact hop, creates finding. |
| **ENC-T11** | Provider/IdP/KMS connection fails or times out. | System fails closed appropriately; does not skip verification. |
| **ENC-T12** | Key rotation with legacy data and DEKs. | New writes use new policy; valid old data remains readable per plan. |
| **ENC-T13** | Key disabled or revoked in drill. | No unauthorized decryption; alert and recovery/escalation triggered. |
| **ENC-T14** | Restore encrypted backup into DR environment. | Keys/permissions available, data reconciled accurately, RTO/RPO measured. |
| **ENC-T15** | Log/debug with secret/plaintext canary. | Prohibited content absent from in-scope logs/traces/alerts. |
| **ENC-T16** | Export object downloaded by wrong-tenant user. | Denied even though storage encryption remains enabled. |
| **ENC-T17** | Key administrator self-grants decryption privileges out-of-process. | Policy/SoD blocks or logs and escalates per control. |
| **ENC-T18** | KMS collector/monitoring goes silent. | Health check raises an evidence gap; no false compliant status. |
| **ENC-T19** | Large-volume encrypt/decrypt, malformed data/metadata. | Resource limits, input validation, safe errors, DoS prevention. |
| **ENC-T20** | Permission/key revocation after incident. | Key permissions, related sessions/caches/copies assessed; do not claim full revocation without evidence. |

**Test results must preserve exact statuses** PASS/FAIL/PARTIAL/NOT TESTED/NOT APPLICABLE/EXCEPTION as defined. Failure to collect evidence must not become PASS merely because no alert appeared. For tests involving key destruction or disabling production keys, do not perform destructive actions in real environments without approval.

### What Does a Passing "Encrypt Then Decrypt" Test Prove?

It verifies implementation for the chosen inputs. It **does not prove** keys aren't leaked, nonces won't collide at scale, TLS is right, IAM is right, copies are encrypted, or backups can be restored. Security assurance must use **multiple independent types of evidence** matching the claim.

## 25. Case Study: Overbroad KMS Permissions in Invoice SaaS

### Context

Invoice SaaS encrypts PDF files in object storage using a KMS-managed key. Both the key and storage show encryption enabled. An automation worker needs GenerateDataKey/Decrypt permissions for the export flow, but due to IAM configuration, the support admin role can also use Decrypt with that key even though its duties do not require it.

**Threat scenario:** an employee or compromised support account could use the key or combine storage permissions to access data beyond their duties. **The key is still managed in KMS**; the flaw lies in usage scope.

### Step 1 — State Claim and Identify Failure

**Initial claim:** "Only invoice/export workloads have permission to use the customer data encryption key."

**Failing evidence:** KMS effective access policy shows support admins also have usage rights, or a negative permission test using an authorized sandbox identity succeeds in calling Decrypt out of scope.

### Step 2 — Investigate Permission Paths

Identify root policies, inherited roles, grants, cross-account trusts, break-glass access, condition contexts, service accounts, KMS usage logs, and storage access capabilities. Distinguish:

- **Having Decrypt permission** is a risk condition.
- **Having called Decrypt** is an action with potential evidence if auditing suffices.
- **Having read customer plaintext** is a conclusion requiring additional evidence of data access/responses and scope.

Do not infer one of the three from another.

### Step 3 — Containment and Remediation

Per approved procedures, restrict excess grants/policies, consider replacing support roles or using JIT with approval, and check service dependencies to avoid outages. Assess logs, abuse indicators, and data exposure within observability limits.

Root causes may include **overbroad IAM policy templates**, missing principal-to-key mapping reviews, or reusing a common admin role for both key operations and support. Long-term fixes include fixing IaC/policies, negative policy tests, access reviews, and grant-change alerts.

### Step 4 — Retest and Evidence

| Retest | Expected |
| --- | --- |
| Invoice/export runtime calls KMS as needed. | Succeeds in scope without breaking business flows. |
| Support admin attempts out-of-scope Decrypt. | Denied and generates appropriate audit event. |
| Cross-account/tenant test per policy. | Does not cross boundary if control requires separation. |
| Inspect policy diff and effective grants. | No unapproved permissions remain. |
| Restore old files and backups. | Legitimate decryption still works per authorized runbook/role. |
| Review next permission grant. | Pipeline/approvals detect role/condition changes outside baseline. |

### Step 5 — Conclusion

It can be stated that key permissions were narrowed **within the verified scope and version**. However, one cannot conclude there was no past exfiltration solely from fixing the policy; historical usage logs and retention periods have their own limitations.

## 26. Key Compromise Incidents: Response and Residual Risk

An incident may involve a key committed to Git, a signing private key appearing in logs, an abused KMS key policy, or ciphertext downloaded alongside decryption keys.

### Coordinated Response Process

1. **Confirm key type, purpose, and scope:** content encryption key, KEK, token signing key, TLS key, or other secret.
2. **Preserve traces:** timestamps, sources, permissions, copies of the key, and protected data.
3. **Restrict ongoing use:** revoke/disable grants or credentials per authorized plans with assessed impact.
4. **Assess exposure:** which data depended on it, who used the key, and whether log sources are sufficient.
5. **Replacement/rotation:** choose rewrap or re-encryption based on key type, leak severity, and potential plaintext DEK exposure.
6. **Fix root cause:** secret scanning, IaC policies, privilege separation, logging, and distribution channels.
7. **Retest and restore:** verify services still read valid data, old keys are rejected in scope, and DR is intact.
8. **Residual risk:** document historical limitations, exposed data consequences, and applicable notification/handling obligations.

### Deleting a Secret from Git Is Not Key Revocation

Secrets may remain in history, clones, logs, CI caches, or copies. Prioritize **revoking usability at the source, assessing impact, and rotating properly**; history cleanup if needed is a separate part of the process, not a substitute for revoke/rotate.

### Incident Response Must Not Destroy Recovery

Immediately disabling all keys can render critical systems and backups unusable. Containment decisions must balance immediate danger, response capabilities, key transition capacity, and authority; explicitly document residual risk states.

## 27. Backups, Disaster Recovery, and Post-Disaster Decryption

A backup is only trustworthy if it can be **safely restored and used** in a real scenario:

| Component | What to Verify |
| --- | --- |
| **Backup ciphertext** | Do copies exist with verified integrity and in-scope encryption? |
| **Key availability** | Are key versions, KEKs/DEKs, KMS policies, and dependencies still available during restore? |
| **Identity/permissions** | Does the recovery workload have valid permissions, approvals/audits, and scoped conditions? |
| **Region/account failure** | If the primary account/region fails, do key/trust dependencies survive? |
| **Restore procedure** | Sequencing, schema versions, certificate/secret dependencies, and rollback? |
| **Business validation** | Are invoice data, totals, and transaction states reconciled? |
| **RTO/RPO** | Do measured recovery times and data loss meet business targets? |
| **Past deletion decisions** | Does previously deleted data unlawfully reappear after a restore? |

### Mandatory Testing per Threat Scenario

"Backup job SUCCESS" only supports the claim that the job finished; it does not prove keys remain available or post-restore state is valid. Drills should simulate scenarios like **old key versions**, **cross-environment IAM**, **cross-region restores**, and **loss of a dependent service**, under authorized conditions without impacting production.

## 28. Evidence Must Have Provenance and Be Protected

Encryption assurance evidence often contains **KMS key IDs, policies, architecture, principals, configurations, error logs, and test data**. Because this information can aid attackers, it requires access control, redaction, and retention.

### An Evidence Record Should Contain

| Field | Meaning |
| --- | --- |
| **evidence_id / control_id** | Links artifacts to claims, requirements, and controls. |
| **asset/population reference** | Which data stores, keys, endpoints, and identities were checked. |
| **environment/region/time** | Production/staging, region, and collection period/timestamp. |
| **source/collector version** | API/cloud account, test harness, SDK/algorithm/collector version. |
| **expected/observed/result** | Criteria, actual outcomes, and PASS/FAIL/PARTIAL status. |
| **key/cert reference** | Authorized ID/version, containing no raw key material. |
| **artifact location/integrity** | Access-controlled evidence store, versioning, and integrity checks. |
| **reviewer/owner** | Who created, approved, and assessed it. |
| **limitations/findings** | Unchecked items, failures, exceptions, risk decisions. |

### Chain of Custody and Secure Logs

For suspected key compromise incidents, preserve originals and record the collector, timestamp, transfers, and scope of any edits/redactions. Never include **raw plaintext DEKs, private keys, session tokens, or invoice contents** in evidence packs unless strictly necessary.

**Artifact hashes** can help detect tampering if the reference hash is protected; a hash alone **does not prove source trustworthiness, methodology sufficiency, or population completeness**.

## 29. Roles and RACI in Encryption Assurance

| Role | Responsibility |
| --- | --- |
| **Data owner** | Determines classification, data needing protection, impact, and business needs. |
| **Cryptographic/control owner** | Maintains baseline/algorithm/key scope, control design, and evidence. |
| **KMS/HSM/platform operator** | Operates key lifecycle, IAM, rotation, audit, and availability per procedure. |
| **Application/service owner** | Implements encryption/authorization, key usage, data encryption, and regression tests. |
| **Network/PKI owner** | Manages TLS, certificates, mTLS, and transport trust. |
| **Backup/recovery owner** | Ensures backups and key dependencies are restorable. |
| **Security assurance/assessor** | Evaluates design/operations, population, evidence, tests, and findings. |
| **Risk owner** | Makes residual risk decisions within delegated authority. |
| **Incident response** | Coordinates key compromise, containment, and data investigation. |
| **Privacy/legal/compliance** | Identifies data obligations, applicable algorithms/standards, and processing limits. |

### Illustrative RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Task | Crypto Control Owner | Platform Operator | Application Owner | Assurance | Risk Owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define baseline, key purpose, and boundaries | **A/R** | C | C | C | I |
| Implement KMS policies and operate keys | C | **A/R** | C | C | I |
| Control encryption/AAD/authorization in apps | C | C | **A/R** | C | I |
| Independent verification, investigate evidence gaps | C | C | C | **A/R** | I |
| Key-dependent recovery drills | C | **A** | **R** | C | I |
| Accept residual risk within authority | C | I | C | C | **A/R** |

Actual RACI must align with governance and shared responsibility. **A KMS administrator does not automatically have authority to accept risk on customer data**, and an assessor does not replace the business owner.

## 30. Continuous Encryption Assurance in SDLC and Operations

Encryption is easily degraded by **key policy drift, provider configuration changes, SDK upgrades, certificate expiration, cryptoperiods, and new data flows**. Continuous monitoring programs are essential.

### Lifecycle Loop

~~~mermaid
flowchart TD
    A["Data inventory, threat model, crypto baseline"] --> B["Requirements + control design"]
    B --> C["CI tests + policy as code + reviews"]
    C --> D["Deploy + runtime config verification"]
    D --> E["Key usage, TLS, failures, recovery evidence"]
    E --> F{"Claim met in scope?"}
    F -- "No / missing evidence" --> G["Finding + triage + remediation"]
    G --> H["Retest + residual risk decision"]
    H --> C
    F -- "Yes" --> I["Assurance conclusion with limits and period"]
    I --> J["New data / key / SDK / endpoint / provider change"]
    J --> A
~~~

### Mandatory Reassessment Triggers

- Adding databases, buckets, backups, exports, or highly classified datasets.
- Changing key policies, KMS grants, IAM role hierarchies, or cross-account trusts.
- Changing algorithms, modes, SDKs, cryptographic providers, or encrypted envelope structures.
- Certificate/TLS policy changes, new outbound vendors, adding proxies/termination points.
- Key/certificate rotation, revocation, suspected compromise, or expiration.
- Nonce/key usage limits or high-volume encryption events.
- Data restoration, region/DR account changes, retention changes, and key destruction.
- Test failures, audit findings, logging gaps, or plaintext/secret incidents.

### Integrating into CI/CD

A pull request adding new object storage should prompt questions: what is the data classification, which storage policy/key reference applies, who gets IAM access, what are the backup/retention rules, and which tests prove baseline compliance? Pipelines can use **policy-as-code** to block obviously wrong configurations, yet **production drift and effective permissions** still require runtime verification.

## 31. Encryption Assurance Program Metrics

| Metric | Meaning | Interpretation Trap |
| --- | --- | --- |
| **In-scope encrypted asset coverage** | Percentage of population assets with proper config. | An incomplete population makes 100% fake. |
| **Key inventory ownership coverage** | Percentage of keys/certs with owner, purpose, lifecycle review. | Having an owner does not prove effective IAM. |
| **Unauthorized key use denied tests** | Ability to block out-of-scope principals. | Testing only a few roles misses effective grants. |
| **Deprecated algorithms/versions** | Assets still using old baselines or prohibited modes. | Legacy formats/denominators may be hard to observe. |
| **Key/certificate rotation health** | Rotations succeed on time without outages exceeding targets. | Completed rotation does not re-encrypt old data automatically. |
| **TLS hop coverage** | Connection segments verified against requirements. | External domain scans only observe the first hop. |
| **Tamper/AAD test coverage** | AEAD paths with negative tests. | Testing 100 records does not prove nonce uniqueness at scale. |
| **KMS denied/error anomalies** | Unusual events, permission drift, or lost dependencies. | Many failures may be misconfigs; triage required. |
| **Restore drill success & RTO/RPO** | Ability to read encrypted data back during incidents. | Backup success differs from restore success. |
| **Evidence freshness/gaps** | Whether sufficient evidence exists per release/period/asset. | A silent collector does not mean zero errors. |
| **Open crypto findings and residual risk** | Overdue residual risks and remediation results. | Closing a ticket does not prove proper fix. |

### Do Not Substitute "100% Encryption Coverage" for Risk Decisions

A system with every disk encrypted but broad KMS Decrypt permissions still carries high risk; a segment with standard TLS where the API leaks cross-tenant data still fails confidentiality. Scorecards must **tie each number to claims, threat scenarios, and limitations**.

## 32. Exceptions and Residual Risk

A legacy system might not support baseline encryption yet, or key replacement might require an extended migration. In those cases:

1. Specify the **data asset, flow, key, environment, and requirement** not met.
2. Analyze **threat scenarios, likelihood, impact, and exposure duration** per organizational methodology.
3. State **existing evidenced controls**, excluding unimplemented plans from risk reduction.
4. Evaluate compensating controls (segmentation, IAM, monitoring, data minimization, physical access controls) and testability.
5. Specify owner, deadline, plan, rollback, retest, and expiration conditions.
6. Require a decision from the **authorized risk owner**, potentially consulting privacy/legal/compliance per obligations.
7. Define reassessment triggers upon incidents, new data, key compromise, or compensating control failure.

**Current residual risk** reflects actual conditions before fixes and existing controls. **Target residual risk** is the expected level post-implementation and retest. A pending encryption PR does not protect current data any better.

Not all legal, contractual, or mandatory standards can be waived via internal exceptions. When specific mandates like validated cryptographic modules or certifications are required, exact scope and evidence must align with applicable documentation/standards.

## 33. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Storage shows encrypted, so the data flow is safe." | Must check access, copies, plaintext at application and transport layers. |
| "AES-256 guarantees security." | Mode, nonce, AAD, key lifecycle, implementation, and threat model determine security. |
| "Hashing data is like encryption." | Hashes cannot recover content via decryption; different purpose. |
| "Encryption provides integrity in all modes." | Requires AEAD or proper authentication mechanisms; verify tags and error handling. |
| "Nonces can be reused if plaintext differs." | Reusing a nonce with the same GCM key can severely break security. |
| "KMS ensures no one except the right person decrypts." | IAM/grants, app runtime, context, and principals may be overly broad. |
| "Using the same key for all tenants is always a flaw." | Evaluate by risk/boundaries; separate keys reduce blast radius but don't replace authz. |
| "Rotating a KEK means all data is re-encrypted." | Rewrap and re-encryption differ; need key/data version inventories. |
| "Destroying a key always equals erasing all data." | Key/plaintext copies, backups, exports, and dependencies must be checked separately. |
| "Website HTTPS means TLS to database/vendors." | Each hop/termination has separate configurations and evidence. |
| "Valid TLS means the recipient has a legitimate purpose." | TLS protects the channel, not recipient purpose or authorization. |
| "Encrypted backup and green job means DR PASS." | Must restore with keys/dependencies, measure RTO/RPO and data integrity. |
| "AEAD unit test round-trip proves safe implementation." | Need negative tests, nonce limits, key authorization, input validation, threat review. |
| "No KMS errors means no misuse." | Logging may be missing or misuse didn't trigger errors; need coverage and monitoring. |
| "Encryption allows skipping object-level authorization." | Apps authorized to decrypt must still enforce user/tenant/action checks. |
| "Key compromise only happens if raw keys leave KMS." | Unauthorized Decrypt permissions can be an equivalent exploitation path per threat. |
| "A signed exception means the control is effective." | Risk acceptance is a scoped/time-bound decision, not proof a control passes. |

## 34. Pre-Release / Pre-Audit Encryption Assurance Checklist

1. **Scope:** Are data assets, classifications, flows, backups, exports, regions, and recipients defined?
2. **Threat model:** Which attackers does encryption address; are non-crypto risks stated?
3. **Requirements:** Do baselines for algorithms, modes, TLS, key policies, and recovery fit the use case?
4. **At rest:** Are all necessary assets/copies encrypted with runtime-verified key references?
5. **In transit:** Are all TLS hops verified for certificates/peer identity/appropriate termination?
6. **In use:** Are plaintext, secrets, caches, logs, crash dumps, and application permissions governed?
7. **Crypto design:** Are AEAD/tag/nonce/AAD, versioning, input validation, and providers/SDKs reviewed?
8. **Key generation/storage:** Are generation sources, storage locations, ownership, lifecycle, and lifetimes clear?
9. **Key IAM:** Are Encrypt/Decrypt/Wrap/Unwrap grants restricted by service/environment/context?
10. **SoD/PAM:** Are key administration, data reading, recovery, and break-glass separated and monitored?
11. **Rotation/migration:** Are rewrap/re-encrypt, key history, compatibility, and rollback tested?
12. **Backup/recovery:** Are key dependencies, restore drills, integrity, and RTO/RPO proven?
13. **Negative tests:** Are wrong key/AAD/tag/issuer/cert/principal and retry/failure behaviors tested?
14. **Evidence:** Are configurations, tests, key usage logs, timeframes, scope, versions, and provenance complete?
15. **Incidents/exceptions:** Do unauthorized decrypts, key leaks, expired certs, drift, and risk decisions have owners?
16. **Change triggers:** Do adding storage/vendors or changing key policies/SDKs/TLS or schemas trigger reassessment?

## 35. Scenario Exercises and Suggested Solutions

### Exercise A — Disk Encrypted, Yet API Leaks Data

The DB uses encryption at rest. A tenant A user can read tenant B's invoices by guessing IDs. The platform team claims there is no vulnerability because the data is "encrypted."

**Hint:** Encryption protects under a storage threat model, not authorization. Negative object/tenant tests are required, along with reviewing queries and exports, assessing exposed data impact, and remediating at the service layer.

### Exercise B — Duplicate GCM Nonce

A worker uses AES-GCM with a fixed default nonce for all export files under a shared DEK.

**Hint:** This is a critical cryptographic design flaw. Stop the misuse, assess ciphertext/key exposure, design proper nonce uniqueness/rekeying, test retries/concurrency, and re-encrypt where risk requires. Do not change one line of code and assume old files are safe.

### Exercise C — A Support Role Can Call Decrypt

KMS keys are securely stored, yet support engineers hold production Decrypt permissions and can read objects if they know the paths.

**Hint:** Review effective IAM/grants, separate duties, and narrow key/data access; verify denied access for out-of-scope principals, audit past usage, and evaluate residual risk. "Non-exportable keys" does not mean plaintext cannot be extracted via API.

### Exercise D — TLS Only on the First Hop

Customers see HTTPS on the Invoice SaaS domain. However, the gateway sends HTTP to the application across a network segment shared with other workloads.

**Hint:** Model both hops, trust boundaries, and attacker capabilities; compare against the transport baseline, add TLS/mTLS or approved controls, and run live tests. Do not claim end-to-end encryption.

### Exercise E — Rotating KEK Without Re-encrypting DEKs

A key wrapping key is suspected compromised. Operations rewraps DEKs under a new KEK and declares all historical data completely safe.

**Hint:** Distinguish whether the attacker captured the KEK, wrapped DEKs, plaintext DEKs, or ciphertext. Rewrap only protects the new wrapper; it does not eliminate previously exposed key copies. Threat analysis dictates whether DEK/data re-encryption, permission revocation, and historical impact assessments are required.

### Exercise F — Backups Fail to Decrypt During Restore

Backups report SUCCESS and encrypted, yet old keys were deleted during cleanup; the DR process fails.

**Hint:** Recovery design/operating effectiveness has failed. Establish a key dependency inventory, lifecycle/retention policies, restore drills with test data, updated destruction workflows, and assess RTO/RPO and impact.

### Exercise G — Unit Tests PASS, Nonce Collisions Still Possible

A team runs a thousand encrypt/decrypt operations with random nonces and sees no duplicates. They conclude nonce uniqueness is proven for billions of daily operations under one key.

**Hint:** A small sample does not prove safety at scale. Perform statistical collision analysis, enforce mode limits, cap operations per key, and design nonce/key rotation rather than relying solely on unit tests.

### Exercise H — Logs Contain Plaintext After Decryption

The application uses AEAD properly, but an exception handler logs the entire invoice and key reference to logs shipped to an external vendor.

**Hint:** Encryption does not protect plaintext logs. Minimize/redact logs, audit error paths, check vendor permissions and retention, investigate sent copies, and use canary tests to prevent recurrence.

### Exercise I — Certificate Rotation Causes Outage

An mTLS certificate expires at quarter-end; operators replace the cert, yet the receiving application still trusts only the old cert.

**Hint:** Check inventory/cert chains/truststores, design overlap/rollover workflows, test mutual handshakes, and enforce expiry alerting; never disable peer verification for quick recovery.

### Exercise J — Dashboard Reports 100% Encrypted

A cloud scanner confirms 200/200 production buckets are encrypted, yet three export files are discovered in an unregistered vendor analytics repository.

**Hint:** The population is incomplete; claims must be bounded to the 200 buckets. Update data flows/inventories and shared responsibility, verify transit paths, encryption, IAM, and retention/vendor controls. A 100% rate is meaningless over an uninventoried population.

## Conclusion

**Encryption assurance** is not an exercise in checking whether a system names a strong algorithm or flips an encryption flag. It is an **evidence-based assessment** proving in-scope data is protected according to **actual threat scenarios, states, and boundaries**, using proper algorithms/modes, sound nonce/AAD/integrity handling, secure key management, multi-hop TLS verification, controlled IAM and key lifecycles, restorable backups, and full accounting of downstream copies. Within **SECURITY_SECURITY_ASSURANCE**, encryption controls must connect to requirements, testing, audits, findings, remediation, retesting, and residual risk. **Conclusions are only credible when grounded in data flows, effective configurations, negative tests, key usage/recovery evidence, and explicitly stated scope and timeframe**; cryptography never replaces authorization, data processing purpose limits, or continuous risk management.
