# SaaS Data Map: Mapping Data Across Cloud and SaaS Services

## 1. What Is a SaaS Data Map?

A **SaaS data map** is a structured map describing **what data is collected, processed, stored, transformed, and shared across Software-as-a-Service (SaaS) services**; the map links **sources, data assets, data categories, related individuals/data subjects, purposes, processor roles, inbound/outbound flows, regions, access permissions, copies, retention schedules, and deletion paths**. It is not merely a list of paid SaaS accounts.

In the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the SaaS data map is the tool that connects **inventory, classification and sensitivity labeling, purpose definition and usage limits, masking, minimization, retention, deletion, log protection, copies, and test data** into a cross-vendor view. An enterprise may control data inside its own application, yet once synchronized across a CRM, helpdesk, marketing automation, analytics, AI assistant, cloud drive, or partner webhook, **where the data exists, who can access it, and deletion responsibilities** often change substantially.

**Example:** an e-commerce platform stores orders in PostgreSQL; synchronizes contact information to a CRM SaaS, creates tickets in a helpdesk, sends emails via a marketing platform, forwards events to analytics, and exports CSVs to a cloud drive. If the data map only records **"PostgreSQL contains customer data"**, the team does not know **which fields the CRM holds, who has export permissions, where webhooks go, which vendors store attachments, or how to delete copies from SaaS**.

> **Principle:** Every data path should answer **what data, whose it is, for what purpose, under what conditions, from where to where, who receives it, in which region, via what mechanism, how long it is kept, what copies exist, and how it is deleted/verified**. If any dimension is not yet known, record **UNKNOWN and the owner responsible for verifying it**, rather than assuming from a "secure SaaS" label.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **SaaS inventory, data map, data flow diagram, ROPA/processing record, data lineage, and access map**.
2. Survey **sanctioned SaaS, shadow SaaS, marketplace apps, connectors, OAuth grants, API keys, webhooks, exports, and sub-processors**.
3. Design a model of **app -> tenant/account -> data asset -> data category/field -> purpose -> processing activity -> flow -> recipient -> copy -> lifecycle**.
4. Build a **purpose-to-field and sharing-minimization matrix** to detect over-collection/over-sharing.
5. Identify **parties determining purposes, processors, onward recipients**, storage/transit locations, and observability limits.
6. Track **SSO/SCIM, roles/groups, OAuth scopes, external sharing, service accounts, key access, DLP, CASB/SSPM** by permissions and boundaries.
7. Design **retention, deletion propagation, backups, exports, ticket attachments, logs, and AI training/inference copies** across SaaS.
8. Create a **YAML/JSON data map template, SQL examples, Java/ETL, Mermaid, and Gherkin tests**, along with runbooks and KPIs.
9. Govern **changes, evidence freshness, unknown flows, and incident response** without assuming a static map stays accurate forever.

## 2. Why Is a SaaS Data Map Harder Than an Internal System Diagram?

With an in-house system, engineering teams typically have access to source code, database schemas, and logs. With SaaS, data is processed through **UIs, automation rules, extensions, internal vendor services, and sub-processors**; many layers expose no source code or granular telemetry to customers. The same record may traverse an **organization account, trial workspace, integration account, vendor backup, externally shared drive, and employee devices**.

| Question | When Self-Managing an App | When Using SaaS |
| --- | --- | --- |
| Who designs the schema? | Migrations/source are visible. | Vendor schema and custom fields; plans/versions change. |
| Who controls the database? | Operations/internal cloud team. | Vendor; customers may only see UI/API/exports. |
| Who accesses the data? | Internal IAM/DB/API roles. | SaaS roles, vendor admins, subcontractors, OAuth integrations. |
| Data flows? | APIs/events/DB logs are observable. | Native connectors, webhooks, email sync, browser extensions. |
| Storage location? | Configured account/region. | Regions, backups, sub-processors, and support access may differ. |
| Deletion? | Build internal pipelines. | API soft delete, recycle bin, vendor retention, backups, and contract. |
| Evidence? | Queries, audits, and object versions. | Vendor documentation/contract, account settings, audit exports, attestations. |

### Do Not Treat a SaaS List as a Data Map

A row saying **"CRM A – owner: Sales – 100 users"** is only an **app inventory**. A data map must also capture **contacts.name/phone, origin from checkout, sales follow-up purpose, synced subjects, roles allowed to read/export, marketing-sending workflows, region, retention, and deletion path**.

### Do Not Confuse a Risk Inventory with Data Flows

"App has SOC 2" or "SaaS uses encryption" is **control/evidence** information; it does not describe **what data leaves the system, whether it is necessary, who receives it, or how long it is kept**. Vendor certifications are helpful, but they do not replace asset/field-level mapping.

## 3. Distinguishing Governance Artifacts

| Artifact | Question Answered | Contribution to the SaaS Data Map |
| --- | --- | --- |
| **SaaS application inventory** | Which apps/workspaces are used, owners, and contracts? | List of nodes, account/tenant refs. |
| **Data inventory/catalog** | What assets, fields, and labels exist? | Data assets and data category registry. |
| **Data flow diagram (DFD)** | Where does data travel across which boundaries? | Flows, transforms, recipients, interfaces. |
| **Processing record/ROPA** | Purposes, processors, data categories, subjects, retention? | Processing activities and governance decisions. |
| **Data lineage** | Which source does a dataset/field derive from, via what steps? | Provenance, deletion, quality impact. |
| **Identity/access map** | Which actors/workloads can read/export/admin? | Access principals, OAuth scopes, and risks. |
| **Copy/retention map** | Where else does data exist and when does it expire? | Exports, recycle bins, backups, downstream copies. |
| **Vendor/subprocessor register** | Vendors and onward recipients? | Recipient chain and responsibilities. |
| **Incident map** | Which assets/recipients may have been affected? | Impact analysis and notification paths. |

An ideal model **links these artifacts by ID**, rather than forcing teams to duplicate prose descriptions of each vendor across dozens of spreadsheets. A SaaS data map can be a **graph/registry + views by purpose, tenant, sensitivity, vendor, region, or retention**.

## 4. Minimum Dimensions a Map Must Cover

### 4.1. From Business to Data Element

1. **Business process:** checkout, support, recruitment, payroll, marketing, analytics.
2. **Processing activity/purpose:** reason for using data, usage boundaries.
3. **Source asset:** system generating the data and data owner.
4. **Subject/category:** customer, employee, candidate, partner, third-party contact.
5. **Field/data category:** email, phone, address, ticket body, contract PDF, telemetry, token.
6. **Classification:** Public/Internal/Confidential/Restricted or internal labels.
7. **Necessity:** required, conditional, derived, prohibited per purpose.

### 4.2. From Cloud Boundary to Lifecycle

8. **SaaS application/workspace/tenant:** vendor, product, account ID, environment, sandbox.
9. **Integration/channel:** API, SCIM, OAuth, native connector, webhook, SFTP, CSV/email, browser.
10. **Recipient/controller/processor roles:** entity, contract, vendor access, onward sharing.
11. **Geography:** approved processing region, and backup/support/subprocessor locations when known.
12. **Access principal:** user group, admin, service account, OAuth client, integration credential.
13. **Storage/derived copies:** CRM records, search, attachments, logs, exports, AI embeddings, backups.
14. **Retention/deletion:** schedule, trigger, tombstone, restore guard, vendor acknowledgment.
15. **Evidence and freshness:** discovery source, timestamp, confidence, last review, unknowns.
16. **Change/incident ownership:** approver, operator, escalations, and remediation.

### Three Granularity Levels

| Level | Question Answered | When to Use |
| --- | --- | --- |
| **L0 – system** | Which systems exchange data with which systems? | Executive review, initial scoping. |
| **L1 – asset/category** | What data categories, purpose, recipient, and region on each flow? | Privacy/security assessment, data owner review. |
| **L2 – field/record scope** | Which specific fields, rows/tenants, retention, and transforms? | Implementing data minimization, DLP, DSAR/deletion, and audit tests. |

Not every flow needs a diagram of **every individual row**, but flows carrying sensitive or high-risk data must have complete **L2 schema/field contracts and rules** so enforcement can be tested.

## 5. High-Level Diagram: Source Systems and Downstream SaaS

~~~mermaid
flowchart LR
    U["Customer / Employee"] --> APP["Business Application"]
    APP --> DB[("Internal Source DB")]
    DB --> MAP["Approved data export / integration gateway"]
    MAP --> CRM[("CRM SaaS workspace")]
    MAP --> HELP[("Helpdesk SaaS")]
    MAP --> ANA[("Analytics SaaS")]
    MAP --> MAIL["Email / notification SaaS"]
    CRM --> AUTO["Native automation / marketplace app"]
    HELP --> TICKET[("Ticket attachments / search")]
    ANA --> BI[("Reports / exported dashboards")]
    AUTO --> EXT["Third-party recipient"]
    TICKET --> VBACK[("Vendor copies / backups")]
    BI --> SHARE["External shared link"]
    CRM -. "Config, audit, deletion" .-> GOV["Governance / SaaS data map"]
    HELP -. "Config, audit, deletion" .-> GOV
    ANA -. "Config, audit, deletion" .-> GOV
    MAIL -. "Config, audit, deletion" .-> GOV
    GOV --> POL[("Purpose, classification, access, retention policies")]
~~~

**Dashed lines do not mean SaaS providers automatically supply complete telemetry.** Observability may stop at **API logs, vendor audit events, tenant configuration, and documentation/contracts**; vendor internal replication or downstream downloads may only be known as **confirmed/declared/unknown**.

### Diagrams Must Show Copies Beyond the Primary API

An integration may send **customer.email** to a CRM via API, after which **a user exports a CSV**, or the CRM pushes it into a marketplace automation app. Drawing only **APP -> CRM** misses critical copies needed for retention and incident assessments.

## 6. Scope: Sanctioned SaaS, Shadow IT, and Secondary Tenants

Initial SaaS data maps often miss applications outside IT procurement:

- **Sanctioned applications:** CRM, HRIS, helpdesk, project management, cloud drive, sales engagement.
- **Self-registered team apps:** trial workspaces paid with personal cards; startup trials; freemium tools.
- **Marketplace extensions:** CRM plugins, browser extensions, automation bots, calendar sync.
- **External identities:** users using corporate email on external services; guests invited into vendor/partner workspaces.
- **Personal SaaS drive/email:** files exported from production shared with personal accounts.
- **Service accounts:** integrations running without an active employee owner; old API tokens never revoked.
- **AI SaaS:** chatbots, transcription, summarization, prompt logs, document ingestion.
- **Subsidiary/partner workspaces:** same vendor under a different tenant with different governance.

### Do Not Demand Access to Every Personal Account

Shadow SaaS discovery must comply with **access controls, HR processes, laws, and internal policies**. Permitted sources may include **approved procurement, IdP SSO/OAuth inventory, CASB/SSPM, managed network proxy, endpoint management, finance/vendor spend, or employee attestation** within authorized scope. Never assume authorization to read the contents of employees' private accounts.

### Unobserved Shadow SaaS Does Not Mean "Non-Existent"

An internal network might miss traffic due to **mobile networks or direct cloud-to-cloud integrations**. The data map must record **coverage gaps** rather than concluding "we only have 12 SaaS apps" based solely on an SSO catalog. Use multiple discovery sources and record confidence.

## 7. Actors, Processors, and Responsibility Boundaries

An organization may **determine the purposes and means of processing** for a workflow while a vendor processes data under contract; however, specific legal roles (controller/processor/joint roles or equivalent concepts) **depend on applicable law, contracts, operational reality, and the service**. Do not infer a single fixed label for an entire vendor across all activities.

| Component | Question to Record on the Map |
| --- | --- |
| **Business/data owner** | Who defines purpose, field necessity, retention, and deletion requirements? |
| **SaaS tenant admin** | Who configures RBAC, integrations, exports, guests, and data residency? |
| **Vendor/service provider** | What fields does the vendor receive, why, and what support access or reuse rights exist? |
| **Subprocessor** | Where do onward parties participate in storage/processing/AI/analytics/maintenance? |
| **Partner/recipient** | Who receives exports/shares, and are onward transfers permitted? |
| **Individual user/guest** | Which users or guests can view, download, export, or forward? |
| **Automation/workload** | Which token syncs data, with what scopes, identity, owner, and expiry? |
| **Privacy/security/IT** | Who approves changes, tests controls, reviews vendors, and handles incidents? |

### A Vendor Contract Does Not Replace the Actual Map

A contract might state **data processed only for support**, while an admin enables an **AI summary integration** sending ticket text to another provider. **Runtime configuration, discovery evidence, and contract alignment** are all required—not just storing links to vendor policies.

### Actual Processing May Differ from Documentation

A service may advertise "US region" for primary storage while **support routing, CDN, diagnostics, backups, or subprocessors** operate under different conditions. The data map records **regions per activity/asset when available**, and marks unverified areas as **declared/unknown** rather than guessing datacenter addresses.

## 8. Classification and Data Minimization Across SaaS

Classification **does not drop simply because data moves to SaaS or is encrypted**. A CRM copy containing email/phone still requires controls; a report containing only aggregate order counts may have lower sensitivity if small-cell/linkability risks have been evaluated.

| Data Category | Examples | Risk When Moving to SaaS | Minimization Approach |
| --- | --- | --- | --- |
| **Contact PII** | Email, phone, home address. | Bulk export, marketing reuse, guest access. | Per-use-case field allowlist; masking/restricted reveal. |
| **Customer behavior** | Clickstream, purchase history, churn risk. | Profiling, linkability, purpose creep. | Aggregates/short windows, purpose/region separation. |
| **Free-text ticket** | Chat, notes, logs, attachments. | Secrets/third-party PII buried in content. | Redaction, minimal context, restricted AI integrations. |
| **Payment/financial refs** | Payment tokens/references, invoices. | Transaction data leakage, correlation. | Share minimal needed references; never export raw secrets. |
| **Employee/HR data** | Salary, evaluations, attendance. | Sensitive content, overly broad admin roles. | Separate HR tenant/scope and field-based access. |
| **Credentials/secrets** | OAuth tokens, API keys, private keys. | Vendors/plugins can perform broad actions. | Secret manager/scoped credentials; never copy into tickets. |
| **Operational metadata** | User activity, IP, ticket timestamps. | Can identify individuals/groups. | Purpose-bound logs, short retention, restricted exports. |
| **Derived analytics/AI** | Embeddings, sentiment, lead scores. | Can infer attributes and re-identify. | Model/data lineage, output/scoring scope, retention. |

### Principle of "Necessary at Destination"

