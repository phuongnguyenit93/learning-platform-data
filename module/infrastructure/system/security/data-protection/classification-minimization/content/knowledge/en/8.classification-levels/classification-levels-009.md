# Secret data: Secret-level data

Not all internal data carries the same level of risk. A company-wide user guide generally needs external sharing restrictions, yet leaking **a private key used to sign transactions**, **a top-secret business strategy**, or **a large-scale sensitive dataset** can cause far graver consequences. To avoid applying the exact same protection regime to all information, organizations need to classify and govern **secret data**.

This lesson belongs to the **Classification Levels** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to design data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope; learners apply masking, collection reduction, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

After this lesson, learners will be able to explain the meaning of the `SECRET` classification level; determine when a data asset or field requires a high protection tier; distinguish classification labels from technical secret types; describe controls for collection, access, transmission, storage, sharing, usage, and deletion; and verify whether labels and safeguards are maintained across source systems, copies, logs, backups, and test environments.

## 1. What is secret data?

In data governance, **secret data** typically refers to information placed by the organization at a **very high confidentiality tier**: if disclosed or misused, it could cause severe damage to the organization, customers, partners, or stakeholders. Only individuals and systems with a clear business need and proper authorization may access it.

An illustrative policy may use four levels:

| Level | Illustrative meaning | Examples |
|---|---|---|
| `PUBLIC` | Permitted for broad public release | Released product documentation |
| `INTERNAL` | Serves internal operations, not proactively made public | Non-sensitive operational workflows |
| `CONFIDENTIAL` | Leakage could cause significant harm; shared only under control | Internal revenue reports, customer data needing protection |
| `SECRET` | Leakage or misuse could cause severe consequences; strictest controls in this example | Production private keys, highly sensitive deal documents |

**This is not a mandatory taxonomy or universal scale across all organizations.** Some organizations use `RESTRICTED`, `HIGHLY_CONFIDENTIAL`, `TOP_SECRET`, or other tiers instead of, above, or below `SECRET`. Label names only carry meaning when internal policy specifically defines criteria, classification authorities, mandatory measures, and review workflows.

### 1.1. Do not confuse the `SECRET` tier with a technical "secret"

In software engineering, the term *secret* also refers to **secret values used for authentication or cryptography**, such as API keys, passwords, private keys, tokens, and connection credentials. Both usages relate yet are distinct:

- **The `SECRET` classification level** indicates the required protection tier of a data asset per policy. A sensitive M&A plan may carry the `SECRET` label without containing any passwords.
- **A technical secret** is a data category with specialized security functionality; if leaked, it can enable identity spoofing or unauthorized access. Many organizations place them in `SECRET` or an equivalent protection tier.
- **Personal data** is a category defined by nature and context; it may be classified `CONFIDENTIAL`, `SECRET`, or another level based on risk and obligations. Never automatically assume all personal data carries `SECRET`, nor infer that non-personal data is safe to publish.

This lesson uses **`SECRET` as a classification level** and includes examples of technical secrets because they represent a group requiring special controls.

## 2. Why is a `SECRET` protection tier needed?

If an organization has only two states—"public" and "internal"—people authorized to read ordinary internal docs might inadvertently gain access to very high-risk information. A `SECRET` tier identifies the **subset requiring stricter controls** over permissions, storage, devices, auditing, and sharing.

Three impact dimensions to examine:

| Dimension | Assessment question | Illustration |
|---|---|---|
| **Confidentiality** | If information leaks, who is affected and how severe is the harm? | A leaked private key can let others impersonate a service |
| **Integrity** | If data is altered, could it cause wrong decisions or actions? | Tampered secret configs cause apps to connect to rogue systems |
| **Availability** | If data/keys become unusable, will services face severe disruption? | Losing access to encryption keys can prevent the system from decrypting data |

The name `SECRET` mainly emphasizes **confidentiality**, yet control design must still consider integrity and availability. For example, encrypting data without a key management/recovery plan creates data-loss risk; conversely, copying keys broadly for convenient recovery increases exposure risk.

**The goal of classification** is applying right-sized protection based on plausible consequences, not labeling everything at the highest tier. Over-applying `SECRET` raises costs, hampers operations, and pushes users to bypass controls.

## 3. When should data be placed at the `SECRET` level?

A data owner, working with the security owner and relevant roles, should evaluate by **impact scenarios** rather than column names alone.

