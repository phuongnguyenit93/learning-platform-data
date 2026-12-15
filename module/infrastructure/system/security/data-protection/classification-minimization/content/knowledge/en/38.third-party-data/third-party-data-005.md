# Subprocessor copy: governing data copies at subprocessors across the entire lifecycle

## 1. What is a subprocessor copy?

A **subprocessor copy** is a data copy or derived data asset received, stored, replicated, generated, or maintained by a **subprocessor** while performing a processing activity on behalf of a primary processor within a service chain. A copy may be a **database table, attachment file, queue, cache, search index, log, snapshot, backup, extract, AI prompt/output content, or technical support data**; sometimes it is held transiently, and sometimes it outlives the copy at the source.

In the **Third-party** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the objective is to connect **data classification -> purpose and fields required for sharing -> vendor/recipient -> every resulting copy -> retention, access restriction, deletion, and verification**. Sharing one field with a primary vendor does not implicitly authorize every subcontractor to receive the entire record; subprocessor copies require an explicit **purpose, scope, owner, location, and lifecycle**.

**Example:** A booking system sends email addresses and appointment statuses to a customer support SaaS. That SaaS relies on another infrastructure provider to store files, a search service to index tickets, and an email provider to deliver notifications. A single **`support_note`** can appear in the **primary SaaS record, search index, email preview, diagnostic log, vendor backup, and staff exports**. When the source deletes that note, deleting only the SaaS primary database record is insufficient to conclude that the remaining copies were handled properly.

> **Principle:** Never equate **a contract with the primary vendor** with **control over every downstream copy**. You must identify processor relationships, data flows, copy types, access privileges, retention limits, and **evidence boundaries**; never claim "deleted everywhere" based solely on a single DELETE API call or a generic confirmation letter.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **controller/processor/subprocessor, vendor, recipient, independent controller, and infrastructure provider** per specific processing activity.
2. Draw **data-flow graphs and copy lineage** across multiple processing tiers, including logs, caches, AI, backups, exports, and support access.
3. Build a **subprocessor register** capturing data categories, field/row scope, purpose, authority, location, retention, deletion method, evidence, and owner.
4. Design **purpose-to-recipient and purpose-to-field rules**, excluding unnecessary data by default before egress.
5. Assess **onward transfers, changes to the subprocessor chain, nested vendors, and processing locations** without inferring location from a company name.
6. Distinguish **logical deletion outcomes, non-servable states, physical purge, immutable backup expiry, recipient acknowledgment, and UNKNOWN state**.
7. Connect **source deletion/DSAR, retention, incidents, restores, token revocation, key access, and subprocessor offboarding**.
8. Design **YAML/JSON/SQL/Java policy controls**, testing workflows, audit events, and verifiable KPIs.
9. Practice **multi-tenant scenarios** and handle cases where vendor-held data is unobservable.

## 2. Terminology and role boundaries

Not every company selling services to another company acts as a subprocessor for all data. **Roles are determined by the specific activity, purpose, decision-making authority, and actual processing relationship**, subject to applicable agreements and rules. One vendor can play different roles across different activities.

| Role/concept | Practical meaning | What to verify |
| --- | --- | --- |
| **Data controller / decision-maker** | Determines essential purposes and means for the corresponding activity under the applicable framework. | Who approves purpose, field scope, recipient, retention, and responds to individual requests? |
| **Data processor** | Processes data within the scope of instructions/contract for an activity. | Can it independently change purposes or share onward? |
| **Subprocessor** | Party engaged by a processor to participate in processing assigned data. | Authorization chain, task scope, controls, and onward processing. |
| **Independent controller** | Independently determines a separate processing purpose where applicable in practice. | Do not mislabel as a subprocessor to bypass distinct sharing rights/conditions. |
| **Recipient** | An organization, system, or individual receiving/accessing data. | May be a processor, subprocessor, another controller, or end recipient. |
| **Subcontractor without data visibility** | Service provider that does not necessarily access or process personal data. | Effective access, logical processing, encryption/key custody, and contract. |
| **Data copy / derived asset** | Stored/transformed or replicated data entity. | Does it carry identifying data, metadata, separate privileges, and retention? |
| **Onward transfer** | Data moving onward from one recipient to another recipient. | Authority and scope on every edge, not just the first-tier contract. |

**Illustrative distinction:** A cloud object store holding data under a SaaS provider's instructions may act as a subprocessor in that activity; a provider delivering emails directly to end users represents a **data transmission path** whose specific role/conditions require evaluation; an AI platform ingesting tickets to reuse content for its own purposes requires reviewing **role and purpose** scope rather than assuming mere outsourced processing.

### Never treat contract labels as evidence

An agreement may call a vendor a "service provider," yet protection design must rely on **which data flows actually pass through that vendor, which data, which account/service/region/config, and who can read it**. When unclear, mark **ROLE_REVIEW_REQUIRED** and do not grant permissions based on assumptions.

### Never assume all cloud infrastructure sees plaintext—or cannot

An infrastructure provider may store ciphertext, yet **metadata, access logs, key access, runtime processing, and operator privileges** still demand evaluation. Encryption reduces readability; it does not eliminate mapping duties or guarantee residency/retention compliance.

## 3. What is a copy: a persistent entity distinct from a transfer flow

A **data flow** describes the act of transferring, reading, or processing. A **copy** describes an entity that can persist, be queried, restored, or forwarded after the initial flow ends. One flow can spawn multiple copies; one copy can ingest data from multiple flows.

| Type | Example | Track separately? |
| --- | --- | --- |
| **Primary object at processor** | Ticket record and comments. | Yes: data class, owner, retention, delete API. |
| **Subprocessor primary copy** | Ticket attachments in cloud object storage. | Yes: account/bucket, storage location, lifecycle, and delete. |
| **Search/index** | OCR/indexed notes and files. | Yes: derived content, query access, and index cleanup. |
| **Cache/CDN** | Previews/temporary response caches. | Yes: TTL, scope, invalidation, and location if relevant. |
| **Queue/retry/DLQ** | Webhook payload awaiting delivery. | Yes: retries, replay, retention, and encrypted handling. |
| **Logging/observability** | Diagnostic text, request IDs, exception payloads. | Yes: log classification, content limits, retention, and vendor chain. |
| **Backup/DR snapshot** | Immutable snapshots or DR zones. | Yes: expiry, restore policy, key custody, and deletion reconciliation. |
| **Manual/scheduled export** | CSVs, email attachments, dashboard reports. | Yes: exporter, delivery target, link/download status. |
| **Derived data** | AI summaries, embeddings, scores, analytics features. | Yes: input lineage, model/index/prompt data-use, and retention. |
| **Temporary support artifact** | Screenshots/traces sent to vendor support. | Yes: case scope, access window, cleanup evidence. |

A **subprocessor copy** is not necessarily a **byte-for-byte file**. If an AI summarizes a ticket and the summary preserves names, timestamps, symptoms, or addresses, the summary can constitute **derived personal/sensitive data**. If a search index stores tokens enabling person lookup, never ignore it merely because raw JSON is absent.

### Do not count copies solely by disk count

A cluster keeps multiple internal replicas, a snapshot spans underlying chunks, and a vendor replicates across availability zones. Data maps generally track **logical copy groups** with **provider, region, purpose, lifecycle, access, replication policy, and evidence**; you need not guess exact storage blocks. Where proving physical erasure per replica is required, evaluate vendor capabilities and real-world limits.

## 4. Why do subprocessor copies amplify risk?

| Risk source | Example | Impact |
| --- | --- | --- |
| **More recipients** | Ticket travels from app -> SaaS -> AI vendor -> logging service. | More IAM, contractual, and incident boundaries. |
| **Uninventoried copies** | Preview caches, backups, support exports. | Deletion/retention drift between source and downstream. |
| **Purpose creep** | Support data reused for marketing/model training. | Exceeds original activity and usage terms. |
| **Field over-sharing** | Webhook pushes full record even though AI only needs one redacted paragraph. | Increases data category and subject exposure. |
| **Geographic/processing ambiguity** | Primary in region A, logs/support in B. | Flawed residency or transfer assessments. |
| **Retention mismatch** | Source keeps 30 days, diagnostic logs keep 1 year. | Data at subprocessor persists beyond necessity. |
| **Access delegation** | Vendor support admin views plaintext. | Privileged access, insider, and incident risks. |
| **Token/credential sprawl** | Overbroad integration token issued to subprocessor. | Bulk read/export and lateral movement. |
| **Unpropagated deletions** | Processor deletes record while subprocessor index stays. | Inaccurate subject request and retention outcomes. |
| **Restore resurrection** | Old backup restored and events replayed. | Previously deleted data reappears. |
| **No independent evidence** | Only a contract clause saying "secure." | Cannot determine actual copy lifecycle. |

### Two-sided threat model

An attacker can **read data** via privileges/copies, or **corrupt lifecycle integrity** by deleting selectively, delaying purges, restoring stale snapshots, toggling integrations, and re-sharing. Analyze both, alongside **lack of observability** even without malicious intent.

### Aggregate impact

An export of 100 records for one tenant differs dramatically in blast radius from a subprocessor holding 10 million profiles. Weigh **sensitivity × scale × linkability × recipient × duration × access privileges × detectability** rather than ranking risk solely by vendor name.

## 5. Multi-tier processor and subprocessor chains

~~~mermaid
flowchart TD
    SRC[("Source application / data owner")] --> P["Processor A: Support SaaS"]
    P --> S1["Subprocessor B: object storage"]
    P --> S2["Subprocessor C: search/index"]
    P --> S3["Subprocessor D: transactional email"]
    P --> S4["Subprocessor E: AI summarization"]
    S1 --> B1[("File versions + backup")]
    S2 --> B2[("Index + cache + logs")]
    S3 --> B3[("Delivery + diagnostics")]
    S4 --> B4[("Prompts + outputs + derivative index")]
    S4 -. "If enabled/used" .-> F["Additional downstream recipient/subprocessor"]
    P --> EXP["Export to external recipient"]
    SRC --> MAP[("Versioned recipient and copy map")]
    P -. "Contract/config/evidence" .-> MAP
    S1 -. "Storage/deletion evidence" .-> MAP
    S2 -. "Index retention evidence" .-> MAP
    S3 -. "Messaging retention evidence" .-> MAP
    S4 -. "AI data-use evidence" .-> MAP
~~~

### Two graphs must connect

1. **Recipient/role graph:** who processes on behalf of whom, for which activity, under what authority and onward recipients.
2. **Data copy/lineage graph:** which field/record classes spawn which copies, in which accounts/regions, producing which derivatives, with which retention/deletion paths.

Having only a subprocessor list on a vendor's website still leaves unknown **whether each subprocessor is active for your tenant/plan/feature** or **which exact fields reach them**. Having only a bucket list leaves unknown **the controlling entity and contract** for each bucket. Connect both graphs.

### One subprocessor can handle multiple purposes

Cloud storage may hold **ticket attachments**, **marketing exports**, and **audit logs**, each carrying distinct **classification, purpose, keys, ACLs, and retention**. Never slap a global attribute `vendor.retention=30d` across all copies.

## 6. Trust boundary model for onward processing

**Processor A** may be instructed to handle support requests without having authority to forward the entire customer DB to **Subprocessor E** for model training. Data transfer rights must bind to **purpose, fields, row scope, recipient, location, and processing mode**.

~~~text
Approved activity:
  support_ticket_summary
    source field: redacted issue description
    scope: active case assigned to approved support workflow
    recipient: approved AI service/tenant
    purpose: summary for current support case
    onward use: no unrelated reuse without separate approval

Not implied by this approval:
  entire customer profile
  raw ID/passport/payment fields
  all tickets of all tenants
  marketing analytics on unrelated purposes
  unlimited vendor training use
  indefinite diagnostic storage
~~~

### Data minimization must happen before every egress

It is not enough for **source -> Processor A** to return 5 fields if **A -> Subprocessor E** forwards **the full ticket, attachments, and customer profile**. Every edge needs a **purpose-to-field allowlist or agreed processing limit**, and **schema drift/feature toggles** must trigger reviews. If the processor is a closed-box SaaS, enforcement often rests on account configurations/contracts/vendor controls rather than your code; record **the exact observation level**.

### Processing region is part of scope

A subprocessor's headquarters country does not prove where **primary storage, runtime processing, support access, logs, replicas, or backups** reside. Location facts must be tracked **per copy/activity**; missing facts must remain **UNKNOWN**, never copied blindly from the primary processor's region.

## 7. Data classification governs copy constraints

Depending on your organization's taxonomy, use **Public / Internal / Confidential / Restricted** or equivalent labels. Labels follow **data and derived outputs**, not merely table/source names.

| Reference label | Examples | Handling for subprocessor copies |
| --- | --- | --- |
| **Public** | Publicly approved documentation. | Still requires license/integrity/retention if applicable; fewer privacy restrictions. |
| **Internal** | Workflow metadata, non-sensitive configs. | Scoped recipients, access controls, and approved storage. |
| **Confidential** | Contacts, orders/addresses, support tickets, employee info. | Field/row minimization, encryption/IAM, recipient contracts, audits, deletion paths. |
| **Restricted** | Identity documents, authentication secrets, payment/health/security secrets. | Prefer excluding from transfers; strict review, access/key isolation, explicit approval, and alternatives. |
| **Unknown / unlabeled** | New custom fields, free text, attachments, JSON blobs. | Never default to Public; hold/review or exclude before onward sharing. |

### Label inheritance and derived artifacts

A daily ticket-count report carries lower risk than raw tickets, yet **small-cell counts, rare cohorts, and query differencing** can still expose individuals. An AI summary is not automatically downgraded just because it is short. Evaluate labels by **content, linkability, cohort size, recipients, and impact** — not format alone.

### Secrets

Never send **passwords, private keys, raw API tokens, session cookies, credentials, or signing material** to subprocessors simply because they sit on the object. Secrets belong in **vaults, key-scoped access, and test-only alternatives**; if service-to-service delegation is needed, use **purpose-scoped workload identities/credentials**, never secrets pasted into support notes or webhooks.

## 8. Purpose-to-recipient and purpose-to-field matrix

Suppose an ordering app uses a support ticket SaaS. The table below is an **illustrative design**, not a claim that specific vendors implement these exact flows.

| Purpose | Processor -> subprocessor | Required to send | Exclude from request when unnecessary |
| --- | --- | --- | --- |
| **Store support attachment** | Helpdesk -> cloud object storage. | Approved file bytes, scoped `file_ref`, tenant access metadata. | Full customer profile, auth tokens, unrelated attachments. |
| **Index ticket search** | Helpdesk -> search service. | Authorized text/fields post-redaction, ACL refs. | Passwords, payment refs, hidden notes, and deleted records. |
| **Send ticket notification** | Helpdesk -> email provider. | Approved recipient, template ref, minimal variables. | Full chat history, raw identity documents, internal admin notes. |
| **Summarize open ticket** | Helpdesk -> AI service. | Redacted task-specific text, safe `case_ref`. | Direct identifiers, other tenants' tickets, unrelated files. |
| **Security diagnostics** | Helpdesk -> logging vendor. | Event code, opaque ref, timing/category. | Full request body, tokens, raw SQL, attachment content. |
| **Disaster recovery** | Storage -> DR/backup provider. | Scoped encrypted copy and recovery metadata. | Extra unrelated datasets/snapshots beyond recovery needs. |
| **Partner report** | Processor -> external recipient. | Approved aggregate/report subset. | Customer-level identifiers, rare small cohorts. |

**Permission conditions** must be verified per real activity: a recipient approved for **transactional email** is not implicitly permitted to reuse that contact for **marketing**. Having an **AI summarization** capability does not authorize enabling it on all tickets or feeding prompts into out-of-scope model training.

### Field-level decisions

For sensitive fields, record one of: **REQUIRED / CONDITIONAL / TRANSFORM_BEFORE_TRANSFER / PROHIBITED / UNKNOWN**. Every `CONDITIONAL` entry requires explicit **actor, purpose, tenant, event, recipient, and retention** criteria plus verifiable enforcement/evidence — never vague phrases like "when needed" that cannot be tested.

## 9. Discovery: finding subprocessors actually involved

Published vendor/subprocessor lists are a **starting point**, not proof that every listed party received a given tenant's data or that no unlisted party exists in the system. Real scope varies by **service tier, region, feature flag, API connector, plan, account, and time**.

