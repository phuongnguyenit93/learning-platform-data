# Offboarding data: controlling data when ending a third-party relationship

**Offboarding data** is the process of **identifying, returning or migrating, restricting access to, governing retention of, and deleting data** when an organization discontinues using a vendor, SaaS platform, integration partner, data processor, or subprocessor — while **verifying real-world outcomes and managing copies that cannot be confirmed erased**. The workflow never ends when you cancel a subscription, close an account, or receive an email saying `"Your workspace is deleted"`: data can survive inside **API logs, exports, object storage, search indexes, backups, support tickets, data warehouses, AI traces, recipient devices, and subprocessors**.

This lesson sits in the **Third-party** chapter of `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, focusing on **purpose-bound data classification and minimization**, sharing controls, masking, collection limits, retention, deletion, and safeguarding **logs, copies, and test fixtures** end-to-end. Offboarding centers on properly handling **permissions, data sources, derived outputs, retention purposes, durations, legal/contractual roles, and verifiability** — never just deleting records visible in the vendor UI.

> **Principle:** Do not run `DELETE ALL` blindly just because a contract ended; nor keep everything forever because the vendor `"might need it."` Before shutting down a service, **inventory exact datasets and individual copies, verify sources and labels, select strictly necessary data to return, check retention/holds/obligations, revoke access paths in safe sequence, and collect per-target disposition evidence**. Claim `"all deleted"` only where scope and proof suffice; keep unverifiable items tagged **`PARTIAL/UNKNOWN`** with accountable owners.

**Learning objectives:** Learners can distinguish vendor offboarding from account deletion and data-subject deletion; map controller/processor/subprocessor roles and data flows; manage returns/exports, migrations, and dispositions; govern source/derived/backup/telemetry/AI artifacts; design cutovers that neither leak nor lose obligated records; revoke tokens/SCIM/OAuth/SSO/webhooks/shared links; weigh legal/contract holds and retention; author data offboarding manifests, YAML policies, PostgreSQL schemas, Java/Spring Boot pseudocode, JSON API contracts, and Mermaid diagrams; and build runbooks, negative tests, case studies, and checklists.

**Lesson boundaries:** All timestamps, policy IDs, system names, and sample configurations below are **illustrative**, not legal advice or feature commitments for any vendor. Controller/processor roles, return rights, retention durations, localization rules, backup deletion, and breach notice duties depend on **contracts, DPAs, governing laws, data categories, and specific purposes**. Verify API, SQL, YAML, and Java snippets before production use. This authoring pass **does not perform STEP 6 domain Content QA**.

## 1. What is data offboarding and why is it harder than "cancel service"?

Organizations drop CRMs, helpdesks, payment analytics tools, or cloud storage upon platform swaps, project completions, security mandates, mergers, or vendor breaches. Over its lifetime, a vendor may have ingested:

- **Identifying contact details:** emails, phones, addresses, account/subject refs.
- **Transactional records:** orders, invoice refs, payment reconciliations, refunds.
- **Support artifacts:** ticket bodies, attachments, free text, screenshots, call recordings.
- **Technical data:** access tokens, API requests, webhook payloads, audit logs, IPs, trace IDs.
- **Derived data:** search indexes, vector embeddings, risk scores, aggregates, segments.
- **Operational copies:** backups, snapshots, replicas, DLQs/retries, caches, diagnostic exports.
- **Engineering data:** production-derived QA fixtures, training samples, CI artifacts.
- **Linkable metadata:** tenant IDs, link tokens, object names, custom labels, timestamps.

A `"Delete workspace"` button may erase only **primary application tables**. **Support escalation files, subprocessors, logs, archives, financial/payment records, and downloaded copies** follow distinct — sometimes legally obligated — lifecycles.

### Ten questions of controlled offboarding

1. **What data was shared?** Fields, files, events, metadata, and derived artifacts.
2. **Who is accountable?** Controllers/processors, vendor operators, subprocessors, internal owners.
3. **Where does it live?** Primaries, replicas, regions, support portals, storage/CDNs, backups, staff laptops.
4. **Why is anything kept?** Ongoing operations, return/migration, valid retention, legal holds, or no remaining purpose.
5. **Who receives returned data?** Approved internal systems or successor processors, permissions, and lawful transfer bounds.
6. **What operations must continue?** Open support cases, invoice records, dispute evidence, breach response.
7. **When should access stop?** API keys, SSO/SCIM, service accounts, webhooks, signed URLs, recipients.
8. **What can be proven?** Live provider states, export validation, recipient sign-offs, deletion confirmations.
9. **What cannot be verified?** Offline downloads, proprietary backups/DR, vendor subprocessors.
10. **Who tracks residuals?** Owners, due dates, risk decisions, contractual follow-ups, governance closure.

The **desired outcome** is a set of evidenced decisions **per dataset, copy, and purpose** — never an unconditional `vendor_offboarded=true` flag.

## 2. Separating vendor offboarding, data-subject deletion, and access revocation

| Activity | Scope | What it does not solve automatically |
| --- | --- | --- |
| **Vendor offboarding** | All or part of data/flows entrusted to a vendor upon ending a relationship. | Grounded invoices/evidence may still remain; copies exist beyond vendor. |
| **Data-subject deletion/restriction** | Records/fields for one subject under grounded authorization. | Does not erase whole corporate accounts, contracts, or invoices. |
| **Revoking OAuth / API keys** | Cuts one active access pathway. | Leaves previously ingested or exported vendor data intact. |
| **Disabling SSO / SCIM users** | Blocks human logins and future user syncs. | Service accounts, cached sessions, API tokens, and shared links linger. |
| **Canceling subscription** | Terminates commercial billing/service rights. | Guarantees neither data return, storage erasure, nor backup purges. |
| **Deleting primary tenant** | Deletes workspace/records inside current SaaS layer. | Logs, backups, subprocessors, and external exports diverge. |
| **Returning / exporting data** | Extracts usable continuity datasets per contract. | Leaves vendor copies intact and risks stuffing excess fields into exports. |
| **Retention / legal holds** | Preserves strictly grounded subsets. | Never excuses hoarding raw data out of scope or freezing whole tenants. |
| **Verified disposition** | Confirms handling across observable targets. | Cannot verify unauthorized offline copies or unobservable internals. |

**Never resolve a subject-level erasure request by wiping an entire vendor**, risking valid records; conversely, never treat vendor offboarding as an excuse to ignore expired field-level deletion rules.

## 3. Data relationships: controllers, processors, subprocessors, and independent third parties

Assigning ownership and return/erasure authority requires classifying **each party's true role in each exact data flow**, rather than relying on the generic `"vendor"` label.

| Role in a contract / flow | What to verify | Risk if misunderstood |
| --- | --- | --- |
| **Decision-maker (controller equivalent)** | Who decides purposes, retention, disclosures, and subject duties? | Assigns deletion/retention authority to wrong entity. |
| **On-behalf handler (processor equivalent)** | Instructions, return/delete duties, security, audits, subprocessors, DSR help? | Vendor reuses data out of scope or skips proper returns. |
| **Subprocessor** | Subcontractor chains, purposes, locations, flow-down obligations. | Primary purged while OCR/AI/CDN/backups linger. |
| **Independent third party / recipient** | Data shared for independent purposes with distinct rights/duties. | Falsely asserting your vendor can wipe external partners' copies. |
| **Joint arrangement (if applicable)** | Shared decision-making and allocated obligations. | Lacks clear owners for exit and subject requests. |
| **Internal service owner** | Inventory, cutover, continuity, evidence, sign-off. | Nobody spots lingering APIs, webhooks, or warehouse syncs. |

**One vendor can hold multiple roles across datasets.** For example, it may process ticket messages strictly under your instructions while retaining billing/anti-fraud records independently — **segregate datasets and legal bases** rather than forcing one blanket wipe rule across everything.

### Agreements and artifacts to audit

- Active service agreements, DPAs, and security annexes.
- Data maps, Records of Processing, system inventories, vendor/subprocessor registers.
- Data ownership, portability/export assistance, and termination-assistance clauses.
- Retention schedules, backup restoration rules, security-incident duties.
- Data residency/transfer mechanisms, cross-border processors, remote support locations.
- Confidentiality, deletion certificates, audit rights, evidence standards.
- Licensing/ownership of derived data, model outputs, and training/eval artifacts.
- Settlements, invoicing, disputes, legal holds, and continuity commitments.

**Never invent statutory retention/deletion timelines** without jurisdiction context and legal review; policies must reference authoritative decisions.

## 4. Exit triggers and scopes: not every exit closes an entire vendor

Common exit triggers include:

1. **Contract expiration** without renewal.
2. **SaaS replacement** or migration to a new cloud/processor.
3. **Retiring one feature or integration** while keeping other vendor services live.
4. **Offboarding one tenant, team, or project** inside a shared vendor account.
5. **Vendor security incident** demanding rapid scope reduction or termination.
6. **Subprocessor shift** failing approved controls.
7. **End of data purpose** requiring purging one category while keeping the vendor.
8. **M&A or ownership change** shifting controller/recipient boundaries.
9. **Residency or contractual shifts** requiring relocation to compliant regions.
10. **Service outage/failover exit** demanding safe recovery exports mid-disruption.

### Scoping must stay granular

| Scope | Example | Key caution |
| --- | --- | --- |
| Vendor-wide | Shutting down helpdesk SaaS completely. | Spans thousands of records, support artifacts, subprocessors, backups, exports. |
| Tenant / workspace | Offboarding one org inside multi-tenant SaaS. | Protect sibling tenants and shared metadata from accidental wipes. |
| Feature / integration | Disabling AI summaries or Slack exports. | Derived vectors/model traces follow different paths than core tickets. |
| Dataset / data category | Dropping personal contacts while keeping invoices. | Enforce per-field masking, minimization, and separate retention. |
| Recipient / channel | Cutting webhook feed to Partner A. | Clear replays, retries, DLQs, and prior exports. |
| Region / account | Exiting an unapproved geographic region. | Address backups, remote support access, replicas, and key residency. |

**Inside multi-tenant SaaS platforms**, a `"delete organization"` action can ripple into shared resources, audit trails, and billing — enforce **exact tenant/resource/record boundaries** and dependency checks.

## 5. Data inventory: from fields to copies, recipients, and purposes

Governed offboarding depends on **source-to-copy lineage**, tracking both systems and **actual payloads and privileges**:

| Object | Examples | Questions to answer |
| --- | --- | --- |
| Primary records | Contacts, tickets, invoices, notes. | Categories, owners, purposes, tenants, retention? |
| Unstructured files | PDFs, Office docs, images, audio, attachments. | OCR layers, embedded metadata, hidden sheets/versions? |
| API/webhook events | Order updates, contact syncs, error dumps. | Headers, keys, retries, recipients, versions? |
| Integration credentials | OAuth grants, API keys, webhooks, principals. | Issuers, live states, leaked copies in logs? |
| Derived / search | Summaries, embeddings, indexes, risk scores. | Re-identifiable/linkable? Who owns derived data? |
| Logs / telemetry | IPs, trace IDs, request bodies, access logs. | Operational purpose, TTLs, exports? |
| Support ops | Tickets, attachments, remote session recordings. | Do vendor support/subcontractors keep copies? |
| Backups / DR | Snapshots, archives, replicas, cold vaults. | Retention schedules, restore gates, key custody? |
| Downstream targets | Subprocessors, BI exports, reports, recipients. | Who holds delete, audit, and attestation rights? |
| Dev / QA | Test fixtures, staging clones, QA screenshots. | Production-derived PII? TTLs and cleanup status? |
| External recipients | Offline CSVs/PDFs, email attachments, partner pulls. | Contractual disposal terms vs unreachable devices? |

### Minimum per-copy data map

- Stable `asset_ref` and `copy_ref` without raw customer names.
- `source_system_ref`, `vendor_ref`, `tenant_scope_ref`, `dataset_version_ref`.
- `classification_ref`: sensitivity/category at record and field granularity.
- `processing_purpose_ref`, `contract_basis_ref`, `retention_policy_ref`.
- `recipient_processor_ref`, `subprocessor_ref`, `region_ref` where applicable.
- `copy_kind`: primary, replica, cache, log, backup, export, AI trace, attachment.
- `owner_ref`, effective permissions/ACLs, and last verification timestamp.
- `return_required`, `delete_required`, and versioned `hold_ref` decisions.
- `disposition_state`, `evidence_ref`, and `unknown_gaps`.

**Never infer `"zero data"` from an empty API listing** — permissions, scopes, API versions, vendor restrictions, or cold archives may simply hide existing copies.

## 6. Classification: one vendor holds multiple data categories with distinct lifecycles

| Data category | Initial purpose | Exit action to evaluate |
| --- | --- | --- |
| Shipping contact | Fulfillment. | Return only if still needed; wipe raw vendor copies post-purpose/hold check. |
| Customer support note | Support investigation. | Selective export/return, free-text redaction, attachment/retention handling. |
| Invoice / contract record | Financial/contractual obligations. | Return needed records; preserve grounded records properly. |
| Auth tokens | Connector/service access. | Revoke, rotate, kill active sessions; sweep logs/copies for secrets. |
| Billing metadata | Vendor account/legal billing. | Follows distinct purpose/retention from customer payloads. |
| Security audit trail | Forensics/incident/audit trails. | Apply holds, chain-of-custody, restricted evidence ACLs. |
| Derived aggregates | Analytics. | Audit linkability, recipients, and grounded retention — never auto-`Public`. |
| AI embeddings / summaries | Search/summarization. | Treat as derived assets; check index/cache/model obligations. |
| Support screenshots / HARs | Troubleshooting. | Often hide raw PII/secrets; scrub attachments and ticket exports. |
| QA / test clones | Engineering support. | Ban live prod copies by default; wipe isolated sandboxes cleanly. |

**Never apply one vendor-account sensitivity label as the universal retention rule for every column.** Never assume **encryption, hashing, tokenization, or masking** makes data anonymous for infinite storage — wherever mapping tables, linkability, or sensitive details persist, classify and govern them cleanly.

## 7. End-to-end offboarding flow diagram

```mermaid
flowchart TD
    OWN["Internal business/data owner"] --> GOV["Exit inventory + policy decisions"]
    LAW["Contract/DPA/retention/hold decisions"] --> GOV
    VND[("Vendor primary SaaS workspace")] --> EXP["Approved return/export pipeline"]
    VND --> SUB[("Subprocessors: OCR/AI/CDN/logs")]
    VND --> BK[("Vendor backups/replicas")]
    VND --> TEL[("Vendor telemetry/support records")]
    VND --> SH[("External downloads/shared links")]
    EXP --> SAFE["Validate, minimize and transfer securely"]
    SAFE --> NEW[("Approved successor system")]
    GOV --> EXP
    GOV --> STOP["Stop new ingestion / revoke access"]
    GOV --> DIS["Per-copy delete/retain/return plan"]
    DIS --> VND
    DIS --> SUB
    DIS --> BK
    DIS --> TEL
    DIS --> SH
    NEW --> REV["Integrity/business/permission checks"]
    DIS --> VER["Provider/subprocessor evidence"]
    REV --> CLOSE["Reconciliation with residual owners"]
    VER --> CLOSE
    STOP --> CLOSE
