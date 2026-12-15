# Restricted: High-Restriction Data Classification Level

> **Chapter:** Classification Levels  
> **Scope:** Data classification and minimization across inventory, purpose definition, labeling, collection, processing, sharing, masking, retention, deletion, and protecting logs, copies, and test data.

## Learning objectives

After this lesson, learners will be able to:

1. Explain the meaning of **Restricted** in an information classification system and why this level typically demands strict protection.
2. Distinguish **sensitivity level** from **data category**, **processing purpose**, **processing basis**, and **access permissions**.
3. Propose criteria for classifying Restricted data based on impact when leaked, altered, or misused.
4. Design lifecycle-wide controls: collection, storage, usage, transit, display, logging, backups, testing, retention, and deletion.
5. Apply **need-to-know**, least privilege, purpose limitation, masking, and copy restriction at API/service boundaries.
6. Build metadata, review workflows, tests, and evidence to demonstrate Restricted data is handled per policy.
7. Analyze scenarios where sensitive data crosses multiple components, pinpoint failures, and propose verifiable remediations.

## 1. What is Restricted?

In many internal classification systems, **Restricted** (strictly limited) denotes information whose **unauthorized access, disclosure, modification, or misuse** could cause major impact to individuals, the organization, or systems; therefore processing requires a **clear purpose, tight access controls, and additional safeguards**.

Common labels in an illustrative model include:

```text
Public < Internal < Confidential < Restricted
```

The `<` symbol here indicates only **ascending order of restriction in the example**, not a mandatory standard. Some organizations use `Highly Confidential`, `Secret`, `Critical`, or other tiers. **There is no universal rule that Restricted must be the highest tier**, nor is there an identical list of Restricted fields applicable to every enterprise.

What matters is **defining levels, classification criteria, and testable controls** in organizational policy. A Restricted label does not encrypt data by itself, grant/deny access automatically, or set retention periods automatically.

### 1.1. Examples that may belong to Restricted

Examples depend on context, regulations, and actual impact:

- Private keys used for signing or decryption, highly privileged secrets/credentials, recovery secrets, and critical system access materials.
- Identity verification data or sensitive identity documents, particularly when paired with full personal details and subject to misuse risk.
- Certain health, biometric, or personal financial information, or information on vulnerable groups when policy assesses high impact.
- Combined datasets capable of identifying, tracking, or inferring private information, even if individual columns might sit at lower tiers.
- Especially critical commercial data or intellectual property whose leak/alteration could cause severe loss.

Counter-example: a general region code used to calculate shipping fees usually does not need the Restricted tier merely because it appears in a customer system. However, when the region code is combined with specific identifying attributes and records, **the risk level of the combined dataset may increase**.

## 2. Distinguishing Restricted from other attributes

| Attribute | Answers the question | Example | Mistake to avoid |
| --- | --- | --- | --- |
| **Classification level** | What is the impact if leaked/altered/misused? | `restricted` | Treating this label as a license to collect |
| **Data category** | What kind of content is it? | `personal.identity.document` | Assuming all data of the same type shares the same level |
| **Processing purpose** | What is the data processed to accomplish? | `identity_verification` | Forwarding data for a different purpose |
| **Legal/policy basis** | What condition permits/requires processing? | Reference to approved review record | Self-assigning a basis without verification |
| **Access authorization** | Who may do what with a specific resource? | Verification agent has read access within assigned task | Broad role becoming permission to view everything |
| **Retention** | Until when must it be kept? | Rule based on events, purpose, and exceptions | Setting indefinite retention merely because the label is high |
| **Data state** | In what form is the data and where does it sit? | Raw, masked, tokenized, aggregated, in cache | Treating masked data as automatically anonymous |

**Restricted is the result of sensitivity/risk classification**, not a legal basis, nor does it answer whether the data is genuinely necessary for a task. Two questions must be resolved in parallel:

1. **Is processing this data necessary to achieve the defined purpose?**
2. **If necessary, to what extent must it be protected and restricted?**

If data is unnecessary, the preferred solution is **not collecting, not transmitting, or properly removing it**; encryption or masking should not be treated as an excuse to keep excess data.

## 3. Criteria for deciding the Restricted level