Signals that may point toward `SECRET`:

1. **Enables privilege escalation or impersonation if leaked:** private keys, privileged credentials, sensitive recovery codes, or broadly scoped tokens.
2. **Exposes large or highly sensitive datasets:** full user profile exports, consolidated data capable of severe impact if accessed improperly.
3. **Exceptional strategic value:** trade secrets, deal plans, or internal research carrying major consequences if disclosed prematurely.
4. **Severe harm to individuals:** high-sensitivity data whose scale or context creates significant risk upon exposure.
5. **Bound by strict confidentiality obligations:** contracts, commitments, or regulations mandating stringent protection; document applicable duties clearly.
6. **Core components of security systems:** signing keys, critical key material, or sensitive configs capable of disabling security controls.

Decisions must consider **context**. An API key limited to reading mock data in a test environment does not carry the same impact as a production key able to alter finances or pull all user records. Still, test keys must not be treated as public merely because they do not operate in production.

### 3.1. Examples and counter-examples

| Data asset or field | Preliminary classification to consider | Rationale / items to check |
|---|---|---|
| Production token-signing private key | `SECRET` | Enables forgery or takeover; requires strict key management |
| Active privileged access token | `SECRET` | Bearer can perform sensitive operations |
| Unpublished business strategy doc | `SECRET` if leak impact is severe | Owner must confirm impact and reader scope |
| Large-scale customer data copy | `SECRET` or equivalent strict tier per org | Scale, sensitivity, inference risk, and obligations |
| Single customer contact email | Needs protection, not `SECRET` by default | Classify by data category, purpose, context, and risk |
| Public installation guide | `PUBLIC` if approved for release | Do not elevate merely because it is technical documentation |
| Properly hashed passwords | Still requires strict protection | Hashing reduces raw password leak risk but does not make the DB public |
| Masked / tokenized data | Requires re-evaluation, not guaranteed downgrade | May be reversible, linkable, or re-identifiable via other sources |

Values in the table are examples. Your organization's formal classification scale determines exact labels and corresponding safeguards.

## 4. Classifying by asset, field, and copy

One data unit can hold multiple fields at different sensitivity levels:

| Asset | Field | Illustrative tier | Management approach |
|---|---|---|---|
| `deployment_config` | `service_name` | `INTERNAL` | Shareable within operations team |
| `deployment_config` | `prod_api_key` | `SECRET` | Exclude from plaintext configs or logs; fetch from secret management |
| `orders` | `order_date` | `INTERNAL` or higher by context | Used for purpose-bound reporting |
| `orders` | `payment_token` | By usability, typically high sensitivity | Restrict access and avoid unnecessary exports |
| `finance_strategy` | Entire document | `SECRET` if high impact | Control at file/asset and version level |

If an asset holds a `SECRET` field and the platform **cannot enforce column-level policies**, protect the whole asset at the appropriate level or redesign to separate sensitive fields. A blanket `INTERNAL` label on a table containing secret keys indicates misclassification.

Conversely, never **automatically downgrade** output merely because data moves into JSON, CSV, backups, or object storage. Sensitivity remains tied to content and usability. If generating a statistical output holding only aggregated counts, assess impact and inference risk before assigning a lower label.

### 4.1. Label inheritance rules

- **Exact copy:** source labels and handling obligations must follow copies or be re-established via trusted metadata.
- **Joining datasets:** evaluate output against the most sensitive involved source and potential creation of new sensitive info. If purposes conflict, joining may need to be blocked.
- **Masking and pseudonymization:** data may remain linkable to individuals or original keys; never auto-relabel as `PUBLIC`.
- **Anonymization or aggregation:** downgrade only if methodology and risk are verified, approved, and evidence recorded.
- **Missing label or provenance:** for systems handling sensitive data, prefer denying, isolating, or requiring reclassification; never default to public.

A **persistent label** maintains the link between data and its classification during processing. It differs from sticking a label in a doc and leaving downstream systems to decide independently whether to comply.

## 5. Metadata for a `SECRET` asset

A label containing only the string `SECRET` is insufficient for designing controls and traceability. Inventory records should connect the label to owner, purpose, storage locations, recipients, policies, and review schedules.

Example record containing **illustrative metadata only**:

```yaml
asset_id: identity-platform/token-signing-key
display_name: Production token signing private key
asset_type: cryptographic_key
environment: production

classification:
  level: SECRET
  data_category: CRYPTOGRAPHIC_KEY_MATERIAL
  policy_id: DATA_CLASSIFICATION_V3
  label_version: 4
  classified_by: identity-security-owner

ownership:
  data_owner: identity-platform-owner
  security_owner: security-architecture
  technical_custodian: platform-operations

purposes:
  - sign_issued_tokens
authorized_consumers:
  - token-issuer-service

storage:
  location_ref: managed-key-service/key-alias
  exportable_as_plaintext: false

controls:
  access: workload_identity_least_privilege
  encryption: managed_by_key_service
  log_key_material: false
  production_to_test_copy: forbidden
  rotation_policy_ref: TOKEN_SIGNING_KEY_LIFECYCLE_V2
  audit_metadata_only: true

lifecycle:
  retention_policy_ref: TOKEN_KEY_RETENTION_V2
  compromise_response_ref: TOKEN_KEY_COMPROMISE_RUNBOOK_V1

review:
  last_reviewed_on: "2026-11-30"
  review_on_scope_change: true
```

In this example, `location_ref` is a **reference identifier**, not the private key. Never store real private keys, passwords, tokens, recovery codes, or live connection strings in catalogs, review records, or learning materials.

Policy IDs and naming conventions are descriptive suggestions; actual technology may manage keys in HSMs, KMS, or suitable dedicated systems.

### 5.1. Distinguishing classification from other labels

An asset can simultaneously carry multiple metadata dimensions:

- `classification: SECRET` — sensitivity protection tier.
- `category: PERSONAL_DATA` or `CRYPTOGRAPHIC_KEY_MATERIAL` — data type.
- `allowed_purposes` — approved processing purposes.
- `retention_policy_ref` — retention and deletion rules.
- `legal_hold` or `restricted_export` — substantiated control statuses/conditions.

Never use the `SECRET` tier to automatically deduce **retention durations** or **legal bases**. Data at the same sensitivity tier serving different purposes may require distinct retention and handling policies.

## 6. Mandatory controls across the secret data lifecycle

A classification policy only has value when systems enforce it properly. Typical control groups:

| Stage | Verification question | Reference controls |
|---|---|---|
| **Collection** | Must the `SECRET` value genuinely be received? | Limit fields and sources; avoid unneeded credentials; verify source |
| **Generation** | Is the value generated securely and where? | Dedicated secret/key generation; keep out of source code and unprotected artifacts |
| **Labeling** | Who sets labels and grants permissions? | Data owner and security owner review; versioned metadata |
| **Storage** | Is the value protected at rest? | Encryption, key management, service-level authorization, environment separation |
| **Access** | Who may read and for what task? | Strong authentication, least privilege, need-based access; managed machine identities |
| **Transmission** | Which boundaries does the value cross? | Protected channels, mutual authentication where suitable; exclude from URLs/queries/unneeded events |
| **Processing** | Is the value copied into memory, processes, or temp files? | Limit decryption, avoid debug prints, avoid uncontrolled temp files |
| **Sharing / export** | Do recipients have a valid purpose and protection capability? | Purpose-based approval, export controls, appropriate encryption/transfer, and audit |
| **Monitoring** | Can unauthorized access or leaks be detected? | Audit metadata, anomaly alerts, secret scanning via approved workflows |
| **Retention / deletion** | When is it no longer needed and what copies remain? | Retention, revocation/rotation, workflow-driven data and key deletion, backup lifecycle |

These controls must be tailored to the `SECRET` type. A strategic document requires viewer controls, export limits, and destruction schedules; a private key requires specialized creation, export prevention, rotation, usage permissions, and revocation mechanisms.

### 6.1. Least privilege and need-to-know

**Least privilege** means principals hold only minimum permissions needed to perform a task. **Need-to-know** adds that even for internal staff, accessing `SECRET` data still requires a specific approved business need.

For example, `token-issuer` only needs to sign with a key. If the platform supports it, the service should invoke KMS/HSM signing APIs **without exporting the private key to the application**. Analytics or reporting services have no reason to receive keys even when they use authentication data.

Privileged or emergency access must be controlled: justified, time-bound, logged, and reviewed. Never share one generic technical account with read access to all secrets across unrelated services.

### 6.2. Never store secrets in source code or public configs

For technical secrets:

- Never hardcode private keys, API keys, passwords, or tokens in repositories, tutorials, Docker images, or CI templates.
- Avoid passing via CLI arguments, URLs, query strings, or debug variables collectable by external tools; use secure platform-native secret delivery mechanisms.
- Use a secret manager or key management solution with access control, auditing, and rotation.
- Limit reading raw values; favor "use key" API permissions over "export key" permissions.
- If a secret leaks, revoke/rotate it and assess exposure scope; **deleting a commit containing a secret does not make the exposed secret safe again**.

These measures are especially crucial when technical secrets are classified as `SECRET`; however, not every `SECRET` asset supports rotation like passwords or API keys.

## 7. Data flows and common protection failure points

```mermaid
flowchart LR
    A["Secret source / owner"] --> B["Classify SECRET and attach metadata"]
    B --> C["Controlled repository"]
    C --> D["Purpose-authorized service"]
    D --> E{"Need to export / share?"}
    E -- "No" --> F["Perform permitted processing only"]
    E -- "Yes" --> G["Verify recipient and policy"]
    G -- "Pass" --> H["Secure transfer + preserve label"]
    G -- "Fail" --> I["Deny / isolate"]
    F --> J["Retention, revocation, and deletion"]
    H --> J
    C -. "Control copies" .-> K["Backups / replicas"]
    D -. "Never log SECRET values" .-> L["Minimal metadata logs"]
```

The diagram shows data can fulfill an operation **without exposing raw values to every downstream step**. Risks frequently arise when systems rely on unlabeled copies or copies lacking equivalent safeguards.

### 7.1. Logs, traces, and monitoring

A database-encrypted system can still leak `SECRET` data into logs if it captures request bodies, exceptions, HTTP headers, runtime environments, or error messages.

A safe log typically needs only:

- Service/actor identifier or controlled correlation ID.
- Action and allow/deny outcome.
- Asset reference and policy version when needed for audit.
- Timestamp and error code without secrets.

Never log private keys, access tokens, passwords, or unneeded sensitive details. Do not rely on a single naive regex redaction rule; test diverse paths: validation errors, retries, debug modes, proxies, traces, APM, and crash reports.

### 7.2. Backups, replicas, and snapshots

Backups containing `SECRET` data usually require commensurate protection: access controls, encryption, separation of duties, key management, and storage controls. Certain technical secrets carry specialized key backup and recoverability requirements.

Define backup retention periods and how expired data is handled upon restore. Never declare a record completely deleted if restorable snapshots remain unaddressed or out of policy.

### 7.3. Development, staging, and testing

Never copy full `SECRET` datasets from production to test merely for convenience. Prefer mock data, dedicated test tokens, test-environment keys, and suitably aggregated or reduced-sensitivity data.

If an exceptional situation genuinely requires production data, assess and approve purpose, scope, recipients, safeguards, retention, and deletion; verify test logging, CI artifacts, and test backups do not create leak paths.

## 8. Secret data and data minimization

The `SECRET` classification defines **protection level**, whereas minimization decides **whether the information should be collected, generated, stored, or shared at all**. Strong encryption does not make retaining excess data necessary.

Ways to reduce risk at the source:

| Business need | Practice prone to excess data | Collection and sharing reduction approach |
|---|---|---|
| Token signing | Every service holds a copy of the private key | Only one service or KMS/HSM performs signing |
| Password verification | Storing raw passwords for comparison | Use appropriate password hashing; never store plaintext passwords |
| Measuring revenue | Copying full orders with contact details | Aggregate needed metrics before transferring to analytics |
| Incident investigation | Logging full requests and credentials | Log event metadata, error codes, and minimal traces |
| Building test environments | Using full production DB dumps | Synthetic/mock data; separate test secrets |
| Sharing records | Exporting entire tables with unrelated columns | Select minimum fields and records per approved purpose |

For example, a dashboard counting failed user logins has zero reason to store raw tokens or submitted passwords in logs merely to compute a `failed_login_count` metric.

### 8.1. Keep within purpose; no arbitrary reuse

An asset classified `SECRET` may serve **one specific purpose**, such as signing tokens or executing an internal deal. Authorization granted under that classification **is insufficient** if a recipient wants to reuse the data for another purpose.

When a new proposal emerges (e.g., feeding confidential docs into an external AI tool or reusing customer data for new analytics), evaluate purpose compatibility, processing conditions, sharing rights, recipient retention behavior, and required controls. If justification is incomplete, stop or escalate for review.