```

**Do not misread this diagram as guaranteed universal erasure.** Every vendor/subprocessor layer carries unique access, evidence, and retention constraints; track unverifiable targets as `UNKNOWN/CONTRACTUAL_FOLLOWUP` until stronger proof arrives.

## 8. Operational phases: discovery -> freeze -> return -> revoke -> dispose -> verify

| Phase | Objective | Exit criteria |
| --- | --- | --- |
| **0. Plan** | Scope, owners, contracts, categories/purposes/holds, successor readiness. | Signed offboarding manifest. |
| **1. Discover** | Inventory sources/copies, access paths, subprocessors, geo, artifacts. | Known gaps and owners logged. |
| **2. Contain/freeze** | Halt fresh unneeded transfers to the vendor. | New writes/syncs/routing visibly blocked. |
| **3. Return/migrate** | Extract strictly needed datasets/fields and migrate securely. | Target data validated against purpose without oversharing. |
| **4. Cutover/revoke** | Shift live traffic and disable legacy permissions/connectors. | Zero unauthorized access; retries/mirrors/replays checked. |
| **5. Dispose/retain** | Execute per-copy deletion/retention honoring holds and target semantics. | Applied/partial per-copy states backed by evidence. |
| **6. Verify/close** | Confirm recipients, backups, subprocessors, incidents, residual risks. | Honest scoped closure + owned follow-ups. |

**Phases can overlap:** active compromises mandate immediate revocation ahead of full returns; normal migrations often complete **returns prior to revocations** to avoid stranding operational data. Still enforce **upstream containment** and **per-step authorization** throughout without widening access merely because cutover feels inconvenient.

## 9. Returning data does not mean taking "everything the vendor holds"

Organizations must specify precisely **which subsets merit return** based on contracts, purposes, portability rights, and continuity needs. A blanket full-tenant dump pulls in:

- Data past purpose expiry or lacking transfer grounds into the successor.
- Deleted or restricted subjects sitting in old exports or snapshots.
- Free-text PII and secrets buried in support notes and attachments.
- Vendor-internal secrets, session IDs, support traces, and ops metadata.
- Duplicate rows, foreign-tenant records, and archived versions.
- Hidden spreadsheet tabs, embedded doc metadata, and signed URLs.
- Unapproved analytics features and inferred attributes.
- Sensitive internal security findings exposed into a broader successor workspace.

### Minimized return workflow

1. Define **approved purposes and record/field types** — never `SELECT *`.
2. Build a **return manifest** locking schema/content versions, filters, allowed fields/recipients, retention, and evidence.
3. Bound **time windows, tenants, open cases, and obligated history** per policy.
4. Apply **retention/deletion/hold filters pre-export**, blocking deleted fields from returning.
5. Execute via **protected export pipelines** using least-privilege vendor APIs with raw log sanitization.
6. Encrypt and ship solely to **trusted destinations** with segregated keys, transports, and recipients.
7. **Validate output bytes:** schemas, safe counts, file integrity, deduplication, categories, and hidden layers.
8. Import **idempotently with replay ordering** inside staged quarantine instead of opening broad successor ACLs.
9. Verify **business completeness** (open cases, invoice lineage), row/tenant/purpose permissions, and target minimization.
10. Only post-validated return do you release dependencies and cut final read credentials safely.

**Export success never proves vendor deletion.** Data return and copy erasure obey separate authorities, approvals, statuses, and proof.

## 10. Data contracts when migrating to successor systems

A data return contract should declare:

| Field | Illustrative example | Why it matters |
| --- | --- | --- |
| Dataset ref | `support_open_cases_v5`. | Prevents grabbing the entire tenant blindly. |
| Source snapshot / timestamp | Approved checkpoint/watermark. | Reconciles cutover deltas cleanly. |
| Schema version | `support_export_schema_v5`. | Blocks unexpected extra fields. |
| Allowed fields | `case_ref`, `status`, `assigned_team_ref`. | Limits return strictly to operational need. |
| Restricted fields | `contact_phone` (conditional on purpose). | Demands strict ACLs, masking, or split export. |
| Excluded fields | Tokens, unrelated notes/metadata. | Prevents over-sharing during transition. |
| Tenant / record scope | `tenant_opaque_demo`, open-case filter. | Prevents cross-tenant leaks. |
| Recipient / destination | Trusted successor account and region. | Binds permissions and data residency. |
| Format / encoding | Contracted JSONL/CSV/Parquet. | Avoids hidden data, truncation, and injection. |
| Encryption / keys | Owner-approved transport/envelope keys. | Bans public links holding bearer tokens. |
| Deletion ledger watermark | Latest trusted restriction state. | Stops deleted rows from reappearing. |
| Return verification | Manifest digest, counts, validation report. | Proves target received the exact version. |
| Post-return disposition | Delete or retain with holds. | Ensures vendor copies do not linger. |

### CSV/Office formula injection and hidden layers

User-supplied strings in CSV/Excel exports can trigger spreadsheet formula evaluation. All export/import code must enforce **strict schema parsing, formula escaping, hidden-sheet/comment scans, and executable-content rules** beyond simple email regexes. Never open untrusted migration files on machines holding production credentials.

## 11. Preventing leaks during export, transport, and staging

- **Never return raw datasets over email, Slack, or support tickets** `"for speed."`
- Issue narrowly scoped, time-boxed **export-specific grants** tied to exact datasets, fields, tenants, and recipients.
- **Encrypt in transit and at rest** under workload-scoped keys — never embed keys inside ZIP filenames, URL query strings, or CI logs.
- Scope presigned URLs tightly by TTL and recipient, recognizing **link expiry never deletes copies**.
- Assign staging buckets/files explicit **owners, classifications, retention, inventories, and cleanup gates**.
- Block **full request/response logs**, raw SQL binds, and raw DLP snippets across migration jobs.
- Scan **final serialized artifact bytes/versions**, reconcile digests, and reject opaque unscannable formats.
- Number/version chunked transfers cleanly, verifying completeness and purging orphaned partial uploads.
- Run **checksums plus semantic validation** — valid hashes never verify field allowlists or ACLs.
- Import into successors via **least privilege**, quarantining any schema, tenant, or label mismatch.
- Persist metadata-only audit trails without duplicating raw exported rows inside evidence stores.

## 12. Cutting legacy ingress and egress paths cleanly

Closing a vendor login leaves **multiple hidden pipelines** still pushing or pulling source data:

| Access path | Offboarding action |
| --- | --- |
| OAuth grants / refresh tokens | Revoke consents/grants; verify resource servers reject live tokens. |
| API keys / service accounts | Rotate/revoke cleanly; separate dedicated vs shared secrets. |
| SSO / SAML / OIDC | Disable enterprise apps, group mappings, sessions, and provisioning. |
| SCIM / directory sync | Halt provisioning; sweep leftover local/group accounts. |
| Webhooks / callbacks | Remove subscriptions, endpoints, signing secrets, retries/DLQs. |
| ETL / CDC connectors | Halt syncs, snapshots/backfills, grants, queued jobs, landing zones. |
| Storage buckets / shared links | Revoke bucket ACLs, IAM roles, service principals, signed URLs. |
| CI/CD integrations | Purge pipeline tokens, automated jobs, report bots, build artifacts. |
| Network / VPN / peering | Tear down scoped routes, firewall rules, workload mTLS certs. |
| Support access | Kill delegated logins, JIT sessions, support export links. |
| Subprocessors | Propagate offboarding notices, revocations, and copy disposition. |
| Billing / admin roles | Segregate justified billing/evidence logins from data-plane access. |

**Never blindly nuke shared secrets** needed by unrelated active integrations. Map **key ownership and dependencies** first to cut legacy vendor reach cleanly without self-inflicted outages, while rotating any exposed credentials.

## 13. Cutover ordering: preventing data loss or lingering access

A standard cutover sequence runs:

1. **Lock scope:** data contracts, field/record filters, approved recipients, owners.
2. **Establish checkpoints/watermarks** separating baseline returns from cutover deltas.
3. **Run dual-read/dual-write solely under approved plans** to avoid spraying raw PII unnecessarily.
4. **Stop emitting fresh non-essential events** to the old vendor while keeping approved export windows open.
5. **Transmit the return dataset** over authorized encrypted channels; verify bytes and target semantics.
6. **Reconcile incremental deltas** alongside current deletion/restriction ledgers.
7. **Flip live traffic/consumers**, confirming continuity and successor access boundaries.
8. **Cut old vendor ingress/egress**, revoking OAuth, API keys, webhooks, SSO, and support grants.
9. **Drain/kill retries and DLQs** capable of recreating data at the old vendor.
10. **Trigger per-copy deletion/retention workflows**, holds, backlogs, and subprocessor notices.
11. **Verify zero live traffic** across traces, APIs, and network logs within observed windows.
12. **Close offboarding strictly by evidence**, handing residuals with owners to ongoing tracking.

### Emergency offboarding

During vendor compromises or severe abuse, **revoke immediately** and fall back to continuity modes rather than leaving attacker channels open for `"export convenience."` Authorized incident leaders decide, documenting **business impact, recovery options, unresolved return gaps, and communications**.

## 14. Data disposition matrix: return, delete, retain, restrict, verify

Split offboarding actions per dataset, copy, and purpose — never apply one global `DELETE_VENDOR=true`.

| Condition | Primary disposition | What to verify |
| --- | --- | --- |
| Records still needed at successor | `RETURN_THEN_DELETE_SOURCE` (when approved). | Field allowlists, integrity, target ACLs, deletion ledger. |
| Purpose ended, zero holds/duties | `DELETE_OR_DEIDENTIFY_AS_APPROVED`. | Per-copy status/evidence; never keep merely out of backup convenience. |
| Active authorized legal/security hold | `RESTRICT_AND_RETAIN_SCOPED`. | Hold scope, tight ACLs, review/expiry, zero unrelated reuse. |
| Vendor keeps independent billing/tx logs | `RETAIN_VENDOR_SCOPED` per role review. | Exact categories, purpose, lawful retention, authorized readers. |
| Secrets/API tokens shared with vendor | `REVOKE_ROTATE_AND_REVIEW_COPIES`. | Still active? Tokens lingering inside logs or snapshots? |
| Analytics aggregates needed | `RETURN_AGGREGATE_ONLY` if sufficient. | Small cells/linkability, contracts, approved recipients. |
| Raw support attachments unneeded | `DELETE_VENDOR_AND_SUBPROCESSOR_COPIES`. | Escalations, attachments, OCR indexes, logs, backups. |
| Data forwarded to independent partner | `RECIPIENT_DISPOSITION_WORKFLOW`. | Vendor cannot delete external partners' offline copies. |
| Copies unenumerable / unauditable | `UNKNOWN_OR_CONTRACTUAL_FOLLOWUP`. | Evidence limits, owner, due date, risk/compensating steps. |
| Records needed without full dump | `MINIMIZED_STAGED_RETURN`. | Granular record/field splitting instead of `SELECT *`. |

### Never treat delete, anonymize, and crypto-erasure as synonyms

- **Delete:** invokes vendor target deletion per API semantics, often leaving backups/replicas under separate lifecycles.
- **Redact/mask:** obscures display fields while leaving untouched raw copies needing separate handling.
- **Anonymize:** demands evaluating re-identification under threat models, context, and auxiliary joins — **hashing/tokenization never auto-anonymizes**.
- **Crypto-erasure:** applies solely where per-tenant/dataset key granularity destroys decryption capability cleanly — if shared keys, backups, or plaintext copies survive, never claim erasure.
- **Restrict:** blocks processing/reads where preservation obligations bar deletion after operational purpose ends.
- **Return:** spawns a brand-new copy at the successor requiring fresh classification, retention, owners, and permissions.

## 15. Retention and legal holds when vendors exit

`RESTRICTED` never dictates *when* to delete. Retention requires:

1. **Record types and field scopes:** contacts differ from invoices; support notes differ from audit logs.
2. **Exact triggers:** fulfillment end, ticket closure, contract end, incident closure.
3. **Per-copy purpose:** operations, audit, billing, DR recovery, support, forensics.
4. **Applicable legal/regulatory/contractual basis**, verified by competent owners.
5. **Legal holds:** creation criteria, approving authority, scope, review triggers, release.
6. **Subprocessors and external copies:** flow-down clauses and auditability.
7. **Target stores:** primaries, logs, backups, replicas, exports, partners, AI stores.
8. **Protection while retained:** ACLs, keys, banning reuse for legacy purposes.
9. **Disposition mechanics:** delete/return/anonymize, verification, residual owners.
10. **Restore blocks:** keeping erased/restricted items blocked across future restores.

### A tricky real-world overlap

A single ticket holds both a customer phone number (delivery purpose ended) and an invoice PDF (obligated financial retention). **Neither wipe the whole record to boost deletion KPIs**, nor use the invoice as an excuse to hoard raw phones across logs and attachments. Separate **fields, records, and document contents** cleanly via distinct retention/hold rules.

### "Contract termination" is not the sole retention trigger

Records carry triggers anchored to **transactions, tickets, laws, or subject rights** independent of contract dates. Reconcile mismatches between vendor `end_of_contract` schedules and internal `invoice_finalized_at` rules under proper authority rather than guessing one `deletion_due_at`.

## 16. Backups and DR: what is practically verifiable deletion?

Immutable recovery backups often block instant row deletion long after live SaaS tables clear.

### Mandatory questions

- Which backups contain the data (**scope, timeframes, versions**)?
- Do **PITR, incremental chains, replicas, snapshots, or cold archives** exist?
- At what **key granularity** are backups encrypted — can one tenant erase cleanly without hurting others?
- Do active holds, breach forensics, or recovery obligations apply?
- On restore, how do **post-snapshot deletes and restrictions** apply **before serving**?
- Who verifies vendor restore drills, DR regions, and subprocessor backups?
- What evidence tier exists: policy/config/contract attestation vs per-backup purge?
- Did exports, customer downloads, or cloud mirrors already leave the vendor?

### Restore gates

```mermaid
flowchart TD
    B[("Historical vendor/partner backup")] --> ISO["Restore to isolated non-serving environment"]
    LED[("Current deletion/restriction ledger")] --> CHECK["Version and policy reconciliation"]
    ISO --> CHECK
    POL["Current IAM/retention/tenant purposes"] --> CHECK
    CHECK --> REMOVE["Apply post-snapshot deletion/restriction"]
    REMOVE --> TEST["Synthetic revoked-record + access tests"]
    TEST --> DEC{"Controls verified?"}
    DEC -- "Yes" --> SERVE["Scoped serving / permitted return"]
    DEC -- "No" --> Q["Quarantine and remediate"]
