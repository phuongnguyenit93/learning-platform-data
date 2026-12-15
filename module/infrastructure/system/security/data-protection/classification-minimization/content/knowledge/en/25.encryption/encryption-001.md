# Sensitivity-Based Encryption: Designing Data Protection Based on Classification

## 1. Why Is Sensitivity-Based Encryption Needed?

**Sensitivity-based encryption** is the practice of selecting and applying **encryption scope, encryption placement, key management models, and decryption workflows** based on **data impact level, purpose of use, who needs access, and actual threats**. This is not a rule of "high-label data uses strong algorithms, low-label data uses weak algorithms"; modern systems should have a **secure baseline cryptographic protection for every flow that needs protection**, and then increase **key separation, decryption control, encryption scope, evidence, and governance** for more sensitive data.

For example, an ordering system stores **order ID, status, recipient name, phone number, delivery address, support notes, and technical access tokens**. Data may appear in the database, application memory, Redis, queues, logs, export files, backups, and partner APIs. Simply having "database disk encryption enabled" only reduces certain data loss risks at the storage layer; it does **not** automatically stop employees or services with overly broad SELECT permissions, plaintext logging bugs, or partners receiving fields they do not need.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, encryption must be tied to the chain **inventory → purpose definition → classification/labeling → collection/storage/sharing minimization → encryption and authorization → retention/deletion → copy verification**. Data not needed for a purpose should **not be collected or transferred to that component**, rather than keeping everything and merely wrapping it in encryption.

> **Guiding principle:** Sensitivity level guides **the appropriate set of controls and decryption permissions**, but **does not replace** processing lawfulness, row/field authorization, purpose limitation, data minimization, copy management, or data deletion.

### After This Lesson, Learners Can

1. Distinguish between **encryption, hashing, tokenization, masking, encoding**, and digital signatures.
2. From data labels, purposes, and threat models, choose protection layers for **in transit, at rest, field/application-level, backup**, and when data is in use.
3. Design a **classification × data field × threat × control × decrypt authority** matrix.
4. Understand **AEAD, nonce, authenticated data, envelope encryption, DEK/KEK, KMS/HSM**, key rotation, and revocation.
5. Apply encryption without leaking keys/plaintext values into logs, caches, messages, or systems that do not need them.
6. Evaluate tenant isolation, searching encrypted data, performance, and fail-safe behavior.
7. Connect encryption with **retention, deletion, backup/restore, export, sharing permissions, and test data**.
8. Test protection commitments without overclaiming the capabilities of cryptographic mechanisms.

## 2. What Can Encryption Do and What Can It Not Do?

**Encryption** uses an algorithm and a key to transform **plaintext** into **ciphertext**; an authorized person/process with the appropriate key can recover the plaintext. Proper modern cryptography also needs to protect **integrity/authenticity** to prevent undetected tampering with ciphertext, for example via **Authenticated Encryption with Associated Data (AEAD)**.

| Mechanism | Primary Protection | Does Not Guarantee |
| --- | --- | --- |
| **Encryption** | Confidentiality against parties without decryption permissions/keys; AEAD additionally protects the integrity of authenticated data. | That an entity granted a key will not misuse it; that plaintext will not appear in logs/UI. |
| **TLS** | Protects transit between TLS endpoints verified according to configuration. | That data remains safe once decrypted at the endpoint, proxy, or receiving service. |
| **Cryptographic hash** | Produces a one-way fingerprint for integrity/conditional matching. | Safe hiding of low-entropy values like phone numbers if hashed directly alone. |
| **Dedicated password hashing** | Stores a password verifier without storing the original password; uses an appropriate brute-force-resistant algorithm. | Replacing encryption for data that requires plaintext recovery. |
| **HMAC** | Proves integrity/authenticity based on a shared secret key. | Hiding plaintext; original content is still exposed if sent unencrypted alongside it. |
| **Digital signature** | Verifies signatures using a public key and origin according to the signing mechanism. | Automatically keeping the signed document's content confidential. |
| **Tokenization** | Replaces a value with a token, with mapping table access governed by permissions. | That tokens cannot be linked to an individual or cannot be reversed in every system. |
| **Masking/redaction** | Exposes only necessary parts or removes parts of information from output. | That the original value has disappeared from the database/backups if performed late. |
| **Base64/URL encoding** | Represents bytes in a format easy to transmit/store. | **Not security encryption**; anyone can decode the format. |

**Encryption does not replace data deletion.** Once the retention purpose has expired, continuing to keep ciphertext and access keys solely because the data "cannot be read directly" must still be evaluated under retention policies and applicable obligations.

### Three Categories of Threats to Distinguish

- **Loss of device/disk/snapshot:** storage encryption can reduce the likelihood that whoever obtains the storage copy can read the data.
- **Compromise of a service with decrypt permissions:** an attacker can obtain plaintext when the application reads it; requires limiting permissions, purposes, scope, and monitoring.
- **Sharing with the wrong partner or accidental logging:** ciphertext will not help if the application decrypts it and then sends the original value to an unauthorized recipient or logs it.

Therefore, **encryption controls must go hand in hand with authorization, policy, logging, and threat modeling**.

## 3. Data Classification as Input for Cryptographic Decisions

Suppose an organization has four label tiers: **Public, Internal, Confidential, Restricted**. This is an **illustrative taxonomy**, not a mandatory standard for every organization. Labels must be determined by the actual data and the impact if exposed, altered, lost, or misused.

| Illustrative Label | Example Content | Encryption and Permission Mindset |
| --- | --- | --- |
| **Public** | Approved published documents, public product specifications. | Still use TLS/integrity protection and protect origin stores as appropriate; do not confuse Public with edit or key management rights. |
| **Internal** | Internal guides, unpublished operational dashboards. | Transit/storage protection, role/group-based access, managed keys, and appropriate auditing. |
| **Confidential** | Contact/delivery location details, contract data, and customer records. | Minimize fields, encrypt at rest/in transit; consider application- or field-level encryption to separate read privileges across layers; restrict decrypts and exports. |
| **Restricted** | Secrets, authentication credentials, private keys, or very high-impact data per policy. | Avoid storing/transmitting if unnecessary; use dedicated secret/key management systems, strict decrypt privilege/capability limits, isolation, and rigorous monitoring workflows. |

**Do not assume all Public data must be transmitted unencrypted**, because TLS also protects **integrity, endpoint authenticity, and other data on the connection**. **Do not assume Confidential simply requires an algorithm "twice as strong"**; the difference typically lies in **where decryption happens and who holds the keys**.

### Field Labels vs. Record Labels

An order may contain an **Internal order ID**, a **Confidential address**, **incompletely classified free-text notes**, and a **Restricted token**. You should not rely solely on an overall table label to conclude every field carries the same risk. A **combined asset's** label can also be higher than that of individual fields due to linkability and scale.

### Unclassified Data

Missing labels or insufficient label scan coverage **does not mean Public**. The appropriate state is usually **provisionally protected per policy**, restricting sharing/decryption until an owner or trusted inspection system classifies it. Never trust a label submitted by a user to unlock decryption for an unreviewed file.

## 4. Build a Threat Model Before Choosing Encryption Layers

A rule like "AES-256 for every table" does not answer **who can read plaintext, from where, and at which stage**.

### Threat Model Questions

1. **Asset:** Which fields, files, logs, keys, or copies need protection?
2. **Data flow:** Which clients, gateways, services, DBs, brokers, caches, BI tools, backups, and recipients does the data pass through?
3. **Adversary:** Is the risk a stolen hard drive, leaked DB account, over-privileged operator, compromised service, proxy, partner, or misauthorized user?
4. **Trust boundary:** Where is data decrypted, which machines hold keys, and which services access KMS?
5. **Purpose:** Who needs plaintext and for how long? Can it be processed at the source or only via a reference ID?
6. **Impact:** How do consequences differ if one record, an entire table, or a tenant's key is lost?
7. **Constraints:** What are the requirements for search/indexing, latency, batching, high availability, recovery, and deletion?
8. **Evidence:** How do you prove encryption is enforced and permissions/keys are controlled without logging secrets?

### Threat–Control Matrix

| Threat | Useful Protection Layer | Limitations to Know |
| --- | --- | --- |
| Disk/snapshot theft. | Storage encryption/TDE, backup encryption, keys protected outside the compromised environment where appropriate. | A running DB/app with valid privileges can still read the data. |
| Eavesdropping on API/DB connections. | TLS, certificate/hostname verification, standard configuration, mTLS when mutual service authentication is needed. | TLS may terminate at a load balancer; the next hop requires separate controls. |
| DB account reading too many columns. | Column/application-level encryption with keys not granted to that DB role, plus least privilege. | If the app is compromised and holds decrypt permission, plaintext is still exposed. |
| Export file for a partner intercepted in transit. | TLS and/or file encryption for a verified recipient, key control. | Does not solve field over-sharing once the recipient decrypts it. |
| Backup loss. | Backup encryption, restore authorization, KMS management, and retention schedules. | Compromised keys or backups restored into an overly broad zone remain risky. |
| Logs containing customer information. | **Do not log raw data**; field filtering, audit permissions, storage encryption. | Encrypting the log store does not fix overlogging bugs. |
| Deleting expired data. | Deletion rules, purging copies, possibly crypto-erasure when design conditions are met. | Cannot claim deletion if keys or other plaintext copies remain. |

Encryption is **one layer of defense in depth**, not a single answer for every row in the table.

## 5. Data in Three States: In Transit, At Rest, and In Use

### 5.1. In Transit – On the Wire

Applies to **browser ↔ API**, **API ↔ API**, **application ↔ database**, **worker ↔ broker**, **service ↔ object store**, and **partner** connections. Use **TLS with endpoint verification and governed configuration**; for certain service-to-service channels, **mTLS** helps both sides authenticate identities via certificates, though it does not automatically determine field/row permissions or purpose.

### 5.2. At Rest – In Storage

Includes disks, DB tables, object storage, volumes, cache persistence, snapshots, and backups. **Volume encryption, TDE/database encryption, object storage encryption, backup encryption**, and an additional application layer can be used when required by the threat model.

