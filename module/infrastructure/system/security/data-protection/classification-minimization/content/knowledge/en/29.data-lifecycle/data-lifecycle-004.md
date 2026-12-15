# Share data in the Data lifecycle: Purposeful, Scoped Sharing and Copy Control

## 1. What is Share data in the data lifecycle?

**Share data** is the stage where a subject or system **grants access to, transfers, publishes, or makes data available to another subject/system** to fulfill a defined purpose. Recipients can be **users within the same organization, an internal service, a data processing partner, a customer, an audit body, or the public**, depending on the case. A single share can create **new permissions, new data flows, new copies, and new management obligations**.

In module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, this stage connects directly to **data inventory, classification/sensitivity labeling, processing purpose, collection/storage/processing limits, masking/redaction, encryption, DLP, retention/deletion, and protection of logs, backups, and test data**. Data well-encrypted at the source can still be shared improperly if the application **decrypts and sends more fields than the recipient needs**.

For example, an e-commerce platform has an order containing **order_ref, status, recipient name, contact number, address, purchase history, and support notes**. A delivery partner may need the **order code and necessary delivery info for currently assigned orders**, yet does not need **the entire purchase history or internal notes**. Likewise, an executive dashboard only needs **order counts by province**, not a CSV file listing every individual address.

> **Core Principle:** Share only **necessary data**, to **authorized recipients**, for a **defined purpose**, through a **controlled channel**, within a **valid timeframe and usage scope**. Read permission at the source **does not automatically grant permission to export, copy, or onward share**.

### Learning Objectives

After this lesson, learners will be able to:

1. Place Share data within the **Collect → Store → Use/Process → Share → Retain/Archive → Delete** sequence, understanding flows can loop and spawn copies.
2. Distinguish **internal access, service-to-service sharing, external transfers, delegated access, public release, and onward sharing**.
3. Create a **purpose × recipient × field/row × action × channel × retention** matrix.
4. Design **data contracts, recipient registries, grants, policy decisions, and enforcement** based on labels, purpose, and object relationships.
5. Select **projection, aggregation, masking/redaction, encryption, and tokenization** to minimize shared data.
6. Handle **APIs, events, files, collaboration, BI, and partners** without disseminating unnecessary raw originals.
7. Understand the limits of **TLS, DLP, link revocation, KMS decrypt, and encryption at rest** once the recipient already holds plaintext.
8. Design **audits, retention, deletion propagation, incident response, tests, and backup/restore controls**.

## 2. Sharing is more than sending a file

A system can share data in many forms; each form creates different risks.

| Form | Example | Creates new copy or permissions? | Control points to check |
| --- | --- | --- | --- |
| **Internal read access** | Support opens a ticket record via UI. | May only grant read access, yet browsers/caches/logs may keep copies. | Object/field authorization, masking, session, audit. |
| **API response** | Service returns JSON with contact info. | Response may be saved by clients, gateways, tracing. | Schema/DTO, purpose, caller, no-store when needed, TLS. |
| **Event publication** | Publish order status to consumers. | Message copied to broker, retries, DLQs, downstream. | Minimal event contract, consumer ACLs, retention/replay. |
| **Managed file export** | Delivery CSV in object storage. | File and versions, links, backups, downloaded copies. | Row/field contract, recipient, TTL, object lifecycle. |
| **External transfer** | Partner receives delivery details. | Usage rights and lifecycle obligations transfer to recipient. | Contract/processing conditions, endpoint identity, onward sharing. |
| **Workspace collaboration** | Sharing documents with a group. | New ACLs, desktop sync, external links. | Labels, members/guests, inherited ACLs, link types, expiry. |
| **Analytics/BI sharing** | Regional summary dashboard. | Results, datasets, or images may be downloaded. | Aggregation, small groups, query/export rights. |
| **Public release** | Publishing redacted documents. | Published copy can persist long, hard to retract. | Approval, real redaction, metadata/attachment review. |
| **Delegated operation** | Service calls customer without exposing phone to agent. | Service uses plaintext yet requester receives only a receipt. | Task-based authorization, do not return raw fields. |
| **Backup/migration transfer** | Copying encrypted dataset across environments. | Copies and key/restore dependencies exist. | Environment, retention, key grants, migration scope. |

**Viewing on screen is also a form of use/disclosure**, yet does not always carry the same risk as downloading 100,000 records. Manage **actions** separately rather than using one **CAN_READ_DATA** flag for every dissemination method.

## 3. Where does Share data sit in the Data lifecycle?

The lifecycle is not always linear: a system can **collect, share with a partner, receive status back, store copies, process further, share internally, and eventually delete**. Each share can spawn a separate lifecycle branch.

~~~mermaid
flowchart LR
    A["Collect: minimal fields"] --> B[("Store: classified data")]
    B --> C["Use/Process: purpose-bound"]
    C --> D{"Share necessary?"}
    D -- "No" --> E["No transfer / local result"]
    D -- "Yes" --> F["Minimize + authorize + protect"]
    F --> G["Approved recipient/channel"]
    G --> H[("Recipient copy / access grant")]
    B --> I["Retain/Archive by schedule"]
    H --> J["Recipient use + own lifecycle"]
    I --> K["Delete source and managed copies"]
    J --> L["Expire access + downstream retention/delete"]
    L -. "Ack/reconciliation" .-> K
    C -. "derived results" .-> B
    G -. "response/status" .-> C
~~~

### Three shifts when crossing Share

1. **Trust boundary shifts:** data leaves the zone directly controlled by the source owner. The recipient may have different policies, devices, and contractors.
2. **Data surface expands:** a JSON payload, file, preview, event, dashboard, or token mapping becomes a new asset. Source retention **does not automatically apply** to the new copy.
3. **Revocability decreases:** once a valid recipient downloads plaintext, revoking tokens/links only blocks **new access** on the controlled channel; it does not delete already-downloaded copies.

### Design rule

Every sharing path needs a known **data owner**, **purpose**, **approved fields/rows**, **recipient identity**, **channel**, **data copy owner**, **retention/delete obligations**, **audit evidence**, and a **revocation mechanism**. If a path cannot answer these questions, do not label it "governed".

## 4. Distinguishing Purpose, recipient, channel, and action

**Purpose** is why data is used; **recipient** is the receiving party; **channel** is the transfer path/mechanism; **action** is the operation type. These four dimensions **do not substitute for each other**.

| Dimension | Question | Example |
| --- | --- | --- |
| **Purpose** | Why share? | Deliver assigned orders, schedule alerts, justified reconciliation. |
| **Recipient** | Who/which function actually receives data? | Carrier A, notification provider B, support agent for ticket X. |
| **Channel** | How does data travel? | mTLS/TLS API, secure portal, governed SFTP, topic/event. |
| **Action** | What may be done? | Read masked, decrypt for operation, export one batch, print, public release. |
| **Scope** | Which slice of data? | Only today's appointments for tenant A, 3 fields, max N rows. |
| **Time** | When may it be used/shared? | While assignment is active; grant expires after workflow. |
| **Conditions** | Which prerequisites are mandatory? | Authorization, processing contract, verified recipient, DLP checks. |

### A recipient is not automatically allowed across every channel

Carrier A may be approved to receive data via a **partner API**, which does not mean any email address with Carrier A's domain may receive a CSV, or that the carrier may copy it to a public bucket. Recipient and channel must be **checked together**.

### One purpose does not open every field

For **assigned_delivery**, needing a delivery address does not imply needing purchase history, payment records, support notes, or user accounts. **Purpose-to-field mapping** is the basis for data contracts and pre-egress filtering.

## 5. Deciding whether to share: necessity test

Before opening an API, generating a file, or granting access, perform a **necessity test**.

1. **Is the purpose clear and currently valid?** If the purpose has ended, stop sharing.
2. **Does the recipient truly need the data?** Can we perform the action on their behalf, or return a boolean, aggregate, or reference?
3. **Which fields are Required/Conditional/Derived/Not Needed?** Do not share fields "just in case for later".
4. **Is the current granularity needed?** Province instead of street address, age range instead of birth date, code instead of raw identifier.
5. **Is the full record count needed?** Only records belonging to active assignments, cases, and valid time windows.
6. **Can data stay at the source?** Recipient calls a scoped API instead of downloading the entire dataset.
7. **Is the data still within processing/retention rights?** Do not restore deleted files to share them.
8. **Can the recipient fulfill the purpose safely?** Contracts, IAM, audit, channels, downstream copy controls.
9. **When the use case ends, what must terminate?** Revoke access, stop events, delete managed exports, and follow up.

### Illustrative R/C/D/N matrix

Notation: **R = Required**, **C = Conditional**, **D = Derived**, **N = Not Needed** for a given purpose.

| Field | Customer viewing status | Delivery carrier | Analytics by province | Support handling ticket |
| --- | --- | --- | --- | --- |
| **order_ref** | R | R | N or D depending on aggregation | C |
| **status** | R | R | D | C |
| **recipient_phone** | N | C if contact needed | N | C per case |
| **delivery_address** | N | C/R per delivery workflow | N | C per case |
| **province_code** | N | D/C | R | N |
| **purchase_history** | N | N | N unless within purpose | N |
| **support_note** | N | N | N | C per ticket and classification |
| **payment_secret** | N | N | N | N |

**R does not mean the recipient is automatically permitted**: actor/recipient authorization, classification, processing conditions, and protection methods are still required. **C** requires a **verifiable runtime condition**; **D** requires a purposeful derivation process and data-linkage risk assessment.

## 6. Classification and the impact of combined datasets

The labels **Public, Internal, Confidential, Restricted** below are **example taxonomy**, not universal mandatory rules. Organizations must use their own labels and impact scales.

| Illustrative label | Example | Sharing controls usually needing evaluation |
| --- | --- | --- |
| **Public** | Content approved for publication. | Verify exact version, integrity, no hidden metadata/attachments. |
| **Internal** | Non-public operational report. | Role, internal purpose, approved recipient/workspace, restrict external. |
| **Confidential** | Phone, address, contracts, or customer records. | Field/row minimization, recipient policy, encryption and audit, copy retention. |
| **Restricted** | Secrets, private keys, credentials, or high-impact data per policy. | Avoid sharing if unnecessary; dedicated service/channel, restrict decrypt/export, heightened review. |
| **Unknown/unlabeled** | Newly uninventoried file or unscannable by detectors. | Do not default to Public; keep temporary protection and require classification/owner review. |

**Labels can escalate upon combination:** a dataset containing location + time + pseudonymous customer ID can reveal individual behavior even though each field alone looks minimally sensitive. When sharing **thousands of records**, scale and linkability can increase risk beyond a single record.

### Do not downgrade a label just because it is encrypted

Ciphertext can still be decrypted with keys; recipients may hold keys or access to a decrypt service. **An encrypted export does not automatically become Public**; keys, recipients, purposes, and copies must be governed. Likewise, **directly hashing** a low-entropy phone number does not guarantee anonymity.

### Sharing redacted documents

A released document must **genuinely strip** undisclosed data from text, OCR layers, metadata, annotations, and attachments. Drawing black rectangles on a PDF and sending the original with underlying text is **presentation masking**, not safe redaction.

## 7. Actors and roles involved in Share decisions

| Role | Responsibility | Does not automatically have authority to |
| --- | --- | --- |
| **Data/business owner** | Defines purpose, necessity, classification, recipients, and data quality. | Bypass security/hard policies unilaterally. |
| **Application owner** | Enforces object/field authorization, projection, and API schemas. | Alter approved processing conditions unilaterally. |
| **Recipient/partner owner** | Verifies recipient, contract, accounts, and downstream data use. | Grant partner access to every asset. |
| **Security/DLP owner** | Evaluates egress controls, encryption, bypasses, and monitoring. | Turn past alerts into retroactive approvals. |
| **Privacy/legal reviewer when needed** | Verifies processing conditions, liabilities, and case-specific sharing limits. | Default access to view plaintext or export all records. |
| **KMS/secret operator** | Manages key lifecycle, key IAM, and rotation. | Business right to read all customer data. |
| **Recipient processor/consumer** | Uses only for purpose and scope, protects, deletes per applicable requests. | Onward share unilaterally or retain indefinitely. |
| **Audit/control owner** | Verifies approvals, transfers, expiry, incidents, and deletion evidence. | Store raw datasets in logs indefinitely. |

**Separation of duties** matters for external/high-impact sharing: requesters should not self-approve high-risk exceptions, and ops admins must not grant cross-tenant sharing rights just because they hold IAM admin. Not every API call needs two reviewers; scrutiny must be **proportional to risk and workflow**.

## 8. Building a Data sharing inventory and data flow map

A **sharing inventory** is a structured record of approved, operating sharing flows; it should update whenever there is a **new recipient, new field, new integration, or changed purpose**.

### Minimum metadata fields