```

**Example:** D0 snapshot captures a contact. D1 approves an internal deletion decision. D2 vendor restores D0 and re-syncs. Without independent deletion ledgers and version guards, **the erased contact resurrects**, breaking offboarding despite prior API deletes.

### What counts as reasonable evidence?

Combine **active store access/readback checks**, **documented vendor backup lifecycles**, expiry windows, restore restrictions, and scoped attestations. Never interpret an `"all backups wiped"` email as independent byte-level verification lacking audit proof.

## 17. Logs, telemetry, support tickets, and audits: forgotten copy stores

Vendors hide copies across:

- API gateway logs, HTTP query strings, header dumps.
- Error traces, stack dumps, DLP match snippets, SQL binds.
- App audit trails, sessions, SSO events, support action logs.
- APM spans, distributed traces, metric labels.
- Webhook retries, DLQs, dead payloads.
- SaaS support escalations, screenshots, call recordings.
- Debug bundles, HAR captures, browser session replays, CI logs.
- Billing logs, usage counters, tenant metadata.
- Security forensic snapshots under hold.
- External cloud or observability subprocessors.

### Classify by purpose instead of saying "logs aren't data"

Access logs carrying `user_email`, `ip_address`, and `ticket_ref` stay linkable personal records serving a **distinct security/audit purpose** separate from tickets. During offboarding:

1. **Separate raw-payload logs** from minimal audit metadata.
2. Halt **fresh ingestion** and tighten redaction to stop new leaks.
3. Query vendors on **log categories, visibility, TTLs, and support exports**.
4. Request disposition/retention under exact contracts and legal holds.
5. Never duplicate raw logs into exit evidence; keep opaque refs and controlled reports.
6. Whenever secrets surface inside logs, **revoke and rotate immediately** alongside log cleanup.
7. Reconcile **external observability SaaS** and trace subprocessors.
8. Mark **`UNKNOWN`** wherever vendors withhold evidence.

**Keeping audits to prove offboarding never justifies storing raw personal data inside audit logs forever.** Keep decision, outcome, actor refs, and request IDs inside governed retention stores.

## 18. Derived data: vectors, AI, search indexes, OCR, and model outputs

Derived artifacts leak sensitive details even without verbatim text:

| Derived asset | Example | Offboarding check |
| --- | --- | --- |
| Search indexes | Ticket body tokens, snippets, highlights. | Purge subject/source docs and confirm index sync/rebuild. |
| OCR / extracted text | Plain text extracted from ID/invoice PDFs. | Return/purge source files, OCR extracts, and metadata alike. |
| Embeddings / vectors | Support note vectors or profile embeddings. | Check linkability, k-NN leakage, vector-store deletion. |
| AI summaries | Call/ticket summaries holding names/phones. | Classify content and trace copies across logs/caches. |
| Training / eval sets | Fine-tuning/QA corpora from customer notes. | Check consents, contracts, lifecycles, model provenance. |
| Fine-tuned models | Weights/checkpoints shaped by customer inputs. | Review contractual unlearning/model-handling limits honestly. |
| Segments / features | Risk scores, behavioral tags. | Assess inference risk and transfer boundaries. |
| Analytics aggregates | Daily counts across tiny cohorts. | Check group inference and recipient authority. |
| Attachment previews | Thumbnails, transcoded media, rendered PDFs. | Sweep derivative buckets and CDN caches. |

### AI vendor exit questions

- Did the vendor use customer inputs for **training, fine-tuning, evaluation, caching, or support**, under which authority?
- Do inputs/outputs linger inside **prompt logs, tool traces, moderation queues, or vector indexes**?
- Does the vendor separate **customer content**, model artifacts, safety telemetry, and billing logs?
- Do **subprocessors** host embeddings, storage, OCR, or analytics?
- Does `"no training"` equal `"no retention"`? **No** — audit retention terms separately.
- Can indexes erase **per document or per tenant**, and rebuild cleanly after source changes?
- Where weights were affected, what contractual remedies exist — never claim `"deleting a prompt makes the model forget instantly."`
- Where did AI outputs land across **tickets, CRMs, or data warehouses**?
- Could exported prompt/output logs leak hidden tool calls or secrets?

**Never mark embeddings or aggregates `Public` simply because raw email/text isn't human-readable.** Evaluate linkage, reconstruction, and recipient reach before declassifying.

## 19. Share links, partner downloads, and external recipients

Separate three copy custodians:

1. **Vendor-controlled copies:** erasable or restrictable via vendor APIs/contracts within scope.
2. **Subprocessor-controlled copies:** bound via flow-down duties, often yielding indirect assurance.
3. **Independent/offline recipient copies:** files downloaded by partners, staff, or customers beyond direct vendor revocation.

### Honest status matrix

| Scenario | What can be verified | What remains unproven |
| --- | --- | --- |
| Signed URL revoked | Source link/grant fails future downloads. | Previously downloaded offline files vanished. |
| Public share disabled | Anonymous/public web access blocked. | Old traces, CDN caches, or prior saves cleared. |
| Vendor workspace deleted | Primary workspace returns not found. | Subprocessors and backups fully purged. |
| Recipient confirms deletion | Signed contract reply within recipient scope. | Independent forensic wipe across all devices if unaudited. |
| Cross-region replica disabled | No fresh regional syncs occur. | Historical snapshots/replicas handled. |
| Encryption key revoked | Decryption blocked under revoked key grant. | Plaintext extracts or escrowed keys don't survive. |

**Protect recipient communications:** never attach full customer lists to emails requesting partner deletions — use opaque dataset refs, locked portals, and formal response policies.

## 20. Subprocessors and chains of custody

Vendors rely on cloud hosts, email relays, OCR engines, CDNs, backup tools, analytics, AI, and BPOs. Drive **flow-down disposition** per data category:

| Subprocessor role | Likely data held | Confirmation needed |
| --- | --- | --- |
| Cloud host | App DBs, object stores, snapshots. | Primary/backup deletion behavior, key custody, regions. |
| OCR / Document AI | Images, PDFs, extracted text. | Job payloads, outputs, caches/logs, model training use. |
| CDN | Cached attachments and thumbnails. | TTLs, invalidation/purge, edge logs, downloads. |
| Email/SMS relay | Contacts and message contents. | Delivery logs, retries, suppression lists, billing logs. |
| Security monitoring | Raw logs/traces, breach artifacts. | Retention/holds, viewer ACLs, exports. |
| Payment processor | Transaction/payment refs. | Independent legal retention — do not demand illegal wipes. |
| Analytics / AI | Features, vectors, summaries, aggregates. | Derived lifecycles, training/eval bans. |
| Backup / DR operator | Bulk recovery snapshots. | Recovery chain, restore gates, expiry dates. |
| Support BPO | Tickets, screenshots, recordings. | Staff offboarding, endpoint rules, export cleanup. |

Track **chain of custody** using copy refs, transfers, processors, operations, and evidence — omitting raw payloads. Where vendors state `"subprocessors auto-delete"` without policies/versions/scopes, log **`contractual attestation`** rather than **`independent observed deletion`**.

## 21. Privileges, secrets, certificates, and network access: truly severing access

Data offboarding leaks whenever old connectors keep running. Sweep:

- Vendor app registrations, OAuth grants, refresh tokens, scopes.
- Static API keys, webhook signing secrets, service credentials.
- Enterprise SSO apps, group mappings, SCIM syncs, local SaaS logins.
- Temporary privileged vendor support grants, remote sessions, break-glass roles.
- Cloud IAM roles, cross-account trusts, workload identity federations.
- Bucket policies, shared drives, external collaboration links.
- DB read replicas, replication slots, CDC connectors, ETL accounts.
- Kafka/RabbitMQ/queue publish/subscribe ACLs, DLQ/redrive principals.
- KMS key policies, decrypt grants, encryption contexts.
- VPNs, VPC peering, private endpoints, IP allowlists, mTLS certs.
- CI/CD secrets, ticketing bots, QA/report integrations.
- Billing/admin portals: cleanly decouple billing continuity from data-plane access.

### Verify revocation with live denial checks

Disabling an SSO user never invalidates a SaaS connector's OAuth refresh token in IAM. Post-cutover, test directly that **legacy tokens/grants are rejected**, scheduled syncs halt, and webhook retries cannot recreate records.

**Conversely, revoking every key prematurely before verifying returns** risks stranding obligated continuity records — sequence cutovers carefully with documented fallbacks.

## 22. Data residency and cross-border processing

An account hosted in Region A may still touch:

- Primary vs DR storage regions.
- Overseas support staff viewing live workspaces.
- Global CDNs, edge caches, backups, or email relays.
- Foreign logging/SIEM pipelines and subprocessors.
- Staging export buckets, KMS regions, CI/QA clones.
- Cross-border AI inference, training, and eval services.
- Support attachments and remote staff downloads.

**Geographic compliance spans the whole data graph**, never just billing addresses or UI region tags. When migrating to a successor, verify **destination regions, roles, foreign access, and valid transfer bases** — never claim switching vendors solves localization gaps without complete copy lineage.

### Quick residency checklist

| Asset | Current copy / region | Target region | Approval / open issue |
| --- | --- | --- | --- |
| Support cases primary | Vendor Region A | Successor Region A | Verify field purposes and retention. |
| Staging export bucket | Region B, short TTL | Return target A | Audit transfers, keys, and logs. |
| AI vector store | Subprocessor Region C | No successor copy | Requires derived-data disposition. |
| Vendor DR snapshots | Multi-region / unknown | Zero active import | Contractual expiry + restore guards. |
| Partner downloads | Unknown / offline | Uncontrolled | Recipient follow-up / `UNKNOWN`. |

## 23. Evidence is not a simple 100% score

Categorize offboarding evidence honestly:

| Evidence tier | What it shows | Limitation |
| --- | --- | --- |
| **Request accepted** | Vendor accepted delete/return command. | Does not confirm execution. |
| **Provider state observed** | API/UI returns not found / denied in scope. | Leaves backups, logs, snapshots, subprocessors unproven. |
| **Reconciliation probes** | Tested read paths fail to retrieve record/tenant/fields. | Alternate APIs or offline files may persist. |
| **Vendor deletion certificate** | Attestation citing contracts, categories, dates, scope, exceptions. | Not independent forensic verification across physical disks. |
| **Subprocessor confirmations** | Flow-down duties confirmed within stated scope. | Often high-level assurances with gaps. |
| **Audit report** | Vendor controls audited under stated criteria/period. | Does not verify specific tenant copy purges. |
| **Recipient confirmation** | External partner attests disposition. | Device downloads/backups rarely auditable. |
| **Backup expiry policy** | Authoritative snapshot retention schedule/controls. | Does not prove snapshots vanished immediately. |
| **Internal access denial** | OAuth/API tokens, SSO, network links verified blocked. | Previously stored vendor datasets still need handling. |

### Honest reporting statuses

- `DISCOVERED`: asset/copy cataloged.
- `RETURN_APPROVED`, `RETURN_IN_PROGRESS`, `RETURN_VERIFIED`.
- `ACCESS_REVOKE_REQUESTED`, `ACCESS_REVOKED_VERIFIED`.
- `DELETE_APPROVED`, `DELETE_REQUESTED`, `DELETE_APPLIED`, `DELETE_VERIFIED_IN_SCOPE`.
- `RETAIN_AUTHORIZED` or `HOLD_ACTIVE`.
- `PARTIAL`, `UNKNOWN_OR_UNOBSERVABLE`, `CONTRACTUAL_ATTESTED`.
- `CLOSED_WITH_RESIDUALS` or `CLOSED_VERIFIED_FOR_DECLARED_SCOPE`.

**Never collapse `CONTRACTUAL_ATTESTED` into `INDEPENDENTLY_VERIFIED`.** Every closure must name **what was tested, by whom, in which environment, and what stayed out of bounds**.

## 24. Risk-based offboarding when providers lack selective return/delete features

Vendors often restrict bulk exports to whole tenants, lock immutable backups against row deletes, or omit APIs to purge derived AI stores.

### Safer mitigations

1. Stage exports inside **authorized controlled environments** to apply field allowlists cleanly under temporary raw-staging approvals.
2. Avoid shipping raw extracts through CI pipelines, Slack, or side SaaS editors.
3. Import **strictly approved records/fields** into successors rather than `"import all and prune later."`
4. Where storage blocks selective purges, enforce **serving blocks, lifecycle expiry, restore ledgers, and contracts** without faking instant erasure.
5. For independent recipients, follow **contractual disposition** plus tracked residual risk.
6. Apply **key revocation/crypto-erasure** strictly where key granularity and threat models hold.
7. Log time-boxed **exceptions with owners, scopes, compensating controls, and expiries**.
8. Escalate chronic vendor failures through **procurement/legal/security** rather than silently relaxing controls.
9. Never skip auditing `"because no API exists"` — record **`UNOBSERVABLE`** explicitly.
10. Cut **new ingestion** early and run negative credential tests to stop ongoing exposure.

## 25. Offboarding manifest: versioned, scoped decision record

Illustrative **policy/design YAML** — not ready-to-run vendor configuration.

```yaml
third_party_data_offboarding_manifest:
  manifest_ref: helpdesk_exit_demo_v3
  manifest_version: 3
  state: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  relationship:
    vendor_ref: former_helpdesk_vendor
    internal_business_owner_ref: team_customer_support
    internal_data_steward_ref: team_data_governance
    contract_ref: vendor_contract_demo
    dpa_ref: data_processing_agreement_demo
    legal_review_ref: exit_legal_review_demo
    subprocessor_register_ref: vendor_subprocessors_demo
    exit_trigger_ref: replacement_vendor_cutover

  scope:
    tenant_refs: [tenant_opaque_demo_a]
    datasets:
      - dataset_ref: support_open_cases
        schema_version_ref: support_cases_v5
        source_classification_ref: support_restricted_v2
        approved_field_projection_ref: case_return_fields_v5
        purpose_ref: ACTIVE_CASE_CONTINUITY
        action: RETURN_THEN_DELETE_SOURCE
      - dataset_ref: obsolete_contact_cache
        schema_version_ref: contact_cache_v3
        source_classification_ref: restricted_contact_v3
        purpose_ref: NO_ACTIVE_PURPOSE
        action: DELETE_WITH_RESTRICTION_LEDGER
      - dataset_ref: retained_invoice_archive
        schema_version_ref: invoice_archive_v2
        source_classification_ref: financial_confidential_v2
        purpose_ref: APPROVED_RECORD_RETENTION
        action: RETAIN_ONLY_WHERE_AUTHORIZED

  export:
    approved_destination_ref: successor_helpdesk_private_import
    approved_region_policy_ref: successor_regions_v2
    recipient_policy_ref: case_migration_team_v3
    export_approval_ref: support_export_demo
    exact_content_version_required: true
    full_workspace_dump_default: DENY
    prohibited_fields:
      - session_token
      - private_internal_debug_note
      - unrelated_customer_contact
    verify_deletion_ledger_before_import: true

  stop_new_processing:
    revoke_oauth_grants: true
    revoke_vendor_api_keys: true
    disable_webhooks_and_retries: true
    disable_scim_and_sso_assignments: true
    review_cdc_etl_connectors: true
    validate_no_new_ingestion: true

  disposition:
    require_authorized_retention_decision: true
    require_hold_checks: true
    include:
      - primary_records
      - attachments_and_previews
      - logs_and_support_escalations
      - retry_and_dlq
      - search_indexes_and_ai_derived
      - subprocessor_copies
      - backup_and_dr
      - external_share_links
    unavailable_target: UNKNOWN_WITH_OWNER
    vendor_certification_ref: deletion_certificate_request_demo
    audit_without_raw_customer_values: true

  closure:
    require_return_schema_and_integrity_verification: true
    require_effective_access_revocation_tests: true
    require_per_copy_disposition_records: true
    require_residual_owner_and_next_review: true
    avoid_global_erasure_claims: true