### 5.3. In Use – During Processing

Most applications need to **decrypt data in memory** to display or compute on it. Disk encryption and TLS **do not keep plaintext secret from a privileged process**, debugger, memory dump, or logging bug within that application. Techniques such as processing inside protected execution environments can be useful in specialized architectures, but require threat modeling and verification of capabilities and limitations; do not assume "data in use is encrypted" simply because the DB is encrypted.

### Illustrative Data Flow Diagram

~~~mermaid
flowchart LR
    U["Authenticated client"] -->|"TLS"| G["Gateway / API"]
    G -->|"TLS + actor permissions"| S["Business service"]
    S -->|"TLS"| D[("Database + at-rest encryption")]
    S -->|"TLS"| C[("Cache + at-rest protection")]
    S -->|"TLS"| Q[("Message broker")]
    S -->|"TLS"| O[("Object storage / export")]
    D -. "Snapshot" .-> B[("Encrypted backup")]
    S -->|"Policy + minimal DTO + TLS"| P["Approved partner"]
    S --> K["KMS / secrets access"]
    K -. "Key authorization + audit" .-> A[("Minimal security audit")]
    S -. "Metadata only" .-> A
~~~

**Diagram note:** illustrates connections and specific protection layers that must be verified in real deployments. TLS to the gateway does not automatically prove every gateway → service hop is protected; encrypted backups do not mean only approved individuals have restore permissions.

## 6. Control Matrix by Label and Location

Each organization should build an **owner-assigned control matrix**, rather than stopping at "all data is encrypted." The table below illustrates how **controls** scale up, not legal mandates or fixed configurations.

| Layer | Public | Internal | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| **Transit** | Baseline TLS when passing through systems. | TLS and service/recipient verification. | TLS, recipient policy, payload restriction, and audit. | TLS/mTLS where appropriate, strict authentication, never transmit secrets outside dedicated channels. |
| **Source store** | Platform encryption and integrity per policy. | Storage/TDE + narrow permissions. | Storage/TDE; consider app/field encryption when threat model requires. | Dedicated store or field encryption, isolation, and strict decrypt privileges. |
| **Keys** | Platform-managed keys as needed. | Managed KMS, role-based permissions. | Appropriate KMS/HSM, decrypt authorization, rotation/lifecycle. | Strict key isolation, restricted export, and dual-control when policy requires. |
| **Cache** | Do not accidentally cache private content. | TTL, authorization, cache at rest. | Cache only needed fields, isolation, TTL, and invalidation. | Avoid caching plaintext without an approved need. |
| **Logs/traces** | Appropriate metadata. | Do not log secrets. | Do not log raw PII/payloads; authorized audit. | Never log keys, tokens, or secrets even if log storage is encrypted. |
| **Exports/partners** | Approved versions; integrity and recipient check. | Field/row allowlist and appropriate channel. | Recipient/purpose grant, data minimization, file encryption if needed. | Special sharing paths or prohibited by policy, with clear approval and scope. |
| **Backup/restore** | Encryption and appropriate schedule. | Encryption/restore ACL. | Restricted KMS access, post-restore checks. | Tested isolation/keys/recovery, deletion reconciliation. |

**Key takeaway:** for Confidential data, adding **field encryption should not be decided solely by the label name**, but must address risks that current TDE and authorization do not yet block. For Restricted data, first ask **whether that field should be stored in this application at all or delegated to a dedicated service**.

## 7. How Do Disk Encryption, TDE, and Application-Level Encryption Differ?

| Layer | Where Implemented | Protects Well Against | Does Not Automatically Protect Against |
| --- | --- | --- | --- |
| **Full-disk/volume encryption** | Device or storage layer. | Physical drive/snapshot theft provided keys are not exposed. | Authorized DB/app/user reading mounted data. |
| **TDE (Transparent Data Encryption)** | Database engine/DB storage. | Data file theft, certain backups/storage per design. | SQL SELECT by authorized accounts, query logs, and exporters. |
| **In-DB column encryption** | Database mechanism/extension. | Can restrict certain column accesses and storage files. | DBAs/DB functions with decrypt privileges, depending on key custody model. |
| **Application/field-level encryption** | Service encrypts before writing to DB. | DB readers without decryption keys and certain data dump environments. | Compromised service with keys/decrypt permissions; plaintext logging before encryption. |
| **Client-side/end-to-end encryption** | Client encrypts before sending; intermediary servers lack decryption capability by design. | Intermediary servers lacking keys to read content. | Metadata, compromised endpoints, flawed key distribution/backup; many server-side features may not run. |

**Choose the layer by adversary.** If the primary threat is storage snapshot exposure, properly designed storage encryption may address most needs. If the goal is ensuring **DB operators and analytics jobs cannot read full identification numbers**, application-level field encryption with separated KMS permissions can add value, but its impact on search, reporting, and rotation must be tested.

### "Double Encryption" Does Not Replace Authorization

TDE and field encryption can coexist, but if a single service account has permission to fetch all ciphertexts **and** call KMS to decrypt every key, that account's risk remains high. You must restrict **decrypt grants by purpose/tenant/service**, enforce row/field authorization, and monitor anomalies.

## 8. AEAD: Encrypting While Verifying Integrity

For payloads stored or transmitted through environments prone to tampering, consider **authenticated encryption**, such as **AES-GCM** or an AEAD approved by the platform and architecture. AEAD outputs **ciphertext and an authentication tag**; decryption must verify the tag before using plaintext.

### Core Concepts

- **Key:** encryption key; must be generated/stored/authorized via an appropriate mechanism.
- **Nonce/IV:** value that must satisfy algorithm requirements; for AES-GCM, **never reuse a key + nonce pair** for two different messages.
- **Plaintext:** original value requiring confidentiality.
- **Ciphertext:** encrypted content; does not mean it is no longer sensitive.
- **Authentication tag:** integrity/authenticity verification proof bound to the key and input bytes.
- **AAD (Additional Authenticated Data):** unencrypted but authenticated data, such as tenant ID, record ID, field ID, format version; mismatched AAD must cause decryption to fail.
- **Key ID/algorithm version:** metadata aiding key selection and migration; should not blindly trust caller-supplied metadata.

### Critical Practical Rules

1. **Do not design your own cryptographic algorithm** or combine primitives by guesswork.
2. **Use an AEAD supported by vetted libraries/platforms and reviewed**; do not assume unauthenticated CBC is sufficient.
3. **Nonces must be unique per key**. AES-GCM commonly uses a 96-bit nonce; random nonces from a CSPRNG have increasing collision probability as encryption count rises, requiring threshold evaluation and key rotation policies; at high volume, reliable unique nonce allocation/counters may be needed.
4. **Never use plaintext as an IV**, never reuse a fixed nonce, and never use clock timestamps as nonces unless uniqueness is proven.
5. **Never store keys in source code/public config files**, return keys via API, or write them to logs.
6. **Use AAD for stable context** to prevent undetected copying of ciphertext across tenants/records/fields, while ensuring exact metadata storage/reconstruction.
7. **Decryption failure must be a protective failure**: never return partial plaintext or skip tag verification.

### AEAD Flow for a Single Field

~~~mermaid
sequenceDiagram
    participant APP as Approved App Service
    participant KMS as Key Management Service
    participant DB as Encrypted Database
    APP->>KMS: Request allowed key operation with identity/context
    KMS-->>APP: Authorized key material or wrapped DEK per design
    APP->>APP: AEAD encrypt(value, unique nonce, AAD)
    APP->>DB: Store ciphertext, nonce, tag, key_ref, format_version
    APP->>DB: Read encrypted envelope for allowed record
    DB-->>APP: Encrypted envelope and metadata
    APP->>KMS: Request allowed unwrap/decrypt operation
    KMS-->>APP: Authorized result
    APP->>APP: AEAD decrypt + verify tag and AAD
    APP-->>APP: Use plaintext only in approved operation
~~~

**The diagram is a model**, not a mandate that KMS always returns raw keys. Some services support **direct encrypt/decrypt**, while others provide wrapped data keys for local application encryption. For highly sensitive data, the ability to **keep raw keys from leaving an HSM** or restricting the processing environment may be critical.

## 9. Envelope Encryption and Centralized Key Management

**Envelope encryption** typically uses two key layers:

- **DEK (Data Encryption Key):** encrypts the actual data at the appropriate object/record-set/partition level.
- **KEK (Key Encryption Key):** protects (wraps/unwraps) the DEK and is typically managed by KMS/HSM under policy.

Instead of encrypting every payload directly with a long-lived master key, a service can encrypt with a DEK using AEAD, store **ciphertext + encrypted DEK + key reference + metadata**, and use KMS to allow unwrapping when an authorized request needs to process plaintext.

### Illustrative Flow

~~~mermaid
flowchart TD
    P["Plaintext field allowed for processing"] --> E["AEAD with DEK"]
    R["CSPRNG / key-generation policy"] --> D["Sufficiently strong DEK"]
    D --> E
    D --> W["Wrap DEK with KEK via KMS/HSM"]
    K["KMS: KEK + IAM/key policy"] --> W
    E --> C[("Ciphertext + nonce + tag + AAD metadata")]
    W --> B[("Wrapped DEK + KEK reference")]
    C --> S[("Data store")]
    B --> S
    S --> A["Authorized decrypt service"]
    A --> K
    A --> V["AEAD verify tag + AAD"]
    V --> U["Use minimal plaintext for approved purpose"]
~~~

### Advantages

- **Key scope separation:** DEKs can be scoped per object, tenant, or sensitivity group rather than using one key for everything.
- **Reduces direct master key exposure** in bulk encryption operations.
- **KMS governs IAM, auditing, and key lifecycle** when properly configured.
- **Supports KEK rotation** via rewrapping in certain designs without necessarily decrypting/re-encrypting all data.

### Important Limitations

Rewrapping a DEK **is not equivalent to** rotating a DEK or changing the data's ciphertext. If a **DEK or plaintext has been exposed**, **re-encrypting with a new DEK** and addressing old data/keys according to the situation may be required. If a service is granted permission to **unwrap every DEK**, envelope encryption does not by itself create tenant isolation.

