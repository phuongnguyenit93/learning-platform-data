# Label-Based Encryption Policy

## Learning Objectives

After this lesson, learners can:

- Explain **label-based encryption policy**: how data classification labels map to encryption, key management, and enforcement verification requirements wherever data is processed.
- Distinguish **data encryption** from labeling, authorization, masking, tokenization, pseudonymization, collection minimization, and data deletion; understand the limits of each control.
- Design an encryption requirements matrix for data **at rest, in transit, and in use**, including files, events, logs, backups, exports, and test environments.
- Describe **envelope encryption** architecture and the roles of data encryption keys, key encryption keys, key management services, authorized decryption services, and policy metadata.
- Establish rules for handling missing, improperly downgraded, or conflicting labels, as well as labels lost during format conversion; prevent clients from self-declaring labels to weaken protection.
- Propose controls for **key usage permissions, key lifecycle, rotation, backup, recovery, monitoring, and exception handling** aligned with risk and approved policy.
- Analyze a shipping integration scenario to determine which fields require encryption, where plaintext is needed under permitted conditions, how to limit copies, and what enforcement evidence is required.

## 1. What Is a Label-Based Encryption Policy?

A **label-based encryption policy** is a set of rules that uses **trusted data classification labels** to determine **cryptographic protection requirements** across storage, transmission, processing, export, sharing, and recovery activities.

For example, an organization uses labels `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED`. A shipping table containing names, phone numbers, and delivery addresses may be classified by the Data Owner under policy as `RESTRICTED`. From that, the system may require **storage encryption, transport protection, centrally managed keys, decryption restricted to authorized services, and controls on exported copies**.

Labels state the **requirements**; encryption and key management are the **implementation mechanisms**. A `RESTRICTED` badge in the UI does not automatically encrypt content. Similarly, encrypted data can still be exposed if a service with decryption access exports data beyond its intended scope.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, label-based encryption policy complements inventory, labeling, and minimization. The goal is not to "encrypt everything so it can be kept indefinitely," but to **process only necessary data, apply appropriate encryption to copies genuinely needing retention, and protect both keys and locations where plaintext appears**.

> **Principle:** Labels must lead to **enforceable and verifiable** encryption policies; encryption does not replace access control, purpose limitation, retention limits, or data deletion.

### 1.1. Why Tie Encryption Policies to Classification?

Not all data shares the same value, risk, or usage requirements. For an asset, consider:

- **Content category:** contact details, indirect identifiers, business secrets, tokens, highly private data, or aggregated metrics.
- **Impact:** if read, modified, forged, made unavailable, or improperly shared, who is affected and how?
- **Purpose:** is the information used for delivery, reconciliation, incident handling, or analytics?
- **Storage and transit points:** databases, object storage, caches, queues, logs, vendors, backups, endpoints.
- **Who needs plaintext:** which service and in which business step genuinely needs to decrypt?
- **Lifecycle:** when does the data's purpose end, where must it be deleted, and is the key shared with other data?

A label-based policy provides **consistent protection requirements** across systems while preserving the ability to add contextual controls. It should not be designed as a rigid table where "each label maps to exactly one algorithm."

### 1.2. Data Labels Are Not Identical to Cryptographic Protection Levels

There may be a common baseline: **all production data is protected by appropriate encryption at rest and in transit**, including much data labeled `INTERNAL`. Higher labels may trigger **additional** requirements for key separation, decryption permissions, export controls, and evidence.

Thus, "`PUBLIC` does not need TLS" is a false conclusion: transport and systems still carry integrity, authentication, session protection, and other risks independent of content privacy level.

## 2. Distinguishing Encryption from Related Controls

| Control | Primary Purpose | What It Does Not Solve Alone |
|---|---|---|
| **Classification label** | Describes required protection level per policy | Does not automatically encrypt or block access |
| **Encryption** | Makes data unreadable without the appropriate key/decryption capability | Does not restrict how an already-authorized decryptor uses the data |
| **Authorization** | Decides which actor/service may perform actions on data | Does not protect content if a disk or unauthorized copy is exposed |
| **Masking** | Hides data in UI, reports, or response paths | Original data may still exist in source or other APIs |
| **Pseudonymization/tokenization** | Reduces direct identifier exposure via codes or tokens | Can be linked back; not inherently anonymization |
| **Data minimization** | Avoids collecting, sending, storing, or copying unneeded data | Does not protect retained data if other controls are missing |
| **Retention/deletion** | Limits lifespan and disposes of data when purpose ends or upon valid request | Does not protect data while still required |
| **Key management** | Governs key usage permissions, storage, rotation, revocation, and recovery | Cannot help if apps intentionally log plaintext or over-grant decrypt permissions |
| **Audit/monitoring** | Records and detects anomalous actions, proving controls | Does not prevent data reads if permissions and keys are misassigned |

**Example:** The delivery service is authorized to decrypt a recipient's phone number to contact them. If that service exports all other orders into a CSV outside its purpose, database encryption **cannot prevent** misuse after decryption. You must constrain accessible orders, returned fields, recipients, export permissions, retention, and copies.

### 2.1. At Which Boundary Does Encryption Protect Most Strongly?

Proper encryption reduces impact when an **encrypted data copy** is read by someone lacking the key. However, if an attacker compromises an application authorized to decrypt, or if data appears as plaintext in memory/logs, effectiveness drops significantly.

Therefore, state the **threat model**: are you defending against lost disks, unauthorized object reads, wiretapping, infrastructure admin access, stolen backups, or an authorized service misusing data? You cannot assess "encrypted" without stating the trust boundaries.

## 3. Label-Based Encryption Policy Matrix

The matrix below is a **training example**. Specific label names and requirements must be approved by the organization based on technical capability, risk, contracts, and applicable obligations. Baseline production encryption may be mandatory at all levels.

