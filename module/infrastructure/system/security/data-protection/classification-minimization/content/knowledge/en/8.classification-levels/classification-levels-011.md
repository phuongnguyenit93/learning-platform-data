# Classification matrix

**A classification matrix** is a rule table helping an organization decide **which protection tier data belongs to** and **which controls must be applied at each tier**. The matrix must establish criteria clear enough that two evaluators assessing the same asset can explain why they chose the same label or why differences warrant review.

For example: a published user guide may sit at PUBLIC; unpublished operational information may sit at INTERNAL; support tickets holding emails and private details may sit at CONFIDENTIAL; production system secret keys may sit at RESTRICTED. Level names and counts are **illustrative models**. Organizations must define official labels, impact thresholds, handling rules, and accountable owners suited to their own context.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the matrix bridges **data inventory, sensitivity labeling, usage purposes, and sharing scope** with safeguards such as masking, collection limits, access permissions, retention, deletion, and protecting logs, copies, and test data across the full lifecycle.

## 1. What problem does a classification matrix solve?

Without a matrix, classification quickly degrades into guesswork: developers label every production table "secret," analysts treat exported CSVs as "internal," while operations treats technical logs as non-sensitive. Divergent labels produce inconsistent access permissions and retention schedules.

A sound classification matrix helps:

1. **Choose tiers with justification:** rely on impacts of disclosure, misuse, unauthorized modification, and data context rather than file names.
2. **Tie tiers to handling controls:** define reader limits, sharing methods, logging rules, and copy safeguards.
3. **Apply consistently:** the same data type in a database, object storage, cache, or export file is evaluated by its actual content.
4. **Support design early:** identify which fields must not be collected, sent to other services, or written to logs.
5. **Create accountability evidence:** record labels, rationales, owners, matrix versions, exceptions, and review dates.
6. **Catch risk shifts:** data joined across sources, repurposed, shared with wider audiences, or enriched with new fields triggers re-evaluation.

The matrix needs **two complementary parts**: a *classification criteria matrix* answering "which tier?" and a *handling matrix* answering "what must be done at this tier?" A list of labels without technical rules produces no real enforcement.

## 2. Distinguishing confidentiality from integrity and availability

In information security, three attributes are commonly referenced:

| Attribute | Question | Examples |
| --- | --- | --- |
| **Confidentiality** | If unauthorized parties view the data, what are the consequences? | Leaked emails, support contents, tokens, or identity documents. |
| **Integrity** | If data is altered inaccurately or forged, what are the consequences? | Order prices, balances, or access permission configs tampered with. |
| **Availability** | If inaccessible when needed, what are the consequences? | Transaction processing halts or records needed for recovery are lost. |

A four-label matrix—PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED—usually focuses on **disclosure restriction levels**. Do not blindly take the max of all three attributes and slap RESTRICTED onto every asset needing high availability. For example, a service status page may be public while still demanding very high integrity and availability.

A practical design can maintain:

- **Sensitivity / confidentiality label:** degree of restriction on reading, transmitting, and disclosing.
- **Integrity and availability ratings:** LOW/MEDIUM/HIGH impact tiers or separate criteria driving edit protection, recovery, and service continuity.
- **Supplementary attributes:** personal data, authentication secrets, contractually bound data, combination impact across sources.

These axes relate yet do not substitute for one another. This lesson uses **a confidentiality label matrix as its primary example**, while recording integrity and availability requirements separately so risks are not missed.

## 3. Four-level reference matrix

The following matrix is an **illustrative policy for practicing design**. Specific impact thresholds and safeguards must be approved by the organization before production use.