**Never store a plaintext DEK alongside ciphertext** and do not cache decrypted DEKs longer than necessary. Key material appearing in memory still requires controls against crash dumps, debugging, swap/telemetry, and incident response procedures.

## 10. Designing a Key Hierarchy by Impact Level

A system can partition keys by **environment, tenant, asset group, purpose, or record**, depending on risk and operational capability.

| Key Scope | Benefits | Risks/Costs |
| --- | --- | --- |
| **One key for the entire system** | Simple, easy initial setup. | Huge blast radius; hard to authorize, rotate, or crypto-erase precisely. |
| **Per environment** | Separates dev/staging/prod, prevents test from decrypting production data. | May still be too broad within each environment. |
| **Per tenant** | Limits scope if one tenant or key is compromised; helps enforce per-tenant permissions. | More complex key management, backups, migrations, and KMS requests. |
| **Per dataset/purpose** | Aligns with sensitivity and retention period of the data group. | A field used across multiple purposes can create conflicts; requires clear mapping. |
| **Per record/object DEK** | Better isolation and handling per object in suitable architectures. | Increases encrypted DEK count, metadata, rotation, and operational overhead. |

**A separate key for every field is not always best** if provisioning, restore, and rotation tooling are not reliable enough. Granularity must match the threat model. Finely separated keys under a KMS policy allowing every service to decrypt every key **achieve no real isolation**.

### Milestones in the Key Lifecycle

1. **Generate:** generated from approved entropy sources/algorithms; never derive keys manually from simple passwords.
2. **Activate and grant:** grant encrypt/decrypt/unwrap permissions by role/service, purpose, tenant, and environment.
3. **Use:** monitor activity, limit access and how keys appear in memory.
4. **Rotate:** on schedule/risk/event; distinguish KEK rewrap from DEK re-encryption.
5. **Revoke/disable:** block further use when no longer needed or suspected compromised, weighing availability impact.
6. **Archive/recover:** if decryption of validly retained data is still required, maintain a controlled recovery plan.
7. **Destroy:** when the key is no longer required and all related data has undergone lifecycle evaluation; check backups/replicas.

**Never immediately destroy a key to "urgently complete retention"** if the key is still used for data with active retention obligations, or if it is unknown which copies share that key.

## 11. Field-Level Encryption: Deciding Based on Purpose and Sensitivity

An order status screen typically only needs **order_ref, status, updated_at**, without needing plaintext phone numbers, addresses, or support notes. That is a **minimization** issue that can be resolved before deciding on field encryption.

### Mapping Example

| Field | Assumed Label | Use Case Needing Plaintext | Protection Approach |
| --- | --- | --- | --- |
| **order_ref** | Internal/Confidential depending on linkability. | Look up the right order under authorization. | TLS, TDE/storage, avoid exposing in out-of-scope URLs/logs; do not assume IDs are harmless. |
| **delivery_status** | Internal/Confidential depending on context. | Authorized customers/staff viewing status. | TDE + RBAC/ABAC; restrict rows/tenants and cache. |
| **recipient_phone** | Confidential. | Contacting during delivery via approved method. | Minimize; consider app/field AEAD if DB reader risk exists; restrict decrypt. |
| **delivery_address** | Confidential. | Assigned carrier delivering to location. | Consider field AEAD, key isolation; omit from reports needing only province. |
| **free_text_note** | Unknown/Confidential depending on content. | Authorized support when needed. | Limit collection; classify, encrypt appropriately, and restrict search/logs. |
| **password** | Restricted under authentication controls. | **No plaintext recovery needed** for login verification. | **Dedicated password hashing**; never store decryptable passwords. |
| **API secret/private key** | Restricted. | Authorized service using the secret. | Secret manager/HSM/KMS, restrict export/decrypt, rotation; keep out of regular tables. |
| **province_code** | May be Internal or derived. | Provincial reporting. | Derive from detailed address; evaluate small groups, prevent data linkage. |

**Do not treat individual field labels as immutable absolutes.** A standalone delivery_status may be low-sensitivity, but paired with customer_ref and precise location it can constitute Confidential data. The sensitivity of **records, exports, and combined datasets** must be reviewed based on scale and re-identifiability.

### Why Can Field-Level Encryption Be Useful?

If an analyst is permitted to run SQL queries on the DB but must not read actual phone numbers, having the application encrypt phone numbers prior to storage and granting decrypt permission only to the **delivery service** can establish an extra boundary—provided DB analysts cannot access the keys, the service, or plaintext logs. This is a design capability, **not an automatic guarantee** across all permission models.

## 12. Search, Indexing, and Identifiers in Encrypted Systems

Secure randomized encryption typically causes **identical plaintext values to produce different ciphertexts**, because the nonce differs. This prevents simple equality leakage, but makes **equality queries, LIKE, prefix search, sorting, and GROUP BY** on ciphertext stop working as they do on plaintext.

### Options and Trade-Offs

| Need | Possible Approach | Risks to Evaluate |
| --- | --- | --- |
| Look up an exact ID. | Use a stable non-secret internal ID, index by ID, encrypt sensitive fields separately. | IDs may link to individuals and reveal object existence if APIs lack auth. |
| Equality search on sensitive values. | Consider keyed blind index/HMAC over canonicalized values per policy. | Low-entropy/predictable data can be inferred via frequency; index key and tenant scope management. |
| Regional counts. | Generate a separate **province_code** in a valid flow and use only the needed derived field. | Small groups/linkability and address-parsing accuracy. |
| Prefix/fuzzy search on names/addresses. | Design an authorized search service, optionally keeping a protected separate index if truly needed. | Indexes create **new sensitive plaintext/derived copies**, requiring retention and deletion. |
| Sorting or analytics on sensitive data. | Perform computations inside an approved trusted zone, or reduce granularity/aggregate at the source. | Processing service needs decrypt permission and must not push raw data to analytics stores. |
| Direct querying on deterministic ciphertext. | Consider only when algorithm/security mode and leakage risks are vetted by specialists. | **Leaks equality/frequency**; never treat AES-GCM with a fixed nonce as safe deterministic encryption. |

**Never reuse an AES-GCM nonce to make ciphertexts comparable.** This is a critical cryptographic flaw, not a valid query optimization.

### A Blind Index Is Not Anonymization

An HMAC over a phone number using a strong key can prevent someone viewing only the index from guessing directly without the key; however, **frequency and correlation** can still leak, and anyone able to query or access the key can exploit it. Apply **tenant scoping, query permissions, enumeration defenses, and key separation**. Never argue "it is hashed, so the data no longer needs retention."

## 13. Multi-Tenant Encryption and Decryption Boundaries

In a multi-tenant SaaS system, a missing tenant filter in an API can return tenant B's data to tenant A. Per-tenant encryption can add defense-in-depth if A **is never granted access to B's keys**, though it **does not replace** object/tenant authorization checks.

### Decision Pattern

~~~text
actor = verifiedIdentity()
record = loadAuthorizedRecord(actor.tenant, requestedRecordRef)
requirePermission(actor, "READ_DELIVERY_CONTACT", record)
requireApprovedPurpose(actor, record, "assigned_delivery")
envelope = loadCiphertext(record.tenant, record.ref, "recipient_phone")
keyContext = bind(actor.serviceIdentity, record.tenant, record.version)
plaintext = decryptWithApprovedKey(envelope, keyContext)
return minimalRecipientDto(plaintext, allowedFieldsOnly)
~~~

This pseudocode illustrates **a decision flow**, not a ready-to-use API. If a service shares the same key policy across all tenants and **callers can supply their own tenant**, encryption does not solve cross-tenant access.

### AAD Can Prevent Certain Ciphertext Substitution

When encrypting a field, stable **tenant_ref, record_ref, field_id, and envelope_version** can be included in AAD. If an attacker or data bug copies ciphertext from tenant A to tenant B without proper AAD and key alignment, decryption will fail tag verification. However, **AAD is not authorization**, and does not stop a principal authorized to decrypt a valid record from sending plaintext to an unauthorized recipient.

### Changing Tenant/Record or Keys

If a record is **legitimately transferred to new ownership**, it may require decrypting under the old context and re-encrypting under the new context/key, or using an authorized and audited migration design. Never simply overwrite `tenant_ref` in the DB expecting ciphertext bound to the old AAD to still decrypt.

## 14. Key Access Must Be Task-Based, Not Just Classification-Based

A service allowed to read a record does not automatically need **Decrypt** on every field. Under data minimization, separate **read metadata**, **read encrypted envelope**, **decrypt field**, and **export plaintext** into independently verifiable capabilities.

| Actor/Service | Task | Permissions Likely Needed | Permissions That Should Not Be Default |
| --- | --- | --- | --- |
| **Order status API** | Display order status. | Read status for authorized tenant/object. | Decrypt address, phone, payment, or secrets. |
| **Carrier delivery service** | Deliver assigned order. | Decrypt needed delivery data per field/row/purpose. | Decrypt entire customer profiles and other tenants. |
| **Analytics job** | KPIs by province/month. | Approved derived/aggregated data. | Decrypt all addresses/phones just to count. |
| **Support service** | Handle authorized cases. | Restricted access per case and needed field. | Decrypt the entire DB because role = support. |
| **Database operator** | Operations, backups, schema tuning. | Infrastructure admin, authorized monitoring. | Automatically having KMS decrypt for business plaintext. |
| **Security/key operator** | Key governance and audit. | Role-separated policy/rotation management. | Both approving every purpose and extracting all plaintext unchecked. |

**Being able to call KMS does not mean being permitted to decrypt every record.** KMS IAM may only bind by key/service/environment; per-object/field authorization may need to be enforced in the service and data layers. If a centralized decrypt service exists, it must **verify trusted context and audit**, rather than acting as a "decrypt oracle" accepting arbitrary ciphertext and returning plaintext.

## 15. Java Example: Field Encryption Using AES-GCM