Organizations need **impact-based classification rules** and authoritative information sources, rather than merely scanning for column names like `password` or `id_number`.

### 3.1. Risk dimensions to evaluate

| Assessment dimension | Question | Signals suggesting high restriction |
| --- | --- | --- |
| **Confidentiality** | Whom does data exposure harm and how? | Severe privacy loss, account/system takeover, fraud, or exposure of critical secrets |
| **Integrity** | If data is altered without authorization, what follows? | Altering verification outcomes, access rights, identities, or critical decisions |
| **Availability** | If data is lost or unusable, what is the impact? | Blocking system recovery or completion of critical operations |
| **Linkability / identifiability** | Can data be joined to identify or infer about individuals? | Multiple private attributes combining into a detailed profile |
| **Scale and concentration** | How many individuals/assets are affected if one store leaks? | Broad data repositories or broadly scoped access keys |
| **Revocability / remediation** | Can compromised values be invalidated or replaced? | Biometric templates or data not easily reissued |
| **Recipients and conditions** | Are there special handling/sharing constraints? | Flows restricted to a specific role group or controlled situations |
| **Granularity and state** | Raw values or derived outputs? | Original data enabling identification or unauthorized actions |

Impact on **integrity** can be especially crucial for records used to decide access permissions or verify identity. Thus, classification does not rely solely on "does it matter if outsiders read it?"

### 3.2. Setting reusable criteria

An illustrative policy may specify:

- When an asset contains secrets capable of granting high privileges or keys controlling critical systems, route it for high-restriction assessment.
- When personal data disclosure could cause severe consequences, evaluate Restricted based on impact and legal/policy conditions.
- When joining multiple attributes increases identifiability or misuse risk, assess the **combined dataset** rather than individual columns alone.
- When information is reduced in granularity or aggregated, downgrade protection **only after assessing actual risk** and reverse-linkage potential.

Do not embed hard quantitative thresholds like "over 1,000 records is definitely Restricted" in training materials without a specific policy establishing the threshold and impact measurement method.

## 4. Comparing classification levels across scenarios

The table below uses an **example classification model**, not representative of every organization:

| Data | Initial suggested label | Why careful evaluation is needed |
| --- | --- | --- |
| Published user guide page | Public | Can be shared broadly per publication intent |
| Order processing diagram without secrets | Internal or Confidential | Depends on architecture disclosure level and misuse risk |
| Customer contact email | Confidential or other tier per policy | Identifiable and open to misuse when joined with other data |
| Scanned customer identity document | Potentially Restricted | Fraud risk and impact if leaked or misused |
| High-privilege private key or recovery secret | Usually a Restricted candidate | Leak or alteration can lead to takeover or loss of protection |
| Dataset with address, transaction history, health profile | Potentially Restricted | Aggregation heightens privacy sensitivity and inference potential |
| Monthly aggregated order count | Potentially Internal | Must check overly small groups and inference from other sources |
| Tokenized ID with active mapping table | Does not automatically downgrade | Still linkable or reversible with appropriate access/means |

In some contexts, data falls into special categories under legal regulations. **An enterprise's Restricted label and legally regulated data categories are two distinct layers**: applicable requirements must be met even if the internal taxonomy uses different label names.

## 5. From classification to the minimization principle

A system can classify all data accurately yet still over-collect. The Restricted level makes **reducing data volume and scope** even more meaningful, though the specific purpose remains the starting point.

Suppose an age-eligibility service needs to return `eligible = true/false`. In an appropriately designed flow, downstream components only need the **verification result**, not document images or exact birthdates. However, if a substantiated legal or audit obligation requires retaining evidence, clarify exactly what evidence is genuinely required, who may access it, and until when.

| Task | Data that may suffice | Data to avoid transmitting by default |
| --- | --- | --- |
| Display verification status | Request ID + result/status | Document images, raw biometric data |
| Confirm a privileged action | Valid authentication/authorization result | Passwords, private keys, or recovery secrets in logs |
| Count approved profiles | Counts by period and sufficiently large groups | Individual identifiable profiles |
| Investigate verification errors | Correlation ID, error type, timestamp | Raw documents, full requests, or personal photos |
| Export approved report | Permitted fields and time range only | Full repository copy merely for convenience |