It is not enough that a field is **needed at the source**. The SaaS destination must justify **why it needs that field**. A helpdesk may need **order_ref + issue category** instead of **full payment card details**; an email service may need **recipient contact + template ref** rather than the **entire purchase history**.

### Data Minimization Includes Format and Frequency

A SaaS receiving **10,000 records per hour** via full-sync has a different blast radius than an API **sending only changed records with minimal fields**. The map must record **volume, frequency, batch size, full/delta strategy, retention, and replay scope**.

## 9. SaaS Data Paths Often Overlooked

A complete map must inspect more than developer-written REST APIs.

| Channel | Starting Point | Data and Risks | Evidence to Look For |
| --- | --- | --- | --- |
| **Native SaaS connector** | A tenant clicks "Connect to CRM". | Syncs entire address book, broad default scopes. | Connector inventory, scope/config, field mapping, sync schedule. |
| **OAuth delegated app** | User grants access to mail/calendar/cloud drive. | Permissions to read/store emails, files, refresh tokens. | Consent/grant list, client ID, scopes, owner, expiration. |
| **API key/service account** | Backend or automation script. | Bulk read/export not tied to a specific user. | Token inventory, permissions, job config, access logs. |
| **Webhook** | SaaS sends events to an external URL. | Payloads full of fields, retry/DLQ, stale URLs. | Event types, destination verification, delivery logs, secrets. |
| **ETL/ELT/reverse ETL** | Warehouse <-> CRM/marketing. | Re-introduces aggregated PII into SaaS or creates loops. | Pipeline jobs, query fields, destination schema, schedules. |
| **CSV/spreadsheet export** | User clicks Export. | Offline files, email attachments, untracked copies. | Export permissions/audit, storage destination, and retention. |
| **Email/calendar sync** | Inbox/event invites. | Contacts, subject/body, attachments, invitees. | Sync consent, service configuration, recipients. |
| **Cloud drive link** | Public/guest sharing. | A single link exposes an entire file/directory. | Link ACL, external sharing policy, download logs if available. |
| **Browser extension/plugin** | Extension reads SaaS content in browser. | Sees rendered data outside API audit logs. | Managed extension inventory, permissions, and approval. |
| **SaaS AI assistant** | Copilot summarizes tickets, calendars, files. | Prompts, retrieved content, outputs, logs, model/vendor chain. | AI feature settings, recipients/processors, usage policy. |
| **Support escalation** | Vendor support receives diagnostics. | Logs, screenshots, temporary data extracts. | Support case evidence, scoped access, cleanup. |
| **Backup/import/migration** | Tenant export when switching SaaS. | Full historical records; labels/permissions may differ. | Copy manifest, migration owner, post-import deletion. |

### Event Payloads Differ from Business Objects

An **order.updated** webhook may contain **full customer address, phone, and notes** even if the integration only needs **order_ref + status**. Document the **webhook event contract** and inspect **actual outbound JSON**, rather than judging by event names alone.

### Data Loops

In a **CRM -> warehouse -> reverse ETL -> CRM** loop, a record deleted in the CRM can be pushed back from an older warehouse snapshot. The map must capture **direction, identity mapping, version, sync schedule, and deletion/replay guards** per edge instead of treating "two-way sync" as a harmless arrow.

## 10. SSO, SCIM, RBAC, and Entitlement Map

**SSO** controls login and **SCIM** typically handles account provisioning/deprovisioning, whereas view/export rights depend on **roles, groups, object permissions, business context, and SaaS-specific configuration**. Never assume enabling SSO guarantees least privilege across all data.

### Permission Units to Map

| Permission / Capability | Example | Risk |
| --- | --- | --- |
| **View** | Sales agent reads contact record. | Reading records outside assigned scope if role is broad. |
| **Search/list** | Search across entire CRM. | Enumeration, bulk listing. |
| **Export/download** | Export all contacts to CSV. | Creates offline copies that are hard to revoke. |
| **Share/invite guest** | Share dashboard externally. | New recipients bypass purpose checks. |
| **Delete/restore** | Delete ticket or restore from recycle bin. | Destroying evidence or restoring expired data. |
| **Admin/configuration** | Enable integration or change region. | Alters data flows without code deployment. |
| **API/token management** | Create keys, OAuth clients. | Persistent machine access. |
| **AI training/assist** | Allow assistant to process documents. | Changes purpose, vendor/subprocessor, and retention. |
| **Support/vendor access** | Temporary support session. | External staff accessing sensitive data. |

### Deprovisioning Is Not Enough to Remove All Copies

Disabling a user via SCIM blocks new sign-ins, yet **previously exported CSVs, other guest accounts, user-independent app tokens, or data on devices** can remain. The data map needs both **identity lifecycle** and **data lifecycle**; never treat a deprovision event as proof of erasure.

### Review Effective Permissions

A SaaS app may compute permissions across **default roles, inherited team memberships, workspace sharing, folder permissions, API clients, and external collaborators**. Check **effective access**, not just policy role lists. Where vendor APIs do not expose full effective permissions, document the limitation and use authorized reviews/manual tests.

## 11. OAuth Consent, Scopes, and Third-Party Apps

A marketplace app may hold **scopes to read emails, contacts, drive files, or send messages**; a broad scope represents **access capability**, which does not by itself prove the app read a specific field, yet remains **exposure requiring governance**.

### Details to Record

~~~text
integration_ref
client_app_ref
grantor_type (user/admin/workload)
consenting_principal_ref
requested_scopes / effective_scopes
resource_tenant/workspace
approved_purpose_ref
allowed_data_categories
connected_vendor / recipient_ref
credential_owner / refresh_token_lifecycle
created_at / last_reviewed / expiry
last_observed_access / evidence_source
revocation_status / downstream_copy_follow_up
~~~

**Do not store raw refresh tokens/access tokens** in the SaaS data map. Keep **credential_ref and metadata** in an access-controlled registry, with keys/secrets stored in a dedicated vault.

### Three Distinct Checks

1. **Scope sufficiency:** does the integration strictly need the granted scopes, or does it hold wildcards/offline access?
2. **Data usage necessity:** even when a scope allows reading all contacts, does the workflow only pull needed fields?
3. **Downstream recipients:** does the app read contacts and then export them to another AI SaaS/warehouse?

### Token Revocation and Copies

Revoking an OAuth grant prevents **subsequent reads** under platform rules, but does not automatically delete data already cached or uploaded to the third-party app. Incidents/deletions require **recipient mapping, contractual notice, and verification** where feasible.

## 12. Data Flow Entry and Exit: Declaring Specific Edges

A **data flow edge** describes one directional transfer between source and destination, bound to a **processing activity, field/record contract, mechanism, identity, location, and lifecycle**.

| Edge Component | Illustrative Value | Verification Question |
| --- | --- | --- |
| **flow_ref** | flow-checkout-crm-demo | Does it have a stable ID and version? |
| **source_ref** | orders-api | Which DB/query does the data come from? |
| **destination_ref** | crm-production-workspace | Which exact tenant/workspace? |
| **purpose_ref** | customer-order-follow-up | Is it within an approved activity? |
| **fields** | customer_ref_token, email, order_status | Are there hidden/derived fields? |
| **rows/tenant scope** | only verified tenant and eligible customers | Who enforces it? Are cross-tenant tests run? |
| **transform** | omit address, normalize status | Applied before or after egress? |
| **channel** | REST API over TLS | Are credentials/endpoints verified? |
| **frequency/volume** | changed records only | Is there bulk replay or nightly full-sync? |
| **processor/recipient** | vendor account and subprocessor refs | Are contracts/roles/regions reviewed? |
| **retention/deletion** | SaaS schedule and delete API capability | Are recycle bin, backups, and restore accounted for? |
| **evidence/status** | config + API payload test + vendor statement | What is confidence and last verified time? |

### Do Not Record Status as Yes/No Only

The map should distinguish **OBSERVED** (verified via config/payload/logs), **DECLARED** (vendor documentation or owner statement), **INFERRED** (analysis with stated limits), **UNKNOWN**, and **DISABLED/RETIRED**. A flow described in documentation but **not enabled** in a given account should not be treated as active.

### Data Direction Must Be Explicit

**Source -> SaaS** differs from **SaaS -> source**, **SaaS -> partner**, or **SaaS -> AI provider**. Two-way sync can leak **new contacts, tags, or email marketing preferences** back to the source system; model them as **two separate flow IDs** for independent permission and deletion checks.

## 13. Data Map Example: An Order Moving Across Multiple SaaS Services

Consider a multi-tenant ordering system:

~~~text
tenant_ref, order_ref, customer_ref, email,
phone, delivery_address, order_status,
support_note, payment_reference, consent_prefs,
created_at, updated_at, deletion_version
~~~

### L1/L2 Flow Matrix

| Flow | Source -> Destination | Purpose | Minimal Fields or Data Product | Remaining Risks to Govern |
| --- | --- | --- | --- | --- |
| **F1** | Checkout API -> CRM SaaS | Follow up on placed orders. | customer token, conditional email, order_ref/status. | CRM export, broad roles, custom fields. |
| **F2** | Order API -> Helpdesk SaaS | Support case-specific tickets. | order_ref/status, ticket_ref, safe issue category. | Raw notes/attachments, vendor AI summaries. |
| **F3** | Notification Service -> Email SaaS | Send order status via approved channel. | recipient email, template_ref, minimal template variables. | Provider logs, deliverability, sent email copies. |
| **F4** | Event aggregation -> Analytics SaaS | Report order counts by day/region. | date bucket, region bucket, count. | Small-group/differencing, dashboard exports. |
| **F5** | CRM SaaS -> Marketing automation | Separately eligible campaigns. | scoped segment membership, approved contact fields. | Purpose reuse, OAuth scopes, unsubscribe state. |
| **F6** | Helpdesk SaaS -> AI summarizer | Summarize tickets once approved. | redacted task-specific text. | Vendor onward processing, prompts/logs/model retention. |
| **F7** | Analytics SaaS -> cloud drive | Internal report sharing. | Approved aggregate report. | Link ACLs/guests/downloaded copies. |
| **F8** | CRM SaaS -> Backup/export | Valid recovery/migration. | Copies per schedule/manifest. | Immutable windows, file versions, restoring stale data. |

**Not every example flow is pre-approved.** Each flow requires its own processing basis/conditions and situational reviewer. For example, **F5** is not automatically approved just because F1 uses the same email; **marketing** is a distinct purpose from **transactional order support**.

### Cumulative Risk

A customer email may reside in **CRM, helpdesk tickets, email provider, marketing lists, analytics exports, cloud drive, and AI prompt logs**. When the primary source deletes it, a **copy graph** is needed to identify which targets still hold data and can delete/notify/hold/expire it within scope.

## 14. Custom Fields, Attachments, and Unstructured SaaS Content

SaaS platforms often allow creating **custom fields** and adding **notes, attachments, rich text, spreadsheet rows, and uploaded images**. These change rapidly and easily breach data contracts.

### Custom Field Drift

For instance, a CRM initially holds **contact_ref, email, order_status**, and later Sales adds **"internal_customer_risk_note"** with free text. A **sync all fields** connector can propagate that field to marketing automation without review. The map must record:

1. **Field schema snapshot/version** per SaaS workspace.
2. **Owner and classification** for custom fields.
3. **Purpose-to-field mapping** and which recipients may read each field.
4. **Schema drift detection** from APIs/exports or authorized reviews.
5. **Default deny unknown fields** on outbound integrations.
6. **Change approval and regression tests** before syncing new fields.

### Attachments Differ from Ticket Metadata

A ticket may have a generic title while its attachment contains **invoices, ID photos, log tokens, or screenshots containing PII**. The map should separate **attachment storage, previews/thumbnails, OCR/search indexing, download/export, and retention**. Never downgrade an entire ticket's label based on non-sensitive display metadata.

### Hidden Data in Files

CSV/PDF/XLSX/Slides files may contain **hidden columns, comments, revisions, embedded objects, cached previews, or underlying text layers**. A "black box overlay" on a PDF is not necessarily redaction; inspect **actual extracted content and embedded media** where workflows permit.

## 15. SaaS AI, Analytics, and Secondary Processing

SaaS vendors frequently roll out **AI summarization, sentiment analysis, lead scoring, recommendations, transcription, or natural-language queries**. These features introduce **new processing activities and derived assets**, not merely a UI button.

| Feature | Potential Input Data | Potential Copies / Derivatives | What to Record |
| --- | --- | --- | --- |
| **Ticket summarization** | Message body, attachments, metadata. | Prompts, summaries, model/vendor logs. | Recipients, retention, no unapproved training reuse. |
| **CRM lead scoring** | Contacts, purchase/activity history. | Scores, features, model outputs. | Purpose, fairness, profile scope, access. |
| **Call transcription** | Audio, voices, names, support details. | Transcripts, diarization, snippets, training feedback. | Recording rights, audio/text lifecycle, region. |
| **Document search/RAG** | Files/chunks, ACLs, embeddings. | Vector index, cached retrieval, prompts. | Tenant/document ACLs, deletion propagation. |
| **Analytics dashboards** | Transactions/events. | Derived aggregates, scheduled exports. | Row/field limits, small-group controls, link sharing. |
| **Vendor model improvement** | Inputs/outputs where terms allow. | Provider-held training candidates/artifacts. | Contract/config/version, verified data-use options. |

### Do Not Infer Vendor Policy from Product Name

An AI vendor or specific plan may have **different retention and data-usage settings**, and policies can change. The SaaS data map records **evidence link/source/date, account-level settings, contract, current feature enablement, and unknowns**; never assert that a vendor does or does not train on data without verification.

### Analytics Retention Differs from Source Retention

If raw order events are kept for 30 days at the source while the analytics SaaS retains event-level history for years, deleting at the source does not automatically fix this. **Destination retention and derived copy reviews** are required alongside source retention.

## 16. Geography, Residency, and Cross-Border Flows

**Data residency** concerns storage/processing location; **cross-border transfers** and **processor roles** must be assessed against actual conditions rather than concluded solely from a country code or cloud label.

### Locations to Distinguish

| Location Type | Example | Note |
| --- | --- | --- |
| **Primary storage region** | Account selects region X. | Does not automatically reflect backup/support/AI locations. |
| **Backup/DR region** | Vendor replicates copies to another zone/region. | Retention, encryption/keys, restore, and deletion. |
| **Processing/runtime** | Compute handles requests/inference elsewhere. | Requires purpose and transfer assessment. |
| **CDN/caching** | File previews/access logs by edge location. | May generate transient copies. |
| **Vendor support access** | Support staff accessing from another region. | Role, case, time-bounded access. |
| **Subprocessor** | Email delivery/transcription/analytics service. | Contract, onward access, and retention. |
| **External recipient** | Partner downloads files in another region. | Copies outside direct control. |