| Field | Meaning |
| --- | --- |
| **sharing_flow_ref** | Flow ID, linking inventory/policy/data contract. |
| **source_asset_ref / owner** | Source and accountability for the data. |
| **purpose_ref / processing_conditions** | Active purpose and processing conditions. |
| **classifications / field_categories** | Labels/data sets, including derived/free-text. |
| **row_scope / subjects / tenant** | Shared subjects and filtering criteria. |
| **recipient_ref / relationship** | Who receives and contractual/business role. |
| **channel / endpoints** | API, portal, topic, export path, geographic boundary when applicable. |
| **protection_controls** | TLS, tokenization, masking, row auth, DLP, audit. |
| **retention_and_deletion_ref** | Schedule of the shared copy and downstream responsibilities. |
| **grant_or_contract_version** | Version/expiry/review triggers. |
| **evidence_ref / incident_owner** | How to reconcile and handle violations. |

### Illustrative data map

~~~mermaid
flowchart TD
    U["Customer / verified actor"] --> A["Order API"]
    A --> P["Purpose and row/field policy"]
    P --> DB[("Classified order database")]
    DB --> PROJ["Minimal recipient projection"]
    PROJ --> DLP["DLP + egress contract gate"]
    DLP --> API["Partner API via TLS"]
    DLP --> F[("Managed encrypted export")]
    DLP --> EV["Minimal event payload"]
    API --> R["Approved carrier"]
    F --> R
    EV --> C["Approved consumer"]
    DB -. "Backup" .-> B[("Encrypted backup")]
    F -. "Version / archive" .-> O[("Object versions")]
    R --> X["Recipient retention and deletion"]
    C --> X
    O --> X
    P -. "Decision metadata only" .-> AUD[("Minimal audit")]
    DLP -. "Transfer metadata only" .-> AUD
~~~

This is a **reference architecture**, not a claim that backups or events automatically follow source retention. The data map must cover **proxies, caches, search, queues/DLQs, export versions, partner backups, tests, and telemetry** whenever those components can store relevant data.

## 9. Trust boundaries and sources of authority

A Share flow crosses multiple **trust boundaries**: browser → API, service → DB, service → broker, service → partner, partner → subcontractor. At each boundary, know:

- **Who authenticates whom?** Actor/session, workload identity, service credentials, recipient certificate/account.
- **Who authorizes what?** Object/tenant/field/action/purpose, key decrypt, recipient contract.
- **How is the actual payload selected?** Server-side SQL/DTO projection, not fetching full entities and masking on UI.
- **Where does plaintext exist?** App memory, partner responses, logs/traces, browser/cache, files/exports.
- **Return path and deletion?** Recipient acknowledgments, time windows, revocation, backup restore.

### A caller cannot self-declare permissions

Clients may send **requested_record_ref, requested_action, recipient_ref** as a request. The server must resolve **verified tenant, record owner, assignment, purpose, field contract, and key scope** from trusted sources. Never use caller-fabricated JSON like **approved=true**, **tenant=another_company**, **role=admin** to open egress.

### A backend service token is not every end user's permission

A service-to-service token proves **workload identity** and certain scopes, not necessarily that the end employee is authorized to read a specific record. When a service acts on behalf of a user, **trusted actor delegation/authorization** is required; prevent high-privilege backends from becoming a **confused deputy** serving data to lower-privilege callers.

## 10. Risk assessment before issuing a sharing grant

Do not check only **field count**. Sharing risk also depends on linkability, recipient, revocability, channel, and duration.

| Risk dimension | Question | Variant example |
| --- | --- | --- |
| **Sensitivity** | Field/asset label and exposure impact? | Public release vs Restricted secret. |
| **Volume/aggregation** | How many subjects/records; repeated over time? | One shipment vs 50,000 records. |
| **Linkability** | Does combining ID, time, location re-identify? | Province summary vs per-ID delivery history. |
| **Recipient trust** | Identity, accountability, downstream, subcontractors? | Registered partner vs anonymous public link. |
| **Purpose necessity** | Does recipient need raw or only aggregate/reference? | Analytics needs no phone to count by province. |
| **Channel** | TLS, managed object, email, USB, printing? | Per-row API vs CSV sent to personal email. |
| **Reversibility** | Can access be revoked? Are there offline copies? | Short-lived link vs full downloaded file. |
| **Lifecycle** | Retention/deletion, backups, legal holds, restores? | Temp file persists forever via backup versioning. |
| **Identity/access** | Does channel authenticate recipient and check row/tenant? | Domain allowlist does not authenticate an individual recipient. |
| **Observability** | Is there evidence of fields/rows sent, outcome, and owner? | HTTP 200 does not prove downstream deletion. |

### Risk-based decisions do not override hard prohibitions

A risk score can help choose between **policy-based approval** and **human review**, yet **cannot legitimize** an unapproved recipient, deleted data, out-of-purpose fields, or requests to share secrets against policy. Prohibited conditions must be handled separately before weighing utility vs risk.

## 11. Recipient registry: verifying the exact receiving party

A **Recipient registry** is the governance source for identities and data-receipt conditions of partners, workloads, groups, or workspaces. It prevents a requester from **typing an arbitrary URL/email and asking the system to trust the recipient**.

### Attributes that can be managed

| Attribute | Purpose |
| --- | --- |
| **recipient_ref** | Stable internal ID, not just an email domain. |
| **legal_or_business_entity_ref** | Contractual/business accountable entity; dependent relationships when needed. |
| **identity_binding** | API client identity, account, certificate, managed tenant, authenticated user. |
| **allowed_purposes** | Purposes the recipient is allowed to participate in. |
| **allowed_asset_categories** | Data groups/labels permitted per contract. |
| **allowed_actions/channels** | Read, managed portal, API, file; do not default to print/onward export. |
| **onward_transfer_controls** | Conditions for forwarding, subcontractors, or subsequent recipients. |
| **retention/deletion_commitment** | Retention duration, deletion method, and verification capability on request. |
| **effective/expiry/review** | Partner status, review date, and deactivation. |
| **incident_contact** | Party responsible for receiving containment/investigation requests. |

### Do not treat a domain as an identity

An email domain can contain hundreds of accounts, aliases, and auto-forwards. **Allowing \*@partner.example** does not equal **authorizing only the handler of shipment X**. For partner APIs, verify appropriate **client identity, token audience/scope, certificate/endpoint**. For portals, check **account and object ACLs**, not merely a token-bearing URL.

### Update recipients alongside permissions

When a partner's contract ends or a carrier loses an assignment, **stop future transfers**, revoke tokens/links, update IAM/recipient registry, and inspect queued jobs. Never let "previously approved partner" become permanent access.

## 12. Processing conditions and recipient responsibilities

In practice, sharing data may involve **legal regulations, contracts, processing purposes, data subject rights, and security commitments**. This lesson **does not default to one legal basis across all jurisdictions or relationships**, instead outlining design questions to verify with authoritative teams.

### Governance checklist before external sharing

1. **Purpose/processing condition:** does the sharing activity fall within established purposes and conditions?
2. **Party roles:** is the recipient processing under instruction, an independent-purpose entity, an infrastructure provider, or the public? Do responsibilities differ?
3. **Instructions/contracts:** are field/row limits, use, onward sharing, sub-processors, security, and retention clearly specified?
4. **Notice/rights:** are disclosures, rights fulfillment, or withdrawal/choice mechanisms required by the context?
5. **Geographic boundary:** where are data or copies processed; are cross-border/regional rules applicable?
6. **Security incidents:** are contact channels, response timelines, evidence, and notification duties defined?
7. **Deletion/return:** when purpose/contract ends, what must the recipient delete, return, or keep under independent obligations? How can it be evidenced within feasibility?
8. **Subcontractors/onward transfers:** may the recipient transfer data further; what conditions apply down the chain?

### Do not manufacture processing bases via UI checkboxes

A user clicking "I agree to share" does not automatically satisfy all required conditions in every context; understand **who decides, which data, which purpose, when, whether withdrawal exists, and other independent purposes**. Avoid hardcoding "consent = true means every field may be shared".

### Retention limits can differ across parties

The source may retain order records on one schedule, while a partner retains delivery receipts for another justified duration. **Sharing policies must clarify accountability**, rather than assuming a link's TTL equals the recipient's retention.

## 13. Read permission, decrypt permission, and share permission are three decisions

A user may view a **masked phone** in UI, a service may call KMS decrypt to contact the customer, and a partner may receive **phones for assigned orders**. These are **three distinct permission sets**.

| Permission | Action | What it does not automatically permit |
| --- | --- | --- |
| **VIEW_MASKED** | View coarsened value. | Full value or export. |
| **VIEW_FULL / APPROVED_REVEAL** | View full value of allowed field. | Bulk download/partner share. |
| **DECRYPT_FOR_OPERATION** | Service uses plaintext to execute a task. | Returning plaintext to end actor. |
| **EXPORT_SCOPED** | Create download/managed file with row/field contract. | Public links or onward sharing. |
| **SHARE_WITH_RECIPIENT** | Transfer to an approved recipient/channel/purpose. | Sharing with anyone sharing the same domain. |
| **ONWARD_SHARE** | Recipient forwards under separate conditions. | Automatic right merely from initial receipt. |
| **PUBLIC_RELEASE** | Publish approved copy to public scope. | Using copies unchecked for redaction and metadata. |
| **MANAGE_KEYS / MANAGE_GRANTS** | Administer keys or permissions. | Default access to view business records. |

### PEP before and after handling plaintext

Place a **Policy Enforcement Point** at data access ingress, at **decrypt**, and before **egress/transfer to recipient** when needed. **KMS allow** does not let a caller read arbitrary records; **source SELECT permission** does not grant public export.

### Permissions by actor and workload

An operational job under a service identity may be permitted to call a partner API, yet must be bound to verified **purpose, asset, tenant, and manifest**. If triggered on an employee's behalf, storing **trusted initiating actor/delegation context** may be required; do not trust self-sent HTTP headers.

## 14. Authorization matrix: RBAC, ABAC, ReBAC, and purpose

A strong policy combines **roles, attributes, relationships, and current purpose**, instead of checking only a single data label.

| Approach | Example | Weakness when used alone |
| --- | --- | --- |
| **RBAC** | Role CARRIER_SERVICE may call delivery API. | Does not know which shipments are assigned. |
| **ABAC** | Caller and record tenant match, label/destination valid. | Does not prove relationship to each shipment. |
| **ReBAC** | Carrier A has an active assignment for shipment X. | Does not define fields/recipient/channel/expiry. |
| **Purpose restriction** | Only for order delivery or approved reports. | Easily spoofed if caller self-declares purpose. |
| **Recipient contract** | Carrier only receives delivery fields. | Does not confirm current row assignment. |
| **DLP policy** | Blocks uploading raw contacts to public domains. | Does not replace object authorization in APIs. |

### Combined decision

~~~text
ALLOW_SHARE only if:
    verified_actor_or_workload
    AND current_tenant_and_object_authorization
    AND active_business_relationship_or_assignment
    AND field_set_subset_of_approved_purpose_contract
    AND current_processing_conditions_allow_sharing
    AND verified_recipient_and_approved_channel
    AND classification_and_risk_controls_satisfied
    AND current_grant_or_workflow_authority
    AND object_and_policy_versions_still_compatible
    AND retention_and_deletion_state_allow_use
    AND no_non_overridable_prohibition
ELSE:
    DENY_OR_HOLD_WITHOUT_EGRESS
~~~

**Deny or hold** means not returning sensitive data to the recipient while evidence is insufficient, not sending first and waiting for a reviewer's reply.

### Preventing IDOR/BOLA and cross-tenant leaks

When an API accepts **shipment_ref**, verify that specific record belongs to the right tenant and is assigned, not merely that the service token carries role DELIVERY. **Hard-to-guess IDs are not authorization**; queries missing tenant/assignment filters can still read others' data.

## 15. Control plane and data plane: architecture for controlled sharing

Separate the **control plane** (policy, approval, grants, registry, audit) from the **data plane** (query, transform, encrypt, transfer). This lets reviewers evaluate scope without necessarily viewing raw data, and lets gateways enforce checks before releasing data.

~~~mermaid
flowchart TD
    REQ["Verified requester / business job"] --> PDP["Policy Decision Point"]
    REG["Purpose, classification, recipient registry"] --> PDP
    OWN["Current assignment / record policy"] --> PDP
    PDP --> AP{"Approval required by risk?"}
    AP -- "Yes" --> REV["Independent reviewer"]
    AP -- "No" --> GR["Issue bounded grant"]
    REV --> GR
    GR --> PEP["Share Policy Enforcement Point"]
    REQ --> PEP
    PEP --> CK{"Revalidate current authorization?"}
    CK -- "No" --> DENY["Deny / hold"]
    CK -- "Yes" --> DATA["Read minimal row/field projection"]
    DB[("Classified data store")] --> DATA
    DATA --> PROTECT["Mask/aggregate/encrypt as appropriate"]
    PROTECT --> DLP["DLP / recipient contract checks"]
    DLP --> GATE["Managed channel transfer"]
    GATE --> REC["Verified recipient"]
    PEP -. "Decision metadata" .-> AUD[("Minimal audit")]
    GATE -. "Outcome, no payload" .-> AUD
    REC --> COPY["Recipient copy lifecycle"]
    COPY --> DEL["Retention, deletion, follow-up"]
