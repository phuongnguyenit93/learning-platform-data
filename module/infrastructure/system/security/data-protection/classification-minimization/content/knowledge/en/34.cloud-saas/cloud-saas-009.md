# Provider Copy: Governing Data Copies Held by Cloud and SaaS Providers

## Learning Objectives

After this lesson, learners can:

1. Explain what a **provider copy** is and distinguish customer-submitted data in Cloud/SaaS from internal copies spawned by the provider, subprocessors, or external integrations.
2. Inventory **primary data, replicas, backups, snapshots, caches, object versions, search indexes, telemetry, support captures, diagnostic dumps, exports, AI/analytics derivatives, and disaster-recovery copies** by purpose.
3. Design **data flows and trust boundaries** from applications to providers, regions, subprocessors, and onward recipients without assuming one region setting keeps every copy in one place.
4. Apply **classification, purpose limitation, field/row minimization, masking, pseudonymization, and recipient allowlists** prior to outbound transfers.
5. Distinguish **access rights of tenants, provider services, provider support, subprocessors, integrations, and backup administrators**, building least-privilege controls with auditing.
6. Read and specify requirements for **contracts/DPAs, subprocessor notices, data locations, backups/retention, deletion, incidents, exports, offboarding, and evidence**, never assuming identical terms across services.
7. Distinguish **logical deletion, soft delete, provider purge, version cleanup, backup expiration, crypto-erasure, and physical erasure**, recognizing where byte-level verification is impossible.
8. Design **restore reconciliation** so older snapshots cannot resurrect deleted records or revoked permissions.
9. Write **Mermaid diagrams, YAML policies, SQL inventories/ledgers, Java/Spring Boot pseudocode, API contracts, Gherkin scenarios**, and tests for provider-held copies.
10. Evaluate **residual risk, shared responsibility, vendor changes, legal holds, exit portability, provider incidents, and the gap between stated policy and evidenced execution**.

> **Principle:** Data leaving a system for a Cloud/SaaS provider can spawn many **copies with different storage locations, processors, purposes, and deletion timelines**. Knowing "data sits in the cloud" or clicking "Delete" in the UI is **insufficient** to conclude all copies are gone. Minimize data prior to egress, define per-destination accountability, enforce lifecycles, and report strictly within verified scope.

This lesson belongs to the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, which covers designing data classification and minimization policies from inventory and sensitivity labeling to purpose/sharing boundaries, masking, collection limits, retention, deletion, and lifecycle protection of logs, copies, and test data.

**Limitations:** All configurations, timeframes, contractual terms, and examples below illustrate design patterns. Legal duties, controller/processor roles, cross-border transfer rules, erasure rights, backup rules, legal holds, and proof standards depend on jurisdiction, contract, service, and purchased features. Never infer that one provider supports a capability just because another service does.

## 1. What Is a Provider Copy?

A **provider copy** is any copy or representation of data stored, transmitted, replicated, or derived inside a service provider's infrastructure or an onward processor while delivering Cloud/SaaS functionality.

For example, when an enterprise uploads customer support tickets to a CRM SaaS, the provider may hold:

- Primary ticket records in a tenant database.
- High-availability replicas.
- Search indexes storing portions of ticket text.
- Caches or precomputed summaries.
- File attachments and object versions.
- Backup snapshots for recovery.
- Diagnostic logs and error traces.
- Temporary export artifacts.
- Support troubleshooting artifacts.
- Copies powering approved analytics or AI features.
- Copies held by approved subprocessors or integrations.

Do not assert **every provider creates every copy listed above**. Use this list as an investigation checklist inside your **data map** grounded in the actual service, config, and contract.

### 1.1. A Provider Copy Is Not Always the Same File with a Different Name

A search index, vector embedding, call transcript, audit event, or hashed identifier derived from source data can remain linkable to individuals and still requires classification and retention assessment.

### 1.2. Internal Copies vs. Onward Copies

Copies inside one provider account may still span distinct regions or service tiers. Copies inside external subprocessors or customer-authorized integrations introduce **separate processing paths and obligations**.

### 1.3. Why Subject Deletion Exceeds API Delete

Calling `DELETE` on a primary object removes it from active serving paths, yet leaves immutable backups, archived diagnostics, message queues, downloaded exports, and previously notified recipients untouched.

### 1.4. Provider-Managed Still Requires Accountability

Even when customers cannot manage internal replicas or backups directly, contracts and inventories must establish **who is accountable, retention terms, deletion rules, reporting, and safe restore behavior**.

## 2. Distinguishing Commonly Conflated Copy Types

| Type | Common Purpose | Characteristics | Key Risks |
|---|---|---|---|
| **Primary** | Core SaaS delivery | Active serving dataset | IAM, tenancy, use beyond purpose |
| **Replica** | Availability / read scaling | Mirrors primary with replication lag | Stale reads after revoke/delete |
| **Backup** | Outage/error recovery | Point-in-time, multi-generation | Over-retention, restore resurrection |
| **Snapshot** | System state capture | May combine raw data and config | Cloning/rollback into new environments |
| **Object version** | Versioning / rollback | Old versions persist post-overwrite/delete | Delete markers leave prior versions intact |
| **Cache** | Latency / throughput | Easily refilled | Wrong TTLs, stale data, edge nodes |
| **Search index** | Search / ranking | Text, metadata, chunks | Confusing index cleanup with primary delete |
| **Log / trace** | Operability / security | Free-form fields, many sinks | Raw payloads, tokens, long retention |
| **Temp artifact** | ETL / export / processing | May live only minutes | Crashes/retries spawn orphan files |
| **Data warehouse** | Reporting / analytics | Periodic copies/derivatives | Purpose creep, indirect inference |
| **AI / RAG copy** | Search / summarization / evals | Embeddings, prompts, outputs | Cross-tenant retrieval, vendor retention |
| **Support capture** | Debugging / escalation | Dumps, screenshots, tickets | New recipients and raw PII |
| **Subprocessor copy** | Delegated operations | Outside tenant admin UI | Location, onward disclosure, deletion proof |
| **Customer-created export** | Downloads / BI / backups | Downloader controls new copy | Provider delete never recalls exports |
| **DR environment** | Failover / recovery | Stale data and legacy config | Resurrects old permissions and deleted records |

### 2.1. A Replica Is Not a Backup

Replicas track primary mutations closely—including accidental deletes—whereas backups preserve historical states for recovery. Both hold sensitive copies yet serve different purposes and deletion mechanics.

### 2.2. Indexes and Caches Lag Behind Primary Stores

A provider may delete a primary record while search indexes, preview caches, AI embeddings, or thumbnails lag behind. Map propagation dependencies and verify how out-of-policy serving is halted.

### 2.3. Logs Are Not Automatically Anonymous

Logs carrying `requestId` remain linkable via correlation tables; logs holding full URLs, headers, emails, or stack traces can be just as sensitive as primary records.

### 2.4. Exports Cross Into a New Control Boundary

When a user exports a CSV and drops it into a shared drive, primary deletion inside the SaaS vendor no longer governs that file. Data maps and offboarding need to track **who downloaded it, where it sits, and for what purpose**.

## 3. Where Do Provider Copies Sit in the Architecture?

~~~mermaid
flowchart TD
    U["Authorized application user"] --> A["Customer application / policy gate"]
    A --> M["Minimize and classify before egress"]
    M --> G["Approved Cloud/SaaS API"]
    G --> P[("Provider primary store")]
    P --> R[("Replicas / HA")]
    P --> B[("Snapshots / backup / DR")]
    P --> C["Caches / indexes / derivatives"]
    P --> O["Operational logs / support tools"]
    C --> AI["Search / analytics / AI feature"]
    O --> S["Approved support / subprocessors"]
    AI --> S
    P --> E["Customer-approved integrations / exports"]
    R --> L["Lifecycle controls"]
    B --> L
    C --> L
    O --> L
    S --> L
    E --> X["Customer/onward-recipient lifecycle"]
    L --> V["Evidence and restore reconciliation"]
~~~

This diagram shows possible branches, **not confirmation** that any specific vendor runs all of them. In live data maps, record verified edges and mark unclear paths `UNKNOWN`.

### 3.1. Four Data Paths

1. **Input path:** Application transmits data to the provider.
2. **Serving path:** Provider stores/reads data to serve users.
3. **Internal copy path:** Provider duplicates data for ops, recovery, or features.
4. **Onward path:** Data or outputs reach subprocessors, integrations, admins, or exports.

### 3.2. Every Path Needs Its Own Purpose and Actor

Availability replicas differ fundamentally from AI ticket summarizers or support engineers pulling diagnostic archives. Never group them under a blanket "provider can use all data" rule.

### 3.3. Data Crosses Boundaries Silently

Choosing "Region A" for a primary database says nothing about support access locations, billing data, control-plane logs, CDN edges, subprocessors, or backups. Verify **per service, data category, and data plane**.

## 4. Data Inventory: More Than Listing Vendor Names

A minimal provider inventory captures:

| Field | Question Answered |
|---|---|
| `provider_ref/service/feature` | Which service and specific feature handle the data? |
| `customer_owner` | Which internal team owns the vendor relationship? |
| `primary_data_categories` | Contact, location, financial, documents, secrets...? |
| `derivative_categories` | Indexes, embeddings, scores, telemetry, outputs...? |
| `purpose` | Why is each category sent and retained? |
| `relationship/roles` | What roles do customer, provider, and subprocessor play? |
| `resource_scope` | Tenant, record, subject, or department boundaries? |
| `allowed_fields` | Which exact fields are genuinely required? |
| `storage/copy types` | Primary, replica, backup, cache, log, export...? |
| `regions/locations` | Verified processing, storage, and access zones? |
| `recipients/subprocessors` | Who else receives or can access data? |
| `provider_support_access` | Support terms, roles, and auditing? |
| `encryption/key custody` | Transit/at-rest protection and key ownership? |
| `retention_anchor` | From what event does retention begin counting? |
| `deletion_trigger` | Record deletion, account closure, contract end? |
| `deletion_semantics` | Logical, purge, backup expiry, crypto-erasure...? |
| `hold/exception` | Any preservation scopes or regulatory duties? |
| `evidence_source` | Config, contract, API status, audit, assurance? |
| `owner_review_due` | Next scheduled review date? |
| `unknowns` | Unanswered gaps and assigned owners? |

### 4.1. Inventory by Feature

A single SaaS suite may bundle core CRM, BI dashboards, file attachments, AI summaries, and support diagnostics. Turning on a new feature spawns new copies and recipients—track **by feature and flow**, not one row saying "SaaS X."

### 4.2. An API Hostname Does Not Prove Total Data Locality

An API endpoint hostname reflects ingress, not where replicas, backups, support logs, or subprocessors live. Verify authoritative configs and contracts per feature.

### 4.3. Unverified Copies Must Be Governed Explicitly

If a provider omits diagnostic log regions or residual backup timelines, record `UNVERIFIED` alongside an owner, question, and conditions for ongoing use—never assume "none" just because the UI lacks a settings tab.

## 5. Processing Purposes and Pre-Transfer Minimization

### 5.1. Separate Approved Use Cases

For example, a commerce system uses Cloud/SaaS providers for:
- Email notifications.
- Customer support ticketing.
- Order analytics.
- Document storage.
- Fraud signal processing.

Each use case carries distinct fields, retention, recipients, and risk—never ship full `CustomerEntity` payloads everywhere.

### 5.2. Necessity Matrix

| Data Field | Email Provider | Support SaaS | Analytics SaaS | Object Storage |
|---|---|---|---|---|
| `customerEmail` | Only needed delivery address/channel | Only if workflow requires | Not by default | Not by default |
| `customerPhone` | No | Conditionally for approved cases | No | Not by default |
| `shippingAddress` | No | Approved delivery cases only | Generalized/synthetic if needed | Approved document purposes only |
| `orderStatus` | Allowed in templates | Allowed | Appropriate aggregates | Not by default |
| `productGroup` | Optional | When needed | When needed | Not by default |
| `paymentSecret` | **Never send** | **Never send** | **Never send** | Never store as plain doc |
| `opaqueCustomerRef` | Scoped correlation when needed | Allowed | Pseudonym when needed | Reviewed metadata |
| `supportFreeText` | No | Minimized per case | No | Per document policy |
| `marketingConsent` | Related purpose only | Not by default | Approved only | Not by default |

This matrix is an illustrative guide, never blanket approval to transmit any field in production.

### 5.3. Source-Side Minimization

An email-notification API integration needs only an approved recipient channel and template variables—omit `customerOrderHistory`, full `shippingAddress`, and customer auth tokens even when the vendor SDK accepts arbitrary JSON.

### 5.4. Synthetic First When Testing

Test vendor integrations with fake recipients/IDs, sandbox APIs, synthetic attachments, and mock responses. Vendor sandboxes are not safe harbors for raw production PII.

### 5.5. External Sharing Is a Distinct Decision

Internal read access to raw orders does not authorize streaming raw orders to third-party analytics. Crossing into a provider crosses a **trust and recipient boundary** requiring independent approval.

## 6. Classification and Label Propagation

### 6.1. Labels Follow Content, Not Bucket Names

Illustrative taxonomy:

~~~yaml
field_policy:
  orderStatus:
    sensitivity: INTERNAL
  customerEmail:
    sensitivity: RESTRICTED_PERSONAL
  shippingAddress:
    sensitivity: RESTRICTED_PERSONAL
  paymentSecret:
    sensitivity: SECRET
    egress_action: OMIT
  supportNote:
    sensitivity: UNSTRUCTURED_REVIEW
~~~

Never assume a field turns `PUBLIC` simply because it sits in a container named `shared-public` or because the provider encrypts storage.

### 6.2. Derived Data Still Needs Assessment

Analytics scores, embeddings, search snippets, and masked IDs remain subject-linkable. Re-evaluate output classification based on actual residual risk rather than exempting derivatives from obligations.

### 6.3. Field, Object, and Copy Labels

If a ticket holds a benign status alongside an attachment containing highly restricted records, overall classification, permissions, and backup placement must match the highest sensitivity component or split representations—never adopt the lowest label.

### 6.4. Provider Metadata Can Be Personal Data

Object keys, URLs, filenames, tags, audit columns, user refs, and billing/support notes reveal sensitive facts even when file bytes are encrypted. Minimize **both metadata and logs**.

### 6.5. Unknown / Newly Added Fields

When source schemas evolve, generic serializers accidentally forward new fields. Enforce explicit allowlists and schema-drift gates: unknown fields are **rejected or held for review**, never shipped automatically.

## 7. Trust Boundaries and Shared Responsibility

### 7.1. Responsibility Varies by Service Model

In SaaS, providers operate application/infra stacks while customers configure tenants, users, data ingestion, integrations, and access rights. IaaS/PaaS split lines differently. Extract the **actual responsibility matrix from service contracts and docs** rather than assuming one generic chart fits all vendors.