### Record Evidence and Uncertainty

If a vendor commits to **primary data in Region A** without disclosing diagnostic log locations, do not automatically assign logs to A. Record **declared Region A for primary; diagnostic location UNKNOWN, owner follow-up requested**. Encryption reduces unauthorized read risk, but does not by itself satisfy all geographic/contractual conditions.

### One Field Can Span Multiple Regions

For example, **contact_email** may be stored in CRM region A, sent to an email service in B, delivered to an external recipient in C, and logged in event metadata in D. The map needs multiple **flow edges and storage copies**, rather than forcing everything into a single **vendor.region** attribute.

## 17. Copy Registry: Data Existing Outside the Primary Record

In SaaS, the same data element may exist across **primary records, audit/event logs, search indexes, recycle bins, attachments, scheduled exports, vendor backups, partner downloads, and AI-derived outputs**. A data map is only complete when it identifies **at least the copy types capable of extending retention or expanding recipients**.

| Copy Type | How It Forms | Who Controls It | Deletion / Verification Capability |
| --- | --- | --- | --- |
| **Primary SaaS record** | API create/sync or UI entry. | Tenant admin + vendor semantics. | API/UI delete and authorized target readback. |
| **Soft-delete/recycle bin** | SaaS retains record after delete. | SaaS config and vendor policy. | Purge after expiry or admin recovery; window must be known. |
| **Vendor search/index** | Full-text search, analytics, preview. | Typically vendor-managed. | Search API and index lifecycle commitments; physical status may be unobservable. |
| **Attachment/thumbnail** | Uploaded file, OCR, preview. | Vendor/object storage. | File delete, previews/versions per support policy. |
| **Audit/diagnostic log** | Access/events, app troubleshooting. | Vendor and tenant settings. | Separate retention; cannot assume per-user deletion in every log. |
| **Exported CSV/PDF** | User download or scheduled report. | Tenant/user/recipient, possibly offline. | Managed copy delete vs. unknown downloaded copies. |
| **Backup/DR** | Vendor snapshots/replication. | Vendor and contract. | Expiry, restore guards, usually indirect evidence. |
| **Marketplace app copy** | Integration pulls data via OAuth. | Third-party app. | Revocation blocks new reads; downstream deletion is separate. |
| **Email/calendar copy** | Notifications, invites, email sync. | Provider and recipient. | Sent copies on devices are not automatically deleted. |
| **AI/analytics derivative** | Embeddings, summaries, profile scores. | Vendor/subprocessor or tenant. | Lineage, model artifact/feature retention, review. |
| **Temporary processing copy** | Worker queues, retries, DLQ, staging. | Vendor/integration operator. | TTL, privacy contract, and cleanup evidence. |

### Tying the Copy Map to Source Lineage

If **customer_ref=opaque-42** is sent to CRM, then exported to PDF, and that file sits in a cloud drive with a guest link, you need to trace **source asset -> CRM data entity -> export artifact -> cloud drive file -> recipient grant**. The registry does not need raw contact details, just authorized refs and mappings to trace impact during deletion or incidents.

### Do Not Claim Vendors Purge Individual Records from Backups

Many backup systems operate by snapshots/retention and cannot immediately purge a single field/record from every immutable version. The map records **source deletion, restricted vendor copies, backup expiry, and restore reconciliation** separately, with matching **methods and evidence levels**.

## 18. Retention in SaaS: Multiple Overlapping Schedules

Retention must consider **business purpose, contract, data category, destination copies, legal/operational obligations, holds, and SaaS configurability**. A "keep forever" setting can leave data alive long after the source purpose has ended.

| Asset | Trigger | Questions the Owner Must Resolve |
| --- | --- | --- |
| **CRM contact record** | Relationship or usage purpose ends. | Any other legal/contract needs? Delete/archive/pseudonymize how? |
| **Helpdesk ticket** | Case closed and justified period expires. | What scope covers notes, attachments, internal comments, search? |
| **Marketing audience** | Unsubscribe, campaign end, ineligibility. | Are preference/restriction records distinct from raw marketing profiles? |
| **Analytics event** | Bounded history/aggregation availability. | Must event-level IDs stay, or can they be aggregated? |
| **SaaS AI prompt/summary** | Inference processing/usage logs. | What are retention/data-use settings and copy/model chains? |
| **Export/report file** | Purpose or session ends. | Distinguish link expiry, managed object purge, and downloaded copies. |
| **Vendor audit** | Security/compliance evidence. | Can narrow metadata be retained without raw content? |
| **Backup/snapshot** | Recovery retention window. | Restore anti-resurrection and immutable expiry. |
| **SaaS sandbox** | Experiment/migration completed. | Does the sandbox hold production clones/real PII? |

### "Removing an Integration" Does Not Automatically Delete Data

Disabling a CRM connector leaves **previously synced records** in the CRM, partner workspaces, backups, and exports. Decommissioning requires **copy inventory, current retention, deletion workflows, and recipient follow-up**, not just disabling an API key.

### Executable Retention Must Be Measurable

Record **policy_ref, eligibility trigger, configured SaaS TTL if available, actual last purge, limitations, and owner**. If a SaaS platform lacks required retention granularity, evaluate **reducing source data, time-limiting uploads, staged deletion APIs, alternative services, or contract controls** rather than assuming the vendor deletes on time.

## 19. Data Deletion / DSAR Across SaaS and Its Limits

Data subject requests or retention expiry events may require **searching, restricting, correcting, exporting, or deleting** data in downstream SaaS apps. Specific obligations depend on context and applicable regulations; the data map provides **target discovery paths and reconciliation mechanisms**, rather than claiming a uniform legal right applies everywhere.

### Workflow from Map to Deletion

1. **Verify request and scope:** subject/tenant, data category, purpose, identity, action.
2. **Trace source-to-destination lineage:** related SaaS tenants, records, attachments, exports, and recipients.
3. **Check retention/holds** per target; scoped retention is not permission for new reuse.
4. **Build an immutable deletion manifest:** record refs, vendor accounts, actions, versions, and owners.
5. **Execute API/UI/vendor workflows** under authorized roles, avoiding arbitrary ID-based bulk deletes.
6. **Record per-target outcomes:** delete accepted, logical non-servable, physical purge if evidenced, deferred, or unknown.
7. **Send downstream notices** to marketplace apps/partners where contracts/processes require.
8. **Prevent replay/resync** from recreating records out of warehouses, queues, or old backups.
9. **Monitor SLAs/retries**, escalating vendors that lack deletion support or fail to respond.
10. **Report honestly** what scope is verified vs. pending/unknown, never claiming "erased everywhere."

~~~mermaid
flowchart TD
    REQ["Verified deletion/correction/retention trigger"] --> OWN["Data owner + purpose/hold decision"]
    OWN --> MAP["SaaS data map: source and downstream lineage"]
    MAP --> MAN["Scoped immutable target manifest"]
    MAN --> CRM["CRM SaaS record and recycle bin"]
    MAN --> SUP["Helpdesk ticket and attachments"]
    MAN --> AN["Analytics or AI derivative"]
    MAN --> EXT["Marketplace app / external recipient"]
    MAN --> BK["Vendor backups / restore restrictions"]
    CRM --> REC[("Per-target outcome ledger")]
    SUP --> REC
    AN --> REC
    EXT --> REC
    BK --> REC
    REC --> REV{"All required outcomes reconciled?"}
    REV -- "No" --> PEND["Pending, unknown, hold or escalation"]
    REV -- "Yes" --> DONE["Scoped outcome with evidence and limits"]
~~~

### Sync Resurrection

A CRM record deleted at the destination can be restored overnight by **reverse ETL** from an older warehouse snapshot. You must map **sync ownership and delete tombstones/versions**, block stale jobs using old approvals, and reconcile subject identity mappings. Never blindly retry `API DELETE` in a loop when another writer keeps recreating the record.

### Legal Hold and Archiving

A record needed for a valid case/obligation can be **isolated from marketing/training/exports** without physical deletion yet. Separate **purpose expiration, justified retention, and deletion of unneeded copies**; never let a hold become an indefinite `do_not_delete=true` flag without an owner or review.

## 20. Controlled Data Subject Mapping and Identity Resolution

An individual may have a **customer_ref in the app, contact_id in CRM, requester_id in helpdesk, member_id in marketing SaaS, and email aliases in workspaces**. The map needs to connect references sufficiently for deletion/correction/access requests without creating a **cross-service universal identity table** readable by everyone.

| Field | Purpose |
| --- | --- |
| **source_subject_ref** | Opaque internal ID authenticated at the source. |
| **destination_subject_ref** | Vendor record/user/contact ID, scoped by tenant/workspace. |
| **tenant/workspace_ref** | Prevents ID collisions across SaaS accounts. |
| **mapping_method** | Trusted API response, vendor ID link, verified user match. |
| **confidence/status** | VERIFIED, AMBIGUOUS, STALE, UNKNOWN. |
| **purpose/data category** | Avoid unnecessary multi-purpose joins. |
| **last_sync/version** | Reconcile updates, deletes, and merged/split contacts. |
| **access/retention** | Only authorized workflows access the map for the needed window. |

### Email Is Not a Stable Primary Key

Emails can change, be recycled, shared, or aliased; matching deletions by **email string** risks **deleting the wrong person's data**. Use **trusted vendor IDs, account/tenant context, matching evidence, and conflict handling**. If mapping is uncertain, pause destructive action and review instead of guessing from matching names.

### Mapping Data Is Sensitive

A registry linking multiple services can expose a user's full activity footprint. **Encrypt, restrict access, audit, apply retention, and run access reviews**, rather than letting it become a company-wide "all emails/phones" table open to all engineers.

## 21. DLP, CASB, SSPM, and Heterogeneous Evidence

**DLP** inspects/controls sensitive data at appropriate transit/storage points; **CASB** provides visibility/control between users and cloud apps depending on product capabilities; **SSPM** helps detect SaaS configuration drift/misconfigurations. These terms describe **capability categories**—no single tool guarantees visibility into every SaaS flow.

| Control Layer | Useful Signal for the Map | Limitations |
| --- | --- | --- |
| **IdP/SSO logs** | App access and account/user identities. | Misses many server-to-server flows and data contents. |
| **OAuth grant inventory** | Third-party apps and scopes. | Scopes do not prove which fields were actually accessed. |
| **CASB/managed network** | Cloud traffic and sanctioned/unsanctioned usage in scope. | Misses direct cloud-to-cloud, encrypted payloads, or personal networks. |
| **SSPM** | SaaS misconfigs/permissions/public links and settings drift. | Coverage varies by vendor/API and account plan. |
| **DLP** | PII/secret policy findings, block/quarantine actions. | False positives/negatives, unscannable files, unsupported channels. |
| **Vendor audit/API** | Exports, grants, config, sharing events when supported. | Log retention, missing fields, and subscription-tier limits. |
| **ETL catalog** | Source/destination jobs, schema/field lineage. | Misses manual user exports or out-of-band marketplace apps. |
| **Contracts/vendor evidence** | Subprocessors, stated retention/regions, and obligations. | Does not fully prove runtime account config/behavior. |

### Two Attributes Never to Conflate

- **Observed data flow:** evidence exists that events/payloads/fields moved over a specific path.
- **Potential access:** an integration was granted a scope, with no observed evidence of using it yet.

The map can track both to evaluate **actual sharing and potential blast radius**, but never report a broad OAuth grant as proof that 100% of records left the system.

### DLP Must Cover APIs and Files Too

Enabling DLP only on email leaves **CRM API exports, webhooks, and cloud drive share links** open for transfer. The coverage map must list **inspected channels, unsupported/unscannable flows, and fallback behavior** instead of reporting "DLP enabled" globally.

## 22. Confidence, Evidence, and Freshness of a SaaS Data Map

Because parts of SaaS sit outside direct engineering control, the data map must record **confidence levels** for each fact. Never mark something as verified based solely on generic vendor documentation.

| Level | Evidence | Example |
| --- | --- | --- |
| **OBSERVED** | Runtime/audit/config evidence for the exact workspace in scope. | Real export event or inspected field-mapping config. |
| **TESTED** | Controlled synthetic transaction run through the actual connector. | Synthetic marker exports only expected fields, omitting phone. |
| **DECLARED** | Vendor/contract/owner statement with source/version/date. | Vendor states backups expire on a specific schedule. |
| **INFERRED** | Inference with documented assumptions. | SSO scope indicates the app could access contacts. |
| **UNKNOWN** | Insufficient evidence. | Diagnostics region or offline downloads unverified. |
| **NOT_APPLICABLE** | Grounded basis showing it does not apply to the activity/target. | SaaS AI feature is disabled in this account, with config evidence. |

### Evidence Freshness

A role-settings screenshot from **6 months ago** may no longer hold true after vendor feature upgrades or a team enabling a new connector. Every fact should carry **observed_at, last_verified_at, review_due, evidence_owner, version/config checksum, and risk tier**; high-risk or fast-changing activities require more frequent reviews.

### Avoid Excessive Raw Secrets/Data in Evidence

Store an **evidence_ref** pointing to a protected store—never embed full CSVs, access tokens, customer emails, or admin console screenshots containing PII in the shared map. Metadata and diagrams can themselves expose topology/recipients/processing and also need classification and access control.

## 23. Operationalizing the Data Map: Discover -> Verify -> Approve -> Monitor

~~~mermaid
flowchart LR
    D["Discover sanctioned/unsanctioned SaaS"] --> I["Inventory app, workspace and integrations"]
    I --> F["Map source, fields, purpose and recipients"]
    F --> C["Classify, assign owner and assess necessity"]
    C --> E["Collect observed/tested/declared evidence"]
    E --> P{"Approved or remediation needed?"}
    P -- "Approved" --> BASE[("Versioned SaaS data map")]
    P -- "Remediate" --> FIX["Remove excess fields/access or change channel"]
    FIX --> E
    BASE --> MON["Monitor changes, new grants, exports and drift"]
    MON --> DEL["Retention, deletion and incident reconciliation"]
    DEL --> BASE
    MON -. "Change triggers" .-> F
~~~

### Accountable Roles

**App owners** verify accounts/settings; **data owners** verify purposes/field necessity; **security** reviews integrations, IAM, and DLP; **privacy/legal/contract owners** review conditions/recipients by context; **platform/IT** operates jobs/SSO; **vendor management** resolves evidence/contract gaps. A single "data map owner" cannot replace field- and purpose-level decision-makers.

### When Updates Are Required

New SaaS app or tenant, new OAuth grant, new field, vendor AI toggle, region change, custom automation, vendor onboarding/termination, data flow volume spike, retention config change, partner export, data breach/DSAR, backup restore, and contract changes.