| Level | Criteria for disclosure / misuse | Illustrative data | Access principles |
| --- | --- | --- | --- |
| **PUBLIC** | Content approved for release; disclosing the approved release causes minimal confidentiality impact. | Published FAQs, public press releases, reviewed public API docs. | Publishable via approved workflows; still protect integrity and publication sources. |
| **INTERNAL** | Information supporting internal operations; unauthorized disclosure causes limited harm. | Routine internal procedures, unpublished rollout schedules, general runbooks. | Accessible only to internal personnel and systems with a business need. |
| **CONFIDENTIAL** | Disclosure or misuse could cause significant harm to customers, employees, partners, or business operations. | Tickets holding personal data, unpublished quotes, person-linked transaction records. | Restrict by role and purpose; control exports/sharing; protect copies and logs. |
| **RESTRICTED** | Disclosure or abuse could cause severe consequences; only a tiny group is permitted access. | Production secret keys, broadly privileged tokens, certain identity docs or ultra-sensitive contextual data. | Ultra-restricted rights, specialized controls, tight access monitoring and sharing paths. |

**PUBLIC does not mean "needs no protection."** A public price list still needs protection against unauthorized edits. **INTERNAL likewise is not default read access for every employee**—it indicates content is not for the general public; actual scope narrows further by role and purpose.

**Personal data does not automatically share one label.** The right tier depends on information type, linkability, consequences, usage scope, obligations, and policy. Conversely, technical secrets containing no personal data may still require RESTRICTED.

### Define impact thresholds, not just tier names

Policy teams should articulate what "limited," "significant," and "severe" impact mean for affected parties. Consider damage magnitude, number of affected individuals or systems, recoverability, fraud risk, disruption, or breach of defined obligations.

Do not cite universal fine amounts, headcount thresholds, or outage durations across all organizations without approval. Thresholds must fit the sector, scale, contracts, and real risk.

## 4. Criteria matrix for selecting a tier

Evaluators must examine **consequences of unauthorized disclosure** in the context where data may be used and combined. The table below presents signals pointing toward each tier, not rigid legal rules.

| Criterion group | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Publication authority** | Approved for public release | Internal use only | Authorized need-to-know groups only | Minimal designated roles only |
| **Identifiability and privacy** | No private info outside validly released parts | Operational info unlikely to link to individuals | Identifiable, linkable, behavioral, or private content | Ultra-sensitive content or abuse causing major harm |
| **Obligations and contracts** | No publication restrictions on this version | Designated internal use | Confidentiality commitments or recipient limits | Specially strict contextual requirements |
| **Disclosure impact** | Low for released version | Limited | Significant | Particularly severe |
| **Expected access scope** | Public via official channels | Internal roles with need | Roles with specific tasks and purposes | Minimal list of individually approved roles/users |
| **Warning signal example** | Unpublished content is not yet PUBLIC | Internal diagrams usually stay off public websites | Emails combined with ticket contents | Tokens with broad production access |

Criteria are evaluated **together**. For instance, a CSV with millions of transaction rows cannot automatically be labeled INTERNAL merely because names are absent. Joining transaction IDs, timestamps, stores, and external sources can raise identifiability markedly.

On the flip side, an already public document might accidentally contain an inserted sensitive config URL. **Actual content** must be inspected; a filename like `public-guide` does not guarantee the entire file is safe to publish.

### How to handle data of unclear tier?

If evidence is insufficient to assign a tier, never default to PUBLIC or INTERNAL. Use **PENDING_REVIEW / UNCLASSIFIED** with cautious interim safeguards, an assigned owner, resolution deadline, and restricted sharing until an approved decision lands.

An "unclassified" status **is not the lowest sensitivity tier**. It signals missing evidence and must be tracked in the catalog and routed to a review queue.

## 5. Repeatable classification workflow