~~~

### Why approval alone is insufficient

An approval issued when **shipment X belonged to Carrier A** may become stale by the time the worker runs. The PEP must **recheck current assignment and content version**, even if the grant has not expired. If a reviewer approved a 100-row CSV and the user later changes it to 150 rows, **the old grant does not authorize the new file**.

### Do not build a "sharing oracle"

An endpoint accepting **arbitrary object_ref, tenant, recipient_url, approved=true** and using a high-privilege service account to fetch and transmit data becomes a **confused deputy**. The backend must resolve scope from a **trusted asset/recipient registry**, never letting callers expand privileges.

## 16. Request and sharing grant lifecycle

Do not store **is_shared=true** on a customer row and treat it as perpetual permission. A grant should carry **identifier, actor/workload, asset/version, field/row scope, recipient, action, purpose, TTL, usage limit, and status**.

~~~mermaid
stateDiagram-v2
    [*] --> NOT_REQUESTED
    NOT_REQUESTED --> REQUESTED: scoped_share_need
    REQUESTED --> REJECTED: invalid_or_unapproved
    REQUESTED --> PENDING_REVIEW: elevated_risk
    REQUESTED --> APPROVED: policy_approval
    PENDING_REVIEW --> APPROVED: independent_approval
    PENDING_REVIEW --> REJECTED: review_denied_or_timed_out
    APPROVED --> ACTIVE: grant_issued_with_scope
    ACTIVE --> CLAIMED: authorized_use_claimed
    CLAIMED --> COMPLETED: transfer_verified
    CLAIMED --> RECONCILE: outcome_unknown_or_partial
    RECONCILE --> COMPLETED: outcome_confirmed
    RECONCILE --> REVOKED: invalid_or_unrecoverable
    ACTIVE --> EXPIRED: ttl_or_usage_limit
    ACTIVE --> REVOKED: purpose_or_assignment_changed
    ACTIVE --> SUSPENDED: incident_signal
    SUSPENDED --> REVOKED: containment_decision
    COMPLETED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

**This model is logical**, not claiming every system needs every state or distributed transactions. A **COMPLETED** grant only means the transfer reached a defined/reconciled state; **it does not prove the recipient used it properly or deleted copies on expiry**.

### Grant attributes to include

~~~text
grant_ref            unique, opaque, server-generated
actor_ref/workload   verified, not caller-declared
tenant_ref           resolved from trusted object ownership
asset_ref/version    immutable approved source/manifest
field_contract_ref   allowlist of fields/row selection
purpose_ref          current approved business purpose
recipient_ref        identity from registry
channel/action       exact approved transfer path
effective/expiry     server-controlled timestamps
max_uses/volume      bounded and atomically enforced
policy_version       approval and current rules reconciled
status               ACTIVE/CLAIMED/EXPIRED/REVOKED/etc.
correlation_ref      link decision, transfer and audit
~~~

### JIT and step-up

For sensitive data or rare external transfers, issue **just-in-time grants** and require **fresh step-up authentication**. Do not apply one blanket duration for everything; duration must match the task, risk, and usability. A short grant covering every asset for 10 minutes still has a larger blast radius than a grant scoped to a single object.

## 17. Approvals, break-glass, and justified exceptions

**Policy-based approval** can suit recurring flows vetted by data owners, security, and recipient owners. **Human approval** may be required for new recipients, high-impact data, large volumes, or out-of-contract situations. Emergency exceptions require a **pre-designed emergency workflow**, not skipping policies because it is "urgent".

| Situation | Handling direction |
| --- | --- |
| Status API returns 3 fields with proper permission. | Standard authorization, not necessarily human approval per request. |
| Assigned carrier needs delivery address. | Conditional flow by assignment/contract, audit, and time bound. |
| Export Confidential data to new partner. | Vet owner, recipient, purpose, data minimization, and approval. |
| Bulk export across tenants or Restricted assets. | Heightened risk review; may deny or require multi-party approval. |
| Data transfer needed during severe incident. | Bounded break-glass, monitoring/post-review; hard prohibitions still apply. |
| Data already validly deleted. | Do not restore to fulfill an old sharing grant. |

### Separation of duties

For high-risk sharing, requesters do not self-approve; a policy admin able to edit configs is not allowed by default to **self-approve a large export and run it**. Approvers generally only need **metadata, labels, row/field counts, recipient, purpose, and masked previews**; raw datasets need not be emailed for approval.

### Exceptions must not become the default

If a team requests the same exception daily, review the **integration, data contract, or detector** instead of renewing grants endlessly. If a DLP channel cannot enforce fine scope, a **managed egress service** enforcing policy at row/field level may be required.

## 18. Data sharing contract: schema, fields, purpose, lifecycle

A **data contract** should specify **which fields, types/semantics, for which purpose, schema version, recipient/channel, permissions, retention, and change process**. This technical contract complements legal/governance contracts where applicable.

### Illustrative YAML governance/technical contract

~~~yaml
# Example policy metadata, NOT directly runnable Spring/KMS/DLP configuration.
contract_ref: approved_carrier_delivery_share
contract_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  source: order_data_owner
  recipient: carrier_integration_owner
  security: data_protection_security
purpose_ref: assigned_last_mile_delivery
source_asset_ref: orders_and_delivery_contacts
recipient_ref: carrier_A_verified
environment: production
channel:
  type: managed_partner_api
  require_tls: true
  verify_recipient_identity: true
  prohibit_unverified_redirects: true
scope:
  tenant: from_trusted_assignment_registry
  rows: actively_assigned_shipments_only
  time_window: current_delivery_window
  fields:
    - name: shipment_ref
      need: required
      classification: Internal
    - name: recipient_phone
      need: conditional
      condition: contact_method_approved_and_needed
      classification: Confidential
    - name: delivery_address
      need: conditional
      condition: full_address_required_for_delivery
      classification: Confidential
    - name: status
      need: required
      classification: Internal
  explicitly_excluded:
    - purchase_history
    - payment_reference
    - support_note
    - integration_secret
permissions:
  require_current_tenant_and_object_auth: true
  require_active_carrier_assignment: true
  require_current_purpose: true
  forbid_bulk_plaintext_export_without_separate_grant: true
  forbid_unapproved_onward_transfer: true
protection:
  minimize_before_encrypt: true
  managed_transport: true
  dlp_policy_ref: approved_partner_egress_policy
  prohibit_raw_payload_logs: true
  sensitive_field_decrypt_permission: separate_and_scoped
lifecycle:
  source_retention_ref: order_delivery_retention_schedule
  recipient_retention_ref: partner_delivery_copy_schedule
  link_expiry_ref: approved_grant_policy
  deletion_and_reconciliation_required: true
  backup_restore_considered: true
audit:
  record_actor_workload_recipient_outcome: true
  omit_raw_customer_payload: true
  evidence_retention_ref: approved_transfer_audit_schedule
review_triggers:
  - recipient_identity_changed
  - data_field_or_label_changed
  - new_business_purpose
  - tenant_or_assignment_model_changed
  - contract_or_retention_changed
  - new_event_or_export_destination
  - incident_or_anomalous_access
~~~

**Do not mistake YAML for enforcement.** Fields must be enforced in **queries/serializers, policy engines, recipient gateways, DLP, KMS, object ACLs, audits, and deletion processes**. **recipient_phone** marked conditional must be omitted entirely when the condition is unmet; do not send fake nulls or raw fields hidden via CSS.

### Contract changes

Adding a new field must undergo **schema review, purpose justification, labeling, approval, and consumer impact analysis**. Do not let serializers auto-expose every new entity property for "backward compatibility". Schema v4 records are not automatically shareable under a grant approved for v3.

## 19. API sharing: returning minimal DTOs and checking per object

**APIs** are a common sharing channel because responses easily attach per-request authorization. However, APIs can also become sources of **IDOR, over-fetching, mass exports, logged response bodies, and cross-tenant caching**.

### Anti-pattern: raw full entity

~~~json
{
  "shipment_ref": "SHIP-DEMO-042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Simulated Address",
  "purchase_history": ["item-demo"],
  "support_note": "no-reason-for-sharing",
  "integration_secret": "DO_NOT_SEND"
}
~~~

Even when TLS protects transit, **the recipient still gets every field** and can save them. Secrets are forbidden in payloads even in illustrative examples; the strings above are **synthetic values**.

### Purpose-specific DTO

~~~json
{
  "contract_version": "delivery-status:v2",
  "shipment_ref": "SHIP-DEMO-042",
  "status": "IN_TRANSIT",
  "status_updated_at": "2026-11-30T08:00:00Z"
}
~~~

For a **partner delivery action** needing contact, a separate API can return the **conditional contact field** or perform an internal action. Never embed a sensitive field in every status response just because one consumer sometimes needs it.

### Essential API controls

1. **Authenticate both workload and initiating actor/delegation** if present.
2. **Authorize per object/tenant/field/action/purpose**, not just API role.
3. **Query projection** of exact columns from DB; do not load full entities only to apply @JsonIgnore at the end.
4. **Server-side recipient and contract mapping**; never let callers select arbitrary URLs/keyRefs.
5. **Avoid sensitive data in URLs/query params**, due to access logs, analytics, and browser history.
6. **Rate/volume limits** against bulk extraction via many small requests.
7. **Use transport protection and endpoint identity validation**; TLS does not protect plaintext after reaching the recipient.
8. **Appropriate Cache-control** when responses hold sensitive data; check CDNs/proxies/browsers.
9. **Log metadata, not raw responses**, testing with fixtures holding fake markers.
10. **Idempotency and retries** for actions with egress side effects; do not double-send on timeout.

## 20. Event sharing: publication distributes multiple copies

An event is typically received by multiple consumers; each consumer may have **topic ACLs, retry queues, DLQs, compacted topics, analytics sinks, snapshots, and replays**. Therefore, **design event contracts at the lowest necessary level** and control actual consumers.

### Overbroad event

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-042",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Simulated Address",
  "internal_note": "Unnecessary for consumer"
}
~~~

**Flaw:** notification and analytics can read full contacts even when only needing status. Disk encryption on an event broker does not replace **consumer-level data authorization**.

### Minimal event per purpose

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-042",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T08:00:00Z",
  "correlation_ref": "order-flow-demo-042"
}
~~~

### When a consumer genuinely needs contact

Use an **approved separate event contract**, or an event containing only a **reference** so an authorized service queries current contact info. Grant raw values only to approved consumers/decrypt services when needed. Event refs can also link personal data; restrict permissions and retention.

### Replay after permissions or data change

A message created while Carrier A held the assignment, replayed after reassignment to Carrier B, **must not automatically send contact info to A**. Avoid storing plaintext in queued messages; when a worker re-executes, **reauthorize current recipient/purpose/asset version** or use event designs with clear retention semantics and vetted conditions.

### Do not assume topic ACLs suffice

Permission to read a topic does not verify **fields/records/tenants** inside each message. For multi-tenant events, design **topic isolation, consumer identity, partitioning, payload minimization, or field projection** per threat model. Producer/consumer logs must not print entire event bodies.

## 21. File exports and managed portals: explicit copy control

**File exports** usually create a new data object detached from the database: CSV, XLSX, PDF, archives, object storage, or files sent via partner portals. To share safely, know **what the file contains, whom it belongs to, how many copies exist, who holds links/keys, how long access lasts, and how it must be deleted**.

### Purpose-driven file export pipeline

~~~mermaid
flowchart TD
    A["Approved sharing request"] --> B["Current tenant/row/field permission"]
    B --> C["Trusted database projection"]
    C --> D["Validate count, classification, content"]
    D --> E["Transform: omit/mask/redact if needed"]
    E --> F["Encrypt/store managed object"]
    F --> G["DLP and recipient-scoped grant"]
    G --> H["Verified partner access/download"]
    H --> I["Audit receipt and copy accountability"]
    F --> V[("Object versions / backup")]
    H --> R[("Recipient copy")]
    I --> J["Expire access + retention/delete jobs"]
    V --> J
    R -. "Contract/ack if available" .-> J
~~~

### Key controls