### Retiring a Flow Must Preserve Useful History

When retiring an integration, update its status to **RETIRED** with **effective time, revocation, copy/deletion outcomes, and evidence**; do not delete the flow row immediately, or you lose lineage needed for prior incidents or deletions. Historical records also need their own retention schedule and must not hold raw data.

## 24. The SaaS Map as a Queryable Graph

A typical graph model includes:

~~~text
BusinessProcess -> Purpose -> ProcessingActivity
SourceAsset -> DataCategory -> DataField
ProcessingActivity -> Flow -> SaaSWorkspace
Flow -> Recipient / Subprocessor
Flow -> CredentialScope / Channel / Region
SaaSWorkspace -> StoredCopy / DerivedArtifact
StoredCopy -> RetentionSchedule / DeletionMethod
DataField -> Classification
DataField -> NecessityDecision
Flow -> Evidence / Approval / Owner / Version
SubjectRef -> SourceRecordRef -> VendorRecordRef
DeletionDecision -> AffectedFlow / Copy / ModelArtifact
~~~

### Useful Graph Queries

1. **Impact by field:** all SaaS apps/recipients receiving **customer_phone**.
2. **Impact by purpose:** marketing flows using data originally collected for support.
3. **Impact by vendor:** which fields/tenants could be affected if vendor X suffers an incident.
4. **Retention gaps:** copies missing a schedule/owner or deletion method.
5. **Region gaps:** flows carrying Confidential data with an UNKNOWN destination region.
6. **OAuth exposure:** apps holding broad `contact.read` scopes without an owner/review.
7. **DSAR:** find vendor record refs and target outcomes for a verified subject/tenant.
8. **Reconciliation:** find sync jobs capable of restoring deleted records.
9. **Audit freshness:** high-risk facts past their `review_due` date.
10. **AI data reuse:** which SaaS features/documents create embeddings/prompts/training copies.

### No Graph Database Required to Start

A system built on **YAML/CSV registries or relational tables with stable IDs** can still answer many of these queries. What matters is **semantic consistency, evidence, lifecycle, and field-level edges**, not adopting a graph DB just because there are diagrams.

## 25. YAML Template: A Reviewable SaaS Data Map

A usable SaaS data map entry must **identify the app/workspace, source/destination, owners, purpose, data fields, row scope, channel, recipients, region, copies, retention, deletion, and evidence**. The YAML below is an **illustrative data contract/governance record**, not a vendor API config and not self-enforcing at runtime.

~~~yaml
map_ref: saas-map-order-operations-demo
map_version: 4
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud and SaaS
topic: SaaS data map
status: APPROVED_FOR_SCOPED_PROCESSING
governance:
  business_process_ref: order_customer_support
  data_owner_ref: order_data_owner
  app_owner_ref: customer_operations_platform
  security_owner_ref: data_protection_security
  vendor_contract_owner_ref: procurement_and_privacy
  policy_ref: purpose_bound_saas_transfer:v3
  default_decision: deny
source:
  asset_ref: orders-primary
  platform_ref: order-service
  tenant_scope: from_verified_workload_identity
  data_categories:
    - customer_contact
    - transactional_order_status
  classification: Confidential
destination:
  saas_app_ref: approved_crm_service
  vendor_ref: approved_crm_vendor
  workspace_ref: crm-tenant-production-demo
  environment: production
  processing_location_ref: approved_account_region_ref
  storage_location_evidence_ref: vendor-account-config-demo
  subprocessor_register_ref: contract-subprocessor-list-demo
processing_activity:
  ref: customer_order_followup
  purpose: customer_support_for_current_orders
  lawful_or_other_processing_condition_ref: reviewed_business_context
  prohibited_uses:
    - unrelated_marketing_campaign
    - unapproved_model_training
    - broad_external_directory_export
transfer:
  flow_ref: flow-order-crm-demo
  direction: source_to_saas
  channel: authenticated_rest_api
  trusted_workload_ref: approved-order-crm-sync
  credential_ref: managed-oauth-client-demo
  credential_scopes:
    - approved_contact_write
  destination_endpoint_ref: verified-crm-api-endpoint
  frequency: changed_records_only
  volume_guard_ref: scoped_batch_limits
  record_scope: approved_eligible_tenant_and_customer_rows
  source_field_allowlist:
    - customer_ref_token
    - contact_email
    - order_ref
    - order_status
  destination_field_allowlist:
    - external_customer_ref
    - email_for_order_followup
    - latest_order_ref
    - latest_order_status
  transformations:
    - replace_raw_customer_id_with_scoped_token
    - exclude_free_text_and_payment_data
    - restrict_to_verified_processing_eligibility
    - reject_unknown_source_or_custom_fields
  excluded_fields:
    - contact_phone
    - delivery_address
    - support_note
    - payment_reference
    - session_token
security:
  require_tenant_and_object_authorization: true
  verify_current_purpose_and_recipient: true
  require_transport_authentication_and_tls: true
  prevent_unauthorized_bulk_export: true
  apply_dlp_on_supported_egress_paths: true
  prohibit_raw_payloads_in_logs: true
  classify_destination_copy: Confidential
copies:
  - copy_ref: crm-active-records
    owner_ref: crm_app_owner
    retention_ref: approved_crm_retention_schedule
    deletion_method_ref: authenticated_vendor_record_delete
  - copy_ref: crm-audit-and-recycle
    owner_ref: crm_vendor_and_tenant_owner
    retention_ref: reviewed_vendor_lifecycle
    deletion_method_ref: vendor_declared_lifecycle
  - copy_ref: export-and-downstream
    owner_ref: crm_app_owner
    retention_ref: require_per_export_manifest
    deletion_method_ref: managed_copy_or_recipient_followup
deletion:
  maintain_source_to_vendor_id_mapping: true
  require_current_hold_and_retention_review: true
  prevent_stale_sync_resurrection: true
  require_target_outcome_tracking: true
  do_not_claim_offline_erasure_without_evidence: true
evidence:
  flow_status: OBSERVED
  last_verified_at: "2026-11-30T08:00:00Z"
  observed_payload_test_ref: synthetic-field-contract-test-demo
  vendor_data_processing_evidence_ref: reviewed-contract-demo
  unknowns:
    - provider_diagnostic_log_region_pending_confirmation
  next_review_ref: risk_based_review_schedule
review_triggers:
  - new_custom_field_or_connector
  - oauth_scope_change
  - new_vendor_ai_feature
  - new_subprocessor_or_region
  - retention_or_deletion_rule_change
  - unusual_exports_or_incident
~~~

### Why This YAML Alone Is Not Enough

**A map entry is only a design and point-in-time test result.** Enforcing it requires **source-side query projections, API gateway/connector enforcement, OAuth scope restrictions, SaaS configuration, DLP, deletion workflows, and audits**. The values shown are **placeholder identifiers** and do not claim any particular vendor provides all these APIs.

### Versioned Maps

When a new field is added, `map_version` increments and status shifts to **REVIEW_REQUIRED** if it affects purpose, sensitivity, or recipients. Never edit an approved file without recording **effective time, reviewer, field/flow diff, and evidence**, or historical incident investigations lose context.

## 26. JSON: Flow Edge and Evidence Record

A JSON structure can feed a catalog/API so dashboards, tests, and incident tools share common references.

~~~json
{
  "schema": "SaasDataFlow:v2",
  "flow_ref": "saas-flow-demo-042",
  "flow_version": 3,
  "source_asset_ref": "orders-primary",
  "source_tenant_scope_ref": "verified-tenant-policy",
  "destination_app_ref": "approved-helpdesk",
  "destination_workspace_ref": "helpdesk-prod-demo",
  "processing_purpose_ref": "case_resolution",
  "data_categories": [
    "order_status",
    "support_case_reference"
  ],
  "field_contract": {
    "allowed_fields": [
      "order_ref",
      "order_status",
      "ticket_ref"
    ],
    "prohibited_fields": [
      "payment_reference",
      "full_delivery_address",
      "authentication_secret"
    ],
    "unknown_fields": "REJECT"
  },
  "channel": "rest_api",
  "direction": "source_to_saas",
  "recipient_ref": "approved-helpdesk-tenant",
  "processing_location_ref": "reviewed-location-ref",
  "classification": "Confidential",
  "retention_ref": "helpdesk-case-schedule",
  "downstream_copy_refs": [
    "ticket-attachments-if-approved",
    "vendor-recycle-and-backup"
  ],
  "last_verified_evidence": {
    "method": "TESTED",
    "evidence_ref": "safe-test-event-demo-017",
    "observed_at": "2026-11-30T08:00:00Z",
    "known_gaps": [
      "offline-agent-downloads-not-fully-observable"
    ]
  },
  "deletion_propagation_ref": "helpdesk-delete-workflow-v2",
  "state": "ACTIVE_APPROVED"
}
~~~

### Fact Shape, Not Full Payloads

This JSON stores **field contract metadata**, not data rows; the map must never include real emails, phones, or transcripts as "examples." **Vendor IDs/refs** can still be sensitive and require access control, integrity protection, encryption, and retention.

### Never Confuse Evidence with Governance State

`state=ACTIVE_APPROVED` reflects the governance decision for a flow; `last_verified_evidence.method=TESTED` reflects specific verification evidence. Never assume future executions always comply without runtime controls and drift checks.

## 27. CSV/Spreadsheet Template for Initial Manual Discovery

Before catalog automation is in place, you can start with **a table using stable IDs**, while preserving the ability to describe multiple flows/copies per app.

| Column | Example | Required? |
| --- | --- | --- |
| **app_ref** | crm-prod-demo | Yes |
| **app_owner** | customer-operations-owner | Yes |
| **workspace_ref** | crm-tenant-demo | Yes |
| **flow_ref** | flow-order-crm-demo | Yes |
| **source_asset_ref** | order-service | Yes |
| **destination_ref** | crm-production | Yes |
| **purpose_ref** | order-followup | Yes |
| **subject_types** | customers | Yes |
| **categories/fields** | email, order_ref, status | Yes, by sensitivity |
| **classification** | Confidential | Yes |
| **tenant/row scope** | eligible orders only | Yes |
| **channel/credential_ref** | scoped OAuth API | Yes |
| **recipient/subprocessor** | vendor_ref/list_ref | Yes or UNKNOWN |
| **region_ref** | approved-region-ref | Yes or UNKNOWN |
| **frequency/volume** | delta sync hourly | Recommended |
| **copy_ref/retention_ref** | crm-records, schedule-ref | Yes |
| **deletion_method/ref** | API + vendor backup expiry | Yes or UNKNOWN |
| **evidence/status/time** | TESTED / date / link | Yes |
| **owner/review_due** | named role / review schedule | Yes |

### Avoid Overloading One Row

If an app has **F1: contacts into CRM** and **F2: leads from CRM to marketing**, do not cram both directions into one description cell. Split them into **flow rows**; many-to-many copies and roles should move to linked child tables/registries using refs.

### Diagrams and Tables Must Reconcile

If a Mermaid diagram shows a CRM -> AI arrow that lacks a `flow_ref`/purpose/recipient/retention entry in the table, that is a **map gap**. Automated checks can require every graph edge to have an entry and every active entry to have at least one evidence path.

## 28. SQL: Relational Registry Schema for Storing a SaaS Data Map

The example below uses PostgreSQL-like syntax to model metadata; it is **not a production-ready migration** and stores no raw customer data.

~~~sql
CREATE TABLE saas_apps (
    app_ref VARCHAR(120) PRIMARY KEY,
    vendor_ref VARCHAR(120) NOT NULL,
    app_owner_ref VARCHAR(120) NOT NULL,
    sanctioned_state VARCHAR(30) NOT NULL,
    classification_floor VARCHAR(30),
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (sanctioned_state IN (
      'APPROVED', 'REVIEW_REQUIRED', 'UNSANCTIONED',
      'RETIRED', 'UNKNOWN'
    ))
);

CREATE TABLE saas_workspaces (
    workspace_ref VARCHAR(120) PRIMARY KEY,
    app_ref VARCHAR(120) NOT NULL REFERENCES saas_apps(app_ref),
    environment_ref VARCHAR(50) NOT NULL,
    account_owner_ref VARCHAR(120) NOT NULL,
    configured_region_ref VARCHAR(120),
    lifecycle_state VARCHAR(30) NOT NULL
);

CREATE TABLE saas_data_flows (
    flow_ref VARCHAR(120) PRIMARY KEY,
    flow_version BIGINT NOT NULL,
    source_asset_ref VARCHAR(150) NOT NULL,
    destination_workspace_ref VARCHAR(120)
        NOT NULL REFERENCES saas_workspaces(workspace_ref),
    purpose_ref VARCHAR(120) NOT NULL,
    source_tenant_scope_ref VARCHAR(120) NOT NULL,
    channel_ref VARCHAR(80) NOT NULL,
    recipient_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    evidence_state VARCHAR(32) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    last_verified_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ,
    CHECK (evidence_state IN (
      'OBSERVED', 'TESTED', 'DECLARED',
      'INFERRED', 'UNKNOWN', 'NOT_APPLICABLE'
    )),
    CHECK (lifecycle_state IN (
      'DRAFT', 'ACTIVE_APPROVED', 'REVIEW_REQUIRED',
      'BLOCKED', 'RETIRED'
    ))
);

CREATE TABLE saas_flow_fields (
    flow_ref VARCHAR(120) NOT NULL REFERENCES saas_data_flows(flow_ref),
    field_ref VARCHAR(120) NOT NULL,
    field_classification_ref VARCHAR(60) NOT NULL,
    necessity VARCHAR(20) NOT NULL,
    transform_ref VARCHAR(120),
    PRIMARY KEY (flow_ref, field_ref),
    CHECK (necessity IN (
      'REQUIRED', 'CONDITIONAL',
      'DERIVED', 'PROHIBITED'
    ))
);

CREATE TABLE saas_copies (
    copy_ref VARCHAR(120) PRIMARY KEY,
    parent_flow_ref VARCHAR(120) REFERENCES saas_data_flows(flow_ref),
    parent_copy_ref VARCHAR(120),
    copy_owner_ref VARCHAR(120) NOT NULL,
    copy_type VARCHAR(80) NOT NULL,
    recipient_ref VARCHAR(120),
    classification_ref VARCHAR(60) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    deletion_method_ref VARCHAR(120),
    evidence_state VARCHAR(32) NOT NULL
);

CREATE TABLE saas_flow_evidence (
    evidence_ref VARCHAR(120) PRIMARY KEY,
    flow_ref VARCHAR(120) NOT NULL REFERENCES saas_data_flows(flow_ref),
    method VARCHAR(30) NOT NULL,
    source_document_ref VARCHAR(200) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    known_gap_code VARCHAR(120)
);
~~~