~~~mermaid
flowchart TD
    A["Select asset or field group to classify"] --> B["Check inventory, SoR, owner, and copies"]
    B --> C["Identify content, purpose, recipients, obligations"]
    C --> D["Assess disclosure impact and combination risk"]
    D --> E{"Sufficient basis to pick tier?"}
    E -->|Not yet| F["PENDING_REVIEW; temporarily restrict access"]
    F --> C
    E -->|Yes| G["Select confidentiality tier and record rationale"]
    G --> H["Separately rate integrity and availability"]
    H --> I["Map controls, retention, and sharing permissions"]
    I --> J["Data owner approves; record label and policy version"]
    J --> K["Enforce, verify, and monitor"]
    K -->|Data, purpose, or recipients change| C
~~~

A concrete implementation sequence:

1. **Define classification unit:** field, table, dataset, file, event, or export; determine effective read scope.
2. **Consult inventory and data map:** authoritative source, originating flows, owners, storage locations, and copies.
3. **Inspect actual data:** format, identifiability, joined data, publication rights, and applicable constraints.
4. **Assess impact:** whom does disclosure, misuse, alteration, or unavailability harm and how; record C and suitable I/A requirements.
5. **Propose label:** compare against matrix criteria; document rationale and uncertainties.
6. **Approve and record metadata:** data owner or delegate confirms; bind label to assetId, policy version, and review date.
7. **Apply controls:** authorization, masking, encryption where suitable, export controls, logs, backups, retention, and deletion.
8. **Review on change:** added columns, new purposes, expanded sharing, exports, source joins, or incidents.

Tier assignment should reflect the **inherent impact of data in its processing context** prior to factoring in active safeguards. For instance, a RESTRICTED API key does not become INTERNAL because it is encrypted at rest. Encryption mitigates exploitation risk; it does not change the information's nature once decrypted.

## 6. Classification by field, asset, and copy

One table can contain fields carrying multiple labels:

| Field in ticket table | Illustrative label | Rationale |
| --- | --- | --- |
| issueType | INTERNAL | Internal issue category code when standalone |
| ticketId | INTERNAL or CONFIDENTIAL depending on linkability | Can lead to specific profiles via APIs or other sources |
| contactEmail | CONFIDENTIAL | Identifies or contacts an individual |
| customerMessage | CONFIDENTIAL or higher depending on content | Free text may contain diverse private information |
| identityDocument | RESTRICTED when specially justified for collection | Identity documents carry high misuse risk |
| accessToken mistakenly logged to column/log | RESTRICTED | Grants unauthorized access if leaked |

**Field-level labels** support masking or restricting individual attributes. Yet if an API, DB account, or CSV file grants read access to all fields together, **the asset exposed across that path must be protected at the level of the most sensitive data the recipient can read**.

Practical rules:

- **Exact copies:** inherit protections matching source content.
- **Partial-field copies:** assess remaining content and linkability, while confirming readers cannot reach omitted fields via another path.
- **Masked or pseudonymized copies:** inspect underlying data, mapping tables, and re-identifiability; do not auto-downgrade.
- **Aggregated copies:** evaluate small-group or cross-source inference risk before downgrading or publishing.
- **Multi-source joined data:** re-evaluate the final product; combined data can be more sensitive than each source alone.
- **Backups, caches, temp files, logs, test data:** classify by accessible live content, not environment name or expected lifetime.

Asset- and field-level classification must leave **no enforcement gaps**: labeling a column RESTRICTED while granting readers table-wide SELECT fails field-level control goals.

## 7. Handling matrix by classification level

After picking a label, provide technical guidance and procedures clear enough to apply. The matrix below is an **illustrative baseline**; organizations may mandate stronger controls or justified environment-specific exceptions.

| Control | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Audience** | Approved publication channels | Internal roles with need | Roles with specific tasks | Ultra-narrow group, individually approved |
| **Auth and access control** | Control edit/publish rights | Authentication and role checks | Permissions by role, resource, purpose | Least privilege, privileged controls, tight reviews |
| **Storage** | Protect release integrity | Managed internal zones | Encryption and restricted access per policy | Dedicated zones/vaults if suitable; strict key management |
| **Data transit** | Protect integrity and channel as needed | Protected transport channels | Protected channels, recipient authentication | Tightly controlled channels, destination and permission limits |
| **Display** | Per approved content | Internal features needing view | Mask unneeded fields if applicable | Show minimal portion to authorized users |
| **Export and sharing** | Per publication workflow | Per internal sharing rules | Check purpose, recipient, and field limits | Explicit approval, restrict copies, monitor access |
| **Access auditing** | Prioritize admin/publish actions | Proportional to risk | Per traceability and policy needs | Tightly monitor sensitive access and permission edits |