| Component | Requirement |
| --- | --- |
| **Manifest** | Approved snapshot of row/field set, tenant, classification, version, and count. |
| **Output schema** | Field allowlist; do not export hidden columns, internal notes, tokens, or unneeded metadata. |
| **File format** | Inspect hidden sheets, comments, formulas, external links, and attachments if present. |
| **Storage** | Encryption, IAM, no public buckets/prefixes, object naming free of PII. |
| **Recipient grant** | Specific account/recipient, purpose, expiry, action, and quantity limits. |
| **Download** | Minimal access logs, link/session binding if supported, disallow arbitrary redirects. |
| **Versions** | Manage pre/post-edit versions, delete old versions on schedule. |
| **Cleanup** | Delete temp files, job outputs, caches, and indexes per deletion rules; backups have lifecycles. |

### Pre-signed URLs: distribution aid, not self-sufficient authorization

A **pre-signed URL** can grant temporary object access, yet anyone holding the URL may forward it during validity depending on design. Link expiry **does not prevent a recipient who already downloaded from keeping a copy**, nor replace **recipient verification, field minimization, or onward sharing policies**.

### CSV/Spreadsheets carry risks beyond PII

When exporting CSVs accepting free-text data, a value starting with special characters may be interpreted by spreadsheet software as a **formula**. Address **CSV/formula injection** and proper serialization/canonicalization for the consuming environment while ensuring escaping does not corrupt business data. Never assume "it's just text" so it is safe. Sensitive fields can also hide in **hidden columns, sheet comments, metadata, and pivot caches** of spreadsheets.

## 22. Analytics, BI, and public release

For **analytics**, individual-level source data usually does not need to move to dashboards or partners. A good plan performs **source-side aggregation** or operates within an authorized processing zone, sharing only required outputs.

### Example of properly scoped reporting

~~~sql
-- Illustrative SQL example, reading only data within approved scope.
SELECT
    province_code,
    DATE_TRUNC('month', delivered_at) AS delivery_month,
    COUNT(*) AS delivered_count
FROM authorized_deliveries
WHERE tenant_ref = :authorized_tenant
  AND delivered_at >= :period_start
  AND delivered_at < :period_end
GROUP BY
    province_code,
    DATE_TRUNC('month', delivered_at);
~~~

This query produces **counts by province/month** instead of returning raw addresses/phones. However, very small groups or combining multiple filters can leak information; apply **small-cell/small-group checks, query budgets, suppression, or coarsening** per policy. Do not default to "aggregate = anonymous" in every scenario.

### BI dashboards are still a Share channel

A dashboard can allow **drill-through, underlying data export, detail queries, PDF downloads, and external link sharing**. A role permitted to view charts **is not automatically permitted to download individual lists**. Inspect **row-level security, dataset permissions, export controls, cached query results, and guest access**.

### Public releases have dedicated requirements

Before publishing a report/document publicly:

1. Select the **approved version**, do not rely on a "final" filename.
2. Ensure Restricted/Confidential data **is genuinely removed from the release**, not just covered by graphic shapes.
3. Inspect **text/OCR, comments, hidden columns/sheets, metadata, file attachments, revision history, and thumbnails**.
4. Review **linkability, small groups, location/time data, and inferability**.
5. Use **public release approval** distinct from internal viewer permissions.
6. Record **publication version, owner, timestamp, and correction/withdrawal workflow**.

**Retracting a file published on the Internet cannot guarantee deleting every downloaded or archived copy.** Thus public releases require pre-release scrutiny proportional to risk.

## 23. Selecting transformation mechanisms before sharing

The goal is not "encrypt everything and send", but to **meet the purpose with minimal data volume and detail**.

| Mechanism | When useful | Limitations |
| --- | --- | --- |
| **Omit/filter** | Fields/rows unneeded by recipient. | Ensure no leakage via secondary channels. |
| **Projection** | API fetches only valid fields. | Queries/serializers must truly enforce, not just UI. |
| **Generalize** | Only province_code or time bucket needed. | Still identifiable if groups are small/linkable. |
| **Aggregate** | Counts/sums needed instead of individuals. | Small cells, differencing attacks, and query histories. |
| **Masking** | Recipient only needs partial verification. | Originals may remain at source; masked suffixes still carry risk. |
| **Redaction** | Publishing documents with forbidden content stripped. | Must strip actual text/OCR/metadata, not overlays. |
| **Tokenization** | Recipient needs references instead of raw IDs. | Mappings may be reversible; tokens are not anonymous. |
| **Encryption** | Secrecy needed at rest/in transit across risky media. | Key-holding recipient still reads all fields; does not replace authorization. |
| **Pseudonymization** | Reduces direct identifiability in a processing step. | Mappings/correlations and metadata remain identifiable. |
| **Server-side action** | Call/message customer without exposing phone to operator. | Service still needs purpose, decrypt scope, and audit. |

### Choosing by task

- **Only verify a contact channel exists:** return **contact_available** instead of phone.
- **Partial verification:** return **masked** value per field policy, without putting raw in default DOM.
- **Carrier executing delivery:** grant needed delivery info for assigned orders; omit purchase history.
- **Count reporting:** aggregate at source, check small-group risks.
- **Public documents:** produce a **verified redacted version**, never send originals asking recipients to mask.
- **Passing secrets to services:** use **secret managers/dedicated channels**; never put private keys in CSVs/emails and ask for DLP exceptions.

### Stop over-sharing before encrypting

If the backend builds a **full customer profile** and then encrypts the file for the recipient, anyone holding the recipient key receives the full dossier. The right sequence: **purpose/recipient → field/row projection → data transformation → recipient/channel authorization → encryption/transfer → audit/lifecycle**.

## 24. Encryption, decrypt permissions, and DLP in Share data

### 24.1. Encryption in transit

Use **modern TLS with endpoint and trust-chain verification**, covering browser → API, service → broker, service → partner, and storage endpoints. If TLS terminates at a gateway, evaluate internal hops behind the gateway too. **mTLS** strengthens service-to-service authentication yet **does not replace** record/field authorization.

### 24.2. Encryption at rest

Databases, object storage, brokers, cache persistence, backups, and exported files need encryption matching the threat model. **TDE/volume encryption does not stop authorized SQL readers**; to reduce DB operator field exposure, evaluate **application/field-level AEAD and KMS separation**.

### 24.3. Decrypt permission

A workload allowed by KMS to unwrap a DEK **is not automatically allowed to export plaintext**. Combine **actor, tenant, object, field, purpose, and recipient**. Never build a "decrypt proxy" taking arbitrary ciphertext/keyRefs from callers and returning plaintext.

### 24.4. DLP

**DLP** can block outbound email/endpoint/cloud/API egress containing protected data, yet detectors can suffer **false positives, false negatives, or unscannable formats/images/encrypted payloads**. An encrypted unscannable file must not default to safe. DLP exceptions, if truly necessary, must be **narrowly scoped, approved, time-bounded, bound to recipient/channel, never bypass hard prohibitions, and audited**.

### 24.5. Recipient-specific encryption

When data traverses intermediaries **not permitted to read it**, consider encrypting to a verified recipient key; this requires key distribution, rotation, and recovery. If a valid recipient can decrypt it, **data minimization, contracts, retention, and onward sharing controls** are still needed.

### Do not confuse key revocation with data deletion

Revoking a KMS grant blocks new operations, yet **unwrapped DEKs may linger in memory/cache** and the recipient may already hold plaintext. Key deletion for crypto-erasure is meaningful only when **key scope, copies, backups, and data still required to be kept** are assessed; never destroy a shared key rendering other valid data unrecoverable.

## 25. SQL: server-side projection, tenant scope, and assignment

To reduce over-sharing, queries should **select only needed columns from the DB**, rather than loading full entities and hiding via DTOs at the end unnecessarily.

### 25.1. Wrong example: unclear row and field permissions

~~~sql
-- DO NOT: return all data when only delivery details are needed.
SELECT *
FROM orders
WHERE order_ref = :order_ref;
~~~

### 25.2. Proper direction query for carriers

~~~sql
-- Hypothetical tables and schema; verified_carrier/tenant come from server.
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.delivery_area,
    CASE
      WHEN :contact_method_is_approved = TRUE
      THEN c.recipient_phone_ciphertext
      ELSE NULL
    END AS recipient_phone_ciphertext,
    CASE
      WHEN :contact_method_is_approved = TRUE
      THEN c.recipient_phone_key_ref
      ELSE NULL
    END AS recipient_phone_key_ref
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
LEFT JOIN delivery_contacts_encrypted AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :verified_tenant
  AND a.carrier_ref = :verified_carrier
  AND a.active = TRUE
  AND s.shipment_ref = :requested_shipment
  AND s.deleted_at IS NULL;
~~~

**Note:** CASE only illustrates omitting contact when unneeded; in practice, maintain **separate projections/queries** for use cases not needing phone, and **fetch full envelope metadata** when AES-GCM decryption is needed, including nonce, tag, wrapped DEK/version/AAD per schema. **Boolean contact_method_is_approved must be server-verified per purpose/assignment**, never client-declared. This query does not replace field authorization, recipient checks, deletion lifecycles, or key policies.

### 25.3. When exporting by approved manifest

~~~sql
-- Approved manifest must be immutable and belong to the right tenant.
SELECT
    s.shipment_ref,
    s.delivery_status,
    s.delivery_area
FROM shipments AS s
JOIN approved_share_manifest_rows AS m
  ON m.tenant_ref = s.tenant_ref
 AND m.shipment_ref = s.shipment_ref
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE m.manifest_ref = :approved_manifest_ref
  AND s.tenant_ref = :verified_tenant
  AND a.carrier_ref = :verified_carrier
  AND a.active = TRUE
  AND s.deleted_at IS NULL;
~~~

Never let client-supplied row ID lists bypass authorization, and do not trust stale manifests after assignments change. **Data contracts** must define exact fields/rows before file creation, with checkable **volume/count** limits.

### When are aggregates and row projections insufficient?

If multiple fields have strong linkability or free-text values contain unstructured sensitive data, evaluate classification/DLP and retention separately. A SELECT query with fewer columns **does not by itself prove** every selected column is valid for the recipient.

## 26. Java/Spring Boot: application sends only data within approved scope

The example below models a **Share Application Service** executing an authorized data delivery task to a recipient. It is a **design pattern**, not a complete production application. Classes **TrustedActor, ApprovedShareScope, SharingPolicy, ShareGrantRegistry, ShareProjectionRepository, RecipientGateway, ShareAudit, TransferReceipt** are abstractions requiring implementation via real identity, authorization, registries, DB, and dispatch channels.

### 26.1. Request DTO contains references, not raw data

~~~java
package com.example.datasharing;

public record ShareRequestDto(
    String assetRef,
    String purposeRef,
    String recipientRef,
    String channelRef,
    String actionRef,
    String caseRef
) {}

public record TransferReceipt(
    String transferRef,
    String outcomeCode,
    String correlationRef
) {}
~~~

**Never accept** client-supplied **approved=true**, **rawKey**, **targetUrl**, **tenant_override** and forward them. Request values are **hints to validate**, while verified actor/tenant, current recipient identity, data contract, and key mappings must come from trusted sources.

### 26.2. Service checks policy before fetching data

~~~java
package com.example.datasharing;

import org.springframework.stereotype.Service;

@Service
public class ScopedSharingService {

    private final SharingPolicy policy;
    private final ShareGrantRegistry grants;
    private final ShareProjectionRepository repository;
    private final RecipientGateway gateway;
    private final ShareAudit audit;

    public ScopedSharingService(
        SharingPolicy policy,
        ShareGrantRegistry grants,
        ShareProjectionRepository repository,
        RecipientGateway gateway,
        ShareAudit audit
    ) {
        this.policy = policy;
        this.grants = grants;
        this.repository = repository;
        this.gateway = gateway;
        this.audit = audit;
    }

    public TransferReceipt shareOnce(
        TrustedActor actor,
        String grantRef
    ) {
        // Current actor/workload, tenant/object/field, purpose,
        // recipient, contract, classification and lifecycle.
        ApprovedShareScope scope =
            policy.requireCurrentPermission(
                actor, grantRef, "SHARE_APPROVED_DELIVERY_DATA"
            );

        // Atomic claim for one-time grant; no external call yet.
        if (!grants.claimOnce(scope)) {
            throw new ShareNotAvailableException();
        }

        try {
            // Query only approved rows and columns from the source.
            ApprovedSharePayload payload =
                repository.loadCurrentProjection(scope);

            // Check content version, volume and current destination
            // again before egress; never use caller-supplied URL.
            policy.requireStillAuthorized(scope, payload);

            TransferReceipt result =
                gateway.sendToVerifiedRecipient(scope, payload);

            // Audit metadata only. No raw customer payload.
            audit.recordOutcome(scope, result.outcomeCode());
            grants.finishClaim(scope, result.outcomeCode());
            return result;
        } catch (RuntimeException failure) {
            // A transfer may have succeeded despite timeout.
            // Do not automatically replay raw data.
            grants.markReconciliationRequired(scope);
            audit.recordOutcome(scope, "RECONCILIATION_REQUIRED");
            throw failure;
        }
    }
}
~~~