**Key control:** every Restricted field must trace back to a purpose, necessity condition, recipients, storage system, and lifecycle policy. Without a valid business need, processing must be eliminated or routed for separate review.

## 6. Policy matrix for Restricted data

A useful policy clearly answers **what is permitted**, **under what conditions**, and **who is accountable**.

| Activity | Reference control | Verifiable evidence |
| --- | --- | --- |
| Collection | Input only needed fields, clear triggers, server-side validation | API schemas, forms, field-to-purpose matrix |
| Storage | Least privilege, appropriate encryption, separate key/secret management, access monitoring | Data configs, permissions, key info, and audits |
| Querying | Record/task-level authorization, field-selecting projections | Cross-tenant access tests, queries, and DTOs |
| Display | Default truncation/masking when users only need partial identification | UI and API response tests |
| Internal sharing | Need-to-know, data contracts, recipients with valid purpose | ACLs, service policies, and actual transmitted payloads |
| External sharing | Vet destination, field set, legal basis, and usage conditions | Approval workflow and API contracts |
| Logs/traces/metrics | No raw payloads or secrets, schema-driven logging | Log checks across both success and error paths |
| Cache/session/events | Reduce fields, limit TTL, replication, and recipients | Message/cache schema inspection, retention |
| Test data | Prefer synthetic or mock data; no automatic production copying | Test data provisioning workflow, artifact checks |
| Backup/restore | Permissions, encryption, lifecycle, access checks, and post-restore handling | Backup configs, retention schedules, and recovery drills |
| Retention/deletion | Expiration milestones and approved exceptions, verify copies | Job evidence, drift reports, and decision trails |

No technical control replaces the foundational decision of **whether the data should be kept there at all**.

## 7. Registering Restricted assets in inventory

Metadata for Restricted assets must support evaluation, automation, and audits. A record may include:

| Metadata | Question | Example |
| --- | --- | --- |
| `asset_id` | Where is the data, in which environment? | `prod/identity/verification/document_ref` |
| `data_category` | What kind of data is it? | `personal.identity.document` |
| `classification` | Confirmed classification level? | `restricted` |
| `classification_reason` | Why this level? | Identity theft risk and impact to individuals |
| `purpose_id` | Processed to perform what task? | `IDENTITY_VERIFICATION` |
| `necessary_fields` | Which fields and granularity are needed? | Per approved verification contract |
| `owner` | Who approves necessity and label? | Verification process owner |
| `authorized_recipients` | Which services/roles are authorized to receive? | Authorized verification group |
| `storage_and_copies` | How many places store or copy it? | Primary store, controlled backup |
| `retention_rule_ref` | When does need end and how is it deleted? | Reference to approved schedule |
| `review_state` | Has the label been confirmed? | `confirmed` / `needs_review` |
| `evidence_ref` | Assessment source and version? | Metadata review record ID |

### 7.1. YAML metadata example

This example **illustrates structure**, not a mandatory configuration for a specific platform:

```yaml
asset_id: prod/identity/verification/document_ref
data_category: personal.identity.document
classification:
  level: restricted
  reason: high_identity_misuse_impact
  state: confirmed
  reviewed_by: identity_data_owner
processing:
  purpose_id: IDENTITY_VERIFICATION
  required_data_contract: approved_verification_fields
  recipients:
    - identity_verification_service
  purpose_review_required_on_change: true
controls:
  require_record_level_authorization: true
  restrict_raw_export: true
  redact_in_operational_logs: true
  use_synthetic_data_in_tests: true
  limit_cache_to_required_derived_results: true
lifecycle:
  retention_policy_ref: identity_verification_schedule
  review_legal_exceptions: true
  copies_inventory_required: true
```

These values do not establish a fixed number of retention days, legal basis, or specific access authority. Those factors must be verified by policy and accountable owners against the real system.

## 8. Control architecture across processing boundaries

```mermaid
flowchart LR
    U[User] --> A[Ingress: schema, purpose, permissions]
    A --> S[Authorized processing service]
    S --> R[(Restricted store)]
    S --> D[Minimal derived output]
    D --> C[Authorized consumer]
    S --> L[Logs / traces stripped of sensitive values]
    R --> B[Backup: permissions, encryption, lifecycle]
    D --> O[Contract-compliant output]
```