### Rules for using the matrix

The protection matrix does not permit concluding "anyone with read access may use the data for any purpose." A user may need a field for customer support yet remain barred from using it for marketing.

For CONFIDENTIAL and RESTRICTED data, authorization generally needs to evaluate at least **subject, asset, action, record, purpose, and recipient**, depending on design. Combine RBAC, ABAC, row/column security, purpose-scoped views/APIs, and export controls.

Beyond label-driven measures, every system still requires baseline security hygiene—configuration management, change control, backups where needed, incident response, and admin account hardening. The matrix does not replace those fundamentals.

## 8. Control matrix across the data lifecycle

Labels must persist across the lifecycle, including temporary storage locations:

| Stage | Classification matrix question | Implementation measure |
| --- | --- | --- |
| **Collection** | Must this sensitive field be collected for the current purpose? | Drop excess fields; conditional collection; avoid requesting ID docs by default. |
| **Validation and input** | Might users enter sensitive info into free-text fields? | Input limits, guidance, attachment handling, unexpected data handling. |
| **Storage** | Do storage zone and admins match the label? | Partitioning, permissions, encryption, and key management per policy. |
| **Query / display** | Does the viewer need all fields or records? | Projections, row/column filtering, masking, result limits. |
| **APIs, events, sharing** | Where does data travel and which fields do recipients need? | Dedicated DTOs/schemas, payload limits, permission and destination controls. |
| **Logging / tracing** | Which values are genuinely needed to debug errors? | Log only safe metadata; block tokens, request bodies, and unneeded sensitive content. |
| **Caches, queues, temp files** | Are copies governed like labeled assets? | Field limits, TTLs, read rights, cleanup, retry/DLQ and orphan checks. |
| **Backup / restore** | What tier do copies contain, and who may restore? | Protect by content, control permissions, lifecycle, handle deleted data post-restore. |
| **Development / testing** | Can mock data replace real data? | Prefer synthetic data; exceptions require assessment, reduction, and deletion. |
| **Retention / deletion** | Do purposes and retention duties still exist? | Policies by purpose/data category; handle source and related copies. |

**Retention cannot be inferred from labels alone.** PUBLIC fields are not automatically kept forever; RESTRICTED records may still require defined retention under obligations. Durations must rely on purpose, processing conditions, obligations, and specific policies.

**Masking, encryption, and anonymization are not synonyms.** Masking generally reduces displayed characters, encryption protects data in a given state or channel, and anonymization claims require assessing re-identification risk in real context. Downgrading a transformed copy requires evidence and proper approval.

## 9. Scenario: building a matrix for a support system

Suppose a system receives delivery error reports. The design team inventories these assets:

| Asset | Content | Suggested label | Handling decision |
| --- | --- | --- | --- |
| Published FAQ | Customer user guides | PUBLIC | Public access to approved versions; control updates. |
| Internal support runbook | Staff operating procedures | INTERNAL | Relevant internal roles only. |
| Support tickets | Ticket ID, email, private details | CONFIDENTIAL | Assigned teams only; do not auto-dump to logs. |
| Document photos in special tickets | Identity documents collected with valid basis | RESTRICTED | Store separately if needed; narrow access; exclude from analytics. |
| Application credentials | Tokens or auth secrets | RESTRICTED | Dedicated secret management; never log. |
| Ticket page cache | Copies containing ticket info | CONFIDENTIAL or higher per copy | Keep only needed fields, TTL, and read permissions. |
| CSV export from tickets | Contains emails and raw content | CONFIDENTIAL or higher per content | Govern purpose, recipient, download rights, and deletion deadline. |
| Processing event logs | Event IDs, statuses, correlation IDs | Assess by linkability; typically INTERNAL/CONFIDENTIAL | Do not default lower merely because names are absent. |
| Logs accidentally containing access tokens | Production tokens | RESTRICTED | Halt emission, assess impact, remediate secrets and log copies. |
| Monthly ticket count report | Aggregated non-directly-identifying counts | Potentially INTERNAL; PUBLIC only after approval | Check small groups, linkability, and publication rights. |