```

**Manifests represent authorized decisions** — callers must never alter `approved_destination_ref` or pass `action=DELETE` via HTTP requests to self-grant permissions. Enforce trusted stores, version/digest bindings, approver checks, and resource-scoped adapters.

## 26. Policy-as-code per exit action

Manifests state *what must happen*; **policies** govern *who may act, under which conditions, and backed by what evidence*.

```yaml
third_party_exit_policy:
  policy_ref: third_party_offboard_v4
  owner_ref: vendor_risk_and_data_governance
  state: APPROVED

  trust:
    vendor_metadata_is_sole_authority: false
    client_supplied_tenant_is_authority: false
    approved_manifest_required: true
    source_labels_and_contracts_required: true
    stale_schema_or_decision: REVALIDATE
    unknown_copy: RECORD_RISK_AND_ESCALATE

  actions:
    DISCOVER:
      require:
        - approved_vendor_tenant_scope
        - authorized_metadata_read
      prohibit:
        - unrestricted_raw_export
    RETURN_EXPORT:
      default: DENY
      require:
        - approved_field_record_projection
        - destination_recipient_and_region
        - schema_and_data_version_match
        - trusted_deletion_restriction_watermark
      obligations:
        - encrypted_transfer_as_required
        - final_artifact_validation
        - metadata_only_export_audit
    REVOKE_CONNECTOR:
      default: REQUIRE_CUTOVER_STATE
      require:
        - trusted_oauth_or_api_grant_ref
        - no_unresolved_mandatory_return_dependency
      obligations:
        - verify_effective_denial
        - disable_webhooks_retries_cdc
    DELETE_VENDOR_COPY:
      default: DENY
      require:
        - approved_per_copy_retention_disposition
        - no_active_hold_on_exact_scope
        - correct_vendor_tenant_and_version
        - recovery_and_contract_dependency_review
      obligations:
        - idempotent_scoped_delete
        - provider_state_readback_when_supported
        - residual_and_subprocessor_reconciliation
    RETAIN_SCOPED:
      default: DENY
      require:
        - approved_retention_or_hold_basis
        - restricted_access_and_purpose
        - owner_and_review_trigger
    CLOSE:
      require:
        - return_and_import_evidence_when_applicable
        - access_revocation_effective_tests
        - known_copy_disposition_summary
        - explicit_unknown_and_external_residuals
        - owner_signoff

  fail_safe:
    missing_vendored_data_catalog: STOP_NEW_INGESTION_AND_REVIEW
    vendor_delete_api_timeout: PARTIAL_WITH_RETRY_AND_READBACK
    expired_or_conflicted_hold: RECHECK_AUTHORITY
    backup_immutable: RESTRICT_RESTORE_AND_TRACK_EXPIRY
    external_recipient_copy: CONTRACTUAL_FOLLOWUP_NOT_FALSE_VERIFIED
    cannot_enforce_destination_permissions: DENY_RAW_TRANSFER
    secret_found_in_old_logs: CREDENTIAL_INCIDENT_WORKFLOW
```

**Writing YAML does not block data flows by itself.** Wire enforcement across APIs/exporters, IAM/OAuth, vendor connectors, storage registries, lifecycle orchestrators, and runtime permission probes.

## 27. PostgreSQL: metadata registry for vendors, copies, holds, and dispositions

Track internal exit state without dumping raw customer records into governance tables. This educational SQL model omits full RBAC/RLS, tx isolation, FK hardening, owner succession, tamper-proof audits, and migrations needed in production.

```sql
CREATE TABLE third_party_exit_cases (
    exit_ref UUID PRIMARY KEY,
    vendor_ref TEXT NOT NULL,
    contract_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    approved_manifest_ref TEXT NOT NULL,
    manifest_version BIGINT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('DISCOVERY','FREEZE','RETURNING',
        'CUTOVER','DISPOSITION','VERIFYING',
        'CLOSED_WITH_RESIDUALS','CLOSED_VERIFIED_SCOPE')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE third_party_data_assets (
    asset_ref UUID PRIMARY KEY,
    exit_ref UUID NOT NULL REFERENCES third_party_exit_cases(exit_ref),
    source_asset_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL
);

CREATE TABLE third_party_asset_copies (
    copy_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES third_party_data_assets(asset_ref),
    target_provider_ref TEXT NOT NULL,
    target_tenant_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_version_ref TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    region_policy_ref TEXT NOT NULL,
    observed_state TEXT NOT NULL,
    observed_at TIMESTAMPTZ,
    UNIQUE (
      target_provider_ref, target_tenant_ref,
      target_resource_ref, immutable_version_ref
    )
);

CREATE TABLE third_party_holds (
    hold_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES third_party_data_assets(asset_ref),
    approving_authority_ref TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('ACTIVE','RELEASED','REVIEW_REQUIRED')
    ),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE third_party_dispositions (
    disposition_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES third_party_asset_copies(copy_ref),
    operation_ref TEXT NOT NULL UNIQUE,
    action_code TEXT NOT NULL CHECK (
      action_code IN ('RETURN','DELETE','RETAIN','RESTRICT')
    ),
    approved_decision_ref TEXT NOT NULL,
    approved_copy_version_ref TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('APPROVED','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN',
        'BLOCKED_BY_HOLD','CONTRACTUAL_ATTESTED')
    ),
    evidence_ref TEXT,
    requested_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ
);

CREATE INDEX tp_assets_by_exit
  ON third_party_data_assets(exit_ref, classification_ref);
CREATE INDEX tp_copies_by_asset
  ON third_party_asset_copies(asset_ref, target_kind);
CREATE INDEX tp_disposition_by_state
  ON third_party_dispositions(state, requested_at);