The example below uses **Java 17+** with standard JDK **javax.crypto** and **java.security.SecureRandom** APIs. Its purpose is to demonstrate minimal cryptographic library usage: **fresh nonce, verified tag, context-bound AAD, and no key inside the payload**.

**Assumption:** the AES key is supplied by an authenticated **KMS/envelope encryption** mechanism; this code **does not** show how to securely retrieve keys in production. For simplicity, each field uses a key of valid length. For large-scale data, **nonce uniqueness, envelope/key scope, ciphertext format migration, and KMS permissions** must be designed for actual volume.

### 15.1. Envelope Containing Ciphertext, Not Raw Keys

~~~java
package com.example.security;

public record EncryptedField(
    String formatVersion,
    String keyRef,
    String nonceBase64,
    String ciphertextAndTagBase64
) {}
~~~

The tag is appended to the output of **Cipher.doFinal** by JCE in GCM mode; the example uses **ciphertextAndTag** to avoid misunderstanding that the tag is omitted. **keyRef** is a reference to a key/wrapped DEK in a governed registry, **not** the key itself. In real implementations, add format/AAD/asset version metadata and a trusted source to select the right key.

### 15.2. Class Using AES-GCM

~~~java
package com.example.security;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAeadExample {

    private static final String ALGORITHM = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12; // 96 bits
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private FieldAeadExample() {}

    public static EncryptedField encrypt(
        String plainValue,
        SecretKey dek,
        String keyRef,
        String tenantRef,
        String recordRef,
        String fieldId
    ) throws GeneralSecurityException {
        if (plainValue == null || dek == null || keyRef == null) {
            throw new IllegalArgumentException("Missing encryption input");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantRef, recordRef, fieldId));

        byte[] encrypted = cipher.doFinal(
            plainValue.getBytes(StandardCharsets.UTF_8)
        );
        return new EncryptedField(
            "AES-GCM-v1",
            keyRef,
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(encrypted)
        );
    }

    public static String decrypt(
        EncryptedField envelope,
        SecretKey authorizedDek,
        String tenantRef,
        String recordRef,
        String fieldId
    ) throws GeneralSecurityException {
        if (envelope == null || authorizedDek == null
            || !"AES-GCM-v1".equals(envelope.formatVersion())) {
            throw new GeneralSecurityException("Invalid encrypted field");
        }

        final byte[] nonce;
        final byte[] ciphertextAndTag;
        try {
            nonce = Base64.getDecoder().decode(envelope.nonceBase64());
            ciphertextAndTag = Base64.getDecoder().decode(
                envelope.ciphertextAndTagBase64()
            );
        } catch (IllegalArgumentException ex) {
            throw new GeneralSecurityException("Invalid envelope", ex);
        }

        if (nonce.length != NONCE_BYTES || ciphertextAndTag.length < 16) {
            throw new GeneralSecurityException("Invalid envelope length");
        }

        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.DECRYPT_MODE, authorizedDek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantRef, recordRef, fieldId));

        // AEAD tag verification is part of doFinal.
        // On failed authentication, do not use or expose plaintext.
        byte[] plain = cipher.doFinal(ciphertextAndTag);
        return new String(plain, StandardCharsets.UTF_8);
    }

    private static byte[] aad(
        String tenantRef,
        String recordRef,
        String fieldId
    ) {
        if (tenantRef == null || recordRef == null || fieldId == null) {
            throw new IllegalArgumentException("Missing AAD context");
        }
        try {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            DataOutputStream stream = new DataOutputStream(output);
            writeComponent(stream, tenantRef);
            writeComponent(stream, recordRef);
            writeComponent(stream, fieldId);
            stream.flush();
            return output.toByteArray();
        } catch (IOException impossibleForMemoryStream) {
            throw new IllegalStateException("AAD encoding failed",
                impossibleForMemoryStream);
        }
    }

    private static void writeComponent(
        DataOutputStream stream,
        String value
    ) throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        stream.writeInt(encoded.length);
        stream.write(encoded);
    }
}
~~~

**Explanation:**

1. **SecureRandom** generates a new nonce per encryption; GCM's safety condition is **no nonce repetition under the same key**, so collision probability/message limits per key must be controlled. Never copy this code and reuse a single DEK indefinitely across all records/tenants.
2. **GCMParameterSpec(128, nonce)** selects a 128-bit tag and 96-bit nonce; the tag is part of Cipher.doFinal's output per supported provider.
3. **Length-prefixed AAD components** avoid ambiguity from concatenating tenant/record/field strings with delimiters. Changing tenant/field/record at decryption causes tag failure if the context does not match.
4. Output uses **Base64 to store bytes**; do not treat Base64 as a security layer. Keys are kept separate from the envelope.
5. **Decrypt must not log plaintext** and must handle GeneralSecurityException as an appropriate authentication/format failure; never fall back to returning ciphertext or unauthenticated data to users.

### 15.3. What the Example Intentionally Omits

- Does not generate/back up/rotate **DEKs, KEKs**, or KMS policies.
- Does not define **keyRef resolution, tenant authorization, and field-level permissions** during decrypt calls.
- Does not address **large-data streaming**, heap dump protection, reliable zeroization in Java environments, or memory lifetime.
- Does not guarantee 96-bit random nonces will never collide at massive scale; usage limits must be vetted per architecture.
- Does not manage **key versions**, field schema migrations, data retention, legal hold, backups, or performance testing.
- Does not replace **access control** checks prior to decryption or prior to returning responses.

### 15.4. Do Not Hardcode Keys in Source Code

~~~java
// AVOID:
// String secret = "1234567890123456";
// byte[] key = secret.getBytes(StandardCharsets.UTF_8);

// RIGHT DIRECTION:
// AuthorizedKeyHandle handle = kms.resolveForPurpose(
//     trustedActor, tenantRef, fieldId, approvedPurpose);
// SecretKey dek = handle.useAuthorizedDataKey();
// FieldAeadExample.encrypt(value, dek, handle.keyRef(), ...);
~~~

**AuthorizedKeyHandle** is an illustrative abstraction, not a built-in Java class. In real designs, prefer **vetted SDKs and key management mechanisms**, avoiding bringing raw keys where they are not needed.

## 16. Ciphertext Formats and Encryption Versioning

Ciphertext should not be stored as an opaque string lacking algorithm, key version, or authentication metadata. When algorithms, keys, or AAD formats change, the system needs to know how to **decrypt valid legacy data and migrate**.

### Illustrative JSON Envelope

~~~json
{
  "format_version": "AES-GCM-v1",
  "asset_ref": "delivery-contact-demo-042",
  "field_id": "recipient_phone",
  "key_ref": "kms-key-reference-demo",
  "wrapped_dek_ref": "wrapped-dek-reference-demo",
  "nonce_b64": "BASE64_NONCE_PLACEHOLDER",
  "ciphertext_and_tag_b64": "BASE64_CIPHERTEXT_PLACEHOLDER",
  "aad_contract": "tenant-record-field:v1"
}
~~~

Placeholders illustrate **schema only**, not valid ciphertext. **tenant, record, field, and AAD contract** must be retrieved from trusted data and registries for verification; attackers must not be able to arbitrarily alter metadata or point to another tenant's key.

### Steps When Changing Formats

1. Identify records/fields using the legacy version.
2. Evaluate **threats and migration strategy**: rewrap, re-encrypt, lazy re-encrypt on read, or scoped batching.
3. Ensure both writers and readers understand **format_version**; never fall back to weak algorithms without approval.
4. Use **record/field/tenant metadata** to guard against AAD mismatches or wrong keys.
5. Test decrypting legacy retained data, failing decryption on wrong context, and avoiding plaintext exposure in migration/logs.
6. Retire legacy keys/versions only after decryptable data has been converted or reached end-of-life.

**Caution with key rotation:** Changing keyRef without corresponding rewrap/re-encryption can render valid data **undecryptable**. Conversely, retaining old keys indefinitely after all related data is deleted expands governance scope unnecessarily.

## 17. TLS: Encrypting Transit Across All Sensitivity Levels

TLS typically forms the foundation for protecting data over networks. Apply **modern TLS and approved configurations**, preferring secure versions/cipher suites supported by the platform; verify specifics against your product and applicable standards rather than blindly copying an outdated cipher list.

### Common Configuration Mistakes

- Clients **skipping certificate/hostname verification** to connect "quickly."
- Enabling TLS only from browser to gateway, while gateway → service/database runs plaintext over an uncontrolled network.
- Services accepting certificates without verifying the exact identity of the endpoint.
- Using **mTLS** and then allowing any service holding a cert to read every record without object authorization.
- Putting tokens, sessions, or personal data into query strings/URLs, causing access logs and analytics to retain them long-term despite TLS.
- Proxies, API gateways, or APMs storing **plaintext request/response bodies** after TLS termination.
- Failing to verify channels to **object storage, brokers, caches, KMS, or partner endpoints**.

### Illustrative Application Configuration

~~~yaml
# Directional configuration, NOT a complete production deployment template.
outbound_security:
  partner_api:
    require_tls: true
    verify_hostname: true
    trust_material_source: approved_trust_store
    require_approved_recipient_identity: true
    log_request_body: false
  internal_service_calls:
    require_tls: true
    require_mtls_where_approved: true
    enforce_service_identity_and_business_authorization: true
  database:
    require_tls: true
    verify_server_identity: true
~~~

These are not standard properties of Spring Boot or a specific TLS SDK. To apply them, translate them into the exact settings of your framework/driver/cloud and **test handshakes, trust chains, rotation, and failure behavior**.

### TLS Does Not Protect After Decryption

A webhook sending an address over HTTPS to an authorized partner is decrypted immediately at the endpoint. If the partner logs the raw payload or forwards it to other consumers, TLS does not prevent it. **Data contracts, field/row restrictions, retention, and audits** remain essential.

## 18. Encrypted Data in APIs, Events, and Partner Sharing

**Do not send unnecessary data and use encryption to justify it.** A delivery partner may need shipping details for assigned orders, not purchase history or payment details.

### An Overly Broad Event

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-041",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Placeholder address",
  "internal_note": "Not needed by consumer"
}
~~~