| Illustrative Internal Label | Storage (*at rest*) | Transit (*in transit*) | Keys and Key Usage Permissions | Additional Controls |
|---|---|---|---|---|
| `PUBLIC` | Appropriate baseline protection; do not infer encryption exemption | Authenticated/protected connection per applicable platform standard | Platform keys if applicable, minimal admin rights | Verify integrity and published scope |
| `INTERNAL` | Production storage encryption per baseline | Protected transit between components | Service-scoped key management and permissions | Control exports, logs, and retention |
| `CONFIDENTIAL` | Baseline + evaluate storage region, key scope, and copies | Encrypted transit to authorized systems and recipients | Segregated decryption rights, key-use monitoring | Granular authorization, field reduction, restore testing |
| `RESTRICTED` | Baseline + evaluate application/field-level encryption, key separation, and storage boundaries per threat model | Protected transit and end-to-end authentication, review external boundaries | Strictly managed keys, least privilege, change control, monitoring/recovery | Limit plaintext locations, restrict exports, masking, purpose-aligned short retention when appropriate |

Do not claim that `RESTRICTED` **always** mandates per-column encryption in every database. Field-level encryption carries complexity and operational risk and may be unnecessary if the threat model is adequately addressed by other layers. Conversely, a `CONFIDENTIAL` field may require application/field encryption when circumstances warrant it.

### 3.1. Policies Should Describe Requirements, Not Just Algorithm Names

Instead of writing "`RESTRICTED = AES`", an actionable policy should specify:

1. Target scope: field, dataset, object, event, file, or entire system.
2. Purpose and security properties required: confidentiality, integrity, anti-tampering, channel authentication.
3. Where encryption must apply: storage, transit, copying, and export.
4. Organization-approved cryptographic mechanisms or profiles, plus criteria for updating when algorithms weaken.
5. Key management system, key scope hierarchy, roles permitted to use keys, and grant procedures.
6. Where applications may decrypt, where plaintext goes, and how long it persists.
7. Key backup, recovery, rotation, revocation, and incident handling requirements.
8. Evidence, owner, status, and time-bounded exceptions.

Never invent custom cryptography. Choose approved libraries, services, and configurations; technical specifics must follow verified standards and documentation for the platform in use.

### 3.2. Constraints That Should Not Be Lowered by Label

Certain baselines must apply **regardless of label**, such as protecting management interfaces, authenticating services, excluding secrets from logs, least privilege on KMS, and patching vulnerabilities. Never use "public data" as an excuse to send credentials, session tokens, or internal metadata over unprotected connections.

## 4. Three Data States: At Rest, In Transit, In Use

| State | Examples | Common Protections | Limitations |
|---|---|---|---|
| **At rest** | Database rows, objects, files, backups, snapshots | TDE/disk encryption, object storage encryption, application/field encryption | Authorized users/apps can still read or decrypt data |
| **In transit** | APIs, message brokers, replication, partner exchanges | Properly configured TLS, peer authentication, mTLS where appropriate, message protection | After TLS terminates, data may be plaintext at proxies or receiving services |
| **In use** | Data in service memory, order workers, query results | Minimize plaintext, need-based authorization, runtime hardening, safe buffer handling | Most applications must decrypt to process; at-rest/TLS encryption does not protect all memory |

A request may travel from a browser through a gateway, API, database, queue, and partner. Every **TLS termination point**, serialization, cache, log, background job, or export is a place where data state and protection level must be identified.

### 4.1. Why At-Rest Encryption Is Not Enough

Disk encryption on a database does not stop a valid `SELECT` query from an application account. If that account is abused or an endpoint returns excessive fields, data can leave in plaintext.

Application- or field-level encryption can help isolate data from certain infrastructure roles, but services permitted to decrypt must still be constrained by purpose, record, and field. Never claim "database encrypted" means all protection requirements are complete.

### 4.2. Why TLS Is Not Enough

TLS protects the channel between two properly connected endpoints. Once data reaches the receiving service, it may be written to logs, temporary files, queues, or forwarded to third parties. **Every hop** must be traced, especially at gateways, service meshes, proxies, load balancers, and collectors.

For sensitive data, integration contracts should specify **authorized recipients**, which endpoints handle plaintext, forwarding rules, and storage rules. Transport encryption does not itself establish valid processing conditions.

### 4.3. Data "In Use" Cannot Always Remain Encrypted

An analytics algorithm or delivery service may need plaintext to compute or render functionality properly. Technologies for protecting data during computation carry distinct properties and constraints; do not assume every workload can adopt them immediately.

In typical architectures, reduce risk by **narrowing decryption scope**: only required services, only required fields and records, only when needed, without logging plaintext or creating out-of-purpose caches or exports.

## 5. Choosing Encryption Layers by Label and Threat Model

### 5.1. Disk, Volume, and Database Encryption

**Volume/disk encryption** protects data on storage media when access to the corresponding keys is unavailable. **Transparent Data Encryption (TDE)** protects database files at the layer supported by the vendor.

The advantage is broad coverage with minimal application changes. The limitation is that an authorized database or process can still serve plaintext via valid queries; additionally, backups, dumps, replication, or logs may require separate configuration.

### 5.2. Object and File Encryption

For object storage, **server-side encryption** or **client-side encryption** can be chosen based on the threat model. Label-linked policy should define buckets, object metadata, storage regions, keys used, download/decryption rights, and copy retention.

Do not assume an object encrypted in a source bucket will **preserve its encryption settings, key permissions, and labels** when copied to another bucket, exported, emailed, or downloaded to a device. Verify along actual paths.

### 5.3. Application-Level or Field-Level Encryption

Encrypting fields before writing to a database reduces the chance that someone reading raw storage sees plaintext, and can strengthen permission separation across applications. However, it affects:

- Querying, searching, sorting, indexing, and reconciliation.
- Data validation mechanisms and tamper detection.
- Migrations, schema changes, and serialization.
- Rotating/re-encrypting historical data.
- Backups, recovery, and key service availability.
- Limiting decryption in logging, analytics, and exports.

Do not invent custom encryption modes just to "keep data queryable." Approaches like deterministic encryption or separate lookup indexes can leak equality relationships, frequencies, or metadata; they require threat-model assessment and approval.

### 5.4. Message or Payload Encryption

A queue may protect data at rest and in transit, yet consumers authorized to read the queue receive plaintext after broker decryption. Where protection across trust domains is needed, producer-side payload encryption for approved consumers can be considered, though it increases complexity around keys, retries, DLQs, and error observability.