| Discovery source | What can be gathered | What it does not prove alone |
| --- | --- | --- |
| **Contract/DPA and subprocessor list** | Identities, expected roles, service categories, notice mechanisms. | That specific records/fields actually traversed them. |
| **Subprocessor change notices** | New parties, location shifts, or processing functions. | Whether the active feature is enabled on your account. |
| **Vendor account settings** | AI toggles, backup regions, integrations, and retention configs. | Every internal vendor diagnostic copy. |
| **Connector/API inventory** | Endpoints, scopes, workloads, and job schedules. | Offline downloaded files or vendor onward transfers. |
| **Egress/network telemetry** | Destinations observed along managed network paths. | Out-of-band cloud-to-cloud transfers; encrypted payload contents. |
| **Vendor audit logs** | Exports, user/admin access, sharing events depending on service. | All background processor actions and back-end copies. |
| **Storage/backup metadata** | Buckets, snapshots, object versions, lifecycles. | Copies across other vendor-managed systems. |
| **Privacy/security questionnaires** | Vendor declarations on retention, access, and subprocessors. | Actual runtime enforcement or unverified account state. |
| **Procurement/billing** | Shadow SaaS or newly purchased add-on features. | Exact data categories or volumes traversing the service. |
| **Incident/DSAR cases** | Previously missed historical copies. | Future copies after subsequent system changes. |

### Classifying findings

1. **KNOWN_ACTIVE:** configurations or traffic/evidence indicate the subprocessor participates in the activity under review.
2. **KNOWN_POTENTIAL:** disclosed by the vendor or provisioned permissions exist, without active transfer evidence in scope.
3. **DECLARED:** vendor/owner asserted a fact with source/date, not directly tested.
4. **UNKNOWN:** reliable facts on role, region, retention, copies, or service are missing.
5. **RETIRED:** active flow stopped, though copies may linger under retention/backups.

Never count **KNOWN_POTENTIAL** as "all records were transferred," nor equate **no logs** with "no copies exist." Where subprocessors run entirely on vendor-managed infrastructure, evidence may consist solely of contracts and audit reports; clearly record confidence levels rather than fabricating telemetry.

## 10. Contracts and governance: delegated processing authority

Processing across subprocessors requires **an explicit chain of accountability and obligations** per activity. Exact legal wording, duties, and change-acceptance criteria depend on the applicable framework; technical documentation does not replace legal counsel or enforce identical obligations across jurisdictions.

### Clauses requiring cross-functional review

| Topic | Question to verify | Impact on copies |
| --- | --- | --- |
| **Authorization to engage** | Is the processor permitted to use this subprocessor for the stated activity? | Do not open flows without approval/conditions. |
| **Purpose/instructions** | What exact task may the recipient perform? | Prevents reuse for marketing, product analytics, or out-of-scope AI training. |
| **Categories and scope** | Which subjects, fields, volumes, and regions? | Restrict data immediately at each subprocessor boundary. |
| **Equivalent safeguards** | Does the recipient hold commensurate security/data protection duties? | IAM, encryption, logging, incidents, retention, and deletion. |
| **Onward chain** | May the subprocessor engage further subcontractors, and under what conditions? | Map nested chains and notice/change reviews. |
| **Subprocessor changes** | Notice period, objection rights, and cutover rules? | Do not accept new vendors silently because a webpage changed. |
| **Geography/transfers** | Where may processing, backups, and support occur? | Record per-type locations, bases, and controls requiring review. |
| **Confidentiality/access** | Which employees/contractors can view plaintext? | Roles, JIT, and support session audits. |
| **Security/incidents** | Detection, breach notification, evidence help, timelines? | Supports scoping affected copies and response. |
| **Data subject support** | How are access, correction, restriction, deletion, or portability handled? | Requires per-subprocessor mapping and target outcomes. |
| **Return/deletion/termination** | Post-termination deletion/return and backup expiry? | Offboarding cannot stop at token revocation. |
| **Audit/assurance** | Are audit reports, audit rights, or config/retention evidence available? | When runtime is unobservable, capture dated/scoped vendor evidence. |

### Contractual evidence differs from execution evidence

Contract text stating **"delete within the contractual period"** establishes an obligation; reporting a target as deleted requires **target identity, timestamp, method, acknowledgment, and limitations**. A vendor audit report may verify general process design/operations without proving **a specific `subject_id` was purged from backups**.

### Registering dispute accountability

A common failure happens when **the processor says the subprocessor must delete**, the subprocessor accepts instructions only from the processor, and the data owner lacks API credentials to invoke it directly. Runbooks must name **the contractual escalation owner, technical executor, evidence collector, SLA, fallback, and contacts** before a DSAR or incident strikes.

## 11. Data flow edges: what must each transfer declare?

For every **Processor A -> Subprocessor B** link, the map needs a **`flow_ref`** tied to a concrete activity. Never collapse everything into `"Support SaaS uses cloud providers"` and call it done.