Even if the event topic, broker disk, and connections are encrypted, **every consumer allowed to read the event** can still receive excess information. Message bodies may enter retries, DLQs, logs, and data lakes.

### Event with a Minimal Data Contract

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-041",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T08:00:00Z"
}
~~~

Contact information should travel via a **separately scoped and approved flow**, potentially combining field encryption or file encryption when the threat model indicates extra protection is needed across intermediaries. Do not share keys across all recipients if decryption privileges must be isolated.

### When Is End-to-End or Recipient-Specific Encryption Needed?

If data passes through intermediary services **not permitted to read the content**, recipient-specific encryption can make sense, backed by public key management/identification and recipient verification. However, end-to-end encryption can make **server-side search, DLP content scanning, malware inspection, or data recovery** harder. Designs must balance purpose, threat model, and feasibility; never claim E2EE merely because a server encrypts files while holding the keys on that same server.

### Recipients Capable of Decrypting

Once a valid recipient is authorized to obtain plaintext, **encryption does not force them to delete it on time or prevent misuse**. Processing contracts/agreements, row/field scoping, onward-sharing checks, and incident responsibilities are required.

## 19. Data at Rest in Caches, Logs, Queues, Exports, and Copies

**Encrypting the primary DB does not automatically encrypt every place the data passes through.** The checklist below connects encryption to the data map.

| Storage Point | Primary Risk | Controls and Verification |
| --- | --- | --- |
| **Primary database** | Snapshots/datafiles and SQL readers. | TDE/storage encryption; authorization; field AEAD if required by threat model; test decrypt boundaries. |
| **Redis/cache** | Plaintext payloads in RAM, RDB/AOF, replicas, dumps. | Field minimization, TTL, permissions, TLS, persistence encryption; avoid caching Restricted plaintext without need. |
| **Object storage** | Export files and old versions may be read. | Server-side/client-side encryption per threat, IAM, version lifecycle, presigned link scope. |
| **Message broker/DLQ** | Event bodies, retries, and replays exist outside source. | Transport/storage encryption, consumer ACLs, minimal schemas, retention. |
| **Search index** | Tokens, snippets, unencrypted fields for search. | Inspect index schemas, permissions, derived data, deletion/reindexing. |
| **Logs/traces** | Plaintext from debug or exceptions. | **Do not log raw data**, configure redaction, restrict access, retention; encrypting logs is only an extra layer. |
| **Backup/replica** | Copies retaining data/keys on different schedules. | Encryption, key restore, access separation, lifecycle, restore rehearsal. |
| **Analytics** | Raw data or join keys exceeding reporting purpose. | Pass only projections/aggregates; protect indexes and BI exports, assess small groups. |
| **Staging/test** | Production data and prod keys reused. | Synthetic fixtures, isolated keys/envs, never grant prod KMS decrypt to staging. |
| **Browser/endpoint** | Local cache, service workers, downloads, clipboard. | Omit unneeded fields, appropriate cache-control, session permissions, understand revocation limits. |
| **Partner** | Recipients holding plaintext and downstream copies. | Processing contracts, scoping, channel/file encryption, recipient keys, retention, and confirmation as appropriate. |

**Do not use encryption to hide over-retention.** An encrypted backup file still requires a retention schedule, owner, and expiry handling; a cached ciphertext can still be an exploitable decryptable source.

## 20. Encryption, Masking, and Tokenization at Each Trust Boundary

A piece of data may undergo multiple transformations:

~~~mermaid
flowchart TD
    A[("Source with phone + address")] --> B["Purpose + classification"]
    B --> C{"Which fields does the use case need?"}
    C -- "Not needed" --> D["Omit field / projection"]
    C -- "Region only" --> E["Generalize to province_code"]
    C -- "Reference needed" --> F["Authorized token/reference"]
    C -- "Conditional plaintext needed" --> G["AEAD-encrypted storage"]
    G --> H["Verified actor/recipient + field authorization"]
    H --> I["Decrypt in trusted boundary just in time"]
    I --> J["Minimal DTO + approved secure channel"]
    E --> K["Aggregated report with small-group checks"]
    D --> L["Avoid creating excess copies"]
    F --> M["Token mapping with separate permissions/retention"]
~~~

### Three Decisions That Should Not Be Reversed in Order

1. **Is the field needed?** If not, exclude it from queries/responses/collection.
2. **Is the full value needed?** If a category, region code, or token suffices, reduce precision before sharing.
3. **Who truly needs to decrypt and where?** When plaintext is needed, apply appropriate encryption and permissions up to the point of use.

Never assume "encrypted data needs no classification": ciphertext can still be decrypted, linked via metadata, retained improperly, or accessed through services holding decrypt grants.

### Customer Support Example

A support agent only needs to confirm **a contact channel exists**. The backend can return a boolean or channel type instead of the full phone/email. If partial verification is required, an appropriate masked value can be returned. That a support service is allowed to display a masked phone **does not prove** that service should hold KMS decrypt permissions for raw phones across all paths.

## 21. Retention, Deletion, and Crypto-Erasure Capability

**Encryption lifecycle must serve the deletion lifecycle**, not oppose it. When data reaches the end of its retention purpose, deletion rules must be applied across sources, caches, exports, logs, search, messages, backups, and partners as applicable.

### What Is Crypto-Erasure?

**Cryptographic erasure** relies on rendering encrypted data **undecryptable via available keys**. This technique can be useful when individual bytes cannot be physically erased inside a large backup or object, but it is only effective when strict design conditions are met.

### Conditions to Evaluate

1. **Every target data copy is genuinely encrypted** under the relevant key system.
2. **No plaintext copies remain in other stores, logs, exports, caches, or downstream** unhandled.
3. **Keys and all copies/backups of keys** are governed; no recovery remains via KMS, HSM, escrow, or other snapshots.
4. **Key scope is narrow enough** not to destroy data still subject to valid retention obligations.
5. **DEK and KEK hierarchy** is clear: deleting a shared KEK can destroy unrelated data; deleting a DEK only matters if no unwrapped DEK copies exist elsewhere.
6. **Evidence and testability** meet organizational requirements; do not assume "disable key" always equals destroy key.
7. **Recovery workflows** do not inadvertently reintroduce disposed keys or plaintext copies.

### Soft Delete, Revoke, and Crypto-Erasure Differ

| Action | What Happens | What Is Not Proven |
| --- | --- | --- |
| **Soft delete** | Application marks record as unservable. | Raw data has left the DB/backups. |
| **Revoke decrypt** | Service loses permission to call decrypt under current policy. | Key has been destroyed or permissions cannot be re-granted. |
| **Disable key** | May temporarily block key usage via a management system. | No key copies/other decrypt paths exist; key is destroyed. |
| **Destroy isolated key** | Data openable only by this key can become undecryptable if all conditions hold. | All plaintext copies or co-encrypted data were handled properly. |
| **Physical/logical purge** | Deletes data in managed stores per policy. | No unmanaged copies remain outside scope. |

**Do not retain ciphertext indefinitely merely because keys were destroyed**, unless a valid basis and retention schedule exist. Document exact semantics and limitations in deletion policies rather than using crypto-erasure as a blanket proof.

## 22. Backup/Restore and Key Responsibilities

Backups exist for recovery, so a system may have **encrypted backups** that **cannot be restored** if keys are deleted/inaccessible. Conversely, restoring into a less-privileged environment can expose protected data.

### Design Questions

- Which **keys** do backups use—the same keys as production or appropriately separated keys?
- Who has permission to **restore backups and call KMS decrypt**? Should those two permissions be separated?
- How long must old keys be retained to recover data **still within valid retention**?
- Does key rotation preserve the ability to decrypt required snapshots?
- When a record is deleted, does the restore process **reconcile the deletion ledger** before serving data again?
- What obligations or access restrictions apply to backups in different regions/tenants?
- Have tests run for **unavailable keys, revoked keys, KMS outages, and restoring data with legacy key versions**?

### Resurrection Scenario

~~~text
T1: Phone field is encrypted with DEK v3 and exists in backup.
T2: Deletion rule deletes phone in primary DB; deletion is recorded in ledger.
T3: Restore a backup created at T1.
T4: If the app opens access without reconciling, the phone may reappear.
~~~

Even when backups are well encrypted, data can **resurrect** after restore. Deletion decisions, purposes, permissions, asset versions, and caches/indexes must be reapplied. If relying on crypto-erasure, backup/restore keys and other purposes sharing the same key must be evaluated.

## 23. Key Rotation, Compromise, and Incident Response

Rotation is part of the key lifecycle, but **scheduled key rotation alone does not fix plaintext leaks or overly broad grants**.

### Event Types

| Event | Procedural Response Direction |
| --- | --- |
| **Scheduled KEK rotation due** | Create/activate appropriate version, rewrap DEKs as needed, preserve valid data decryption, test backups. |
| **Suspected DEK compromise** | Identify asset/tenant/key scope, restrict permissions, evaluate re-encryption with a new DEK and affected copies. |
| **Overly broad KMS IAM grants** | Narrow grants, audit logs, review decrypt operations and blast radius. |
| **Service compromised while holding plaintext** | Do not just rotate keys; address tokens/service identities, memory/logs, exported data, and recipients. |
| **Key disabled by mistake** | Restore under proper authority, check integrity and business impact; do not bypass controls to rush recovery. |
| **Retiring a key** | Confirm no decryptable data, restorable backups, or active holds depend on it before destruction. |

### Do Not Confuse Rewrap with Re-Encrypt

**Rewrap** changes the DEK protection layer (KEK) without changing the DEK encrypting the data itself. **Re-encrypt** uses a new data key, alters the ciphertext, and must carefully handle AAD, nonces, versions, transactions, and rollback capability. Once a DEK is exposed, rewrapping that DEK typically **does not eliminate the exposure risk**.

### Emergency Change Management

A new key policy can prevent services from decrypting valid data. Maintain runbooks, proper approvals, reader/writer deployment ordering, KMS error monitoring, and rollbacks that **do not re-grant overly broad access**. Never paste raw keys or customer data into tickets for investigation.