### Explicitly Note What Is Omitted from This Example Schema

Real implementations should add **workspace tenant uniqueness, many-to-many recipients/subprocessors, current row authorization, a field registry, subject mapping, approvals, evidence integrity, immutable version history, indexes, and per-target deletion outcomes**. Because **source_asset_ref** is not necessarily a SaaS workspace, do not mistakenly attach an FK forcing every asset into `saas_workspaces`.

### Source Isolation Does Not Solve Business Authorization

A user granted `SELECT` on **saas_data_flows** can inspect **vendor topology/regions**; permission to read the catalog must be separated from permission to view **subject-to-vendor ID mappings or raw payload samples**. Apply minimization inside the data map itself.

## 29. SQL: Useful Governance Queries

### 29.1. Where Is a Sensitive Field Shared?

~~~sql
SELECT
    f.field_ref,
    d.flow_ref,
    d.destination_workspace_ref,
    d.purpose_ref,
    d.recipient_ref,
    d.evidence_state
FROM saas_flow_fields AS f
JOIN saas_data_flows AS d
  ON d.flow_ref = f.flow_ref
WHERE f.field_ref = :reviewed_field_ref
  AND d.lifecycle_state = 'ACTIVE_APPROVED';
~~~

This is **metadata impact search**, not proof that every row of that field was transmitted. Execution evidence/scope is required to quantify actual records transferred.

### 29.2. Unknown Regions or Stale Evidence

~~~sql
SELECT
    flow_ref,
    destination_workspace_ref,
    classification_ref,
    evidence_state,
    last_verified_at,
    review_due_at
FROM saas_data_flows
WHERE lifecycle_state = 'ACTIVE_APPROVED'
  AND (
    evidence_state = 'UNKNOWN'
    OR last_verified_at IS NULL
    OR review_due_at < :trusted_now
  );
~~~

Region checks require a **LEFT JOIN against workspace/processing-location facts** or a field-specific flow location registry; never infer location solely from `destination_workspace_ref` when a workflow involves multiple vendors.

### 29.3. Copies Missing Deletion Paths or Retention

~~~sql
SELECT
    copy_ref,
    parent_flow_ref,
    copy_type,
    recipient_ref,
    retention_ref,
    deletion_method_ref,
    evidence_state
FROM saas_copies
WHERE deletion_method_ref IS NULL
   OR evidence_state = 'UNKNOWN';
~~~

Having a **deletion_method_ref** does not guarantee deletion succeeded; actual outcome records are required. This query surfaces **gaps for review**, not proof of compliance.

### 29.4. Retain Metadata When Retiring a Flow

~~~sql
UPDATE saas_data_flows
SET lifecycle_state = 'RETIRED',
    review_due_at = :retirement_review_at
WHERE flow_ref = :approved_flow_ref
  AND lifecycle_state IN ('ACTIVE_APPROVED', 'BLOCKED');
~~~

This metadata update **does not disable OAuth tokens, webhooks, or delete downstream copies**. A decommissioning workflow must execute those actual steps and record evidence.

## 30. Java / Spring Boot: Enforcing the Data Contract Before SaaS Egress

A SaaS connector should accept a **business event/reference and an approved `flow_ref`**, never client-supplied **tenant_override, destination_url, arbitrary fields, OAuth tokens, or `approved=true`**. Real authorization is verified server-side against **actor/workload, tenant, purpose, current recipient, field allowlist, and record eligibility**.

### Illustrative DTOs

~~~java
package com.example.saasmap;

public record SyncOrderStatusRequest(
    String orderRef,
    String approvedFlowRef
) {}

public record SaaSTransferReceipt(
    String transferRef,
    String flowRef,
    String state,
    String correlationRef
) {}

// This is the only payload class allowed for this specific purpose.
public record MinimalCrmOrderPayload(
    String externalCustomerRef,
    String emailForOrderFollowup,
    String latestOrderRef,
    String latestOrderStatus
) {}
~~~

**`MinimalCrmOrderPayload` excludes the full order entity, shipping address, support notes, and payment references**. If phone becomes necessary for a valid use case, update the **purpose/contract/DTO under review** rather than accepting a caller parameter like `fields=*`.

### Application Service

~~~java
package com.example.saasmap;

import org.springframework.stereotype.Service;

@Service
public class ScopedSaaSExportService {

    private final SaaSFlowPolicy policy;
    private final ApprovedFlowRegistry flows;
    private final ScopedOrderProjectionRepository orders;
    private final ProtectedCrmConnector connector;
    private final SafeSaaSTransferLedger audit;

    public ScopedSaaSExportService(
        SaaSFlowPolicy policy,
        ApprovedFlowRegistry flows,
        ScopedOrderProjectionRepository orders,
        ProtectedCrmConnector connector,
        SafeSaaSTransferLedger audit
    ) {
        this.policy = policy;
        this.flows = flows;
        this.orders = orders;
        this.connector = connector;
        this.audit = audit;
    }

    public SaaSTransferReceipt transfer(
        TrustedWorkloadIdentity workload,
        SyncOrderStatusRequest request
    ) {
        // Resolve source, destination, purpose, tenant and field contract.
        VerifiedFlowScope scope = policy.requireCurrentScope(
            workload, request.approvedFlowRef(), request.orderRef()
        );
        ApprovedSaaSFlow flow =
            flows.requireActiveVersion(scope);

        // The repository selects only approved fields and authorized rows.
        ScopedMinimalOrder order =
            orders.requireAuthorizedMinimalOrder(scope);

        MinimalCrmOrderPayload payload =
            new MinimalCrmOrderPayload(
                order.externalCustomerRef(),
                order.emailForFollowup(),
                order.orderRef(),
                order.orderStatus()
            );

        // No raw client-supplied URL, token, tenant or arbitrary field list.
        policy.requireFieldsRecipientChannelAndVolume(
            scope, flow, payload
        );

        SaaSTransferReceipt receipt =
            connector.enqueueOrSendIdempotently(
                flow, scope, payload
            );

        audit.recordSafeMetadataOnly(
            scope, receipt.transferRef(), receipt.state()
        );
        return receipt;
    }
}
~~~

**Illustrative code, not standalone-compilable:** `TrustedWorkloadIdentity`, `SaaSFlowPolicy`, `ApprovedFlowRegistry`, `ScopedOrderProjectionRepository`, `ProtectedCrmConnector`, `SafeSaaSTransferLedger`, `VerifiedFlowScope`, `ApprovedSaaSFlow`, and `ScopedMinimalOrder` are abstractions requiring implementation. Production systems must address **transaction/outbox patterns, idempotency, circuit breakers, retries, current policy revalidation at execution time, authn/TLS, OAuth credential vaults, audit reliability, and rate/volume limits**.

### Why Checking Only Before Enqueue Is Not Enough

If a connector enqueues a job at 10:00, **purpose/recipient/tenant authorization is revoked** at 10:05, and a worker executes at 10:10, the worker must not honor an indefinite stale approval. Revalidate **current flow version, row eligibility, and destination identity** immediately before egress, or design an **immutable approved manifest with a bounded validity window** tied to revocation.

### Never Log Payloads in Error Branches

An HTTP client exception can expose **request bodies, Authorization headers, or signed URLs** if logging is misconfigured. Log **safe error codes, `flow_ref`, `transfer_ref`, HTTP class, and retry status**, keeping raw CRM contacts out of logs/traces. Any required forensic detail belongs in a separate restricted store with proper authorization and retention.

## 31. Pseudocode: Discovering SaaS Flows Without Collecting Extra Raw Data

Discovery can correlate **IdP/OAuth grants, app inventories, vendor APIs, integration catalogs, proxies/CASB, audit events, and owner attestations**, though each source has **different coverage**.

~~~python
# Pseudocode illustration; not an executable module script.
def reconcile_saas_data_map(trusted_inventory_sources, current_registry):
    candidates = discovery.collect_approved_metadata_sources(
        trusted_inventory_sources
    )

    for app_candidate in candidates:
        app = registry.resolve_app_workspace(
            app_candidate.vendor_ref,
            app_candidate.workspace_ref,
        )

        # Do not infer that a broad OAuth grant means every field was sent.
        potential_access = scopes.resolve_effective_potential_access(
            app_candidate.oauth_grants
        )
        observed_flows = evidence.extract_scoped_flow_metadata(
            app_candidate.audit_events,
            app_candidate.connector_configuration,
        )

        registry.record_potential_access_separately(
            app, potential_access
        )

        for flow in observed_flows:
            owner = registry.require_accountable_owner_or_flag_unknown(app)
            contract = policies.find_approved_purpose_field_contract(flow)
            status = risk.review_flow_without_raw_payloads(
                flow, contract, owner
            )

            registry.upsert_versioned_flow_fact(
                app_ref=app.ref,
                source_ref=flow.source_ref,
                destination_ref=flow.destination_ref,
                purpose_ref=contract.purpose_ref if contract else None,
                data_categories=flow.safe_field_categories,
                evidence_method=flow.evidence_method,
                observed_at=flow.observed_at,
                status=status,
            )

            if status != "ACTIVE_APPROVED":
                remediation.notify_owner_with_safe_metadata(
                    app, flow, status
                )

    drift.compare_effective_config_with_versioned_map(current_registry)
    retention.enqueue_review_for_aged_or_unknown_evidence()
    audit.record_safe_reconciliation_summary()
~~~

### Limits of Automation

- **No source has 100% coverage:** browser extensions, personal devices, manual downloads, and cloud-to-cloud traffic may go unobserved.
- **Vendor APIs have rate limits and schema drift:** implement backoff retries and avoid scanning all raw SaaS records.
- **DLP detectors have false positives/negatives:** metadata discovery does not guarantee content is completely clean.
- **OAuth scopes represent potential access**, not actual per-record transfers.
- **Owner review remains essential:** automation cannot determine lawful purpose or contract obligations from field names alone.
- **Telemetry privacy:** IdP/user activity maps also contain personal data and require access control and retention limits.

### Do Not Start by Exporting All SaaS Data

To build a data map, prioritize **metadata APIs, schemas, field mappings, counters, and synthetic test payloads**. Do not dump all CRM/helpdesk/HR records into a data lake "for inventory," as that creates a **new sensitive copy** violating minimization.

## 32. Data Map Change Management and Field Drift

SaaS **configuration changes through web UIs**, often bypassing deployment repositories. That is why a data map needs **review triggers and continuous checks**.

| Change Trigger | Potential Change Introduced | Response |
| --- | --- | --- |
| **New SaaS workspace** | A new copy/region/role set. | Assign owner, classify flows, approve or restrict. |
| **New custom field** | More PII or free text in exports. | Default exclude, field review, integration contract test. |
| **New OAuth grant** | Third-party app gains new permissions. | Review scopes/recipient/purpose, revoke if unapproved. |
| **Webhook target change** | Data sent to an unverified endpoint. | Verify endpoint/contract, disable flow if invalid. |
| **SaaS AI feature toggled** | Ticket/doc data flows to model/vendor chain. | Review purpose, retention, recipients, and output copies. |
| **Vendor subprocessor changed** | New processor/region. | Contract/privacy/security review within scope. |
| **New export/dashboard** | Report links shared outside the org. | Field/row/small-cell checks, guest/access controls. |
| **Role/guest policy changed** | Broader view/export rights. | Effective access diff and high-impact approval. |
| **Retention config changed** | Data kept shorter or longer. | Owner/hold review, copy and deletion impact. |
| **SaaS migration/termination** | Full historical export and import. | Transfer manifest, purge old tenant, revalidate rights. |
| **Incident/deletion request** | Must locate all downstream copies. | Query map, reconcile outcomes, freeze evidence. |

### Change Lifecycle

1. **Detect:** config diffs, schema changes, new connectors, owner attestations, or incidents.
2. **Classify:** data categories, recipients/locations, threats/impacts.
3. **Compare to approved contract:** fields/rows/purpose/permissions/retention.
4. **Authorize/remediate:** exclude fields, narrow scopes, disable flows, adjust controls.
5. **Test:** synthetic markers/contract tests and actual effective permissions where supported.
6. **Publish version:** `map_version`, `effective_at`, reviewer, evidence refs, known gaps.
7. **Monitor:** runtime drift, unexpected egress, change frequency.

### Do Not Edit the Map Simply to "Legitimize" Policy Violations

If you discover a connector sending **customer_address** to a marketing SaaS, do not simply append `address` to `allowed_fields` in YAML and call it done. Assess **necessity, authority, and previously exported data** first, then either approve the change formally or roll it back.

## 33. Map-Driven Vendor Onboarding and Offboarding

### Flow-Based Onboarding Checklist

1. Define **purpose and business owner**, plus planned data/subjects/fields.
2. Evaluate **vendor/subprocessors/countries/contracts** within actual scope.
3. Inspect **SaaS tenant/account**, plan features, support access, and retention.
4. Design a **minimal data contract** and row/tenant authorization.
5. Choose integrations via **scoped OAuth/APIs** instead of CSV exports or full-admin keys where unneeded.
6. Enable **SSO/SCIM/role/export/guest restrictions**, key rotation, audits, and DLP where supported.
7. Test **actual fields, destination, identity, log masking, and deletion behavior** using synthetic fixtures.
8. Create a **copy/recipient registry**, retention schedule, and backup/restore constraints.
9. Publish a **versioned map** with owner, evidence, and follow-up gaps.

### Offboarding / Decommissioning

1. Stop **future ingestion/egress**, disable connectors, and revoke OAuth tokens/keys/webhooks.
2. Inventory **records, attachments, exports, AI derivatives, logs, guest links, and vendor copies**.
3. Reconcile **retention/holds/contracts**; do not destroy data required within valid scope.
4. Establish a **deletion/export/portability plan** with manifests and identity mappings.
5. Execute **vendor deletion APIs/consoles/support workflows** using authorized accounts.
6. Collect **per-target confirmations** or vendor evidence; mark unknowns explicitly.
7. Manage **backups, recycle bins, and restore restrictions** for vendor copies still inside retention windows.
8. Close access/certificates, subscriptions, and privileges.
9. Retain map metadata/decision records under their required retention; never store raw exported CSVs as audit proof.

### Exercise Caution During SaaS Migrations

Migrations can **alter schemas, field names, IDs, consent/preference flags, and retention semantics**. Never treat a full export from vendor A and full import into vendor B as neutral: it is a **new data flow** requiring necessity/recipient/location checks and cleanup of **leftover migration copies**.

## 34. Incident Response: The SaaS Data Map as an Impact Engine