Notice that **one system holds multiple data types and multiple labels**. There is no need to assign one uniform label across the entire support domain if storage, fields, and access policies can be properly separated. Conversely, if a store or API cannot separate access paths, protect it according to the highest sensitivity accessible to users.

### Illustrating an over-broad export

Analytics only needs monthly ticket counts. This export carries far too many fields:

~~~json
{
  "ticketId": "T-103",
  "createdAt": "2026-11-30T09:00:00Z",
  "issueType": "DELIVERY_DELAY",
  "contactEmail": "customer@example.test",
  "customerMessage": "Customer's private issue",
  "identityDocument": "<identity-file>"
}
~~~

Merely slapping a RESTRICTED label on this export does not solve the problem. First ask **does the purpose need those fields?** If reporting only counts issues by month and error type, aggregate inside an authorized environment and export only:

~~~json
{
  "month": "2026-11",
  "issueType": "DELIVERY_DELAY",
  "ticketCount": 42
}
~~~

The aggregated output can be evaluated for its own label, checking re-identification risks when a bucket contains very few tickets. **Minimization** reduces what needs protecting; **classification** determines how to protect what remains.

## 10. Representing the matrix in a data catalog

Labels and evidence can live in metadata to support inventory, review, and enforcement. The example below is **not a default configuration for any specific tool**:

~~~yaml
classificationPolicy:
  policyId: DATA_CLASSIFICATION_V1
  owner: security_governance
  sensitivityLevels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  defaultWhenUnknown: PENDING_REVIEW
  reclassificationRequiresApproval: true

dataAsset:
  assetId: support-tickets
  dataOwner: support_operations
  sourceSystem: support-service
  environment: production
  purposeRefs:
    - SUPPORT_RESOLUTION
  sensitivity: CONFIDENTIAL
  integrityImpact: MEDIUM
  availabilityImpact: MEDIUM
  fields:
    ticketId:
      sensitivity: CONFIDENTIAL
      reason: "Linkable to customer profile"
    issueType:
      sensitivity: INTERNAL
      reason: "Issue classification code"
    contactEmail:
      sensitivity: CONFIDENTIAL
      reason: "Customer contact identifier"
    customerMessage:
      sensitivity: CONFIDENTIAL
      reason: "May contain private content"
    identityDocument:
      sensitivity: RESTRICTED
      reason: "Sensitive identity document when collection is permitted"
  handlingPolicyRef: SUPPORT_DATA_HANDLING
  retentionPolicyRef: SUPPORT_TICKET_RETENTION
  backupPolicyRef: SUPPORT_BACKUP_POLICY
  reviewTriggers:
    - new_field
    - new_data_purpose
    - new_recipient
    - data_combination
    - security_incident
  assessment:
    status: PENDING_REVIEW
    reviewerRole: data_owner
    evidenceRef: CLASSIFICATION_ASSESSMENT_001
~~~

In this example, the asset tier is CONFIDENTIAL while one field is RESTRICTED. This is **not a contradiction** if the system enforces field-level controls and isolates access properly. If any user can read `identityDocument` through the asset, protection at that access point must reflect RESTRICTED. Since the record is `PENDING_REVIEW`, it must not be treated as live approval.