Downstream systems should receive **results or required data subsets**, rather than receiving raw Restricted objects by default. Every boundary requires concrete enforcement mechanisms: schema, authorization, data mapping, encryption, logging policy, infrastructure permissions, and retention schedules.

**Common pitfall:** if an API returns only masked data, yet the service already wrote the raw request to logs, minimization is not ensured. Audit the **entire data pipeline**, including error paths and unintended copies.

## 9. Collection and input validation

A verification endpoint should accept only fields valid for the active workflow step; conditional fields should only be requested when the corresponding case arises.

Reference controls:

1. **Purpose first:** determine which verification step needs which Restricted data type, basis, and approved recipients.
2. **Schema allowlist:** accept only permitted fields; reject or explicitly handle out-of-contract inputs.
3. **Permission and object checks:** verify caller, target object, and workflow state.
4. **Upload limits:** format, size, file count, lifetime of temporary files.
5. **No input reflection:** validation messages must not echo back documents, secrets, or sensitive values.
6. **Staged collection:** request data only at the business step that genuinely needs it.
7. **Error paths:** audit request logging, exception handlers, middleware, and temporary upload files.

Example of a suitable error response:

```json
{
  "code": "INVALID_DOCUMENT_FORMAT",
  "requestRef": "REQ-DEMO-012",
  "message": "Unsupported document format"
}
```

Avoid returning raw bodies or document images inside `error.details`. Reference IDs must also be protected if they can link to an individual profile.

## 10. Storage, encryption, and key management

For Restricted data, designs typically require tighter storage and key controls based on risk assessment:

- **Encryption in transit and at rest** using mechanisms suited to platform, data type, and policy. Inspect links between services and storage services, not merely browser-to-gateway.
- **Dedicated key/secret management** via controlled tools and workflows, separating data administration duties from key administration when appropriate. Never put encryption keys or secrets in source code, Docker images, public config files, logs, or tickets.
- **Least-privilege read/write**, distinguishing infrastructure administrators from personnel permitted to view data content.
- **Rotation/revocation policies** tailored to secret/key type, availability impact, and recovery requirements; do not pick arbitrary cycles across all fields.
- **Protecting copies and secondary indexes**: caches, snapshots, search indexes, archives, and synced replicas must all be reviewed.
- **Access and modification audits** with enough metadata to investigate without copying Restricted values into logs.

Encryption does not remove minimization requirements: services can still decrypt to operate, and decrypted data can be copied into RAM, logs, or payloads. Authentication secrets require specialized handling; for example, standard passwords should use appropriate brute-force-resistant password hashing storage rather than reversible encryption when decryption is unnecessary.

### 10.1. Minimizing in-memory copies

Avoid placing Restricted data in global state, long-lived sessions, `toString()`, exception messages, tracing baggage, or contexts passed to unnecessary workers. Releasing references in memory-managed applications **does not guarantee immediate erasure of all copies in RAM or heap dumps**; pair safe APIs with limited lifetimes, appropriate memory handling, and avoiding unnecessary copies from the start.

## 11. Authorization for Restricted data

**Need-to-know** means even authenticated internal users see only information **needed to perform an authorized task**.

Multiple layers can be implemented:

| Layer | Decision |
| --- | --- |
| Authentication | Who is requesting? Are credentials trustworthy? |
| RBAC | Does the current role permit performing the operation? |
| ABAC / context | Do resource, tenant, record state, purpose, and conditions match? |
| Field-level authorization | Does the caller need raw values, masked values, or derived outcomes? |
| Row/resource authorization | Which specific records is the caller authorized to access? |
| Separation of duties | Does an operation require two steps or distinct roles to approve? |
| Access review | Are permissions still needed after task or job role changes? |

For example, a support agent needs to know whether a profile is "verified or not," without viewing document images. An assigned verification specialist may view the image during an active handling session, with appropriately scoped access logging. A broad `support` role must not allow downloading the entire Restricted store.

### 11.1. Emergency access (*break-glass*)

Emergency situations may require special access mechanisms, but they must be pre-designed: authorized approvers, activation conditions, time limits, asset scope, audit notifications, and post-incident review. Break-glass must not be a permanent shared account allowing everyone to bypass controls.