When an **exposed OAuth token, public sharing link, abnormal CRM export, or unapproved SaaS AI integration** is detected, the map helps identify **source categories, tenants, recipients, copies, and potentially affected scope**.

### Example Runbook: Marketplace App Unauthorized Contact Read

1. **Contain:** identify the app/client ID, grantor, and scopes; disable/revoke tokens under proper authority.
2. **Preserve evidence:** retain OAuth/audit/config metadata under control without pasting full contacts into tickets.
3. **Resolve scope:** workspace/tenant, fields actually or potentially accessible, timestamps, download/transfer evidence.
4. **Map downstream:** app vendor/subprocessors, exports, external recipients, cached copies.
5. **Classify impact:** sensitivity, subject count/category, purpose, regions, knowns/unknowns.
6. **Correct controls:** narrow scopes, remove unsafe connectors, fix field mappings, recipient allowlists, and workload identities.
7. **Deletion/notification:** contact vendors/recipients through proper contracts/processes; track outcomes.
8. **Reconcile:** block sync loops/replays from recreating copies or reusing stale credentials.
9. **Review obligations:** privacy/legal/security owners determine notification steps/evidence holds under applicable rules and contracts.
10. **Update map and tests:** add detection paths, evidence gaps, and regression checks.

### Separate Evidence from Assumptions

If an OAuth app held `contacts.read` for a month while audit logs only show three API calls, do not conclude it **downloaded all contacts**; conversely, do not limit impact to three records if vendor logs are incomplete. Report **observed scope, maximum potential scope, uncertainty, and needed evidence**.

### Do Not Expose More Data During Investigation

Attaching a **full CRM export** to an incident ticket "for illustration" expands exposure. Prefer **counts/ranges/opaque IDs/safe evidence refs**, keeping any authorized forensic samples in a restricted vault.

## 35. Risk Scoring and Remediation Prioritization

A SaaS data map may contain hundreds of flows. Prioritize reviews by **actual impact**, not just vendor name or user count.

| Dimension | Question |
| --- | --- |
| **Data sensitivity** | Confidential/Restricted, free-text/secrets, employee/customer/third-party data? |
| **Volume and aggregation** | One contact or millions of records? Linked across systems/tenants? |
| **Access breadth** | User roles, export permissions, guest links, broad OAuth grants? |
| **Recipient trust and geography** | Out-of-contract vendor/subprocessor, unknown region, onward sharing? |
| **Purpose fit** | Is there a field-level contract and active authority? |
| **Detection coverage** | Are audit/DLP/API logs active? How many paths are UNKNOWN? |
| **Retention/deletion ability** | Are schedules, delete APIs, backup expiry, and external outcome tracking in place? |
| **Exposure frequency** | Daily batch export or minimal event-driven sync? |
| **Control-plane changeability** | Can users freely enable exports/apps/AI? |
| **Business criticality** | Would disabling the flow disrupt support/orders? Is there a fallback? |

### Never Let a Risk Score Override a Hard Prohibition

A flow prohibited by policy or lacking authority to use data **is never permitted just because its risk score is low or data is encrypted**. Scores serve to **prioritize remediation**, whereas **allow/deny decisions** rest on authority, purpose, and data protection conditions.

### Example Triage Tiers

- **High priority:** SaaS AI connector reading full support tickets with PII, where recipients and retention are UNKNOWN.
- **High priority:** OAuth client with org-wide contact export lacking an owner or active review.
- **Medium priority:** scheduled dashboard export with aggregates where small-group checks are unclear.
- **Lower priority after verification:** approved internal report containing only aggregate counts, bounded recipients and retention, and tested flow.

These are **qualitative illustrations**, not automated risk classifications for every organization. Specific owner/risk assessments with concrete facts are required.

## 36. KPIs and Dashboards for Tracking the SaaS Data Map

A metric claiming **"100% of SaaS inventoried"** can mislead if derived solely from an IdP catalog. Measurements must state **denominators, discovery sources, coverage limitations, evidence freshness, and purpose/field completeness**.

| KPI | Meaning | What Not to Infer |
| --- | --- | --- |
| **Discovered SaaS coverage** | Share of apps/workspaces identified within the inventory universe. | That no shadow apps exist outside observed sources. |
| **Owner assignment coverage** | SaaS apps/flows with business/data/app owners. | That owners approved every field/purpose. |
| **Purpose mapping coverage** | Active flows with a `purpose_ref` and approval. | That runtime always adheres strictly to purpose. |
| **Field-level contract coverage** | Sensitive flows with allowlists and schema versions. | That internal vendor data usage is fully observable. |
| **Tenant/row scope coverage** | Flows with trusted row/tenant authorization rules. | That no IDOR exists without testing. |
| **Observed vs. declared flows** | Ratio of TESTED/OBSERVED vs. DECLARED/INFERRED facts. | That declared facts are false; they are simply a different evidence tier. |
| **Evidence freshness** | High-risk flows within their review window. | That configs did not change since the last check. |
| **Unowned OAuth grants** | Third-party apps lacking an owner or expiry/review. | That every app with a grant already read all data. |
| **External sharing exposure** | Links/guest exports lacking scope/retention. | That download logs reveal all offline copies. |
| **Region/subprocessor unknown rate** | Flows missing location/processor-chain evidence. | That every UNKNOWN is a violation; triage and clarify first. |
| **Copy retention coverage** | Managed copies with schedule/owner/deletion method. | That every copy was actually deleted on schedule. |
| **Deletion propagation outcomes** | DSAR/retention targets reconciled. | That a SaaS ack proves erasure across all backups/offline copies. |
| **SaaS DLP channel coverage** | API, email, export, and drive links monitored per channel. | That one DLP tool covers all channels/vendors. |
| **Schema drift response** | New fields detected and reviewed before egress. | That all unsanctioned scripts also stopped. |
| **Incident impact resolution** | Affected flows/copies mapped to evidence/owners. | That zero copies exist outside the inventory. |

### Formulas with Defined Denominators

~~~text
purpose_mapping_coverage =
  active_discovered_flows_with_current_purpose_review
  / active_discovered_flows_in_scope

field_contract_coverage =
  sensitive_active_flows_with_versioned_allowlist_and_runtime_test
  / sensitive_active_flows_discovered

retention_owner_coverage =
  discovered_managed_copies_with_owner_schedule_and_delete_method
  / discovered_managed_copies

recent_evidence_coverage =
  high_risk_active_flows_with_valid_evidence_in_review_window
  / high_risk_active_flows_discovered

deletion_target_reconciliation =
  required_saas_targets_with_scoped_outcome_or_valid_defer
  / required_saas_targets_from_approved_deletion_manifests
~~~

When the denominator is 0, report **NO_DATA/NOT_APPLICABLE** rather than defaulting to 100%. Any KPI computed only over **discovered items** must accompany **discovery coverage/unknown sources**; if visibility into third-party exports is lacking, results hold only within the observed scope.

### Dashboards Do Not Need Raw Customer Lists

Governance dashboards can display **`app_ref`, `purpose_ref`, classification tiers, counts, timestamps, `review_due`, owners, and evidence links**. Avoid exposing **emails, phones, full ticket contents, access tokens, or unredacted sample payloads** to broad reviewers.

## 37. Test Matrix for the SaaS Data Map

Testing must verify that **the map reflects current reality** and **policies have active enforcement points**. Use synthetic markers/fixtures—never export real production data merely to confirm an integration.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| **App discovery** | SaaS used outside SSO catalog. | Additional sources detect it or record a coverage gap. |
| **Shadow SaaS** | Team signs up for trial with separate account. | Flag unknown/unsanctioned, assign owner; do not infer validity. |
| **Duplicate workspace** | Same vendor has prod and sandbox accounts. | Separate workspace refs, environments, and recipients. |
| **Vendor account collision** | Overlapping IDs across two tenants. | Mappings scoped by tenant/workspace; records never mixed. |
| **Orphan integration** | API key stays active after employee owner leaves. | Alert, reassign owner, or revoke per process. |
| **Broad OAuth grant** | App holds contact read-all scope. | Potential exposure recorded separately from observed flows. |
| **OAuth grant revoked** | App revoked after previously syncing data. | Token disabled; downstream copies still followed up. |
| **SCIM disable** | Employee offboarded. | Account access removed; do not claim exported files deleted. |
| **Unauthorized tenant** | Connector requests another tenant's records. | Deny before source query/egress; no downstream write. |
| **Wrong destination** | Job changes SaaS workspace or URL. | Recipient/endpoint verification denies transfer. |
| **Unapproved purpose** | Using order contacts for marketing. | Deny without purpose review/eligibility. |
| **Unexpected field** | CRM custom field adds health note. | Contract test fails; unknown field not exported. |
| **Full-entity payload** | Webhook sends `support_note` outside allowlist. | Detect/block/remediate per policy, never auto-approve. |
| **Nested JSON** | PII embedded inside nested payload. | Schema/field scanner detects by path. |
| **Null/omitted semantics** | Sensitive field exported as empty/placeholder. | Contract accurately specifies omitted vs. masked semantics. |
| **Wrong timestamp window** | Syncing record whose eligibility expired. | Row/time eligibility check blocks it. |
| **Unapproved full resync** | Connector switches delta sync to full export. | Volume/scope guards and review trigger activate. |
| **Consent/processing change** | Customer loses eligibility for a purpose. | Current eligibility rechecked; data map updated. |
| **Webhook retry** | Network error causes event redelivery. | Idempotent handling; no duplicate/shadow copy out of scope. |
| **Out-of-order event** | Old event overwrites deleted CRM record. | Version/tombstone guard prevents resurrection. |
| **Reverse ETL** | Data warehouse recreates deleted contact. | Reconciliation/source deletion guard blocks it. |
| **External sharing link** | Dashboard shared publicly. | Sharing policy/DLP/audit detects and blocks/triages. |
| **Email attachment** | User exports contacts and emails them. | Map records egress coverage or gap, plus incident/retention workflow. |
| **Browser extension** | Extension granted rights to read SaaS UI. | Capabilities inventoried/reviewed; do not assume 100% content visibility. |
| **Unscannable file** | Encrypted archive or unsupported format. | Mark UNKNOWN/hold/review; never default to safe. |
| **DLP false positive** | Product code flagged as PII. | Narrow tuning with regression tests; never disable policy channel-wide. |
| **DLP false negative** | PII variant slips past detection. | Fixture regression, layered controls, residual-risk reporting. |
| **Region unknown** | Vendor omits diagnostics region. | Map records UNKNOWN, owner follow-up; never guess. |
| **Cross-border vendor change** | New subprocessor/location added. | Contract/privacy/security review prior to flow change if needed. |
| **Vendor AI feature** | Ticket summarizer enabled by default after update. | Review new purpose/copy/recipient before use. |
| **AI training reuse** | SaaS vendor uses raw inputs for another purpose. | Account/contract review and controls; never infer settings. |
| **Attachment leak** | Benign ticket title, file carries fake token. | Separate attachment classification/redaction; exclude from AI/export if unapproved. |
| **Hidden spreadsheet column** | Exported file has hidden customer phone column. | Actual content inspection/tests catch it. |
| **Recycle bin** | CRM API deletes record, but it remains recoverable. | Outcome distinguishes non-servable vs. pending retention. |
| **Vendor backup** | SaaS lacks per-record backup purge. | Backup expiry + restore reconciliation documented; never claim all erased. |
| **Recipient offline copy** | CSV already downloaded from cloud drive. | Link revocation differs from physical deletion; external unknown/reporting limits. |
| **DSAR identity ambiguity** | Email alias collides across contact IDs. | Pause destructive action; verify mapping and review. |
| **Legal hold** | Ticket carries independent retention obligation. | Restrict usage by purpose; defer deletion within scope. |
| **SaaS offboarding** | App/connector turned off while records remain. | Copy deletion/contract follow-up still executed. |
| **Restore stale grant** | SaaS sandbox restores old config with guest access. | Apply current IAM/recipient policy before egress. |
| **Evidence drift** | Old check while vendor ships new features. | `review_due` alert; evidence does not stay TESTED indefinitely. |
| **Missing owner** | Active flow lacks app/data owner. | Mark REVIEW_REQUIRED/escalate; never treat as compliant. |
| **Incident access** | OAuth app has broad scopes with sparse logs. | Report observed/potential/unknown separately. |
| **Sensitive audit sample** | Raw phone appears in map evidence/logs. | Fail test; replace with safe evidence refs and clean up. |
| **Sandbox prod clone** | SaaS sandbox contains real production PII. | Risk review, masking/synthetic replacement, retention/cleanup. |
| **Untracked SaaS export** | File exported to external account without `copy_ref`. | Record discovery gap and remediate; never claim 100% coverage. |
| **Terminated vendor** | Old API key and copies remain post-offboard. | Revoke, delete where eligible, track backup/partner status. |

### Recommended Test Layers

- **Configuration tests:** SaaS effective roles, field mappings, webhook/AI settings, OAuth scopes.
- **Synthetic integration tests:** fake marker flows source -> SaaS with exact fields and no unapproved payload.
- **Metadata reconciliation tests:** cross-checking IdP/CASB/SSPM/vendor APIs/evidence links.
- **Lifecycle tests:** record deletion, recycle bin, restores, reverse-sync, export follow-up.
- **Privacy/security tests:** negative authorization, PII scanners, cross-tenant, recipient, and retention checks.
- **Human/vendor reviews:** where account APIs lack visibility into backups or internal processing.

### Negative Side Effects

For denied requests, verify zero **cross-tenant reads, SaaS creates/updates, webhook publishes, file exports, raw-data audit entries, or external AI jobs**. A service returning 403 **after writing to SaaS** is still a security bug even though the response denies access.

## 38. Gherkin: Acceptance Criteria for SaaS Data Maps and Field Controls