Check: **who needs plaintext**, which metadata headers must remain readable for routing, which secrets must never be placed in headers, and how message origin is authenticated. Do not treat "queue encryption enabled" as sufficient if many consumers or replay systems hold broad permissions.

## 6. Envelope Encryption and Separation of Key Responsibilities

**Envelope encryption** is a common pattern in which data is encrypted with a **Data Encryption Key (DEK)**, and the DEK is protected by another key—typically a **Key Encryption Key (KEK)**—managed by a KMS or HSM according to service and policy.

```mermaid
flowchart LR
    O[Data Owner approves label] --> R[(Classification Registry)]
    R --> P[Policy Decision]
    A[Authorized Producer] --> P
    P -->|Policy, key scope| K[Key Management Service]
    K -->|Key operation/DEK via approved mechanism| A
    A -->|Encrypt with approved library| C[(Ciphertext + encrypted DEK + metadata)]
    B[Authorized Consumer] --> P
    P -->|Access decision| K
    C --> B
    K -->|Unwrap/decrypt permission| B
    B -->|Needed plaintext only| U[Business Operation]
```

This diagram is conceptual: it does not depict protocol details, call counts, memory regions, or how a specific provider handles DEKs. Implementations should use libraries or SDKs offering proper **authenticated encryption** and provider-supported envelope mechanisms, rather than assembling untested primitives manually.

### 6.1. DEK, KEK, and Key Reference

- **DEK:** key used to encrypt an object, group of objects, or data scope by design.
- **KEK:** key protecting/wrapping DEKs; typically managed in a KMS/HSM with separate policies and audits.
- **Key ID/reference:** reference to the key used, often stored in metadata to decrypt with the correct version.
- **Encryption context/AAD:** authenticated data bound to ciphertext when supported; can bind verified attributes such as tenant, asset ID, or purpose/version.

Never store **plaintext DEKs, plaintext KEKs, secrets, or decryption tokens** in metadata, logs, or external files. Key IDs and encryption context can also reveal organizational structure if exposed publicly, so restrict access appropriately.

### 6.2. How Should Labels Affect Key Scope?

Policy may specify:

- Lower-tier data uses platform keys scoped to a service or storage boundary where appropriate.
- `CONFIDENTIAL` data requires key-scope separation by system or business domain.
- `RESTRICTED` data may require separation by tenant, asset type, partner group, or purpose, depending on threat model and operational manageability.
- A service may only use required keys; system key access does not imply permission to read every record.
- Recovery workflows must have governed key access, rather than creating an uncontrolled "decrypt all" account.

**There is no universal rule that "every record must have its own KMS key" across all environments.** Excessive keys increase cost, latency, recovery burden, and misconfiguration probability. Choose key scope based on isolation needs and operational capability.

### 6.3. Binding Labels into Authenticated Metadata

Metadata can be recorded as:

```yaml
asset_id: orders.shipping_details
classification: RESTRICTED
classification_policy_version: classification-v1
encryption_policy_ref: encryption-policy-v2
encryption_profile: sensitive-field-protection
key_ref: kms-key-scope-shipping
ciphertext_format_version: 2
label_verification_state: verified
```

This example only illustrates **identifiers and references**. You must protect authenticity or verify the metadata source, because if a client alters the label from `RESTRICTED` to `PUBLIC` and resubmits it, the system must not bypass protection.

If labels/asset IDs are used as **associated data**, ensure values needed for decryption are reproducible and versioned rather than changing arbitrarily when assets are renamed. Label or policy changes require migration workflows—not overwriting metadata and rendering ciphertext undecryptable.

### 6.4. Rotation Is Not Equivalent to Full Re-Encryption

Distinguish between:

- **KEK version change/wrapping key rotation:** depending on the mechanism, may re-wrap DEKs without decrypting/re-encrypting all data content.
- **DEK change/data re-encryption:** may require reading, decrypting with the old key, re-encrypting under the new key, and updating metadata.
- **Revoking/disabling key usage permissions:** prevents new operations but does not revoke plaintext or keys previously cached or exported.
- **Suspected key compromise handling:** assess ciphertext scope, authorized principals, access feasibility, copies, and appropriate remediation steps.

Do not claim "rotation has protected all historical data" without verifying the exact mechanism and key version lifecycle.

## 7. Enforcement: How Do Labels Become Encryption Decisions?

An enforcement model must distinguish **label source**, **policy decision**, and **policy enforcement**.

```mermaid
flowchart TD
    D[Asset / Field / Object] --> M[Lookup trusted label]
    M --> V{Label valid and current?}
    V -->|No| R[Conservative fallback, review required]
    V -->|Yes| P[Resolve encryption policy]
    P --> C{Operation / context}
    C -->|Write| W[Select encryption profile before storing]
    C -->|Read| Q[Verify permissions, purpose, decrypt if allowed]
    C -->|Export| E[Reduce fields, protect output and recipient]
    C -->|Transform| T[Re-evaluate derived set and propagation]
    W --> A[(Safe metadata audit)]
    Q --> A
    E --> A
    T --> A
```

### 7.1. Label Sources Must Be Trusted

Do not let a request declare `classification=PUBLIC` to bypass encryption. Trusted sources can be a classification registry, approved asset metadata, or verified producer attributes. During conversions, verify provenance and version.

If a system reads labels from object storage tags, check who has permission to **modify tags**. If a principal allowed to upload can also strip labels to retrieve data under a lower policy, tagging is no longer a trust boundary.

### 7.2. Decision Parameters Go Beyond the Label

A complete decision may evaluate:

| Parameter | Question |
|---|---|
| `classification` | What protection level does the data require? |
| `data_category` | Does it contain personal data, financial data, secrets, or special categories? |
| `asset_id`, `field_id` | Which exact object and where is it located? |
| `environment` | Production, staging, backup, or archive? |
| `operation` | Write, read, export, replicate, backup, restore, or delete? |
| `purpose_id` | For which purpose is the data processed? |
| `identity/role` | Which service or user acts, and are they authorized in scope? |
| `destination/recipient` | Is data moving to another region or partner? |
| `policy_version` | Which rules are active, and is migration needed? |
| `exception_state` | Is there a valid, active exception with compensating controls? |