## 12. APIs, events, exports, and sharing scope

Restricted data must be handled based on the **recipient's actual purpose**. Do not serialize entire entities or forward full raw requests between services simply because they share an internal network.

For example, a notification service only needs:

```json
{
  "verificationRef": "VERIFY-DEMO-001",
  "status": "APPROVED",
  "completedAt": "2026-01-01T10:00:00Z"
}
```

This set may suffice to notify an outcome, while document images, identifying details, and original verification data remain separately managed. Assess permissions and linkage risks for `verificationRef`; a reference code is not inherently anonymous.

### 12.1. Asynchronous events are copies too

Events can persist across brokers, retries, dead-letter queues, consumer storage, and replay systems. If an event merely communicates status, avoid putting raw documents or secrets in the payload.

- Maintain dedicated event schemas/contracts, field allowlists, and versioning.
- Specify which consumer needs which fields.
- Restrict TTL and permissions on messages, retries, and DLQs.
- Never place Restricted values in message headers or tracing baggage.
- Audit data after consumers store or re-export it.
- When adding a new consumer, assess purpose and permissions even if the event schema stays unchanged.

### 12.2. External sharing

Define authorized source, purpose, recipient, data types, transport channel, safeguards, onward-sharing conditions, and retention duration. A business partner may need a subset of data; that does not grant permission to use the entire Restricted dataset for unrelated activities.

Do not rely on a generic `authorizedPartners` table as proof that **every partner** may receive **every Restricted field**. Policies must be task-specific and scoped to the exact dataset.

## 13. Masking, tokenization, and derived data

Masking helps when users need only partial information, but its enforcement point and limitations must be understood.

| Technique | Example | Key point to remember |
| --- | --- | --- |
| **Display masking** | `******1234` in the UI | Protects display only; APIs or data stores may still retain raw values |
| **Field redaction** | Removing fields from payloads or logs | Reduces likelihood of data reaching unneeded parties |
| **Tokenization** | Replacing values with tokens backed by a mapping table | Re-linkable/reversible; tokens are not inherently anonymous |
| **Hashing** | Using a hash function for suitable needs | Linkage/guessing risk depends on data domain, salt, design, and context |
| **Aggregation** | Summarizing counts by group | Small groups or joined sources can still reveal information |
| **Access-controlled reveal** | Only one workflow may view raw values | Requires permission, purpose, duration checks, and auditing |

**Remove fields from processing paths** if components do not need them. If a field is needed by an authorized step, keep it within that boundary under appropriate controls, forwarding only **derived results** to subsequent steps.

Never automatically downgrade a Restricted label after a transformation without evaluating identifiability, linkability, reconstruction potential, or impact if the derived data leaks.

## 14. Logs, traces, metrics, and error handling

Many incidents occur because Restricted data protected in the database leaks into observability pipelines.

| Source | Risk | Control approach |
| --- | --- | --- |
| Application logs | `log(request)`, `log(entity)` writing raw details | Schema-allowlisted logs; never copy original data |
| Gateway / proxy | URLs/queries/headers holding sensitive data | Avoid secrets in URLs; limit capture |
| Tracing / APM | Span attributes, baggage, or request bodies | Strip Restricted fields before sending; limit auto-capture configs |
| Error tracking | Exceptions containing images/secrets/input values | Error codes and correlation IDs; avoid raw data in messages |
| Metrics | User IDs, emails, case numbers as labels | Aggregated/categorized labels; avoid leaks and high cardinality |
| Audit | Saving full transaction copies to prove access | Store action metadata, object, and decision as needed |
| Heap dumps / crash reports | Holding values currently in RAM | Restrict generation, protect stores, read permissions, deletion schedules |
| Temporary debugging | Enabling raw logging and forgetting to turn it off | Approval rights, expiration timestamps, and post-incident checks |

Example of a minimal diagnostic log:

```json
{
  "event": "verification.process.failed",
  "correlationId": "CORR-DEMO-014",
  "errorCategory": "UPSTREAM_TIMEOUT",
  "requestType": "DOCUMENT_CHECK",
  "retryable": true
}
```

Even `correlationId` must still be managed properly if it can trace back to a source record. Avoid writing ID numbers, photos, or biometric data into logs "to aid debugging."

