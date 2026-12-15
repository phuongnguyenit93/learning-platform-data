# Highly sensitive: classifying and protecting highly sensitive data

## Learning objectives

After this lesson, learners will be able to:

1. Explain **highly sensitive** as a classification level in an internal policy, distinguishing sensitivity level from **data category** and specific legal requirements.
2. Assess impact if data is leaked, altered, misused, or becomes unavailable to determine appropriate protection levels.
3. Recognize data likely belonging to the highest tier—such as authentication secrets, signing keys, and personal records carrying major harm risk—as well as cases requiring contextual review before concluding.
4. Apply least privilege, isolation, encryption, masking, sharing limits, collection reduction, retention, and deletion based on real risk.
5. Design labels, metadata, approval workflows, and tests to protect data across APIs, databases, logs, copies, test data, and derived datasets.
6. Analyze a scenario involving highly sensitive data and prove the policy is enforced rather than merely attaching a label.

> **Core idea:** The **HIGHLY_SENSITIVE** label must drive verifiable protection decisions: **who may process it, for what purpose, using which fields, where, for how long, how it is shared, and how it is deleted**.

This lesson belongs to the **Classification Levels** section of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The overall module goal is designing classification and minimization policies from inventory, labeling, defining purpose and sharing scope, to masking, retention, deletion, and protecting logs, copies, and test data across the full lifecycle.

## 1. What is Highly sensitive?

**Highly sensitive** is what an organization calls the data group whose unauthorized access, disclosure, modification, misuse, or unavailability **could create particularly severe impact**, or require tight safeguards under policy and applicable requirements.

This is an **illustrative classification level name**, not a mandatory tier or one defined identically across every standard and legal system. An organization may name its highest tier **RESTRICTED**, **TOP SECRET**, **CRITICAL**, or something else. What matters is **clearly defining criteria and handling data consistently**, rather than choosing an intimidating name.

For example: a **private key used to sign transactions** can allow an attacker to forge transactions if leaked; thus it typically demands very high controls. Meanwhile, a contact email legitimately published in a document for an appropriate purpose does not automatically carry the same tier as a signing key. Evaluation relies on **data, context, exploitability, and impact**, rather than merely scanning for keywords in column names.

### 1.1. Three distinct concepts

| Concept | Answers the question | Example |
|---|---|---|
| **Data category** | What kind of data is this? | HEALTH_INFORMATION, AUTHENTICATION_SECRET, PERSONAL_CONTACT |
| **Sensitivity / classification level** | What is the risk and required protection level? | INTERNAL, CONFIDENTIAL, HIGHLY_SENSITIVE |
| **Handling requirements** | What must the system do to protect it? | Task-based access, use secret manager, restrict exports, audit, delete per policy |

A column tagged **data_category=HEALTH_INFORMATION** helps identify the information type, yet its classification level must still account for content, impact, identifiability, record volume, and processing location. A classification code of **HIGHLY_SENSITIVE** likewise does not automatically encrypt or block access unless enforcement controls exist.

### 1.2. Distinguishing from legal "sensitive personal data"

Some legal frameworks define **sensitive personal data**, **special categories of data**, or data types subject to additional processing conditions. Those are legal concepts with specific scopes and obligations.

**HIGHLY_SENSITIVE in an internal classification scheme is not automatically identical to those legal categories**:

- An administrative API key can be **HIGHLY_SENSITIVE** due to system risk, even though it is not personal information.
- A regulated data type may require an additional legal review step **regardless** of its internal label.
- The same type of personal data can carry different impacts when standalone, when aggregated, when released under controlled disclosure, or when concerning vulnerable groups.

Store **data category flags and applicable requirements** separately from **sensitivity level**, so obligations are never missed and wrong inferences are not drawn from a single label.

## 2. Placing Highly sensitive in a classification scale

An illustrative four-level taxonomy:

| Level | Short description | Context-dependent examples | Typical handling |
|---|---|---|---|
| **PUBLIC** | Approved for public release | Approved website user guides | Integrity protection, release workflow |
| **INTERNAL** | Internal organizational use, not public by default | Internal operational docs without high-sensitivity info | Authentication, business-need permissions |
| **CONFIDENTIAL** | Disclosure or misuse could cause significant harm | Order records with personal addresses and emails | Role/purpose-based permissions, encryption, masking, audit |
| **HIGHLY_SENSITIVE** | Disclosure, alteration, or misuse could cause very severe impact | Transaction signing secrets, high-risk identity records | Ultra-narrow permissions, isolation, dedicated key/secret management, export controls, enhanced monitoring |

The scale above is **not** a legal formula or universal standard. Level names, tier counts, and exact boundaries must be defined in each organization's **classification policy**.

### 2.1. What does raising the protection level mean?

A higher tier must translate into clearer requirements. For instance:

- Fewer roles and systems allowed to read plaintext.
- Access opened only for specific tasks/purposes, scoped by record, time, or environment.
- Fewer storage and duplication locations; potentially requiring **secret managers, HSMs, isolated data zones**, or specialized data-type mechanisms.
- Blocking or requiring approval for bulk exports and external sharing.
- Encryption and key management with commensurate controls.
- More effective monitoring, auditing, and anomaly handling.
- Retaining only for a justified necessary period; governing deletion, invalidation, revocation, or secret rotation where appropriate.