| Attribute | Illustrative example | Check |
| --- | --- | --- |
| **source/destination** | `helpdesk_workspace_01 -> ai_summary_tenant_02` | Are account/service identities exact? |
| **purpose_ref** | `summarize_current_support_case` | Are authority and conditions currently active? |
| **data subjects** | Approved tenant customers | Which tenants/subjects are excluded? |
| **fields/categories** | Redacted `issue_description`, `case_ref` | Any nested objects, attachments, or raw notes? |
| **transform** | Drop direct contact IDs, swap references | Applied before or after sending? |
| **channel** | API/TLS, cloud event, vendor internal integration | Who holds credentials and privileges? |
| **flow direction** | A -> B (never assume B -> A doesn't exist) | Any return responses, logs, or feedback traffic? |
| **frequency/volume** | Per-case on approved trigger | Any bulk retries or async replays? |
| **recipient role** | Subprocessor within approved activity | Are contract and chain reviewed? |
| **processing location** | Verified account region + known unknowns | Where are logs, DR, and support? |
| **copy creation** | Prompts, outputs, logs, embeddings | Are copy registry and TTL defined? |
| **retention/deletion** | Delete API, vendor expiry, restore guard | Do source deletions propagate? |
| **evidence and owner** | TESTED config, dated vendor declaration | Missing facts? When is review due? |

### One flow can create bidirectional data

When an AI API receives a prompt and returns a summary, separate **input content sent** from **generated output returned**; the subprocessor may retain prompts/logs while the processor stores summaries and caches. Never treat a `"200 OK"` response as proof the input vanished from the vendor.

### Event data requires checking retries and dead-letter queues

If a webhook fails and retries 12 times, multiple attempts do not automatically create 12 **logical copies**, yet **queues/DLQs, diagnostic logs, and downstream deduplication stores** may retain payloads. Maps should distinguish **transfer attempts, accepted messages, stored logical assets, and actually delivered/replayed copies**.

## 12. Subprocessor copy register: minimum structure

A **`copy_ref`** represents a copy group or logical artifact sharing a uniform lifecycle inside a recipient/service scope. Raw and derived copies with different privileges or retention schedules need separate entries.

| Field | Purpose |
| --- | --- |
| **copy_ref / version** | Stable ID, version, and parent copy/flow lineage. |
| **processor_ref / subprocessor_ref** | Identified legal entity/service and account/workspace. |
| **source_asset_ref** | Origin of data, without copying raw records into the register. |
| **parent_flow_ref** | Transfer/copy activity that created the copy. |
| **processing_purpose_ref** | Why the copy was created and used. |
| **subject_scope / tenant_scope** | Permitted data cohort/case/tenant; actual volumes/limits. |
| **categories/classification** | Direct ID, free text, audit metadata, Restricted, etc. |
| **transformation/derived_state** | Raw, redacted, pseudonymous, aggregate, embedding, log. |
| **storage/service/location** | Primary/DR/diagnostic regions/refs, marked `UNKNOWN` when absent. |
| **access and encryption** | Roles, plaintext/ciphertext status, key custody, reader capabilities. |
| **copy_type** | Primary record, backup, index, cache, export, log, AI prompt/output. |
| **creation_trigger/observed_at** | Creation reason, timestamp, and timing evidence. |
| **retention_ref** | Trigger and schedule per purpose/copy, plus hold handling. |
| **deletion_method_ref** | API, expiry, vendor support ticket, key-disabling, manual follow-up. |
| **last_outcome/state** | Managed delete/readback/accepted/pending/unknown; no overclaiming. |
| **evidence_ref/method** | Runtime, tested, contract declaration, support confirmation. |
| **owner/review_due** | Person accountable for reviewing changes. |

### Why track child copies?

For instance, a ticket attachment at Subprocessor B generates an **original blob**, **thumbnail preview**, **OCR search text**, and **backup version**. If deleting the original succeeds while the thumbnail or search index survives, register **child copies** or distinct copy-group metadata for artifacts with differing lifecycles. Sharing a `file_ref` never proves every derivative disappeared.

### Inventory data itself requires protection

A copy register can expose **tenants, customers, vendors, storage locations, support cases, and system topology**. Enforce **opaque IDs, restricted lineage maps, encryption, access reviews, and audits**; avoid storing customer emails or phones directly in registers for convenience.

## 13. Copy types by lifecycle

| Copy | Creation trigger | Independence from source | Deletion questions to answer |
| --- | --- | --- | --- |
| **Stored object** | Upload/write API. | Persists until delete/TTL. | Deletes active object and which versions? |
| **Metadata database** | Resource create/update. | Small values can still identify individuals. | Does deletion cascade to comments/refs? |
| **Replica** | Sync/replication. | Follows cluster lifecycle with lag. | Does replica apply tombstones or support independent restores? |
| **Cache/CDN** | Read-through/preview/distribution. | Driven by TTL/invalidation, rarely instant purge. | What are CDN purge keys, edge expiry, and response caching? |
| **Search/vector index** | Tokenization/embedding/index build. | Often lags behind source deletion. | Index updates/tombstones, derived vector lifecycle? |
| **Logging/monitoring** | Request/error/trace/operation. | Retention usually differs from business tables. | Are raw payloads captured and who can query them? |
| **Queue/DLQ** | Async delivery, retries. | Can replay after source deletion. | Message TTL, replay guards, and DLQ cleanup? |
| **Backup/PITR** | Snapshots/WAL/DR replication. | Often immutable until expiry. | Expiry window, restore guards, and key availability? |
| **Manual export** | User download, file share, support case. | Often escapes technical control. | Owner, recipient follow-up, unknown offline copies? |
| **AI derived asset** | Prompts, summaries, embeddings, feedback. | Derivatives may carry separate purposes. | Data-use settings, retention, reindex/model artifact review? |

### Distinguish logical deletion from physical purge

- **Access revoked:** users/tokens can no longer read, though stored data remains.
- **Processing restricted:** data remains stored but barred from prior purposes.
- **Soft-deleted/nonservable:** hidden from APIs/UI, potentially sitting in a recycle bin.
- **Purge requested/accepted:** vendor received the command, execution unproven.
- **Managed active copy deletion verified:** target confirmed absent via supported authorized APIs.
- **Backup expiry pending:** backup remains under access limits with restore guards.
- **Physical purge attested:** vendor supplied scoped evidence/statement on purge scope; record confidence level.
- **UNKNOWN/external pending:** unverified or outside direct technical control offline.

Never collapse all of these into a single Boolean `deleted=true`.

## 14. Diagnostic logs and observability at subprocessors

A system sending only `customer_ref` to an API may still accidentally capture full **HTTP request/response bodies** in application gateways, exception loggers, APMs, trace collectors, or subprocessor support tooling. Logs carry distinct retention periods, readers, and locations compared to business tables.

### Commonly leaked data

- Raw `Authorization` headers, refresh tokens, API keys, session cookies.
- Emails, phone numbers, account/customer IDs, addresses, case notes.
- SQL statements containing literals, stack traces serializing full objects.
- File URLs/signed URLs, attachment previews, input/output prompts.
- Verbose error messages and debugging screenshots.
- Query parameters, user-agent/IP pairs, or actor/tenant correlations identifying individuals.

### Designing safe diagnostics

| Investigation need | Log safely | Avoid logging by default |
| --- | --- | --- |
| **Request failed** | Event code, service, `correlation_ref`, status class. | Full payload, auth headers, real contacts. |
| **Unauthorized read** | Principal/`workload_ref`, policy outcome, object category. | Raw target values or arbitrary user-supplied IDs in broad logs. |
| **Latency spike** | Duration histogram, endpoint class, size band. | Raw SQL binds or response bodies. |
| **AI call error** | Model/service ref, safe token-count band, error code. | Full ticket prompt, secrets/attachments. |
| **Storage failure** | `copy_ref`, operation, provider response category. | Signed download URLs, full bucket credentials. |

### Do not wait until SIEM ingestion to scrub excess data

If a subprocessor ships raw payloads to a queue before SIEM redaction, a copy already entered the pipeline. Enforce **source/framework/gateway log minimization**, **structured allowlists**, no raw exception object serialization, restricted privileges, and tight TTLs at every hop. If a vendor cannot disable raw logging, document the gap and strip fields upstream at the processor.

## 15. AI subprocessors: prompts, outputs, embeddings, and secondary use

When a SaaS uses an AI service to summarize support tickets, the subprocessor may handle **prompts, user content, retrieved context, logs, embeddings, generated summaries, or feedback**. "Not storing full text in the business DB" does not prove those artifacts do not exist.

### AI copy matrix

| Asset | Source | Risk | What to verify |
| --- | --- | --- | --- |
| **Prompt content** | Ticket body/attachments, tool outputs. | Direct PII, cross-tenant context, secrets. | Redact/truncate/minimize before input; recipient config. |
| **Model output** | Summary/decision/recommendation. | Can retain or imply sensitive details. | Classification, retention, human review for high impact. |
| **Embeddings/vector index** | Text chunks/search/RAG. | Membership/linkage and retrieval leaks. | Per-tenant/document ACLs, reindex/delete behavior. |
| **Inference telemetry** | Request counts, token usage, error details. | Source IDs or prompts/responses logged. | Zero raw content logging or strict contract-backed retention. |
| **Evaluation/feedback data** | Human ratings, prompt-output samples. | Secondary data reuse. | Purpose, opt-in/terms/account settings, expiry. |
| **Training/artifacts (if applicable)** | Inputs/outputs under specific terms. | Hard-to-reverse learning/reuse. | Contract/plan/data-use options, vendor evidence, mitigations. |

### Never guess vendor policies

A single vendor, model, tier, or region may offer different retention and training defaults that evolve over time. Record **product tier, account settings, feature state, documentation date, and reviewer** — never assert an AI provider **does** or **does not** train on data without verification.

### AI outputs are purpose-bound copies, not inherently harmless

If a summary states a customer has a medical condition or financial hardship, it remains sensitive even without a name. Combining it with `case_ref`, timestamps, workspace ACLs, or ticket search can identify the person. Apply **same-purpose access, masking/minimization, retention, and deletion lineage**.

### When model artifacts lack per-record delete APIs

Never claim "deleted training data from the model" if the vendor only deleted stored prompts. Separate **input storage deletion, log expiry, vector index removal, training-use restrictions, and model artifact handling**; where granular deletion/observation is impossible, escalate under contract/risk governance and report **PARTIAL/UNKNOWN**.

## 16. Geography, data residency, and onward transfers

A vendor claiming data **"is stored in one country/region"** often refers only to **primary business storage**. Infrastructure for **DR, telemetry, CDNs, support access, model inference, messaging services, and downstream subprocessors** may process data elsewhere.

| Location dimension | Example | Desired evidence |
| --- | --- | --- |
| **Primary storage** | Processor-selected account region. | Account config, scoped vendor statement/contract. |
| **Backup/DR** | Secondary region/zone. | Replication/backup plan and lifecycle details. |
| **Compute/runtime** | Inference/search engine executing elsewhere. | Feature-specific regional processing evidence. |
| **Logging/diagnostics** | Global or foreign observability vendor. | Log retention/location statement or `UNKNOWN`. |
| **Support/admin access** | Support engineers connecting remotely. | JIT access/location policies/audits where available. |
| **Subprocessor onward services** | Nested messaging, indexing, or storage providers. | Approved recipient chain/regions and data categories. |
| **External exports** | Customer admin downloads CSV elsewhere. | Sharing/recipient manifests and download audits. |

### Residency is more than a country code

Record **`copy_ref` -> processing/storage/access location facts**, tagged **OBSERVED / DECLARED / UNKNOWN**. Never infer storage location from vendor headquarters or assume encryption resolves all cross-border rules. Exact legal obligations depend on **data subjects, roles, jurisdictions, transfer types, and safeguards**.

### One flow can span multiple locations

For instance, **`contact_email`** stored in Processor A (region X) may pass to an email subprocessor in region Y, back up under vendor policy in Z, and be read by recipients elsewhere. A single `vendor.region=X` field fails to capture reality. Track **copy groups and flow locations** factually, never filling `UNKNOWN` with X.

## 17. Retention at subprocessors: multiple schedules coexist

A business record's retention at a primary processor may be shorter than **logs, caches, backups, legal/incident evidence, retry queues, or exports** at subprocessors. The goal is not forcing identical TTLs on every copy, but ensuring **every schedule has a purpose/trigger/owner, access limits, and post-expiry disposition**.

| Copy | Start trigger | End trigger to examine | Notes |
| --- | --- | --- | --- |
| **Primary business copy** | API create/upload. | Business purpose ends or policy/decision takes effect. | Soft deletes, recycle bins, dependent rows. |
| **Search/index** | Index build/update. | Source delete/expiry, reindex, or index TTL. | Propagation lag; tombstones must propagate. |
| **Cache/CDN** | Response/preview cached. | TTL/invalidation/purge. | Edge copies may lag deletion. |
| **Queue/DLQ** | Message enqueued/retried. | Ack, dead-letter expiry, replay policy. | Stale messages must not recreate deleted records. |
| **Diagnostic log** | Request/error/telemetry event. | Security/operations retention schedule. | Avoid raw content; rarely supports per-subject deletion. |
| **Backup/DR** | Snapshot/replication. | Recovery window/immutable expiry/hold. | Restore guards require current deletion ledger. |
| **Support artifact** | Vendor handles case. | Case closure + policy-backed timeframe. | Screenshots/log samples can hold PII. |
| **External CSV/export** | User/download/job. | Purpose end/expiry, recipient cleanup. | Offline copies may escape technical control. |
| **AI prompt/output/index** | Inference, feedback, training if applicable. | Data-use/retention settings and processing decisions. | Model artifacts differ from stored prompts. |

### Never default to "keep until account deleted"

An integration can outlive short campaigns by years. Record-level retention or **minimize-to-aggregate** is often preferable to account-wide indefinite retention. If an API lacks field/row TTLs, evaluate **dropping fields pre-upload, splitting by purpose, scheduled API deletion, or changing services**; log technical gaps and residual risk.

### Real retention vs vendor assertions

`Policy_configured` differs from `last_purge_executed`, `backup_expiry_acknowledged`, and `physical_purge_verified`. Copy registers should track **`policy_ref`, `effective_at`, `last_verified_at`, observed/configured state, `next_due`, hold state, and `evidence_ref`**. A DPA clause alone never proves specific items expired.

## 18. Data deletion across the subprocessor chain

Deleting at the source or processor does not erase **downstream** copies. A deletion request requires building a **target manifest** from the copy graph and executing across parties in the chain according to their authority.

~~~mermaid
flowchart TD
    E["Verified retention/deletion decision"] --> S["Scope: subject, tenant, activity, purpose, hold"]
    S --> MAP["Copy graph and processing recipient register"]
    MAP --> M[("Versioned deletion target manifest")]
    M --> P["Processor primary / attachments"]
    M --> I["Subprocessor index/cache"]
    M --> Q["Subprocessor queue/DLQ"]
    M --> A["AI prompts/outputs/vector index"]
    M --> B["Backup/DR and restore restrictions"]
    M --> X["External recipients and exports"]
    P --> L[("Per-target outcome ledger")]
    I --> L
    Q --> L
    A --> L
    B --> L
    X --> L
    L --> R{"Required targets reconciled?"}
    R -- "No" --> U["Pending, valid hold, vendor escalation or UNKNOWN"]
    R -- "Yes" --> D["Scoped disposition with evidence and limits"]
~~~

### 11-step workflow

1. **Verify decision:** subject/tenant, action, legal/contract scope, identity, and related purposes.
2. **Trace processing:** source records -> processor flows -> subprocessor copies -> nested recipients.
3. **Check holds/retention** per copy; preserving for a valid legal basis does not grant ongoing processing rights.
4. **Build immutable manifest** recording `copy_ref`, vendor account, record/opaque target, version, action, deadline, and owner.
5. **Halt new copy creation:** disable future unauthorized syncs, exports, or processing.
6. **Execute scoped delete/restrict/purge** via API/UI/contract without overly broad destructive commands lacking authorization.
7. **Capture outcomes**, distinguishing HTTP accepted, logical non-servable, active-copy verified, and backup expiry.
8. **Track downstream subprocessor acknowledgments** via the processor when direct access is absent.
9. **Block stale queues/CDC/restores** from recreating expired records or derived indexes.
10. **Escalate pending/unknown targets** and determine risk-appropriate compensating actions.
11. **Report scoped statuses**, evidence methods, limitations, and follow-up due dates.

### API evidence does not cover everywhere

An API returning **204 No Content** proves the DELETE endpoint acted under the vendor's semantics; it does not prove **backups, audit logs, replicas, search indexes, external downloads, or model artifacts** were physically purged. Verify **copy-specifically** or record **DECLARED/UNKNOWN** with reasons.

### Legal holds must stay bounded

When a copy must be preserved under a valid requirement, separate **restriction/access revocation, retention under hold, release review, and future expiry**. A hold flag lacking owner/expiry reviews causes over-retention and never authorizes marketing, analytics, or training reuse.

## 19. DSARs and data subject requests

Workflows for **access, correction, restriction, portability, or deletion** may require locating data inside subprocessors. Actual rights, exemptions, and deadlines depend on applicable laws, contracts, and processing activities; never assume every processor accepts direct individual requests or offers full-export APIs.

### Authoritative identity mapping

One customer may appear under **`customer_ref` at source, `contact_id` in SaaS, `object_ref` in storage, `message_ref` in email, `ticket_ref` in AI apps, and `profile_ref` in search**. Avoid matching solely by email string where **aliases, email changes, shared inboxes, address reuse, or tenant collisions** exist.

| Mapping attribute | Why it is needed |
| --- | --- |
| **source_subject_ref** | Verified opaque identity at the source system. |
| **processor_record_ref** | Record ID within the exact processor tenant/workspace. |
| **subprocessor_target_ref** | Downstream target ID or copy group requiring action. |
| **source/destination tenant_scope** | Prevents accidentally deleting colliding IDs across accounts. |
| **mapping_method/confidence** | API creation receipt, trusted join, reviewed manual match. |
| **data category/purpose** | Scopes records/copies precisely per activity. |
| **last_sync/version** | Detects stale mappings and merged/split records. |
| **access/retention** | Mappings can re-identify subjects and require protection. |

### Workflow when identity mapping is uncertain

If lookup finds **two `contact_id` values sharing an email**, never blindly call DELETE on both. Mark **AMBIGUOUS**, halt destructive execution, verify against trusted source/account references, and review. Keep the case pending in the ledger — ambiguous records must never be marked "completed" via fuzzy matching.

### Varying data access mechanisms

A subprocessor may lack per-subject queries and only support tenant/copy-group deletion or natural expiry. Evaluate **technical feasibility, proportionality, holds, processor assistance, and constraints**; choose safe operational alternatives without wiping an entire shared multi-tenant bucket.

## 20. Preventing data resurrection on restore, replay, and resync

A customer deleted at the primary processor at T2 can be recreated if **a T1 backup, a T0 queued message, or a T1 ETL snapshot** restores or replays. This is a severe lifecycle failure even when earlier DELETE API calls succeeded.

### Independent current-state principle

**Current deletion/retention decisions** must reside in a trusted store that does not roll back alongside an old subprocessor backup. Upon restore, the system must **read current watermarks/decisions, apply restrictions, purge invalidated records, rebuild indexes, and only then resume serving/egress**.

~~~mermaid
sequenceDiagram
    participant O as Data owner / approved decision
    participant L as Protected current deletion ledger
    participant P as Processor
    participant S as Subprocessor storage/index
    participant R as Recovery process
    O->>L: Record scoped deletion decision v5
    L->>P: Authorized target manifest
    P->>S: Delete/restrict affected current copies
    S-->>P: Scoped outcome and pending backup expiry
    R->>S: Restore historical snapshot from v3
    R->>L: Fetch current decisions and watermarks
    L-->>R: Subject/tenant/purpose restrictions v5
    R->>S: Reconcile expired/deleted records and derived copies
    R->>R: Validate no stale replay or external egress
    R-->>P: Restore allowed only after scoped verification
~~~

### Idempotent commands and version guards

Deletions require an **idempotency key** over **`decision_ref + target_ref + version`**, never email alone. Delayed CREATE/UPDATE events carrying older versions must be rejected once a tombstone or newer decision exists. Consumers must also verify **tenant and processing-purpose scope** at execution time rather than trusting stale self-asserted approval flags.

### Immutable backups need not break architecture for "instant deletion"

When a subprocessor holds immutable recovery copies lacking per-record deletion, apply **restricted recoverability, expiry windows, and restore guards** as governed by obligations and contracts. Record **`BACKUP_EXPIRY_PENDING`**, not physical purge. Crypto-erasure helps only after verifying **key scoping spares needed records, no extra key copies remain, and ciphertext/backup architectures support it**; deleting a shared key can wreck legitimate business records.

## 21. Subprocessor chain changes: onboarding and notices

Vendors can add/remove subprocessors, switch regions, turn on AI features, swap logging providers, or change cloud services without your application deploying a single line of code. **Change monitoring** must track both contracts and account configurations.

| Trigger | Impact | Action |
| --- | --- | --- |
| **New subprocessor** | New recipient/contract/location/copies. | Review purpose, data categories, authority, security, and deletion. |
| **Service region change** | Residency, cross-border, backup/support scope shifts. | Re-evaluate location facts and approved transfer controls. |
| **AI feature enabled** | Prompts, outputs, embeddings/logs may emerge. | Map new flows/copies and review data-use/retention. |
| **Diagnostic settings changed** | Raw payloads may enter logs. | Test configs, gather vendor evidence, minimize logs. |
| **New API/webhook integration** | New recipient or wider data contract. | Enforce field/row allowlists, recipient authorization, tests. |
| **Subprocessor retired** | Access stops while data/backups may remain. | Track lifecycle state `RETIRED_PENDING_COPY_CLEANUP`. |
| **Contract/subprocessor list update** | New terms/notice/objection windows. | Owner review, approval/versioning, response deadlines. |
| **New export/recovery feature** | New copy types and destinations. | Update register, retention, and restore controls. |

### Never let vendor changes slip silently

A public changelog or email notice might announce a global vendor update. Determine **actual enabled features, tenants/plans/regions, copy impacts, whether historical data migrated, and deadlines**. If a pre-use decision is needed, set **`PENDING_REVIEW/RESTRICTED`** on affected flows instead of assuming legacy contracts grant blank check approval.

### Versioning

Give every copy/recipient edge **`effective_from`, `version`, `supersedes_ref`, `approver_ref`, evidence date, and `review_due`**. When a flow stops, retain sufficient metadata history for incidents/DSARs per metadata retention policies; never delete historical rows and blind yourself to last year's exports.

## 22. IAM, encryption, and plaintext access

Subprocessor copies need protection across the **data plane, control plane, key plane, and human support plane**. Encryption at rest mitigates only slice of risk if subprocessor services hold decrypt grants and support admins view plaintext.

| Control | Purpose | Required evidence |
| --- | --- | --- |
| **Tenant-scoped identity** | Prevent Tenant A from reading Tenant B records. | Effective access tests, role/account mappings. |
| **Field/object restrictions** | Expose fields strictly to needed APIs/workers. | Permissions/configs and outbound contract tests. |
| **Workload-scoped credentials** | Prevent bulk database exports. | Token scopes, owners, rotation/revocation states. |
| **TLS and endpoint verification** | Prevent misdelivery or wire eavesdropping. | Configurations and destination identity tests. |
| **Encryption at rest** | Limit out-of-band storage access. | Key custody, policies, encryption coverage. |
| **KMS grant and rotation controls** | Block decryption outside approved workflows. | Key usage metadata, grant logs, rotation/restore plans. |
| **Support access JIT** | Operators view only with active case/time window. | Cases, approvals, session/access events. |
| **Export/share controls** | Curb offline copies and secondary recipients. | Download/export audits, link ACLs, TTLs. |
| **Security monitoring** | Detect access/exports, permission drift, collector drops. | Coverage matrices, alerts, and response SLAs. |
| **Subprocessor chain review** | Govern onward data usage. | Versioned contract and account/service evidence. |

### Token revocation does not delete stored copies

Revoking an OAuth grant stops subsequent platform access yet leaves downloaded CSVs, saved prompts, and backups untouched. Offboarding requires **revoke + stop sync + scoped copy deletion/expiry + recipient follow-up**.

### Field-level encryption and key possession

When a subprocessor holds ciphertext without decryption capability, risk differs from plaintext processing. Still assess **metadata, key access, availability, backups, ciphertext correlation, and algorithm/nonce lifecycles**. If a subprocessor processes content (search/summarization/email), runtime plaintext access typically exists; never claim "end-to-end encrypted" if the architecture breaks that guarantee.

## 23. DLP and egress controls across multiple providers

Data Loss Prevention (DLP), API gateways, content scanners, CASBs/SSPMs, or egress proxies provide useful guardrails, yet **no tool automatically sees every cloud-to-cloud flow**, especially vendor-internal copies.

| Channel | Available control points | Blind spots |
| --- | --- | --- |
| **Application REST/Webhook** | Source-side projections, recipient allowlists, schema contract tests. | Unobservable internal onward vendor calls. |
| **SaaS exports** | Role caps, export approvals, logging, DLP where supported. | Offline CSV downloads and screenshots. |
| **Email notifications** | Template variable allowlists, attachment scanners, recipient checks. | Sent mailboxes and local recipient copies. |
| **Cloud drives/share links** | ACLs, guest limits, link expiries, and classifications. | Downloads prior to revocation and duplicated files. |
| **AI APIs** | Pre-send redaction, prompt templating, trusted tool output filters. | Vendor logging, secondary reuse, derived artifacts. |
| **CDC/ETL/reverse ETL** | Field/row contracts, authn, tombstone guards. | Silent full-sync/config drift or old queues. |
| **Vendor support diagnostics** | Restricted support bundles, synthetic/truncated evidence. | Undisclosed internal subprocessor tooling. |

### Field minimization before release

A DLP scanner can miss PII inside **free text, encoded bytes, scanned PDFs, or nested JSON**. Never use scanners as an excuse to emit full payloads. Combine **purpose-specific DTOs/projections**, **reject unknown fields**, and **restricted copy/recipient controls**; treat DLP as a safety net against unintended leaks.

### What need not be sent should not be sent

A subprocessor performing **spam filtering on transactional emails** may need message content stripped of unrelated fields, never full customer profiles. A **file storage** vendor rarely needs a linked customer profile and note history table. Separate **function-specific data contracts** to shrink every party's blast radius.

## 24. Vendor verification: evidence methods and limits

Many copy details inside SaaS infrastructure cannot be queried directly from customer accounts. Sound governance **states exact evidence and limits** instead of pretending one tool controls every vendor.

| Evidence method | Example | Safe conclusion scope |
| --- | --- | --- |
| **OBSERVED** | Scoped API response or account audit for the exact copy/workspace. | Event/config present within test time and coverage. |
| **TESTED** | Synthetic canary traverses flow and is deleted/read back via supported APIs. | Behavior under test conditions; not all backup/human paths. |
| **RECONCILED** | Processor receipt + subprocessor ACK + aligned independent telemetry. | Specific target/action reconciled. |
| **DECLARED** | Dated/scoped vendor contract, audit report, or support statement. | Commitment or documented process, not proven runtime fact. |
| **INFERRED** | Scoped privileges indicate subprocessor can read data. | Potential exposure, not confirmed transfer. |
| **PARTIAL** | Primary copy deleted, backup expiry pending. | Partially addressed; other target states remain. |
| **UNKNOWN** | No visibility into diagnostic storage or downstream ACK. | Must log gap, owner, and due date/risk treatment. |

### Evidence ages over time

Last year's questionnaire may miss a **newly enabled AI feature or swapped subprocessor**. Copy registers should track **`last_verified_at`, `source_version`, account/service scope, `evidence_owner`, `review_due`, and known gaps**. Revisit high-risk copies and major changes on a risk-based cadence.

### Never use real data solely for testing

Verify transforms and retention using **synthetic canary records and vendor test tenants** whenever possible. Never send real passports, live payment tokens, or private support notes to subprocessors just to verify deletion works.

## 25. YAML: policy-as-data for subprocessor copies

The YAML below illustrates a **data contract, recipient/copy registry, and governance model** for support-ticket summarization. All identifiers are synthetic examples; this is **not** auto-applied configuration for any specific SaaS. Policies must be enforced through **approved vendor settings, API integrations, identity/key controls, contracts, evidence, and lifecycle workflows**.

~~~yaml
policy_ref: subprocessor_copy_control_demo
policy_version: 6
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
topic: Subprocessor copy
default_decision: deny
governance:
  business_owner_ref: support_process_owner
  data_owner_ref: customer_data_owner
  procurement_contract_owner_ref: vendor_management_owner
  security_owner_ref: data_security_owner
  privacy_owner_ref: processing_governance_owner
  processor_ref: approved_helpdesk_processor
  current_contract_ref: approved_support_processing_agreement
activity:
  purpose_ref: support_case_summary
  allowed_processing:
    - summarize_approved_open_case
  prohibited_reuse:
    - unrelated_marketing
    - unrestricted_customer_profiling
    - unapproved_model_training
  source_subjects:
    - authorized_tenant_customers
  required_authorization:
    - current_case_assignment
    - tenant_scope_verified_server_side
    - approved_subprocessor_feature_enabled
source:
  asset_ref: helpdesk_case_store
  processing_classification: Confidential
  row_scope: only_current_authorized_case
  allowed_source_fields:
    - issue_category
    - support_note_after_redaction
    - scoped_case_reference
  prohibited_source_fields:
    - direct_customer_contact
    - authentication_token
    - payment_reference
    - unrelated_case_history
    - unapproved_attachment
subprocessor:
  organization_ref: approved_ai_subprocessor_org
  service_ref: support_summary_inference
  account_ref: approved_processor_ai_tenant
  role_review_ref: reviewed_processor_subprocessor_relationship
  authorization_ref: current_approved_onward_processing
  allowed_endpoint_ref: verified_inference_endpoint
  known_processing_location_ref: reviewed_account_location
  diagnostics_location_ref: pending_vendor_evidence
  onward_uses_require_review: true
transfer:
  flow_ref: helpdesk_to_ai_case_summary
  version: 3
  direction: processor_to_subprocessor
  channel: authenticated_tls_api
  verified_workload_ref: helpdesk_summary_worker
  output_contract:
    - redacted_issue_text
    - scoped_request_reference
  unknown_fields: reject
  preserve_tenant_isolation: true
  no_raw_payload_in_general_logs: true
  deny_arbitrary_destination: true
  do_not_send_unapproved_attachments: true
copies:
  - copy_ref: ai_inference_input
    copy_type: transient_or_vendor_retained_prompt
    classification: Confidential
    retention_ref: approved_ai_input_retention
    deletion_method_ref: vendor_input_lifecycle_workflow
  - copy_ref: ai_summary_output
    copy_type: derived_personal_data_possible
    classification: Confidential
    retention_ref: approved_support_summary_retention
    deletion_method_ref: scoped_summary_delete
  - copy_ref: ai_diagnostics
    copy_type: diagnostic_metadata_or_content_if_present
    classification: Confidential
    retention_ref: reviewed_vendor_diagnostics_retention
    deletion_method_ref: vendor_declared_log_expiry
    evidence_state: DECLARED
  - copy_ref: ai_backup_group
    copy_type: backup_or_disaster_recovery
    classification: Confidential
    retention_ref: reviewed_vendor_backup_window
    deletion_method_ref: expiry_and_restore_guard
    evidence_state: DECLARED
deletion:
  propagate_current_source_decision: true
  source_to_copy_mapping_stored_restricted: true
  use_idempotent_scoped_target_actions: true
  verify_per_copy_outcomes: true
  prevent_replay_and_restore_resurrection: true
  report_external_unknowns: true
  prohibit_blanket_physical_purge_claim: true
security:
  require_encryption_at_rest_and_in_transit: true
  restrict_support_and_admin_access: true
  review_subprocessor_key_access: true
  protect_copy_register_and_audit: true
  audit_sensitive_export_and_credential_changes: true
assurance:
  review_contract_and_account_settings: true
  verify_synthetic_canary_field_contract: true
  record_evidence_method_and_date: true
  known_unknowns:
    - exact_diagnostic_processing_location_unverified
    - physical_per_subject_purge_of_immutable_backups_unverified
  review_triggers:
    - new_subprocessor_or_onward_recipient
    - region_or_data_use_policy_change
    - ai_feature_or_account_setting_change
    - new_sensitive_source_field
    - deletion_request_or_security_incident
    - backup_restore_or_contract_termination
~~~

### Avoid two misconceptions

**A prohibition rule in YAML** does not stop a SaaS vendor from logging prompts if the product/account lacks that control. **A `retention_ref` in YAML** does not automatically conjure a per-record deletion API. Connect every field to **an enforcement point or evidence/fallback**, and surface exact confidence levels where items rest solely on vendor declarations.

### Changes require effective versioning

If an AI service adds an optional OCR feature reading attachments, create a **new flow/copy version**, and review purposes, fields, recipients, locations, retention, and privacy tests. Never edit an allowlist and treat it as approved merely because the code build passes.

## 26. JSON: copy inventory records and deletion outcomes

Copy records should be queryable by **subject/flow/recipient** without containing raw payload contents. Use opaque references, protected identity mappings, and honest states.

~~~json
{
  "schema": "SubprocessorCopyRecord:v3",
  "copy_ref": "copy-demo-ai-prompt-042",
  "copy_group_ref": "support-summary-demo",
  "parent_flow_ref": "helpdesk_to_ai_case_summary",
  "source_asset_ref": "helpdesk_case_store",
  "source_tenant_scope_ref": "tenant-demo-A",
  "processor_ref": "approved_helpdesk_processor",
  "subprocessor_ref": "approved_ai_subprocessor_org",
  "subprocessor_account_ref": "approved_processor_ai_tenant",
  "purpose_ref": "support_case_summary",
  "classification": "Confidential",
  "categories": ["redacted_support_text", "scoped_case_metadata"],
  "derived": true,
  "copy_type": "vendor_processing_input",
  "location": {
    "primary_processing_ref": "reviewed_location",
    "diagnostic_location_ref": "UNKNOWN"
  },
  "retention_ref": "approved_ai_input_retention",
  "deletion_method_ref": "vendor_input_lifecycle_workflow",
  "last_evidence": {
    "method": "DECLARED",
    "source_ref": "approved_vendor_statement",
    "observed_at": "2026-11-30T09:00:00Z",
    "limitations": ["physical_backup_purge_not_individually_observed"]
  },
  "owner_ref": "support_vendor_owner",
  "state": "ACTIVE_REVIEWED"
}
~~~

Example deletion outcome for a verified deletion request:

~~~json
{
  "schema": "SubprocessorDeletionOutcome:v2",
  "decision_ref": "deletion-decision-demo-v5",
  "manifest_ref": "manifest-demo-042",
  "copy_ref": "copy-demo-ai-prompt-042",
  "target_ref": "vendor-target-opaque-demo",
  "target_version": 8,
  "requested_action": "DELETE_OR_RESTRICT_AS_APPLICABLE",
  "request_state": "ACCEPTED_BY_PROCESSOR",
  "active_copy_state": "VERIFICATION_PENDING",
  "backup_copy_state": "EXPIRY_PENDING_WITH_RESTORE_GUARD",
  "external_copy_state": "UNKNOWN",
  "valid_hold_ref": null,
  "request_evidence_ref": "protected-request-receipt-demo",
  "vendor_response_evidence_ref": "protected-vendor-ticket-demo",
  "owner_ref": "vendor_deletion_coordinator",
  "last_checked_at": "2026-11-30T10:00:00Z",
  "overall_report_state": "PARTIAL"
}
~~~

### Outcomes must follow true semantics

**`ACCEPTED_BY_PROCESSOR`** proves the workflow received the request — not that subprocessors purged all copies. **`VERIFICATION_PENDING`** indicates checks remain open and must never count toward "physically deleted." **`Backup expiry pending`** may suit an approved immutable recovery tier alongside **access restrictions and restore reconciliation**.

### Never store raw identities in JSON manifests

When deletions involve individuals, manifests may carry **opaque target refs and protected lookup references**. Never include emails, passports, or phones across general events or dashboards. Copy registers are linkable assets requiring dedicated IAM, audit-of-audit logging, and retention.

## 27. SQL: relational registry for subprocessors and copies

The examples below use **PostgreSQL-like syntax** to illustrate the metadata model, not a complete production migration. Production requires database privileges, schema versioning, tenant isolation, contract refs, auditing, source integrity, and real storage engineering.

~~~sql
CREATE TABLE third_party_processors (
    processor_ref VARCHAR(120) PRIMARY KEY,
    organization_ref VARCHAR(120) NOT NULL,
    processing_role VARCHAR(40) NOT NULL,
    contract_ref VARCHAR(120),
    owner_ref VARCHAR(120) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    CHECK (processing_role IN (
      'PROCESSOR', 'SUBPROCESSOR', 'REVIEW_REQUIRED'
    ))
);

CREATE TABLE subprocessor_relationships (
    relationship_ref VARCHAR(120) PRIMARY KEY,
    parent_processor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    child_processor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    activity_ref VARCHAR(120) NOT NULL,
    authorization_ref VARCHAR(120),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    evidence_state VARCHAR(24) NOT NULL,
    CHECK (parent_processor_ref <> child_processor_ref),
    CHECK (evidence_state IN (
      'OBSERVED', 'TESTED', 'DECLARED',
      'INFERRED', 'PARTIAL', 'UNKNOWN'
    ))
);

CREATE TABLE subprocessor_flows (
    flow_ref VARCHAR(120) PRIMARY KEY,
    flow_version BIGINT NOT NULL,
    relationship_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_relationships(relationship_ref),
    source_asset_ref VARCHAR(160) NOT NULL,
    source_tenant_scope_ref VARCHAR(120) NOT NULL,
    destination_account_ref VARCHAR(120) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    recipient_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    channel_ref VARCHAR(80) NOT NULL,
    region_ref VARCHAR(120),
    lifecycle_state VARCHAR(40) NOT NULL,
    last_verified_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);

CREATE TABLE subprocessor_flow_fields (
    flow_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_flows(flow_ref),
    field_ref VARCHAR(120) NOT NULL,
    field_classification_ref VARCHAR(60) NOT NULL,
    necessity VARCHAR(32) NOT NULL,
    transform_ref VARCHAR(120),
    PRIMARY KEY (flow_ref, field_ref),
    CHECK (necessity IN (
      'REQUIRED', 'CONDITIONAL',
      'TRANSFORM', 'PROHIBITED', 'UNKNOWN'
    ))
);

CREATE TABLE subprocessor_copies (
    copy_ref VARCHAR(120) PRIMARY KEY,
    parent_copy_ref VARCHAR(120)
      REFERENCES subprocessor_copies(copy_ref),
    source_flow_ref VARCHAR(120)
      REFERENCES subprocessor_flows(flow_ref),
    subprocessor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    account_ref VARCHAR(120) NOT NULL,
    copy_type VARCHAR(80) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    processing_location_ref VARCHAR(120),
    retention_ref VARCHAR(120),
    deletion_method_ref VARCHAR(120),
    evidence_state VARCHAR(24) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    last_verified_at TIMESTAMPTZ
);

CREATE TABLE subprocessor_copy_evidence (
    evidence_ref VARCHAR(120) PRIMARY KEY,
    copy_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_copies(copy_ref),
    evidence_method VARCHAR(24) NOT NULL,
    source_ref VARCHAR(200) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    limitation_code VARCHAR(120)
);

CREATE TABLE subprocessor_deletion_targets (
    manifest_ref VARCHAR(120) NOT NULL,
    target_ref VARCHAR(120) NOT NULL,
    target_version BIGINT NOT NULL,
    copy_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_copies(copy_ref),
    decision_ref VARCHAR(120) NOT NULL,
    requested_action VARCHAR(60) NOT NULL,
    request_state VARCHAR(40) NOT NULL,
    active_copy_state VARCHAR(40) NOT NULL,
    backup_copy_state VARCHAR(50) NOT NULL,
    valid_hold_ref VARCHAR(120),
    last_evidence_ref VARCHAR(120),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (manifest_ref, target_ref, target_version)
);
~~~

### What the schema alone does not solve

- **Multiple recipients, regions, and subprocessor nesting:** requires scoped/versioned many-to-many tables/facts rather than stuffing every vendor into one `country` column.
- **Graph cycles:** a subprocessor relationship graph must avoid self-referential cycles causing infinite recursive traversal; enforce cycle checks via service logic/recursive queries on edge insertion.
- **Historical effective relationships:** switching vendors requires preserving **validity intervals** and auditing entitlement changes rather than querying only current links during historical incidents.
- **Tenant/subject mappings:** keep in a separate restricted registry with tight privileges rather than mixing raw IDs into shared copy tables.
- **Copy-type enums and state transitions:** enforce via workflows, event constraints, or stricter schemas instead of relying on column names.
- **Audit retention:** governance metadata itself requires access controls, integrity, backups, and deletion schedules.

### Never treat foreign keys as deletion proof

An `EXPIRED` metadata row or absent registry row does not prove the object vanished at the vendor. Storage/event evidence and per-target outcomes stay distinct. Similarly, deleting registry rows destroys lineage required for incidents and deletions; retire records cleanly and retain history appropriately.

## 28. SQL: querying impact, missing retention, and evidence gaps

### 28.1. Identifying which subprocessors can receive a field

~~~sql
SELECT
    f.flow_ref,
    f.destination_account_ref,
    f.purpose_ref,
    f.classification_ref,
    x.field_ref,
    x.necessity
FROM subprocessor_flows AS f
JOIN subprocessor_flow_fields AS x
  ON x.flow_ref = f.flow_ref
WHERE x.field_ref = :reviewed_field_ref
  AND f.lifecycle_state = 'ACTIVE_APPROVED';
~~~

This queries the **data contract / potential exposure**, not proof that the field traveled in every execution. Cross-check results against **API payloads, log evidence, vendor account/feature settings, and export receipts** to scope real affected records.

### 28.2. Finding copies missing retention or deletion paths

~~~sql
SELECT
    copy_ref, subprocessor_ref, account_ref,
    copy_type, classification_ref,
    retention_ref, deletion_method_ref,
    evidence_state, owner_ref
FROM subprocessor_copies
WHERE lifecycle_state IN ('ACTIVE', 'REVIEW_REQUIRED')
  AND (
       retention_ref IS NULL
       OR deletion_method_ref IS NULL
       OR evidence_state IN ('PARTIAL', 'UNKNOWN')
  );
~~~

This produces **review candidates**, not automatic violations. A copy might legitimately sit under an immutable backup window backed by owner rationale, expiry, access restrictions, and restore controls.

### 28.3. Viewing pending deletion targets

~~~sql
SELECT
    manifest_ref, copy_ref, target_ref,
    requested_action, request_state,
    active_copy_state, backup_copy_state,
    last_evidence_ref, updated_at
FROM subprocessor_deletion_targets
WHERE manifest_ref = :approved_manifest_ref
  AND (
       active_copy_state <> 'VERIFIED_WITHIN_SCOPE'
       OR backup_copy_state NOT IN (
           'EXPIRED_VERIFIED', 'NOT_APPLICABLE'
       )
  )
ORDER BY copy_ref, target_ref;
~~~

A target whose active copy is verified yet backup remains pending still appears here, preventing false completion reports. **Do not assume every backup demands immediate physical purge** where policies/immutable retention permit governed alternatives; reconcile by proper disposition and state exact scope.

### 28.4. Finding relationships/evidence overdue for review

~~~sql
SELECT
    f.flow_ref, r.parent_processor_ref, r.child_processor_ref,
    f.purpose_ref, f.review_due_at, f.last_verified_at
FROM subprocessor_flows AS f
JOIN subprocessor_relationships AS r
  ON r.relationship_ref = f.relationship_ref
WHERE f.lifecycle_state = 'ACTIVE_APPROVED'
  AND (
       f.review_due_at < :trusted_now
       OR f.last_verified_at IS NULL
       OR r.evidence_state IN ('PARTIAL', 'UNKNOWN')
  );
~~~

### 28.5. Never purge metadata when retiring a subprocessor

~~~sql
UPDATE subprocessor_flows
SET lifecycle_state = 'RETIRED_PENDING_COPY_CLEANUP',
    review_due_at = :approved_retirement_review_due
WHERE flow_ref = :approved_flow_ref
  AND lifecycle_state = 'ACTIVE_APPROVED';
~~~

Updating the registry **does not revoke OAuth/tokens**, delete logs/backups, or notify vendors. Offboarding workflows must execute those steps and store evidence.

## 29. Java/Spring Boot: controlling onward egress before subprocessors

Applications controlling a **Processor -> Subprocessor** connector should enforce **purpose/tenant/field/recipient authorization on the backend**, rather than letting callers pick arbitrary records or URLs. For closed-box SaaS products without customizable connectors, design around **vendor configs, contracts, and feature restrictions** instead of pretending your code controls vendor internals.

### Narrow request and payload field contracts

~~~java
package com.example.thirdparty;

public record RequestSupportSummary(
    String approvedCaseRef,
    String approvedFlowRef
) {}

public record MinimalSummaryInput(
    String scopedCaseRef,
    String redactedIssueText,
    String safeIssueCategory
) {}

public record TransferReceipt(
    String transferRef,
    String flowRef,
    String state,
    String safeCorrelationRef
) {}
~~~

**Never** accept arbitrary `destination_url`, `tenant_override`, `external_model_id`, `fields`, or `account_token` from clients. DTOs exclude **customer email/phone, raw attachments, payment references, and full profiles**. Adding any data field requires updating the versioned contract and passing purpose review.

### Scoped execution service

~~~java
package com.example.thirdparty;

import org.springframework.stereotype.Service;

@Service
public class SubprocessorSummaryTransferService {

    private final OnwardProcessingPolicy policy;
    private final ApprovedSubprocessorFlowRegistry flowRegistry;
    private final AuthorizedCaseProjectionRepository cases;
    private final ProtectedSubprocessorConnector connector;
    private final SafeCopyAuditWriter audit;

    public SubprocessorSummaryTransferService(
        OnwardProcessingPolicy policy,
        ApprovedSubprocessorFlowRegistry flowRegistry,
        AuthorizedCaseProjectionRepository cases,
        ProtectedSubprocessorConnector connector,
        SafeCopyAuditWriter audit
    ) {
        this.policy = policy;
        this.flowRegistry = flowRegistry;
        this.cases = cases;
        this.connector = connector;
        this.audit = audit;
    }

    public TransferReceipt submit(
        TrustedSupportWorkload actor,
        RequestSupportSummary request
    ) {
        VerifiedOnwardScope scope =
            policy.requireCurrentAuthorizedScope(
                actor, request.approvedCaseRef(),
                request.approvedFlowRef()
            );

        ApprovedSubprocessorFlow flow =
            flowRegistry.requireActiveRecipientAndContract(scope);

        AuthorizedMinimalCase caseData =
            cases.requireScopedProjection(scope);

        // Redaction is enforced before calling a downstream recipient.
        MinimalSummaryInput payload = new MinimalSummaryInput(
            caseData.scopedCaseRef(),
            caseData.approvedRedactedIssueText(),
            caseData.safeIssueCategory()
        );

        policy.requireOnlyAllowedFieldsAndProcessingMode(
            scope, flow, payload
        );

        // The connector resolves a trusted endpoint and workload credential.
        TransferReceipt receipt =
            connector.sendOrEnqueueIdempotently(
                scope, flow, payload
            );

        audit.recordSafeTransferMetadata(
            scope, flow.flowRef(), receipt.transferRef(),
            receipt.state()
        );
        return receipt;
    }
}
~~~

### Limitations of illustrative code

This code **does not compile standalone**: `TrustedSupportWorkload`, `OnwardProcessingPolicy`, `ApprovedSubprocessorFlowRegistry`, `AuthorizedCaseProjectionRepository`, `ProtectedSubprocessorConnector`, `SafeCopyAuditWriter`, and related records/interfaces need full implementations. Production requires **authentication, live tenant/object/purpose authorization, verified endpoints/certificates, mTLS/TLS, key/credential vaults, rate/volume limits, transactional outboxes, retries, execution-time revalidation, and reliable auditing**.

### Revalidate at actual transmission time

Jobs can sit in queues after approvals are revoked or source records deleted. At execution time, workers must verify **the effective flow version, tenant/purpose, current deletion decisions, recipient account, and field contract** — or rely on **immutable scoped manifests + short validity windows + revocation checks**. Never treat an enqueue-time flag as permanent authority.

### Never log payloads in exception traces

HTTP clients/ORMs may dump request bodies, `Authorization` headers, raw JSON, or signed URLs on failure. Log only **safe action/transfer refs, operation class, error code, HTTP status class, and retry state**. If forensic capture is truly needed, enforce case-scoped TTLs inside a restricted evidence vault rather than streaming raw content into SIEM.

## 30. Java: multi-target deletion orchestrator

Applications can coordinate deletions and track outcomes while **lacking direct authority to purge deeply inside every subprocessor**. Where APIs/permissions are absent, workflows must trigger **vendor support/contract escalations** instead of faking evidence.

### Deletion target and outcome DTOs

~~~java
package com.example.thirdparty;

public record ScopedDeletionTarget(
    String manifestRef,
    String targetRef,
    long targetVersion,
    String copyRef,
    String approvedAction,
    String verifiedTenantScopeRef
) {}

public record SafeDeletionOutcome(
    String manifestRef,
    String targetRef,
    String requestState,
    String activeCopyState,
    String backupCopyState,
    String evidenceRef
) {}
~~~

### Orchestration pseudocode

~~~java
package com.example.thirdparty;

import org.springframework.stereotype.Service;

@Service
public class SubprocessorDeletionCoordinator {

    private final CurrentDeletionPolicy policy;
    private final ProtectedCopyGraphRegistry graph;
    private final AuthorizedDeletionTargetExecutor executor;
    private final DeletionOutcomeLedger ledger;

    public SubprocessorDeletionCoordinator(
        CurrentDeletionPolicy policy,
        ProtectedCopyGraphRegistry graph,
        AuthorizedDeletionTargetExecutor executor,
        DeletionOutcomeLedger ledger
    ) {
        this.policy = policy;
        this.graph = graph;
        this.executor = executor;
        this.ledger = ledger;
    }

    public void execute(
        TrustedDeletionDecision decision
    ) {
        VerifiedDeletionScope scope =
            policy.requireVerifiedCurrentDecision(decision);

        // May include processor, subprocessor, caches, indexes and backups.
        ImmutableDeletionManifest manifest =
            graph.requireVersionedTargetManifest(scope);

        policy.preventUnapprovedFutureReuse(scope, manifest);

        for (ScopedDeletionTarget target : manifest.targets()) {
            policy.requireTargetScopeAndHoldDisposition(
                scope, target
            );

            // Idempotency: decision + copy + target + targetVersion.
            SafeDeletionOutcome outcome =
                executor.deleteRestrictOrEscalate(
                    scope, target
                );

            // Store request/active/backup outcomes separately.
            ledger.appendVerifiedStatusEvidence(scope, outcome);
        }

        ledger.reconcilePendingUnknownAndBackupTargets(
            scope, manifest
        );
    }
}
~~~

Class/interface names are illustrative abstractions **without live vendor API implementations**. Production workflows need **transactional state/outboxes, backoff retries, authenticated vendor connectors, scoped idempotency, hold reviews, an independent current deletion ledger, access/exception handling, deadlines, reconciliation, and escalation**.

### Per-target state machine

~~~text
IDENTIFIED
 -> VALIDATED_SCOPE
 -> QUEUED
 -> SENT_TO_PROCESSOR
 -> ACCEPTED_BY_VENDOR
 -> ACTIVE_COPY_NON_SERVABLE
 -> ACTIVE_COPY_VERIFIED_WITHIN_SUPPORTED_SCOPE

Possible independent states:
  DEFERRED_VALID_HOLD
  BACKUP_EXPIRY_PENDING
  DOWNSTREAM_ACK_PENDING
  VENDOR_ACTION_UNSUPPORTED
  REQUIRES_HUMAN_REVIEW
  UNKNOWN
  FAILED_RETRYABLE
  FAILED_PERMANENT_WITH_ESCALATION
~~~

Never overwrite pending statuses by stamping `COMPLETED` at the manifest level. A manifest closes only once all **required targets** reach policy-compliant dispositions with explicit exceptions and evidence; reports must clearly state **scope and limitations**.

### Race conditions

A fresh update may hit a subprocessor after DELETE if an old queue keeps draining. Enforce **version/tombstone checks, ordered processing where needed, idempotent retries, worker execution-time eligibility checks**, and post-restore state validation. Retrying DELETE commands repeatedly does not fix writers that keep recreating records.

## 31. Multi-source auditing and reconciliation

A copy chain emits **technical events, contract decisions, business operations, and vendor outcomes**. Adequate auditing correlates them via **stable references** without storing raw PII.

| Event type | What it must prove | Source |
| --- | --- | --- |
| **FLOW_APPROVED** | Data owner, scope, purpose, recipient, version. | Governance decision system. |
| **ONWARD_TRANSFER_REQUESTED** | Trusted workload, target, safe data categories. | Processor integration/app. |
| **SUBPROCESSOR_ACCEPTED** | Vendor endpoint/account accepted message/action. | Connector/API receipt. |
| **COPY_CREATED_OR_DECLARED** | Asset/copy group or vendor lifecycle logged. | Vendor API/config/contract. |
| **COPY_ACCESS_OR_EXPORT** | User/workload read/exported within coverage. | SaaS/storage audits, DLP/CASB where supported. |
| **COPY_DELETE_REQUESTED** | Decision/ref, target/action/version. | Deletion coordinator. |
| **COPY_DELETE_ACKNOWLEDGED** | Vendor acknowledged deletion with clear semantics. | Scoped vendor response/support case. |
| **ACTIVE_COPY_VERIFIED** | Target absent in supported query/readback checks. | Approved target verification. |
| **BACKUP_EXPIRED_OR_RESTORED** | Recovery copy lifecycle or restore guard. | Vendor/control-plane evidence. |
| **POLICY_OR_RECIPIENT_CHANGED** | Subprocessor, region, data-use, or settings altered. | Contract/config monitoring. |

### Evidence chains are not guesswork chains

**APPROVED -> REQUESTED -> ACCEPTED -> STORED -> PROCESSED -> EXPORTED -> DELETED** can span multiple systems with clock skew. Having only `REQUESTED` and `ACCEPTED` never justifies appending `DELETED` simply because a business workflow finished. Record **event time, received time, authenticated source, signed/ref-linked evidence, correlation/version, and gap states**.

### Audit-of-audit

Who can inspect **subject-to-copy mappings, DSAR manifests, incident evidence, and vendor contracts**? Audit reads, exports, and permission changes on the governance registry; enforce **case-scoped access and retention** so lineage tables never turn into a personal-data exposure directory.

### Limits of immutability

An append-only table inside the same database editable by admins is not tamper-proof. Consider **independent audit stores, WORM/immutable retention, integrity hashes/signatures, and protected anchors**, while testing failure domains and chain-of-custody. Integrity of recorded events **never proves the source logged every copy action**.

## 32. Vendor onboarding and offboarding along the copy lifecycle

### When onboarding a subprocessor

1. **Purpose/necessity:** why does the service need data; can we avoid transferring or transform pre-egress?
2. **Role chain:** who acts as processor/subprocessor in the activity; who controls source/recipient decisions?
3. **Categories/fields:** which data subsets are permitted; prohibit secrets and needless identifiers.
4. **Account/workspace:** exact tenant, environment, region, and feature flags.
5. **Contracts/change mechanisms:** scope, onward parties, incidents, retention, termination, and evidence assistance.
6. **IAM/security:** roles, support access, workload tokens, encryption/key access, audit availability.
7. **Copy inventory:** primary stores, search indexes, backups, logs, caches, exports, AI derivatives.
8. **Deletion design:** APIs/methods/backup expiry/DSAR assistance and restore guards.
9. **Synthetic tests:** field allowlists, recipient identities, zero unauthorized egress, and supported deletion tests.
10. **Approve/version:** review owner, evidence, and known gaps; monitor future subprocessor changes.

### When terminating collaboration or removing a subprocessor

1. Stop **new writes, ingestion, scheduled syncs, webhooks/retries, and purpose processing**.
2. Revoke **API tokens/OAuth/keys and support/guest access** once unneeded; verify in practice.
3. Inventory **stored assets, derived outputs, copies, logs, downloads, and backups**.
4. Review **retention/valid holds** per target; never delete evidence under active preservation duties recklessly.
5. Build an **export/return/deletion manifest** scoped to the exact tenant/subjects.
6. Execute **targeted deletion/restriction/vendor support workflows**, recording outcomes.
7. Track **subprocessor onward recipients** and chain-specific confirmations.
8. Manage **immutable backup expiry, restore bans, access controls, and key policies**.
9. Close accounts/contracts after **required outcomes** reach proper dispositions.
10. Retain **historical metadata/evidence** per schedule rather than hoarding raw exports as proof.

### Exit plans cannot be "download and delete account"

A SaaS platform can lock your login before you extract **lineage/manifests and delete related copies**; negotiate **termination assistance, export/deletion endpoints, retention guarantees, and evidence handoff** during onboarding. If an account is already locked without API access, vendor management needs an escalation path.

### Retired does not mean erased

Transition flow states to **`RETIRED_PENDING_COPY_CLEANUP`** if backups, exports, or third-party copies linger. Mark fully disposed only after scoped verification; keep **`UNKNOWN`** where offline copies remain unverifiable.

## 33. Incident response when subprocessor copies are exposed

When a vendor reports a breach, a public link surfaces, or signs of **privileged access/bulk exports** emerge at a subprocessor, investigations must consult the **historical data/recipient/copy graph at incident time**, not merely today's active vendor list.

### 12-step runbook

1. **Validate event and source:** alerts, vendor notices, logs, tickets, timestamps, and confidence.
2. **Contain:** revoke permissions/API scopes, lock public links, disable flows or restrict egress under authority while preserving critical evidence.
3. **Preserve protected evidence:** original notice, contract/version, account configs, audit events, affected copy/flow refs, and chain-of-custody.
4. **Pinpoint exact account/region/feature:** distinct products under one vendor carry different scopes.
5. **Query incident-time graph:** active/retired subprocessors, onward recipients, source categories, tenants, and copy types.
6. **Classify exposure:** `OBSERVED` reads/downloads, potential access via roles/scopes, and unknown log gaps.
7. **Determine downstream scope:** backups, indexes, logs, AI derivatives, exports, and sub-subprocessors.
8. **Investigate key/credential planes:** grants, token usage, resets/rotations/revocations per approved workflow.
9. **Evaluate notification and support obligations:** legal/privacy/security/contract owners coordinate under applicable laws and contracts.
10. **Remediate copies:** restrict access, delete/rotate/rebuild per decision; track per-target results.
11. **Controlled recovery:** enforce current purpose/deletion policies, block stale restores, verify DLP and audits.
12. **Post-incident:** update copy maps, vendor controls, detection gaps, contracts, tests, and owners.

### Observed vs potential impact

If vendor logs show **two reads** while a service account held read-all permissions across the customer dataset, neither claim the whole dataset was exfiltrated nor blindly narrow impact to two records if audit coverage has gaps. Report **observed facts, maximum plausible/potential scope, uncertainty, evidence age, and assumptions**.

### Do not create new copies during investigation

Investigators should never export **full CRM tables** into incident tickets for illustration. Stick to **counts, category labels, restricted opaque refs, recipient names, time ranges, and protected evidence links**. Where raw forensic samples are unavoidable, hold them inside **access-restricted evidence stores** with dedicated purposes and TTLs.

### Read vendor incident notices carefully

A notice citing an "affected service" does not guarantee your specific account was hit; conversely, an incident announced on underlying cloud infrastructure may impact logs/backups invisible from your customer console. Match **service/feature/region/time/config/account/tenant** against real mappings, confirm via vendor channels, and label unknowns as `UNKNOWN`.

## 34. Risk scoring and remediation prioritization

Not all subprocessor copies carry equal risk. Prioritize reviews using **sensitivity × volume/linkability × access privileges × out-of-purpose processing × retention × monitoring gaps × deletability**.

| Dimension | Question |
| --- | --- |
| **Classification** | Public/Internal/Confidential/Restricted; free text/secrets/identity documents? |
| **Volume** | Single redacted case or bulk tenant/customer base? |
| **Linkability/aggregation** | Can joining attributes/copies identify individuals? |
| **Purpose fit** | Does the subprocessor genuinely need these fields/rows? |
| **Onward recipients** | Nested/unknown vendors, support staff, external exports? |
| **Region and controls** | Are storage/processing regions evidenced and transfer/security safeguards reviewed? |
| **Access/key exposure** | Who holds plaintext, bulk export rights, JIT support, keys? |
| **Data-use changes** | Unintended AI training, analytics, or independent purposes? |
| **Retention and reversibility** | Immutable backups, raw prompts/logs, delete APIs, restore guards? |
| **Observability** | Evidence methods, log coverage, vendor confidence, review age? |
| **Incident response** | Vendor contacts, notify/escalate paths, evidence and remediation SLAs? |

### Hard prohibitions precede risk scores

If a flow is **prohibited by purpose, contract, data category, or recipient policy**, never use a low risk score to excuse it. **Allow/deny decisions** must stand independently; scoring only ranks **reviews/mitigations** among authorized flows carrying residual risk.

### Qualitative prioritization examples

| Scenario | Suggested priority | Rationale |
| --- | --- | --- |
| AI subprocessor receives raw health notes with `UNKNOWN` retention. | High | High sensitivity; secondary use/backups/monitoring unknown. |
| Cloud object store holds encrypted files with access/key controls and verified retention. | Scope-dependent, potentially lower. | Reduces plaintext exposure, though metadata/backup/location remain. |
| Email provider receives full ticket threads instead of 2 variables. | High | Fails field minimization; sent emails are hard to recall. |
| Search index holds strictly synthetic test data with tested TTL/ACL. | Typically lower if truly synthetic. | Minimal real-subject exposure, though controls still matter. |
| Partner holds unknown offline CSV post-termination. | High / urgent investigation. | Lacks direct technical control, retention, or recipient evidence. |

These are **illustrative guidelines**, not final rankings for every environment. High-risk cases require business, security, and privacy owners to weigh specific data and obligations.

## 35. KPIs and dashboards for subprocessor copies

Metrics require explicit **denominators, evidence methods, and scopes**. Reviewing 100% of a primary vendor table does not prove every backup or diagnostic copy is inventoried.

| KPI | Meaning | Pitfall to avoid |
| --- | --- | --- |
| **Processor/subprocessor chain coverage** | Flows with identified recipient/role chains. | Missing cloud-to-cloud flows yet reporting 100%. |
| **Purpose-to-copy mapping coverage** | Copies with purpose/owner/contract. | Having `purpose_ref` without runtime enforcement. |
| **Field contract coverage** | Onward flows with allowlists/transforms and tests. | Vendor configs shifting post-test without review. |
| **Unknown subprocessor rate** | Flows/copies lacking recipient or role clarity. | Counting `UNKNOWN` as `PASS`. |
| **Evidence freshness** | High-risk facts within review windows. | Treating old screenshots as proof of live settings. |
| **Processing-location confidence** | Copies with primary/backup/diagnostic location evidence. | Equating vendor HQ with storage region. |
| **Sensitive copy retention coverage** | Copies with owner, schedule, deletion/restore paths. | Equating a TTL field with proven physical purge. |
| **Deletion target reconciliation** | Targets with verified dispositions or valid pending/hold states. | Counting accepted requests as physically erased. |
| **Over-sharing findings** | Flows sending fields/rows beyond purpose contracts. | Low findings when scanners miss entire channels. |
| **AI/diagnostic data-use controls** | Feature/plan/account and log/use settings reviewed. | Applying one model/provider policy across all tiers. |
| **Privileged export exposure** | Access/export roles reviewed with monitoring. | Treating absent export logs as zero exports. |
| **Offboarding cleanup** | Retired flows with closed credentials and copy follow-up. | Equating OAuth disablement with full deletion. |
| **Backup restore anti-resurrection** | Restore tests enforcing current decision ledgers. | Assuming fresh backups equal safety. |
| **Vendor incident evidence completeness** | Incident cases documenting copy impact scope and gaps. | Equating 100% closed tickets with all facts known. |

### Formulas with explicit denominators

~~~text
subprocessor_chain_mapping =
  discovered_active_onward_flows_with_reviewed_role_and_recipient_chain
  / discovered_active_onward_flows_in_scope

sensitive_copy_retention_coverage =
  discovered_sensitive_copy_groups_with_owner_schedule_and_deletion_path
  / discovered_sensitive_copy_groups

tested_onward_field_contract_rate =
  active_high_risk_onward_flows_with_current_field_contract_test
  / discovered_active_high_risk_onward_flows

deletion_manifest_disposition_rate =
  required_targets_with_current_verified_outcome_or_valid_defer
  / required_targets_on_approved_manifests

fresh_evidence_coverage =
  high_risk_copy_facts_verified_within_review_window
  / discovered_high_risk_copy_facts_in_scope
~~~

When denominators equal zero, report **`NOT_APPLICABLE/NO_DATA`** rather than defaulting to 100%. Dashboards must expose **discovered scope, coverage sources, owners, assessment dates, unknowns, pending vendor requests, target types, and evidence states**.

### Dashboards must not become sensitive directories

Display **`copy_ref`, `flow_ref`, classification, vendor/account, coarse counts/volume bands, retention/expiry status, `evidence_ref`, and open gaps**. Omit raw **emails, phones, ticket text, API keys, or source-to-vendor identity mappings** from manager-wide views. Per-subject lineage queries require strict authorization and auditing.

## 36. Subprocessor copy testing matrix

Execute tests using **synthetic canary records**, approved vendor sandboxes, and restricted accounts whenever feasible. Never inject real passports, live payment tokens, or genuine support notes merely to see if they slip past an API or subprocessor. Tests must verify **field/recipient scoping**, **copy lineage**, **honest deletion states**, and **zero unauthorized side effects**.

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| **Role chain** | Vendor B appears on public vendor list while account feature is disabled. | Mark potential/declared; do not assert actual transfers. |
| **New subprocessor** | Vendor adds a nested provider post-approval. | Notice/review triggered; copy graph versioned. |
| **Independent purpose** | AI provider seeks to use tickets for its own purpose. | Review role/authority; do not treat as same subprocessing. |
| **Wrong tenant** | Tenant A requests processing for Ticket B. | Deny before source read/egress; zero downstream writes. |
| **Wrong recipient** | Worker swaps approved endpoint for another URL. | Trusted destination gate denies; no external payload sent. |
| **Broad OAuth grant** | App holds scope to read all customer tickets. | Record potential access; do not report observed reads for all. |
| **Token revoked** | Revoke OAuth after app cached contacts. | Future access blocked; cached/downstream copies still followed up. |
| **Unapproved field** | Webhook introduces `contact_phone` outside contract. | Unknown field stripped/blocked; owner review triggered. |
| **Nested JSON** | PII embedded inside `metadata.extra.notes`. | Schema/deep content gate catches or fails closed. |
| **Attachment** | Ticket PDF embeds synthetic identifier in OCR layer. | Redact content or use synthetic fixture; inspect hidden layers. |
| **Support note** | Free text contains synthetic auth secret. | Strip/redact pre-onward transfer; zero secrets in general logs. |
| **No raw logging** | Vendor/app HTTP error echoes request body. | Safe error codes only across authorized log sinks. |
| **Partial redaction** | Prompt omits email yet preserves rare service/time/location. | Linkability risk assessed; never auto-labeled anonymous. |
| **Payload minimization** | Email subprocessor needs 2 fields yet receives full ticket. | Field allowlist test fails; excess data blocked. |
| **Full-sync spike** | Connector switches incremental sync to full export. | Volume guard/approval triggers plus impact review. |
| **Subprocessor support access** | Admin reads data outside a JIT case. | Role limits, access evidence, and alert/incident triggered. |
| **Subprocessor search index** | Source note deleted while search still returns hits. | Pending index purge/rebuild; never mark complete. |
| **Cache/CDN** | Preview deleted at primary while edge cache retains copy. | Verify TTL/invalidation within exact scope. |
| **Queue retry** | Stale webhook message lingers in DLQ. | Enforce TTL/cleanup and deletion guards pre-replay. |
| **Replica lag** | Replica lags receiving source deletion. | Remains pending until relevant verification finishes. |
| **Immutable backup** | Per-record delete unsupported. | Record expiry/restore guard; zero physical purge claim. |
| **Backup restored** | Old record resurfaces post-DR restore. | Apply current decision ledger before read/egress. |
| **Soft delete** | API returns 204 while record sits in recycle bin. | Separate logical non-servable from physical purge. |
| **API accepted** | Vendor returns 202/queued. | Mark `ACCEPTED/PENDING` only; never count as verified purge. |
| **Missing deletion API** | Vendor handles deletions only via support tickets. | Assign escalation owner; track evidence/unknown/contract follow-up. |
| **Duplicate deletion requests** | Retry triggered after timeout. | Idempotency keys prevent duplicate target outcomes. |
| **Stale create** | Delayed CDC create arrives after delete decision. | Version/tombstone guard blocks resurrection. |
| **Invalid subject mapping** | Two contacts share one email alias. | Mark `AMBIGUOUS`; block speculative bulk deletion. |
| **Cross-tenant collision** | Vendor record IDs collide across two workspaces. | Mapping keys enforce tenant/workspace scope. |
| **Legal hold** | One target holds active preservation while others are eligible. | Narrow `DEFERRED_HOLD` on held copy; process others and restrict use. |
| **Hold release** | Incident hold expires. | Recompute retention and complete cleanup with evidence. |
| **DSAR/subject access** | Subject lookup spans nested vendors. | Scoped processor assistance with transparent limits. |
| **Data portability** | Export pulls records of another subject. | Enforce tenant/subject filtering, recipient, and file protections. |
| **Region shift** | Vendor relocates logs to a new region. | Update location facts/versions and trigger review. |
| **Unknown diagnostics location** | Primary region known, log region undisclosed. | Keep `UNKNOWN`; never copy primary region falsely. |
| **Vendor AI enabled** | Ticket summary toggle spawns prompts/outputs/indexes. | Map new flows/copies and review data use/recipients. |
| **Training reuse** | Vendor may retain prompts for model improvement. | Verify contract/account settings or block/escalate. |
| **Model artifact** | Stored prompts purged while fine-tuned model weights remain unknown. | Report separate outcome; never assert full erasure. |
| **Subprocessor replacement** | Provider B replaced by C. | Track B copy retirement/cleanup; approve C separately. |
| **Vendor shutdown** | Account canceled before data deletion. | Invoke termination assistance/escalation and record gaps. |
| **External CSV** | User downloads export before link revocation. | Track managed link revocation separately from unknown offline copy. |
| **Audit event gap** | Collector drops events during bulk export. | Flag lag/drop, lower confidence, investigate incident. |
| **Stale evidence** | Relying on DPA statement from prior plan/version. | Flag `review_due` and version mismatch. |
| **No access logs** | Vendor provides zero per-record read auditing. | Record `DECLARED/UNKNOWN`, never `OBSERVED` zero-access. |
| **Key grant** | Subprocessor gains broader decryption grants. | Trigger security/config review and independent audit. |
| **Key revocation** | Key disabled while ciphertext backups survive. | Assess key scope and recoverability separately. |
| **Encryption claim** | Vendor encrypts storage yet decrypts plaintext inside AI runtime. | Threat model includes runtime memory and logs. |
| **Data class upgrade** | New field classified Restricted auto-syncs through connector. | Default reject/hold; review field/purpose. |
| **Restricted upload** | User uploads payment secret inside ticket file. | Pre-send reject/redact; block vendor export. |
| **Subprocessor incident** | Vendor announces leak on an unused tier. | Scope by service/region/account before jumping to conclusions. |
| **Potential exposure** | Overbroad scope while observed downloads appear narrow. | Report observed and possible separately with uncertainty. |
| **Copy registry access** | Analyst bulk-exports subject-to-vendor mappings. | Enforce IAM/JIT/case scope and audit-of-audit. |
| **Stale deletion manifest** | Target list built before a new vendor flow went live. | Versioned re-evaluation and completeness checks. |
| **Subprocessor failure** | Primary SaaS succeeds while downstream subprocessor delete fails. | Keep per-target `FAILED/PENDING`, never global `COMPLETED`. |
| **Vendor account migration** | Same data moves to new workspace/region. | Trace new flow/copy lineage; follow up on old backups/exports. |
| **Analytics aggregate** | Small-cell report identifies a unique customer. | Disclosure controls, classification, and recipient approval. |
| **Unknown file format** | Unscannable encrypted archive forwarded onward. | Reject/quarantine; no blanket safe label. |
| **Test environment** | Real production PII enters vendor sandbox during QA. | Fail test; enforce synthetic markers and isolated recipients. |

### Test integration seams, not just API responses

A **`transfer sent`** event never proves the vendor stored the record, and **`DELETE accepted`** never proves active copies/indexes/backups vanished. Tests should trace **request -> recipient identity -> accepted -> copy/materialization (where APIs exist) -> deletion -> readback/expiry/restore guard**, explicitly flagging segments impossible to inspect.

### Negative side effects

Whenever a request is denied, verify zero **out-of-scope source reads, subprocessor calls, new storage objects, queue events, AI inference invocations, log payloads, or cached copies**. Returning HTTP 403 *after* calling the vendor remains a security bug.

### Never generalize one account test across all plans

Vendors vary behavior across **plans, regions, feature flags, retention defaults, and subprocessors**. Log exact test account, version, conditions, and review triggers; passing on one synthetic tenant never guarantees 100% coverage across all production instances.

## 37. Gherkin: acceptance criteria for subprocessor copies

~~~gherkin
Feature: Purpose-bound and verifiable subprocessor copies

  Scenario: An unapproved subprocessor is not a valid recipient
    Given a processor wants to use a new cloud service for support tickets
    And the relevant processing activity has not approved that recipient
    When the integration requests an onward transfer
    Then the transfer is denied before any sensitive payload is sent
    And a recipient and contract review is required

  Scenario: A field contract excludes unnecessary personal data
    Given an AI subprocessor only needs an approved redacted issue summary
    And the source ticket also contains customer phone and payment details
    When a trusted worker builds the vendor request
    Then only approved fields are serialized
    And direct contact and payment fields are not transferred or logged

  Scenario: A direct identifier hidden in nested JSON fails review
    Given a new metadata path contains a synthetic personal-data marker
    And the existing field policy does not cover the new path
    When the processor prepares the subprocessor payload
    Then the unknown field is rejected or the request is held
    And an owner review is recorded

  Scenario: A broad OAuth grant remains potential access
    Given a marketplace app can technically read all customer contacts
    But no reliable actual transfer evidence is available
    When the recipient copy map is reconciled
    Then potential access is recorded separately from observed transfers
    And affected record count is not invented

  Scenario: A copy inventory includes more than primary records
    Given a support ticket creates a stored file, preview, index and backup
    When the data copy register is built
    Then each lifecycle-distinct copy group is tracked
    And each has an owner, retention or explicit unknown, and deletion path

  Scenario: Revoking a token does not certify stored copy deletion
    Given a subprocessor previously downloaded customer data
    When the processor revokes the OAuth grant
    Then future access through the grant is blocked as supported
    And existing downstream copies are still reconciled separately

  Scenario: Accepted deletion does not claim full physical purge
    Given a subprocessor returns a successful delete API response
    But its backup retention window has not expired
    When deletion outcomes are reported
    Then active copy and backup states remain distinct
    And complete physical erasure is not asserted

  Scenario: An old queue message cannot resurrect a deleted record
    Given a current legitimate deletion decision has a newer version
    And a delayed message carries a stale create operation
    When the subprocessor consumer processes the message
    Then current eligibility and version guards reject recreation
    And a safe outcome event is recorded

  Scenario: A restored backup is checked against current deletion state
    Given a historical backup predates deletion of a customer record
    When the vendor restores the backup for recovery
    Then current deletion restrictions are reapplied before serving
    And the record cannot re-enter approved live processing by stale state

  Scenario: A held copy is restricted for the unrelated purpose
    Given a subset of evidence has an authorized retention hold
    When a support workflow attempts unrelated analytics reuse
    Then the hold does not authorize that processing
    And purpose-based access restrictions still apply

  Scenario: A subprocessor change triggers review
    Given a vendor changes the AI inference subprocessor or location
    When the latest contract and configuration inventory is reconciled
    Then affected processing flows and copies require review
    And stale evidence does not remain silently current

  Scenario: Diagnostic region unknown remains explicit
    Given the primary storage region is documented
    But diagnostic logs may be processed elsewhere
    When the account-level location register is published
    Then primary location uses its supported evidence
    And diagnostic location remains unknown with a review owner

  Scenario: A vendor AI summary is itself a derived copy
    Given a redacted ticket is summarized by a third-party model service
    When a summary or embedding is persisted
    Then its scope, access, classification, retention and lineage are reviewed
    And it is not presumed nonpersonal merely because it is derived

  Scenario: A support screenshot receives copy-level controls
    Given a vendor support case requests a diagnostic screenshot
    When the screenshot is prepared for sharing
    Then unnecessary personal data is redacted or synthetic content is used
    And the resulting support artifact has a controlled retention path

  Scenario: Identity ambiguity blocks destructive actions
    Given two contacts share an email alias across workspaces
    When a deletion request is mapped to vendor record references
    Then the system does not delete targets by guessed email match
    And an authorized identity review resolves the ambiguity

  Scenario: A retired recipient retains historical lineage
    Given an onward flow is discontinued
    But a legacy export or immutable backup may still exist
    When the flow lifecycle changes
    Then credentials and new transfers are disabled
    And historical copy/retention and deletion follow-up remains visible

  Scenario: A subprocessor incident is scoped by evidence
    Given a vendor reports an incident affecting one product and region
    When the organization assesses exposure
    Then account, feature, tenant, data categories and copies are matched
    And observed, possible and unknown exposure are separately reported

  Scenario: A missing vendor deletion API is not hidden
    Given a vendor cannot delete an individual stored item by API
    When a verified deletion request is processed
    Then a support or contractual escalation target is created
    And the outcome remains pending or restricted with evidence limitations

  Scenario: Safe testing does not introduce real sensitive data
    Given a vendor sandbox is available for integration tests
    When a synthetic canary file is uploaded and deleted
    Then the observed fields and delete semantics are checked within scope
    And real customer records and credentials are not used for the test

  Scenario: Every reported copy deletion has scoped evidence
    Given a deletion manifest covers processor records and subprocessor copies
    When the coordinator reconciles target outcomes
    Then each target has a verified disposition or explicit pending state
    And one processor success response is not counted as all copies erased
~~~

These are **illustrative acceptance criteria**, not proof that tests were executed. Each scenario must bind **fixture, role, vendor capabilities, source/recipient IDs, expected evidence, negative side effects, and limitations**. Where vendors hide physical backup purges from observation, record **`DECLARED/UNKNOWN`** instead of inventing impossible test assertions.

## 38. End-to-end scenario: one support ticket spawning multiple subprocessor copies

### 38.1. Background

A multi-tenant e-commerce platform aims to speed up resolution of delivery-rescheduling requests. It integrates:

- **Order Service (source):** orders, `customer_ref`, contact fields, delivery window, and status.
- **Helpdesk SaaS (Processor A):** tickets, notes, attachments, and support agent UI.
- **Object Storage Provider (Subprocessor B):** stores attachments, thumbnails, and backup versions.
- **Search Provider (Subprocessor C):** indexes ticket text and partial OCR.
- **Email Delivery Provider (Subprocessor D):** sends ticket status notifications.
- **AI Summarization Provider (Subprocessor E):** generates summaries for support agents when enabled.
- **Logging/Diagnostics Provider (Subprocessor F):** ingests telemetry and error events.
- **Cloud Backup/DR Provider (Subprocessor G):** manages data recovery with immutable retention windows.
- **Marketing SaaS:** a separate recipient with an independent purpose, never implicitly allowed to receive ticket content.

Source fields available:

~~~text
tenant_ref, order_ref, customer_ref, contact_email,
contact_phone, delivery_address, delivery_status,
ticket_ref, ticket_message_body, attachment_ref,
support_agent_ref, customer_preference,
retention_ref, deletion_version, updated_at
~~~

**Initial purpose:** handle delivery rescheduling and support customers on one specific order. Zero default authority exists for **marketing profiling**, sending raw payment/address data to AI, retaining ticket bodies in diagnostics indefinitely, or feeding prompts into out-of-scope model improvements.

### 38.2. Naive initial map before remediation

The team originally kept only:

~~~text
Vendor    Use
Helpdesk  Customer support
Email     Notifications
Cloud     Hosting
~~~

This table omits **subprocessor roles, tenants/workspaces, actual data categories, field/row contracts, per-copy regions, AI features, search indexes, backups, logs, exports, retention, and deletion**. Saying "we signed a DPA" also leaves unanswered whether **E receives transcripts and trains models**, or whether **F logs raw payloads**.

### 38.3. Decomposing into a copy graph

~~~mermaid
flowchart LR
    OS[("Order Service / verified purpose")] --> HD[("Helpdesk Processor A")]
    HD --> O[("Storage B: files/versions")]
    HD --> SE[("Search C: index/OCR")]
    HD --> EM[("Email D: delivery")]
    HD --> AI[("AI E: prompt/summary")]
    HD --> LOG[("Diagnostics F: safe telemetry")]
    HD --> BK[("Backup G: recovery")]
    HD --> CSV["Manual/scheduled export"]
    O --> TH[("Thumbnail and DR copies")]
    SE --> CACHE[("Search cache")]
    AI --> VE[("Vector/derived output if enabled")]
    CSV --> EXT["External recipient / offline copy"]
    OS --> LED[("Current deletion and processing decisions")]
    LED --> REC["Copy graph reconciliation and restore guard"]
    HD -. "observed/declared facts" .-> REC
    O -. "copy/lifecycle evidence" .-> REC
    AI -. "AI/use/retention evidence" .-> REC
    BK -. "backup/expiry evidence" .-> REC
~~~

### 38.4. Purpose-and-copy matrix

| Copy ID | Holder | Purpose | Minimum fields/asset | Evidence and unknowns |
| --- | --- | --- | --- | --- |
| **C-01** | Helpdesk A | Case management. | `case_ref`, `order_ref`, issue category, redacted note. | App/config `TESTED`; attachments need scope. |
| **C-02** | Object Storage B | Case files. | Approved file bytes, scoped `file_ref`. | Vendor storage policy `DECLARED`; versioning needs verification. |
| **C-03** | Search C | Search tickets within assigned cases. | Restricted text + ACL/tenant labels. | Search queries `TESTED`; index purge latency unknown. |
| **C-04** | Email D | Transactional notices. | Recipient email, template, minimal status. | Delivery API `OBSERVED`; sent-copy retention reviewed. |
| **C-05** | AI E | Case summarization. | Redacted task-specific text, scoped ref. | Feature may be off; data-use settings must be verified. |
| **C-06** | Logging F | System diagnostics. | Safe error categories, request/copy refs. | Diagnostic location `UNKNOWN`; no-raw-body testing. |
| **C-07** | Backup G | Recovery. | Encrypted copies, recovery metadata. | Immutable window `DECLARED`; per-record purge unsupported/unknown. |
| **C-08** | Export destination | Approved case report. | Redacted report fields. | Recipients/downloads need separate tracking. |

A **`KNOWN_POTENTIAL`** copy must not be counted as containing every ticket while the feature is disabled. Conversely, **C-06/C-07 may exist even when hidden from the UI**, requiring vendor confirmation and documented evidence.

### 38.5. Timeline for one data-processing case

**T0:** Customer creates a support ticket in Helpdesk A; attachment lands in B, indexed in C, status email dispatched via D.

**T1:** An agent turns on AI summaries; if E is approved, E receives **redacted case text** and generates a summary. If unreviewed, the flow stays held/disabled.

**T2:** A webhook fails, sending payload into retry/DLQ; log F records an event code. A reviewer discovers an exception dump once leaked raw notes -> triggers remediation and incident review.

**T3:** A valid customer decision terminates retention/usage rights for certain purposes. Source ledger writes a **new deletion decision version**.

**T4:** Processor A deletes/restricts the ticket and issues delete requests for C-02/C-03/C-05. Email D / sent recipient copies and F logs follow distinct retention/legal obligations; Backup G lingers within its reviewed recovery window.

**T5:** C-03 search index briefly still returns the canary marker due to asynchronous indexing lag. C-03 remains **`PENDING`** — never reported as fully deleted.

**T6:** C-03 readback confirms canary marker cleared within supported scope; C-05 vendor acknowledges prompt lifecycle handling, while model artifact retention remains unproven -> record **`PARTIAL/UNKNOWN`** on the affected target.

**T7:** An older backup is restored in a DR test. The recovery controller applies the **current decision ledger** to block ticket resurrection and validates auth/grants/egress before serving.

### 38.6. Accurate status reporting

~~~text
decision_ref: case-deletion-demo-v6
processor_primary: ACTIVE_COPY_VERIFIED_WITHIN_API_SCOPE
attachment_storage: DELETE_ACCEPTED, VERSION_REVIEW_PENDING
search_index: REINDEX_AND_READBACK_VERIFIED
email_copy: RETENTION_REVIEWED, RECIPIENT_OFFLINE_UNKNOWN
ai_prompt: VENDOR_DECLARED_LIFECYCLE, MODEL_ARTIFACT_UNKNOWN
diagnostic_logs: RESTRICTED, EXPIRY_PENDING
backup: IMMUTABLE_EXPIRY_PENDING_WITH_RESTORE_GUARD
overall: PARTIAL
owner: data_protection_vendor_coordinator
~~~

**`PARTIAL` does not automatically signal a breach**; it faithfully conveys what succeeded within verified scope and what lacks complete evidence. Owners determine next obligations and actions based on data categories, retention, and contracts.

### 38.7. Extended incident scenario

Suppose Subprocessor C suffers a credential compromise. Audits show **several search queries**, alongside a 15-minute gap in access logs. Identify **which data classes/tenants reside in the index, query scopes, the role's maximum potential scope, observed exports, and cache/replica copies**. Neither claim the entire dataset was read nor guarantee impact stops at surviving logs; separate **observed, potential, and unknown** alongside sources and evidence.

### 38.8. Key lessons

Subprocessor copy governance succeeds when teams can answer **concretely**: does `support_note` flow to AI; who authorized it; where do search/log/backup copies live; when a customer is deleted, which copies finished/remain pending/are unknown; and during a vendor breach, which tenants and recipients face impact. A plain vendor list alone provides zero data-copy governance.

## 39. Practical exercise: subprocessor copies in an HR and recruiting platform

### 39.1. Scenario prompt

An organization operates **HRIS SaaS, ATS SaaS, payroll provider, electronic-signature provider, cloud drive, email service, AI interview summarization, and business analytics**. The HRIS/ATS systems rely on subprocessors for **object storage, logging, backups, OCR/transcription, search, and messaging**. The company must govern candidate and employee data across the whole chain.

Fields that may appear:

~~~text
employee_ref, candidate_ref, legal_name,
work_email, personal_email, phone,
residential_address, bank_reference,
salary, payroll_period, contract_file_ref,
resume_attachment_ref, interview_audio_ref,
interview_transcript, recruiter_notes,
application_status, job_role, office_location,
retention_ref, deletion_version, updated_at
~~~

Flaws in the current design:

~~~text
1. Only HRIS and ATS appear on the vendor list, omitting the subprocessor chain.
2. ATS sends full resumes, notes, and audio to AI transcription by default.
3. Payroll provider also receives interview notes and private home addresses.
4. OCR/preview files and search indexes are excluded from copy inventories.
5. Logging vendor receives request bodies carrying salary/bank refs.
6. A marketing recruiter app holds an overbroad OAuth scope reading candidate emails.
7. HRIS sandbox clones live data and retains identical live integrations.
8. Primary vendor region is evidenced, while DR/diagnostic regions are unknown.
9. External auditor downloaded a salary CSV whose download link later expired.
10. When ATS deletes a candidate, backups and vector indexes go unchecked.
11. Employee SCIM deprovisioning is treated as erasing every copy.
12. Vendor switches AI/model subprocessors without any review workflow.
13. Incident report pastes full employee dataset into ticket chat.
14. Audits count an accepted DELETE API response as physical erasure.
15. Reverse sync can push deleted candidate profiles from warehouse back into ATS.
~~~

### 39.2. Learner tasks

1. Build a **processor/subprocessor role matrix** per activity without inferring from vendor names.
2. Draw a **recipient and copy graph** across HRIS/ATS -> storage/OCR/search/AI/email/backups.
3. Define **data classes/subject groups**, categorizing direct IDs, financial/employment records, and free-text/audio.
4. Create a **purpose-to-field/recipient matrix** covering payroll, recruiting, e-signatures, messaging, analytics, and AI summaries.
5. Propose **synthetic/redacted alternatives** replacing raw interview content where feasible.
6. Evaluate **privacy, geographic/location, and onward transfer** obligations per copy type.
7. Verify **subprocessor authorizations/change notices** and assign chain owners.
8. Distinguish **known active vs potential access** on OAuth apps.
9. Build a **copy inventory** covering files, OCR, previews, search, vector indexes, logs, backups, and CSV exports.
10. Draft a **YAML governance policy** for ATS -> AI summarization specifying field allowlists, purposes, and retention.
11. Design a **JSON manifest/outcome** for a candidate deletion request.
12. Write a **SQL schema** capturing processors, relationships, flows, copy groups, and per-target outcomes.
13. Write **SQL queries** locating where `bank_reference` could travel or copies lacking deletion methods.
14. Design a **Spring Boot policy enforcement DTO** preventing raw profile leakage to subprocessors.
15. Design an **idempotent deletion coordinator** using current decisions and rollback/restore guards.
16. Resolve **identity mapping** edge cases (candidate re-entering email, multiple ATS accounts, merged records).
17. Differentiate **business application, audit, backup, and legal hold retention** per purpose.
18. Draft an **incident runbook** for an AI subprocessor leaking interview transcripts.
19. Design a **notice/change workflow** triggered when a vendor adds a logging subprocessor in another region.
20. Specify **IAM, key/credential, and support JIT** controls for HR data.
21. Design **DLP controls** across APIs, exports, drive shares, email, AI prompts, and unsupported channels.
22. Author **at least 20 test cases** covering wrong tenants, full-profile leaks, delete ACKs vs backups, stale vector indexes, offline CSVs, and backup restores.
23. Design a **KPI dashboard** measuring field-contract coverage, unknown recipients/copies, retention, evidence freshness, and target dispositions.
24. Plan **offboarding** when replacing an ATS vendor, covering old copies and account closure.
25. List **facts solely `DECLARED`** by vendors (not `OBSERVED`) and explain how to address gaps.
26. Demonstrate that **mapping does not require copying real employee records** — metadata and synthetic canaries suffice.

### 39.3. Suggested purpose-to-recipient matrix

| Activity | Minimum fields/copy | Never send automatically |
| --- | --- | --- |
| **Payroll** | Verified `employee_ref`, approved pay components, payroll period, conditional payout token. | Interview audio, recruiting notes, entire HRIS profile. |
| **ATS email invitation** | Approved candidate address, template/event details. | Full resume, salary history, bank reference. |
| **E-sign** | Approved contract document and signer reference. | Historical candidate evaluations. |
| **AI interview summary** | Task-scoped redacted transcript if authorized, restricted output. | Full raw audio/notes/identity documents when unneeded. |
| **Workforce analytics** | Aggregated counts/buckets with disclosure controls. | Raw salaries, phones, home addresses. |
| **Object storage** | Scoped approved files + ACL/retention metadata. | Separate contact directories when unnecessary. |

### 39.4. Expected deliverables

Learners submit a **role/recipient map, Mermaid copy graph, field-level contracts, YAML/JSON, SQL and Java pseudocode, retention/deletion manifest, change/incident runbooks, test matrix, KPIs, and residual-risk register**. Passing work must clearly separate **approved flows**, **active vs potential copies**, **evidence tiers**, **targets with deletion paths**, and **gaps unobservable outside the vendor**.

## 40. Decision playbook when subprocessors lack technical capabilities

Not every vendor supports **field-level deletion, per-subject lookup, detailed access logs, fixed processing regions, or customer-managed keys**. When capabilities fall short, evaluate **what data can safely be used, alternatives, contract limits, and residual risk** — never fabricate fake evidence.

| Issue | Possible adjustments | If unresolved |
| --- | --- | --- |
| **Cannot granularly delete records inside backups** | Minimize data sent upstream, shorten immutable window, restrict restores, track expiry. | Record `BACKUP_EXPIRY_PENDING/DECLARED`; review obligations/acceptability. |
| **Lacks per-user/per-record read logs** | Narrow access, enforce JIT, inspect API gateway/app audits, tighten vendor account limits. | Document coverage gap and potential exposure; never claim zero access. |
| **Subprocessor region unclear** | Request account/service-specific evidence or pick a region-guaranteed alternative. | Mark `UNKNOWN`; trigger privacy/security/vendor review before high-risk usage. |
| **AI vendor disallows opting out of secondary use** | Withhold raw PII, use redacted/synthetic inputs, disable feature, or switch providers. | Hold/deny flow if it exceeds approved purposes/conditions. |
| **SaaS webhook always sends full payload** | Insert a proxy/mediator stripping fields pre-egress or limit stored fields in SaaS. | Disable flow or reject use case; DLP remains supplementary. |
| **No per-subject deletion API** | Establish vendor support/contract workflow, expiry tracking, verified target list. | Track `PENDING/UNKNOWN` with owner, deadline, and escalation. |
| **No downstream recipient inventory** | Combine contract lists, vendor assurances, scoped technical discovery. | Avoid claiming complete chain coverage; weigh risk/procurement decisions. |
| **Unknown holders of offline exports** | Restrict exports/links, audit managed downloads, require recipient confirmation. | Report `EXTERNAL_UNKNOWN` rather than erased. |
| **Summaries/indexes retain PII** | Classify derived artifacts, reindex/delete, tighten access, or synthesize. | Never downgrade labels simply for being "derived"; hold/review. |
| **Restores can recreate deleted records** | Maintain independent deletion ledger, replay guards, isolated restore gates. | Block restored environments from live serving/egress until reconciled. |

### Decision flow

~~~mermaid
flowchart TD
    NEED["Business processing need"] --> FIELDS["Can purpose be met without sensitive fields?"]
    FIELDS -- "Yes" --> MIN["Drop/aggregate/redact before sharing"]
    FIELDS -- "No" --> AUTH["Is onward recipient/use authorized?"]
    MIN --> AUTH
    AUTH -- "No" --> DENY["Block/replace workflow"]
    AUTH -- "Yes" --> CAP["Can safeguards, lifecycle and evidence meet requirements?"]
    CAP -- "Yes" --> TEST["Test scoped flow and register copies"]
    CAP -- "Partial" --> COMP["Compensating controls and risk/contract review"]
    CAP -- "No" --> DENY
    COMP --> DEC{"Residual risk and conditions approved?"}
    DEC -- "No" --> DENY
    DEC -- "Yes" --> TEST
    TEST --> MON["Monitor change, drift, deletion and incidents"]
~~~

### Exceptions must preserve "default deny"

Every exception requires **business purpose, exact affected data categories, recipient, owner/approver, validity window, compensating controls, `review_due`, cleanup plan, and evidence**. Never create open-ended exceptions covering all future subprocessors or unknown fields. Risk acceptance cannot legitimize activities **prohibited or unauthorized** under applicable rules.

## 41. Common anti-patterns with subprocessor copies

| Anti-pattern | Why it is dangerous | Right approach |
| --- | --- | --- |
| **Inventorying only primary vendors.** | Hides onward chains, logs, backups, AI. | Map recipients + copies across all tiers. |
| **Treating all subcontractors as subprocessors.** | Confuses roles; misses independent processing. | Review roles per activity and purpose authority. |
| **Vendor list = confirmed data transfers.** | Confuses potential access with observed flows. | Separate declared vs observed/tested per account/feature. |
| **Not in vendor list = zero copies.** | Misses shadow connectors, infra, support tools. | Multi-source discovery and coverage gaps. |
| **One `vendor.region` field for all copies.** | Ignores backup/log/support/AI regions. | Track locations per activity/copy. |
| **Cloud vendor HQ in X means data sits in X.** | Processing region differs from headquarters. | Capture verified/declared/unknown location facts. |
| **DPA signed = all onward purposes allowed.** | Contracts do not blanket-cover unreviewed features/uses. | Review purpose-to-field/recipient and account settings. |
| **Processor allowed data -> subprocessor gets all.** | Causes field/row over-sharing at each hop. | Per-hop minimization and explicit flow contracts. |
| **Full-record webhooks across all use cases.** | Leaks secrets/PII into logs and downstream systems. | Purpose-specific DTOs; reject unknown fields. |
| **Letting callers choose destination endpoints.** | Enables arbitrary exfiltration. | Enforce verified destination allowlists. |
| **Issuing read-all OAuth clients with no owner.** | Grants broad ungoverned bulk access. | Enforce scopes, owners, expiries, access audits. |
| **Token revocation = old copies deleted.** | Caches/exports/backups survive token death. | Separate revocation from copy deletion lifecycle. |
| **SSO/SCIM equals full data protection.** | Existing files, offline copies, and APIs persist. | Combine identity controls with copy/retention/deletion graphs. |
| **Encryption = subprocessor cannot touch data.** | Runtime plaintext, key metadata, and support access exist. | Analyze key custody, access paths, and runtime processing. |
| **Subprocessors hold only one primary DB.** | Overlooks search, logs, caches, backups. | Track distinct copy groups by lifecycle. |
| **AI summaries aren't personal data.** | Can retain sensitive inferences/case links. | Classify derived assets and restrict purposes. |
| **Vector embeddings are inherently anonymous.** | Enable linking, retrieval, and membership inference. | Enforce ACLs, deletion/reindexing, risk reviews. |
| **Omitting AI prompts and diagnostics from maps.** | Hides secondary copies and data uses. | Map feature-specific prompts, outputs, and logs. |
| **Assuming no training based on vendor brand alone.** | Plans, accounts, settings, and terms vary. | Verify contract, feature, tier, and date. |
| **Logging raw bodies and scrubbing at SIEM.** | Raw data already touched collectors/queues/staging. | Minimize pre-logging and lock down every hop. |
| **HTTP 200/204 = global physical purge.** | API ACK does not purge backups/replicas. | Track per-target semantic states and evidence. |
| **Primary deleted -> claiming erased everywhere.** | Indexes, previews, DLQs, and exports linger. | Build target manifests and scoped reconciliations. |
| **Vendor support email = verified per-record purge.** | Merely a scoped vendor declaration. | Mark evidence `DECLARED` and follow up. |
| **One `deleted=true` flag for all targets.** | Masks pending, hold, and unknown states. | Track active, backup, and external states separately. |
| **Matching subjects by email and wiping all hits.** | Aliases, reuse, and tenant collisions delete wrong records. | Use verified vendor IDs and scoped mappings. |
| **Ignoring retry queues as unmanaged copies.** | Payloads linger in DLQs and replay post-delete. | Enforce queue lifecycles and stale-event guards. |
| **Soft delete = physical purge.** | Recycle bins allow restoration. | Distinguish non-servable from purge/expiry. |
| **Forcing instant purge of immutable backups.** | Breaks disaster recovery and valid evidence. | Enforce expiry windows, contracts, restore guards, truthful status. |
| **Unpurged backups mean source delete never happened.** | Confuses active logical delete with recovery lifecycles. | Report outcomes per copy type without conflating states. |
| **Restoring old snapshots without checking current ledger.** | Resurrects deleted records. | Maintain independent current decisions and release gates. |
| **Deleting map history upon stopping an integration.** | Destroys lineage needed for DSARs and incidents. | Use `RETIRED` states and retain scoped lineage. |
| **Year-old notice covers future subprocessors forever.** | Chains, regions, and features shift. | Enforce versioned reviews and timely change triggers. |
| **Downgrading classification once data hits vendors.** | Sensitivity does not vanish automatically. | Classify data and derived copies by actual impact. |
| **Treating all aggregates as non-personal.** | Small cells, differencing, and rare cohorts expose individuals. | Enforce disclosure and linkability reviews. |
| **Testing vendor DLP with live support tickets.** | Triggers new unnecessary PII sharing. | Use synthetic canary tenants. |
| **Disabling DLP due to false positives.** | Removes channel guardrails completely. | Tune scopes and add regression tests. |
| **Expecting one DLP tool to watch all cloud flows.** | Vendor internals and offline exports sit outside coverage. | Maintain channel-specific visibility matrices. |
| **Pasting full PII exports into incident tickets.** | Spawns uncontrolled secondary copies. | Use safe evidence refs and restricted forensic vaults. |
| **Never auditing who reads copy registers.** | Lineage maps themselves leak relationships. | Enforce case-scoped access and audit-of-audit. |
| **Retaining copy registers indefinitely without policy.** | Linkable metadata gets over-retained. | Apply lifecycles/retention to governance records. |
| **Having a `copy_ref` proves physical existence.** | Registries can go stale or stay declarative. | Track evidence state and `last_verified_at`. |
| **No `copy_ref` guarantees zero copies.** | Discovery gaps hide copies. | Track monitoring/`UNKNOWN` gaps with owner reviews. |
| **Using low risk scores to override banned flows.** | Violates purpose and authority boundaries. | Enforce hard allow/deny before risk prioritization. |
| **Scoring 100% retention solely from `policy_ref`.** | Leaves actual purge/expiry unproven. | Distinguish configured state from observed outcome. |
| **Skipping subprocessor offboarding after closing account.** | Backups and third-party exports persist. | Enforce contract assistance and per-copy reconciliation. |
| **Never testing restored data against deletions.** | Stale snapshots re-share erased data. | Run isolated DR tests against current ledgers. |
| **One blanket letter suffices for all subjects.** | Omits target scope and limitations. | Document scoped manifests, methods/dates, and evidence quality. |

## 42. Subprocessor copy operational checklist

### A. Roles, purposes, and recipients

1. **Are exact business activities and processing purposes defined for every flow?**
2. **Have controller, processor, subprocessor, and independent recipient roles been reviewed per activity?**
3. **Are multi-tier relationship graphs and nested vendors mapped?**
4. **Does the subprocessor chain specify exact account, plan, feature, and region scope?**
5. **Do all recipients/activities carry assigned owners, contracts, and approval refs?**
6. **Are observed active, potential, declared, retired, and unknown states separated?**
7. **Are notification, review, and objection workflows established for subprocessor changes?**
8. **Are unauthorized/prohibited flows denied regardless of risk scores?**
9. **Are real recipient entities verified rather than relying on commercial brand names?**
10. **Do contracts cover scoped data-use, security, assistance, retention, deletion, and incident paths?**

### B. Data minimization and classification

11. **Does every onward flow specify source, destination, direction, purpose, and data categories?**
12. **Do field, row, tenant, and time scopes enforce explicit contracts with unknown=deny defaults?**
13. **Do sensitivity labels propagate onto derived, indexed, and logged copies?**
14. **Are direct IDs, secrets, and unrelated notes stripped prior to egress when unneeded?**
15. **Do policies govern free text, JSON blobs, attachments, OCR layers, and media?**
16. **Are subprocessor-specific transformations and recipient allowlists tested?**
17. **Are volume/bulk-export guards, side-effect checks, and credential scope tests enforced?**
18. **Are small-group/aggregate disclosure and linkability risks reviewed when minimizing?**
19. **Do new purposes (AI, model training, marketing) trigger independent evaluations?**
20. **Are data and metadata inside copy registers properly classified and protected?**

### C. Copy inventory and technical controls

21. **Do entries record `copy_ref`, `flow_ref`, `source_asset`, `parent_copy`, and subprocessor account refs?**
22. **Are primary records, attachments, previews, search indexes, and replicas mapped?**
23. **Are caches/CDNs, queues/DLQs, webhook retries, logs, and support diagnostics covered?**
24. **Do backup/DR/immutable copy groups track separate lifecycles?**
25. **Are AI prompts, outputs, embeddings, feedback, and model data-use mapped?**
26. **Are exports, guest links, offline downloads, and partner copies governed per visibility?**
27. **Do subprocessor roles and tenant/field/object permissions follow least privilege and undergo review?**
28. **Is evidence captured for endpoints/certificates/TLS, scopes, keys/KMS grants, and support JIT?**
29. **Are plaintext and key planes protected beyond simply checking encryption at rest?**
30. **Is source-side log minimization active, keeping raw payloads/secrets out of diagnostics?**
31. **Do DLP/SSPM/CASB or equivalent tools declare channel-by-channel coverage and blind spots?**
32. **Are storage, processing, backup, diagnostic, and support locations assessed separately?**
33. **Do `UNKNOWN` recipients, locations, or copies carry assigned owners, due dates, and risk treatments?**

### D. Retention, deletion, and restoration

34. **Does every copy track owner, purpose, retention trigger/ref, expiry, and legal hold controls?**
35. **Do subject requests and retention events generate versioned target manifests?**
36. **Do identity mappings rely on tenant/vendor IDs and confidence scores instead of naive email matching?**
37. **Does the state machine separate accepted, non-servable, active verified, backup pending, and unknown?**
38. **Are vendor support and contractual escalation paths defined where deletion APIs do not exist?**
39. **Does an independent current deletion ledger sit apart from old backups with strict access/retention?**
40. **Do CDC pipelines, queues, retries, and restores prevent recreating deleted data?**
41. **Do legal holds define scope, approver, expiry/review dates, and bars against unrelated reuse?**
42. **Are immutable backups managed via expiry windows and restore guards with proper evidence?**
43. **Are per-target outcomes reconciled without equating accepted API calls with physical erasure?**
44. **Do vendor offboarding runs revoke access, halt syncs, and handle legacy copies?**
45. **Are unverified offline/external copies prevented from being falsely marked complete?**

### E. Assurance, incidents, and operations

46. **Do synthetic canary tests verify field-level onward sharing?**
47. **Do negative tests verify wrong recipients/tenants, unapproved fields/nested JSON, and synthetic secrets?**
48. **Are search indexes, previews, caches, and queues re-tested after source deletion?**
49. **Are immutable backups/restores tested against current deletion decisions?**
50. **Are OAuth revocation and copy cleanup verified as two distinct processes?**
51. **Are AI features tested for prompt processing, logging, indexing, and model artifact limits?**
52. **Are role/access shifts, subprocessor notices, and region migrations monitored?**
53. **Does evidence log method, source/date, version, scope, and known limitations?**
54. **Is a risk-based review cadence alerting on stale facts and unknowns active?**
55. **Does the incident runbook query incident-time graphs and protect forensic evidence?**
56. **Are observed transfers, potential access, inferred impacts, and unknown scopes reported separately?**
57. **Is audit-of-audit enabled on copy registries, identity maps, deletion manifests, and exports?**
58. **Do KPIs report field/purpose coverage, copy retention, deletion outcomes, and evidence freshness with honest denominators?**
59. **Are negative side effects (zero egress on deny, zero stale replays) verified?**
60. **Are legal/vendor/risk limits honored without claiming full control beyond observable reality?**

## 43. Summary

A **subprocessor copy** is more than a secondary file sitting in cloud storage. It can be a **business record, derived AI summary, search index, telemetry stream, cache entry, email copy, replay queue, export, backup, or support artifact** maintained by another party in the processing chain. One initial sharing event can spawn multiple copies carrying distinct **purposes, authorized readers, locations, retention schedules, and deletion paths**.

Within the **Third-party** chapter, start from the **activity-specific role and recipient chain**, bind explicit **field/row/tenant/purpose contracts to every onward flow**, and build complete **copy lineage** from the source through processors, subprocessors, and lifecycle-distinct copy groups. **Classify data and derived assets**, drop unnecessary fields before sending, curb secrets and privileged access, and verify **account settings, vendor contracts, and geographic/processing facts** wherever observable.

Deletion requests and contract terminations require **per-target manifests and outcomes** — never concluding simply because a "processor API returned success." Track **active records, indexes, caches, logs, AI prompts/outputs, exports, backups, and nested recipients**, block **restore/replay resurrection**, and distinguish **logical deletion, valid holds, backup expiry, external pending items, and unverified unknowns**.

Within **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, the goal is not memorizing the longest vendor roster, but **proving strictly necessary data was shared for valid activities, governing every generated copy, and truthfully reporting control coverage through end-of-life**. Where vendors omit detailed logs, locations, or deletion proof, record **`PARTIAL/UNKNOWN` with owners and follow-ups** rather than fabricating false certainty that every copy is gone or free of sensitive data.