**Not independently compilable:** the abstractions listed, **ShareNotAvailableException**, and **ApprovedSharePayload** are undefined. In a real system, review **transaction boundaries, concurrent updates, recipient identity, timeout semantics, idempotency, batch limits, decrypt permissions, DLP checks, event outbox, and audit reliability**.

### 26.3. Controller does not grant rights from body

~~~java
package com.example.datasharing;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ShareExecutionControllerExample {

    private final ShareApplicationFacade facade;

    public ShareExecutionControllerExample(ShareApplicationFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/share-grants/{grantRef}/execute")
    public TransferReceipt execute(@PathVariable String grantRef) {
        return facade.executeWithVerifiedCurrentActor(grantRef);
    }
}
~~~

**ShareApplicationFacade** is a hypothetical abstraction resolving identity/session/workload from trusted sources. The endpoint needs **authentication, method/object authorization, CSRF protection if using cookie sessions, rate/volume limits, and safe error responses**. Hiding a Share button on the UI **does not replace** backend PEPs.

### 26.4. Do not return payload as receipt

If the caller only needs to know the export was sent, return **transfer_ref and outcome** instead of the full file in the response. If a user has permission to download a file, use a **separate download action** with its own policy, object grant, token TTL, and no-store when appropriate. Separate **SEND_TO_PARTNER** from **DOWNLOAD_FOR_USER**.

### 26.5. Do not log customer values on error

~~~java
// Anti-pattern:
// log.error("Could not send recipient phone: {}", payload);
// throw new RuntimeException("Failed export: " + rawCsv);

// Better direction:
// audit.recordOutcome(scope, "TRANSFER_FAILED");
// log.warn("Share transfer failed, correlation_ref={}", safeRef);
~~~

Do not overlook **HTTP body logging at gateways, ORM SQL bind-parameter logging, APM, retries, and exception serialization**, as data can leak even if the service does not actively pass raw values to the logger.

## 27. SQL: single-use sharing grant and atomic claim

A one-time grant can be stored in a DB to guarantee **two workers do not use the same permission for two data dispatches**. If the system needs multiple shares, design **atomic quota/usage accounting** and total-volume policies, not just a frontend variable.

### 27.1. Illustrative schema

~~~sql
-- Near PostgreSQL syntax; adjust for actual database.
CREATE TABLE approved_share_grants (
    grant_ref VARCHAR(100) PRIMARY KEY,
    request_ref VARCHAR(100) NOT NULL,
    actor_ref VARCHAR(100) NOT NULL,
    workload_ref VARCHAR(100) NOT NULL,
    tenant_ref VARCHAR(100) NOT NULL,
    asset_ref VARCHAR(120) NOT NULL,
    asset_version BIGINT NOT NULL,
    field_contract_ref VARCHAR(100) NOT NULL,
    manifest_ref VARCHAR(100) NOT NULL,
    purpose_ref VARCHAR(100) NOT NULL,
    recipient_ref VARCHAR(100) NOT NULL,
    channel_ref VARCHAR(100) NOT NULL,
    action_ref VARCHAR(100) NOT NULL,
    policy_ref VARCHAR(100) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    max_uses INTEGER NOT NULL CHECK (max_uses > 0),
    uses INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0),
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    CHECK (uses <= max_uses),
    CHECK (status IN (
      'ACTIVE', 'CLAIMED', 'CONSUMED',
      'REVOKED', 'EXPIRED', 'SUSPENDED',
      'RECONCILE_REQUIRED'
    ))
);
~~~

**The schema stores metadata only**, no raw phones, file bytes, or keys. **field_contract_ref** and **manifest_ref** must point to **governed allowlists and row sets/versions immutable after approval**. Status/audit may need separate tables, idempotency keys, leases, and outbox; this schema is not a complete model for every system.

### 27.2. Atomic claim

~~~sql
-- Claim ONLY AFTER current policy and approval are checked.
UPDATE approved_share_grants
SET status = 'CLAIMED',
    uses = uses + 1,
    version = version + 1
WHERE grant_ref = :trusted_grant_ref
  AND actor_ref = :verified_actor_ref
  AND workload_ref = :verified_workload_ref
  AND tenant_ref = :verified_tenant_ref
  AND asset_ref = :current_asset_ref
  AND asset_version = :current_asset_version
  AND recipient_ref = :verified_recipient_ref
  AND channel_ref = :approved_channel_ref
  AND action_ref = :approved_action_ref
  AND policy_ref = :current_compatible_policy_ref
  AND status = 'ACTIVE'
  AND uses = 0
  AND max_uses = 1
  AND expires_at > :trusted_now;
~~~

**Affected rows = 1** proves the **claim succeeded**, not that the file transferred. **0 rows** must stop egress and investigate scope/expiry/race using safe reason codes. For multi-use grants, adjust the uses condition and enforce **cumulative row/byte/time** limits rather than cloning the one-time query.

### 27.3. Transactions and distributed transfers

There is no single ACID transaction spanning **DB claim → KMS operation → object storage → HTTPS partner → acknowledgment**. If a timeout occurs after the partner received the file, retrying immediately can create **two copies**. Measures:

- Stable **idempotency key** for a transfer operation if the recipient API supports it.
- **Operation ledger** distinguishing CLAIMED, TRANSFER_ATTEMPTED, ACCEPTED, FAILED, OUTCOME_UNKNOWN.
- **Reconciliation** with object/partner receipts before retrying.
- **Current reauthorization** before resending, as assignment, recipient, or retention may have changed.
- **Do not store raw payloads in retry queues** when asset version + approved manifest can regenerate the exact scope.
- **Do not reset uses to 0** when a callback is lost; a new attempt may require fresh approval.

## 28. TOCTOU, queued jobs, and replay after sharing

**Time-of-check to time-of-use (TOCTOU)** arises when data/permissions are valid at grant issuance yet change by execution time.

### Scenario

~~~text
09:00  Carrier A is assigned shipment X.
09:01  Operator builds a manifest including X and gets approval to send via portal.
09:02  Shipment X is reassigned to Carrier B.
09:03  Worker picks up the old job and prepares to send the approved manifest.
09:04  If trusting only the 09:01 approval, X's data reaches A out of scope.
~~~

### Prevention

1. **Version binding:** grant binds asset/manifest/assignment/policy versions, recipient, and channel.
2. **Revalidation:** right before egress, query current assignments/rights and data lifecycle.
3. **Immutable manifest:** approved contents/rows cannot gain extra fields/rows post-approval.
4. **Idempotent execution:** retries do not duplicate files or expand scope.
5. **Queue with references:** store job_ref, grant_ref, version, purpose; avoid raw contacts in brokers/retries/DLQs.
6. **Expired/revoked checks:** expired grants must not resurrect due to slow workers.
7. **Reconciliation:** if systems lack instant consistency, record outcomes and remediation steps when mis-transfers are detected.

### Do not assume revalidation is strictly atomic

An assignment can still change between the final check and when the partner receives it. Define **consistency boundaries**, contracts for in-flight tasks, cancellation/recall capabilities, handling timelines, and appropriate remediation. Avoid claiming "races are impossible" if the distributed system lacks an overarching lock/transaction.

### Event replay differs from delivery retry

Events replayed to rebuild indexes/analytics do not automatically carry permission to trigger **new notifications or external shares**. Distinguish **replay-for-recovery** from **business side effects**; consumers must check current purpose, idempotency, and recipient/grant before sending.

## 29. Data copy inventory and downstream ownership

After sending data, the source system does not necessarily know every copy. Even so, each **managed data sharing flow** should have a **copy registry** and follow-up accountability.

| Copy type | Owner | Governance details needed |
| --- | --- | --- |
| **Source record** | Data owner/source service. | Retention, field lifecycle, permissions, deletion. |
| **Temporary export** | Export service owner. | Asset_ref, manifest/version, object key, TTL, encryption, delete status. |
| **Object version/replica** | Storage owner. | Lifecycle rules, legal holds, restore permissions, deletion reconciliation. |
| **API gateway/cache** | Platform/API owner. | Body logging, cache headers, TTL, tenant isolation. |
| **Event/DLQ** | Broker/topic owner. | Schema, consumer ACLs, replay, TTL/compaction, deletion. |
| **Analytics derivative** | BI/data product owner. | Source lineage, aggregation, retention, update/delete capability. |
| **Partner managed copy** | Recipient/contract owner. | Purpose, receipt, retention, subrecipients, deletion acknowledgment. |
| **Partner offline copy** | Recipient per processing conditions. | May not be fully verifiable; document limits and responsibilities. |
| **Log/quarantine/test** | Security/test/platform owner. | No raw data by default; if present, separate scope, access, retention. |

### Sample copy registry

~~~json
{
  "copy_ref": "copy-demo-091",
  "source_asset_ref": "shipment-contact-demo",
  "source_version": 7,
  "sharing_flow_ref": "carrier-delivery-v3",
  "copy_type": "MANAGED_PARTNER_EXPORT",
  "recipient_ref": "carrier-A-verified",
  "approved_purpose_ref": "assigned_last_mile_delivery",
  "manifest_ref": "manifest-demo-091",
  "classification_ref": "confidential-delivery",
  "retention_ref": "temporary-export-approved-schedule",
  "deletion_status": "NOT_YET_DUE",
  "downstream_owner_ref": "carrier-integration-owner",
  "transfer_outcome_ref": "receipt-demo-091",
  "last_reconciled_at": "2026-11-30T09:00:00Z"
}
~~~

**All IDs are fake data.** Registry metadata can link to individuals/orders; apply **classification, access control, retention, and audit** to the registry itself. It is not always possible to force recipients to verify every offline copy; record **observed vs declared evidence**, rather than marking "copy deleted" merely because a request was sent.

### Accountability boundaries

When a partner is the data recipient, the source can **revoke links or API grants** yet lacks technical authority to immediately delete downloaded files. Processes need **contacts/contract terms, deletion requests, acknowledgments, evidence, and incident escalation** per case.

## 30. Retention, deletion, and backup/restore after Share

**Sharing creates copies, yet does not automatically define those copies' retention schedules.** Every asset/export needs a retention schedule tied to purpose, processing requirements, contract terms, and justified retention/deletion obligations.

### A retention schedule may involve multiple clocks

| Object | Start milestone/duration | What to govern |
| --- | --- | --- |
| **Source order** | Per business event and source retention policy. | Fields retaining valid purpose, deletion state, legal hold. |
| **Temporary export** | Creation/transfer completion time or policy milestone. | Objects, versions, previews, caches, permissions, deletion jobs. |
| **Pre-signed link / grant** | Effective time and expiry. | Blocks future access; **does not delete downloaded files**. |
| **Recipient copy** | Per processing conditions/contract and recipient purpose. | Recipient accountable, subcopies, acknowledgment when appropriate. |
| **Event/DLQ** | Per TTL/topic retention and use case. | Replay, compaction, consumer snapshots, archival. |
| **Search/analytics derivative** | Per data product and derivation reason. | Lineage and ability to delete/correct when source changes. |
| **Backup** | Per backup lifecycle and recovery obligations. | Encryption/key availability, restore access, deletion reconciliation. |
| **Sharing audit** | Per approved evidence schedule. | Authorized metadata; do not store raw payloads indefinitely. |

### Stopping sharing and deletion workflow

1. Identify **triggers**: purpose end, assignment end, contract termination, valid request, duration end, or incident containment.
2. **Stop future transfers** and revoke grants/tokens/links in controllable channels.
3. **Block pending/retry jobs** and stop dispatching payloads under stale approvals.
4. Delete **managed temporary exports**, old versions, caches, indexes/previews, and copies within source scope.
5. Enforce deletion rules against **backup/restore lifecycles**, avoiding restoring deleted copies into active service.
6. Send **downstream deletion/return requests** to recipients when needed; manage acknowledgments or contractual exceptions.
7. Record **per-target results** and retry/reconciliation; do not report completed while a target remains pending.
8. Retain **necessary audit metadata** on its own schedule; do not use raw files as evidence by default.

### Legal hold does not mean sharing permission

A hold may require **retaining data** for a specific task, yet does not grant permission to **share with another partner or expose full values on UI**. Processing rights for held data must be evaluated per case/purpose/recipient.

### Backup restore can resurrect data

~~~text
T1  Temporary export is created and shared with partner.
T2  Purpose ends: export at source is deleted, link/grant revoked.
T3  Backup created at T1 is restored.
T4  If deletion ledger is not reconciled, old file/grant can become ACTIVE again.
~~~