**Key principle:** masking data only in the log viewer UI is too late if collectors and third-party systems have already ingested raw values. Optimal control occurs at the **log emission point or before data leaves the authorized processing zone**.

## 15. Caches, sessions, backups, and test environments

### 15.1. Caches and sessions

For a service displaying verification results, the cache may need only `verificationRef`, `status`, and validity expiration. Do not cache document images or full `IdentityRecord` objects by default.

Verify: do cache keys contain personal values, tenant/record access scopes, TTLs, replication, persistence, invalidation upon permission changes, and snapshot recovery behavior?

### 15.2. Backups and recovery

Restricted backups require **appropriately segregated admin permissions, key protection, encryption, recovery testing, retention durations, and handling of offline copies**. A backup admin account should not automatically have permission to inspect individual record contents.

When primary data is deleted, immutable backups may not support immediate per-record removal. Lifecycle policies and procedures must ensure **expired or restricted data does not automatically return to active use after a restore**. Never claim complete erasure across all copies unless actual mechanisms guarantee it.

### 15.3. Development and test environments

Prefer synthetic/mock data for test cases—such as dummy document images, fake names, demo reference codes, and engineered error scenarios. Do not sync Restricted production data into dev or staging automatically.

If a special test truly requires real data, require specific purpose, approval, data minimization, access controls, safeguards, monitoring, and approved deletion schedules. Pseudonymization/renaming does not automatically produce anonymous data when linkage keys or identifying attributes remain.

### 15.4. Manual exports and support tools

Downloaded CSV files, internal emails, support tickets, clipboards, and screenshots can become copies holding Restricted data. Export workflows must define who may export, field scope, secure storage, duration, and copy disposal once the task finishes.

## 16. Retention, deletion, and processing restriction

The Restricted label **is not a reason to keep data longer**. Duration must be grounded in purpose, business conditions, applicable regulations/obligations, valid exceptions, and storage locations.

Designing a lifecycle policy requires:

1. Identifying records, fields, and systems holding original/copied data.
2. Stating the purpose of each copy and when the retention clock starts.
3. Defining end conditions and valid exceptions, such as a confirmed evidence-preservation hold.
4. Defining corresponding actions: delete, reduce granularity, restrict permissions, expire caches, or transform per policy.
5. Implementing controlled jobs or workflows with failure detection.
6. Checking secondary stores, events, exports, logs, backups, and test environments within technical and regulatory bounds.
7. Recording execution evidence without copying Restricted content into audit logs.

A Restricted dataset may need continued retention under a valid obligation, yet still **cease active use for finished transactional purposes**, restrict permissions, and purge unneeded copies.

## 17. Automated labeling and classification propagation

Automation helps detect potentially Restricted data when tables, APIs, pipelines, or events change, though reliability checks and re-evaluation workflows are needed.

```mermaid
flowchart TD
    A[Inventory assets and data flows] --> B[Detect sensitive fields]
    B --> C{Sufficient signals and context?}
    C -->|Not yet| D[Flag needs_review, restrict by risk]
    C -->|Yes| E[Owner confirms classification]
    D --> E
    E --> F[Map policy by purpose and destination]
    F --> G[Enforce at API/DB/logs/exports/backups]
    G --> H[Reconcile and test]
    H --> I[Schema, data, or purpose changes]
    I --> B
```

### 17.1. Detection signals and confidence

- Field names/metadata: `private_key`, `document_image`, `credential`.
- Data structures and content patterns scanned safely.
- Source labels already approved by data owners.
- Lineage to Restricted fields and applied transformations.
- Processing conditions: joined datasets, authorization, affected groups.

Regex and column-name matching produce **false positives** and **false negatives**. Scanning for classification is itself data processing, so restrict scanner permissions, scope, sampling, and avoid storing raw values inside scanning tools unnecessarily.

### 17.2. Propagation and downgrading rules

| Transformation | Assessment |
| --- | --- |
| Copying raw Restricted data to files/exports | Maintain corresponding protections and verify destination |
| Renaming columns | Does not alter the nature of the data |
| Joining Restricted with another table | Evaluate combined risk; do not automatically downgrade |
| Tokenizing with active mapping table | Still linkable; protect tokens and mapping store |
| Partial masking | Check remaining values and inference risk |
| Generating a verified flag | May be lower granularity; check context and reverse-lookup rights |
| Group aggregation | Check small groups and joined sources before reducing protection |
| Dropping fields from payload | Verify fields are absent from that payload; check logs/caches/copies |