~~~gherkin
Feature: Versioned and verifiable SaaS data flows

  Scenario: A SaaS connector exports only approved fields
    Given an approved order follow-up flow allows order reference and status
    And the source record also contains address and payment reference
    When the trusted connector builds the outbound request
    Then the actual outbound payload contains only the contract fields
    And unauthorized fields are not serialized or logged

  Scenario: A connector cannot cross tenant boundaries
    Given workload A is authorized for tenant A only
    And tenant B has orders in the same source database
    When workload A requests synchronization of tenant B records
    Then no tenant B data is read into the outbound dataset
    And no destination SaaS write is made

  Scenario: An unknown custom field requires review
    Given the SaaS source adds a new free-text custom field
    And the approved data contract has not changed
    When a scheduled synchronization job executes
    Then the unapproved field is excluded or the job is held
    And an owner review is recorded

  Scenario: A broad OAuth grant is potential access, not observed transfer
    Given a third-party app has a read-all contacts scope
    But no reliable transfer evidence is available
    When the SaaS inventory is reconciled
    Then potential access is recorded separately from observed flows
    And the actual data transfer status remains unknown

  Scenario: An old webhook cannot resurrect a deleted SaaS record
    Given a customer record was legitimately deleted for a purpose
    And current deletion state is recorded independently
    When a stale source event is retried by an integration
    Then the connector checks the current eligibility and version
    And the record is not recreated against the deletion decision

  Scenario: Disabling a connector does not assert downstream erasure
    Given a CRM connector previously synchronized customer contacts
    When an administrator disables its OAuth credentials
    Then future authorized reads through those credentials are blocked
    And existing SaaS copies remain in the deletion or retention workflow

  Scenario: A SaaS AI feature creates an additional processing edge
    Given a helpdesk tenant enables automatic ticket summarization
    When the flow inventory evaluates the new configuration
    Then the AI recipient and purpose must be reviewed
    And prompts, outputs and derived copies receive lifecycle mapping

  Scenario: Unknown vendor diagnostic locations remain explicit
    Given the vendor confirms primary storage location
    But diagnostic log location has not been verified
    When the SaaS data map is published
    Then primary storage records its declared location
    And diagnostic log location is marked unknown

  Scenario: A deletion request is reconciled across known SaaS copies
    Given a verified request affects a CRM record, helpdesk ticket and export
    When the deletion coordinator queries the data map
    Then each target receives a scoped action or valid retention deferral
    And outcomes are recorded separately
    And offline copies without evidence are not marked physically erased

  Scenario: Vendor recycle bin state is not physical purge
    Given a SaaS API accepts deletion of a contact record
    But the record remains recoverable in a recycle bin
    When deletion results are reported
    Then the outcome distinguishes logical non-servability from purge
    And the remaining retention window is tracked

  Scenario: A shared dashboard does not bypass row and field policy
    Given a report contains sensitive customer-level data
    And a user proposes an external public link
    When the sharing policy evaluates the request
    Then the flow is denied or transformed to an approved data product
    And no unauthorized customer rows are exported

  Scenario: Saas offboarding includes copy and credential cleanup
    Given a vendor account is approved for retirement
    When its integrations and workspace are decommissioned
    Then active credentials and sync jobs are revoked or disabled
    And managed data copies and downstream obligations are reconciled
    And the historical flow map remains available under its own schedule

  Scenario: A new SaaS fact never becomes observed without evidence
    Given a vendor document declares a retention policy
    But the exact tenant setting has not been tested
    When the map evidence record is created
    Then the evidence is labeled declared
    And its source, date and known gaps are retained

  Scenario: Data mapping uses safe synthetic test payloads
    Given a synthetic test record contains a distinctive fake marker
    When integration discovery and audit validation run
    Then the marker can verify intended routing in the controlled test
    And raw user data is not copied to the map or general evidence logs
~~~

**Gherkin scenarios are illustrative acceptance criteria, not proof that tests have executed.** Real systems need fixtures, API access, controlled vendor test tenants, policy stubs, test identities, and per-target evidence. Vendor capabilities vary; document gaps rather than writing unobservable assertions.

## 39. End-to-End Scenario: Customer Data Across Six SaaS Services

### 39.1. Context

A multi-tenant e-commerce platform has a data source containing:

~~~text
tenant_ref, customer_ref, order_ref, order_status,
contact_email, contact_phone, delivery_address,
support_note, issue_category, payment_reference,
marketing_preference, location_code, updated_at,
retention_ref, deletion_version
~~~

Six SaaS apps/targets are involved:

1. **CRM** receives customer relationship and order status info.
2. **Helpdesk** receives tickets, issue descriptions, and attachments.
3. **Email SaaS** sends transactional notifications.
4. **Marketing automation** runs audience synchronization.
5. **Analytics SaaS** ingests events/metrics and builds dashboards.
6. **AI summarization SaaS** summarizes tickets when conditionally enabled.

There are also **cloud drive report exports**, a **marketplace automation app**, **vendor backup/recycle bins**, SSO/SCIM/OAuth grants, and a **warehouse reverse ETL** syncing status back to CRM.

### 39.2. What Did the Initial Data Map Miss?

Initially, the team only recorded:

~~~text
App        Vendor       Data
CRM        Vendor A     Customer data
Helpdesk   Vendor B     Tickets
Marketing  Vendor C     Contacts
Analytics  Vendor D     Events
~~~

This table is **insufficient** to verify purpose-to-field rules, permissions, downstream recipients, regions, backups, exports, or deletion. It misses **email SaaS**, **AI summarization**, **marketplace app**, **cloud drive**, and **warehouse reverse ETL**, and does not show whether CRM receives raw phone/address or only email/`order_ref`.

### 39.3. Mapping by Flow IDs

| ID | Direction | Purpose | Fields / Transform | Owner / Evidence and Gaps |
| --- | --- | --- | --- | --- |
| **F-01** | Order API -> CRM | Follow up on current orders. | Customer token, conditional email, order_ref/status. | App owner, test payload; check custom fields. |
| **F-02** | Support API -> Helpdesk | Resolve case-specific tickets. | Ticket ref, safe issue category, order ref/status, redacted note if needed. | Support owner; attachments/OCR need review. |
| **F-03** | Notification -> Email SaaS | Transactional notices. | Recipient address, template ref, minimal variables. | Messaging owner; sent emails and provider retention. |
| **F-04** | CRM -> Marketing SaaS | Eligible campaigns. | Approved segment + contacts by preference. | Marketing owner; processing basis/opt-out. |
| **F-05** | Aggregator -> Analytics SaaS | Operational reporting. | Grouped date/region/count. | Analytics owner; small-group/export review. |
| **F-06** | Helpdesk -> AI Summarizer | Summarize tickets for case support. | Redacted text, scoped case ref. | Pending review if feature newly enabled. |
| **F-07** | Analytics -> Cloud Drive | Internal report sharing. | Aggregate report. | Data owner; external link/guest scope. |
| **F-08** | CRM -> Marketplace App | Cross-system automation. | Unknown until scopes/payload tested. | REVIEW_REQUIRED; possible broad contact read. |
| **F-09** | Warehouse -> CRM | Re-sync contact status. | Only eligible current values and tombstones. | Data platform owner; prevent data resurrection. |
| **F-10** | Vendor tenant -> backup/recycle | Recovery/lifecycle. | SaaS records per schedule/contract. | Vendor statement; physical erase method unknown. |

**Do not treat F-06/F-08 as approved** merely because a feature or OAuth client exists. The map distinguishes **POTENTIAL, ACTIVE_OBSERVED, DECLARED, and REVIEW_REQUIRED** on relevant facts; app-level sanctioning does not substitute for per-purpose approval.

### 39.4. Risks Hidden by an Oversimplified Map

| Situation | What Was Missed | Impact |
| --- | --- | --- |
| **CRM `contact.export = true` for many users** | Offline CSVs downloaded by sales agents. | Copies cannot be revoked via contact-delete API. |
| **Helpdesk attachment is a real invoice** | Sensitive content inside PDF/OCR. | AI summarizer or vendor support sees unneeded fields. |
| **Marketing SaaS pulls contacts via CRM native connector** | Reusing emails for another purpose. | Purpose creep without eligibility/reviews. |
| **Analytics report has a public share link** | Report leaves authorized viewers. | Small groups/IDs may be exposed. |
| **OAuth app holds broad `contacts.read`** | Wide potential access and unclear owner. | Needs review/revocation; not yet proof of actual download. |
| **New vendor AI feature auto-enabled** | Adds new processing/recipients/retention. | Contract/gap profile shifts without code deployment. |
| **Warehouse nightly full resync** | Recreates deleted CRM records. | Non-durable deletion, sync loop. |
| **CRM recycle bin and immutable backups** | Records absent from UI remain recoverable. | Cannot claim physical erasure across all targets. |

### 39.5. Diagram with Enforcement Points

~~~mermaid
flowchart TD
    BUS["Approved business purposes"] --> PDP["Purpose/tenant/field policy"]
    DB[("Orders and support sources")] --> PEP["Trusted extraction / minimization PEP"]
    PDP --> PEP
    PEP --> CRM[("CRM SaaS")]
    PEP --> HELP[("Helpdesk SaaS")]
    PEP --> EMAIL["Transactional email SaaS"]
    PEP --> AGG["Aggregation and small-group checks"]
    AGG --> ANA[("Analytics SaaS")]
    CRM --> MKT["Marketing connector with separate eligibility"]
    CRM --> OAUTH["Marketplace OAuth app"]
    HELP --> AI["AI feature, separate purpose review"]
    ANA --> DRIVE["Report export and share ACL"]
    W[("Warehouse older snapshot")] --> REV["Reverse ETL with current deletion guard"]
    REV --> CRM
    CRM --> COPY[("Copies, recycle bin, backups")]
    HELP --> COPY
    EMAIL --> COPY
    DEL[("Current deletion and consent/purpose state")] --> PEP
    DEL --> REV
    COPY -. "Outcomes/evidence" .-> MAP[("SaaS data map and audit")]
    OAUTH -. "Scopes / unknown actual reads" .-> MAP
    AI -. "Recipient and retention" .-> MAP
~~~

**PDP/PEP reflects design logic**, not a promise that vendors natively support every field/row control. If **CRM -> marketing** is a native vendor connector where source-side PEP cannot run, you must **restrict destination access/config, minimize data persisted in CRM, disable the unsupported connector, or change the workflow** based on risk/contracts—never draw a PEP box and assume the control exists.

### 39.6. Deletion Event: A Customer Reaches End of Purpose

Suppose customer **C-DEMO-042** has an approved deletion/retention-expiry request. Beyond the source DB, the map traces **CRM contact, helpdesk ticket, analytics event copy, marketing audience membership, email provider logs, AI summary, and CSV export**.

A sound sequence:

1. Verify **subject, tenant, action, and purpose**; check retention/holds per activity.
2. Look up **vendor record IDs** through scoped mapping; avoid matching solely on email when ambiguity exists.
3. Block **new syncs/reverse ETL and future marketing/AI uses** inconsistent with conditions.
4. Build a **deletion manifest** covering CRM/helpdesk/marketing/analytics/AI/export targets.
5. Execute delete/restrict/expire via **verified vendor APIs/UI/contracts**.
6. Record **target outcomes**; an HTTP 202 from a SaaS API means accepted, not necessarily physical purge.
7. Reconcile **recycle bins, backup windows, downloaded CSVs, and external recipients** according to actual control capability.
8. Test **warehouse replay** to confirm the contact is not recreated, and check stale queues/jobs and vendor restores.
9. Report **completed for verified managed targets / pending / unknown** honestly.

### 39.7. Vendor Does Not Disclose Where Diagnostic Logs Are Stored

If Primary storage in region X is verified, while the vendor does not disclose diagnostic processing locations, the map keeps **`diagnostic_location=UNKNOWN`, `evidence=DECLARED/REQUESTED_INFO`, owner, and due date**. Do not backfill region X across every copy. Deciding whether to keep using a sensitive flow requires **risk/privacy/vendor review** within acceptable bounds.

### 39.8. Key Takeaways

A good SaaS data map answers **concrete questions**: does customer phone reach AI, which OAuth apps can read CRM, how does marketing use differ from transactional support, who exported reports, if a record is deleted which vendors/copies remain pending, and if a vendor fails which data categories/tenants are impacted. It never promises control over unauthorized copies without evidence.

## 40. Hands-On Exercise: Building a SaaS Data Map for an HR System

### 40.1. Prompt

An organization uses:

- **HRIS SaaS** to manage employees and profiles.
- **Payroll SaaS** to process compensation.
- **Recruiting/ATS SaaS** to handle candidates.
- **Document signing SaaS** for contracts.
- **Cloud drive SaaS** to store signed copies.
- **Email/calendar SaaS** for interview scheduling.
- **AI transcription SaaS** piloted by one team for interviews.
- **Analytics SaaS** for workforce reporting.
- **Automation platform** using OAuth to sync HRIS -> payroll and ATS -> drive.
- **Vendor-managed backup/retention services**, an HRIS sandbox, and external auditors.

Data categories include:

~~~text
employee_ref, candidate_ref, legal_name,
work_email, personal_email, phone, residential_address,
salary, bank_reference, contract_file_ref,
recruitment_note, interview_transcript, job_role,
employment_status, department, join_date, termination_date,
manager_ref, consent_or_processing_state, retention_ref
~~~

Initial design:

~~~text
1. One table listing SaaS names and account counts, with no field map.
2. HRIS automatically sends full profiles to payroll, including recruitment notes.
3. ATS syncs all resumes/interview notes into a public cloud drive folder.
4. AI transcription trial receives full interview audio with no vendor review.
5. An OAuth integration holds read-all HRIS; the owner left the company.
6. Payroll admin can export the entire payroll sheet without clear auditing.
7. A marketing/recruiting app reuses candidate emails after hiring ends.
8. HRIS sandbox was cloned from production and left open to developers.
9. HRIS deletes an employee in UI and assumes payroll/drive/email also deleted them.
10. Contracts and residency only list vendor names, not per-flow regions.
11. Old resumes remain in attachments/recycle bins/backups.
12. DLP only inspects outbound email; SaaS API/webhook coverage is unmeasured.
~~~

### 40.2. Learner Requirements

1. Build an **app/workspace list**, sanctioned/unsanctioned status, and owners, distinguishing sandbox vs. prod.
2. Draw an **L0 diagram** across HRIS, payroll, ATS, e-sign, drive, AI, email, analytics, and automation.
3. Break down into **L1 flows** with source, destination, purpose, data categories, subject types, and region.
4. Choose at least **three sensitive flows for L2 field contracts** specifying allowlists, row/tenant scope, and transforms.
5. Design a **purpose-to-field matrix** for payroll processing, recruitment, e-sign, workforce aggregate analytics, and AI transcription.
6. Identify fields **unnecessary** for payroll and explain why.
7. Inventory **OAuth scopes, workload owners, SSO/SCIM, exports, and guest links**.
8. Distinguish **potential OAuth access** from **observed data transfer**.
9. Design **vendor/subprocessor/region evidence** and where to mark UNKNOWN.
10. Propose **data classification** for salary, bank ref, resumes, interview audio, and HR analytics.
11. Propose **annotation/transcription privacy**: context-appropriate consent/purpose, recipients, redaction, and retention.
12. Design a **copy registry** covering attachments, drive revisions, recycle bins, interview transcripts, vendor backups, and downloaded exports.
13. Create **YAML/JSON map entries** for HRIS -> payroll and ATS -> AI service.
14. Write **SQL schema/queries** finding flows receiving `bank_reference` or lacking a retention owner.
15. Draft **discovery pseudocode** pulling from IdP/OAuth, HRIS/ATS configs, export logs, contracts, and owner reviews.
16. Design **SCIM/offboarding** to block logins while still handling downstream copies.
17. Propose **retention/deletion** for unsuccessful candidates, departed employees, and lawful holds; do not invent a single universal statutory period without basis.
18. Build **identity matching** across `employee_ref`/`candidate_ref`/`vendor_record_ref`, avoiding unverified email-string deletions.
19. Design a **deletion/DSAR workflow** with per-target outcomes and anti-resurrection guards for restores/syncs.
20. Provide a **DLP/CASB/SSPM coverage matrix** listing unsupported paths.
21. Write **at least 15 test cases**: wrong department/tenant, new custom field, broad OAuth, unscannable file, public folder, stale evidence, AI training reuse, backup restore.
22. Write an **incident runbook** for a publicly shared drive link containing contracts.
23. Define **KPIs** for owner/purpose/field contract/region/evidence freshness/copy retention/deletion coverage.
24. List **items unverifiable from SaaS APIs alone** and how to record UNKNOWN with owners.