**Restore reconciliation** is required: compare against current retention/deletion ledgers, policy/recipient registries, and revoked grants before serving restored systems. Keep keys needed to recover data under valid obligations; never destroy a shared KEK just to delete one file; if evaluating **crypto-erasure**, verify key scope, plaintext copies, backups, and recovery permissions.

## 31. Rights, choices, and purpose changes after sharing

A sharing decision can become invalid when **users change choices**, **tasks end**, **recipient relationships terminate**, or **processing obligations change**. Do not collapse all changes into a single consent flag or contract status.

### Principles

- **Stop using for invalidated purposes** within applicable conditions, without assuming all records must be deleted immediately if independent retention purposes/obligations exist.
- **Re-evaluate future sharing** when purpose, recipient, classification, contract, or assignment changes.
- **Do not backdate approvals** to turn a prior transfer into an authorized one.
- **Do not promise retrieving all downloaded copies** if recipients saved them locally; run downstream follow-up.
- **Maintain provenance**: know what data was sent to whom, which version, and under what conditions.
- **Control corrections/data quality**: if info is wrong and recipients need updates, define contracts/flows for sending corrections rather than spamming unrelated recipients.

### Phone change scenario

A customer updates their phone number after the delivery file was sent. The source must decide:

1. Does the carrier **currently need the update** for a valid assignment?
2. Should **only the corrected field** be sent via an authorized API instead of re-exporting the entire list?
3. Should the old copy be marked **superseded** or the recipient asked to delete/restrict use?
4. Do events/brokers/caches hold the old value?
5. For data past purpose or deleted, do any copies need purging/reconciliation?

**Accuracy and data minimization apply together:** sharing wrong/stale info can cause harm, yet the correction method must not create unnecessary new copies.

### Cross-region or cross-system boundaries

If data moves across **regions, cloud accounts, or organizations**, check processing/contract conditions, recipient identity, key availability, backup replicas, and deletion feasibility. Do not conclude a flow meets specific legal requirements merely because data travels over HTTPS or a provider has a region in a particular country.

## 32. Audit: proving decisions, transfers, and accountability

Good auditing must **reconstruct what happened** without turning audits into another raw PII store.

### What a sharing event can contain

~~~json
{
  "event_ref": "share-use-demo-042",
  "occurred_at": "2026-11-30T09:00:00Z",
  "actor_ref": "operations-user-demo-09",
  "workload_ref": "carrier-transfer-service-prod",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "delivery-manifest-demo-042",
  "asset_version": 7,
  "field_contract_ref": "approved_carrier_delivery_share:v3",
  "purpose_ref": "assigned_last_mile_delivery",
  "recipient_ref": "carrier-A-verified",
  "channel_ref": "managed_partner_api",
  "policy_ref": "share-policy:v4",
  "grant_ref": "share-grant-demo-042",
  "operation": "SEND_APPROVED_MANIFEST",
  "authorization_decision": "ALLOW_SCOPED",
  "transfer_outcome": "ACCEPTED_BY_RECIPIENT_GATEWAY",
  "copy_registry_ref": "copy-demo-091",
  "correlation_ref": "share-workflow-demo-042"
}
~~~

**IDs and timestamps are synthetic data.** Metadata can link to customers/employees, so it still requires classification, access control, integrity protection, and retention.

### Separating event milestones

| Event | Proves | Does not yet prove |
| --- | --- | --- |
| **REQUESTED** | There was a need to request sharing. | Sharing was approved. |
| **APPROVED** | Scope was approved at decision time. | Actual sent content matched scope. |
| **GRANT_ACTIVATED** | Technical permission usable when conditions met. | Transfer occurred. |
| **CLAIMED** | An operation was claimed. | Recipient received it. |
| **TRANSFER_ATTEMPTED** | Gateway executed send operation. | Delivered or read. |
| **TRANSFER_ACCEPTED** | Managed endpoint accepted per its semantics. | Recipient deleted, did not forward, or used strictly for purpose. |
| **RECIPIENT_ACKNOWLEDGED** | Contractual acknowledgment exists. | All offline copies vanished. |
| **GRANT_REVOKED/EXPIRED** | New access via grant blocked per policy. | Downloaded files were retracted. |
| **COPY_DELETED_AT_MANAGED_TARGET** | One target recorded as deleted. | All backups/partner copies deleted. |

### Do not put raw payloads into audits

Do not log **phones, addresses, tokens, DEKs/KEKs, full CSVs, request/response bodies** just to prove a transfer. Use **manifest version, content reference, count/category, policy/grant/recipient IDs**; even hashes/fingerprints need protection because they can link/guess low-entropy data.

### When the audit sink fails

Behavior must follow risk policy: you may **hold high-impact sharing**, use an approved **protected buffer/outbox with idempotent reconciliation**, or return **UNKNOWN** for unverifiable cases. Never disable audits or write raw payloads to a fallback logger.

## 33. Failure modes, incident response, and practical controls

Sharing systems can fail at policy engines, KMS, DLP, identity, gateways, databases, recipients, and audits. **Fail-safe** must be designed per action and risk tier, not just "return 500 on every error".

| Failure | Appropriate response |
| --- | --- |
| **Recipient identity unverifiable** | Do not transfer; check registry/trust material. |
| **Purpose/field contract missing or wrong version** | Deny/hold; do not default to all fields. |
| **Invalid actor/tenant/object permission** | Deny before read/decrypt/transfer; response omits surplus metadata. |
| **DLP cannot scan content** | UNKNOWN/REVIEW state per policy; do not treat encrypted = safe. |
| **KMS unavailable or decrypt denied** | Do not fallback to hardcoded keys; do not skip integrity checks. |
| **API gateway timeout after upload** | Outcome unknown; reconcile before retrying to avoid double-sending. |
| **Audit sink outage** | Follow approved safe fallback; do not drop audits silently. |
| **Assignment changes mid-job** | Revalidate current scope; stop or narrow payload. |
| **File contains off-contract secret/token** | Block and follow secret/security handling; do not add exception just for urgency. |
| **External recipient downloaded wrong file** | Contain future access, verify scope/impact, incident response and downstream follow-up. |
| **Grant revoked while worker holds cache** | Block future operations, invalidate/recheck, assess residual window. |
| **Backup restore revives old grants** | Reconcile policies, revocations, and deletion ledgers before serving. |

### Unauthorized transfer investigation process

1. **Contain:** halt future transfers, invalidate manageable grants/links, isolate suspect jobs or recipient endpoints.
2. **Build factual timeline:** requests, approvals, policy/grant versions, manifests, transfer outcomes, recipients, copies/notifications.
3. **Protect minimal evidence:** do not copy full customer datasets into issue trackers or broad chats.
4. **Assess impact:** field types, record counts, identifiability, recipients, continued usability, obligations per applicable procedures.
5. **Limit downstream:** contact recipient, request suspension/deletion/return or verification per contract where appropriate.
6. **Fix root cause:** missing row/field scope, misplaced recipient trust, DLP bypass, serializer/DTO, retries, key grants, stale policy.
7. **Regression tests and monitoring:** prove the flawed path is blocked, not just clearing an alert.
8. **Incident evidence retention:** keep reasonably per schedule, without creating an indefinite raw data store.

### Retroactive approval does not erase a wrong event

If a file was sent **before approval**, creating a new approval afterward **does not change the factual nature of the past transfer**. Keep timestamps and outcomes intact; handle it as an unauthorized transfer/incident per process instead of editing the event to "Approved".

## 34. Sharing quality metrics and coverage

A controlled data sharing program should not use **number of files sent** as its primary KPI. Measure **conformance to purpose, scope, permissions, and lifecycle**, while explicitly reporting uninstrumented paths.

| Metric | Meaning | Note |
| --- | --- | --- |
| **Approved sharing flows coverage** | Flows with inventory/owner/contract/retention over total known flows. | Total "known" flows may miss shadow IT channels. |
| **Field minimization compliance** | Share of payloads containing only contract fields. | Must inspect actual serialized payloads, not just YAML. |
| **Row/tenant authorization coverage** | Share of egress with current row/tenant checks. | Insufficient if recipient/channel is wrong. |
| **Recipient verification coverage** | Share of transfers to verified recipient identities. | Domain allowlists are not necessarily enough. |
| **Managed channel adoption** | Share of external shares via approved portals/APIs. | Does not automatically prove downstream deletion. |
| **Active/expired grants** | Live temporary permissions, review deadlines, stale grants. | Expired grants do not retract offline copies. |
| **Unexpected bulk access** | High rows/fields/tenants per actor/recipient. | Monitor cumulative volume and context. |
| **DLP finding/exception trend** | Flows frequently hitting policies; fix contracts or detectors. | Distinguish false positives from true exposures. |
| **Transfer outcome reconciliation** | Share of attempts/claims with trustworthy outcomes. | HTTP 200 is only one kind of outcome. |
| **Copy owner/retention coverage** | Share of managed copies with owner/schedule/status. | Do not claim deletion of external offline copies. |
| **Deletion propagation lag** | Delay from source deletion trigger to managed targets. | Depends on target type and applicable obligations. |
| **Audit metadata leakage** | Do raw values appear in logs/tickets/quarantine? | Test with synthetic markers; do not log extra real data. |

### Illustrative formulas

~~~text
field_contract_compliance =
    transfers_verified_with_approved_field_set
    / transfers_examined_under_defined_scope

recipient_verification_rate =
    external_transfers_with_verified_recipient_at_egress
    / examined_external_transfers

managed_copy_retention_coverage =
    managed_copies_with_owner_schedule_and_reconciliation
    / discovered_managed_copies
~~~

When the denominator is 0, report **NO_DATA/NOT_APPLICABLE**, never 100%. Document **time windows, sources, allowed scope, sample/test coverage, and unobserved channels**; if shadow exports or unmeasurable partner copies are known to exist, mark **PARTIAL/UNKNOWN**.

### Review triggers

Review whenever there is a **new partner, new field, changed classification, new analytics dataset, external guest, new region/cloud, schema update, changed purpose, incident, repeated DLP exceptions, retention policy change, or backup architecture change**. Do not review only after a breach.

## 35. Lifecycle-aware Share data test matrix

Tests must cover both **decisions** and **egress side effects**. An API returning HTTP 403 after already sending an export to a partner **fails the control**. For DENY cases, observe **no gateway calls, raw payloads, new jobs/events, or unauthorized cache entries** within system scope.

| Group | Fixture/scenario | Passing outcome |
| --- | --- | --- |
| **Default deny** | Missing recipient/contract/permission. | No transfer; safe reason code. |
| **Valid approved share** | Correct actor/workload/tenant/field/recipient/purpose. | Only approved data over the right channel. |
| **Wrong actor** | Employee A's grant used by B. | Cannot use grant to share. |
| **Wrong workload** | Off-contract service tries to use grant. | Deny before egress. |
| **Cross-tenant** | Tenant A tries to fetch tenant B's row. | Query/PEP denies without leaking data or existence. |
| **No object relation** | Carrier has role but is not assigned shipment. | Do not share that shipment's contact. |
| **Purpose mismatch** | Analytics job requests raw phone for province stats. | Deny, suggest aggregate/projection. |
| **Unnecessary field** | Serializer adds purchase_history. | Contract test fails, field absent at recipient. |
| **Unknown/new field** | Schema adds support_note. | Default deny for outbound schema until reviewed. |
| **Unlabeled asset** | File lacks trusted classification. | Hold/review, do not default to Public. |
| **High-impact aggregate** | Report grouped into very small cells. | Small-group/linkability checks per policy. |
| **Wrong recipient** | Grant for Carrier A sent to Carrier B. | Deny. |
| **Recipient changed identity** | Old account/certificate no longer valid. | Re-verify; do not send under stale identity. |
| **Wrong channel** | API grant used to send email/USB. | Do not transfer permission to another channel. |
| **Expired grant** | Used past expiry. | Egress blocked, not auto-renewed. |
| **Revoked grant** | Revoked prior to transfer. | Worker does not release data. |
| **Wrong content version** | Manifest v3 approved, file edited to v4. | Revalidate/reapprove before egress. |
| **Concurrent single-use** | Two workers claim same grant. | Only one claim succeeds. |
| **Duplicate retry** | Timeout and retry same operation. | Idempotency/reconciliation, no unplanned copies. |
| **Outcome unknown** | Partner receives file without returning ack. | UNKNOWN state; neither false FAILED nor blind resend. |
| **Assignment TOCTOU** | Shipment switches carrier between approval/use. | Check current assignment; do not send lost rows. |
| **Queue replay** | Old event/job runs after purpose ends. | Do not send raw under stale grant. |
| **Bulk enumeration** | Caller sends many small requests. | Enforce cumulative volume/anomaly rules. |
| **DLP detects sensitive content** | Export contains off-contract contact. | Block/hold or narrow exception management. |
| **DLP unscannable file** | Encrypted/unknown file format. | Do not default SAFE; handle per policy. |
| **Tampered masked output** | Browser shows masked yet API sends raw full value. | Test fails; backend projection must be minimal. |
| **Wrong decrypt permission** | Analytics service lacks KMS key. | Cannot bypass using fallback key. |
| **KMS outage** | Key service times out. | Fail-safe/degrade; do not drop AEAD validation or IAM. |
| **TLS identity mismatch** | Partner endpoint has invalid certificate. | Reject; do not disable hostname verification. |
| **Public link accidentally enabled** | Object has anonymous access. | Hard deny and detect ACL drift. |
| **Partner forwarding** | Recipient tries onward sharing off-contract. | Block on managed channels where possible; follow-up/report limits outside control. |
| **Log/trace exposure** | Synthetic marker in raw payload. | Absent from logs/traces/exceptions/tickets beyond approved test needs. |
| **Temporary export expiry** | File/link expires. | New grant blocked; managed file follows separate deletion schedule. |
| **Recipient already downloaded** | Link revoked after download. | Do not claim local file deleted; separate downstream status. |
| **Legal hold** | Record held for case. | Hold does not auto-create share permission. |
| **Source deleted** | Field validly deleted. | Do not generate new exports from stale caches/backups. |
| **Backup restore** | Restored snapshot has old grants and files. | Reconcile current access/deletion ledgers before serving. |
| **Audit sink failure** | Cannot write outcome. | Safe handling per risk tier; do not log raw payload to compensate. |
| **Public redaction** | PDF/worksheet still holds hidden text/metadata. | Do not release; verify both structure and preview. |
| **Test environment** | Staging tries to use prod keys or data. | Deny via env separation, use synthetic fixtures. |