## 9. Retention, rotation, revocation, and deletion

Keeping `SECRET` data longer than needed widens the risk surface. However, **retention duration** must derive from specific purpose, obligations, and lifecycle—not a single figure applied blindly to every `SECRET` asset.

| Asset type | Lifecycle trigger | Actions to consider |
|---|---|---|
| Short-lived access tokens | Expiration / revocation | Stop accepting tokens, limit copy/log storage, delete per policy |
| API credentials | Permission change, end of purpose, suspected leak | Revoke, replace credential, update consumers, handle old copies |
| Signing private keys | Key end-of-life or suspected compromise | Rotate key, update verifiers as designed, revoke usage; retain/destroy old keys under control |
| Strategic documents | Approved publication or end of utility | Re-review classification, retain/delete per need and obligations |
| Sensitive datasets | End of purpose or active deletion condition | Delete or transform appropriately; handle copies and lineage |

**Rotation** replaces an active secret/key with a new value to reduce risk from the old one. **Revocation** terminates validity or authorization to use a value; **deletion** disposes of stored copies. These three actions relate yet **do not replace one another**. Deleting a token from a database does not invalidate a stateless token still accepted by a backend; revoking a credential does not automatically erase copies already written to logs.

For non-credential secret data, rotation usually makes no sense. Apply retention periods and review, destruction, or declassification workflows where suitable.

### 9.1. Retention exceptions and backups

Valid retention obligations or evidence-preservation holds may exist. Exceptions need explicit scope, approvers, basis, duration, access controls, and review schedules; never retain all `SECRET` data indefinitely "just in case."

A system may not support deleting individual records inside immutable backups immediately. Document rotation schedules, safeguards, access limits, and mechanisms handling deleted data post-restore. For *cryptographic erasure*, evaluate whether key copies remain able to decrypt data; never equate deleting a key alias with guaranteeing data is unrecoverable.

## 10. Implementing `SECRET`-tier policy at enforcement points

Once owners approve labels, systems must translate labels into rules during access, display, export, or processing.

An illustrative flow:

```text
useClassifiedAsset(actor, assetId, purposeId, destination):
    asset = catalog.getVerified(assetId)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or asset.classification is unknown:
        deny("Missing or unverified data classification")

    if purpose is missing:
        deny("Unknown purpose")

    if not accessPolicy.allows(actor, asset, purpose, destination):
        deny("Actor, purpose or destination is not authorized")

    if asset.classification == "SECRET":
        if not requiredSecretControlsPresent(asset, destination):
            deny("Secret data controls are insufficient")
        if not processingConditionsSatisfied(asset, purpose):
            deny("Required processing conditions are not met")

    output = readOnlyNecessaryFields(asset, actor, purpose)
    output = minimizeAndProtect(output, asset, purpose)

    if not recipientCanEnforceClassification(destination, asset):
        deny("Recipient cannot enforce classification")

    recordOutputLineageAndRetention(output, asset, purpose, destination)
    auditMetadataOnly(actor.id, asset.id, purpose.id, "allowed")
    return output
```

This is **pseudocode** illustrating principles, not a complete authorization system. Real checks must account for record-level permissions, workload identities, trust boundaries, decrypted data, error handling, and distributed copies.

**Note:** Never let clients self-declare `classification=INTERNAL` or `purpose=reporting` to bypass policy. Labels and permissions must resolve from trusted metadata sources with proper approval gates; enforcement points must verify versions and fail safely when info is missing.

### 10.1. Policy at descriptive level

Example internal policy snippet:

```yaml
policy_id: CLASSIFICATION_SECRET_V1
classification: SECRET
owner: security-governance
requirements:
  inventory_required: true
  approved_purpose_required: true
  named_owner_required: true
  access:
    least_privilege: true
    need_to_know: true
    workload_identity_required: true
  storage:
    encryption_required: true
    approved_locations_only: true
  export:
    approval_required: true
    preserve_label_or_block: true
    external_sharing_review_required: true
  operations:
    raw_value_in_logs: forbidden
    production_to_test_copy: forbidden_by_default
    backup_protection_required: true
    retention_policy_required: true
  review:
    on_new_recipient: true
    on_schema_change: true
    on_purpose_change: true
    on_classification_change: true
```