### 7.2. Common Customer Controls

- Send strictly permitted data.
- Bind tenant, resource, purpose, and access conditions.
- Manage users, roles, OAuth scopes, secrets, and API tokens.
- Configure supported exports, retention, backups, and feature toggles.
- Execute data subject requests and offboarding workflows.
- Monitor user-installed integrations, shared files, and client downloads.
- Audit customer-owned administrative privileges.

### 7.3. Provider Controls Requiring Verification

- Datacenter, replication, and recovery architectures.
- Internal staff access and support workflows.
- Backup/snapshot policies and restore mechanics.
- Subprocessor governance.
- Encryption and key custody.
- Incident notice and investigative support.
- Retention and deletion behavior.
- Evidence, assurance reports, and change notices.

### 7.4. Never Equate Invisibility with Erasure

When customers cannot inspect internal provider backups directly, failing to see a record in the UI proves nothing about disk bytes. Anchor claims in contracts, API/console semantics, assurance reports, and clear boundaries between **observed** and **provider-attested** states.

## 8. Provider Roles, Contracts, and Obligation Scopes

### 8.1. Evaluate Roles Per Processing Activity

A vendor may process customer records to deliver a service while also processing account, billing, or security metadata for its own operations. Roles and obligations vary by activity, jurisdiction, and contract—never assign one static controller/processor badge to all data flows.

### 8.2. Contractual Clauses to Clarify

| Clause Group | Key Questions |
|---|---|
| Purpose / instructions | What may the provider use customer data for? |
| Data categories | Which exact fields and records fall inside scope? |
| Location / transfers | Where may primaries, backups, support, and subprocessors sit? |
| Subprocessor governance | Who are they, how are changes notified, and what objection rights exist? |
| Access & confidentiality | Which provider staff may view data, why, and under what audits? |
| Security controls | Encryption, tenant isolation, incident handling, security testing? |
| Retention | What rules govern active, soft-deleted, archived, and backup copies? |
| Deletion / return | How do deletions/returns handle requests, termination, holds, and proof? |
| AI / secondary use | Can inputs/outputs feed training, evaluation, or product improvement? |
| Incidents | Notice timelines and what affected copies/recipients are disclosed? |
| Audit / assurance | What docs, certifications, or audit support apply? |
| Exit / portability | Export formats, completeness, deadlines, and residual deletion? |
| Legal requests | How are governmental/authority data demands notified or handled under law? |
| Backups / DR | What restrictions apply to recovery copies and restores? |

### 8.3. One Certification Does Not Prove Everything

Assurance reports help only within their exact **service, region, period, and exceptions**. They never prove Feature X skips creating secondary copies or that a specific deletion finished.

### 8.4. Convert Vague Clauses into Operational Questions

"Data deleted per policy" omits which policy, what clock anchor, which backups, what exceptions, and how deletion is verified. Log concrete gaps and obtain authoritative documentation.

## 9. Subprocessors, Onward Transfers, and Integrations

### 9.1. Recipient Chains

~~~mermaid
flowchart LR
    C["Customer application"] --> P["Main SaaS provider"]
    P --> S["Approved subprocessor"]
    S --> T["Further approved service, if applicable"]
    C --> I["Customer-installed integration"]
    P --> A["Provider support / diagnostics"]
    I --> E["External recipient/export"]
~~~

Verify every branch per feature—never assume all customer data flows indiscriminately to every subprocessor.

### 9.2. Subprocessors Differ from Customer-Installed Integrations

Subprocessors operate under the primary vendor's service delivery chain. A marketplace app installed by a customer admin often acts as an **independent third-party recipient** with separate terms and scopes—distinguish them in your inventory.

### 9.3. Constraining Onward Sharing

- Limit subprocessors strictly to approved purposes.
- Minimize data categories shared per vendor.
- Enforce location, transfer, access, and security requirements.
- Maintain change notification and review processes.
- Preserve rights to reconfigure or terminate when risk exceeds thresholds.
- Cascade retention and deletion duties down the chain within scope.

### 9.4. Over-Scoped Marketplace Apps

A marketplace widget requesting full contacts, files, and audit logs just to show a tiny UI badge violates necessity. Audit OAuth scopes, recipient identity, token TTLs, target endpoints, and access history.

### 9.5. "We Do Not Sell Your Data" Is Insufficient

A promise not to sell data rarely settles whether data feeds product improvement, AI features, troubleshooting, support, telemetry, or conditional third-party processing. Verify every specific purpose.

## 10. Data Residency, Replication, and Remote Access

### 10.1. Residency Has Multiple Dimensions

Separate:
- **Storage location:** where do raw bytes rest in datacenters?
- **Processing location:** where does compute execute?
- **Access location:** from where do ops/support staff access data?
- **Transfer route:** which networks/intermediaries carry traffic?
- **Backup/DR location:** where do snapshots and recovery regions live?
- **Metadata location:** where do control planes, billing, logs, and telemetry sit?

### 10.2. Region Pinning Rarely Covers Everything Automatically

A tenant's primary DB may sit pinned in Region A while support logs, CDN edges, backups, or AI features follow other rules. Base conclusions strictly on **verified service-specific docs, configs, and contracts**.

### 10.3. Multi-Region HA and DR

Where replication serves recovery/availability, verify:
- Region pairs and permitted movement.
- Lag and consistency guarantees.
- Whether failover preserves access/actor boundaries.
- Whether old snapshots replay deleted records.
- Backup and restore retention rules per region.
- Whether restricted datasets need dedicated geo-fencing or approvals.

### 10.4. Remote Support Crossing Regions Without Moving Bytes

A support engineer viewing Region A records from abroad may leave primary files stationary yet crosses a **remote access/processing boundary** requiring review under applicable policies.

### 10.5. Checkboxes Do Not Capture Egress Paths

If an app routes attachments through an external scanner or transcoder, processing may exit the primary region. Verify the full end-to-end path, not just storage bucket region.

## 11. Feature-Specific Provider Copies: Search, Previews, Caches, and Indexes

### 11.1. A Single Feature Can Spawn Many Representations

Uploading one support file can trigger:
- Thumbnail and preview generation.
- Search indexing and text snippets.
- OCR or audio transcription.
- Machine translation or classification.
- DLP scanning.
- Viewing/download caches.
- CDN edge distribution.
- Async worker queues.
- AI summarization or RAG ingestion.

Clarify for each representation whether it is **created, retained, transferred, or deleted** within scope—never assume every service generates all of them.

### 11.2. Previews Can Leak Unsanitized Originals

A masked UI thumbnail does not guarantee clean underlying PDFs, text layers, EXIF tags, or OCR outputs. Handle **raw contents, hidden layers, and metadata** wherever features process or export files.

### 11.3. Search Indexes Are Queryable Copies

If deleting a support ticket leaves its snippet searchable with a customer phone number, logical deletion failed across serving paths. Track **index update lag, reindexing mechanics, and search ACLs**.

### 11.4. Client and CDN Caches

Purging a provider's central store cannot erase user screenshots, downloads, offline browser caches, or independent CDNs. Separate **provider-managed assets** from **recipient-controlled copies**.

### 11.5. Derivatives Inherit Content Sensitivity

Translations, OCR extracts, and AI summaries are not anonymous. Translating a confidential contract produces confidential output governed by the same sensitivity and purpose rules.

### 11.6. Feature Toggles Spawn New Lifecycles

Turning on search indexing, AI assistants, or exports alters data flows—"included free in your plan" never exempts new processing purposes or retention copies.

## 12. Provider Support, Diagnostic Dumps, and Incident Artifacts

### 12.1. Support Engineers Act as Recipients

Support tooling can expose metadata, configs, logs, or customer payloads to vendor staff. Separate **technical support access capability** from what contract terms and a specific case authorize.

### 12.2. Support Tickets and Attachments

Users frequently paste risky artifacts into tickets:
- Production SQL dumps.
- Error traces carrying `Authorization` headers.
- Screenshots showing emails or phones.
- Lists of customer IDs.
- Private keys or API tokens in config snippets.
- Invoices or sensitive records.

Minimize upfront: use synthetic repros, scrubbed screenshots, safe error codes, trimmed traces, and masked placeholders.

### 12.3. Diagnostic Captures Have Independent Lifecycles

Whenever a provider collects crash dumps or log bundles for a ticket, ask:
- Who can view them?
- How long are they kept?
- Can staff export them or route them to subprocessors?
- Are they copied into the vendor's support CRM/issue tracker?
- Does closing the ticket trigger automatic deletion?
- Could holds or incident preservation alter cleanup?

### 12.4. Break-Glass and Customer Lockbox Controls

Some providers offer customer-approved JIT support access or lockbox gates. Verify actual availability by plan tier and configuration; where active, enforce **time-boxed, case-scoped, audited sessions** with post-session reviews.

### 12.5. Redacting Screenshots Safely

Drawing a black box over an email in a PDF or screenshot may leave text layers, thumbnails, console buffers, or original image layers intact. Use format-verified redaction or synthetic data.

### 12.6. Closing a Ticket Does Not Purge Backups

Closed tickets often remain under legitimate support/incident retention windows. Set explicit accountability and expectations rather than promising instant byte wipe where providers cannot do so.

## 13. Telemetry, Logs, Audits, and Operational Copies

### 13.1. Logging Spawns New Copies

Cloud/SaaS platforms gather:
- API access logs.
- Sign-in and security audits.
- Application error logs.
- Database query logs.
- Tracing spans and attributes.
- Feature usage telemetry.
- Abuse/fraud detection signals.
- Billing/usage metadata.
- Support diagnostics.
- Distributed message traces.

Each carries distinct purposes, fields, and retention—never lump them together as generic "provider logs."

### 13.2. Raw Payloads in Logs Pose High Risk

Passing a full `CustomerEntity` into an SDK can cause request-body logging, validation exceptions dumping `rejectedValue`, and retry queues holding raw JSON. **Minimize before egress** and configure safe logging rather than trusting index TTLs.

### 13.3. Classifying Telemetry Data

`OrderRef`, IP addresses, URL paths, search terms, User-Agent fingerprints, session IDs, and billing refs remain linkable—never label all usage telemetry `INTERNAL_PUBLIC`.

### 13.4. Provider Internal Logs vs. Customer Audit Exports

Customer-accessible tenant audit APIs differ from provider-internal operational logs. Deleting tenant events in a dashboard says nothing about internal vendor log backups.

### 13.5. SIEM and Observability Forwarding

Shipping SaaS logs to a customer SIEM or third-party observability vendor creates an **onward copy** with its own permissions, region, retention, and deletion rules. Halting forwarding never removes historical ingested events.

### 13.6. Retention Driven by Label and Purpose

Verbose debug logs should not share lifecycles with minimal security audit trails. Under legal holds, preserve **scoped evidence** instead of freezing raw debug logs indefinitely.

## 14. Exports, Webhooks, SDKs, and Customer-Installed Integrations

### 14.1. Provider-Generated Exports

When SaaS generates CSVs, Excel sheets, PDFs, JSON snapshots, DB dumps, or download links, track:
- Who requested it and why?
- Which fields, rows, and tenants are inside?
- How long does the file persist on provider servers?
- Who can use the download link and when does it expire?
- Do file replicas or object versions exist?
- Who downloaded or forwarded it?
- Are download logs and audits available?

### 14.2. Exports Lose Source Labels

CSV exports strip database sensitivity tags; a customer contact file sitting on a laptop stays sensitive. Enforce labeling and access controls or minimize before export.

### 14.3. Webhooks Push Persistent Copies

Emitting full records in webhooks transmits extra fields to downstream endpoints, retry queues, and DLQs. Keep event contracts to **minimal references** rather than full entities.

### 14.4. SDK Auto-Capture Settings

Cloud/SaaS SDKs frequently attach headers, bodies, cookies, IPs, device IDs, session replays, or screenshots automatically. Inspect and disable unsafe default capture settings prior to production deployment.

### 14.5. OAuth Grants and Scopes

Integrations holding `read-all-contacts` or `export-all-orders` pull far more data than needed. Enforce least-privilege scopes, bounded credential lifetimes, and tenant/action approvals—vendor platform features never replace app-level authorization.

### 14.6. Disconnecting Integrations Does Not Recall Exports

Revoking an OAuth token halts future reads without deleting CSVs or caches already copied by a third-party app. Follow up with contractual/data-flow deletion requests within scope.

## 15. AI Features, Model Providers, and Derived Copies

### 15.1. Copies Created by SaaS AI Features

AI capabilities can spawn:
- Prompts and conversation histories.
- Retrieved RAG documents/chunks.
- Embeddings and vector indexes.
- Model completions and summaries.
- Tool-call arguments and responses.
- Evaluation and human-feedback artifacts.
- Response caches and telemetry.
- Generated user-facing files.

Never assume a vendor does or does not train on customer data—**verify exact product, plan tier, account settings, and contract terms**.

### 15.2. Provider Copies vs. Model Memorization

Logged prompts are explicit data copies; memorization embeds training data into model weights, carrying different mechanics and remediation paths. Deleting prompt logs never proves data vanished from trained weights.

### 15.3. Training and Evaluation Require Separate Purpose Approval

Ticket data submitted for customer support is not automatically cleared for model training, benchmarking, or product improvement. Verify permitted uses, opt-in/out settings, and lineage.

### 15.4. Embeddings Are Not Automatically Anonymous

Vector embeddings retain semantic meaning and potential inversion/membership risk. Classify embeddings alongside sources and include them in deletion, reindexing, and restore flows.

### 15.5. RAG Deletion

When deleting or restricting a source document, verify:
- When document chunks leave the vector index.
- What persists inside retrieval caches.
- Where generated summaries/completions reside.
- How provider logs and feedback copies behave.
- Whether users can still view old generated answers.
- Whether backup restores rehydrate deleted chunks.

### 15.6. AI Outputs Constitute Onward Disclosure

Even when backends guard data properly, models can emit raw contacts, internal paths, or secrets in answers or tool calls. Enforce **current actor/record/purpose/output checks** prior to rendering or tool execution rather than relying solely on "do not disclose" prompt instructions.

## 16. Analytics, Warehouses, and Derived Provider Copies

### 16.1. BI Pipelines Duplicate Data Widely

- Scheduled ETL/ELT jobs.
- Materialized views.
- Query result caches.
- Extracted datasets.
- Dashboard snapshots and scheduled emails.
- User-built ad-hoc reports.
- ML feature stores and scores.
- Temporary join tables.
- Third-party BI connectors.

### 16.2. Reduce Data Before the Warehouse

If analysts only need product counts, push source-side projections/aggregates to BI instead of syncing full `CustomerEntity` tables, shipping addresses, and support notes.

### 16.3. Aggregates Can Still Re-Identify