## 24. KMS Outages and Confidentiality vs. Availability Trade-Offs

Suppose a service needs KMS to decrypt a delivery address, but KMS is temporarily unavailable.

### Use-Case-Driven Responses

- **Never return ciphertext as plaintext** or skip tag checks.
- **Never use hardcoded "backup" keys** in source code/shared environment variables to bypass KMS.
- **Never fail-open authorization** by granting decrypt to all actors.
- Use **bounded retries**, circuit breakers, graceful degradation to workflows not needing the field, holding/exporting later, or approved short-lived key material caching if permitted by threat model and policy.
- Critical emergency operations require a **vetted dedicated runbook**; never create decryption backdoors.
- Record metrics for **KMS unavailable, decrypt denied, wrong context, authentication failed** as metadata and reason codes; never log keys/ciphertext/plaintext beyond approved necessity.

### Key Caching: Benefits and Risks

Keeping plaintext DEKs in memory briefly can reduce latency/KMS load but increases memory-scraping exposure and grant-revocation lag. If key caching is permitted, enforce scoping, expiry, isolation, and invalidation; never share a single cache across all tenants and never assume Java can deterministically scrub all bytes from the heap.

## 25. Policy-as-Data: Reviewable Encryption Matrix

To avoid teams inventing ad-hoc rules, maintain a **policy registry** mapping **label + asset + processing purpose + destination + key owner + controls**.

~~~yaml
# Example governance policy, NOT direct runnable KMS configuration.
policy_id: encryption_by_sensitivity
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_owner: data_protection_governance
security_owner: application_security
scope:
  assets:
    - orders
    - delivery_contacts
    - support_notes
    - partner_exports
    - backups_and_derived_copies
  environments:
    - production
baseline:
  secure_transport: required
  endpoint_identity_verification: required
  managed_storage_encryption: required
  prohibit_plaintext_secrets_in_logs: true
  enforce_purpose_and_row_field_authorization: true
  deny_unknown_or_unapproved_recipient: true
classifications:
  Public:
    approved_publication_version_required: true
    baseline_controls_apply: true
  Internal:
    access_scope: approved_internal_roles_and_objects
    key_management: managed_kms_or_approved_platform
  Confidential:
    require_data_minimization: true
    review_application_level_encryption_by_threat_model: true
    decrypt_scope: authorized_service_purpose_field_and_tenant
    export_requires_verified_recipient: true
    audit_plaintext: false
  Restricted:
    prefer_not_collecting_or_dedicated_secret_store: true
    key_isolation_review: required
    plaintext_export: deny_unless_specific_approved_workflow
    decrypt_authority: strictly_scoped_and_reviewed
assets:
  delivery_contact:
    classification: Confidential
    purpose_ref: assigned_delivery_fulfillment
    fields:
      - recipient_phone
      - delivery_address
    storage:
      encryption: application_level_aead_with_managed_dek
      envelope_format_version: AES-GCM-v1
      key_ref_source: trusted_key_registry
      aad_contract: tenant_record_field_v1
    authorized_decrypt_services:
      - approved_delivery_service
    query_access:
      require_row_tenant_and_assignment_checks: true
    exports:
      field_contract_ref: approved_delivery_partner_contract
      omit_unneeded_fields: true
  order_status:
    classification: Internal
    storage:
      encryption: managed_platform_storage_encryption
    authorized_decrypt_services: []
key_lifecycle:
  create_and_rotate: approved_kms_procedure
  prevent_nonce_reuse_per_key: true
  separate_production_and_test_keys: true
  require_recovery_testing: true
  compromise_action: security_incident_workflow
deletion:
  retention_source: approved_asset_specific_schedule
  reconcile_after_restore: true
  crypto_erasure_requires_key_scope_and_copy_review: true
audit:
  log_raw_key: false
  log_raw_plaintext: false
  log_access_decision_and_key_ref_only_when_needed: true
  evidence_retention_ref: approved_crypto_audit_schedule
review_triggers:
  - new_data_category
  - label_changed
  - new_decrypt_service
  - new_partner_or_export_channel
  - key_scope_changed
  - crypto_format_migration
  - new_backup_or_cache_copy
  - incident_or_compromise
~~~

**YAML does not enforce encryption automatically.** Verify that the actual DB/TLS/KMS/API/adapters are properly configured, encryption key policies are enforced, real fields are encrypted, and unauthorized services cannot decrypt. Setting **algorithm: AES-GCM-v1** in a metadata file while the service still writes plaintext is **non-compliant**.

### When Policy Allows Configured Exceptions

A workflow may require a specialized service to decrypt a Restricted field within a very narrow scope. Exceptions require **reason, owner/approver, purpose, field/row/tenant, key grants, expiration, audit, and non-bypassable constraints**. Never create **global_allow_decrypt=true** to resolve a single case.

### Key IDs Are Not Necessarily Harmless

Key references can allow inference of tenants, assets, or sensitive events. Audits should use **appropriate references, restricted permissions, and retention**; avoid exposing keyRef unnecessarily in user-facing logs.

## 26. Verifying Encryption: Don't Just Check an "Enabled" Flag

A cloud dashboard showing **"Encryption: On"** usually indicates one layer is enabled, **not that all copies, transit hops, and decryption rights** are properly governed. Outcomes must be measured boundary by boundary.

### Evidence Types

| Boundary | What to Verify | Appropriate Evidence |
| --- | --- | --- |
| **Client → API** | TLS, endpoint certificate, no verify-bypass settings. | Configuration/handshake checks and controlled client tests. |
| **Service → database** | Connection TLS and DB at-rest encryption. | Driver/DB config, key ownership, and tests showing unprotected connections are rejected. |
| **Application field → DB** | Sensitive fields are not stored plaintext in protected columns. | Integration tests with fixtures reading raw columns in test scope. |
| **Ciphertext integrity** | Invalid tags/nonces/AAD are rejected. | Negative tests flipping a byte and altering tenant/field context. |
| **KMS permission** | Only authorized services/purposes can unwrap/decrypt. | Valid/invalid identity tests, IAM policies, and audit metadata. |
| **Key rotation** | Valid legacy data still decrypts; new data uses approved keys/versions. | Migration/restore tests using key versions and synthetic datasets. |
| **Export/event** | Only permitted fields, correct recipients; no plaintext logged. | Contract tests checking serialized payloads, topic ACLs, and log fixtures. |
| **Backup** | Backups are encrypted and restorable when needed without widening access. | Restore rehearsals, KMS/backup permissions, and post-restore reconciliation. |
| **Retention/deletion** | Keys/ciphertexts/copies handled per schedule. | Ledgers, per-target outcomes, version checks, and exception reports. |
| **Incident** | Ability to identify compromised keys/scope and revoke access. | KMS access audits, runbooks, and tenant/asset separation tables. |

### Do Not Use Real Data as Proof

Create fixtures like **phone = 0000000000** or synthetic marker strings without real values; encrypt and read raw storage in a test environment to confirm no plaintext exists. Never dump production data or raw keys into logs as screenshot "evidence." Nor should you merely compare whether ciphertext differs from plaintext while ignoring **integrity, context-bound decryption, KMS permissions, and copies outside the DB**.

### States to Separate

- **CONFIGURED:** an encryption layer has been declared.
- **ENFORCED:** invalid requests are rejected and live data passes through the verified mechanism.
- **VERIFIED:** tests/reconciliations prove the protection layer covers the exact scope.
- **PARTIAL:** remaining stores/transit hops/key grants are unverified.
- **EXCEPTION/UNKNOWN:** insufficient facts or paths requiring review.

Never claim "all data is encrypted and protected" if you only checked the DB encryption flag without inspecting backups, exports, and data flows.

## 27. Test Matrix for Sensitivity-Based Encryption

### 27.1. Functional + Negative + Security Tests

| Test Group | Fixture/Condition | Passing Outcome |
| --- | --- | --- |
| **Valid encrypt/decrypt** | Synthetic UTF-8 value with Vietnamese diacritics. | Decrypts exact original bytes/content after authorized round-trip. |
| **Randomized encryption** | Encrypt same plaintext twice within key/context test limits. | Distinct nonces generated and ciphertexts typically differ; uniqueness controlled per design. |
| **Tampered ciphertext** | Flip one byte of ciphertext/tag. | AEAD verification fails; plaintext is never used. |
| **Tampered nonce** | Alter nonce or supply wrong length. | Fails safely with no fallback. |
| **Wrong key** | Use a different DEK. | Fails decryption; leaks no value. |
| **Wrong AAD** | Change tenant_ref, record_ref, or field_id. | Fails tag verification. |
| **Wrong tenant access** | Tenant A actor requests field B. | Denied prior to decryption; KMS not called out of scope. |
| **Wrong field permission** | Status API requests raw recipient_phone. | Denied or field omitted; decrypt permission not expanded. |
| **Missing classification** | Asset lacks confirmed label. | Provisionally protected; no auto-open export/decrypt bypassing policy. |
| **Malformed envelope** | Bad Base64, missing keyRef/version, truncated ciphertext. | Rejected without crash dumps/raw data; safe reason code. |
| **Legacy ciphertext** | Record using format/key v1 within valid retention. | Readable per migration policy or handled via plan; no silent weak fallback. |
| **Key rotation** | New KEK, legacy wrapped DEK. | Rewraps/unwraps accurately without losing active data. |
| **DEK compromise** | Simulate permission revocation and re-encryption need. | Scope containment, re-encrypt/incident plan; never claim rewrap resolved it. |
| **KMS denied** | Identity lacks decrypt privilege. | Fails closed on sensitive operations; no backdoor key. |
| **KMS outage** | KMS temporarily unavailable. | Retry/hold/degrade per policy; never logs plaintext/keys. |
| **TLS identity** | Connect to endpoint presenting wrong hostname cert. | Connection rejected; verification not disabled. |
| **Backend plaintext logging** | Fixture containing synthetic sensitive marker string. | Absent from logs/traces/tickets within test scope. |
| **Cache persistence** | Cache entries involving sensitive fields. | Proper permissions/TTL/encryption; no shared-cache leaks. |
| **Event schema** | Consumer needing only order status. | Receives no full address/phone even if broker encrypts. |
| **Object export versions** | Encrypted export file with older versions. | Managed copies and key/lifecycle follow policy; no unauthorized old version exposure. |
| **Backup restore** | Backup holding old data/keys. | Restores under authorization, preserves valid decryptability, reconciles deletions. |
| **Crypto-erasure** | Isolated test DEK with no unmanaged copies. | Concludes only within verified scope; never deletes keys shared with retained data. |
| **Search blind index** | Repeated values per tenant. | Equality search matches contract with no cross-tenant/enumeration; leakage reviewed. |
| **Schema evolution** | Add new sensitive field to entity. | Does not auto-leak into APIs/logs/exports or store plaintext against policy. |
| **Performance under load** | Synthetic realistic batch encrypt/decrypt sizes. | Meets approved SLOs without violating nonce/key rules for speed. |
| **Least privilege** | DB analyst has SELECT on ciphertext without KMS decrypt. | Cannot extract plaintext via tested paths; alternate bypasses checked. |