Labels may establish a **minimum baseline of controls**, while specific risk or legal conditions require more. Policies must not assume data with the same label can always be shared or decrypted identically.

### 7.3. Policy for Missing and Conflicting Labels

Cases to handle: `UNLABELED`, `STALE`, label mismatch between registry and file, newly joined datasets, missing event headers, or object copies that dropped tags.

For operations that could expose data, apply a **conservative default protection**, block out-of-scope export, or route to review; however, fallback policies must be designed to avoid unnecessarily disrupting essential operations. Every exception must have an owner, scope, and expiration.

**Never define "if label lookup fails, treat as PUBLIC and decrypt unrestricted."**

## 8. Sample Policy: Mapping Labels to Encryption Profiles

The example below is **hypothetical policy metadata**, not a ready-to-use configuration for a specific provider or legal standard. It illustrates mapping principles only.

```yaml
policy_id: encryption-by-classification
policy_version: 2
owner: security-architecture
status: example_only

baseline:
  production_storage_encryption: required
  authenticated_transport: required
  access_control: required
  secrets_in_logs: prohibited
  key_material_in_application_config: prohibited

profiles:
  standard:
    storage: managed_encryption
    transport: approved_secure_channel
    key_scope: service_or_storage_boundary
    audit_key_use: baseline
  sensitive:
    storage: managed_encryption
    field_encryption_review: required_by_threat_model
    transport: approved_secure_channel
    key_scope: separate_business_domain
    audit_key_use: elevated
  highly_sensitive:
    storage: managed_encryption
    field_encryption_review: mandatory_assessment
    transport: approved_secure_channel
    key_scope: restricted_authorized_workload
    audit_key_use: elevated
    plaintext_export: explicit_approval_required

label_mapping:
  PUBLIC: standard
  INTERNAL: standard
  CONFIDENTIAL: sensitive
  RESTRICTED: highly_sensitive

on_missing_or_unverified_label:
  high_risk_export: deny_pending_review
  ordinary_write: apply_approved_conservative_profile
  alert_owner: true

review_triggers:
  - added_sensitive_field
  - new_recipient
  - new_data_store
  - new_export_path
  - key_scope_change
  - classification_change
  - cryptography_profile_change
```

This policy **does not contain sufficient algorithm/configuration details for immediate deployment**. Names like `managed_encryption` or `approved_secure_channel` must map to verified platforms and cryptographic profiles maintained by the responsible team. `status: example_only` emphasizes this is not an active policy.

### 8.1. Policy Orchestration Pseudocode

```text
onPersist(asset, data, actor, context):
    trustedLabel = classificationRegistry.lookup(asset.id)
    profile = encryptionPolicy.resolve(trustedLabel, context)
    authorization.require(actor, "write", asset, context.purpose)
    encrypted = approvedEncryptionService.encrypt(data, profile, context)
    storage.write(asset, encrypted)
    audit.writeMetadataOnly(asset.id, profile.id, outcome)

onExport(asset, actor, purpose, destination):
    authorization.require(actor, "export", asset, purpose)
    trustedLabel = classificationRegistry.lookup(asset.id)
    rules = policy.resolveExport(trustedLabel, destination, purpose)
    fields = purposeRegistry.minimumApprovedFields(purpose, destination)
    result = dataService.readApprovedFields(asset, fields)
    protectedCopy = exportProtection.apply(result, rules)
    exportService.deliver(protectedCopy, destination)
    audit.writeMetadataOnly(asset.id, destination.id, outcome)
```

This snippet is **pseudocode showing control ordering**, not real cryptographic or API implementation. Systems with transactions or asynchronous access must handle races, policy versions, timeouts, service authentication, error handling, and auditing so plaintext is never inadvertently leaked.

**Note:** `approvedEncryptionService.encrypt` must use a mechanism certified/approved for the context—it does not mean calling any ad-hoc custom function named "encrypt".

## 9. Decryption Permissions: Key Access Is Not Data Access

A crucial principle is that **permission to read ciphertext, permission to call decrypt, and permission to read business data are distinct permissions**.

### 9.1. A Valid Decryption Flow Requires Multiple Conditions

Suppose the Shipping Service needs to read the recipient's phone and address for **an order currently in delivery**. A design may require:

1. The service's workload identity is properly authenticated.
2. The operation serves an approved delivery purpose.
3. The service is authorized to read **that specific order**, not the entire table.
4. The service is authorized for the appropriate key scope.
5. Only required fields are decrypted and included in the response.
6. Plaintext is not written to logs/traces unnecessarily; event exports follow separate policy.
7. Key usage and access are recorded using **minimal metadata**.

A KMS policy granting `Decrypt` to a workload is a **necessary but insufficient condition** for allowing the application to read every record. Conversely, enforcing authorization only in the application without protecting keys may allow an infrastructure account to invoke the key unexpectedly.

### 9.2. Separation of Roles and Responsibilities

| Role | Permissions to Consider | Should Not Receive by Default |
|---|---|---|
| Data Owner | Decide purpose/labels, view control status | Access to retrieve DEKs or read all plaintext |
| Security/Key Administrator | Manage policies, monitor key lifecycle | Automatically read business data of all customers |
| Application Service | Use keys within permitted workflow scope | Share one key across all tenants and all purposes |
| SRE/Infrastructure | Operate infrastructure and approved recovery | Decrypt customer data simply due to storage admin rights |
| Auditor/Governance | View appropriate policy/usage evidence | View raw secrets or plaintext |
| Export Worker | Protect exports per recipient and field | Decrypt entire table and write CSV to shared folder |
| Vendor/Partner | Receive minimal data per agreement | Use internal keys or access organization KMS by default |

Actual permissions depend on architecture and chosen KMS service. The goal is **least privilege, separation of duties, and auditability**.

### 9.3. Do Not Casually Write Key Secrets to Environment Variables or Logs