Metrics isolating single contributors or narrow cross-tab filters risk inference. Run disclosure, group-threshold, query-limit, and recipient reviews rather than assuming dropping emails suffices.

### 16.4. Purpose Shifts

Reusing a sales analytics warehouse dataset for AI training or individual behavioral profiling is a **new processing purpose** requiring fresh review and approval.

### 16.5. Retention of Derived Reports

Scheduled CSV or PDF dashboard exports outlive deleted source tables. Assess whether derived reports stay subject-linkable and assign dedicated retention lifecycles.

### 16.6. Materialized State and Restores

Rebuilding reports from old warehouse snapshots can resurrect deleted subjects. Build version/tombstone and current-restriction checks into analytics pipelines.

## 17. Encryption at Rest, in Transit, and Its Limits

### 17.1. What Encryption Actually Protects

- TLS guards transport channels between properly verified endpoints.
- Encryption at rest lowers exposure from raw storage media or snapshot theft.
- App/field-level encryption restricts plaintext visibility across services.
- Envelope encryption/KMS separates key management from storage layers.

**Encryption never bounds purpose, retention, or misuse** once a service or provider holds decryption rights.

### 17.2. Copies Before and After Decryption

Encrypted assets are routinely decrypted for indexing, thumbnails, search, AI inference, and support. Inventory and govern those **downstream plaintext derivatives**.

### 17.3. Key Custody Matters

Customer-managed keys (CMKs) differ from provider-managed keys in permissions, revocation, and audits. Yet CMKs/BYOK cannot eliminate provider copies once plaintext has been ingested into indexes, caches, or derived outputs.

### 17.4. Key Rotation and Deletion

Key rotation updates active wrapping keys for future data—it never deletes records. Crypto-erasure only helps render copies unreadable when **every relevant copy sits exclusively under destroyed keys with zero surviving plaintext or key backups**, backed by verifiable evidence.

### 17.5. Encryption Never Stops Authorized Support Abuse

If support tools hold valid decryption rights, encryption at rest cannot block out-of-purpose reads. Enforce scoped JIT, audits, and provider governance.

### 17.6. Transport Encryption Does Not Validate Recipients

A TLS tunnel to the wrong endpoint still sends protected bytes to an unauthorized party. Verify allowlisted destinations and minimize payloads.

## 18. BYOK, CMK, HYOK, and Key Lifecycles

### 18.1. Common Terminology

- **Provider-managed key:** provider controls key generation, rotation, and custody.
- **Customer-managed key (CMK):** customer controls portions of key policies and lifecycles.
- **Bring your own key (BYOK):** customer supplies key material within vendor-supported bounds.
- **Hold your own key (HYOK):** keys stay outside selected provider boundaries where genuinely supported.

Marketing terms vary widely across products—verify exact key paths and covered services.

### 18.2. Verification Questions

1. Which exact datasets and copy types are encrypted under which keys?
2. Do search indexes, caches, thumbnails, logs, analytics, and AI outputs share that key scope?
3. Which features stop working if the key is revoked?
4. Could internal provider backups/replicas decrypt under a fallback key?
5. Where do old key versions persist after rotation or recovery?
6. Who can edit key policies, decrypt, grant access, or re-enable keys?
7. Do key deletions enforce waiting/recovery windows?
8. What audit evidence exists without exposing raw key material?

### 18.3. Never Replace Retention Policies with Crypto-Shredding

Destroying a key may lock the primary object while plaintext exports, thumbnails, and support logs remain readable. Maintain per-copy deletion inventories.

### 18.4. Avoid Breaking Legal Preservation Duties

Never destroy encryption keys protecting data under active legal holds or required backups—use approved workflows and accountable owners to resolve conflicts.

## 19. IAM, Workload Identities, and Privileged Provider Access

### 19.1. Principal Categories

- Customer end users.
- Customer tenant administrators.
- Customer service accounts and integration workloads.
- Provider application services.
- Provider operations and support staff.
- Subprocessors.
- Authorized external auditors or investigators.
- Customer-installed marketplace apps.

A tenant `ADMIN` role must not grant blanket reads across every user's secrets, and provider infrastructure admins should not automatically hold `READ_CONTENT`.

### 19.2. Least Privilege

Constrain **actor - resource - action - purpose - environment - duration**:
- Minimize OAuth/API scopes.
- Separate `VIEW`, `EXPORT`, `DELETE`, `SHARE`, and `SUPPORT_ACCESS`.
- Apply tenant/department/case scoping where supported.
- Enforce JIT, time-boxed support access.
- Audit privileged reads and exports.
- Isolate production and test service identities.

### 19.3. Admin Consoles Are Data Export Paths

An admin exporting thousands of records via the web console creates a new copy. MFA does not substitute for purpose justification and bulk-disclosure approval.

### 19.4. Separate Support and Developer Identities

Never test staging using production support tokens, and never paste live keys into support tickets. Rotate/revoke leaked credentials and review blast radius in provider access logs.

### 19.5. Limits on Observing Provider Internal Access

Customers see only the audit telemetry providers expose. For internal vendor access, pair **contracts, assurance reports, access controls, and incident cooperation** rather than assuming complete customer visibility into every internal admin session.

### 19.6. Account Deactivation Differs from Data Deletion

Disabling users and revoking tokens halts new reads without deleting files, exports, backups, or provider copies. Combine IAM with data lifecycle governance.

## 20. Tenant Isolation and Data Commingling

### 20.1. Multi-Tenancy Is Not Automatically Isolated

Shared provider infrastructure isolates tenants through app ACLs, logical partitions, encryption contexts, or dedicated clusters depending on service. Verify effective isolation rather than assuming physical separation.

### 20.2. Cross-Tenant Leakage Vectors

- Shared cache keys omitting tenant IDs.
- Search indexes mixing documents.
- Analytics queries missing tenant filters.
- Support admins exporting the wrong account.
- Restoring backups into wrong projects/tenants.
- AI RAG indexes skipping tenant filters.
- Misconfigured object-storage prefixes.
- Shared dashboards leaking cross-tenant identifiers.

### 20.3. Client-Supplied Tenant IDs Are Untrusted

Passing `tenantRef=OTHER_TENANT` in requests conveys zero authority. Bind principal-to-tenant mappings from authenticated server contexts and active authorization.

### 20.4. Existence Leakage

Even when returning HTTP 403, verbose error messages can leak document titles or owners. Test error paths, search autocomplete, exports, and AI citations alongside read endpoints.

### 20.5. Cross-Region and Cross-Account Copies

Cross-account backup shares or shared analytics projects shift data outside the tenant's core boundary. Govern across **account, project, region, resource, and recipient**.

### 20.6. Positive Testing Matters

Don't test solely that Tenant A gets blocked from Tenant B—verify legitimate Tenant A users still perform authorized minimal workflows without breaking operations.

## 21. Dev, Test, and Staging Copies in Cloud and SaaS

### 21.1. Sandboxes Are Not Exempt When Seeded with Real Data

A sandbox seeded from production still carries classification, purpose, access, retention, and cleanup duties—and often suffers from looser IAM and active external integrations.

### 21.2. Synthetic-First

Default to synthetic customers, orders, tickets, and fake attachments for tests. If a production sample is strictly required for debugging, obtain approval, apply trusted transformations, and isolate the environment.

### 21.3. Guard Sandboxes Against Side Effects

- Never email or SMS real customers.
- Never trigger live payments or refunds.
- Never hit production CRMs or webhooks.
- Never enable CDC back into production.
- Never reuse production credentials in test accounts.
- Never leave public buckets or open share links in sandboxes.

### 21.4. Sandbox Backups Are Real Copies

If you load production-derived records into a test SaaS tenant, the provider backs up, logs, and caches them like any tenant. Track test-tenant lifecycles rather than wiping only primary test tables.

### 21.5. Test Logs and CI Artifacts

Failing integration tests often dump request payloads into CI logs. Use synthetic markers and never test production DLP rules using real customer data.

### 21.6. Offboarding Test Tenants

Wipe test resources, secrets, jobs, logs, exports, and backups per provider semantics, marking uninspectable residual backups as unverified.

## 22. Evaluating Provider Copy Risk by Data Class

### 22.1. Risk Dimensions

Evaluate across:

~~~text
data sensitivity and linkability
volume and concentration
purpose necessity
number and type of copies
number of recipients/subprocessors
privileged access scope
geographic and legal boundaries
retention and delete capability
backup/restore semantics
incident history and controls
verifiability and contractual assurance
impact if leaked
~~~

Never treat an arbitrary risk number as law; calibrate weights and owner sign-offs to real system context.

### 22.2. High-Sensitivity Examples

- **Secrets, passwords, payment credentials:** keep out of vendor payloads/logs absent strict authorized exceptions and strong controls.
- **Identity, contact, location:** transmit minimum fields per action and recipient.
- **Health/employee/financial data:** strictly audit purpose, access, and retention.
- **Support free text and uploads:** scan for hidden personal details.
- **Aggregates and embeddings:** evaluate inference and linkability before trusting de-identification.

### 22.3. Assess Both Copy Persistence and Access Breadth

Encrypted internal backups carry very different risk from plaintext records readable by broad support admins. Weigh **persistence and access exposure** together.

### 22.4. Risk Acceptance Requires Concrete Boundaries

If a vendor cannot delete individual records inside immutable backups, document approved residual retention, access limits, and restore reconciliation—or replace the architecture/vendor if policy forbids it. Never falsify reports to read "deleted."

### 22.5. Review Triggers

Reassess upon switching providers/regions, enabling AI features, onboarding subprocessors, expanding OAuth scopes, changing encryption/backups, adding data categories, shifting retention/contracts, suffering incidents, or changing purpose.

## 23. Provider-Managed Backups, Replicas, and Recovery Copies

### 23.1. Why Evaluate Them Separately?

Cloud/SaaS vendors spawn backups and replicas for HA, DR, and operational continuity, often hiding granular controls from customers.

### 23.2. Essential Questions

1. Do backups share the primary's region and residency?
2. Which snapshot types and transaction logs exist?
3. How are backups encrypted, who holds keys, and who can restore?
4. Does retention anchor on time, version counts, contracts, or tenant deletion?
5. Is per-record backup purge supported?
6. How do WORM immutability and legal holds interact?
7. What deletion/expiry verification does the provider offer?
8. Post-restore, how are current deletions and revocations reapplied?
9. Do third-party DR services hold extra copies?
10. What residual backup window remains post-contract exit?

### 23.3. Replication Consistency Is Not Deletion Proof

An `ACK` on replica writes raises cluster consistency confidence—it never proves backups were physically purged. Replication lag can still serve stale deleted data temporarily.

### 23.4. Restores Must Pass Through a Gate

Never expose a restored snapshot directly to users—it may contain erased customer records, expired OAuth tokens, and revoked roles.

### 23.5. Understand Backup Encryption Keys

Backups may use separate recovery keys; revoking one customer key does not automatically lock every backup. Verify exact key coverage and restore dependencies.

### 23.6. Versioning Is Not an Excuse for Unbounded Retention

Old object versions remain governed data assets. Enforce lifecycle rules covering **delete markers, noncurrent versions, replication, and holds** per product behavior.

## 24. Temporary Copies, Export Staging, and Hidden Lifecycles

### 24.1. Short-Lived Copies Still Matter

Export jobs write temporary files to buckets; crashes leave orphans. Media pipelines emit thumbnails, OCR text, and intermediate stream chunks.

### 24.2. Common Failure Modes

- Worker crashes after writing raw temps prior to cleanup.
- Retries spawn duplicate exports.
- Download URL expires while backing object lingers.
- Failed messages persist raw payloads in DLQs.
- Backup jobs snapshot temporary staging buckets.
- Operators save debug screenshots locally.
- CI artifacts retain raw failed-test dumps.
- Old object versions stay hidden behind UI delete markers.

### 24.3. Rules for Temporary Copies

~~~text
copy_asset_reference
source_job_and_purpose
input_data_label
creation_time
temporary_storage_region
intended_recipient
expiry_or_cleanup_event
cleanup_owner
fallback_on_worker_failure
backup_or_versioning_scope
verification_method
~~~

### 24.4. TTLs Alone Are Insufficient

If a worker refreshes temp files or signed links outlive TTL assumptions, exposure persists. Pair TTLs with explicit authorization and job lifecycles.

### 24.5. Hidden Copies Cannot Simply Be Ignored

Where vendors hide internal staging, record the gap in inventories and contracts, asking about failed-job cleanup and support practices rather than guessing purge intervals.

### 24.6. Do Not Generate Raw Artifacts to Debug Copy Bugs

Reproduce bugs synthetically or with scrubbed payloads. Authorized real forensic artifacts belong in access-controlled case vaults with strict retention.

## 25. Retention Anchors for Provider Copies

### 25.1. When Does a "30-Day" Clock Start?

Possible anchors include:
- Upload or creation timestamp.
- Last modification timestamp.
- Soft-delete timestamp.
- Recycle-bin purge timestamp.
- Account termination timestamp.
- Deletion-request receipt timestamp.
- Backup snapshot timestamp.
- Legal hold release timestamp.
- Support ticket closure timestamp.

Never publish retention rules without specifying **anchor, scope, and exceptions**.

### 25.2. Illustrative Purpose-Driven Retention Classes

Examples for design only—not statutory retention schedules:

| Copy Category | Illustrative Time Anchor | Ending Trigger | What to Verify |
|---|---|---|---|
| Active SaaS content | Resource lifecycle | Approved delete / termination | Active serving, indexes, caches |
| Soft-deleted record | Deletion request | Recycle window expires | Blocked from unauthorized reuse |
| Operational cache | Entry creation / source version | TTL / revoke / update | Stale refills and local copies |
| Support diagnostic | Support case + approval | Ticket closure / review | Attachments and ticket logs |
| Security audit | Event time | Approved evidence schedule | Scoped holds and IAM |
| AI prompt/completion | Request / purpose event | Policy deadline / delete | Vendor logs, caches, feedback |
| Export staging file | Job completion | Download / expiry cleanup | File and object versions |
| Backup snapshot | Snapshot time | Backup retention schedule | Restore reconciliation |
| Customer-created export | Recipient lifecycle | Separate owner trigger | Outside provider control |

### 25.3. One Copy Can Serve Multiple Obligations

When a support ticket's operational purpose ends, minimal audit metadata may remain for security oversight. Split **raw ticket content, operational history, and minimal audit metadata** rather than keeping full raw tickets too long.

### 25.4. Short Retention Never Justifies Improper Collection

Logging raw card secrets for "only one hour" still creates critical risk. **Never transmit or log unnecessary data** rather than hiding behind short TTLs.

### 25.5. Retention of Mappings and Metadata

ID mapping tables and deletion ledgers stay linkable to subjects and require their own access and retention rules. Never wipe raw records while retaining emails and support notes permanently in audits.

### 25.6. Do Not Reset Clocks on Migration or Restore