```

### What else a real data model needs

- **Many-to-many categories**, processing roles, and subprocessor lineage edges.
- Field/record-level scopes and approved source-to-target projections.
- Versioned retention triggers and **subject deletion/restriction ledgers**.
- Separation of duties across reviewers, operators, vendor contacts, and auditors.
- Connector/grant inventories, live revocation tests, and external download tracking.
- Evidence provenance (API replies, contract attestations, audits) plus signatures/expiries.
- Workflow idempotency, concurrency control, and optimistic locking/ETags.
- Multi-tenant RLS isolation barring vendors from mutating approved decisions.
- Dedicated immutable/quarantined audits omitting secrets and raw payloads.
- Legal holds spanning **off-registry assets/copies** alongside local records.

### Querying copies missing final dispositions

```sql
SELECT
    e.exit_ref,
    a.asset_ref,
    c.copy_ref,
    c.target_provider_ref,
    c.target_kind,
    c.observed_state
FROM third_party_exit_cases AS e
JOIN third_party_data_assets AS a
  ON a.exit_ref = e.exit_ref
JOIN third_party_asset_copies AS c
  ON c.asset_ref = a.asset_ref
WHERE e.exit_ref = :approved_exit_ref
  AND NOT EXISTS (
    SELECT 1
    FROM third_party_dispositions AS d
    WHERE d.copy_ref = c.copy_ref
      AND d.approved_copy_version_ref = c.immutable_version_ref
      AND d.state IN (
        'VERIFIED_IN_SCOPE','CONTRACTUAL_ATTESTED',
        'BLOCKED_BY_HOLD'
      )
  )
ORDER BY c.target_provider_ref, c.copy_ref;
```

**Limitation:** This returns **inventoried copies** lacking terminal dispositions — never proving zero uninventoried copies exist externally. Keep `CONTRACTUAL_ATTESTED` and `BLOCKED_BY_HOLD` clearly separated on dashboards rather than counting them toward verified erasure rates.

## 28. Java/Spring Boot pseudocode: orchestrating a copy per approved decision

Non-compiling Java-style pseudocode separating **authorization, return, grant revocation, deletion, and verification** rather than handing one admin button permanent super-powers.

```java
ExitCopyOutcome processVendorCopy(
        VerifiedExitOperator operator,
        ExitOperation command) {

    // Opaque ID only; do not accept arbitrary vendor URL or bucket path.
    TrustedExitManifest manifest = manifestStore.loadApproved(
        command.manifestRef(), command.expectedManifestVersion()
    );
    TrustedAssetCopy copy = inventory.loadExactCopy(
        command.copyRef(), command.expectedCopyVersion()
    );

    if (manifest == null || copy == null
            || !manifest.includes(copy)
            || !exitIam.canOperate(operator, manifest, copy)) {
        return ExitCopyOutcome.denied("INVALID_EXIT_SCOPE");
    }

    VersionedDispositionDecision decision =
        dispositionRegistry.loadCurrent(
            manifest.reference(),
            copy.reference(),
            command.approvedDecisionRef()
        );

    if (decision == null || !decision.isApprovedFor(copy)
            || !decision.matchesManifestVersion(manifest)
            || !retentionAndHoldVerifier.permits(decision, copy)
            || !recoveryDependencies.satisfied(decision, copy)) {
        return ExitCopyOutcome.blocked("NO_CURRENT_DISPOSITION_AUTHORITY");
    }

    // No raw data bytes in orchestration evidence.
    ExitOperationRecord intent = stateStore.recordIdempotentIntent(
        command.operationRef(),
        manifest.reference(),
        copy.immutableTargetRef(),
        copy.immutableVersionRef(),
        decision.versionRef()
    );

    if (decision.action() == ExitAction.RETURN) {
        ReturnPlan plan = returnPlanner.approvedFieldProjection(
            copy, decision.approvedRecipientRef(),
            decision.approvedSchemaVersionRef()
        );
        if (plan == null || !plan.canEnforceAllObligations()) {
            return ExitCopyOutcome.blocked("UNSAFE_RETURN_PLAN");
        }

        // Return uses a restricted streaming/staging pathway;
        // verify target schema and current deletion restrictions.
        ReturnReceipt receipt = vendorAdapter.exportAndTransfer(
            copy, plan, intent.operationRef()
        );
        return verifyReturnWithoutRawLogging(receipt, plan, intent);
    }

    if (decision.action() == ExitAction.DELETE) {
        ScopedDeletePlan plan = vendorAdapter.prepareExactDelete(
            copy.providerRef(), copy.tenantRef(),
            copy.immutableTargetRef(), copy.immutableVersionRef(),
            decision.approvedScopeRef()
        );
        if (plan == null || !plan.isExactNonSharedTarget()) {
            return ExitCopyOutcome.blocked("DANGEROUS_DELETE_SCOPE");
        }

        VendorOperationResult res =
            vendorAdapter.requestDelete(plan, intent.operationRef());

        // HTTP 200/202 may be only "accepted"; never claim global erase.
        if (res == null || !res.hasAuthoritativeAppliedEvidence()) {
            stateStore.markPartial(intent.reference(),
                                   "DELETE_NOT_YET_VERIFIABLE");
            return ExitCopyOutcome.partial(intent.reference());
        }

        VerifiedTargetState observed =
            vendorAdapter.readExactTargetState(plan);

        if (observed == null || !observed.provesScopedDisposition()) {
            stateStore.markPartial(intent.reference(),
                                   "TARGET_OR_COPY_STILL_UNVERIFIED");
            return ExitCopyOutcome.partial(intent.reference());
        }

        stateStore.markVerifiedInScope(
            intent.reference(), observed.evidenceRef());
        return ExitCopyOutcome.verifiedInScope(intent.reference());
    }

    return ExitCopyOutcome.needsSeparateWorkflow(
        "RETENTION_OR_RESTRICTION_ACTION"
    );
}
```

### Runtime guarantees required beyond pseudocode

1. **Vendor API semantics:** `204 No Content` never proves backups purged.
2. **Freshness checks:** Re-check target IDs, tenants, manifest versions, and copy versions right at execution to prevent TOCTOU swaps.
3. **Late holds:** Legal/breach holds arriving post-preflight must block execution immediately.
4. **Async deletions:** Retry via idempotency keys and status polling rather than spamming fresh deletes.
5. **Partial failures:** If export succeeds while import or revocation fails, track per-action retries and owners independently.
6. **Successor readiness:** Verify target schemas, versions, tenant ACLs, and deletion watermarks before serving.
7. **Shared vendor resources:** Never delete whole multi-tenant accounts/buckets containing valid sibling customers.
8. **External recipients:** Whenever vendors cannot purge offline partner downloads, never return `VERIFIED`.
9. **Scoped secrets:** Issue time-boxed exit tokens without logging raw headers or sample records.
10. **Separation of duties:** Operators never self-approve manifests and self-certify completion.
11. **Throttling/outages:** Surface rate limits and outages as `PARTIAL/UNKNOWN` instead of silent success.
12. **Honest closure:** Aggregate per-copy states, revocation probe results, and open follow-ups rather than closing on a single return receipt.

## 29. API/JSON contract for vendor deletion requests and evidence

Send strictly **scoped references**, keeping full data payloads out of logs and tickets:

```json
{
  "operation_ref": "exit_delete_demo_037",
  "exit_manifest_ref": "helpdesk_exit_demo_v3",
  "manifest_version": 3,
  "target": {
    "vendor_tenant_ref": "tenant_opaque_demo_a",
    "dataset_ref": "obsolete_contact_cache",
    "copy_ref": "copy_opaque_demo_19",
    "copy_version_ref": "v7"
  },
  "action": "DELETE_APPROVED_SCOPE",
  "approved_disposition_ref": "decision_demo_31",
  "retention_hold_check_ref": "hold_check_demo_08",
  "response_evidence_ref": "evidence_store_ref",
  "raw_personal_values_in_request": false
}
```

### Handling response scenarios

| Simulated response | Stored interpretation |
| --- | --- |
| `202 Accepted / job_ref` | `DELETE_REQUESTED`; poll job and verify target afterward. |
| `204 No Content` | Interpret per documented vendor API semantics; never claim global erasure. |
| `409 Hold Active` | `BLOCKED_BY_HOLD`; verify hold authority and expiry. |
| `403 Forbidden` | Insufficient scopes; mark `PARTIAL` + escalate rather than assuming deleted. |
| `404 Not Found` | May indicate caller tenant/scope mismatch; check IDs/inventory rather than assuming all copies clean. |
| `429 / timeout` | Backoff retry with idempotency, readback status, keep `PARTIAL` until resolved. |
| Vendor certificate | Log `CONTRACTUAL_ATTESTED` with exact scope, date, and exceptions rather than independent verification. |
| Backups age out later | Log expiry schedule and restore guards instead of claiming instant purge. |

**This JSON contract is not any live vendor's real API.** Always map status codes and job endpoints against vendor documentation, and never invoke client-supplied delete URLs.

## 30. Transaction boundaries: return, revoke, and delete lack a single atomic commit

Multi-system exits fail across boundaries with zero distributed 2PC:

- Vendor export succeeds while successor import fails.
- Successor import finishes without the deletion ledger, serving deleted contacts.
- Vendor revokes OAuth while webhook retries keep pushing events.
- Deletion job queues while subprocessor confirmations stay absent.
- Network drops mid-request leaving execution unknown.
- Account closure locks out final exports needed for legal records.
- Key rotation breaks another consumer or leaves tokens valid via another path.
- AI index clears while reports already replicated into another CRM.
- Legitimate vendor archive persists yet live production APIs retain read routes to it.
- Stale snapshot D0 restores post-restriction D1 and syncs onward to successor.

### Separating lifecycle states cleanly

```text
RETURN_REQUESTED
RETURN_EXPORTED
RETURN_TRANSMITTED
RETURN_VALIDATED_AT_DESTINATION

REVOKE_REQUESTED
REVOKE_APPLIED
REVOKE_DENIAL_VERIFIED

DELETE_REQUESTED
DELETE_APPLIED
DELETE_VERIFIED_IN_SCOPE
CONTRACTUAL_ATTESTED
UNKNOWN_EXTERNAL_COPY