### Which test levels?

**Unit** for field mapping, classification/purpose policies, grant expiry; **integration** for SQL projections, recipient identity, KMS/DLP, caches/logs; **system** for partner transfers, retries/TOCTOU, audits, copy lifecycles, and restores. Tests **use synthetic data**; never copy raw customer files into CI logs or review artifacts.

### Defining quality by boundary outcomes

If a test only checks **policy ALLOW**, it has not proven the outgoing DTO is right. If it only checks **KMS Decrypt succeeded**, it has not proven the actor/recipient is authorized. Inspect **serialized payloads, actual recipient endpoints, responses/receipts, caches, audits, and related copies** within observable scope.

## 36. Gherkin: data sharing acceptance criteria

~~~gherkin
Feature: Purpose-bound and lifecycle-aware data sharing

  Scenario: A customer sees only an authorized order status
    Given the customer is authenticated and owns an order
    And the order stores confidential contact fields
    When the customer requests only delivery status
    Then the API returns order status fields only
    And no raw contact or purchase history is included

  Scenario: A carrier receives data only for assigned shipments
    Given carrier A has an active assignment to shipment X
    And carrier A is not assigned shipment Y
    And the delivery purpose and recipient contract are valid
    When the carrier service requests approved delivery fields
    Then only shipment X and its necessary fields are returned
    And the service does not expose shipment Y

  Scenario: Sharing requires a verified recipient and channel
    Given an approved transfer grant specifies carrier A through the portal
    When an actor changes the destination to another email or carrier
    Then the original grant cannot authorize the changed destination
    And no protected payload is sent using that grant

  Scenario: Consent or approval claims from the caller are insufficient
    Given a request contains approved and tenant fields supplied by a client
    But the trusted registry has no current permission for that scope
    When the share enforcement point evaluates the request
    Then it denies sharing
    And no protected data is read or transferred for the denied action

  Scenario: An approved manifest cannot silently expand
    Given a manifest version allows three fields and current assigned rows
    And a later file adds purchase history and extra records
    When a worker uses the original transfer grant
    Then the content and manifest versions are revalidated
    And extra rows and fields are not transferred

  Scenario: A single-use grant is not replayed
    Given a one-time share grant is active
    When two workers try to consume the grant concurrently
    Then only one claim is accepted
    And a retry does not create an unapproved duplicate transfer

  Scenario: Data minimization removes the need for bulk export
    Given analytics needs a monthly count by province
    When the report service evaluates the sharing purpose
    Then it produces approved aggregates without raw addresses
    And it checks small-group disclosure risk as required by policy

  Scenario: Queue replay cannot use an expired business permission
    Given a contact share job was queued for carrier A
    And the shipment is later reassigned to carrier B
    When the queued job executes
    Then current assignment and recipient are checked
    And the contact is not sent to the former carrier

  Scenario: KMS access is not a business sharing grant
    Given a backend workload can unwrap a protected data key
    But the requesting actor lacks record and purpose authorization
    When the actor requests an export
    Then the application denies before transferring plaintext
    And KMS permission is not treated as a recipient approval

  Scenario: Revoking a managed link does not erase past downloads
    Given a recipient has downloaded a managed file
    When the link expires or its grant is revoked
    Then new managed access is denied
    And external copy follow-up is tracked separately
    And the system does not claim all downloaded copies disappeared

  Scenario: Restore respects current retention and sharing policy
    Given a shared export was deleted under its retention rule
    And an old backup still contains the export and an active old grant
    When the backup is restored
    Then current deletion and grant revocation decisions are reconciled
    And the export is not silently made available again

  Scenario: A public release is actually redacted
    Given a document contains confidential source content
    When an approved public version is generated
    Then prohibited content is absent from text and hidden structures
    And metadata and embedded content are checked before publication
~~~

The scenarios above are **sample acceptance criteria**, not results executed in a real project. For sources outside direct control like recipient offline downloads, tests must note observation limits rather than claiming deletion succeeded.

## 37. End-to-end scenario: multi-tenant shipping data sharing

### 37.1. Context

An e-commerce platform has these components:

- **Order Service:** manages orders, statuses, and customer references.
- **Delivery Contact Vault:** stores classified and encrypted phones/addresses by design.
- **Carrier Assignment Service:** carrier ↔ shipment ↔ tenant relationships and validity.
- **Partner Portal/API:** data intake endpoint for partners.
- **Analytics:** reports order counts by locality and period.
- **Support:** handles cases per assigned agent.
- **DLP, KMS, Audit, Object Storage, Redis, Broker, Backup:** protection mechanisms and lifecycle copies.

Data fields:

~~~text
tenant_ref, order_ref, shipment_ref, delivery_status,
recipient_name, recipient_phone, delivery_address,
province_code, purchase_history, support_note,
payment_reference, integration_secret, updated_at
~~~

Components currently share a **FullOrder** entity. When a carrier needs data, one endpoint returns the entire entity over HTTPS. The analytics dashboard consumes the same payload to "reuse the API". A nightly worker generates a CSV of all orders for partners and keeps it 90 days, even though delivery teams only need tomorrow's order list. DLP checks email only, skipping worker APIs.

### 37.2. Gap analysis

| Gap | Risk | Remediation |
| --- | --- | --- |
| **FullOrder for all consumers** | Over-sharing, more plaintext in memory/logs. | Purpose-driven DTO/SQL projections. |
| **No active assignment check** | Carriers read contacts for out-of-scope orders. | Current ReBAC/tenant/row authorization. |
| **Analytics receives raw contact** | Unneeded data transferred to BI store. | Aggregates/province_code from approved source. |
| **Worker generates full CSV** | Large volume, long-lived copies, forwardable links. | Managed exports only when needed, field/row allowlists and expiry. |
| **Unjustified 90 days** | Over-retention of temporary exports. | Retention tied to purpose/asset, owner-approved. |
| **DLP only on email** | API/portal/cloud paths unchecked. | Egress PEP and channel coverage map. |
| **Using HTTPS as sufficient safety** | Recipient already receives and may store all data. | Purpose/contract/minimization/recipient access. |
| **No copy registry** | Hard to know who received what, where files/versions sit. | Transfer receipts, object lineage, downstream owners. |
| **Unmanaged queues/retries** | Stale grants can dispatch after carrier changes. | Idempotency + current policy at execution. |

### 37.3. Target design

**Customer Status API**

~~~json
{
  "order_ref": "ORD-DEMO-042",
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T08:00:00Z"
}
~~~

**Carrier Contact Workflow** uses contacts only when assignment and purpose are active; can return minimal data via a recipient-scoped API or **call the recipient via service** without exposing full phone numbers to staff unnecessarily.

**Analytics Workflow** processes only approved aggregates by province/time, with small-group checks and zero contact decryption permissions.

**Partner Export Workflow** creates an immutable manifest of needed orders/fields, checks classification and volume, issues a recipient-scoped grant, uses managed portal or API, records receipts, and manages copy lifecycles.

### 37.4. An end-to-end flow

~~~mermaid
sequenceDiagram
    actor U as Authorized operator
    participant P as Policy/assignment registry
    participant G as Sharing grant registry
    participant S as Minimal export service
    participant D as DLP/recipient gateway
    participant C as Verified carrier
    participant A as Safe audit/copy ledger
    U->>P: Request approved shipment share
    P->>P: Verify tenant, purpose, assignment and fields
    P-->>G: Scoped decision and immutable manifest
    G-->>U: Short-lived operation grant reference
    U->>S: Execute share with verified identity
    S->>G: Atomic claim of the grant
    G-->>S: Claim accepted
    S->>P: Revalidate current rows, purpose and recipient
    P-->>S: Current authorized scope
    S->>S: Build minimum fields; never full entity
    S->>D: Approved recipient/channel transfer
    D->>D: DLP and contract checks
    D->>C: Only approved fields and rows over secure channel
    C-->>D: Managed receipt
    D-->>S: Transfer outcome
    S->>A: Record metadata, recipient and copy lifecycle
    S->>G: Finalize grant and outcome
~~~

**Logical model:** checking current state and transferring data do not form a global transaction. Idempotency/reconciliation are needed; audits record metadata only. Vendor DLP may not know individual rows, so the **export service must enforce row/field policies** before sending.

### 37.5. Variants to handle

| Variant | Outcome |
| --- | --- |
| Carrier switches from A to B right before dispatch. | Revalidate; do not send old rows to A. |
| Partner requests adding purchase_history. | New purpose/contract review; do not auto-open field. |
| DLP detects contact in valid-purpose payload. | Check managed flow/scope; do not disable DLP channel-wide. |
| KMS key revoked. | Do not bypass with hardcoded keys; safe fallback. |
| Recipient downloaded file before link revocation. | Stop new access, track downstream obligations. |
| Temp file deleted yet object version remains. | Deletion job must handle versions per schedule. |
| Backup restores old files and old grants. | Reconcile deletions/policies before opening access. |
| Support agent wants to view all addresses. | Needs scoped case/purpose and separate reveal/export rights; support role alone is insufficient. |

### 37.6. Key learning point

Good architecture does not solve sharing by **"letting every system read FullOrder over TLS"**. It builds **purpose-driven data products and contracts**, restricts rows/fields at the source, maintains current truth on recipients/assignments at egress time, and governs copies after leaving the source.

## 38. Practice exercise: Share data for a multi-tenant booking platform

### 38.1. Problem statement

A booking system stores:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_status, appointment_time, location_code,
contact_email, contact_phone, free_text_note,
payment_reference, assigned_support_case_ref,
created_at, completed_at, asset_version
~~~

The system includes:

- **Booking API:** returns booking info to authenticated customers.
- **Notification Service:** sends appointment reminders by email or SMS per approved channels and processing conditions.
- **Support System:** agents handling assigned cases.
- **Analytics:** reports by location_code/week.
- **Venue Partner:** facility may need the next day's appointment list.
- **Object Export:** creates temporary CSVs, with file versioning/backups.
- **DLP, KMS, API Gateway, Redis, Message Broker, Audit:** related infrastructure layers.

**New requirement:** venue B wants tomorrow's schedule before each shift. Engineering proposes:

~~~text
1. Return FullAppointment via API to all services for easy reuse.
2. Use role PARTNER_READ to read all appointments in the same tenant.
3. Export CSV containing email, phone, free_text_note, and payment_reference.
4. Email CSV to the entire venue domain, with non-expiring links.
5. Give DLP a domain-wide allowlist to avoid daily blocks.
6. Use bucket encryption to claim export files are secure.
7. Put jobs in queue with full plaintext for fast retries.
8. Skip separate logging since gateway records HTTP 200.
9. Revoke links at shift end and assume all copies are deleted.
10. On backup restore, re-enable old grants for workers to continue.
~~~

### 38.2. Learner tasks