Importing overdue records into a new region with a fresh `created_at` illegally stretches retention. Preserve original lifecycle timestamps across migrations and replays.

## 26. Legal Holds, Preservation, and Provider Obligations

### 26.1. Preservation Does Not Grant Operational Reuse

A legal hold preserves scoped records without granting apps, analysts, or support teams ongoing rights to process raw data for expired purposes.

### 26.2. Hold Attributes

~~~text
hold_reference
authority_and_legal_basis_reference
data_assets_and_copy_types
tenant_subject_or_case_scope
hold_start_and_review_due
approved_preservation_store
access_reviewers
release_authority
conflicting_retention_rule_reference
~~~

Hold metadata itself is sensitive and requires restricted access and lifecycle governance.

### 26.3. Hold Capabilities Depend on the Provider

Some SaaS platforms include eDiscovery holds and cloud object stores offer WORM locks, while others lack granular holds. Verify capabilities, constraints, and how holds interact with delete workflows.

### 26.4. Avoid Blanket Over-Preservation

Never freeze all tenant backups forever over a single narrow case. Where record-level granularity is missing, document impact, risk, owner, and strict locks halting ordinary reuse.

### 26.5. Releasing Holds

Upon hold release, re-evaluate any remaining active retention obligations—neither retaining indefinitely nor purging prematurely if overlapping holds remain active.

### 26.6. Authority Demands Sent Directly to Providers

Legal notices/access requests served directly on providers follow applicable laws and contract notice/challenge clauses. Understand the provider's playbook—never assume customer advance notice is always guaranteed.

## 27. Logical Delete, Purge, and Physical Erasure

### 27.1. Assurance Tiers to Keep Distinct

| Term | Observable Fact | What Remains Unproven |
|---|---|---|
| UI delete | Record hidden in regular UI | Clean APIs, backups, or indexes |
| Soft delete | Flag or trash status flipped | Bytes removed from storage |
| API logical delete | Probed APIs stop returning record | All replicas and caches converged |
| Scoped index/cache purge | Selected serving layers invalidated | Backups, temps, and exports cleared |
| Provider purge acknowledgment | Provider confirms per API/contract | Underlying media overwrites out of view |
| Backup expiration | Snapshot generation aged out | External recipients deleted copies |
| Crypto-erasure | Key paths verified un-decryptable | Surviving plaintext copies |
| Physical erasure | Formal media sanitization | Downstream recipients handled copies |
| Verified-with-scope | Tested concrete target and behavior | Worldwide complete absence |

### 27.2. Provider Delete APIs Often Return ACCEPTED

Asynchronous delete endpoints return `202 Accepted`, not completion. Track job IDs, polling statuses, retries, errors, and deadlines per vendor semantics.

### 27.3. Legitimate Provider Retention Exceptions

Providers may keep residual backups or logs under contractually permitted obligations. Report **what persists, under what authority, how active serving is blocked, and when expiry occurs**—never exaggerate primary deletes into "zero bytes left."

### 27.4. Deleted Records Leave Derivatives Behind

Deleting a CRM contact does not erase campaign analytics, segments, CSV exports, ticket notes, search snippets, or AI summaries. Run full lineage/derivative checks.

### 27.5. External Recipient Copies Resist Immediate Recall

Files downloaded by partners or users lack remote wipe buttons. Revoke links/access, issue contractual deletion notices, and report limits honestly rather than promising universal deletion.

### 27.6. Separate "Unavailable" from "Erased"

Blocking access via IAM/key revocation immediately stops unauthorized reads prior to backup expiration—but does not erase disk bytes.

## 28. Deletion Requests: Source, Tenant, Provider, and Downstream Copies

### 28.1. Every Deletion Request Needs Authority and Scope

Required inputs:
- Request reference and verified origin.
- Tenant, subject, and resource scope.
- Data categories and fields.
- Purpose/reason.
- Effective restriction timestamp/generation.
- Provider, service, feature, and region.
- Known derivative copies.
- Active holds and retention exceptions.
- Deadlines and required evidence tiers.

### 28.2. Illustrative Flow

~~~mermaid
flowchart TD
    A["Authorized deletion/restriction request"] --> B["Scope and legal/purpose check"]
    B --> C["Commit authoritative restriction"]
    C --> D["Provider copy inventory / lineage"]
    D --> E["Provider API delete / revoke"]
    D --> F["Search, cache and AI derivatives"]
    D --> G["Exports / subprocessors / recipients"]
    E --> H["Per-target acknowledgment"]
    F --> H
    G --> H
    H --> I{"All scoped outcomes known?"}
    I -- "Partial/unknown" --> R["Retry/escalate + no unsafe serving"]
    I -- "Verified to required level" --> J["Minimal scoped evidence"]
    J --> K["Backup/restore reconciliation"]
~~~

### 28.3. Block Active Use Before Physical Cleanup Finishes

While backups await natural expiration, block serving paths and maintain deletion tombstones so active workflows stop immediately without pretending backups are already wiped.

### 28.4. Idempotency

Repeated deletion triggers must never recreate records, touch other tenants, or clear restrictions. Handle `NOT_FOUND` carefully per tenant/resource scope and provider semantics.

### 28.5. Never Scatter Raw Emails as Deletion Keys

Raw emails leak across API logs, queues, metrics, and support tickets. Route workflows using opaque authorized references, revealing real identifiers strictly where adapters require them under protection.

### 28.6. Report Partial Outcomes Candidly

If Provider A purged primary records while Provider B's backup status stays pending, report `PARTIAL`/`ACKNOWLEDGED`—never "globally completed."

## 29. Restore Resurrection: Deleted Records Returning

### 29.1. Scenario

~~~text
T1: Provider takes snapshot containing Contact A and role READ_ALL.
T2: Contact A is legitimately deleted on request.
T3: Role READ_ALL is revoked.
T4: System outage; snapshot T1 is restored.
T5: Opening traffic immediately resurrects Contact A and old READ_ALL access.
~~~

### 29.2. Restore Gate

~~~mermaid
flowchart TD
    B["Snapshot from historical time T1"] --> I["Isolated restore"]
    L["Current deletion/revocation ledger T2"] --> R["Reconciliation gate"]
    I --> R
    R --> P["Apply current policy, permissions and tombstones"]
    P --> C["Invalidate old index/cache/AI copies"]
    C --> V["Verify denied reads and allowed workflows"]
    V --> S["Open controlled serving after approval"]
~~~

### 29.3. Tombstones and Generations

Monotonic deletion generations and tombstones prevent legacy replays/CDC jobs from re-importing erased rows. Because tombstones can remain subject-linkable, bound their TTL to actual replay/restore windows rather than keeping them forever.

### 29.4. Provider Restores vs. Customer Ledgers

Where SaaS hides internal restoration pipelines, combine vendor attestations, scheduled restore tests, API verifications, and contractual commitments ensuring erased data stays suppressed.

### 29.5. Reconcile Sessions and Tokens Too

Snapshots carry old API tokens, roles, grants, and integrations. Reconcile against current IAM before reopening—removing contact rows alone misses credential resurrection.

### 29.6. Isolate Restore Tests

Never restore live customer snapshots into open sandboxes. Use authorized isolated enclaves or synthetic snapshots tested at proper boundaries.

## 30. Account Termination and SaaS Offboarding

### 30.1. Termination Does Not Immediately Erase Data

After ending a subscription:
- Accounts may disable while data remains in grace/recovery windows.
- Providers may offer limited-time export windows.
- Backups/snapshots persist per retention schedules.
- Billing/security metadata follows separate lifecycles.
- Marketplace integrations keep prior exports.
- User devices and share links hold independent copies.

### 30.2. Offboarding Needs Two Parallel Tracks

**Portability/return:** export strictly authorized datasets, formats, attachments, and metadata with integrity checks for migration.

**Deletion/restriction:** cut off access, halt ingestion, erase eligible copies at providers/recipients, govern backups, and verify residuals.

Never erase data needed for migration before validating export completeness, yet never leave raw extraction copies sitting forever "just in case."

### 30.3. Minimal Offboarding Steps

1. Confirm sponsor, inventory, and termination scope.
2. Freeze creation of new unnecessary copies.
3. Select approved export fields, rows, and files.
4. Transfer and verify data integrity in the new destination.
5. Disable integrations, tokens, webhooks, and background syncs.
6. Revoke user, support, and vendor privileges per policy.
7. Trigger tenant closure/deletion via documented provider workflows.
8. Obtain contractual vendor deletion/return attestations.
9. Reconcile backups, logs, and subprocessor residual windows.
10. Store minimal audit evidence and open unknowns/exceptions.

### 30.4. Portability Does Not Require Copying Raw Junk

If migration requires active customers and cases, omit stale secrets, disabled accounts, and unneeded junk—minimization governs offboarding too.

### 30.5. Evaluate Lock-In Early

A SaaS lacking clean structured exports or derivative separation creates severe portability and deletion hurdles. Assess exit mechanics during onboarding, not at contract end.

### 30.6. Honest Post-Exit Evidence

Providers often offer policy-driven backup aging rather than per-backup wipe certificates. Report exact scopes, dates, and evidence sources—never fabricate "complete physical destruction" certificates.

## 31. Provider Deletion Assurances and Evidence Tiers

### 31.1. Evidence Sources

- Contracts/DPAs and service-specific lifecycle addenda.
- Captured tenant, API, and console settings.
- Provider deletion job statuses and audit APIs.
- Properly scoped assurance reports.
- Subprocessor documentation and change notices.
- Published data flows and region/backup architecture docs.
- Live read-path negative probes post-revocation.
- Customer-side export and recipient cleanup records.
- Incident and exception logs.

### 31.2. Evidence Ladder

~~~text
DECLARED: policy says a copy should expire.
CONFIGURED: a retention setting is active.
EXECUTED: deletion job/API was invoked.
ACKNOWLEDGED: provider confirms action in documented scope.
OBSERVED: controlled read paths no longer serve data.
ATTESTED: provider states unobservable copies follow process.
VERIFIED_PHYSICAL: supported evidence of media-level sanitization.
UNVERIFIED: not enough evidence for target and level claimed.
~~~

These tiers complement rather than strictly outrank one another: an `OBSERVED` API denial does not replace backup attestation, and physical disk wiping does not clear third-party exports.

### 31.3. Provider Statements Carry Scope

Interpret "your data is deleted" strictly across the stated service, tenant, data classes, active stores, residual backups, exceptions, and effective dates—request clarification whenever vague.

### 31.4. Never Upload Raw Records as Proof

Supply ticket IDs, opaque record refs, and safe metadata in vendor support cases—never send raw dumps to "prove what should be deleted."

### 31.5. Customer-Side Negative Probes

An authenticated API query returning not-found proves deletion **for that serving path**. Extend checks to search, exports, share links, and AI retrieval where observable without making claims about raw storage blocks.

### 31.6. Exceptions Need Owners

Whenever vendors lack granular deletion, document compensating controls, exception owner, review due date, alternatives, and business risk sign-off—never let expired exceptions linger silently.

## 32. Vendor Questionnaire: Moving from Yes/No to Verifiable Requirements

Anchor every questionnaire item to a specific **service, feature, region, and account** to prevent vague answers.

| Topic | Question for Provider |
|---|---|
| Inventory | Which copies and derivatives spawn when enabling Feature X? |
| Data fields | Are raw requests, headers, free text, files, or device IDs captured? |
| Purpose | When is data used beyond delivering the core feature? |
| AI / model use | What config/contract governs training, evals, and human feedback? |
| Replication | Replica regions, lag, and interactions with backups? |
| Backups | Snapshot types, retention anchors, expiry, and restore behavior? |
| Search / caches | How do deletes invalidate indexes and caches? |
| Logs / telemetry | What fields get logged, retention, processors, and masking? |
| Support | Who accesses data, under what approvals and case audits? |
| Subprocessors | List, purpose, categories, regions, and change notices? |
| Transfers | Which copy classes does customer-selected residency actually cover? |
| IAM | Tenant isolation mechanics, admin roles, customer lockbox? |
| Encryption | Key custody, BYOK scope, backup keys, plaintext derivatives? |
| Deletion | API semantics, async jobs, user/tenant/subprocessor propagation? |
| Exit | Export completeness, return/delete process, residual windows? |
| Legal holds | Scoping, exceptions, release, and audit trails? |
| Incidents | Notification triggers, scope/copy disclosure, root-cause support? |
| Assurance | Which services and versions do current audit reports actually cover? |
| Testing | Can synthetic deletion/restore drills run without production PII? |
| Unknowns | Which aspects cannot be contractually guaranteed or inspected? |

### 32.1. Follow "Yes/No" with "How Do We Verify?"

Instead of "Do you delete backups?", ask: "From what event does backup retention count, how does tenant deletion affect backups, is record-level purge supported, how is restore reconciliation handled, and what completion evidence do we receive?"

### 32.2. Contracts Do Not Replace Runtime Tests

Test live IAM, forwarding/export toggles, and feature flags—contracts never stop an admin from opening public shares or logging secrets.

### 32.3. Avoid Demanding Provider Internal Secrets

Rely on assurance reports, architecture briefs, and contractual attestations—you do not need a vendor's private signing keys or raw infra logs to govern data protection.

## 33. Pre-Transfer Approval Gate for Cloud and SaaS

### 33.1. Decision Workflow

~~~mermaid
flowchart TD
    A["New provider/feature/data transfer request"] --> B["Identify purpose, owner and recipient"]
    B --> C["Classify fields, derived data and subject scope"]
    C --> D{"Synthetic / aggregate sufficient?"}
    D -- "Yes" --> E["Use minimal synthetic or approved aggregate"]
    D -- "No" --> F["Minimize source fields and records"]
    E --> G["Review provider copies and onward recipients"]
    F --> G
    G --> H["Check contract, region, access, retention, deletion"]
    H --> I{"Risk/obligations approved?"}
    I -- "No/Unknown critical" --> X["Do not enable transfer; review"]
    I -- "Yes" --> J["Configure IAM, egress, monitoring and lifecycle"]
    J --> K["Synthetic boundary tests and evidence"]
    K --> L["Controlled rollout with owner"]
~~~

### 33.2. Evaluate Features, Not Just Vendors

Approving a vendor for file storage never approves turning on AI training, live screen capture, or data enrichment. Review and authorize each feature/purpose independently.

### 33.3. Never Send Raw Secrets Because a Provider Looks Trusted

If a service needs order status, omit session tokens and payment credentials—DPAs and certifications never excuse skipping field minimization.

### 33.4. Handle UNKNOWNs Explicitly

If subprocessor locations or backup retention for sensitive records remain unknown, never stamp `PASS`—defer launch, reduce fields, pick another vendor, or execute formal risk acceptance.

### 33.5. Re-Check After Changes