Systems often require configuration to reach a KMS, but **plaintext key material must not be embedded in source control, images, tickets, logs, or easily copied config files**. Prefer workload identity mechanisms and proper secrets management. Also review debug dumps, exception messages, APM baggage, and crash reports.

## 10. Key Lifecycle: Creation, Use, Rotation, Revocation, and Recovery

Encryption keys have their own lifecycle. A label-based policy is incomplete if it merely states "encrypt at rest" without explaining **who manages keys, how long keys stay valid, and what happens to data if a key is lost**.

### 10.1. Key Governance Workflow

1. **Provisioning:** choose key scope, owner, purpose, and usage policy; create via approved service/method.
2. **Operations:** grant least privilege to workloads, inspect encrypt/decrypt/unwrap calls, and restrict admin tooling.
3. **Monitoring:** record key use, permission changes, sensitive operations, and anomalies without logging key plaintext.
4. **Rotation/renewal:** review rotation schedules, handling of old DEKs, key versions, and compatibility with historical data.
5. **Revocation or blocking:** incident response procedures when permissions or keys are compromised, weighing service impact.
6. **Backup and recovery:** ensure recoverable data has an **authorized key recovery path**, without creating an uncontrolled secret key copy.
7. **End of lifecycle:** destroy/delete keys and ciphertext per policy; check for other data sharing the key before disabling.

### 10.2. What Happens When KMS Is Unavailable?

If a service depends on KMS to decrypt orders in production, a KMS outage can impact availability. Security must be balanced with resilience:

- Define SLOs, retry/backoff, timeouts, and key caching mechanisms based on service capabilities and risk analysis.
- Do not automatically downgrade encryption requirements or write plaintext to disk when KMS fails.
- Design explicit failure modes: reject sensitive operations, reroute processing, or use pre-approved fallback mechanisms.
- Test recovery of services, permissions, and keys after incidents.
- Maintain runbooks for rotation, safe rollback, key compromise, and storage recovery.

**Do not default to "fail open"** in decryption scenarios. A system may keep non-sensitive features operating, but plaintext access must adhere to policy and the threat model.

### 10.3. Cryptographic Erasure Is Not the Default Answer

**Cryptographic erasure** generally refers to rendering encrypted data undecryptable by destroying or revoking availability of the relevant key. It can be useful in certain architectures, provided you verify:

- Are all related copies actually ciphertext under the key scope to be destroyed?
- Does plaintext exist in caches, logs, exports, memory, snapshots, or recipients?
- Is the key shared with other data that still must be retained?
- Are any key backups, key versions, wrapped DEKs, or recovery copies still usable?
- Do retention obligations or recovery requirements prohibit destroying the key?

**Never claim "data is completely deleted" solely because a key was disabled** without verifying where plaintext or other keys persist. Cryptographic erasure does not automatically replace standard deletion workflows.

## 11. Labels and Encryption Across the Data Map: Do Not Miss Copies

A system might properly encrypt its primary database while creating less controlled copies in exports, logs, caches, queues, analytics stores, or test environments.

```mermaid
flowchart TD
    I[Inventory + Classification] --> P[Encryption Policy]
    P --> D[(Database / Object Store)]
    D --> A[Business API / Worker]
    A -->|Plaintext only when needed| B[Business Operation]
    A --> Q[(Queue / Retry / DLQ)]
    A --> L[(Log / Trace)]
    D --> X[Export / BI / Analytics]
    D --> S[(Snapshot / Backup)]
    D --> T[Staging / Test]
    X --> V[Vendor / External Recipient]
    Q --> C[Consumer Services]
    P -.-> Q
    P -.-> L
    P -.-> X
    P -.-> S
    P -.-> T
```

Dotted lines indicate **protection evaluation requirements**, not that one key is shared across all locations. Each location must specify data category, classification, actual fields/records received, key scope, who may decrypt, retention, and owner.

### 11.1. Logs and Traces

**Logs must not become a backup plaintext store.** Before decrypting or outputting data, check where logs could capture:

- Raw requests/responses or exceptions containing customer objects.
- SQL parameters, URL queries, auth headers, and tokens.
- Tracing attributes, baggage, or bodies captured automatically by SDKs.
- Information from key services, decrypt errors, key material, or sensitive ciphertext.

For operational logs, use request references and error codes instead of contact details. Check **happy paths, error paths, timeouts, retries, and exception handlers**. Log encryption at rest does not justify logging excessive data.

### 11.2. Caches and Search Indexes

Caches may hold plaintext for performance, weakening the benefit of database at-rest encryption. Search indexes may require querying decrypted attributes. Before choosing a solution, ask:

- Must identifiers be cached/indexed, or are references enough?
- Can values be masked, tokenized, or reduced in precision?
- Does the cache have appropriate TTL, permissions, encryption, and invalidation on update/delete?
- Could search queries allow unauthorized users to discover information?
- Do index/replica/backup copies have separate keys and retention?

Do not assume a field encrypted at source **remains encrypted in every index and temporary file**.

### 11.3. Message Brokers, Retries, and DLQs

Payloads may be encrypted by broker storage and transport, yet you still must define **which consumers can read**, how long messages stay in retry/DLQ, and when they are decrypted for processing.

If headers carry labels, tenant IDs, or key references, authenticate sources and prevent metadata tampering. On transformations or replays, check current label/policy versions to avoid decryption by unauthorized consumers.

### 11.4. Exports and Third Parties

When exporting `RESTRICTED` data to a shipping partner:

1. Identify the purpose and approved field set.
2. Enforce permissions by order, recipient, and purpose.
3. Decrypt only needed fields when assembling the payload.
4. Transfer over a protected channel with recipient authentication.
5. Clarify who holds keys after delivery if the file is encrypted for the recipient.
6. Record owner, lifecycle, recipient, and copy deletion/tracking mechanisms.
7. Avoid storing temporary plaintext files in overly permissive folders or internal emails.

Do not hand over **internal KMS keys** to a partner just so they can decrypt a file. Design data-exchange protection and separate key governance aligned with agreements and suitable tooling.

### 11.5. Backup and Restore

Encrypted backups without proper key recovery permissions may become **unrecoverable**. Conversely, keeping an uncontrolled spare key is a major risk.