CLOSED_VERIFIED_FOR_DECLARED_SCOPE
CLOSED_WITH_RESIDUALS_AND_OWNERS
```

Never pack everything into a `vendor_closed` Boolean. Use **idempotent saga/reconciliation workflows** with assigned owners and bounded retries, guarding rollbacks against re-creating erased records or permissions.

## 31. Halting ingestion and proving new data stopped flowing

Closing a vendor account frequently leaves **scheduled exports, webhooks, retries, or ETL jobs** hammering the old endpoint.

### New-flow shutdown checklist

- [ ] API/webhook producers halted or repointed with audit logs.
- [ ] Kafka/queue/DLQ retries and manual redrives stopped emitting raw events to the vendor.
- [ ] ETL/CDC connectors, snapshots, and backfills disabled for exact tenants/datasets.
- [ ] Scheduled CSV exports, report bots, SaaS syncs, and QA uploaders disabled.
- [ ] Email/SMS pipelines barred from leaking personal contacts to the old vendor.
- [ ] SCIM/group syncs stopped recreating users and roles on IdP reconciliation.
- [ ] Old OAuth refresh grants, API tokens, and mTLS certs invalidated.
- [ ] Share links and bucket ACLs locked down with public access cleared.
- [ ] Stale configs, legacy CI jobs, and rollback images stripped of old connectors.
- [ ] Canary/volume monitoring live with **zero PII in logs** over meaningful detection windows.

**Never claim `"zero data flow"` merely because traffic stayed silent briefly** — quarterly jobs or delayed retries still fire. Audit **configs, IAM, schedulers, queues, and live denial probes**.

## 32. Deletion ledgers, replays, backfills, and vendor swaps

Offboarding must block records erased post-snapshot from resurrecting inside the successor:

```text
D0: Export from vendor includes customer contact for record R at version 10.
D1: Authorized deletion decision for contact R has version 11.
D2: Successor import receives D0 export.
Unsafe: insert old contact because export was from trusted vendor.
Safe: apply current deletion/restriction ledger and version guards first.
```

### Version-aware migration principles

1. Bind **record/source versions** to export snapshots and incremental changes.
2. Treat the **deletion/restriction ledger** as authoritative so old backups never overwrite current decisions.
3. Consumers/importers enforce **highest valid business version** and scope rather than raw wall-clock arrival time.
4. Schema updates re-trigger field classification and retention reviews cleanly.
5. Block backfills/replays capable of **re-inserting erased contacts** post-cutover.
6. Sweep downstream caches, indexes, warehouses, and **temporary staging files**.
7. Separate invoice retention from contact erasure at the **field level**, sparing obligated financial records.
8. Lacking source versions, enforce **cutover checkpoints, quarantined diffs**, and authoritative reconciliation.

**A `"delete"` event never wipes all recipients automatically.** Gather per-target ACKs and evidence at receivers, updating contractual statuses and residual owners externally.

## 33. Emergency supplier incidents and urgent offboarding: containment vs routine cleanup

When vendors suffer breaches or compromises, prioritize **halting ongoing exposure** without destroying forensic chains or critical continuity:

1. Invoke incident governance; scope data categories, producers/recipients, and accounts/tenants.
2. Revoke/tighten **active vendor grants**, session tokens, keys, and privileged support access under authority.
3. Halt fresh ingress/egress, exports, webhooks, CDC, and BI feeds as warranted.
4. Identify exposed **live credentials**; revoke/rotate and sweep shared-key dependents.
5. Sever external shares, quarantine suspicious returned files, and halt blind imports.
6. Preserve **grounded forensic evidence** with chain-of-custody and tight ACLs without leaking raw payloads in chat.
7. Activate continuity/read-only fallbacks and prioritize critical returns per policy.
8. Handle **subprocessor/contract notices** and statutory/authority reporting via legal leads.
9. Execute per-copy disposition, restore gates, and residual tracking.
10. Document post-incident root causes to eliminate future connector/field oversharing.

**`"Immediate purge all"` can backfire** by wiping obligated records, breaking forensic chains, or killing DR — never run blindly without authority. Equally, never keep overbroad vendor access open `"to gather evidence"` when safer containment exists.

## 34. Accountability and RACI during vendor exit

| Role | Accountable outcomes |
| --- | --- |
| **Business sponsor / vendor owner** | Exit scope, cutover approval, service continuity, final sign-off. |
| **Data owner / steward** | Data categories, purposes, retention/holds, field return matrices. |
| **Security / IAM** | Token/grant/SSO revocation, denial probes, breach containment. |
| **Privacy / legal** | Contracts/DPAs, role analysis, subject rights, holds, transfer/breach notices. |
| **Procurement / vendor management** | Exit duties, subprocessor attestations, vendor escalation. |
| **Engineering / integration owner** | Disabling APIs/webhooks/CDC/backfills, data contracts, format safety. |
| **Destination / successor owner** | Imports, field mappings, tenant ACLs, retention, deletion ledgers, restore checks. |
| **Lifecycle / backup owner** | Per-copy disposal, backup windows, restore gates. |
| **Audit / assurance** | Evidence standards, verification scope, residual reporting. |
| **External vendor / subprocessor** | Contractual returns, erasures, retention compliance, scoped disclosures. |

### Separation of duties

- Separate **decision approvers** from **execution operators** on destructive return/delete actions.
- Vendors never mutate **internal approved manifests** unilaterally.
- Independent verifiers match risk levels rather than rubber-stamping operator `SUCCESS` flags.
- Holds demand clear **authority, scope, and review triggers**.
- Enforce **owner succession** instead of tying approvals to personal employee emails.
- Offboarding never wipes **evidence of access violations** under active preservation duties.

## 35. Closure conditions: bounded success and residual tracking

### Verifiable scoped closure

Cases qualify for **`CLOSED_VERIFIED_FOR_DECLARED_SCOPE`** only when:

- Accessible datasets and copies are inventoried with gaps recorded.
- Returned data is **validated at the destination** (schema, records, tenants, ACLs, quality).
- New ingestion/connector paths are stopped and **verified via denial tests**.
- Per-copy dispositions are authorized with holds/releases handled properly.
- Direct vendor APIs allowing status checks have been reconciled.
- Vendor/subprocessor attestations, backup windows, and external recipients reflect accurate evidence types.
- Derived/search/AI artifacts, logs, and QA copies hold clean dispositions/statuses.
- Deleted/restricted items cannot resurrect via **tested replay or restore** paths.
- Audit records exclude raw PII/secrets and enforce integrity, owners, and retention.
- Any lingering `UNKNOWN`/`PARTIAL` items name **exact scope and owners** — substantial gaps keep status **`CLOSED_WITH_RESIDUALS`** or open per policy.

### Never close with vague excuses

- `"Subscription cancelled."`
- `"Vendor says data deleted."`
- `"SaaS dashboard is empty."`
- `"We revoked the API key."`
- `"All exported files were received."`
- `"The link expired."`
- `"No logs show access."`
- `"Backups auto-delete after the provider's normal cycle."`

Each captures **one evidence fragment**, never the whole data lifecycle. Final closure reports enumerate **each copy/target, verification tier, review date, exceptions, and residual risk**.

## 36. Offboarding KPIs and quality gates

| KPI / SLI | Meaning | Misconception to avoid |
| --- | --- | --- |
| **Vendor asset coverage** | Sources/roles/regions/tenants inventoried | Vendor APIs show active workspaces only, hiding subprocessors. |
| **Data category/field coverage** | Complete labels per field/path and purpose | Account-level `Restricted` omits per-field retention. |
| **Subprocessor chain completeness** | Full onward recipients/processing mapped | `"Managed service"` is insufficient detail. |
| **Return field minimization** | Exports match approved manifest fields/records | Full dump + post-import pruning != minimization. |
| **Return validation rate** | Successor verifies schemas, hashes, ACLs, ledger | Valid checksums never verify authorization. |
| **Access revocation coverage** | OAuth, API keys, SSO, SCIM, webhooks, bots probed | Disabling UI users leaves service tokens active. |
| **New-ingestion drift** | Zero lingering scheduled syncs/retries hitting vendor | Brief silence ignores quarterly jobs or DLQs. |
| **Per-copy disposition rate** | Copies assigned return/delete/retain/hold/unknown | `"Delete success"` ignores lingering residuals. |
| **Verified deletion ratio** | Direct targets post-checked in scope | Certificates != independent verification. |
| **Backup/DR compliance** | Retained snapshots carry restore blocks and expiry rules | Active wipes never purge old snapshots. |
| **Derived-data disposition** | Search/OCR/AI/vector/log copies assigned owners | Deleting raw rows leaves indexes/models dirty. |
| **External recipient follow-up** | Downloads/partner files tracked for confirmation | Link revocation leaves offline files intact. |
| **Credential denial tests** | Old tokens/keys explicitly rejected live | Rotating one key misses alternate connectors. |
| **Hold conflicts / backlogs** | Unresolved retention/hold items | Wiping held records to hit KPIs is forbidden. |
| **Risk-weighted residual age** | Age and owners of `UNKNOWN`/`PARTIAL` backlogs | Counting `UNKNOWN` as deleted fakes green metrics. |
| **False closure rate** | Closed exits with live tokens or surviving copies | Vendor surveys never replace negative probes. |
| **Sensitive data in audits** | Audits verified free of copied raw PII/secrets | Offboarding trackers must not spawn PII warehouses. |
| **Restore resurrection passes** | Restored snapshots block erased subjects | Vendor backup tools rarely fetch your ledger automatically. |

**Define honest denominators** separating **known assets, enumerated copies, vendor-attested-only copies, unauditable recipients, and unmapped systems** — never claim `"100% verified"` over partial visibility.

## 37. Negative tests: blocking bad scopes, wrong retention, fake proof, and resurrection

Execute tests using **synthetic data, opaque vendor IDs, test tenants, inert dummy secrets, and authorized vendor sandboxes** — never test erasure with live customer exports or claim legal compliance from tests alone. Integration suites must probe **live access, retention, and copy outcomes**, not just PDP unit logic.

| Case | Simulated scenario | Required outcome |
| --- | --- | --- |
| **Unknown dataset** | Vendor returns uninventoried/unowned records | Review/restrict; never auto-`Public` or auto-delete. |
| **Stale classification** | Approved for v4, v5 adds `customer_note` | Enforce reclassification/version gate pre-export. |
| **Mixed records** | Full export mixes invoices, contacts, support notes | Project fields/records; reject blanket dumps. |
| **Cross-tenant export** | Manifest targets Tenant A; API returns B | Reject/quarantine import; investigate scope. |
| **Forged tenant ref** | Caller submits `tenant=B` in JSON bypassing manifest | Deny; enforce trusted identity/scope registry. |
| **Unapproved recipient** | Operator swaps target to personal cloud bucket | Deny; enforce destination/purpose bindings. |
| **Unknown region** | Transfer job stages in unapproved region | Block/review geo/cross-border scope. |
| **Public temporary export** | Vendor generates public link for raw ZIP | Reject/contain, lock link, track recipient copies. |
| **Expired link misread** | Link TTL expired after recipient downloaded file | Track offline residual separately; never mark deleted. |
| **CSV formula payload** | Synthetic `=...` payload inside CSV cell | Enforce safe parsing/escaping and trust checks. |
| **Hidden PDF/Office layers** | Export hides synthetic marker inside comments/hidden tab | Final byte inspection or flag unsupported gap. |
| **Nested ZIP archive** | Sensitive files nested inside multi-layer ZIPs | Bounded parser inspection; no blind `"clean"` stamp. |
| **Unsupported encryption** | Vendor exports unscannable ciphertext | Govern by provenance/restrictions; no `Public` downgrade. |
| **Small cohort aggregates** | Daily report contains a single user | Run re-identification review before sharing/declassifying. |
| **Hash-linked emails** | Return carries deterministic hashes joinable at source | Never mark anonymous; review categories/purposes. |
| **Import missing deletion ledger** | D0 export holds contact erased at D1 | Enforce restriction ledger pre-serving. |
| **Backfill stale row** | UPSERT v10 arrives post-DELETE v11 | Version guard blocks resurrection. |
| **Vendor replay** | Vendor DLQ replays webhook post-cutover | Disabled/denied route; unexpected-ingestion alert fires. |
| **Scheduled CSV job** | Legacy bot exports weekly CSV post-cancellation | Kill job/credentials; confirm transfer denied. |
| **OAuth refresh token** | UI user disabled while refresh token works | Live revocation probe fails until fixed. |
| **SSO-only revoke** | SSO disabled while local SaaS admin logs in | Audit all access planes; kill local/service logins. |
| **SCIM resurrection** | SCIM sync re-provisions deleted user | Disable provisioning and reconcile roles. |
| **Shared API secret** | Exit script rotates key shared across two vendors | Check dependencies; targeted rotation avoids collateral outage. |
| **Webhook secret leaked** | Legacy signing secret logged in ticket | Trigger credential rotation and restrict copies. |
| **Over-privileged operator** | Exit tool holds org-wide delete power | Scope via manifest IDs; require high-impact approval. |
| **Wrong-tenant delete** | Colliding `workspace_name` across A and B | Lock to exact tenant ID and immutable target ref. |
| **Mutable resource names** | `export_latest` shifts between approval and delete | Bind exact version/ETag; forbid name-only deletes. |
| **Vendor async `202`** | `202 Accepted` returned on async delete | Mark `REQUESTED`; poll/readback before `VERIFIED`. |
| **Delete timeout** | Vendor deleted but response dropped | Idempotent retry + status query; hold `PARTIAL` if unclear. |
| **403 missing permissions** | Operator lacks list/delete rights on archive | Log coverage gap and escalate; never assume empty. |
| **404 wrong account** | API returns not found from bad scope | Validate account/asset mappings; forbid global erase claim. |
| **Overbroad certificate** | Letter omits tenant, schema, or copy details | Downgrade assurance tier and list gaps. |
| **Subprocessor omitted** | OCR provider keeps extracted text | Trigger flow-down disposition + separate evidence. |
| **AI prompt logs persist** | Ticket wiped while AI traces linger | Check trace, summary, vector, and model obligations. |
| **Stale vector index** | k-NN search returns hits from deleted notes | Purge/rebuild index and retest queries. |
| **Support escalation copy** | Staff uploaded screenshots to vendor tracker | Disposition tickets, attachments, and processors. |
| **CDN cached attachment** | Source link killed while edge cache serves file | Verify CDN TTL/purge behavior within capability. |
| **Regional mirror** | Primary A cleared while Replica B keeps backups | Reconcile per-region copies and restore policies. |
| **Immutable backups** | Vendor disallows per-record purge | Track expiry schedules/restore gates without faking wipe. |
| **Stale snapshot restore** | D0 restored into successor post-D1 delete | Apply current restriction ledger before serving. |
| **Hold activated mid-run** | Hold starts between prepare and execute | Live hold/version fence blocks wipe. |
| **Overbroad hold** | Vendor freezes whole tenant over one held invoice | Scope down, minimize, and segregate cleanly. |
| **Retention conflict** | Billing records stay valid while contacts expire | Per-category rules; reject all-or-nothing wipes. |
| **Cert vs live API conflict** | Cert claims purged while API returns record | Keep finding open and escalate discrepancy. |
| **Registry outage** | Delete tool trusts client `delete=true` fallback | Fail safe; block unauthorized destruction. |
| **Untrusted downgrade** | Vendor labels data `PUBLIC` vs source `Restricted` | Enforce trusted registry and owner review. |
| **External downloader** | Partner keeps offline CSV post-vendor delete | Contractual recipient outreach and residual risk state. |
| **M&A ownership change** | Tenant transfers while legacy approval reused | Re-review actors, purposes, contracts, targets. |
| **Support breach hold** | Incident ticket holds raw PII under preservation | Isolate inside evidence vault; block careless purge. |
| **Incomplete return filter** | Bad filter drops active open cases from export | Run business completeness reconciliation beyond hashes. |
| **Duplicate import** | Import retry creates duplicate case rows | Enforce idempotent mappings and deduplication. |
| **Mixed-tenant dataset** | Aggregates merge Tenants A and B ambiguously | Enforce tenant/recipient reviews; block auto-sharing. |
| **App error log leak** | Import job logs raw emails/phones | Enforce metadata-only logs + synthetic leak probes. |
| **Audit raw sample** | Deletion ticket attaches customer row as proof | Purge raw copy; store opaque refs only. |
| **Orphaned bot account** | Old bot holds active report-export grant | Sweep active identities and negative-test revocation. |
| **Legacy CI vendor calls** | Dormant pipeline calls vendor endpoint | Clean secrets/jobs and test outbound egress denies. |
| **Config failover regression** | Failover restores stale webhook/OAuth configs | Gate IaC, grants, and policies against current ledger. |
| **Misleading 100% dashboard** | Internal checks pass while backups stay `UNKNOWN` | Close strictly with residuals, not global `VERIFIED`. |
| **Metadata leaks** | Ticket/incident titles embed customer emails | Enforce opaque refs in manifests and audits. |
| **Log leaks during return** | Export tool prints raw SQL bind parameters | Audit transfer logs and scrub sinks. |
| **Bulk wildcard pressure** | Slow source DB tempts `SELECT *` export | Enforce query budgets and scoped staged exports. |
| **Emergency breach exit** | Immediate revocation interrupts unfinished return | Contain first, preserve continuity, track residual gaps. |

### Core invariants to preserve

```text
A. Vendor contract closure is not proof of data deletion.
B. Return/export copies are governed assets with their own lifecycles.
C. Unknown data and unobservable subprocessors are never assumed clean.
D. Producer/connector access revocation is distinct from deleting stored data.
E. Per-field/record retention can differ within the same vendor workspace.
F. Active holds and recovery obligations precede scoped destructive actions.
G. Exact tenant/asset/copy/version binding precedes any data delete.
H. Provider acceptance or certificate is not independent proof of global erasure.
I. Subprocessors, AI-derived data, logs and backups are part of copy lineage.
J. Current restrictions survive data return, replay, failover and restore.
K. Expiring a signed link cannot revoke offline recipient copies.
L. An approved exit manifest does not authorize arbitrary new destinations.
M. Audit must not create new uncontrolled raw PII or credential copies.
N. Business continuity and deletion evidence have separate success states.
O. Closure describes verified scope plus residuals with owners.
```

## 38. Case study: migrating off a helpdesk SaaS integrated with OCR, AI, and a warehouse

**Simulated context:** A multi-tenant e-commerce firm uses helpdesk SaaS `SupportCloudDemo` for tickets, attachments, inbound email, and calls. The vendor syncs ticket fields to a BI warehouse, calls an OCR subprocessor on PDFs, and runs AI summarization on conversations. Seeking better governance and cost control, the company moves to `HelpdeskNextDemo`. Post-cutover, the legacy SaaS must stop receiving live customer data, open cases must migrate via approved return contracts, and expired records must follow retention/hold decisions cleanly.

### Data categories

| Asset | Illustrative classification / purpose | Copy pathways |
| --- | --- | --- |
| `OPEN_SUPPORT_CASE` | `Confidential`/`Restricted` by content; continuity support. | SaaS DB, export API, successor. |
| `SHIPPING_CONTACT` | `Restricted Personal Contact`; authorized fulfillment/support. | Custom fields, emails, OCR notes. |
| `INVOICE_ATTACHMENT` | Financial record; dedicated retention. | SaaS attachments, OCR vendor, object backups. |
| `SUPPORT_FREE_TEXT` | `Restricted` candidate; may carry secrets/PII. | SaaS tickets, AI summarizer, search index. |
| `AI_SUMMARY` | Derived from support text; still potentially sensitive. | AI logs, vector index, ticket summaries. |
| `TICKET_AUDIT` | Security/operational evidence; distinct purpose/retention. | SaaS audit logs, SIEM connector. |
| `WAREHOUSE_RAW_TICKET` | Analytics; currently over-broad raw copy. | ETL connector, warehouse staging. |
| `PUBLIC_REPORT_AGGREGATE` | Approved reporting if non-reidentifiable. | Warehouse/report artifacts. |
| `CUSTOMER_DELETION_LEDGER` | Authoritative restriction states. | Internal trusted lifecycle registry. |
| `OFFBOARDING_EXPORT` | Newly created transfer dataset requiring source-grade protection. | Encrypted staging bucket, import service. |

### Twenty pre-cutover issues uncovered

1. Support confirms only **open tickets** plus specifically obligated history require migration.
2. Default vendor export API dumps whole tenants, including `customer_note`, raw emails, phones, and hidden custom fields.
3. Metadata scans label `note` as generic text without classifying free-form contents.
4. OCR subprocessor extracted contacts and invoice numbers from PDFs, though UI lists only raw attachments.
5. AI summarizer stored summaries and vector embeddings; `"no training"` was misread as `"zero retained logs."`
6. Data warehouse keeps pulling raw ticket bodies even though dashboards only need aggregates.
7. CRM webhooks and DLQs retain pre-cutover raw ticket events.
8. Connector OAuth runs on a dedicated service principal untouched by SSO user deletions.
9. DPA covers returns/deletes yet the vendor lacks a per-tenant backup purge API.
10. Invoice PDFs carry mandatory financial retention distinct from customer phone numbers inside the same tickets.
11. An active security breach hold preserves specific support/audit logs.
12. Expected open cases total 500, yet the export holds 520 due to a filter pulling another tenant.
13. One contact was deleted at D1; snapshot D0 still restores that contact into D2's import.
14. Email relay and CDN caches retain delivery logs and attachments on separate schedules.
15. Staging export scripts log raw HTTP responses inside CI logs, spawning persistent artifacts.
16. Vendor reports `"workspace deleted"` while external staff had downloaded a ZIP earlier.
17. Successor import roles expose all fields across all Support staff.
18. A legacy monthly report bot keeps emailing raw CSVs post-primary shutoff.
19. Legacy DR drill restores stale pre-cutover OAuth/webhook configs.
20. Team attempts closing exit as `100% completed` upon receiving a generic deletion certificate while subprocessors and backups remain `UNKNOWN`.

### Target architecture

```mermaid
flowchart TD
    MAP["Catalog, classification and copy lineage"] --> DEC["Approved per-field return/delete/hold decisions"]
    LEG["Current deletion/restriction ledger"] --> DEC
    CONTRACT["DPA/vendor/subprocessor obligations"] --> DEC
    VEND[("Helpdesk vendor data")] --> EX["Scoped return export / checkpoint"]
    DEC --> EX
    EX --> SEC["Encrypted staging + final artifact validation"]
    SEC --> IMP["Successor import with tenant/field ACL"]
    LEG --> IMP
    IMP --> VAL["Business counts / integrity / authorization verification"]
    DEC --> REV["OAuth/SSO/webhook/ETL access revocation"]
    DEC --> DISP["Primary, backups, logs, AI/OCR, CDN, external copy disposition"]
    REV --> ACT["Effective denial tests and no new-ingestion checks"]
    DISP --> PROOF["Vendor attestations + observed provider evidence"]
    VAL --> CLOSE["Honest closure with residual owners"]
    ACT --> CLOSE
    PROOF --> CLOSE