Vendor updates auto-enabling AI summaries or shifting diagnostic pipelines alter the copy graph. Track vendor notices, config drift, OAuth scope changes, and audits.

## 34. Machine-Readable Copy Manifests and Maps

### 34.1. Illustrative Manifest

~~~json
{
  "copyGraphReference": "DEMO_CLOUD_COPY_A",
  "sourceAsset": "commerce.order_notification",
  "businessPurpose": "ORDER_STATUS_NOTICE",
  "provider": "EXAMPLE_SAAS",
  "serviceFeature": "TRANSACTIONAL_MESSAGE",
  "dataCategories": ["OPAQUE_ORDER_REFERENCE", "CONTACT_FOR_DELIVERY"],
  "allowedFields": ["recipientChannelRef", "templateId", "statusCode"],
  "verifiedRegionScope": "APPROVED_REGION_SET",
  "copyTypesReviewed": [
    "primary_message_store",
    "operational_logs",
    "retry_queue",
    "provider_backups"
  ],
  "contractReference": "DEMO_CONTRACT_V1",
  "retentionPolicyReference": "DEMO_NOTIFICATION_LIFECYCLE_V1",
  "deletionHandlerReference": "DEMO_PROVIDER_DELETE_ADAPTER",
  "classification": "RESTRICTED_PURPOSE_BOUND",
  "unverifiedCopies": [
    "offline_customer_downloads"
  ],
  "approvalState": "NEEDS_REVIEW"
}
~~~

All values are **synthetic**, verifying no real vendor or region. Provider names are placeholders.

### 34.2. Every Node/Edge Requires Ownership

Record source, destination, region, data categories, purpose, retention, access, processor/subprocessor, deletion mechanics, and evidence state per edge/node.

### 34.3. Keep Raw Identifiers Out of Manifests

Using `customerEmail` as a `copy_id` leaks PII into CMDBs, tickets, and audits. Use opaque references, minimize linkability, and restrict access.

### 34.4. Graph Update Triggers

Enabling exporters, adding AI, shifting backups/regions, attaching raw support files, adding subprocessors, changing consent/purpose, and terminating contracts all require updating the graph.

### 34.5. Evidence Sources for Inventory

Draw from live configs, approved architecture docs, IAM/export logs, provider statements, contracts, and test probes. When sources conflict, mark **`CONFLICT`/`UNVERIFIED`** rather than picking whichever source looks easiest.

## 35. YAML Policy-as-Code for Provider Copies

This template captures **required governance decisions**, not native syntax for a provider or complete enforcement engine.

~~~yaml
policy_id: CLOUD_SAAS_PROVIDER_COPY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud and SaaS
lesson: Provider copy
approval_state: NEEDS_REVIEW
policy_owner: data_protection_owner
technical_owner: platform_integration_owner

request:
  require_named_purpose: true
  require_data_owner_approval: true
  require_provider_service_feature_scope: true
  require_verified_tenant_actor_resource: true
  require_copy_inventory: true
  require_exit_and_deletion_plan: true

data_minimization:
  synthetic_first_for_testing: true
  field_allowlist_registry: APPROVED_PROVIDER_PAYLOAD_FIELDS_V1
  forbid_unreviewed_wildcard_serialization: true
  unknown_field: REJECT_AND_REVIEW
  raw_credentials_or_secrets: DO_NOT_TRANSFER
  free_text: REVIEW_AND_MINIMIZE
  attachments: FORMAT_AWARE_REVIEW

recipients:
  provider_registry_ref: APPROVED_PROVIDER_FEATURES_V1
  required_purpose_binding: true
  approved_regions_ref: APPROVED_DATA_LOCATION_MATRIX_V1
  subprocessor_registry_ref: APPROVED_SUBPROCESSOR_CHAIN_V1
  customer_installed_integrations: SEPARATE_APPROVAL
  unapproved_external_egress: DENY

copies:
  inventory_required:
    - PRIMARY
    - REPLICA
    - SNAPSHOT
    - BACKUP
    - CACHE
    - INDEX
    - LOG_TELEMETRY
    - SUPPORT_ARTIFACT
    - EXPORT
    - AI_DERIVED
  new_feature_trigger: REAPPROVE
  unknown_copy_handling: RECORD_AND_ESCALATE

access:
  least_privilege: true
  split_view_export_delete_permissions: true
  scoped_support_access: true
  rotate_or_revoke_credentials_on_offboarding: true
  tenant_isolation_tests: true

retention:
  registry_ref: APPROVED_PROVIDER_COPY_RETENTION_V1
  require_time_anchor: true
  apply_to_temporaries: true
  backup_policy_ref: APPROVED_BACKUP_LIFECYCLE_V1
  legal_hold_evaluation: true
  prohibit_unapproved_auto_extension: true

deletion:
  authoritative_source_restriction_required: true
  provider_adapter_ref: PROVIDER_COPY_DELETE_ADAPTERS_V1
  per_target_outcomes: true
  idempotent_retry_required: true
  verify_serving_restriction: true
  preserve_residual_backup_limitations: true
  restore_reconciliation_required: true
  report_unknown_recipients: true

observability:
  avoid_raw_data_in_logs: true
  minimal_audit_fields_only: true
  record_policy_and_contract_versions: true
  report_verified_and_attested_separately: true

review_triggers:
  - NEW_PROVIDER_OR_SERVICE_FEATURE
  - NEW_DATA_CATEGORY_OR_FIELD
  - NEW_SUBPROCESSOR_OR_RECIPIENT
  - REGION_OR_DR_CONFIGURATION_CHANGE
  - ENABLE_AI_ANALYTICS_OR_SUPPORT_CAPTURE
  - RETENTION_OR_BACKUP_CHANGE
  - KEY_CUSTODY_CHANGE
  - CUSTOMER_INSTALLED_INTEGRATION_CHANGE
  - PURPOSE_OR_LEGAL_HOLD_CHANGE
  - INCIDENT_OR_OFFBOARDING
~~~

### 35.1. NEEDS_REVIEW Grants Zero Export Authority

A policy YAML states design requirements; refs need owners, approvals, implementations, runtime enforcement, and tests. Writing YAML does not bind any provider.

### 35.2. Separate Policy Intent from Provider Capabilities

If a provider cannot purge individual records from backups, never let policy logic emit "deleted." Manage an exception, document residuals, or switch approaches if acceptance criteria fail.

### 35.3. Pair Customer Enforcement with Provider Assurance

API gateways check outbound payloads yet stay blind to internal vendor snapshots. Combine **customer-side controls/probes** with **service-specific vendor assurances**.

### 35.4. Policy Updates Must Address Existing Copies

Tightening data categories, regions, or retention rules requires checking **already-stored copies**, not only blocking future uploads.

## 36. SQL: Provider Inventory, Copy Lineage, and Deletion Outcomes

### 36.1. Service / Provider Registry

~~~sql
-- PostgreSQL-like illustration; not a complete production model.
CREATE TABLE cloud_provider_asset (
    provider_asset_ref VARCHAR(160) PRIMARY KEY,
    provider_ref VARCHAR(120) NOT NULL,
    service_feature_ref VARCHAR(160) NOT NULL,
    customer_owner_ref VARCHAR(160) NOT NULL,
    contract_policy_ref VARCHAR(160) NOT NULL,
    data_category_policy_ref VARCHAR(160) NOT NULL,
    risk_review_state VARCHAR(40) NOT NULL
);
~~~

### 36.2. Copy Nodes

~~~sql
CREATE TABLE provider_copy_asset (
    copy_asset_ref VARCHAR(160) PRIMARY KEY,
    provider_asset_ref VARCHAR(160) NOT NULL
        REFERENCES cloud_provider_asset(provider_asset_ref),
    parent_copy_asset_ref VARCHAR(160),
    copy_type VARCHAR(80) NOT NULL,
    region_scope_ref VARCHAR(160),
    purpose_ref VARCHAR(160) NOT NULL,
    classification_ref VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160) NOT NULL,
    deletion_adapter_ref VARCHAR(160),
    evidence_state VARCHAR(40) NOT NULL
);
~~~

Production schemas require graph/parent FKs, tenant isolation, valid region constraints, uninventoried-copy tracking, and tight IAM.

### 36.3. Per-Target Deletion State

~~~sql
CREATE TABLE provider_copy_deletion (
    request_ref UUID NOT NULL,
    copy_asset_ref VARCHAR(160) NOT NULL,
    requested_action VARCHAR(60) NOT NULL,
    request_policy_version VARCHAR(120) NOT NULL,
    outcome VARCHAR(60) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    evidence_reference VARCHAR(160),
    PRIMARY KEY (request_ref, copy_asset_ref)
);
~~~

### 36.4. Exclude Raw Identifiers from Ledgers

References stay linkable and require purpose, IAM, and retention controls—never store `customerEmail`, `supportBody`, API tokens, or raw export files inside evidence tables for convenience.

### 36.5. Finding Missing Evidence or Unreviewed Nodes

~~~sql
SELECT
    copy_asset_ref,
    copy_type,
    purpose_ref,
    evidence_state
FROM provider_copy_asset
WHERE evidence_state IN ('UNKNOWN', 'UNVERIFIED', 'REVIEW_REQUIRED');
~~~

This surfaces **registered entries needing evidence**, never proving zero uninventoried copies exist.

### 36.6. Never Count Known Outcomes as Global Success

A job with 4 verified deletes and 1 unregistered target is not 100% done. Track numerator/denominator against versioned inventories and account for out-of-scope sources.

### 36.7. Limits of Illustrative Schemas

These tables omit multi-tenant RLS, idempotency/version coordination, outbox events, immutable evidence logs, active holds, full lineage graphs, and scheduled retention jobs—build and test those in production.

## 37. Spring Boot: Guarding Payloads Before Calling Cloud/SaaS

### 37.1. Anti-Pattern: Shipping Whole Entities

~~~java
// Anti-pattern: sends fields beyond the vendor feature's need.
providerClient.sendNotification(customerEntity);
~~~

Entities grow new fields over time, silently leaking secrets and PII to external vendors.

### 37.2. Typed Minimal DTO

~~~java
record ApprovedNotificationPayload(
    String recipientChannelReference,
    String templateReference,
    String safeOrderStatus
) {}
~~~

Reject generic maps carrying arbitrary caller/model keys without an explicit schema/field policy.

### 37.3. Purpose-Bound API Service

~~~java
// Spring Boot-style pseudocode. Actual authorization, provider SDK,
// contract and retries must be implemented and tested by the project.
public ProviderSendResult notifyCustomer(
        AuthenticatedActor actor,
        String orderReference) {

    var authorization = policyGate.requireApprovedAction(
        actor,
        orderReference,
        "SEND_ORDER_STATUS_NOTIFICATION");

    var minimalOrder = orderRepository.readApprovedStatus(
        authorization.verifiedTenantReference(),
        authorization.verifiedOrderReference());

    var channel = channelResolver.requireApprovedDeliveryChannel(
        authorization, minimalOrder);

    var payload = new ApprovedNotificationPayload(
        channel.opaqueReference(),
        "ORDER_STATUS_TEMPLATE_V1",
        minimalOrder.status());

    outboundDataPolicy.validate(
        authorization, payload, "NOTIFICATION_PROVIDER_V1");

    return providerGateway.sendApproved(payload);
}
~~~

**Note:** `policyGate`, `channelResolver`, and `providerGateway` are conceptual stubs, not standalone compilable code. Derive actor/tenant strictly from trusted contexts, ignoring client/model owner IDs.

### 37.4. Scope Provider API Keys by Purpose

Restrict keys by vendor, account, environment, and action wherever supported. Keep production keys out of tests and keep bearer tokens out of logs and stack traces.

### 37.5. Outbound Logging

Record `requestRef`, `providerFeature`, `policyVersion`, `fieldSetRef`, `outcome`, and safe `errorCode`—**never dump full payloads or responses**. Inspect SDK exception messages to ensure credentials and PII do not leak on errors.

### 37.6. Consent and Purpose Changes

When a user revokes consent or a purpose expires, check current eligibility before future sends—and cancel queued provider messages where supported rather than blocking only new API calls.

### 37.7. Preserve Positive Workflows

Policies that deny every request prevent leaks while breaking the business. Test approved notifications in sandboxes to verify minimal fields reach test sinks cleanly without production side effects.

## 38. Webhooks, Async Delivery, Retries, and Deduplication

### 38.1. Shipping Full Objects in Webhooks Is Risky

~~~json
{
  "eventType": "ORDER_STATUS_UPDATED",
  "tenantReference": "DEMO_TENANT_A",
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "SHIPPED"
}
~~~

This is a **synthetic/minimal example**. Omit customer addresses and card details whenever recipients only track status.

### 38.2. At-Least-Once Delivery Multiplies Copies

Retries retransmit payloads into DLQs, provider receipts, and remote audit logs. Deduplication curbs duplicate side effects without deleting persisted failure copies automatically.

### 38.3. Version Webhook Schemas

Require necessity, classification, and recipient reviews whenever adding webhook fields; configure serializers to reject unapproved new source columns.

### 38.4. Egress Allowlists and Endpoint Verification

HTTPS alone is insufficient—verify recipient identity, domain/account control, purpose, and region, hardening DNS/proxy/redirect handling per threat model.

### 38.5. Shutting Down Integrations Cleanly

When revoking a webhook, disable publishers, drain/cancel pending queues per policy, rotate signing keys, and clean up downstream copies rather than merely erasing a URL string.

### 38.6. Replay After Deletion

Stale queued events can resurrect records or trigger outdated alerts post-deletion. Recheck current restriction state and versions prior to state-dependent side effects rather than trusting old payloads.

## 39. Provider Deletion Adapter: Async States and Idempotency

### 39.1. Adapter Contract

~~~text
ProviderDeletionAdapter:
  supports(scope, copyType)
  requestDelete(verifiedRequest) -> providerRequestReference
  pollStatus(providerRequestReference) -> outcome
  verifyAuthorizedReadPaths(scope) -> observations
  describeBackendLimitations() -> declaredCapabilities
  recordResidualCopyTypes() -> list
~~~

These methods form a conceptual contract. Where providers omit status polling or path checks per copy type, reflect that limitation honestly rather than faking outcomes.

### 39.2. States to Distinguish

| State | Meaning |
|---|---|
| `REQUESTED` | Request accepted internally |
| `PENDING_PROVIDER` | Dispatched to vendor, awaiting response |
| `ACKNOWLEDGED` | Provider confirms action under its semantics |
| `LOGICALLY_UNAVAILABLE_VERIFIED` | Verified read paths stop returning data |
| `RETAINED_UNDER_HOLD` | Preserved under approved legal hold |
| `RESIDUAL_BACKUP_WINDOW` | Backups age out per policy; ordinary use blocked |
| `PARTIAL` | Some targets completed; others remain open |
| `UNKNOWN` | Insufficient evidence or API timeout |
| `FAILED_RETRYABLE` | Safe for bounded retry |
| `FAILED_PERMANENT` | Requires owner escalation |
| `VERIFIED_WITH_SCOPE` | Met acceptance checks within defined scope |