Lineage tools may miss manual exports or custom code. **Not seeing a branch in the catalog does not prove that branch does not exist.**

## 18. Enforcing policy by purpose and context

The pseudo-policy below illustrates only **evaluation conditions**; it cannot be run directly on a product:

```yaml
policy_id: restricted_identity_data
asset_match:
  classification: restricted
  data_category: personal.identity.document
rules:
  - operation: read_raw
    require:
      - authenticated_actor
      - authorized_verification_role
      - assigned_active_case
      - approved_processing_purpose
    audit: metadata_only
  - operation: status_lookup
    output_fields:
      - verification_ref
      - verification_status
  - operation: external_export
    require:
      - approved_recipient
      - verified_purpose_and_scope
      - field_allowlist
  - operation: operational_log
    deny_fields:
      - raw_document
      - identity_number
      - authentication_secret
  - operation: test_data
    default: synthetic
lifecycle:
  rule_ref: approved_identity_data_retention
  review_exceptions: true
```

To operate in a real system, the engine must pull **identity/roles from trusted sources**, with mechanisms to verify active case assignment, authorized objects, and workflow states. Never blindly trust a client-supplied `X-Purpose` header.

### 18.1. Behavior when metadata is missing or tools fail

If classification is unverified, the policy engine is unavailable, or a request traverses an unenforced path, there must be a risk-approved strategy—such as restricting sensitive exports, requiring approval, or returning clear errors. No single fail-open/fail-closed rule suits every system; the goal is preventing **unintended broad access** while still handling essential tasks properly.

## 19. Testing and compliance evidence

Tests should verify **actual behavior** across DBs, services, APIs, loggers, events, and secondary stores, not merely assert an object carries `classification=restricted`.

| Scenario | Expected outcome |
| --- | --- |
| Support agent views verification status | Receives status/reference ID only, no document images |
| Verification specialist assigned a valid case | Accesses the right record at the right time, with full audit |
| User from another tenant requests profile | Denied per policy |
| API receives out-of-contract fields | Does not store/forward unauthorized extra fields |
| Logger catches exception holding document | Logs/traces record no Restricted values |
| Service emits status event | Event contains no raw documents, secrets, or out-of-contract fields |
| Cache holds result | Enforces TTL, permissions, and tenant scope; does not store full record |
| Production data proposed for testing | Blocked or routed through separate assessment; synthetic preferred |
| Backup restores older copy | System re-applies related deletion/restriction rules |
| New field added to schema | Triggers classification review and egress checks |
| Employee permissions revoked | Can no longer read raw values, with appropriate audit checks |

A behavioral test can be written as:

```text
Given:
  - verification record containing Restricted data and status outcome
  - actor is a support agent needing only status lookup
When:
  - actor calls status check endpoint
Then:
  - response contains only verification_ref + status
  - no raw_document, identity_number, biometric_template
  - logs and traces contain no Restricted fields
  - endpoint enforces authorization matching exact record/tenant
```

Test **success paths, validation errors, timeouts, retries, debug modes, and exports**. A system might pass on normal responses yet leak via exception handlers or APM.

### 19.1. Metrics to track

- Percentage of Restricted assets with confirmed owner and processing purpose.
- Number of Restricted data paths unregistered in inventory or lacking lineage.
- Number of roles/users permitted to view raw values, access review results, and break-glass events.
- Number of APIs/events/exports transmitting Restricted fields outside approved allowlists.
- Number of logs, traces, CI artifacts, or test copies containing improper data.
- Number of copies past retention, failed deletion jobs, and open retention exceptions.
- Pass rate of unauthorized-access, field-filtering, and lifecycle-handling tests.

Do not use "100% of fields labeled Restricted" as sufficient proof: **accurate labels with broken egress paths, permissions, and retention remain enforcement gaps**.

## 20. Incident response workflow when Restricted data leaks

When Restricted data is detected in an improper location (such as an out-of-scope log collector or downloaded CSV file), follow an accountable response workflow:

1. **Verify the event:** data type, sensitivity level, origin path, system scope, and minimal evidence sources.
2. **Contain:** halt further export/logging, revoke or restrict access at destinations where possible.
3. **Assess impact:** affected subjects, view/download exposure, timeframe, recipients, and misuse risk; coordinate with specialized owners.
4. **Handle copies:** within actual authority and capability, recall, delete, reduce granularity, or protect copies not immediately removable.
5. **Remediate root cause:** fix serializers, DTOs, loggers, proxies, policies, permissions, or pipelines.
6. **Verify:** reproduce with synthetic data, check success/error paths and places where copies could linger.
7. **Accountability:** record findings, accountable owners, and applicable notification/response obligations, avoiding pasting original data into investigation docs.

Incident reporting obligations vary by law and circumstances; do not infer a universal notification deadline solely from the Restricted label.

## 21. Guided scenario exercise

A digital services platform asks users to upload verification documents. The system labels document images and some identity details as `restricted`. However, the API returns the full `VerificationRecord` object to the support portal; middleware logs request/response bodies; the `VerificationCompleted` event carries raw images; QA snapshots production to staging; and backups exceed approved retention schedules. The dev team argues the data is encrypted in the database, so these paths are safe.

**Task:** Identify issues across purpose, labeling, permissions, copy scope, and lifecycle. Propose controls specific enough to verify.

### 21.1. Analysis

| Observation | Issue | Remediation direction |
| --- | --- | --- |
| Support UI receives full record | Restricted data exceeds display need | Use status DTO, business-scoped authorization; raw fields restricted to approved verification workflow |
| Middleware logs bodies | Leaks via logs, including errors | Disable body capture by default; allowlisted logger; review collector/APM |
| Event contains raw images | Duplication exceeding consumer need | Event carries only outcome and appropriate reference; further queries check permissions |
| Production snapshot to staging | Sensitive copies in differently controlled environment | Mock/synthetic data; dedicated controls if real data is strictly mandatory |
| Backups kept past schedule | Drift from retention and storage scope | Reconcile policies, lifecycle configs, restores, and valid exceptions |
| DB encryption treated as sufficient | No control over data post-decryption | Add controls at API/service/egress, access, cache/logs, and lifecycle |

### 21.2. Minimal output design

The support service receives only:

```json
{
  "verificationRef": "VERIFY-DEMO-001",
  "status": "REVIEW_REQUIRED",
  "updatedAt": "2026-01-01T10:00:00Z"
}
```

If a verification specialist needs to inspect documents, use a separate endpoint/workflow checking permissions on the assigned case, time-bound access, and audit metadata. Do not send raw documents in status events or support notifications.

### 21.3. Completion criteria

- Support API no longer returns raw identity fields on normal or error paths.
- No identity details/raw images appear in logs, traces, events, or test files generated from reviewed paths.
- Raw document view permissions are limited to valid roles and cases; cross-tenant tests are denied.
- Caches, DLQs, temp files, snapshots, and backups are inventoried with retention schedules and owners.
- Post-fix evidence includes schemas, tests, configs, and reconciliation results; no real records attached to tickets.

### Self-check questions

1. Why might a data field be Restricted in one system yet only Confidential in another?
2. Does database encryption guarantee safety if middleware logs bodies after decryption?
3. When is returning raw data necessary, and when is a status flag sufficient?
4. Does tokenization always render data non-sensitive? Why or why not?
5. Does the Restricted label itself determine the data retention period?
6. If the UI masks an ID number while the API response still sends the raw value, what control is missing?
7. Can an immutable backup be assumed to have deleted all data when the primary DB deletes it?
8. What evidence proves a policy is genuinely enforced at runtime?

## 22. Key takeaways

**Restricted is a classification level grounded in organizational impact and governance rules**, typically used for data requiring strict controls. Its application must have clear criteria, owners, and accountability; never guess from field names or copy another organization's tiers verbatim.

For effective protection, follow the chain **define purpose → limit fields and granularity → classify level → grant need-based permissions → control usage/sharing/logs/copies → retention and deletion → test and review**. Restricted data is truly protected when every relevant processing path has appropriate controls and the system avoids collecting, duplicating, or retaining what it does not need.