This does not mean systems must apply every conceivable mechanism to every field. **Data type and threats** dictate appropriate controls: signing keys require dedicated key management; customer records require access controls and display limits; data used for statistics can be aggregated before sharing.

### 2.2. Must the highest tier apply to the entire table?

A table containing **order_id**, product name, delivery address, and payment token may hold fields with different risks. Depending on storage, controls, and data separation capability:

- Stores holding the most sensitive data may need **commensurate system-level protection** to prevent side-channel access.
- Columns may carry **individual labels** for accurate masking, authorization, and exports.
- A reporting service needing only a **derived dataset** should not receive read permission to the entire table just because a few columns are low-tier.

When a payload mixes multiple tiers that cannot be safely separated, apply **protection sufficient for the most sensitive part** of the payload. If sensitive parts have been removed via verifiable transformations, the derived set can be **re-evaluated**, but never downgrade merely by renaming a file or encrypting it.

## 3. Criteria for identifying Highly sensitive data

Classification must rest on **reasonably foreseeable consequences** and processing circumstances, not a gut feeling that data sounds private.

### 3.1. Assessment dimensions

| Dimension | Question | Signs warranting a very high tier |
|---|---|---|
| **Confidentiality** | If leaked, who could be harmed and how? | Exposing vulnerable identities, authentication secrets, or data leading to severe harm |
| **Integrity** | If altered, what consequences could follow? | Forging payments, altering critical medical info, or corrupting vital entitlement decisions |
| **Availability** | If lost or inaccessible, what is the service impact? | Disrupting essential operations or critical safety systems |
| **Exploitability** | Can an unauthorized recipient use the data immediately or are extra conditions needed? | High-privilege keys, active tokens, easily spoofed identity data |
| **Linkability** | Can joining with other data re-identify individuals? | Datasets with stable identifiers and rare personal traits |
| **Scale** | How many people, transactions, or systems are affected? | Large datasets or bulk access privileges |
| **Context and expectation** | Why was data collected, and what do subjects expect? | Secondary use causing major harm; subjects unable to protect themselves |
| **Legal / contractual duties** | Are there specialized obligations or restrictions? | Data under heightened protection rules per applicable regulations |
| **Recipients and exposure** | Who and which systems will the data pass through? | Multiple external parties, weak control environments, or bulk export risk |
| **Recovery potential** | Can compromised values be revoked, replaced, or remediated? | Secrets already used, immutable personal traits, long-lasting harm |

Impact can be severe **even when incident probability is not rated high**. Risk estimation and classification scales must follow published organizational criteria. Never conclude "safe" merely because no prior incident has occurred.

### 3.2. Scenario examples for classification

| Asset | Level to consider | Rationale and boundaries |
|---|---|---|
| Private key signing tokens or transactions in production | Usually **HIGHLY_SENSITIVE** | Can be abused for impersonation; store in dedicated key/secret management |
| Plaintext passwords | Needs very high controls; **do not store** | Sound design avoids retaining plaintext passwords; use appropriate secure authentication storage |
| API key with system admin privileges | Usually **HIGHLY_SENSITIVE** | Takeover risk; requires narrow scope, secret management, and rotation |
| Identifiable health records of many individuals | Potentially **HIGHLY_SENSITIVE** | Major privacy impact; assess by content, purpose, risk, and applicable requirements |
| List of individuals at safe shelters | Potentially **HIGHLY_SENSITIVE** | Location/address combined with identity can cause physical harm |
| Customer email for sending invoices | Usually needs protection; exact tier depends on context | Not automatically highest tier merely because it is personal data |
| Monthly order count report over sufficiently large groups | Potentially lower after evaluation | Must check confidential business info and re-identification risk |
| Internal reference code | Depends on feature and lookup path | If the code grants unauthenticated profile access, risk increases |
| Bulk export with emails, addresses, and transaction histories | May warrant higher protection tier | Scale, linkability, and exploitability exceed single fields |

**Do not hard-bind every data type to one permanent tier.** An organization may set a baseline minimum by data type, then **elevate based on impact and context**. Downgrading requires justification, an approval workflow, and verification evidence.

## 4. Situations that raise sensitivity levels

### 4.1. Aggregated volume

A single email typically carries different risk than **a list of millions of emails linked with addresses, order histories, and login events**. Scale significantly increases phishing, tracking, and mass exploitation potential.

### 4.2. Combination and inference

A table containing order counts by region may be low sensitivity. If joined with **timestamps, precise locations, user identifiers, and service records**, the organization can infer sensitive personal habits or traits. **Datasets produced after a JOIN must be re-evaluated** rather than copying old labels out of habit.

### 4.3. Access privileges attached to data

A token restricted to reading sample documentation and a token authorized to delete production do not have equivalent impact. **Scope, lifetime, environment, and exploitable privileges** affect protection requirements.

### 4.4. System and recipient transitions