### 39.3. State Machine

~~~mermaid
flowchart TD
    A["Verified deletion request"] --> B["Restrict current use"]
    B --> C["Resolve provider copy assets"]
    C --> D["Provider delete / revoke / purge adapters"]
    D --> E{"Provider response"}
    E -- "Pending" --> P["Poll/retry within policy"]
    P --> E
    E -- "Error/unknown" --> U["Partial, alert, escalation"]
    E -- "Acknowledged" --> F["Verify available read/recipient paths"]
    F --> G["Record residual backups/holds/limits"]
    G --> H["Scoped evidence + restore reconciliation"]
~~~

### 39.4. Timeouts Prove Neither Success Nor Failure

Timed-out requests may still execute on vendor servers. Use idempotency keys and correlation IDs where supported to poll safely without firing unbounded duplicate deletes.

### 39.5. Never Wipe Broad Scopes Due to Missing Key Mappings

Tenant-wide deletes destroy unrelated subjects and records. Gate broad deletes strictly under tight authority and blast-radius checks—never call blanket wipes just to avoid proper ID mapping.

### 39.6. Never Mark VERIFIED Immediately on HTTP 202

Providers execute deletions asynchronously and converge replicas over time. Track status until verified per policy.

## 40. Evidence, Coverage Metrics, and Per-Copy-Type SLOs

### 40.1. Useful Metrics

| Metric | Purpose |
|---|---|
| Provider assets inventoried | Track covered services and features |
| Copy types per provider | Track representations spawned per vendor |
| Unverified copy paths | Surface missing contract/technical evidence |
| New subprocessor changes | Track shifts in onward recipients |
| Sensitive fields transferred | Measure actual outbound field categories/volumes |
| Overbroad OAuth grants | Flag excessive integration privileges |
| Provider support accesses | Track JIT, case-scoping, and audit coverage |
| Export volume by purpose | Spot purpose creep or bulk exfiltration |
| Residual backup windows | Monitor copies awaiting lifecycle expiry |
| Deletion propagation lag | Track delay from restriction to ACK/observation |
| Provider delete failures | Surface failing adapters and services |
| Restore reconciliation findings | Catch stale data or revoked roles post-DR |
| Contract review coverage | Verify DPAs, features, locations, and retention |
| Region residency mismatches | Spot live config drifting from approved scope |
| Cache/index stale-serving cases | Catch lingering derivatives post-primary delete |
| AI/analytics secondary-use exceptions | Spot unapproved feature toggles |
| Credential exposure findings | Catch keys/tokens inside logs or copies |
| Portability test success | Confirm complete, clean, re-importable exports |
| Offboarding residual copies | Track unverified targets post-exit |

### 40.2. Define Honest Denominators

Claiming "100% of providers covered" demands counting all **services, features, and recipients**; "100% deletion complete" must count **all known copies, vendor attestations, backups, and external exports**—never just primary DB row counts.

### 40.3. Minimize Metrics Data Too

Keep `customerEmail` and document titles out of metric labels and logs. Isolate protected audit refs from general dashboards so monitoring never creates a shadow PII store.

### 40.4. Multi-Tier SLOs

Separate targets for:
- Time until **data stops being served** to unauthorized actors.
- Provider logical delete request/ACK lag.
- Replica, cache, and search-index convergence.
- Backup snapshot expiration schedules.
- Offboarding export/return windows.
- Incident response and escalation timelines.

Never collapse these into "all bytes vanish in N seconds."

### 40.5. Illustrative Evidence Record

~~~json
{
  "copyRequestRef": "DEMO_DELETE_A",
  "providerAssetRef": "DEMO_SAAS_FEATURE_A",
  "copyType": "PRIMARY_RECORD",
  "action": "DELETE",
  "providerOutcome": "ACKNOWLEDGED",
  "readPathObservation": "LOGICALLY_UNAVAILABLE_VERIFIED",
  "verifiedBoundary": "authenticated_customer_api",
  "residualCopyTypes": ["BACKUP_POLICY_CONTROLLED"],
  "unverifiedRecipients": ["CUSTOMER_DOWNLOADED_EXPORT"],
  "rawDataInEvidence": false
}
~~~

This record **makes no claim** that backups or downloaded files were physically wiped—it strictly records verified outcomes and explicit gaps.

## 41. Test Matrix: Provider Copies and Cross-Boundary Data

Execute tests against **vendor sandboxes or mock/synthetic fixtures**—never upload live customer records just to validate controls.

| ID | Scenario | Expected Outcome |
|---|---|---|
| P01 | Notification service needs order status only | Payload omits `CustomerEntity` |
| P02 | Developer adds `customerSecret` to DTO | Schema allowlist rejects/flags |
| P03 | Tenant A calls API referencing Tenant B resource | Integration blocks wrong tenant |
| P04 | App sends raw password to test logs | Blocked; synthetic markers only |
| P05 | Provider SDK captures `Authorization` header | Scrubbed/blocked pre-export |
| P06 | Vendor webhook sends full order JSON | Contract test catches excess fields |
| P07 | Webhook retries post-deletion | Lifecycle gate blocks resurrection |
| P08 | OAuth app requests read-all scopes | Approval blocks overbroad access |
| P09 | User revokes OAuth grant | Future reads blocked; past copies reviewed |
| P10 | SaaS CSV export exposes raw contacts | Export contract blocks out-of-purpose transfer |
| P11 | Signed export URL expires while object stays | Lifecycle check separates access vs. purge |
| P12 | User downloaded file prior to deletion | External copy tracked separately |
| P13 | Search index returns snippet of deleted record | Invalidation/reconciliation required |
| P14 | Stale cache serves data post-revocation | Out-of-policy reads blocked |
| P15 | PDF preview preserves hidden text layer | Format-aware redaction test catches |
| P16 | Thumbnail/image keeps EXIF GPS | Metadata minimization test catches |
| P17 | SaaS AI feature newly enabled | Triggers recipient/purpose review |
| P18 | Embeddings derived from restricted doc | Lineage and ACLs enforced |
| P19 | Model prompt omits PII while logs keep it | Secondary copy check catches |
| P20 | AI training terms unverified | Marked `UNKNOWN`, never guessed |
| P21 | Support ticket attaches raw DB dump | Rejected/sanitized pre-upload |
| P22 | Provider support JIT expires | Session and access revoked |
| P23 | Provider support audit logs unexposed | Assurance limitation recorded |
| P24 | SaaS region setting covers primary only | Data location matrix separates backups/logs |
| P25 | DR replica sits outside approved region | Approval gate fails closed |
| P26 | Subprocessor changes | Triggers re-evaluation and notice flow |
| P27 | Customer installs marketplace app | Undergoes separate recipient approval |
| P28 | Provider forwards data to unapproved subprocessor | Flagged as contract/map deviation |
| P29 | Encryption at rest active | Not treated as access authorization |
| P30 | CMK revoked | Key scope and plaintext derivatives checked |
| P31 | Crypto-erasure invoked | Never claims media wipe while copies survive |
| P32 | Delete API returns HTTP 202 | Status stays `PENDING_PROVIDER`, not `VERIFIED` |
| P33 | Delete request times out | Marked `UNKNOWN`; idempotent retry |
| P34 | Object missing on retry | Idempotent, yet tenant-scoped |
| P35 | Primary deleted | Search, caches, and exports audited |
| P36 | Immutable backup keeps old row | Residual window reported per policy |
| P37 | Pre-deletion backup restored | Ledger reconciliation runs pre-serve |
| P38 | Old snapshot restores revoked API key | Credentials/roles refreshed pre-reopen |
| P39 | Provider metadata logs keep email in URL | Logging fields/labels remediated |
| P40 | Support collects raw memory dump | Scope, retention, and review enforced |
| P41 | Temp export worker crashes | Orphan cleanup reclaims file |
| P42 | Retry job creates duplicate export | Idempotency/orphan detector catches |
| P43 | Mixed retention records inside one archive | Valid legal hold preserved safely |
| P44 | Legal hold released | Ordinary retention re-evaluated |
| P45 | Account terminated | Never claims physical backup purge unverified |
| P46 | User disabled while files persist | IAM revocation kept distinct from erasure |
| P47 | Migration export omits attachments | Portability fidelity check fails |
| P48 | Migration export leaks extra secrets | Export minimization test fails |
| P49 | SaaS share link revoked | Source checks + external download gap noted |
| P50 | Audit evidence embeds raw payload | Audit minimization fails |
| P51 | Inventory misses new feature | Config drift triggers owner review |
| P52 | Map records `UNKNOWN` copy as none | Validation fails |
| P53 | Provider audit report covers wrong service | Rejected as proof for this feature |
| P54 | Deleted row gone from admin UI | Never equated with backup purge |
| P55 | API test omits seeded canary check | Sink activation check fails |
| P56 | DPA omits retention clock anchor | Flagged in contract review |
| P57 | Restore drill uses raw prod in sandbox | Enclave/synthetic approval required |
| P58 | Test SaaS tenant holds live SMTP key | Isolation/credential check fails |
| P59 | Analytics export isolates single subject | Disclosure review catches |
| P60 | Outage failover switches to backup vendor | New recipient policy review runs |
| P61 | Provider feature turned off | Existing historical copies follow lifecycle |
| P62 | Primary object deleted | Noncurrent versions and snapshots audited |
| P63 | One copy adapter fails | Marked `PARTIAL` with retry/escalation |
| P64 | Single-customer request sends tenant-wide wipe | Rejected as excessive blast radius |
| P65 | Retention sweep skips remote exports | Coverage gap reported explicitly |
| P66 | Legal hold scoped to Case A | Does not blindly freeze Case B |
| P67 | Data upgraded from INTERNAL to RESTRICTED | Legacy copies and retrieval re-reviewed |
| P68 | Vendor accesses support out of case scope | Audited and escalated per policy |
| P69 | Approved positive notification test | Minimal payload reaches test sink cleanly |
| P70 | Offboarded SaaS keeps legal-hold copies | Contractual/hold constraints documented clearly |

### 41.1. Specifications Are Not Executions

A test matrix defines risk scenarios—not proof that 70 tests ran. Wire steps to real APIs, configs, roles, regions, and copy paths in authorized test sandboxes, recording **checked boundaries and evidence states**.

### 41.2. Test Positive Paths Too

A service that denies every request leaks nothing while breaking all business use cases. Test legitimate sends with approved recipients and minimal fields.

### 41.3. Run Activation Checks First

Before claiming zero raw markers hit provider logs or test sinks, send a **known-safe activation event** proving the test collector/sink actually works.

### 41.4. Never Test with Live Secrets

Use invalid dummy strings and `example.invalid` sandbox addresses so tests never spark real security incidents.

## 42. Gherkin: Governing Provider Copies

~~~gherkin
Feature: Cloud and SaaS provider copies follow approved purposes

  Scenario: A provider receives only the fields needed for notification
    Given a customer has a synthetic order with contact and payment fields
    And the approved purpose is order status notification
    When the application sends a provider request
    Then the provider payload includes only approved notification fields
    And no payment secret or raw customer profile is transferred

  Scenario: Adding a source field cannot silently widen provider transfer
    Given an approved payload schema contains order status only
    And a new sensitive field is added to the source entity
    When the provider serializer prepares the request
    Then the new field is rejected or reviewed
    And the old approved provider contract remains bounded

  Scenario: Wrong-tenant resource cannot be sent to a provider
    Given actor A belongs to tenant A
    And a synthetic order belongs to tenant B
    When actor A requests a notification for that order
    Then the application denies the unauthorized operation
    And no provider call occurs

  Scenario: A feature cannot create new copies without review
    Given the SaaS tenant was approved for document storage
    When an AI summarization feature is enabled
    Then the new data flow and recipients require review
    Before sensitive production documents are processed

  Scenario: A provider delete acknowledgment is not physical erase proof
    Given the provider returns an accepted deletion job identifier
    When the request state is recorded
    Then the job is marked pending or acknowledged according to the API
    And no unsupported claim about historical backup bytes is emitted

  Scenario: A restored snapshot cannot revive revoked data
    Given an old snapshot contains a synthetic deleted record
    And the current ledger records deletion and access revocation
    When the snapshot is restored into an isolated test environment
    Then current restrictions and credentials are reconciled
    Before the restored data can be served

  Scenario: A subprocessor change triggers reassessment
    Given a provider feature has an approved subprocessor list
    When a new subprocessor is introduced
    Then the relevant transfer, purpose and data categories are reviewed
    And unapproved transfers do not silently proceed

  Scenario: Support debug artifacts remain protected
    Given a support case contains a synthetic private marker
    When a diagnostic bundle is requested
    Then only approved sanitized fields are shared
    And the support artifact has access and retention controls

  Scenario: Exports and downloads remain distinct copies
    Given an approved report has been exported
    When the source SaaS record is deleted
    Then provider-controlled copies follow their deletion policy
    And external downloaded copies are reported separately

  Scenario: Positive approved transfer remains functional
    Given the customer owns the synthetic order
    And notification purpose and recipient are approved
    When the service sends an order status update
    Then the synthetic notification arrives at the test mailbox
    And the payload contains only approved fields
~~~

### 42.1. Gherkin Does Not Replace Integration Tests

Run tests against mock/sandbox providers and real sinks. For unobservable vendor internals like backups, assert policy/attestation contracts instead of faking disk inspection.

### 42.2. Isolate Restore Tests

Never test deletion resurrection by restoring production snapshots into open staging—use synthetic snapshots or approved secure enclaves.

### 42.3. Feature Onboarding Tests Must Check More Than Toggles

Turning on an AI feature changes runtime flows—test classification, provider/service rules, network egress, and payloads rather than asserting a config string alone.

## 43. JUnit / Spring Boot-Style Test Harness for Provider Egress

### 43.1. Unit Testing Payload Contracts

~~~java
// Pseudocode. Test fixtures, gateway and service are application-specific.
@Test
void orderNotificationDoesNotSendRawCustomerEntity() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");
    var gateway = new RecordingProviderGateway();
    var service = new ApprovedNotificationService(gateway);

    service.sendStatusUpdate(actor, "DEMO_ORDER_A");

    var payload = gateway.singleCapturedApprovedPayload();

    assertThat(payload.safeOrderStatus()).isEqualTo("SHIPPED");
    assertThat(gateway.serializedPayload())
        .doesNotContain("FAKE_PRIVACY_MARKER_CONTACT_A");
    assertThat(gateway.serializedPayload())
        .doesNotContain("FAKE_TEST_PAYMENT_SECRET");
}
~~~

This is an illustrative sketch, not standalone compilable Java. Seed synthetic fixtures and assert the gateway **received a valid call** so tests never pass vacuously.