This config illustrates **policy intent**, not syntax for any specific policy engine. Rules like `forbidden_by_default` require an exception workflow and competent approvers if the organization ever allows exceptions under defined conditions.

## 11. Real-world scenario: signing keys and customer data exports

Suppose an e-commerce platform holds two assets:

- **A — production token signing key:** used by the authentication service.
- **B — customer profile export:** containing emails, phone numbers, and transaction histories at considerable scale.

Both assets may sit at the `SECRET` tier in the illustrative policy, yet **risks and technical controls differ**.

### 11.1. Handling Asset A

The app previously stored its private key in a config file bundled inside a Docker image, which was then shared across deployment teams. This poses high risk because the key can linger in registries, build caches, test environments, and old artifacts.

Remediation path:

1. Label `SECRET`, identify owner, usage scope, and everywhere key copies exist.
2. Move signing capability to a dedicated key management service where appropriate, preventing raw key export.
3. Grant usage rights only to workloads genuinely needing it; isolate production from test.
4. Handle potentially exposed keys: assess risk, rotate/revoke per workflow, and update verifying systems.
5. Keep keys out of logs, issues, tickets, chat messages, and test outputs.
6. Audit key usage operations via metadata; monitor anomalous behavior.

Simply deleting the config file from the latest build **is insufficient** if old keys are still accepted by systems or previously published images still hold copies.

### 11.2. Handling Asset B

The analytics team wants the raw CSV file to count monthly transactions. Yet the report only needs `month` and `transaction_count`.

Remediation path:

1. Verify analytics purpose and processing conditions; define minimal fields.
2. Compute aggregates inside a protected environment, drop detailed records, and check small groups for inference risk.
3. Do not export emails, phone numbers, or individual histories if unneeded.
4. Record lineage from source table to aggregated dataset; reclassify output per risk assessment.
5. Set separate retention for reports and intermediate exports; protect logs, caches, and backups.
6. Scope dashboard access by role/purpose, limit file downloads, and audit exports.

The `SECRET` policy must be strict enough for **both**, without copying "key rotation" blindly onto customer tables; instead handle customer datasets via minimization, masking, purpose-based access, and deletion.

## 12. Security owner review and label downgrading

Assets labeled `SECRET` can change levels when content and risk change, yet require **approval and evidence**.

Examples:

- A strategic document approved for publication within a defined scope.
- Source data transformed into an aggregated dataset verified to carry no significant identification risk in context.
- A credential revoked and invalidated—though event records of the revocation itself still require separate protection.

A workflow may include:

```mermaid
flowchart TD
    A["Classification / downgrade proposal"] --> B["Identify owner, asset, and purpose"]
    B --> C["Assess consequences of leak, alteration, loss"]
    C --> D["Check obligations and source classification"]
    D --> E["Assess copies, outputs, and re-identifiability"]
    E --> F{"Sufficient basis and authority?"}
    F -- "No" --> G["Keep prior label or increase protection"]
    F -- "Yes" --> H["Approve, record version and rationale"]
    H --> I["Update label and enforcement points"]
    I --> J["Test, monitor, and review"]
```

Never allow export requesters to self-downgrade `SECRET` to `INTERNAL` to download data. Owners and security owners must verify change conditions, record history, and sync metadata to linked systems. Downgrading at the source while forgetting downstream copies and events causes **policy drift**.

## 13. Testing and operational metrics

A test merely verifying YAML contains `classification: SECRET` is insufficient. Create allow and deny scenarios to verify runtime behavior.

| Test | Action | Expected outcome |
|---|---|---|
| **Missing label** | Send a `SECRET` asset through an event stripped of metadata | Receiver denies/isolates or reclassifies per workflow; never treats as `PUBLIC` |
| **Access permissions** | Account lacking business need requests `SECRET` data | Denied and metadata audited |
| **Purpose shift** | Use key or dataset for an unapproved purpose | Blocked or routed for review before execution |
| **Export** | Export `SECRET` data to an uncontrolled store | Blocked if sharing policy conditions are unmet |
| **Masking** | Download aggregated report as analyst role | Excludes raw `SECRET` fields or unneeded identifying data |
| **Logs / traces** | Trigger error with input containing mock secret string | Logs, traces, and crash reports exclude the secret value |
| **Repo / CI** | Run checks with mock credentials in fixtures | Flags risky locations; real secrets never put in fixtures |
| **Test data** | Provision staging using test data | Does not copy production keys or `SECRET` payloads against policy |
| **Backup / restore** | Restore snapshot containing deleted data | Applies deletion/revocation policies and permissions before going live |
| **Rotation / revocation** | Revoke credential via drill runbook | Old credential fails; authorized consumers transition to new value |
| **Reclassification** | Request downgrading `SECRET` to `PUBLIC` without approval | Denied; valid changes audited and propagated downstream |
| **Retention** | Trigger expiration condition | Deletes or processes in-scope copies with evidence and error tracking |