A field stored in a restricted zone may incur new risks if exported to laptops, spreadsheets, partners, or observability tools. **Classification does not change automatically by location**, yet risk assessments, controls, and sharing authorizations must be reviewed.

### 4.5. Transformed data

**Masking, hashing, tokenization, encryption, and aggregation** have distinct effects:

- **Masking:** reduces visible characters, though plaintext may still sit at the source.
- **Hashing:** predictable inputs or small value domains can be guessed/matched; hashing does not automatically make data anonymous.
- **Tokenization:** reduces exposure of raw data in some systems, yet the mapping store remains sensitive.
- **Encryption:** protects confidentiality if keys are properly managed; decrypted data remains sensitive in content.
- **Aggregation:** can reduce identifiability, yet small groups and rare traits can still expose individuals.

Therefore, **never automatically downgrade HIGHLY_SENSITIVE** after a transformation without reviewing reconstructability, linkability, decryption permissions, and output purpose.

## 5. Classification workflow for the Highly sensitive level

A workflow may begin with automated discovery, yet decisions require solid evidence and authority.

~~~mermaid
flowchart TD
    A["Inventory assets, sources, and purposes"] --> B["Detect data, secrets, and sensitive traits"]
    B --> C["Assess impact, exploitability, scale, and requirements"]
    C --> D{"Belongs to HIGHLY_SENSITIVE?"}
    D -- "Insufficient evidence" --> E["Apply safe restriction and route to owner review"]
    D -- "Yes" --> F["Approve level and rationale"]
    D -- "No" --> G["Apply evidence-backed appropriate level"]
    E --> C
    F --> H["Tag asset/field, purpose, and policy ID"]
    G --> H
    H --> I["Enforce access, masking, storage, sharing, retention"]
    I --> J["Test and audit actual data paths"]
    J --> K{"Source, permissions, purpose, or processing changed?"}
    K -- "Yes" --> C
    K -- "No" --> J
~~~

### Step 1 — Inventory data and systems

Identify asset IDs, owners, storage locations, fields, sources, processing purposes, recipients, and copies. Do not omit APIs, events, caches, logs, backups, staging, exports, or test datasets.

### Step 2 — Identify data types and impact

Use schemas, business docs, data discovery/DLP, or controlled sample checks. Finding columns named **token**, **secret**, or **health** is only a signal; inspect **actual content and function**. Avoid recording real secret values in classification records.

### Step 3 — Make the decision

Data owners and relevant roles assess consequences of disclosure/alteration/loss, scale, recoverability, purpose, applicable requirements, and re-identifiability. Record **rationale, rule version, approver, and review date**.

### Step 4 — Apply labels

Labels can be placed at dataset/table/column, object storage, or catalog level. Attach sensitivity level alongside **data_category**, **purpose**, **retention_policy_id**, and **review_state**; do not rely on an arbitrary tag to replace the full decision.

### Step 5 — Bind enforcement controls

Enforce identity, role, purpose, record scope, and timing; secure storage and secrets; restrict recipients, exports, logs, testing, and backups. Controls should sit on every path that can reach the data, including SQL and background jobs.

### Step 6 — Verify and review

Re-evaluate after new columns, permission changes, vendor changes, dataset joins, purpose shifts, or retention/deletion updates. An unreviewed stale label can cause both **under-protection** and **excessive blockage**.

## 6. Protection policy corresponding to Highly sensitive

A policy must translate from a label into system actions.

| Control layer | Requirements to consider for HIGHLY_SENSITIVE | How to verify |
|---|---|---|
| **Collection** | Collect only fields strictly needed for clear purpose; avoid plaintext when alternatives exist | Review forms, API contracts, SDKs, and payloads |
| **Authorization** | Least privilege; permissions by task/purpose/record; temporary access when appropriate | Allow/deny tests, inspect service accounts |
| **Authentication** | Risk-appropriate authentication for users and workloads with sensitive access | Check configs and privilege-escalation paths |
| **Storage** | Appropriate encryption, privilege separation, key management, store isolation | Store configs, KMS/secret manager, permission reviews |
| **Data transit** | Authenticated and encrypted channels, right recipients, only needed fields | Trace data flows, contract tests |
| **Masking** | Do not return plaintext except for required tasks; UI masking alone is insufficient | Test APIs, SQL, BI, exports |
| **Sharing** | Approve recipients/purposes, field allowlists, limit volume and duration | Reconcile agreements and actual payloads |
| **Export** | Restrict or require risk-based approval; audit and control outputs | Attempt unauthorized bulk exports |
| **Logs / monitoring** | Never log excess secrets/plaintext; audit actions enough to investigate | Check logs, traces, errors, and redaction |
| **Backup** | Protection matching source, restore permissions, clear retention limits | Check snapshots, restores, and reconciliation |
| **Test / dev** | Synthetic data by default; real-data exceptions approved and controlled | Inspect sources, fields, and environment permissions |
| **Retention / deletion** | By purpose/asset type; revoke or destroy secrets where appropriate | Deletion jobs, evidence, copy handling |
| **Incident response** | Detect leaks, contain, revoke credentials/keys, assess impact per workflow | Drills with mock data and audit logs |