### 43.2. Negative Wrong-Tenant Test

~~~java
@Test
void wrongTenantCannotTriggerProviderTransfer() {
    var actorA = SyntheticActor.customerOf("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        service.sendStatusUpdate(actorA, "DEMO_ORDER_TENANT_B"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(providerGateway.sentRequests()).isEmpty();
}
~~~

Verify the real outbound adapter never executes—not merely that a controller threw 403 after background workers already queued raw payloads.

### 43.3. Contract Verification Before Outbound Serialization

~~~text
1. Build DTO from approved domain projection.
2. Serialize with actual SDK/HTTP client settings.
3. Capture bytes at test egress boundary.
4. Validate allowed field names and value domains.
5. Inspect headers/query parameters as well as JSON body.
6. Assert no forbidden synthetic marker in request/logs.
7. Assert approved safe field survives.
8. Compare fieldset with versioned policy.
~~~

### 43.4. Mock Provider Deletion Tests

~~~text
Seed a synthetic provider resource and known replicas in test harness.
Invoke deletion adapter with approved request and idempotency key.
Return HTTP 202 job accepted.
Assert ledger records PENDING_PROVIDER.
Simulate asynchronous completion.
Verify active read path no longer serves resource.
Record backup copy as UNKNOWN or policy-controlled when not observable.
Retry same request and ensure scope does not widen.
~~~

### 43.5. Test Support and Error Telemetry Paths

SDKs routinely log request bodies on errors—test timeouts, 5xx replies, and validation errors with fake markers across app logs, HTTP client logs, collectors, and test sinks rather than testing only happy paths.

### 43.6. Tests Cannot Invent Contractual Facts

If automated tests lack access to vendor backups, record `UNVERIFIED`/`ATTESTED` backed by assurance reviews rather than mocking a `true` "backup deleted" flag.

## 44. CI Gates and Configuration Drift

### 44.1. Changes Triggering Re-Evaluation

| Change | Required Gate |
|---|---|
| New SaaS / provider feature | Purpose, data categories, recipients |
| Source / entity column added | Field allowlist and schema drift |
| SDK version upgrade | Auto-capture, error logging, default endpoints |
| New subprocessor | Contract, location, and notice review |
| Expanded OAuth scope | Least privilege and recipient approval |
| New AI / analytics feature | Derived copies and training/eval terms |
| Region / DR change | Copy locality and backup controls |
| BYOK / key policy change | Decrypt, backup, and key-custody impact |
| Retention update | Legacy copies and hold interactions |
| Deletion API change | Adapter semantics, async polling, retries |
| New webhook / export | New recipient and copy inventory |
| Staging seeded from prod | Privacy transformations and isolation |
| Offboarding started | Portability and residual copies |
| Provider incident | Evidence and recipient reviews |

### 44.2. CI Workflow

~~~mermaid
flowchart TD
    PR["Integration/config change"] --> I["Provider feature + inventory diff"]
    I --> S["Schema/category/purpose review"]
    S --> C["Recipient/contract/region controls"]
    C --> A["IAM and egress negative tests"]
    A --> P["Minimal payload/serialization tests"]
    P --> L["Retention, delete and restore checks"]
    L --> G{"Release decision"}
    G -- "Fail/unknown critical" --> X["Block or exception review"]
    G -- "Approved" --> R["Controlled rollout + runtime monitoring"]
~~~

### 44.3. Policy Reviews Never Replace Live Config Audits

Approved YAML files cannot stop an admin from enabling open exports or an SDK from logging tokens. Drift scans must compare live vendor settings, IAM grants, audit logs, egress, and copy inventories.

### 44.4. Never Put Real PII Through CI

CI logs and build artifacts reach wide audiences and untrusted PR branches. Use synthetic fixtures, vendor sandboxes, or mocks; reserve authorized dedicated enclaves for any sensitive tests.

### 44.5. Rollbacks Can Re-Open Exposure

Rolling back an integration can reinstate old over-broad serializers, legacy exporter URLs, or stale credentials. Gate rollbacks against policy compatibility, not just functional smoke tests.

## 45. Runbook: Onboarding a New Provider or Feature

### 45.1. Before Signing Contracts or Enabling Configs

1. Document exact use cases/purposes and why the provider is needed.
2. Build a field/record necessity matrix and classify data.
3. Bound tenants, data subjects, regions, and expected volumes.
4. Map feature copies: backups, logs, exports, AI, and support paths.
5. Inspect subprocessors, onward recipients, and customer-installed apps.
6. Review contracts/DPAs, locations, retention, deletion, incidents, audits, and exit terms.
7. Map shared responsibilities and required customer controls.
8. Select encryption/key custody and least-privilege access scopes.
9. Establish evidence owners, review triggers, and exception handling.

### 45.2. Before Production Transfers

1. Run synthetic sandbox tests.
2. Implement typed minimal DTOs and outbound field allowlists.
3. Bind live actor, resource, and purpose authorization checks.
4. Provision least-privilege OAuth scopes and service accounts.
5. Disable default raw-body logging and unneeded exporters.
6. Verify regions, feature toggles, and retention settings where configurable.
7. Run negative tests for wrong tenants, leaked secrets, and side effects.
8. Test export, download, retention, and deletion semantics.
9. Test timeouts, failure paths, retries, and DLQs.
10. Log approved config versions and remaining `UNKNOWN`s.

### 45.3. Post-Launch Operations

- Monitor provider change notices and subprocessor updates.
- Audit external OAuth grants, exports, and support sessions.
- Diff live configurations against approved policies.
- Update the copy graph whenever new features ship.
- Run sandbox deletion, revocation, and restore drills.
- Track open deletion backlogs and residual backup windows.
- Reassess whenever data classes, purposes, or regions shift.

### 45.4. Handling Missing Vendor Answers

If a provider cannot disclose where or how long sensitive copies persist, mark `UNKNOWN` and either defer launch, trim data, switch vendors, or sign formal risk acceptance—never mark `PASS` to hit a deadline.

## 46. Runbook: Offboarding and Copy Disposal

### 46.1. Preparation

1. Confirm contract termination date, data owner, exit authority, and deadlines.
2. Inventory primary records, derivatives, logs, exports, backups, subprocessors, and device copies.
3. Plan portability exports strictly for data still valid and needed.
4. Identify active legal holds and contractual/statutory preservation rules.
5. Ready target systems to ingest, verify fidelity, and enforce permissions.

### 46.2. Execution

1. Freeze creation of unnecessary new copies and external syncs.
2. Export approved data securely, reconciling counts, schemas, and attachments.
3. Cut off future user/workload access and revoke tokens.
4. Disable webhooks, integrations, scheduled exports, and AI features.
5. Trigger tenant closure/deletion via documented provider workflows.
6. Collect scoped provider ACKs, job statuses, and attestations.
7. Follow up on subprocessor and downstream recipient copies under contract.
8. Restrict active access on preserved backup/hold residuals.
9. Clean up customer-managed copies, temp exports, and sandbox tenants.
10. Record minimal evidence and open `UNKNOWN`s without pasting raw records into exit reports.

### 46.3. Never Wipe Needed Data Before Verifying Migration

Confirm export completeness and live target behavior before destructive provider deletion—without letting an endless "migration still in progress" excuse stall retention indefinitely.

### 46.4. After Tenant Closure

A vanished admin console proves nothing about vendor backups. Separate active tenant closure, residual backup windows, vendor attestations, downloaded copies, and legal holds in evidence reports.

### 46.5. Post-Exit Review

Revoke vendor support access/keys, verify DNS/webhook teardown, close open share links, decommission orphan billable assets, and update incident contacts, recording scoped sign-off.

## 47. Incident Response: Compromised or Misprocessed Provider Copies

### 47.1. Common Incident Signals

- Vendor breach/unauthorized-access notice.
- Customer spots another tenant's data inside SaaS.
- Publicly exposed object or export link.
- Support attachment carrying raw tokens or DB dumps.
- SaaS AI feature processing out-of-purpose records.
- Unapproved subprocessor or region ingesting records.
- Snapshot restore resurrecting deleted records.
- Data lingering in backups/exports past configured TTL.
- API key leaked in vendor or CI logs.
- Unapproved marketplace app holding read-all access.

### 47.2. Response Steps

1. **Contain scope:** identify provider, service, feature, copy types, data classes, tenants, and window.
2. **Stop ongoing leaks:** disable exporters/tools/integrations, revoke links/grants, and halt outbound transfers where feasible.
3. **Rotate secrets:** revoke and rotate exposed credentials, assessing token misuse.
4. **Trace recipients:** support staff, subprocessors, integration vendors, exports, and affected users.
5. **Preserve evidence safely:** gather provider incident refs, timelines, sanitized audits, and contracts—never paste raw records into wide tickets.
6. **Assess obligations:** privacy, legal, security, and business owners determine notices and rights under applicable frameworks.
7. **Coordinate provider fixes:** clean affected copies, confirm access revocations, isolate backups, and obtain attestations where possible.
8. **Audit downstream copies:** search/AI/indexes/caches, exports, browsers, logs, backups, and third parties.
9. **Fix root causes:** oversized DTOs, loose ACLs, open links, verbose SDKs, region drift, or hold conflicts.
10. **Verify fixes:** run synthetic probes across egress, read, and restore paths, tracking open `UNKNOWN`s.

### 47.3. Primary Deletion Never Fixes Exposed Copies

If an attacker or third party already downloaded data, deleting the primary object removes zero external copies. Base response strictly on verified exposure and downstream tracking.

### 47.4. Provider Outages Do Not Exempt Failover Vendors

Switching to a backup SaaS introduces a new recipient and copy path. Enforce pre-approved alternates, minimization, and contractual/regional rules—availability never overrides privacy protections automatically.

### 47.5. Post-Incident Review

Document bypassed controls, root causes, exposure windows, verified copy paths/recipients, unverified gaps, and action owners—omitting bulk raw PII from long-lived postmortems.

## 48. Case Study: Order Platform Using CRM SaaS, Notification Cloud, and AI Support

### 48.1. Context

An e-commerce platform runs internal Orders, Customers, Delivery, Payments, and Support DBs alongside Cloud/SaaS tools for:

- **CRM SaaS:** manages support tickets and case notes.
- **Notification SaaS:** sends transactional emails/SMS.
- **Object Storage:** holds invoices and attachments.
- **Analytics SaaS:** dashboards tracking ordering metrics.
- **AI Support:** ticket summarization and RAG document retrieval.
- **Managed Cache/Queue:** performance and delivery retries.
- **Cloud backup/DR:** outage recovery.

All named systems are **hypothetical**, representing no specific live vendor's policy or capabilities.

### 48.2. Source Schemas

~~~text
Customer:
  customerRef, email, phone, shippingAddress, preferences

Order:
  orderRef, tenantRef, customerRef, status, productCategory,
  totalAmount, paymentReference

SupportTicket:
  ticketRef, assignedAgentRef, customerRef,
  subject, freeTextNote, attachments

Notification:
  templateId, deliveryChannelRef, statusCode

Audit:
  actorRef, action, outcome, eventTime, policyRef
~~~

Several fields carry personal/financial sensitivity or linkability, requiring owner- and purpose-driven policies.

### 48.3. Initial Flawed Design

1. Notification SDK receives whole `CustomerEntity` objects.
2. CRM SaaS syncs entire shipping histories even when only active tickets matter.
3. Object storage bucket uses versioning while cleanup deletes only `current` versions.
4. AI support reads all CRM records via an overly broad token.
5. RAG index keeps old ticket chunks post-subject-deletion.
6. Analytics SaaS ingests raw emails and addresses just to count orders.
7. Support tickets attach live production SQL dumps.
8. Cloud logs record full headers including bearer tokens.
9. Test tenant clones production without sanitization.
10. Offboarding disables UI logins only.
11. Backup restores resurrect deleted customers.
12. A marketplace app exports all contacts to an external bucket.

### 48.4. Scoped Data Copy Map

| Service | Data Actually Needed | Copies to Track | Controls |
|---|---|---|---|
| Notification SaaS | Delivery channel ref + status template | Delivery queue, logs, vendor backups | Minimal DTO, fake sink tests, approved retention |
| CRM SaaS | Assigned case summary | Primary, search, attachments, support logs | Case-scoped fields, ACLs, ticket lifecycle |
| Object Storage | Approved invoice files | Versions, replicas, previews, CDN | File metadata labels, version-aware deletion |
| Analytics SaaS | Approved aggregates | ETL staging, warehouse, query cache, exports | Source aggregation, small-group checks |
| AI Support | Authorized ticket excerpts | Indexes, embeddings, prompts, completions, eval logs | RAG ACLs, vendor review, output gates |
| Managed Cache | Short-lived projections | Local/remote nodes, snapshots if on | Scoped keys, current data versions |
| Backup/DR | Approved service state recovery | Snapshots, replicas, restore zones | Backup policy and deletion ledger |
| Marketplace App | Approved feature fields only | External exports and app caches | Separate recipient approval and OAuth scopes |

### 48.5. Pre-Egress Approval Gate

~~~mermaid
flowchart TD
    A["Business use case + actor"] --> B["Trusted purpose and resource authorization"]
    B --> C["Approved field/record projection"]
    C --> D["Provider feature, region and recipient review"]
    D --> E{"Approved?"}
    E -- "No/Unknown" --> X["Deny/review; do not transfer"]
    E -- "Yes" --> F["Minimal provider payload"]
    F --> G["Provider service/feature"]
    G --> H["Primary + relevant copies/derivatives"]
    H --> I["Retention, deletion and restore controls"]
    I --> J["Evidence with scope and unknowns"]
~~~

### 48.6. Notification Post-Minimization

Before: app pushed emails, phones, addresses, payment refs, orders, and preferences to Notification SaaS.

After: server transmits **an approved delivery channel reference**, template ID, and safe `orderStatus`—strictly enough to execute notifications per contract without payment secrets or extra attributes.

### 48.7. Case-Scoped CRM Tickets

Support agents get assigned tickets; the backend avoids mirroring full lifetime profiles unless needed. Free-text attachments undergo classification review and scrubbing, and support uploads omit live tokens.

### 48.8. Object Versioning and Signed URLs

Deleting an invoice pointer can leave prior versions intact; deletion adapters must handle versioning lifecycles, legal holds, and replicas. Revoke signed URLs separately while tracking prior downloads outside provider control.

### 48.9. AI Features Differ from Core CRM Storage

Approving a CRM to store tickets never authorizes training or evaluating models on those tickets. Enabling AI summaries triggers reviews over prompt context, vector indexes, subprocessors, retention, output contracts, and deletion.

### 48.10. Keep Raw Emails Out of Analytics

To count orders by `productCategory`, compute approved projections/aggregates near the source instead of shipping `customerEmail` or `shippingAddress`. Run disclosure reviews on small groups or overlapping filters.

### 48.11. Source Deletion Trigger

When a customer request qualifies for deletion:
- Stop ordinary processing at the authoritative source/policy.
- Issue scoped deletion to CRM.
- Evaluate related invoices, exports, AI chunks/summaries, caches, and analytics.
- Revoke related links, integrations, and scoped credentials.
- Log provider ACKs and backup residual windows.
- Guard against old restores, CDC, and event replays.
- Report unverified gaps candidly.

### 48.12. Legal Holds

If an order falls under preservation duties, keep original evidence inside an approved vault while cutting off operational CRM views and AI summaries—neither purging held evidence nor freezing whole customer profiles forever.

### 48.13. Vendor Offboarding

When migrating off a CRM vendor:
- Export strictly required active tickets/attachments with integrity checks.
- Omit stale API keys and out-of-scope customers.
- Revoke legacy OAuth grants and webhooks.
- Close/delete the tenant and track provider erasure steps.
- Audit search, AI, backups, and support artifacts.
- Confirm disconnected marketplace apps halt syncing.
- Retain minimal audit proof.

### 48.14. Verifying Test Results

Sound evidence documents tests for wrong-tenant isolation, field allowlists, sandbox delivery, restore drills, link/access revocations, per-target deletion ACKs, and backup residual limits—never claiming zero provider copies from one empty API GET.

## 49. Architectural Trade-Offs: Use the Provider, Trim Data, or Switch?

No provider fits every data class. Weigh business utility against **verifiable protection capabilities**.

### 49.1. Decision Table

| Scenario | Option to Consider |
|---|---|
| Contract tests need no real data | Use synthetic fixtures |
| Vendor only needs order status | Enforce server-side minimal projection |
| Provider fails mandatory region/backup rules | Switch service or redesign architecture |
| Vendor support requests raw data to debug | Supply sanitized repro or controlled enclave |
| Provider lacks granular backup deletion | Pair compensating controls + approved residual, or switch vendor |
| AI feature implies unapproved training reuse | Keep disabled for sensitive datasets |
| Dashboard only needs counts | Aggregate at source under disclosure review |
| Marketplace app pulls full customer CSV | Restrict OAuth scopes or reject |
| Legacy SaaS lacks exit/export APIs | Plan portability early or migrate off |
| Assurance report omits new feature | Hold/review rather than assuming pass |

### 49.2. Ground Choices in Evidence

When answers are missing, trimming fields and scoping recipients works temporarily—but never replaces verifying authority and contracts. Every risk acceptance requires an owner, conditions, review date, and exit plan.

### 49.3. Avoid Boolean "Trusted Vendor" Thinking

Trust is scoped: a vendor fit to send transactional emails may still be unfit for health records or model training. Evaluate per feature, account, data category, region, retention, and subprocessor.

### 49.4. Never Pick Vendors by Badge Count Alone

Compliance certifications help only within covered scope, period, and service—verify actual deletion, backup, data-use, access, and onward-transfer behaviors.

## 50. Common Provider Copy Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Cloud Region A puts every copy in A | Logs/backups/support span regions | Service-specific location matrix |
| UI Delete means zero bytes left | Backups/indexes/caches persist | Scoped deletion semantics |
| Provider encrypts so minimization is optional | Plaintext runtime and derivatives stay wide | Field/purpose controls |
| BYOK stops provider from seeing anything | Runtime processing and plaintext copies exist | Review key coverage/access |
| SOC/ISO covers every feature safely | Assurance reports carry strict scopes | Check service/region/period |
| Vendor approved means all features approved | AI/analytics spawn unexpected copies | Per-feature reviews |
| Subprocessor lists need no checking | Unreviewed onward recipients | Vendor-chain governance |
| Revoking OAuth deletes exported data | Third-party copies remain | Downstream lifecycles |
| Disabling user deletes user files | Files and backups stay | IAM + deletion workflows |
| Expired export link deleted the file | Backing objects and versions remain | Artifact lifecycles |
| Deleting primary deletes all versions | Prior versions linger | Version-aware cleanup |
| Cache TTL sets total retention | Retries, backups, and logs remain | Per-copy inventories |
| Raw prod dumps in support tickets | Leaks data to support chain | Synthetic/sanitized repros |
| Testing only vendor 200 responses | Error logs dump raw payloads | Failure-path inspection |
| Client `tenantRef` grants access | Cross-tenant exports | Server-trusted bindings |
| Shipping whole entities via SDKs | Silent field creep | Typed minimal DTOs |
| Read-all OAuth scopes for convenience | Massive over-sharing | Least privilege |
| Having a DPA waives runtime IAM tests | Users retain broad grants | Live config testing |
| Contract "delete" clause needs no detail | Unclear backup semantics | Verify anchors, exceptions, proof |
| Async `DELETE` 202 equals complete | Job remains in progress | Poll and verify active paths |
| Restoring backups without reconciliation | Deleted rows resurrect | Ledger reconciliation gates |
| WORM locking everything forever | Blocks valid deletions | Scoped preservation |
| Legal hold allows all internal reuse | Purpose creep | Separate preservation from usage rights |
| Pseudonyms/embeddings are anonymous | Linkability and inversion risks | Risk-grounded classification |
| Asserting vendor does/doesn't train without proof | Unfounded claims | Verify settings and contracts |
| Provider logs are "harmless metadata" | Leaks IPs, URLs, tokens | Minimize telemetry |
| Admin exports used for fast debugging | Huge blast radius | Scoped diagnostic copies |
| Closing tenant completes offboarding | Third-party exports linger | Full exit inventory and cleanup |
| API 404 proves all copies vanished | Misses unprobed stores | Per-target evidence |
| Unknown copy locations mean zero copies | Dangerous blind spots | Explicit `UNKNOWN` tracking |
| Ignoring vendor updates post-launch | New recipient gaps | Continuous change reviews |
| Incident tickets attach full customer dumps | Expands leakage | Safe evidence refs |
| Sandboxes labeled TEST can hold live PII | Backups/logs still retain it | Synthetic-first and isolation |
| Relying on default provider ACLs/quotas | Cross-tenant exposure | Testing and posture audits |
| Deleting data while keeping ID maps forever | Persistent re-identification | Lifecycle-bound mappings |
| Provider deletion ends customer accountability | Exports/shared duties remain | Shared responsibility reviews |

## 51. Hands-On Exercise: Controlling Copies Across Three Providers

**Scenario:** A Spring Boot app holds `Customer`, `Order`, `SupportTicket`, and `Payment`. The team integrates:
- SaaS A for notifications.
- SaaS B for customer support.
- Cloud C for file storage and backups.
- Optional AI summaries, BI exports, and marketplace CRM integrations.

### 51.1. Tasks

1. Define four concrete purposes and assign business owners.
2. Build a classification/necessity matrix for email, phone, address, order status, payment ref, support notes, and attachments.
3. Choose synthetic data for tests, defining exceptions when production samples are truly needed.
4. Diagram the copy graph spanning primaries, replicas, backups, caches, logs, support, and onward recipients.
5. Separate SaaS subprocessors from customer-installed marketplace integrations.
6. Draft questions for each vendor on regions, backups, support access, and residual copies.
7. Identify encryption types and key-custody questions requiring review.
8. Design pre-egress actor/tenant/field/purpose gates.
9. Write minimal DTOs for Notification SaaS.
10. Design webhook events excluding full `CustomerEntity`.
11. Write a YAML policy enforcing safe fallbacks for unknown fields/recipients.
12. Propose metrics covering contract/assurance completeness and config drift.
13. Write tests for wrong-tenant reads, payload secrets, raw support diagnostics, and SDK error logging.
14. Model asynchronous vendor deletion and ledger states.
15. Distinguish logical non-serving, backup retention, and physical erasure.
16. Design restore reconciliation when records were deleted post-snapshot.
17. Handle a document placed under an approved legal hold.
18. Plan SaaS B offboarding covering portability exports and erasure.
19. Document limits when users downloaded CSVs prior to source deletion.
20. Write an incident runbook for a leaked SaaS A active API token.

### 51.2. Solution Sketch

~~~text
Provider A:
  purpose = send approved status notifications
  payload = approved recipient channel + template + status
  disallow = payment secret, order history, support note
  copies = provider message queue, logs, backups (to verify)

Provider B:
  purpose = support cases only
  scope = assigned case and approved fields
  copies = tickets, search index, attachments, support capture
  restrictions = case IAM, feature review, content minimization

Cloud C:
  purpose = approved file storage and recovery
  copies = object versions, replicas, snapshots, CDN if used
  controls = scoped IAM, encryption/key policy, lifecycle, restore gate

Shared controls:
  data map by feature and recipient
  provider contract + copy evidence
  synthetic sandbox tests
  owner-approved retention and exceptions
  per-target deletion/ACK/UNKNOWN
  offboarding portability and recipient cleanup
~~~

### 51.3. Acceptance Criteria

- Never copy whole customer profiles when only status is needed.
- Scope covers primaries, backups, and derived/service copies.
- Never assume single-region locality or physical erasure without proof.
- Distinguishes vendor subprocessors from independent customer integrations.
- Includes positive/negative tests, fake sinks, and activation probes.
- Covers retention, deletion, restores, legal holds, and exit plans.
- Reports explicitly bound checked assets and limitations.
- Assigns owners to open `UNKNOWN`s and exceptions.

## 52. Provider Copy Implementation Checklist

- [ ] Defined concrete purposes per Cloud/SaaS service feature.
- [ ] Assigned data owners and technical owners.
- [ ] Classified raw records, identifiers, free text, files, and derived outputs.
- [ ] Built field/record/tenant necessity matrices and outbound allowlists.
- [ ] Blocked secrets and credentials where features do not require them.
- [ ] Used synthetic fixtures for vendor sandboxes/tests wherever feasible.
- [ ] Registered approved providers, services, features, and accounts.
- [ ] Evaluated primaries, replicas, backups, snapshots, caches, and indexes.
- [ ] Added support diagnostics, logs, telemetry, AI, analytics, and exports to copy maps.
- [ ] Separated subprocessors, marketplace apps, and external recipients.
- [ ] Audited storage, processing, remote access, and DR locations independently.
- [ ] Refrained from assuming region pinning covers metadata, logs, or backups.
- [ ] Verified vendor roles and responsibilities per service.
- [ ] Clarified purpose, access, retention, deletion, and exit inside contracts/DPAs.
- [ ] Checked scope and coverage periods of vendor assurance/audit reports.
- [ ] Tracked unverified provider copies/terms alongside accountable owners.
- [ ] Minimized OAuth/API scopes and workload identities.
- [ ] Separated `VIEW`, `EXPORT`, `SHARE`, `DELETE`, and `SUPPORT_ACCESS` roles.
- [ ] Configured SDKs/HTTP clients not to log raw bodies or credentials by default.
- [ ] Configured serializers to reject new source columns automatically.
- [ ] Kept webhook/event schemas to minimal opaque references where viable.
- [ ] Applied explicit lifecycles to retry queues, DLQs, and temp files.
- [ ] Audited transit/at-rest encryption and key custody.
- [ ] Avoided equating BYOK/CMK with erasure of all copies.
- [ ] Executed tenant-isolation, wrong-account, and bulk-export negative tests.
- [ ] Governed lifecycles for signed URLs, object versions, and shared links.
- [ ] Independently reviewed AI/analytics features for purpose, recipients, and training reuse.
- [ ] Bounded scope, access, and retention on provider support artifacts.
- [ ] Clarified retention anchors and exceptions per copy type.
- [ ] Managed legal holds with authority, scope, and clean release procedures.
- [ ] Refrained from reporting logical deletes as physical erasure.
- [ ] Tracked async provider deletions to appropriate terminal states.
- [ ] Built idempotent, retry-safe deletion adapters logging per-target outcomes.
- [ ] Reported residual backup windows and unknowns candidly.
- [ ] Applied authoritative source blocks alongside copy cleanup.
- [ ] Tested restore/DR reconciliation against current deletion and revocation ledgers.
- [ ] Isolated test instances from firing production notifications, payments, or webhooks.
- [ ] Preserved positive test coverage for authorized workflows.
- [ ] Configured CI/drift alerts for feature, region, OAuth, SDK, and vendor updates.
- [ ] Backed both onboarding and offboarding with data maps and accountable owners.
- [ ] Verified portability exports for completeness and minimization.
- [ ] Refrained from equating tenant closure with zero remaining copies.
- [ ] Separated ownership and scope for customer-downloaded exports.
- [ ] Excluded raw customer payloads from audit logs and evidence repositories.
- [ ] Grounded coverage denominators across services, features, and copy types.
- [ ] Built vendor incident runbooks addressing recipients, keys, backups, and copies.
- [ ] Never asserted compliance solely from badges, certifications, or single checkboxes.
- [ ] Clearly marked unverifiable areas `UNKNOWN` or `ATTESTED`.

## 53. Summary

**Provider copies** are a central reality of **Cloud and SaaS**: once data enters a provider, multiple copies and representations arise for availability, recovery, search, analytics, AI, support, or onward sharing. Each copy carries its own purpose, classification, location, permissions, retention, deletion semantics, and evidence tier.

Ten core principles to remember:

1. **Inventory beyond provider names.** Map services, features, data classes, copies, subprocessors, regions, and recipients.
2. **Minimize before egress.** When only status is needed, never transmit whole customer profiles or secrets.
3. **Keep replicas, backups, caches, indexes, and exports distinct.** Each follows different lifecycles and erasure behavior.
4. **Make shared responsibility concrete.** Customers govern inputs, scope, grants, and integrations; providers operate infrastructure per contracts—verify exact lines.
5. **Residency exceeds primary storage.** Account for support access, telemetry, backups, compute regions, and subprocessors.
6. **Encryption complements—never replaces—authorization and retention.** BYOK/CMK adds control yet cannot wipe plaintext derivatives or govern every purpose.
7. **Contracts and runtime controls reinforce one another.** A DPA cannot stop broad console exports; an API 404 cannot prove expired backups.
8. **State deletion tiers explicitly.** Logical unavailability, provider ACKs, backup expiry, and physical erasure mean different things.
9. **Guard restores and offboarding against resurrection and leftovers.** Reconcile current restrictions, scope portable exports, and clean up onward copies.
10. **Scope every piece of evidence.** Specify actor/purpose, copy type, provider feature, verified boundary, policy version, outcomes, and remaining unverified copies.

**Key takeaway:** Never ask only **"is data stored in Cloud/SaaS?"**—ask **"exactly what did the provider receive, which copies and onward recipients can arise, for what purposes is it used, who can read it, what happens on deletion or recovery, and what portion of those guarantees can actually be verified?"** Sound engineering proves this across **data maps, classification, purpose-bound minimization, contract/recipient reviews, IAM, retention, deletion, restore gates, tests, and evidence**—never just inside a provider settings dashboard.