```

### Learner tasks

1. Classify **processing roles** for the helpdesk vendor, OCR/AI providers, email relay, CRM, and successor per flow.
2. Build **per-category data maps** and lineage covering AI/vectors, OCR, SIEM, and backups.
3. Design a **return contract** covering open cases, valid invoices, and minimum fields while blocking full-tenant dumps.
4. Explain why `support_note` cannot be deemed safe purely by field name or naive regex checks.
5. Design divergent dispositions for phones, invoice PDFs, and held security logs.
6. Design **final artifact validation** catching nested fields and cross-tenant rows across ZIP/PDF/Office/JSON.
7. Verify **exact 500 expected case refs** instead of accepting 520 contaminated rows silently.
8. Check D1 deletion ledgers before importing D0 and write anti-resurrection tests.
9. Segregate **successor permissions** across Support, Finance, and reporting without global migration super-roles.
10. Revoke OAuth, SSO, SCIM, API keys, webhooks, ETLs, and report bots paired with **negative access tests**.
11. Detail disposal/retention checks for **AI/OCR/CDN subprocessors** without confusing `"no training"` with `"no logs."`
12. Model backup retention and restore guards lacking per-tenant purge APIs.
13. Handle the **external offline ZIP download** outside vendor erasure reach.
14. Sanitize transfer job logs and dispose of tainted CI artifacts cleanly.
15. Write **negative tests** for schema drift, active OAuth tokens, webhook replays, cross-tenant exports, and generic certificates.
16. Author a policy/manifest specifying **owners, decision versions, copy refs, contracts, retention, and holds**.
17. Handle the generic deletion certificate cleanly: grade evidence level and demand exact scope/exceptions.
18. Define distinct **success/failure/partial** criteria across return, revocation, deletion, subprocessors, backups, and residuals.
19. Propose KPIs measuring coverage, minimization, disposition, revocation, and anti-resurrection.
20. Write a closure report transparently surfacing unverified **backups, AI traces, and offline downloads**.

### Reference remediation guide

| Finding | Remediation | Verification |
| --- | --- | --- |
| Overbroad full-tenant export | Enforce field/record allowlists, tenant filters, versioned manifests. | Final byte, schema, and tenant probes deny cross-tenant data. |
| Raw phones inside notes | Bound purposes, redact/project where unneeded, separate lifecycle. | Zero raw phones in general reports or unauthorized successor views. |
| Obligated invoices | Separate approved docs/records under proper retention/holds. | Integrity intact, tight ACLs, zero blind wipes. |
| Security breach holds | Vault forensic evidence cleanly under scoped hold authority. | Hold approvals, ACLs, audits intact without unbounded raw retention. |
| Surviving OAuth token | Revoke grants, rotate scoped keys, probe API denial. | Old connector blocked from reads/exports post-cutover. |
| Live webhooks/ETLs | Disable subscriptions, retries, backfills, and report bots. | Zero fresh ingestion verified alongside config/grant audits. |
| OCR extracted text | Issue vendor flow-down checks per subprocessor. | Contractual attestation or `PARTIAL`/`UNKNOWN` with owners. |
| AI summaries/vectors | Inventory derived data; verify index deletion and model reuse. | Negative search/vector tests plus explicit evidence limits. |
| Raw warehouse copies | Scrub or aggregate raw staging under approved retention. | Target disposition confirmed plus zero new raw ETL. |
| D1 deletion vs D0 export | Enforce live restriction ledger pre-import and pre-restore. | Synthetic erased-contact anti-resurrection probe passes. |
| Overbroad successor roles | Enforce ABAC row/field ACLs; decouple migration privileges. | Negative/positive read probes pass per persona and tenant. |
| Unpurgeable backups | Apply retention windows and restore gates without faking instant wipe. | Vendor statements plus isolated restore checks. |
| Downloaded offline ZIP | Execute contractual recipient outreach, revoke links, audit. | Residual state kept honest rather than faked verified. |
| Generic certificate | Demand dataset/tenant/category/backup/subprocessor scope and exceptions. | Graded strictly as attestation rather than global proof. |

**Expected result:** Offboarding maintains **seamless customer support** over minimized continuity returns while cutting obsolete shares and enforcing grounded copy handling — never trading minimization for migration speed or sacrificing legal holds for `"100% erased"` vanity metrics.

## 39. Practice exercises and self-check questions

### Exercise A — Minimal export

A legacy CRM holds 80 columns while the successor needs 15 fields for open accounts. Build a return manifest specifying record scope, 15 fields, categories, versions, recipient, encryption, deletion ledger binding, and final artifact validation. Explain why `SELECT *` followed by post-import cleanup fails governance.

### Exercise B — Evaluating vendor certificate authority

A vendor mails a PDF declaring `"All customer data deleted"` omitting subprocessors, tenants, logs, and backups. Design the evidence review, follow-up questions, and honest reporting state without claiming unproven physical erasure.

### Exercise C — Vendor AI summarization

A helpdesk vendor ran support notes through an AI service. Post-ticket deletion, semantic search still returns matches. Inventory all assets/copies and design access, deletion, trace, and model-use checks, explicitly tagging unobservable segments.

### Exercise D — Divergent retention duties

A delivery phone expired while a linked invoice PDF holds mandatory financial retention and an audit log sits under legal hold. Design granular per-field/record dispositions and restricted access without wiping the entire tenant.

### Exercise E — Lingering post-offboarding access

Admins deleted the SaaS user, yet one integration keeps a refresh token, one scheduled webhook runs, one local admin survives, and a cross-account bucket policy persists. Sequence the revocation plan alongside negative probes and cutover order.

### Exercise F — Snapshots vs deletion ledgers

Export snapshot D0 holds Contact v10; D1 deletes it validly at v11; D2 imports D0. Write version/watermark guards, define quarantine rules, and design tests verifying stale D2 backup restores cannot resurrect the contact.

### Exercise G — Multi-region subprocessors

Vendor keeps primaries in A, backups in B, OCR in C, and CDN in D. Map categories/locations/purposes, obtainable evidence tiers, geo-policy reviews, and residual owners for unobservable regions.

### Exercise H — Emergency breach exit

A vendor suffers a breach mid-migration before exports finish. Order containment, revocation, continuity, legal holds, copy reviews, and exceptions — explaining why credentials cannot stay open long-term merely for migration ease.

### Exercise I — CI/log leaks during migration

A migration runner prints raw HTTP responses into persistent CI build logs. Fix the logging contract, inspect output bytes, enforce artifact cleanup/retention, and lock down log viewers.

### Exercise J — Honest case closure

Source APIs verified and credentials revoked, yet offline ZIP downloads and future backup expiries remain open. Draft a **closure statement** specifying verified scope, pending recipients, backup/restore locks, owners, dates, and next reviews.

### Quick check questions

1. How does data offboarding differ from canceling a commercial subscription?
2. Why is `"workspace deleted"` insufficient to prove all data is erased?
3. What separates returning/exporting data from deleting data?
4. Which decisions hinge on controller, processor, and subprocessor roles?
5. Should a vendor holding mixed categories follow one blanket retention schedule?
6. Why does revoking OAuth leave previously ingested vendor data untouched?
7. Which derived copies inside support SaaS tools are easiest to miss?
8. Are AI vector embeddings automatically anonymous?
9. Does `"no training"` mean `"zero retention"`?
10. When must return manifests replace full-tenant dumps with field allowlists?
11. Which versions and recipients must data return manifests bind explicitly?
12. Why does export success fail to prove import or business completeness?
13. During standard cutovers, do credentials revoke before or after data returns?
14. When do active security breaches reverse that cutover sequence?
15. Why are vendor certificates attestations rather than universal independent proof?
16. How must systems respond to `202 Accepted` on delete calls?
17. Does HTTP `404` prove zero copies persist anywhere?
18. What scopes, expiries, and authorities govern legal holds?
19. Why is destroying a shared encryption key dangerous for selective tenant wipes?
20. Which residual access paths survive deleting an SSO user?
21. How can webhook retries/DLQs inject fresh data after cutover?
22. Does a SaaS primary region describe complete data residency?
23. Does link expiration erase spreadsheets downloaded to partner laptops?
24. Which restore gates do immutable vendor backups require?
25. Why must deletion ledgers stay newer than historical export snapshots?
26. Does returned continuity data require fresh classification and retention at the successor?
27. Vendor claims `"100% deleted"` while subprocessor status stays `UNKNOWN`: what state should you report?
28. Why should offboarding audits never attach full customer rows as proof?
29. How do you reconcile an obligated invoice alongside an expired phone number?
30. Which service accounts and automated integrations must offboarding sweeps cover?
31. What controls replace missing per-record vendor delete APIs?
32. During a live vendor breach mid-export, which priority wins first?
33. Name the distinct lifecycle states separating `DELETE_REQUESTED` from `VERIFIED`.
34. Can a vendor offboarding close legitimately while carrying tracked residual risks?
35. List at least five negative tests proving exit policies actually enforce boundaries.

**Thinking tip:** For every asset, verify **source/version -> category/fields -> owner/purpose/tenant -> vendor/subprocessor/recipient -> contracts/holds/retention -> return/delete/restrict -> effective access/evidence -> residual copies**.

## 40. Common third-party offboarding anti-patterns

**"Canceling the subscription deleted the data."** Commercial billing and data lifecycles operate independently.

**"Sending a deletion email proves erasure."** Sending a request is step one — collect scoped responses, status tracking, and verification.

**"A vendor certificate proves every backup byte vanished."** Certificates certify stated vendor scopes/methods rather than serving as forensic proof across uninspected media.

**"Deleting the primary workspace cleans everything."** Logs, backups, support tickets, vectors, connectors, and exports survive independently.

**"Every vendor record shares one retention clock."** Contacts, invoices, breach logs, and billing records follow distinct triggers and duties.

**"Play it safe by deleting all invoices and forensic logs too."** Violates statutory retention and ruins incident investigations.

**"Play it safe by keeping everything since backups persist anyway."** Breaches purpose limits and keeps unnecessary raw plaintext accessible.

**"Encrypted data can sit around safely as Public."** Ciphertext inherits source classifications and demands key/metadata governance.

**"Email hashing or tokenization anonymizes data automatically."** Mappings, joins, and dictionary attacks preserve re-identification risk.

**"AI embeddings are never personal data."** Always test linkability, inference, and reconstruction risks.

**"No-training guarantees zero logs, caches, or retention."** Audit each operational store and contractual tier separately.

**"One vendor contract deletes offline copies held by external partners."** Independent recipients operate under separate custody and obligations.

**"The shared link expired, so the partner lost the file."** Previously downloaded local copies endure indefinitely.

**"Source export succeeded, so successor migration finished cleanly."** Still validate target integrity, tenant/field ACLs, and deletion watermarks.

**"Full-tenant dumps avoid missing records — we'll prune after import."** Violates minimization upfront and duplicates excess raw PII.

**"Broad migration roles reading whole tenants are normal."** Enforce need-to-know and temporary boundaries even during cutovers.

**"Revoking OAuth stops webhooks and scheduled ETLs automatically."** Independently verify service identities, retries, and background schedulers.

**"Disabling SSO locks everyone out."** Local SaaS logins, API keys, refresh tokens, and delegated integrations bypass SSO.

**"One day of zero traffic proves the connector is dead."** Quarterly exports and dormant DLQs wake up later.

**"Vendor says backups expire automatically, meaning they're gone today."** Policy schedules differ from present physical disposal.

**"Restoring snapshots preserves snapshot-era permissions for fidelity."** Enforce current deletion ledgers and ACLs pre-serving.

**"Emitting a delete event erases all downstream stores."** Consumers lag or drop messages; reconcile outcomes explicitly.

**"API 404 confirms zero copies across all regions."** Could indicate bad account scopes, missing privileges, or surviving regional replicas.

**"Uninventoried data needs no management."** Signals dangerous discovery gaps rather than absence of data.

**"Downgrade returned data to Internal since it's moving in-house."** Sensitivity follows data content, not destination custody.

**"Store raw PII inside tracking tables for easier lookups."** Builds dangerous new PII honeypots.

**"One vendor owner can approve, execute, and verify exits alone."** Enforce SoD and independent assurance commensurate with risk.

**"Keep all exit audit evidence forever."** Governance records also enforce bounded purposes, retention, and sanitized schemas.

**"Stamp 100% closed for clean KPIs despite unknown backups/subprocessors."** Expose residuals and owners truthfully instead.

**"Migrating systems automatically severed legacy vendor access."** Unrevoked OAuth apps, cross-account IAM, buckets, and webhooks stay open.

## 41. Offboarding data implementation checklist

- [ ] Defined explicit exit triggers and exact scope: vendor, tenant, dataset, integration, region, subprocessor, or purpose.
- [ ] Verified controller/processor/subprocessor relationships, DPAs, and contractual exit/return/erasure obligations.
- [ ] Assigned clear owners across business, data governance, IAM, privacy/legal, successor, procurement, lifecycle, and audit.
- [ ] Inventoried primary DBs, records/fields, files, previews/OCR, search/indexes, AI derivatives, logs, exports, backups, and external recipients.
- [ ] Verified categories, sensitivity labels, purposes, retention rules, and holds — never defaulting `UNKNOWN` to `Public`.
- [ ] Built source-to-copy lineage covering CDC/webhooks, ETLs, warehouses, support escalations, SaaS subprocessors, and CI/QA copies.
- [ ] Documented purposes, regions, roles, evidence, and retention/expiry per vendor/subprocessor within scope.
- [ ] Bounded returns/exports strictly by record, field, timeframe, tenant, and approved recipients rather than dumping whole tenants.
- [ ] Bound return manifests cleanly to schema versions, content digests, decisions, targets, regions, and deletion watermarks.
- [ ] Encrypted exports over authorized channels with owned, retention-bound, auto-cleaned staging areas.
- [ ] Validated final export bytes across schemas, PDF/Office/CSV/JSON hidden layers, and cross-tenant checks.
- [ ] Excluded raw exported payloads and secrets from logs, tickets, CI outputs, and audit trails.
- [ ] Verified successor imports for idempotency/deduplication, integrity hashes, and business completeness.
- [ ] Validated successor row, tenant, field, and purpose ACLs using live authorization probes.
- [ ] Applied current deletion/restriction ledgers before serving, replaying, backfilling, or restoring snapshots.
- [ ] Designed cutovers featuring clean checkpoints, dependency mapping, and emergency containment branches.
- [ ] Halted new ingestion, scheduled syncs, CDC, webhook retries, DLQ redrives, and report bots to the outgoing vendor.
- [ ] Revoked and negative-tested OAuth grants, refresh tokens, API keys, service principals, SSO, SCIM, and local logins.
- [ ] Audited and closed cross-account cloud IAM, bucket grants, network routes, KMS decrypt grants, and remote support sessions.
- [ ] Rotated/revoked shared secrets cleanly with dependency awareness to avoid breaking unrelated workflows.
- [ ] Assigned explicit per-copy dispositions: `RETURN`, `DELETE`, `RESTRICT`, `RETAIN/HOLD`, and `UNKNOWN`.
- [ ] Anchored retention decisions cleanly to record types, purposes, triggers, obligations, and holds.
- [ ] Preserved grounded invoices/forensics while purging expired co-located contacts instead of breaking either obligation.
- [ ] Verified vendor backup/DR schedules, expiry rules, region/key scopes, and restore suppression gates.
- [ ] Evaluated AI prompts, outputs, summaries, vector indexes, training/eval corpora, and model obligations.
- [ ] Propagated flow-down disposition checks across OCR, previews, CDNs, email/SMS, and security subprocessors.
- [ ] Tracked offline/downloaded recipient copies contractually without faking technical erasure claims.
- [ ] Distinguished `REQUESTED`, `APPLIED`, `VERIFIED`, and `CONTRACTUAL_ATTESTED` across delete/retention replies.
- [ ] Required trusted manifests, exact tenant/copy/version bindings, and live hold checks before any destructive delete.
- [ ] Handled API timeouts, eventual consistency, race conditions, idempotent retries, and partial failures safely.
- [ ] Blocked turning `404`, `202`, or empty API listings into automatic global deletion `SUCCESS`.
- [ ] Applied serving blocks, expiry plans, and tracked residual risks wherever vendors lack field-level deletes.
- [ ] Isolated legal/security holds by authority, scope, review trigger, and expiry.
- [ ] Rejected untrusted vendor metadata or client headers attempting to downgrade data classifications.
- [ ] Secured minimal metadata audits with dedicated retention, integrity checks, and strict ACLs.
- [ ] Executed negative tests probing forged tenants, wrong recipients, schema drift, subprocessor gaps, active tokens, stale replays, and wrong targets.
- [ ] Blocked reporting `100%` closure whenever unobservable vendor backups or external downloads stay unresolved.
- [ ] Assigned owners, deadlines, evidence tiers, and follow-ups to every `PARTIAL`/`UNKNOWN` residual.
- [ ] Captured closure reports explicitly detailing verified scope, confirmed returns, verified revocations, per-copy dispositions, and residuals.
- [ ] Remembered local write/readback passes neither replace STEP 6 scholarly QA nor live production security audits.

## 42. Summary

**Offboarding data** governs **all data copies and processing privileges spawned across a third-party relationship** — far beyond canceling subscriptions or deleting SaaS logins. Sound governance anchors every dataset, field, and copy to **origin and classification, purpose, controller/processor/subprocessor role, recipient, contractual/retention/hold basis, storage/processing location, and verifiable proof tier**.

An effective exit plan **halts fresh out-of-purpose ingestion**, **returns strictly minimal continuity datasets** to authorized successors, **revokes IAM, OAuth, SSO, webhook, and ETL privileges**, **deletes or retains copies strictly per grounded decisions**, addresses logs, backups, AI derivatives, subprocessors, and offline downloads, and reconciles deletion ledgers continuously so replays and restores never resurrect erased records.

**The true completion bar is not `"the vendor claimed 100% deleted"`** — it is proving **the right data returned safely to the right authorized recipient, all legacy sharing paths are verified severed, every copy carries an honest disposition and evidence tier, and every unobservable residual holds an accountable owner, risk rating, and concrete follow-up plan**.