Encryption, permissions, audits, and retention complement one another. **Turning on encryption-at-rest alone is insufficient** if an application account is allowed to decrypt and return millions of records.

### 6.1. For authentication secrets: prefer not storing when unnecessary

For user passwords, secure authentication mechanisms and **storing password verifiers using an appropriate brute-force-resistant password hashing algorithm** are generally needed instead of storing or outputting plaintext passwords. For revocable tokens, consider lifetimes, scopes, and revocation workflows; for signing keys, consider key management infrastructure and usage permissions separated from key reading.

Do not apply the same technique to every data item: a shipping address cannot be hashed if the application genuinely must decrypt it to deliver; instead, manage permissions, transit channels, retention, and recipient limits.

### 6.2. Isolation does not necessarily mean a separate database

Depending on risk and infrastructure, separation can use:

- Dedicated secret stores or key vaults.
- Schemas/tables/services with independent permissions.
- Purpose-specific views and column/row-level permissions.
- Processing infrastructure with clear environment boundaries.
- Aggregated data stores for BI to avoid granting plaintext permissions.
- Isolated service accounts without default export privileges.

Choose mechanisms based on **ability to block unauthorized access paths**, not merely how clean an architecture diagram looks.

## 7. Data minimization still applies to ultra-sensitive data

The first line of risk reduction is often **not collecting or transferring unnecessary data**.

| Need | Over-collecting / over-permissioned design | Better approach |
|---|---|---|
| Verify user meets age threshold | Keeping birthdate and full ID images across all services | Pass threshold result or minimal evidence where appropriate |
| Deliver orders | Including address and contact phone in every system event | Transmit only to approved delivery tasks |
| Transaction statistics | Granting read access to entire customer and payment tables | Create aggregated/de-identified sets per need |
| API authentication | Logging API keys for debugging | Log safe key identifier and auth outcome |
| Diagnose payment errors | Storing raw requests containing credentials | Log error codes, statuses, controlled trace IDs |
| Test billing | Copying production DB with sensitive data | Use mock datasets covering edge cases |
| Check access rights | Letting support staff download entire data stores | Restrict to assigned records, masked by default |

**High classification does not legitimize indefinite retention.** On the contrary, high sensitivity makes checking necessity, sharing, and retention even more critical. Distinguish **data needed for processing** from **data needed for plaintext display**, and **business retention needs** from **retention required by separate legal basis**.

### 7.1. Recipient-based minimization

A service provider should receive only the minimum data to fulfill its contract. For example, a delivery gateway may need the address of **assigned orders**, not payment tokens or support notes holding unrelated sensitive info.

Before sending, ask:

1. Does the recipient have an approved purpose and scope?
2. Can plaintext fields be replaced with reference IDs or transformed outputs?
3. Do they need the whole dataset or only assigned records?
4. How long will they store it, where will they copy it, and how will they delete it?
5. Are the recipient's access permissions and logs protected at a commensurate level?

## 8. Metadata template for labeling Highly sensitive

Structured metadata helps systems unify policies. Below is an example for **a signing key asset**, containing descriptive metadata only and no real secrets:

~~~yaml
asset_id: security.transaction_signing_key
asset_type: SECRET_REFERENCE
data_category: CRYPTOGRAPHIC_KEY
sensitivity: HIGHLY_SENSITIVE
classification_decision:
  state: APPROVED
  reason_code: HIGH_IMPACT_IMPERSONATION_RISK
  owner_id: security_key_owner
  policy_version: "1.0"
allowed_purposes:
  - TRANSACTION_SIGNING
allowed_operations:
  - SIGN_USING_APPROVED_KEY_SERVICE
prohibited_operations:
  - READ_RAW_KEY_MATERIAL
  - EXPORT_RAW_KEY_MATERIAL
storage_policy_id: KEY_PROTECTION_V1
retention_policy_id: KEY_LIFECYCLE_V1
access_policy_id: SIGNING_WORKLOAD_V1
review_triggers:
  - NEW_RECIPIENT
  - NEW_ENVIRONMENT
  - KEY_COMPROMISE
  - PERMISSION_CHANGE
~~~

In this design, the application may be allowed to **ask the signing service to perform a signing operation** without **reading the raw private key value**. This illustrates architectural data and privilege minimization.

The IDs and states above only illustrate structure; real policies must clearly define conditions, approvers, durations, and enforcement mechanisms.

### 8.1. Metadata for a highly sensitive personal data field

~~~yaml
asset_id: assistance.cases.sensitive_note
asset_type: COLUMN
data_category: SENSITIVE_CASE_NOTE
sensitivity: HIGHLY_SENSITIVE
purpose_id: ASSIGNED_CASE_ASSISTANCE
classification_decision:
  state: APPROVED
  owner_id: assistance_data_owner
  reason_code: HIGH_IMPACT_IF_DISCLOSED
necessity:
  status: CONDITIONAL
  required_when: "assigned_case_requires_this_detail"
access:
  policy_id: ASSIGNED_CASE_SPECIALIST_V1
  default_visibility: REDACTED
  export_allowed: false
retention_policy_id: RET_SENSITIVE_CASE_NOTE_V1
review_state: APPROVED
~~~