**Do not test only the happy path.** A solid cryptographic mechanism must **properly reject** tampered ciphertexts, wrong contexts, wrong keys, missing permissions, malformed formats, or untrusted connections.

### 27.2. Gherkin Acceptance Criteria

~~~gherkin
Feature: Sensitivity-aware encryption and controlled decryption

  Scenario: An authorized delivery worker decrypts only needed fields
    Given recipient phone is protected with application-level AEAD
    And the worker is assigned to the shipment in the correct tenant
    And the delivery purpose is approved
    When the delivery service requests the permitted contact field
    Then the service uses an approved key under its own identity
    And the decryption result is used only for the approved operation
    And unrelated purchase history is not loaded or exported

  Scenario: A database reader cannot decrypt a protected field
    Given the database stores an encrypted recipient phone
    And the reporting identity can query that encrypted column
    But the reporting identity has no approved decryption grant
    When the reporting identity tries to obtain the raw phone
    Then the key service denies its decryption operation
    And no raw phone is returned through another approved reporting path

  Scenario: Changing authenticated context invalidates ciphertext
    Given a field is encrypted with tenant and record bound to AAD
    When decryption uses another tenant or field context
    Then authenticated decryption fails
    And no partial plaintext is exposed in response or logs

  Scenario: Key service outage cannot bypass security controls
    Given a confidential field requires an authorized KMS operation
    And KMS becomes temporarily unavailable
    When an export attempts to decrypt the field
    Then the export follows the approved safe fallback
    And no static backup key or unapproved recipient is used

  Scenario: Backup restore respects deletion history
    Given a confidential field was deleted under a valid deletion rule
    And an older encrypted backup contains the field
    When the backup is restored
    Then current deletion decisions are reconciled before exposure
    And the field is not silently restored to active use

  Scenario: New fields cannot silently bypass classification
    Given an entity schema is extended with a sensitive property
    When the application builds an API and partner export
    Then the new property is not shared by default
    And its storage and key handling require a current policy mapping
~~~

These are **illustrative test scenarios**, not claims of execution on a real project. If test harnesses cannot observe KMS or storage providers, document **evidence limitations** and use appropriate authorized verification methods.

## 28. Protecting Test Data and Development Environments

Production cryptography implemented properly can still have its boundaries bypassed in dev/staging if teams:

- Copy the **production database** to staging just to test a status screen.
- Share **production KMS keys/decrypt identities** inside test environments.
- Log raw values or secrets when debugging encryption failures.
- Store test keys in repositories and then **reuse them in production**.
- Use real payloads to validate export schemas instead of synthetic fixtures.
- Restore data past its retention period into lab environments lacking deletion lifecycles.

### Appropriate Testing Practices

1. Use **fully synthetic datasets**, including Unicode, empty strings, multi-tenant records, and mock data across label tiers.
2. Use **test-only keys**, with zero production decrypt privileges.
3. Test failures by altering fixture **AAD, nonces, ciphertexts, keyRefs, and tenants**.
4. Use **contract tests** to catch unauthorized new fields in exports/events.
5. Test **backup restores and key rotations** in safely purgeable areas.
6. Restrict test-runner snapshots/traces since they may contain fixture plaintext; even with mock data, ensure real secrets never enter channels.

You never need real customer data to prove **AES-GCM or policy authorization** works properly.

## 29. End-to-End Scenario: Protecting Delivery Data

### 29.1. Context

A delivery platform holds data:

~~~text
order_ref, tenant_ref, customer_ref, delivery_status,
recipient_name, recipient_phone, delivery_address,
province_code, delivery_note, purchase_history,
support_history, api_integration_token, updated_at
~~~

Components:

- **Order Service:** manages orders and statuses.
- **Delivery Service:** needs delivery info for assigned orders.
- **Customer Support:** handles assigned cases.
- **Analytics:** counts orders by province/month.
- **Partner API:** sends minimal data to carriers.
- **Storage:** TDE-enabled database, Redis cache, object exports, logs, backups.
- **KMS/Secrets Manager:** stores keys and integration credentials.

The engineering team proposes: "Enable TDE and HTTPS across the whole system, treat all fields as protected, and grant one decrypt key to all services for operational ease." Evaluate why this proposal is insufficient.

### 29.2. Risk Identification

1. **One key for all services** allows analytics or status APIs to read unneeded raw contacts.
2. **TDE does not stop SQL readers** holding SELECT privileges from retrieving plaintext from the DB.
3. **TLS does not stop APIs from sending excess fields** to carriers or logging bodies post-TLS termination.
4. **Redis may hold full customer objects** even when screens only need status.
5. **Integration tokens should not be stored like ordinary fields** decryptable by every service.
6. **Analytics can compute KPIs from province_code** without raw delivery_address.
7. **Downloaded exports** reside with recipients and are not erased by DB encryption or link revocation.
8. **Backup/restore can resurrect deleted fields** unless deletion state is reconciled.
9. **Free-text notes** may contain unanticipated PII/secrets outside the schema, needing classification and collection minimization.
10. **Tenant and role isolation** remain mandatory even when ciphertext is AAD-bound.

### 29.3. Use-Case-Driven Design

| Use Case | Needed Output/Fields | Additional Protection Layers |
| --- | --- | --- |
| Customer viewing order status. | order_ref, delivery_status, updated_at for authorized orders. | TLS, row/tenant authorization; no contact decrypt grant. |
| Carrier delivering to address. | Assigned orders, delivery details required for delivery method. | App-level AEAD if required by threat model; decrypt authorized by carrier assignment; secure recipient channel. |
| Support resolving ticket. | Fields/contacts required for that specific case. | Role + case restrictions, decrypt auditing, do not expose full profile. |
| Provincial/monthly analytics. | province_code, period, status/aggregates. | Projections/aggregates, small-group checks, storage ACL; no raw address/phone. |
| External API integration. | Secret to authenticate connections, not a shared business asset. | Secret manager, usable only by integration service, rotation, and audit. |
| Partner export. | Contract fields and assigned rows, expiration limits. | Transport/file encryption when needed, recipient verification, link grants, and deletion rules. |

### 29.4. Target Data Flow

~~~mermaid
flowchart TD
    A[("Classified data inventory")] --> P["Purpose-to-field mapping"]
    P --> B["Field projection and access policy"]
    B --> E["AEAD protect Confidential fields"]
    K[("KMS / approved key registry")] --> E
    E --> DB[("Database / encrypted envelope")]
    DB --> S["Trusted delivery service"]
    K --> S
    S --> C{"Authorized tenant/assignment/purpose?"}
    C -- "No" --> X["Deny without plaintext"]
    C -- "Yes" --> M["Minimal decrypted fields"]
    M --> T["TLS + approved recipient"]
    DB --> R["Status and reporting projection"]
    R --> G["Aggregation + policy checks"]
    DB -. "Backup" .-> Z[("Encrypted backups")]
    DB -. "Retention" .-> D["Deletion + restore reconciliation"]
    T --> D
~~~

**Do not treat the diagram as an automatic security guarantee.** Real components must verify **DB queries, key grants, consent/processing conditions where applicable, owners, export policies, logging, and performance**.

### 29.5. An Incident Scenario

Suppose after a deployment, an error handler logs raw **plaintext recipient_phone** whenever downstream decryption fails. **Encryption at rest is still enabled**, yet data entered the logs. Remediation should include:

1. Stop raw data logging, restrict log access, and preserve necessary evidence.
2. Determine timeframe, record scope, storage systems, and authorized log readers; avoid copying raw logs into broad tickets.
3. Assess incident and stakeholder obligations per approved procedures.
4. Fix code, add regression tests using synthetic markers, and handle logs/copies per retention and applicable requirements.
5. Audit decrypt permissions: did the service even need this field on the failing path? If not, **remove the permission or omit the field from the query**.

**Rotating keys alone does not erase plaintext already written to logs.** This illustrates why data minimization, authorization, logging, and encryption must work together.

## 30. Practical Exercise: Encryption Policy for a Multi-Tenant Booking Platform

### 30.1. Prompt

A booking platform has fields:

~~~text
appointment_ref, tenant_ref, customer_ref, service_type,
location_code, appointment_status, appointment_time,
customer_name, contact_email, contact_phone,
free_text_note, payment_reference, auth_secret_ref
~~~

The system comprises a booking API, email/SMS reminder service, operations dashboard, payment partner, Redis cache, event broker, object storage exports, backups, and staging. The engineering team proposes:

- All data uses **a single shared DEK across all tenants**.
- Disable TLS certificate verification in staging, while staging may receive production data.
- Encrypt phone numbers using **AES-GCM with a fixed nonce** to ease duplicate lookups.
- Cache full AppointmentEntity objects in Redis since entries have a TTL.
- Enable TDE, then grant DB analysts KMS decrypt on all fields.
- Send full appointments to the payment partner to minimize contract count.
- Log plaintext in audits on decrypt errors for troubleshooting.
- Destroy old keys immediately upon rotation, including for backups still under valid retention.

### 30.2. Requirements