Useful metrics include % of `SECRET` assets with owner and purpose, % carrying labels across copies, denied access attempts, secrets detected in logs/repos, time to revoke exposed credentials, % of systems enforcing least privilege, % of test data using synthetic datasets, and overdue deletion jobs.

Do not just count "how many assets are labeled `SECRET`"; measure **whether access points and data flows actually enforce the rules tied to the label**.

## 14. Common mistakes

1. **Treating `SECRET` as a self-explanatory name:** failing to define criteria, permissions, protection tiers, and approvals.
2. **Confusing technical secrets with all sensitive data:** applying key rotation to every file while neglecting dataset minimization or retention.
3. **Assuming encryption is enough:** data can still leak post-decryption via bad permissions, apps, logs, or exports.
4. **Masking only in the UI:** raw values linger in databases, caches, traces, notebooks, or CSVs.
5. **Putting secrets inside the data catalog:** label metadata containing real keys, tokens, or personal details.
6. **Sharing one privileged account across multiple services:** hinders scoping permissions, revocation, and incident containment.
7. **Assuming copies auto-preserve labels:** exports, messages, backups, snapshots, or data lakes can strip metadata.
8. **Putting production keys into test:** expands trust boundaries and unneeded viewers.
9. **Confusing revocation with deletion:** a credential deleted from one store may remain valid; a revoked credential may still linger in logs.
10. **Retaining all secret data forever:** labeling `SECRET` does not create permanent purpose or retention exceptions.
11. **Downgrading after masking without verification:** data may still be linkable or re-identifiable.
12. **Approving only on paper:** policies exist while APIs, ETL, export tools, or backups fail to enforce them.
13. **Failing to re-review on change:** adding recipients, expanding token permissions, or shifting purpose while relying on stale classifications.

## 15. Applied exercise

**Context:** A platform has an account management API, a token-signing service, an order analytics system, and a staging environment. Engineering stores the production signing key in a CI pipeline config variable, enables debug request-body logging on errors, and copies a customer table to the data warehouse. Analytics proposes exporting a CSV containing emails and full transaction histories to compute monthly total orders.

Complete the following:

1. Identify which data assets and fields likely need the `SECRET` tier using **consequence criteria**, presenting evidence and missing information.
2. Distinguish **technical secrets** (keys/tokens) from **high-sensitivity classified datasets**.
3. Draw a data flow diagram from key generation, CI config, signing service, API, logs, data warehouse, and staging; mark risky copies.
4. Propose appropriate controls for the signing key: storage, usage rights, copy management, rotation/revocation, and log checks.
5. Design a minimal dataset for order statistics without exporting raw emails; assess small-group risks and report recipients.
6. Build a retention/deletion policy for exports and staging copies; explain why deleting only the source table is insufficient.
7. Propose at least five tests covering wrong permissions, wrong purpose, logs containing mock secrets, backup restores, and unapproved label downgrades.
8. Write a brief security owner review record: scope, findings, remediations, accountable owners, and pass criteria.

**Hint:** Production signing keys pose direct forgery risk and require dedicated key management separating usage rights from raw key export. Customer datasets require assessment by field type, scale, purpose, and re-identifiability. Order count reports can use aggregated counts. Logs and staging must avoid raw source copies, and permission changes or key revocations must test invalidation of old values. Approval status must await sufficient evidence of controls and minimal data.

**Remember:** *Secret data* is data rated by the organization at a very high confidentiality tier, demanding strict controls due to potential impact if leaked or misused. The `SECRET` tier must be clearly defined, bound to assets, and enforced by policy points. Safeguards must span collection, purpose, access permissions, storage, sharing, masking, logs, testing, backups, retention, and deletion. For technical secrets, add dedicated key management, rotation, and revocation; for every `SECRET` asset, prioritize not collecting or storing what is no longer needed.