A free-text note field can accumulate more information than intended. Beyond labeling, design **input restrictions, user guidance, redaction, log checks, display permissions, and deletion**. Do not wait until after collection to discover the system stored excess information.

### 8.2. Labels must be protected from unauthorized alteration

If someone with read access can also change **HIGHLY_SENSITIVE** to **PUBLIC**, label-driven automation can be defeated. Systems should:

- Restrict permissions to edit classifications and policies.
- Record version history, editor, rationale, and effective date.
- Require proper review when downgrading or expanding recipients.
- Handle unlabeled or expired-label data with **safe defaults**.
- Verify label propagation across copies and derived datasets.

An **APPROVED** label in a config file is only meaningful if traceable to a valid decision; never treat it as self-proving approval.

## 9. Accessing and displaying Highly sensitive data

### 9.1. Permissions by purpose, role, and record

An employee with a **SUPPORT** role should not automatically view every sensitive case. Combine:

- Authenticated user or workload identity.
- Role and **active assigned task**.
- Approved purpose.
- Specific records within assigned scope.
- Action type: read, edit, export, delete, share.
- Time/environment conditions and classification level.
- Enhanced steps like special approval, strong authentication, or temporary access where appropriate.

Pseudocode example:

~~~text
function readSensitiveCase(actor, caseId, purpose, operation):
    policy = purposeRegistry.lookup(caseId, purpose)

    if policy is missing or policy.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.isAssignedTo(caseId):
        return DENY

    if not actor.hasPermission(purpose, operation, caseId):
        return DENY

    if operation == EXPORT_BULK:
        return DENY_UNLESS_SEPARATELY_APPROVED

    if operation == READ_SUMMARY:
        return ALLOW_REDACTED_VIEW_AND_AUDIT

    if operation == READ_REQUIRED_DETAIL:
        return ALLOW_MINIMAL_FIELDS_AND_AUDIT

    return DENY
~~~

This is a logical model; real controls must rely on trusted server-side role and workflow data. Never accept a client-supplied **purpose** as sufficient proof to grant access.

### 9.2. Masking, redaction, and tokenization

| Measure | When suitable | Limitations |
|---|---|---|
| **Display masking** | Viewers only need partial recognition | API/DB still hold plaintext; must not leak via export |
| **Redaction** | Outputs or logs do not need sensitive details | Must verify all output paths and reversibility |
| **Tokenization** | Services only need reference codes while raw data stays in controlled zone | Token mapping store must still be protected |
| **Aggregation** | Analytics only need group statistics | Small groups or joined sources can re-identify |
| **Encryption** | Protecting data at rest/in transit | Users/apps with decryption access still need limits |
| **Purpose-appropriate hashing** | Checking values without storing originals in some cases | Does not replace all controls, especially for guessable data |

**Do not use masking to replace removing unneeded data.** If reporting only needs total counts, it is better **not to feed sensitive note columns** into that pipeline at all.

## 10. Protection lifecycle: from collection to deletion

### 10.1. Collection and input validation

- Define specific purpose before requesting sensitive fields.
- Collect only when needed; do not mark all fields mandatory by default.
- For file uploads/free-text notes, consider content limits and handling unexpected data.
- Avoid putting secrets in URLs, query strings, or easily logged parameters.
- Check whether SDKs, telemetry, and support tools collect extra information.

### 10.2. Processing and sharing

- Build a data flow map showing sources, services, stores, events, recipients, and decryption points.
- Authorize actions by purpose and record; block improper bulk queries.
- Put minimal fields in events and APIs; do not serialize whole business objects for convenience.
- Check propagation into BI, analytics tools, partners, and background jobs.
- If purpose changes, re-review necessity, classification, and processing conditions before opening new flows.

### 10.3. Retention

**Retention** answers **until when** data must be kept per purpose, obligation, and policy. The HIGHLY_SENSITIVE label does not mandate deletion after a fixed day count.

Determine:

- Retention clock start: upon collection, order completion, case closure, or token expiration?
- Which purposes remain active and which data is genuinely needed?
- Are there legal-hold restrictions such as investigation/dispute/specific obligations?
- Do read permissions on restricted archive data differ from active data?
- Where do copies exist and what policy governs each location?
- If a temporary hold exception exists, who approved it, until when, and is it re-reviewed?

### 10.4. Deletion, revocation, and secret destruction

Personal data, keys, and tokens have distinct termination mechanisms:

- **Case records:** delete or transform appropriately when retention basis ends; verify secondary tables, exports, and derived data.
- **Session tokens:** expire, revoke, or invalidate per authentication lifecycle.
- **API keys:** deactivate/rotate when no longer needed or suspected exposed, while handling authorized stored copies.
- **Cryptographic keys:** follow management, revocation/destruction/rotation workflows aligned with operational needs and data still requiring decryption.
- **Backups:** handle via retention policies, restore controls, and mechanisms ensuring expired data does not return to unauthorized active use.

Never claim **DELETE on the primary database** erases all copies instantaneously. Execution evidence, retry mechanisms, and per-location exception handling are needed.

## 11. Highly sensitive in logs, backups, testing, and AI