Backup requirements include: storage location, labels, key scope, who may restore/decrypt, retention, versioning, restore testing, and handling expired or legitimately deleted data after restoring an older snapshot.

An encrypted backup sits outside normal business flows, yet **must not be omitted from inventory and data maps**.

### 11.6. Staging and Test Data

Encrypted production databases do not guarantee equivalent protection when copied to staging. First ask **whether synthetic data can be used**. If transformed subsets or real data must be used under exception, assess permissions, key scope, linkability, retention, and deletion mechanisms.

Do not reuse one production key set across all environments by default. Separate environments and decryption rights to limit blast radius if test accounts or dev environments are compromised.

## 12. Connecting Encryption with Minimization, Masking, Retention, and Deletion

### 12.1. Do Not Collect Excess Data and Encrypt It to Feel "Safe"

Suppose delivery only requires name, phone, and address. If a form also collects date of birth, marketing preferences, and browsing history, encrypting all fields **does not make them necessary for delivery**.

The proper order of thinking is:

1. Identify purpose and processing conditions to evaluate.
2. Select minimal fields and record scope.
3. Identify recipients and usage duration.
4. Label the dataset genuinely needed.
5. Apply appropriate encryption, permissions, and masking.
6. Manage copies, retention, and evidenced deletion.

### 12.2. Mask Before Sending Data to UI

For customer support, an API can return only a masked phone number and order status, instead of decrypting the full record and sending it to the frontend to hide with CSS/JavaScript. Ensure authorization runs on the server and excess data is absent from responses and client caches.

Database field encryption does not replace **field projection**, and masking does not replace source encryption where needed.

### 12.3. Retention Is Not Just Key Retention Duration

A single record may reach deletion due date per its purpose while the key is still used to decrypt many other records. Therefore, deletion must be designed at storage and copies—do not treat key rotation schedules as data retention.

Similarly, destroying a key without controls may render data still required under valid obligations **inaccessible**, creating availability and legal risks. Distinguish retention policy, data deletion, key lifecycle, and disaster recovery.

### 12.4. When Data Is Restored from Backup

Data deleted or expired in primary storage can reappear when restoring an older snapshot. Restore procedures must account for deletion requests or permission changes occurring after the backup timestamp, reapplying policies before returning restored data to normal service.

A properly encrypted backup does not guarantee the data inside **is still permitted to be kept or used**.

## 13. End-to-End Example: Delivery Application

A commerce platform manages `orders.shipping_details` with `shipment_id`, `recipient_name`, `recipient_phone`, `delivery_address`, and `shipment_status`. Users want to track delivery progress; the Shipping Worker needs to send required details to a partner; BI needs regional order counts.

### 13.1. Defining Purpose, Labels, and Scope

**Sample purpose statement:** "Use recipient details and active order information to coordinate shipping, contact recipients during delivery, and update delivery status."

A **hypothetical** internal policy might evaluate:

| Asset/Field | Content and Review Needs | Illustrative Encryption and Control Policy |
|---|---|---|
| `recipient_phone`, `delivery_address` | Personal data used for delivery; restricted label per policy | Storage encryption, evaluate field encryption; service decrypts per order and purpose |
| `recipient_name` | Relates to recipient | Appropriate protection; include in payloads only when needed |
| `shipment_id` | Reference ID linkable to an individual | Do not treat as public by default; control mapping permissions |
| `shipment_status` | Delivery status; can be sensitive when tied to an individual | API checks per-order permissions; do not judge solely by field name |
| `shipping.dispatch_event` | Payload sent to queue and vendor | Protect channel/storage, limit consumers; avoid copying raw profile |
| `shipping_error_log` | Request reference, error code | Do not log phone, address, or key material |
| `shipping_export.csv` | Multi-order file sent to recipient | Field-minimized, export permissions, exchange encryption per integration and lifecycle |
| `shipping_metrics` | Aggregated order counts | Re-evaluate identifiability; baseline protection per environment |
| `orders_backup` | Snapshot containing source data | Appropriate encryption, key recovery, restore permissions, post-restore retention/deletion |

**No legal conclusions or fixed label thresholds** should be inferred from this table. Decisions on field encryption, key scope, retention periods, and partner access must rely on the threat model and approved policy.

### 13.2. An Error-Prone Design

A team enables database TDE and encrypts all backups, then grants a service broad decryption rights to export the customer table. The export API does not filter by order, and staff with dashboard access can download every address.

**Analysis:** TDE mitigates certain storage-layer compromise scenarios but **does not prevent over-privileged application access**. Technically valid key usage can still serve unauthorized actions.

**Remediation:** verify actor, purpose, and order scope on the server; minimize fields and narrow decryption permissions; protect export files and recipients; write audit metadata; update the data map; apply retention and deletion workflows. If excess data was already logged or copied, remediate historical copies per policy.

### 13.3. Role-by-Role Check

| Role | Needs to Know / Do | Should Not Be Permitted by Default |
|---|---|---|
| Support Agent | View order status and masked contact when needed | Download delivery details of all customers |
| Shipping Worker | Decrypt fields required for active delivery, send to valid vendor | Decrypt data for marketing purposes |
| BI Analyst | View appropriately aggregated metrics | Use keys to access raw source records |
| SRE | Monitor errors and resilience, operate infrastructure per role | View all plaintext simply due to DB admin rights |
| Key Administrator | Manage KMS/key lifecycle per procedure | Unilaterally read customer content |
| Vendor | Receive exact fields for agreed purpose | Receive internal keys or access source datasets |

## 14. Evaluating Exceptions and Special Scenarios

### 14.1. Legacy Systems Not Supporting Field-Level Encryption

If the threat model calls for protection that a legacy system cannot support, create an exception record: asset, label, impact, technical constraint, compensating controls, expiration, owner, authorized approver, and remediation plan.

Do not use "legacy system" as a blanket exemption from all requirements. You may need tighter permissions, reduced stored data, environment separation, protected access paths, and tracked remediation deadlines.

### 14.2. Searching Over Encrypted Data