### Key metadata to include

- **assetId and locations:** distinguish authoritative source, derived tables, caches, logs, backups, and exports.
- **dataOwner and technicalOwner:** who decides labels versus who implements permissions and controls.
- **sensitivity and reason:** label paired with impact-based rationale, not just a bare string.
- **purposeRefs and recipients:** why and with whom data is used/shared.
- **fieldLabels and accessBoundary:** field-level versus dataset-level; whether read permissions are separated in practice.
- **handlingPolicy and retentionPolicy:** links to active controls and lifecycle rules.
- **policyVersion, reviewer, reviewDate, evidenceRef:** supports re-assessment and decision traceability.

Never insert real personal data or secrets into catalog metadata just to explain labels. Use descriptions, field names, and references to access-controlled assessment records.

## 11. Applying labels in applications and pipelines

A matrix must connect to enforcement mechanisms, or labels remain paper-only. A simple pipeline:

~~~mermaid
flowchart LR
    A["Data catalog and tier matrix"] --> B["Policy registry"]
    C["App / job / user"] --> D["Authenticate principal and purpose"]
    D --> E["Policy enforcement"]
    B --> E
    E --> F{"Allowed for fields and records?"}
    F -->|No| X["Deny and log safe security audit event"]
    F -->|Yes| G["Projection, masking, scope restriction"]
    G --> H["Approved API, report, or share"]
    H --> I["Track copies and retention"]
~~~

Implementation patterns:

1. **Purpose-driven schemas/DTOs:** APIs return only approved fields instead of serializing full entities.
2. **Role, scope, and resource checks:** support agents view only assigned tickets; reporting roles view only aggregates.
3. **Query controls:** views, row-level security, column-level security, or parameterized queries where supported by the platform.
4. **Data flow controls:** events carry only needed fields; block exports to unapproved recipients.
5. **Redaction and logging schemas:** never log passwords, access tokens, or unneeded request bodies; do not trust direct object-printing calls.
6. **DLP and config checks:** detect when sensitive data lands in unintended buckets, indexes, logs, or environments.
7. **Metadata propagation:** when creating copies or derived datasets, inherit labels cautiously and re-evaluate if data was transformed.

### Pre-export tier check pseudocode

The pseudocode below illustrates decision logic. Real authorization requires a policy engine integrated with authentication, purpose checks, resources, and recipients:

~~~text
function exportData(actor, purpose, assetId, requestedFields, recipient):
    policy = approvedClassificationRegistry.get(assetId)
    if policy is null or policy.status != "APPROVED":
        deny("Data classification not approved")

    if not allowedPurpose(actor, purpose, assetId):
        deny("Purpose not authorized")

    if not approvedRecipient(recipient, purpose, assetId):
        deny("Recipient not authorized")

    if not everyFieldAllowed(actor, purpose, requestedFields, policy):
        deny("Field scope exceeds approval")

    rows = queryAuthorizedRows(actor, assetId, requestedFields)
    output = applyApprovedProjectionAndMasking(rows, purpose, recipient)
    auditEvent(actor, assetId, purpose, recipient, "EXPORT", "ALLOWED")
    return output
~~~

Never trust classification tiers, purpose IDs, or roles self-reported by clients. Resolve those from authenticated identities and trusted policy sources. Never write full exported data into audit logs; keep only necessary event fields.

## 12. Change governance and label downgrading

Matrices require **ownership and change workflows**. Every catalog label must link to a policy version and approval decision. If the matrix changes, assets referencing prior versions need impact-based review.

### When is reclassification needed?

| Event | Questions to examine |
| --- | --- |
| Adding a new field to a table | Does this field raise sensitivity of the asset/API/export? |
| Joining two data sources | Does identifiability, inference, or behavior reconstruction increase? |
| Generating aggregated or masked data | Does remaining real risk justify assigning a lower tier? |
| Adding recipients or partners | Could the same content see higher-impact use in the new context? |
| Moving data to test / AI / logs | Does it create new copies or access paths? |
| Updating legal, contract, or policy rules | Do criteria and controls require updates? |
| Data leak or mis-access incident | Did prior reviews miss fields, copies, or linkage paths? |