### 11.1. Logs, traces, and monitoring

A common mistake is securing keys in a secret manager yet writing **key or token values** to logs on errors. The log store then becomes an unintended copy of the secret.

Log design should:

- Record **event type, timestamp, outcome, trace ID, error code**, and safe identifiers if needed.
- **Never log** passwords, private keys, access tokens, sensitive case contents, or full request bodies by default.
- Enforce redaction at middleware, application, collector, and storage points as appropriate.
- Restrict log readers, retention duration, and log export capabilities.
- Test with mock data to catch sensitive values slipping into logs.

Auditing access to sensitive records may require **who performed what action and when**, but does not mean audit logs must hold the full accessed **values**.

### 11.2. Backups and recovery

Backups holding copies of HIGHLY_SENSITIVE data must receive commensurate protection, including access controls, encryption, key management, storage location, and retention cycles. **Restore** permissions can create fresh copies and must be controlled and audited.

Recovery testing must verify expired or deletion-eligible data is handled per policy after systems restart. Old backups must not become a silent backdoor restoring rights to use revoked data.

### 11.3. Staging and test data

Copying production to staging exposes highly sensitive data to environments with broad accounts, debug tools, or contractors. Prefer **synthetic data** matching structures and distributions needed for tests. If real data is strictly necessary and meets processing conditions, require an approved exception, field reduction, environment controls, permissions, duration limits, and clear deletion procedures.

**Pseudonymization** or swapping customer names does not guarantee anonymity if mapping keys or linkable attributes persist.

### 11.4. Analytics and AI

AI training, evaluation, or inference purposes can create new data paths. A set of sensitive notes can appear in prompts, vector stores, datasets, checkpoints, feedback logs, or evaluation reports.

Ask:

1. Are plaintext or individual-level data needed for this purpose?
2. Can synthetic, aggregated, or de-identified datasets be used?
3. Which systems/vendors receive and store the data?
4. Will the data be reused for training or secondary purposes out of scope?
5. Can sensitive info be reconstructed or inferred from embeddings/outputs?
6. How are retention, permissions, and deletion managed for generated artifacts?

Never treat masked prompts or embeddings as public data by default. Derived datasets require re-assessing risks and handling policies.

## 12. Architecture example: protecting sensitive data in a transaction platform

Suppose an e-commerce service must confirm payments, sign transaction events, and produce operational reports. The system handles order info, delivery addresses, payment references, and **transaction signing keys**.

The flows below are an illustrative architecture distinguishing where data should be processed:

~~~mermaid
flowchart LR
    U["User"] -->|"Minimal order data"| API["Checkout API"]
    subgraph APP["Application zone"]
        API --> O["Order Service"]
        O --> DB[("Orders DB")]
        O --> SIG["Signing Adapter"]
        O --> EVT["Event Bus"]
        O --> LOG["Filtered Logs / Traces"]
    end
    subgraph SEC["Key management zone"]
        KMS["Key Service / HSM"]
    end
    subgraph REPORT["Reporting zone"]
        AGG["Aggregation Job"] --> BI[("Reporting Store")]
    end
    subgraph BACK["Backup zone"]
        B[("Controlled Backup")]
    end
    SIG -->|"Signing request, no raw private key"| KMS
    KMS -->|"Signature / result"| SIG
    DB -->|"Fields needed for aggregation"| AGG
    DB -->|"Policy-driven snapshot"| B
    EVT -->|"Event with field allowlist"| C["Authorized Consumer"]
~~~

Points to note:

- **Private key:** kept in the key management service; workloads call signing operations with proper permissions without retrieving raw key material.
- **Orders DB:** classify contact, address, and payment reference fields separately; enforce record-scoped read policies.
- **Event Bus:** send only details needed by consumers; do not serialize full customer profiles.
- **BI:** use evaluated outputs; do not receive per-person sensitive fields by default.
- **Logs:** apply redaction and inspect logged data at every layer.
- **Backups:** protect and retain/delete per policy, with restore conditions and reconciliation.

Diagrams do not replace live configuration. Confirming controls are effective requires checking payload schemas, KMS, IAM, and SQL permissions, log collectors, and egress paths.

### 12.1. Classification and control matrix

| Asset | Category | Suggested tier | Purpose | Core controls |
|---|---|---|---|---|
| transaction_signing_key | CRYPTOGRAPHIC_KEY | HIGHLY_SENSITIVE | TRANSACTION_SIGNING | No raw key export, restrict sign operations, rotation/audit |
| payment_provider_credential | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE | PAYMENT_INTEGRATION | Secret manager, narrow scope, no logging |
| orders.shipping_address | PERSONAL_LOCATION | CONFIDENTIAL or higher per impact | PHYSICAL_DELIVERY | Process only assigned orders, masking, limit sharing |
| orders.payment_reference | TRANSACTION_REFERENCE | Per impact and queryability | PAYMENT_CONFIRMATION | Do not treat reference IDs as harmless if they query transactions |
| daily_order_count | AGGREGATED_METRIC | Classify post-assessment | OPERATIONS_REPORTING | Check small groups, reporting permissions |
| log.auth_error | SECURITY_EVENT | Per actual content | INCIDENT_DIAGNOSTICS | Exclude secrets, audit and TTL |
| order_db_backup | BACKUP_DATA | Protect per source content | DISASTER_RECOVERY | Encryption, restore controls, retention |