A service wants to look up records by email or phone while data is stored as ciphertext. Do not default to a weaker encryption mode or use raw hashes of predictable inputs and treat them as anonymous.

Consider workflow redesign, searching via an authorized service, protected dedicated indexes, managed tokenization, or vetted solutions. Each option carries trade-offs in leakage, cost, and auditability; evaluate against the threat model.

### 14.3. Sharing Externally Without Sharing Keys

When a partner needs plaintext for delivery, not every scenario requires giving the partner permission to decrypt the organization's stored data. You can transmit a **minimal payload** over a secure channel and govern recipient obligations, instead of granting internal KMS permissions.

Where encrypted file exchange is required, establish recipient authentication, proper key distribution/recovery, rotation, and access revocation—never place keys alongside the email or file without controls.

### 14.4. Upgrading/Downgrading Labels After Encryption

When a dataset changes from `CONFIDENTIAL` to `RESTRICTED`, do not just edit the badge. Evaluate:

- Is the current profile still sufficient?
- Must key scope change or data be re-encrypted?
- Are old copies, caches, backups, and exports still under the prior policy?
- Which clients/services hold decryption rights and need narrowing?
- How must obligations, handling, or restrictions be updated for externally shared data?
- Does data remain recoverable after conversion?

Downgrading labels requires even stricter explicit approval; never decrypt broadly or drop encryption simply because a tool suggests a lower label.

## 15. Verification and Evidence for Label-Based Encryption Policy

### 15.1. Design-Level Evidence

- Mapping from labels to profiles and policy versions.
- Complete asset/data map, including where ciphertext, plaintext, and copies reside.
- Threat model and rationale for choosing storage, application, or field encryption.
- Inventory of key scopes, owners, and encrypt/decrypt/unwrap permissions.
- Procedures for rotation, recovery, compromise, retention, deletion, and exceptions.

### 15.2. Technical Verification

| Check | Scenario | Expected Outcome |
|---|---|---|
| **Label-policy resolution** | New `RESTRICTED` asset written | Correct policy version and profile selected from trusted label source |
| **Client spoofing** | Client sends `classification=PUBLIC` | Does not weaken encryption or bypass authorization |
| **Missing/stale label** | Catalog failure or label conflict | Policy-defined fallback; does not open exports/plaintext |
| **At-rest coverage** | Database, object, backup, replica | Appropriate encryption on relevant stores; no missed temp files |
| **In-transit coverage** | API/gateway/broker/vendor | Connection authentication and protection across hops per design |
| **Unauthorized decrypt** | Workload/role lacking decrypt rights | Denied; safe metadata audit recorded |
| **Record-level access** | Service holds key but requests out-of-scope order | Denied by business authorization |
| **Export** | Exporting restricted file | Required fields and records only, recipient protection and TTL |
| **Log/error path** | Error, timeout, retry, decrypt failure | No plaintext, tokens, key material, or excess payloads exposed |
| **Key rotation** | Key version change/rewrap/re-encrypt | Valid data remains readable per permissions; old data handled properly |
| **KMS outage** | Key service unavailable | Does not fail back to writing plaintext; tested failure behavior |
| **Backup restore** | Restoring snapshot and keys | Recoverable when authorized; post-restore permissions/lifecycle/deletion accurate |
| **Staging** | Copying data or test fixtures | Prefer synthetic data; no uncontrolled production keys |
| **Label upgrade/downgrade** | Changing classification | Policy, key scope, permissions, and copies re-reviewed |

Never glance at an "Encrypted" icon in a console and conclude end-to-end protection is complete. Document **asset scope, environment, versions, test methods, and exceptions**.

### 15.3. Monitoring Post-Release Drift

Changes that can invalidate policy:

- Adding sensitive fields, new datasets, or joining with other sources.
- Adding object buckets, caches, search indexes, log collectors, backups, or recipients.
- Changing key/IAM policies, workload identities, service accounts, or vendors.
- Upgrading crypto libraries, SDKs, or TLS/KMS settings.
- Changing classification policies, labels, or versions.
- Adding export paths, reports, tests, or migrations.
- Changing retention, deletion requests, or backup restoration procedures.

Registry data can be automatically reconciled against infrastructure configs, schemas, and test results; however, **automated detection is only a signal**, not a substitute for owner review and edge-case testing.

## 16. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| "`RESTRICTED` is an encryption algorithm." | Unclear protection layer, keys, and enforcement scope | Define explicit profiles and threat model |
| "`PUBLIC` needs no TLS." | Ignores session protection, auth, and integrity | Maintain environment-wide baseline |
| "Enabling TDE makes the system safe against API abuse." | Authorized services can still return out-of-scope plaintext | Record/field/purpose-based authorization |
| "Encryption replaces minimization." | Unnecessary data still collected and stored | Remove fields and reduce copies before encrypting |
| "Key holders can view all data." | Loss of duty separation, overly broad access | Separate key permission from business authorization |
| "Use whatever label the client sends." | Policy can be downgraded via forged metadata | Look up labels from trusted, authenticated sources |
| "Missing labels mean PUBLIC." | Unclassified data may be handled too permissively | Conservative fallback, review, and alerts |
| "Encryption at rest protects plaintext logs." | Plaintext still spreads through pipelines | Stop logging excess data; protect logs separately |
| "Key rotation changes all ciphertext." | Historical data may remain under old versions | Distinguish rewrap, re-encrypt, and revoke |
| "Destroying a KMS key deletes all data." | Plaintext, caches, exports, key backups, or shared keys remain | Inventory, key scope, and deletion verification |
| "Encrypted backups need no restore tests." | Lost keys can render data unrecoverable | Controlled key recovery/restore testing |
| "Field encryption solves all search needs." | May leak relationships or break queries | Evaluate search architecture and trade-offs |
| "Downloaded CSVs preserve labels and key policies." | Files lose metadata or sit broadly accessible in plaintext | Govern exports and recipients, map copies |
| "Staging is safe because it's on the internal network." | Production data/keys exposed in test environments | Synthetic data, separate environments and permissions |
| "Higher labels mean longer retention." | Accumulated data increases exposure risk | Retention by purpose/obligation, not label alone |