**Downgrading labels** requires evaluation and approval, especially for masked, pseudonymized, or aggregated data. Relying solely on encryption, format conversion, dropping name columns, or moving to test environments is insufficient.

When a label changes, check copies, search indexes, dashboards, sharing policies, and current access permissions. Downgrading a source asset does not automatically downgrade all historical exports, because their contents may differ.

### Governance responsibilities

- **Data owner:** decides tiers, purposes, and processing scope within authority.
- **Data steward:** maintains inventory, metadata, review schedules, and copy label reconciliation.
- **Security / privacy:** supports impact criteria, safeguards, sensitive data reviews, and applicable obligations.
- **Technical owner:** implements permissions, masking, logs, backups, queries, and corresponding measures.
- **Consumer owner:** justifies necessity of received data, protects copies, and enforces retention and deletion paths.

Small organizations can combine roles, yet must keep clear who **owns decisions** versus who **owns execution**.

## 13. Common mistakes with classification matrices

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Labeling all production data RESTRICTED | Hurts protection prioritization, raises cost, misrepresents risk | Assess by content, impact, and actual read scope. |
| Assuming test/log data is always INTERNAL | Copies can hold PII, tokens, or production records | Classify by content; protect end-to-end. |
| Read access equals permission for any purpose | Classification does not replace purpose limitation | Bind labels to purposes and per-operation rights. |
| Downgrading after encryption | Once decrypted, data still carries the same impact | Encryption is a control; does not alter labels by itself. |
| Classifying tables only, ignoring fields | One sensitive field can sit inside a multi-purpose table | Label at field level and inspect access boundaries. |
| Masking a few characters equals anonymity | Can still re-identify or join with external sources | Assess transformation and residual risk. |
| CONFIDENTIAL label means keep longer | Labels do not define retention periods | Pick durations by purpose, obligations, and policy. |
| Matrix lives only in slides/policies | APIs, exports, and logs are not blocked automatically | Connect to policy enforcement and verification tests. |
| Using latest timestamp to pick SoR | Copies or unverified records may be newer | Base on authoritative governance and business rules. |
| Failing to update matrix as new data arrives | Labels and handling rules turn stale quickly | Set review triggers, owners, and policy versions. |

## 14. Verifying a classification matrix in practice

Use the following checks when reviewing a new feature or conducting periodic data reviews:

1. **Add a RESTRICTED field to a table:** confirm shared APIs do not accidentally return the new field; CONFIDENTIAL roles cannot read it automatically.
2. **Generate a CSV export from customer records:** confirm exact fields, recipient, protected storage, and deletion deadline.
3. **Enable DEBUG on errors:** application logs, proxies, and collectors record no tokens or full sensitive contents.
4. **Build caches / read models:** labels, permissions, TTLs, and cleanup when source records delete are explicitly defined.
5. **Create aggregated reports:** assess small-group inference risk before proposing downgrades or publication.
6. **Copy data to testing:** default to synthetic data; exceptions carry approval, data reduction, and separate retention.
7. **Employee role changes:** read, search, and export permissions on sensitive data are reviewed/revoked.
8. **Restore backups:** restoration does not bring validly deleted/processed records back without reconciliation.
9. **Edit PUBLIC docs:** integrity controls work even though data is public.
10. **PENDING_REVIEW assets:** verify no broad export/sharing rights exist while unclassified.

Metrics to track include % of assets with labels and owners, count of unclassified assets, PENDING_REVIEW turnaround time, sensitive fields detected in logs, exports lacking purpose/retention, and copies whose labels diverge from source content. Collecting metrics itself must avoid introducing extra sensitive data into monitoring tools.