1. Identify **data and flows** to map, including database, cache, logs, queues/DLQs, file versions, partners, and backups.
2. Build a **purpose-to-field matrix** for Booking, Notification Email, Notification SMS, Support, Analytics, and Venue Partner.
3. List **at least ten** risks in the proposal, distinguishing **over-sharing, object authorization, DLP bypass, retention, copy lifecycle, and incident evidence**.
4. Define a **data contract** for the venue containing only authorized fields and appointments within the valid time window.
5. Propose **API/SQL projections** so full contact/payment data is not loaded for unneeded use cases.
6. Design a **recipient registry** for the venue with verified identity, allowed channels, purpose, owner, retention, and onward sharing.
7. Explain why role **PARTNER_READ** cannot replace per-appointment relation/assignment checks.
8. Design a **one-time or short-lived grant** bound to actor/workload, tenant, asset/version, field/row manifest, recipient, action, channel, TTL, and usage.
9. Draw a **PDP/PEP data flow**, marking checks before decrypt, before export, and at the gateway.
10. Propose two alternatives **without exporting raw CSVs**: appointment-scoped partner API or portal viewing only required status.
11. Select **masking/aggregation/tokenization** for at least three use cases not needing full plaintext.
12. Describe **KMS encrypt/decrypt permissions** by workload and risks of granting full decrypt to BI.
13. Define **DLP policies** and handling of a real false positive without a domain-wide allowlist.
14. Design **retry/idempotency** when the portal receives a file without returning acknowledgment.
15. Plan for when an **appointment switches venues** between approval and transfer.
16. Design a **copy registry** for exports, versions, queues, partner downloads, audits, and deletion jobs.
17. Distinguish **link expiry, revocation, managed file deletion, and recipient deletion acknowledgment**.
18. Propose **restore reconciliation** to avoid resurrecting deleted data or expired permissions.
19. Write **at least twelve test cases**: wrong tenant, wrong venue, unknown field, recipient change, replay, audit leak, DLP/KMS unavailable, backup restore, and unscannable content.
20. Design a dashboard measuring **field contract compliance, current assignment checks, recipient verification, active grants, transfer reconciliation, copy retention coverage, and unobserved paths**.
21. Propose a **schema change process** when a new sensitive field appears in AppointmentEntity.
22. Explain why **source consent/purpose and recipients** must be evaluated by context rather than assuming one checkbox grants unlimited sharing.

### 38.3. Mapping hints

| Use case | Minimal data | Raw contact needed? |
| --- | --- | --- |
| **Booking Status** | appointment_ref, time, status of authorized appointment. | **No**. |
| **Email Reminder** | appointment_ref, time, and email for chosen channel. | **Conditional** in service; UI need not see full. |
| **SMS Reminder** | appointment_ref, time, and phone when SMS used. | **Conditional** in service; no email needed. |
| **Support Case** | case_ref, status, masked contact, or case-relevant fields. | May need **scoped reveal**, never bulk. |
| **Analytics** | location_code, week, count. | **No**, use aggregates and small-group checks. |
| **Venue Schedule** | appointment_ref/time/service and operationally necessary info per contract. | **Only with specific justification**, not both email/phone by default. |
| **Payment Adapter** | Approved payment_reference/data contract. | No free_text_note/contact outside payment purpose. |

### 38.4. Expected deliverables

Learners should submit a **YAML policy/data contract**, a **flow diagram**, **SQL/DTO projections**, **request/receipt JSON**, a **grant state machine**, a **test matrix**, a **retention schedule for managed copies**, and an **incident runbook if a file is sent to the wrong recipient**.

**A passing solution** does not just show the file is encrypted or over HTTPS: it specifies **which fields are dropped at source, who is authorized per record, how many times a grant can be used, where copies reside, and when use/retention terminates**.

## 39. Common anti-patterns in Share data

| Anti-pattern | Risk | Improvement |
| --- | --- | --- |
| "Having SELECT means allowed to export." | Confuses read permission with egress permission. | Separate view/export/share actions and policies. |
| "Having PARTNER_READ reads every order in tenant." | Cross-tenant, BOLA, and out-of-assignment data. | ReBAC/row/tenant/field checks. |
| Using **SELECT \*** then hiding fields after serialization. | Surplus data enters memory, caches, logs. | Query/DTO projections at source. |
| Sending full customer entity to event bus. | Many consumers/DLQs get unneeded PII. | Purpose-specific minimal event contracts. |
| Giving all partners the same export. | Loses recipient/assignment scope. | Per-recipient projections and data contracts. |
| Domain allowlist treated as recipient identity. | Uncontrolled email forwarding/accounts. | Verified recipients and channels. |
| Letting callers pass arbitrary URLs. | Can exfiltrate to unapproved endpoints. | Registry, endpoint validation, and network policy. |
| Approvals with no expiry. | Permanent access/bulk exports. | JIT/bounded grants and review triggers. |
| Old approval covers all new versions. | New fields/records shared out of scope. | Version binding, immutable manifests, revalidation. |
| Only hiding Share button on frontend. | APIs/workers remain callable. | Backend PEPs and security tests. |
| Trusting client-sent **approved=true**. | Spoofed approvals, bypassed permissions. | Trusted approval registry. |
| Using **KMS decrypt permission** as business permission. | Workload with key sends arbitrary data. | Independent actor/tenant/object/field/purpose policies. |
| Treating TDE as preventing data export. | Authorized DB readers still get plaintext. | Least privilege and egress controls. |
| Treating TLS as controlling recipient data usage. | Recipient still stores/shares excessively. | Data contracts, purpose, and retention. |
| Downgrading "Encrypted export" to Public. | Key-holding recipient reads content. | Keep classification by impact and decryptability. |
| Directly hashing phones and treating as unidentifiable. | Guessable/recoverable via dictionaries/links. | Threat assessment, keyed indexes if needed, data reduction. |
| DLP runs on email only; API workers exempt. | Unmonitored shadow egress. | Per-channel PEP inventory. |
| Disabling DLP rules on false positives. | False negatives and real leaks. | Tuning with regressions, narrow suppressions. |
| Unscannable files treated as safe. | Hidden/encrypted/unknown content slips through. | UNKNOWN/hold and trusted scanning. |
| CSV includes every field "for partner backup". | Over-sharing and over-retention. | Purpose-to-field mapping. |
| Deleting links without deleting object versions. | Files remain in managed storage. | Deletion rules for objects, versions, indexes, backups. |
| Link revocation treated as deleting offline copies. | Misstates incident impact. | Downstream ownership/evidence per contract. |
| Sending files without recording recipient/manifest. | Unknown what data left source. | Copy registry, receipts, and audits. |
| Audit logs raw phones or full CSVs. | Creates a second PII store. | Metadata-only audits, separate retention. |
| Quarantine/case tickets hold sensitive files forever. | Leaked via weaker-controlled systems. | Permissioned reference links and deletion schedules. |
| Queues hold raw contacts for retries. | Replayed after purpose/recipient changes. | Queue references, runtime reauthorization. |
| Retrying immediately on network timeout. | Duplicate transfers, multiple copies. | Idempotency and outcome reconciliation. |
| Not checking manifest after approval. | Extra fields/rows leak out. | Immutable manifests/versions + PEP checks. |
| API role only, lacking per-object authorization. | IDOR/BOLA. | Trusted tenant/assignment policies. |
| BI dashboards allow exporting underlying data. | Aggregate viewers download raw records. | Separate export permissions/small-group controls. |
| Covering PDFs only with black rectangles. | Text/OCR/metadata may persist. | Real redaction and verifying hidden content. |
| Deleting shared KEK to erase one user. | Breaks decryption of other valid data. | Key hierarchy and deletion scope review. |
| Restoring backups without reconciling grants. | Stale access/files/data resurrect. | Current policy/deletion ledger checks. |
| Legal hold treated as sharing permission. | Retained data used out of purpose. | Hold differs from authorization. |
| Backups/tests use plaintext prod for convenience. | Real data spreads to staging. | Synthetic fixtures, separate test keys. |
| Ignoring regions or subsequent recipients. | Unclear contracts/accountability/lifecycles. | Recipient registry, onward transfer reviews. |
| Measuring "files sent" as security KPI. | Misses unauthorized scope and copies. | Contract compliance, recipient verification, retention. |
| Claiming breaches impossible because "100% TLS". | Confuses transport security with purpose/recipient security. | Defense-in-depth, data minimization, and tests. |

## 40. Lifecycle-aware Share data implementation checklist

### A. Purpose, classification, and necessity

1. **Is the purpose established?** Does the recipient need this exact data for the current task?
2. **Are asset/data owners clear?** Do inventory and data maps cover sources/destinations?
3. **Are labels verified?** Unknown/unlabeled does not default to Public?
4. **Is combined impact evaluated?** Volume, linkability, small groups, and free text?
5. **Can fields/rows be omitted?** Not kept "for future convenience".
6. **Can derived/masked/aggregated/tokenized values replace raw?**
7. **Can the action execute at the source?** Without sending plaintext to callers?
8. **Are purpose/processing conditions still active?** Not relying on expired approvals?

### B. Identity, recipients, and permissions

9. **Are requesters/workloads reliably authenticated?** Not trusting self-declared claims?
10. **Are tenants and individual objects authorized?** Not relying solely on roles or IDs?
11. **Is the field set approved?** Not auto-inheriting new entity fields?
12. **Is recipient identity verified?** Not just email/domain suffixes?
13. **Are actions distinguished?** Read/masked/decrypt/export/share/onward/public release?
14. **Does the channel fit the contract?** Portal/API/email/USB are not interchangeable?
15. **Are partner onward sharing and retention duties clear?**
16. **Is reviewer/SoD needed?** For high-impact cases, requesters do not self-approve?
17. **Are there active hard prohibitions/incidents?** Exceptions never override prohibitions?

### C. Enforcement and protection

18. **Are PDP/PEP placed at the right boundaries?** Checked before query/decrypt/egress?
19. **Do SQL/DTOs select only needed fields/rows?** No SELECT * followed by UI masking?
20. **Do manifests and schemas have immutable versions?** Content changes trigger re-evaluation?
21. **Do grants carry TTL, usage/volume caps, and actor/recipient/purpose bindings?**
22. **Are atomic claims and idempotency verified?** No double transfers?
23. **Are assignments/policies revalidated right before egress?** TOCTOU/replay handled?
24. **Are TLS and endpoint identity verification enabled properly?** Never skipped?
25. **Are at-rest encryption and decrypt permissions properly scoped?**
26. **Does DLP govern the right channels and content types?** Unscannable channels recorded as coverage gaps?
27. **Are file exports/object ACLs protected?** No public links; object versions governed?
28. **Are CSVs/PDFs/spreadsheets stripped of hidden data/metadata and formula risks?**
29. **Do logs/APM/caches/queues avoid raw payloads?** Tested with synthetic markers?
30. **Are safe fallbacks defined when KMS/policy/DLP/recipient/audit fail?** No fail-open?

### D. Lifecycle and evidence

31. **Does the copy registry track source, recipient, version, owner, and copy type?**
32. **Are separate retentions defined for exports, events, audits, backups, and recipient copies?**
33. **Is grant expiry distinguished from file deletion?**
34. **Does revocation stop future transfers/retries?** Without promising offline copy retrieval?
35. **Are downstream requests/acks and verification limits defined?**
36. **Do restores reconcile current deletions/purposes/permissions?**
37. **Is data quality/correction propagation controlled?** Avoiding full new exports when only one field changes?
38. **Do audits distinguish Requested, Approved, Claimed, Accepted, and Deleted?**
39. **Do incidents/runbooks handle wrong-recipient transfers and minimal evidence?**
40. **Do KPIs include denominators/coverage and UNKNOWN states?** Not reporting 100% under partial observation?
41. **Do tests cover deny side effects, replay, cross-tenant, wrong fields, and backup restore?**
42. **Do partner/schema/region/purpose changes trigger reviews?** No silent contract expansion?

## 41. Summary

In the **Data lifecycle**, **Share data** is not merely transferring a file or returning JSON; it is **a decision granting access and potentially spawning additional data copies**. Every share should begin with **purpose and necessity**, followed by **classification, field/row/tenant scope, recipient identity, action, and channel**, and only then **authorization, masking/redaction, encryption, DLP, transfer, and audit**.

The most effective principle is usually **not transferring unnecessary data**. A dashboard needing province counts should not receive raw addresses; a status API should not load full customer entities; a contact service can execute an approved action without returning the phone number to the requester. When data must be shared, use **owned data contracts, backend-enforced policies, scoped/expiring grants, version binding, revalidation, and volume limits**, rather than relying on source read rights or one blanket approval flag.

Sharing creates **post-egress accountability**: partner copies, events, file exports, caches, logs, analytics derivatives, object versions, and backups each have their own **retention schedules, permissions, deletion paths, and evidence levels**. **Revoking tokens/links does not delete downloaded copies**, encryption does not replace purpose limitation, and an Approved transfer does not mean Delivered or Deleted.

Therefore, in module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, a Share data design succeeds when it proves **the minimal right data reached the right recipient via a valid channel, other requests were blocked, actions were honestly recorded, and copies have governed lifecycles** — even through permission changes, retries, incidents, retention expiration, or backup restores.