## 17. Lab Exercise: Designing an Encryption Policy for a Delivery Service

**Context:** A commerce platform stores recipient data in Order DB, sends delivery tasks via a queue to Shipping Worker, centralizes logs, feeds metrics to BI, backs up databases, and sends selected fields to a partner. Security approved the `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` taxonomy; the shipping table has a proposed restricted label, with open debate on whether per-field encryption is needed.

### 17.1. Requirements

1. Write a **brief threat model** for recipient phone and address fields, specifying risks of storage loss, backup exposure, service abuse, unauthorized CSV export, or log leakage.
2. Build a table mapping **asset/field -> label -> at-rest/in-transit/in-use state -> key scope -> authorized decryptors -> retention/deletion**.
3. Propose a **general encryption baseline** and extra controls for `CONFIDENTIAL`/`RESTRICTED` assets without asserting one mandatory algorithm.
4. Explain the difference between TDE and field encryption: what boundary does each protect, and what limits remain?
5. Diagram the flow from Order DB through API, queue, Shipping Worker, partner, logs, BI, backup, and staging; mark where plaintext can appear.
6. Define service and KMS permissions: who encrypts, who decrypts, who sees metadata only, who exports; explain how to stop a key-holding service from reading out-of-scope orders.
7. Propose handling for label lookup failure, KMS unavailability, and client label-downgrade attempts.
8. Present a rotation/restore plan, plus why a shared key should not be destroyed just to delete one order.
9. Propose how to restrict fields sent to partners, prevent plaintext in logs, and replace production dumps with synthetic test data.
10. List at least **six verification tests** covering policy mapping, decrypt permissions, at rest, in transit, logs, backups, and exports.

### 17.2. Solution Guidance

A condensed decision table:

| Asset | Policy to Evaluate | Where Plaintext Can Appear | Evidence |
|---|---|---|---|
| `orders.shipping_details` | Storage encryption; evaluate field encryption and key isolation per threat model | Authorized field-access services | Config, key permissions, record-level access tests |
| `shipping.dispatch_event` | Queue and connection protection, consumer limits, minimal payload | Producer/consumer during processing | Contract tests, broker ACLs, schema |
| `shipping_error_log` | Exclude contact info or secrets; protect logs by content | Exception formatter/SDK | Normal/error/retry tests, redaction config |
| `shipping_export.csv` | Field projection, file/channel and recipient protection, TTL | Export worker, authorized partner | Export auth tests, asset mapping, lifecycle |
| `backup.orders_snapshot` | Encryption, restore permissions, key recovery capability | Approved restore workflow | Restore tests and key recovery policy |
| `ops.shipping_metrics` | Assess aggregation/identifiability, baseline storage/transit | Aggregator reading source | Queries/schemas and BI permissions |
| `staging.orders_fixture` | Prefer synthetic data, separate environments and keys | Test worker | Fixture review, access tests |

**Key takeaway:** Database encryption mitigates certain storage-layer threats but does not stop an authorized service from creating out-of-purpose exports. Separate decryption rights from business permissions, minimize fields, and govern copies and lifecycles.

### 17.3. Advanced Scenario: Label Change

Suppose analytics adds a user-linked `customer_behavior_score` column to the shipping table. Before applying policy, learners must re-evaluate data category, purpose, linkability, combined dataset impact, permissions, key scope, and copies.

Do not blindly reuse the old profile just because existing fields did not change. Conversely, do not blindly escalate encryption everywhere without analyzing **where the new field lives and who genuinely needs it**.

### 17.4. Self-Grading Criteria

A submission passes when it:

- Clearly describes the threat model, trust boundaries, and where plaintext is needed.
- Separates labels, policies, algorithms, key usage, and business authorization.
- Excludes raw data, secrets, and key material from logs/test metadata.
- Covers queues, exports, vendors, logs, backups, tests, and deletion workflows.
- Provides fallbacks for missing labels or KMS outages without downgrading encryption.
- Cites real implementation evidence rather than merely stating "encrypted."

## 18. Label-Based Encryption Policy Implementation Checklist

- [ ] Label taxonomy and labeling criteria approved, with asset/data map and owners.
- [ ] Environment-based storage/transit baseline established without mechanical exemptions for low labels.
- [ ] Every label maps to justified, versioned, and reviewed encryption and key-management requirements.
- [ ] Threat model supports choosing TDE, storage, application/field, or message encryption where needed.
- [ ] Approved cryptographic libraries/services used; custom algorithms or protocols avoided.
- [ ] Trusted label sources; clients cannot downgrade labels or weaken profiles via forged metadata.
- [ ] Risk-based fallbacks defined for missing, stale, or conflicting labels and policy/KMS outages.
- [ ] Data read permissions, decrypt call permissions, and key admin permissions separated.
- [ ] Only services/actors with valid tasks access plaintext, scoped by record, field, and purpose.
- [ ] DEKs/KEKs, key scopes, versions, rotation, recovery, and revocation have owners and runbooks.
- [ ] No key material, credentials, raw payloads, or unnecessary plaintext logged.
- [ ] Caches, queues/DLQs, search indexes, objects, archives, backups, exports, and vendors treated as separate stores.
- [ ] Exports constrained by fields and records, with controlled recipients, permissions, retention, and deletion.
- [ ] Staging/test prefer synthetic data; production keys and data excluded outside approved exceptions.
- [ ] Mechanisms handle expired data and valid deletion requests, including post-restore copies.
- [ ] Cryptographic erasure distinguished from data deletion; shared keys never destroyed without controls.
- [ ] Tests cover unauthorized access, label spoofing, KMS outages, rotation, log redaction, and restore.
- [ ] Evidence recorded for versions, environments, test scope, exceptions, and re-evaluation triggers.

**Key takeaway:** **Label-based encryption policy** turns classification outcomes into **specific, verifiable cryptographic and key-management requirements**. To deliver real data protection, policies must address **the threat model, plaintext access permissions, key scopes, every storage/transit point, and all copies**, while upholding principles of **collecting only what is needed, sharing strictly for approved purposes, appropriate masking, and lifecycle-aligned retention and deletion**.