### 12.2. An attack scenario to prevent

**Scenario:** a reporting service account has read permission across the entire Orders DB, and middleware logs request bodies on API errors. An attacker compromises the reporting account and attempts bulk queries of records with addresses; meanwhile, logs contain payment tokens.

The protective system must:

1. Strip reporting service permissions from unneeded columns and switch to aggregated datasets.
2. Restrict queries by purpose and service account scope.
3. Never store raw tokens in logs; audit existing logged records and log export destinations.
4. Monitor anomalous queries; maintain workflows to revoke credentials, assess impact, and remediate.
5. Check affected copies in backups, BI, and staging.
6. Update data maps, classifications, and tests to prevent recurrence.

Placing a **HIGHLY_SENSITIVE** label on payment keys while letting logs capture keys or tokens is still a protection failure.

## 13. Policy testing for Highly sensitive data

### 13.1. Permission and access path tests

~~~text
GIVEN asset.classification = HIGHLY_SENSITIVE
AND   actor = reporting_service
AND   purpose = OPERATIONS_REPORTING
WHEN  actor requests raw sensitive fields
THEN  deny the request
AND   record a safe audit event

GIVEN actor = approved_signing_workload
AND   purpose = TRANSACTION_SIGNING
WHEN  actor requests SIGN operation
THEN  permit signing through the key service
AND   never return raw private key material

GIVEN actor = unassigned_support_agent
WHEN  actor requests a sensitive case note
THEN  deny, regardless of broad SUPPORT role
~~~

### 13.2. Non-leakage tests into side channels

~~~text
GIVEN a controlled fake secret value is present in a test request
WHEN  the application handles success and error paths
THEN  the fake secret does not appear in logs, traces or error responses

GIVEN an event consumer only needs order_id and status
WHEN  order creation publishes its event
THEN  the event excludes address, credentials and sensitive notes

GIVEN a non-production test dataset is generated
WHEN  source and field checks run
THEN  it contains no unapproved production HIGHLY_SENSITIVE records
~~~

Use **identifiable dummy values in test environments** to test for leaks; never put real production secrets into tests or test outputs.

### 13.3. Retention and reclassification tests

~~~text
GIVEN a sensitive temporary token has expired
WHEN  lifecycle processing executes
THEN  the token is unusable
AND   copies follow the applicable cleanup policy

GIVEN a new recipient is added to an existing data flow
WHEN  the flow is evaluated
THEN  purpose, necessity, classification and sharing decisions
      are reviewed before granting access

GIVEN a dataset contains HIGHLY_SENSITIVE source fields
WHEN  an aggregation pipeline publishes derived output
THEN  output receives a documented classification decision
AND   its access policy matches the assessed re-identification risk
~~~

### 13.4. Quality metrics

| Metric | Reflects |
|---|---|
| % of HIGHLY_SENSITIVE assets with owner and approved classification decision | Governance coverage |
| % of fields/records with policy enforced across all read paths | Out-of-scope access blocking |
| Count of secrets or sensitive fields found in logs/test/exports | Leakage and over-collection |
| Count of accounts permitted to read or export plaintext | Data exposure surface |
| % of copies/derived datasets with lineage and valid labels | Lifecycle coverage |
| % of deletion/revocation tasks completed per policy | Retention and end-of-purpose effectiveness |
| Count of unreviewed downgrades or newly added recipients | Policy drift risk |
| Time to detect and respond to anomalous access | Monitoring and response capability |

Do not use count of applied labels as the sole metric. **An accurate label ignored by the policy engine** does not block out-of-purpose exports.

## 14. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating HIGHLY_SENSITIVE as a mandatory standard for all orgs | Terminology confusion or wrong policies | Define org-specific taxonomy and mappings |
| Classifying solely by column name | Misses secrets or over-labels dummy data | Examine content, purpose, impact, and context |
| Assuming all personal data shares one level | Fails to reflect risk and re-identifiability | Pair data category with impact level |
| Labeling without enforcing permissions | SQL, exports, and APIs can still read plaintext | Enforce policies at every access point |
| Downgrading immediately after encryption | Data can be decrypted or keys compromised | Keep classification by content; assess decryption scope |
| Relying on UI masking as primary control | APIs, warehouses, exports still hold plaintext | Restrict server permissions and field projection |
| Storing tokens or private keys in logs | Creates secret copies in broadly readable stores | Never log secrets; apply redaction and scans |
| Copying production to test by default | Spreads ultra-sensitive data | Synthetic data; approved exceptions only |
| Auto-downgrading after aggregation | Small groups can still re-identify | Assess derived sets before publication |
| Granting export permissions to entire roles | Risk of bulk leakage | Permissions by purpose and action; separate approval |
| Retaining backups indefinitely | Old data persists past its purpose | Enforce retention, manage restores, and delete per policy |
| Treating missing labels as PUBLIC | New data goes unprotected | Safe defaults and route to review |
| Allowing users to self-downgrade labels | Bypasses automated controls | Restrict edit rights, require approval and audit |
| Assuming a retention ID means data was deleted | Data remains in copies | Jobs, verification, and execution evidence |