1. Create a **field × classification × purpose × threat × encryption/control** matrix; state rationale and limits for each choice.
2. Identify **at least eight** flaws in the proposal, distinguishing cryptographic flaws, permission flaws, and minimization flaws.
3. Design a **key hierarchy** across production, tenant, field, or asset groups; explain trade-offs in key count and restorability.
4. Write a **policy envelope** for contact_phone: algorithm/version, nonce, ciphertext/tag, keyRef, AAD context, and permission limits.
5. Explain why **fixed-nonce AES-GCM** must not be used for equality search; propose two alternative lookup approaches.
6. Design **two DTOs**: status screen and email/SMS reminder channel, avoiding collecting both channels when only one is needed.
7. Detail how to separate **KMS encrypt/decrypt grants** across booking, notification, analytics, and payment adapter.
8. Draw a data flow diagram across API, DB, Redis, broker, external export, logs, backups, and KMS.
9. Plan **KEK and DEK rotation**; distinguish rewrap from re-encrypt and assess backup impacts.
10. Propose how to handle a tenant migrating to another environment/storage region when data is bound to tenant/record AAD.
11. Write at least **ten test cases** covering tag tampering, wrong tenant, key denied, TLS verify, policy fail, new schema, cache/log leaks, backup restore, and decryption key rotation.
12. Describe handling when **keys or plaintext in logs** leak; do not claim key rotation alone resolves it.
13. Build a retention/deletion flow for **temporary calendar exports**, covering key/ciphertext versions, links, caches, recipients, and backups.
14. Design a metadata-based **quality metric dashboard**: coverage, encrypt/decrypt denials, KMS errors, unexpected plaintext, and policy exceptions, without logging raw personal data.

### 30.3. Reference Solution Guidance

| Item | Correct Approach |
| --- | --- |
| **Status screen** | Query minimal columns and row scope; no contact decryption needed. |
| **Email reminder** | Read email address conditionally; do not require phone by default. |
| **SMS reminder** | Read only the phone number needed for the selected channel; omit email if unused. |
| **Payment adapter** | Payment-purpose contract; omit support notes or unneeded contacts. |
| **Search** | Use identifiers/derived outputs or a reviewed blind index; never reuse nonces. |
| **Key management** | KMS/secret manager; permissions by service/tenant/purpose; test recovery. |
| **Logs** | Reason codes and metadata; no raw keys, tokens, plaintext, or full envelopes unnecessarily. |
| **Retention** | Purge exports past purpose per rules; check key scopes, versions/backups, and downstream. |

**Grading submissions** must check whether the solution genuinely **reduces data needing decryption**, rather than just picking strong algorithms while keeping every copy. A system can pass an encryption audit yet still over-process or over-share personal data.

## 31. Common Anti-Patterns

| Mistake | Risk | Remediation |
| --- | --- | --- |
| "Public does not need TLS." | Data/transit can be altered or endpoints spoofed. | Apply appropriate baseline transport security and endpoint verification. |
| "Confidential requires custom-written encryption." | Flaws in crypto protocols, nonces, tags, or key management. | Use approved primitives/libraries and security reviews. |
| Using Base64 as "encryption." | Content is trivially decoded. | Distinguish encoding from confidentiality. |
| Directly hashing phone numbers and calling them anonymous. | Easily guessed or linked; may remain identifiable. | Consider entropy, keyed tokens/indexes, purpose, and permissions. |
| Encrypting passwords with AES for login comparison. | Passwords recoverable if keys leak. | Use dedicated password hashing (e.g., Argon2id where appropriate). |
| Using AES-GCM with a fixed nonce. | Can severely break security. | Unique nonce per key, enforce usage limits. |
| Unauthenticated AES-CBC while ignoring errors. | Vulnerable to tampering or padding oracle attacks. | Use AEAD or vetted authenticated schemes. |
| Hardcoding DEK/KEK in source or CI output. | Key exposure and difficult rotation. | KMS/HSM/secret manager, scoped permissions, minimal logs. |
| Single key scope across all tenants/fields. | Huge blast radius and hard to revoke/erase narrowly. | Evaluate key separation based on threat model. |
| Analytics service holding decrypt rights on all fields. | Out-of-purpose PII exposure despite DB encryption. | Least privilege + projection + purpose/tenant checks. |
| Using @JsonIgnore instead of projection. | Full entity already loaded into the service. | Do not fetch unneeded fields from the source. |
| Encrypting full exports and sending to unauthorized partners. | Encryption does not fix over-sharing. | Verified recipient, field/row allowlists, and approved purpose. |
| Placing secrets in SQL logs, URLs, or error traces. | Secrets/PII replicated outside encrypted stores. | Never log raw values; enforce regression tests. |
| Assuming TDE blocks DBA SELECTs. | DB engine can decrypt for authorized readers. | Add DB policies and app-level encryption when threat model warrants. |
| Terminating TLS and leaving internal hops unprotected. | Plaintext data on networks behind gateways. | Protect every required trust boundary hop. |
| Disabling certificate verification in test environments. | Loss of endpoint authentication, MITM risk. | Use proper trust stores and test certificates. |
| Treating key rotation as immediately deleting all old keys. | Active data/backups become unrestorable. | Clear migration, recovery testing, and key lifecycle. |
| Assuming DEK rewrap resolves DEK compromise. | Compromised DEK can still decrypt old ciphertext. | Re-encrypt/new DEK as required by incident response. |
| Not testing wrong-tenant/field AAD. | Ciphertexts may be swapped across contexts in weak designs. | Bind stable AAD and run negative tests. |
| Using encryption to bypass retention. | Ciphertext and keys persist past expiry. | Deletion rules and copy management. |
| Deleting a shared KEK to erase one person. | Can destroy data belonging to many others. | Proper key scoping and thorough crypto-erasure assessment. |
| Encrypted backups restored into a public zone. | Decrypted plaintext exposed. | Restore permissions, key policies, and post-restore checks. |
| Using hardcoded backup keys during KMS timeouts. | Creates uncontrolled decryption backdoors. | Policy-approved fail-safe fallback, no bypasses. |
| Testing unnecessarily with production snapshots. | Spreads real data and prod keys to staging. | Synthetic fixtures, separate test keys, and data minimization. |
| Immediately assigning ciphertext a lower label than plaintext. | Keys/metadata and decryptability still exist. | Classify outputs by real risk; never auto-downgrade labels. |

## 32. Implementation Checklist for Sensitivity-Based Encryption

1. **Are assets/fields inventoried?** Do you know where data appears across DB, API, cache, broker, files, logs, backups, tests, and recipients?
2. **Is the purpose clear?** Which fields need not be collected, loaded, or shared?
3. **Are labels verified?** Never treat unlabeled = Public or downgrade output labels solely because data is ciphertext.
4. **Is the threat model concrete?** Are you defending against disk theft, DB readers, service compromise, or wrong recipients?
5. **Are all transit paths properly protected?** TLS, hostname/cert verification, and hops behind the gateway?
6. **Are at-rest controls enforced?** Databases, object storage, backups, Redis persistence, and replicas?
7. **Is field-level encryption needed?** Have you identified risks not addressed by TDE + authorization?
8. **Is AEAD used properly?** No custom crypto; unique nonce per key, tag, and stable AAD?
9. **Has key management been vetted?** DEK/KEK, KMS/HSM, key ownership, backups, grants, and rotation?
10. **Does key scope match impact?** Are production/test, tenants, and purposes separated where needed?
11. **Are decrypt permissions restricted?** Not granting every role/service permission to decrypt all fields?
12. **Are cross-tenant and IDOR prevented?** Checking object/field/recipient before decrypt or export?
13. **Does plaintext appear only when needed?** Excluded from debug logs, exceptions, caches, or broad events?
14. **Is there data that should be removed rather than encrypted?** Minimize before encrypting.
15. **Are search/indexes designed safely?** No fixed-nonce AES-GCM or unkeyed hashes for guessable data?
16. **Does ciphertext carry format/version metadata?** Tracks keyRef, nonce, tag, AAD contract for migration?
17. **Are tampering and wrong key/AAD tested?** Not testing only successful round-trips?
18. **Does KMS outage have safe fallback?** No hardcoded keys or fail-open permissions?
19. **Is KMS auditing minimal?** Sufficient to detect misuse without recording keys/PII?
20. **Are rotation and restore tested?** Valid data remains decryptable after rewrap/re-encrypt?
21. **Does crypto-erasure meet all conditions?** Key scope, copies, plaintext, and backups all evaluated?
22. **Are retention/deletion rules enforced?** Ciphertext, key material, audits, and exports are not kept indefinitely?
23. **Is post-restore resurrection prevented?** Ledgers and current policies reconciled?
24. **Are DLP/sharing policies enforced?** Encryption does not replace field/row/purpose grants for partners?
25. **Are schema and recipient changes tested?** New fields do not auto-expose plaintext or grant decrypt?
26. **Are owners and review triggers defined?** Changes to key scope, data, regions, partners, or services trigger reviews?

## 33. Summary

**Sensitivity-based encryption** is a challenge of **protecting the right boundaries and the right decryption privileges**, not simply picking an algorithm with a large bit count. A responsible design begins with **purpose, asset/field classification, exposure impact, and threat model**, then layers **TLS, storage/TDE, application-level AEAD, KMS/envelope encryption, and key lifecycles** according to identified needs.

The most sensitive data does not always need to be encrypted multiple times everywhere; often, the better protection is **not collecting the field, not loading the raw record, not granting decrypt permission, or not sharing with unneeded recipients**. When plaintext is genuinely required, enforce **permissions by actor/tenant/object/field/purpose**, restrict decryption locations, prevent unnecessary logging and caching, and test both cryptographic failures and authorization flaws.

Combining encryption with **classification, masking, data minimization, default-deny sharing, retention/deletion, and protection of backups and test data** keeps data governed throughout its lifecycle. Ultimately, what must be proven is not merely **"encryption enabled"**, but that **the right data is protected, only the right actors can decrypt it, no out-of-purpose plaintext copies exist, and real procedures govern changes to permissions, keys, or lifecycles**.