## 15. Exercise: building a matrix for an e-commerce system

A system consists of these assets:

~~~text
public-faq: published help articles
internal-runbook: staff operating guides
order-db: order ID, status, account ID, delivery address
support-db: ticketId, email, inquiry content, attached ID photo
secrets-store: production service access keys
shipping-cache: order status + full delivery address
support-debug-log: processing errors + request bodies that may contain tokens
analytics-warehouse: weekly late-delivery counts by region
test-dataset: support-db copy with masked emails but intact ticketId
~~~

**Tasks:**

1. Propose confidentiality labels per asset; identify assets needing field-level classification.
2. Name at least three cases requiring **integrity or availability** checks independent of confidentiality labels.
3. Identify which data needs not be copied to generate the late-delivery report.
4. State how to remediate logs holding tokens and test copies containing `ticketId`.
5. Choose two verification tests proving the policy is genuinely enforced.

### Suggested solution guide

| Asset | Reference label | Rationale and key controls |
| --- | --- | --- |
| public-faq | PUBLIC | Already published; still restrict who may edit. |
| internal-runbook | INTERNAL | For operations staff with need. |
| order-db | CONFIDENTIAL or by field | Contains customer-linked data and addresses; row/column controls. |
| support-db | CONFIDENTIAL, with photo field potentially RESTRICTED | Table holds private details; attachments need separate authorization. |
| secrets-store | RESTRICTED | Production access secrets; key management and special privileges. |
| shipping-cache | CONFIDENTIAL | Address copies still require matching permissions and TTLs. |
| support-debug-log | RESTRICTED while holding tokens | Stop token logging, run incident handling, remediate log copies. |
| analytics-warehouse | INTERNAL or tier assessed by content | Aggregates may be less sensitive; inspect small-group risk. |
| test-dataset | Do not auto-downgrade | Masked emails do not prove anonymity; ticketId remains linkable. |

**Integrity / availability:** `public-faq` needs content release integrity; `order-db` needs state and transaction history integrity; `secrets-store` needs permission-config integrity, while order service may need high availability. These requirements are assessed independently rather than derived solely from CONFIDENTIAL or PUBLIC labels.

**Report minimization:** counting weekly late deliveries by region generally needs no emails, full addresses, ticket bodies, or tokens. Aggregate from timestamps, statuses, and regions at suitable granularity, exporting counts rather than raw records.

**Logs with tokens:** halt secret logging, evaluate where logs were shipped, remediate tokens per workflow, and inspect log copies/indexes/backups. **Test dataset:** prefer mock data; if real data must stay under an approved exception, evaluate linkability, permissions, location, labels, and duration.

**Verification:** (a) dashboard viewers cannot access addresses and emails via APIs or exports; (b) erroring requests holding mock tokens never leak those values into app logs, collectors, or dashboards. Backup/restore and deletion request tests can be added.

### Self-assessment checklist

- Have I separated the **label selection matrix** from the **label-based control matrix**?
- Do label criteria rely on **content, impact, purpose, and linkability** rather than system names?
- Did I assess **confidentiality, integrity, and availability** separately?
- When an asset holds multiple fields, do I know the **effective read scope** and the most sensitive field a reader can view?
- Are copies, logs, backups, temp files, test data, and exports **classified by content**?
- Do downgrade decisions have **rationale, evidence, and approvers**, rather than relying solely on masking or encryption?
- Do usage permissions check **purpose and necessity**, beyond confidentiality labels?
- Are retention and deletion based on **specific purposes and obligations**?
- Are owners, policy versions, review triggers, and **enforcement tests** in place?

**Expected learning outcome:** learners can design a classification matrix with clear criteria and protection tiers, classify assets and fields by real impact, integrate integrity/availability needs, map labels into access rights and handling measures, and verify classifications hold across sharing flows, masking, logs, copies, retention, deletion, and test environments.