## 15. Scenario exercise

A hypothetical financial services platform holds these assets:

- **A:** private key used to sign transactions, stored in a config file on the server.
- **B:** transaction reference IDs and payment statuses in the Order DB.
- **C:** customer profile dataset with identifiers and highly private support notes.
- **D:** daily total transaction count report.
- **E:** application logs containing error codes plus access tokens captured during debug.
- **F:** production snapshot used for QA with broad read access for developer accounts.

An operations team wants to label all of the above HIGHLY_SENSITIVE "just to be safe."

### 15.1. Requirements

1. Assess the **recommended classification level** for each asset, rationale, and missing info needed to decide.
2. Identify at least **three immediate design actions** that must be taken without waiting for all assets to be labeled.
3. Propose controls for A, C, E, and F following least privilege and data minimization.
4. Determine what data is needed in report D and whether it can hold a lower sensitivity tier post-assessment, and why.
5. Describe how to ensure **classification**, **data category**, **purpose**, and **retention** are not collapsed into one label.
6. Propose tests to confirm the policy works.

### 15.2. Suggested solution guide

| Asset | Illustrative assessment | Priority action |
|---|---|---|
| **A. Signing key** | HIGHLY_SENSITIVE due to transaction forgery risk; config storage needs immediate remediation | Move to suitable key management service, separate signing from raw key read, rotate/revoke per policy |
| **B. Transaction reference** | Depends on lookup/privilege scope; not automatically equal to signing key | Inspect permissions and queryability; classify by impact |
| **C. Highly sensitive profiles** | Potentially HIGHLY_SENSITIVE; assess data types, volume, leak consequences | Record-level controls, masking, purpose limits, retention, and sharing rules |
| **D. Transaction aggregates** | Potentially lower post-assessment; check trade secrets and small groups | Output only needed data; review re-identification risk and permissions |
| **E. Logs with tokens** | Logs have become a secret-holding copy | Stop logging tokens, redact, inspect old logs, enforce TTL and read limits |
| **F. Production snapshot in QA** | Matches source sensitivity, expands attack surface | Prefer synthetic data; control and purge snapshot; review permissions and purpose |

Three priority actions could be: **stop logging tokens**, **remove the signing key from config files and restrict permissions**, and **stop unnecessary production copies to test environments**. These are practical control improvements that do not wait on finalizing label naming.

### 15.3. Sample tests

~~~text
GIVEN signing_key is HIGHLY_SENSITIVE
WHEN  application requests to export raw key
THEN  export is denied

GIVEN an application error contains a fake token marker
WHEN  logs are collected
THEN  marker does not appear in any approved log sink

GIVEN a QA dataset is created
WHEN  dataset provenance is checked
THEN  it is synthetic or has documented approved exception

GIVEN a reporting workload requests customer case notes
WHEN  purpose is DAILY_TRANSACTION_COUNT
THEN  access is denied and only aggregation fields are returned
~~~

These examples only illustrate how to define criteria. In real systems, sensitivity decisions and additional requirements must be approved by an authorized owner based on risk and applicable obligations.

## 16. Highly sensitive implementation checklist

- [ ] Taxonomy clearly defines HIGHLY_SENSITIVE or equivalent tier, with impact criteria and examples.
- [ ] Sensitive assets are inventoried at proper granularity: systems, datasets, columns, secrets, payloads, and derived sets.
- [ ] Distinguishes **data category**, **classification level**, and **handling conditions/controls**.
- [ ] Records owner, reason code, status, version, and decision history.
- [ ] Every field has necessity evaluated by purpose, operation, recipient, and condition.
- [ ] Plaintext access follows least privilege, record scope, and environment; denial tests exist.
- [ ] Keys, credentials, and tokens are managed per their nature, never exported/logged out of scope.
- [ ] Encryption, key management permissions, and storage isolation are verified.
- [ ] APIs, events, exports, and BI use field allowlists and purpose-based masking/projection.
- [ ] Logs, traces, APM, and error responses exclude unneeded sensitive data.
- [ ] Backups, restores, caches, queues, test data, and exports appear in the data map.
- [ ] Retention, deletion, revocation, or secret destruction mechanisms exist with execution evidence.
- [ ] Derived datasets are re-evaluated when joining sources, aggregating, or downgrading.
- [ ] Changes in purpose, recipients, permissions, schemas, or vendors trigger review.
- [ ] Monitoring, auditing, bypass testing, and leak incident response plans are in place.
- [ ] Missing or expired labels trigger review and safe default handling.

**Remember:** **Highly sensitive** is a classification level representing **particularly severe impact if data is mishandled**. Its real value comes from **justified decisions and effective lifecycle-wide controls**: collect only needed data, restrict permissions and purpose, protect storage/transit, minimize display/sharing, and govern logs, backups, tests, retention, and deletion. A label is only a signal for humans and systems to enforce the right policy—not a protective control by itself.