### 40.3. Suggested Purpose-to-Field Mappings for Selected Flows

| Flow | Required or Conditional Fields | Fields Not to Send Automatically |
| --- | --- | --- |
| **HRIS -> payroll** | Verified employee ref, payroll period, approved pay components, and payout reference per contract/permissions. | Interview transcripts, unrelated recruiting notes, full HR support comments. |
| **ATS -> interview scheduling** | Minimal candidate contact/calendar time and job ref. | Bank references, full candidate history, and unnecessary private assessments. |
| **HRIS -> aggregate analytics** | Department/time buckets, headcount counts with disclosure controls. | Raw salary/addresses/direct IDs if not needed for the report. |
| **E-sign -> drive** | Approved final contract and status/ref. | Extra draft versions or the entire HRIS record. |
| **ATS -> AI transcription** | Audio/metadata only when purpose and vendor are approved. | Automatically forwarding all interview recordings without review. |

### 40.4. Expected Deliverables

Learners submit an **app/workspace inventory, Mermaid flow map, field-level contract table, recipient/subprocessor register, evidence matrix, retention/copy registry, YAML/JSON examples, SQL queries, DSAR runbook, 15+ test cases, and KPI dashboard**. A submission passes when it proves **which flows are observed vs. potential, what data is authorized for export, and how far copies are governed upon deletion/revocation**.

## 41. Anti-Patterns When Building a SaaS Data Map

| Anti-Pattern | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| **A single spreadsheet listing only vendor names.** | Hides data, purposes, recipients, copies. | App/workspace/flow/field registry with stable refs. |
| **One region per vendor.** | Primary, backup, support, and subprocessors vary. | Region per activity/copy, with evidence/UNKNOWN. |
| **Having SSO equals least privilege.** | Effective roles, guests, and OAuth apps remain broad. | SSO + RBAC/object/field/export reviews. |
| **SCIM deprovision = data erased.** | External CSVs, backups, and shared records remain. | Identity lifecycle differs from data deletion. |
| **OAuth scope = actual download.** | Conflates potential access with observed transfer. | Separate observed vs. potential, backed by evidence. |
| **No SSO log means no SaaS usage.** | Shadow accounts and direct cloud-to-cloud flows. | Multi-source discovery and coverage gaps. |
| **Any certified SaaS may receive PII.** | Certifications do not replace purpose/field/recipient checks. | Specific processing + data contract review. |
| **Public data may be used for all AI training.** | Source terms/rights and processing limits may apply. | Provenance, purpose, and data-use conditions. |
| **Vendor DPA = all processing activities approved.** | Accounts can enable new features/recipients. | Contract + runtime settings/flow reviews. |
| **Encryption makes data Public.** | Keyed recipients still read it; impact remains. | Maintain sensitivity-based classification. |
| **Inventorying only internal DBs.** | Misses SaaS exports, helpdesk/marketing/AI copies. | Map source -> SaaS -> downstream copies. |
| **Syncing full entities for convenience.** | Sends unneeded fields, including secrets/free text. | Source-side projection and field allowlists. |
| **Dropping PII in CRM after sending full JSON.** | Raw data already crossed the trust boundary. | Minimize prior to egress. |
| **Mapping only one direction for two-way sync.** | Reverse ETL can push stale data back to source. | Two flow IDs with deletion/version guards. |
| **Using webhook event name as field contract.** | `OrderUpdated` may carry full customer details. | Actual nested payload schema testing. |
| **Assuming webhook queues/retries store no data.** | DLQs/staging can retain payloads. | Copy registry and TTL/ACLs. |
| **Allowing arbitrary destination URLs.** | SSRF/exfiltration to unapproved recipients. | Trusted endpoint/recipient registry and network controls. |
| **Client passing `approved=true`.** | Self-asserted permissions bypass policy. | Server-derived policy decisions/manifests. |
| **One OAuth token across all tenants.** | Large blast radius, cross-tenant reads. | Scoped workload identities and tenant authorization. |
| **View permission = export permission.** | Unbounded offline copies with no retention. | Separate view/download/export/share permissions. |
| **Every workspace admin sees all PII.** | Excessive insider exposure. | SoD/JIT support and data access boundaries. |
| **Ignoring custom fields.** | New notes/PII slip into auto-syncs. | Schema drift detection and default exclude. |
| **Skipping attachments due to benign titles.** | PDFs/images hold out-of-schema sensitive info. | Attachment classification and safe content checks. |
| **Hiding spreadsheet columns and calling it redacted.** | Hidden columns/metadata still ship. | Actual file content validation. |
| **Treating SaaS AI as just a UI toggle.** | Adds vendor/prompt/embedding/model copies. | New purpose/recipient/retention mapping. |
| **Applying one data-use setting across all vendor plans.** | Plans/contracts/configs differ. | Account/service/version/date-specific evidence. |
| **Relying on email DLP alone.** | API/webhook/drive exports fall outside coverage. | Channel-by-channel DLP map. |
| **DLP passing = zero PII remaining.** | False negatives and unscannable content. | Layered controls, test fixtures, unknown states. |
| **Disabling an entire DLP rule over false positives.** | Opens broad bypasses. | Narrow scoping and regression tests. |
| **Ignoring the subprocessor chain.** | Data may leave the primary vendor. | Recipient/contract/evidence registry. |
| **Guessing region from vendor headquarters.** | Storage/processing locations may differ. | Actual declared/observed facts and UNKNOWN. |
| **Assuming vendor backups purge on record delete.** | Immutable snapshots or recycle bins retain data. | Logical vs. physical state, expiry/restore guards. |
| **Token revoke = all copies deleted.** | Data already downloaded/cached externally. | Downstream deletion follow-up. |
| **Link expiry = physical erasure.** | Underlying object or offline copies remain. | Separate access revocation and copy deletion. |
| **Disabling integration and deleting flow row from map.** | Loses lineage, breaking incidents/DSARs. | RETIRED + historical evidence/retention. |
| **Deleting vendor records strictly by email string.** | Aliases/reuse lead to misdirected deletions. | Tenant/vendor IDs and verified mappings. |
| **Failing to block reverse-sync after deletion.** | Deleted records reappear. | Version/tombstone/current eligibility guards. |
| **Legal hold allowing marketing reuse.** | Retention grants no training/sharing rights. | Separate holds from purpose/access rights. |
| **Exporting CRM to build a data map.** | Creates an unnecessary raw PII repository. | Metadata/schemas/synthetic tests. |
| **Audit evidence holding full customer records.** | Leaks data through the governance catalog. | Safe refs and restricted evidence stores. |
| **Treating an old screenshot as permanent evidence.** | SaaS configs/features change rapidly. | Review windows, drift monitoring, and versioning. |
| **Counting UNKNOWN as PASS.** | Hides vendor/region/export gaps. | Track owners, confidence, and follow-ups. |
| **Having a dashboard with no owner.** | Alerts go unhandled; map goes stale. | RACI, review cadence, and escalations. |
| **Using risk score to approve prohibited flows.** | Overrides hard purpose/privacy prohibitions. | Separate allow/deny from risk prioritization. |

## 42. Checklist for Building a Verifiable SaaS Data Map

### A. Scope and Ownership

1. **Is there an inventory of sanctioned SaaS apps and workspace/account IDs?**
2. **Have shadow apps, trials, subaccounts, and guest workspaces been surveyed within permitted scope?**
3. **Does each app/flow have a business owner, data owner, app operator, and vendor contract owner?**
4. **Are production, sandbox, development, and personal workspaces separated?**
5. **Are source assets and business processes/purposes uniquely identified?**
6. **Does the map distinguish L0/L1/L2 and prioritize field-level detail for high-risk flows?**
7. **Are data subjects categorized: customers, employees, candidates, vendors, third parties?**
8. **Is there a Public/Internal/Confidential/Restricted taxonomy or suitable labeling scheme?**
9. **Does the data map itself have IAM/encryption/retention given its sensitive metadata?**

### B. Purpose, Data, and Flows

10. **Does every flow have source, destination, direction, channel, and stable `flow_ref`?**
11. **Are processing purposes/conditions reviewed per activity rather than only app-wide?**
12. **Is there a purpose-to-field matrix and egress allowlist?**
13. **Are row/tenant/object eligibility and volume/time limits defined?**
14. **Are derived data categories/fields and free-text/media/attachments addressed?**
15. **Are new custom fields and nested payloads default-excluded/held for review?**
16. **Are webhook/API/export/ETL/reverse ETL/email/calendar/drive/AI flows surveyed?**
17. **Are SaaS-to-SaaS and cloud-to-cloud flows recorded separately?**
18. **Is potential access separated from actual observed transfers?**
19. **Are transformations applied before raw data leaves the source/trusted zone?**
20. **Are aggregate impact, small-group/linkability, and derived scores evaluated?**
21. **Can raw PII be replaced with tokens, aggregates, or restricted service actions?**

### C. Permissions, Vendors, and Locations

22. **Are SSO/SCIM, effective SaaS roles, guests, and export/download/share rights reviewed?**
23. **Do OAuth grants, API keys, and service accounts have owners, scopes, reviews, and expiries?**
24. **Do partners/marketplace apps have verified recipient identities and approved purposes?**
25. **Are subprocessor/contract reviews completed for each processing chain?**
26. **Are primary, backup, support, and AI/diagnostics processing locations recorded separately?**
27. **Do UNKNOWN regions/recipients have owners and next actions instead of fabricated values?**
28. **Are endpoints/transport credentials verified and kept secret-free inside the map?**
29. **Is DLP/CASB/SSPM coverage documented by channel alongside vendor limitations?**
30. **Are exports/downloads/bulk syncs controlled, not just read-only UI access?**
31. **Do vendor AI features and data-use settings have evidence scoped to plan/account/version?**

### D. Copies, Retention, and Deletion

32. **Do primary records, attachments, search, logs, recycle bins, exports, and backups have a copy registry?**
33. **Does every copy have an owner, classification, `retention_ref`, and deletion method/limitations?**
34. **Are offline downloads, public links, and partner copies tracked realistically within observability limits?**
35. **Does SaaS retention align with approved purposes, schedules, and holds?**
36. **Are source deletes, SaaS logical deletes, physical purges, backup expiries, and recipient acks separated?**
37. **Do verified subject-to-vendor IDs exist for handling DSAR/deletion/correction requests?**
38. **Does identity matching guard against alias/email collisions and misdirected deletes?**
39. **Do reverse ETL, queue replays, and restores prevent data resurrection?**
40. **When disabling OAuth/SCIM/integrations, are pre-existing copies still tracked?**
41. **Does vendor offboarding cover migration exports, credential revocation, copy cleanup, and retained evidence?**
42. **Are SaaS sandboxes holding production clones masked/restricted and expired?**

### E. Evidence, Testing, and Operations

43. **Does every fact carry an evidence method (OBSERVED/TESTED/DECLARED/INFERRED/UNKNOWN)?**
44. **Are `observed_at`, `last_reviewed`, `review_due`, and an evidence owner recorded?**
45. **Does the data map maintain field contract/schema versions and approval history?**
46. **Are synthetic tests run for actual outbound fields, tenants, destinations, and logs?**
47. **Are negative side effects tested before any SaaS egress?**
48. **Are broad OAuth grants, nested PII, webhook retries, sync resurrection, and unsafe exports tested?**
49. **Are DLP false positives, false negatives, and unscannable cases accounted for?**
50. **Are known unknowns/coverage gaps documented instead of assuming full visibility across vendors?**
51. **Are incident/DSAR runbooks and vendor escalations linked to affected flows/copies?**
52. **Are KPIs tracked for purpose/field/row coverage, copy retention, evidence freshness, and unresolved gaps?**
53. **Do new vendors, new AI features, new fields, and region/contract updates trigger reviews?**
54. **Do map snapshots and retired flows carry independent retention to support historical incidents?**
55. **Are all data map/evidence exports protected as sensitive metadata without raw keys or customer payloads?**

## 43. Summary

A **SaaS data map** is a **purpose and data-flow map spanning application, vendor, account, tenant, region, and copy boundaries**. An app inventory tells you **which SaaS tools are in use**; a complete data map shows **what data enters, how it is transformed, who can access or export it, which recipients receive it, what forms it persists in, for how long, and how it is deleted and reconciled**.

In the **Cloud and SaaS** chapter, start from **business processes and purpose-to-field rules**, map **source/destination flow edges** (APIs, OAuth, webhooks, native connectors, ETL, CSV, email, drive, AI), and attach **classification, tenant/row scope, recipients/subprocessors, geographic handling, effective permissions, copy registries, retention, and deletion**. Keep **OBSERVED/TESTED distinct from DECLARED/INFERRED/UNKNOWN** and track evidence freshness, since third-party-managed SaaS services do not allow direct inspection everywhere.

A SaaS data map cannot protect data by itself if connectors still send **`SELECT *` payloads**, users export contacts unchecked, AI features ingest support notes automatically, or vendor copies outlive retention. Connect the map directly to **source-side minimization, IAM/SSO/OAuth, DLP, contract/recipient reviews, schema drift monitoring, deletion propagation, and restore anti-resurrection**—backed by accountable owners and real tests.

Within **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, the greatest value is being able to **prove and continuously improve sharing and retaining only necessary data, with the right recipients, for valid purposes and timeframes**, even as data traverses CRMs, helpdesks, analytics, AI SaaS, marketplace apps, or backups. Whenever a processing region, recipient copy, or physical deletion remains unverified, record **PARTIAL/UNKNOWN with an owner, evidence gap, and remediation plan** rather than claiming absolute control beyond verified reality.
