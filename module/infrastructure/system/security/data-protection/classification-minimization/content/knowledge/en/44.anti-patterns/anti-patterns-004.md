# No Data Owner: The Anti-Pattern That Leaves Data Classification and Minimization Without Accountability

**No data owner** (*ownerless data*, *orphaned data asset*) is a **data governance anti-pattern** that occurs when an organization collects, creates, processes, stores, shares, or copies data without **a clearly authorized accountable party responsible for business and lifecycle decisions over that data**. A system may still have developers, DBAs, cloud accounts, table creators, or people "currently using it"; those individuals are not automatically a **data owner** with authority to approve purpose, classification, sharing scope, retention period, and end-of-need disposition.

This lesson belongs to the **Anti-pattern** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module: designing data classification and minimization policies from inventorying and sensitivity labeling to defining processing purpose and sharing scope; practicing masking, collection restriction, retention, data deletion, and protecting logs, copies, and test data across the full lifecycle. Lacking a data owner leaves **these decision points empty or decided by someone without authority**, even when encryption, access controls, and backups are running.

> **Core thesis:** You cannot claim data is minimized or retained/shared with proper justification merely because "there is a table, a label, and encryption." You must know **who has authority to determine purpose, minimum necessity, recipients, retention periods, holds, and exceptions**, who handles technical execution, who verifies compliance, and **what happens when the owner is absent or no longer valid**. Ownerless data is a **governance state requiring remediation**, not an excuse to default to `PUBLIC`, permit all exports, or delete all copies blindly.

**Learning objectives:** Learners identify ownerless data, fake owners, overly broad owners, and expired owners; distinguish data owners, business owners, data stewards, custodians, system owners, privacy/legal, and security; build inventories/lineage and ownership matrices; design owner assignment, approval, handover, escalation, and RACI workflows; construct fail-safe decisions when ownership is unclear; govern purpose, field-level classification, access/masking, retention/holds, deletion/restore, and copies; apply policy-as-code, PostgreSQL registries, Java/Spring Boot pseudocode, JSON evidence, and Mermaid; and operate KPIs, negative tests, runbooks, and case studies.

**Scope and limitations:** Label types (`PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`), organizations, IDs, schemas, and workflows in this lesson are **illustrative only**. The role "data owner" here refers to **organizational governance accountability**, not automatically synonymous with **controller/processor** under any specific data protection law. Do not invent universal retention periods, legal bases, holds, or incident notifications everywhere; verify applicable laws, contracts, policies, and authorities. Code samples are reference designs, not production security implementations, and fall outside Step 6 substantive Content QA.

## 1. The Nature of the "No Data Owner" Anti-Pattern

Data becomes **ownerless** when **there is no accountable point of contact with authority matching the required scope**:

- A `customer_profile` table was created years ago and the service owner left.
- A warehouse holds a `raw_orders_archive` dataset from an old ETL job; nobody knows which business purpose still needs it.
- Object storage contains `orders_backup_legacy.zip`; the bucket owner is a shared technical account with no data or retention owner.
- A Kafka topic carries raw contacts published by multiple services; every consumer claims "the producer is responsible."
- An analytics vendor keeps an export after the project ended; neither contract owner nor data recipient owner is clear.
- An AI vector index built from support notes was created for an experiment, the team disbanded, and nobody owns the derived data.
- A `retention=forever` rule set by an old script lacks records owner or authority backing.
- An owner listed in a spreadsheet offboarded with no delegate or successor.
- Two teams both put their names down, yet **neither team holds final decision authority** over raw sharing or deletion.
- Business claims the data belongs to Engineering, Engineering says Finance owns it, and Finance only consumes aggregated reports.

**Signature symptom:** When asked "who approves new collection, processing, export, or retention?", the answer is "unknown," "whoever built the old system," "security just approves it," "the bucket owner," or "any team can." That is a risk in **decision authority**, not merely a missing `owner_email` column.

## 2. Why Is This Anti-Pattern Especially Dangerous for Data Minimization?

Minimization requires answering **which data is needed for which purpose**, whether less granular data suffices, who still needs it, and when processing stops. Without an owner:

1. **Nobody proves necessity** for new fields, so product collects data "just in case."
2. **Nobody evaluates purpose changes**, so delivery data gets reused for AI or marketing without review.
3. **Nobody approves data categories/labels**, so systems downgrade labels when unclear.
4. **Nobody takes responsibility for bounding recipients**, so every team exports full entities for integration convenience.
5. **Nobody decides per-record-type retention**, so phone numbers and invoices get retained or purged indiscriminately.
6. **Nobody reviews legal/security holds**, so cleanup can destroy evidence or retain everything forever.
7. **Nobody tracks secondary copies**, so warehouses, logs, backups, CI, and SaaS accumulate data.
8. **Nobody is accountable when stale snapshots replay**, causing previously deleted raw contacts to resurrect.
9. **Nobody approves declassification**, so developers flip `RESTRICTED` → `INTERNAL` to silence alerts.
10. **Nobody accepts findings**, so DLP/monitoring alerts bounce endlessly between queues.
11. **Nobody signs off exceptions**, turning JIT raw access into permanent privileges.
12. **Nobody verifies real-world remediation**, so "done" reflects only a merged PR rather than data-plane behavior.

**Consequences go beyond leak risk.** Ownerless data creates **storage costs, redundant data, contractual and operational debt, audit gaps, and misunderstood recovery capabilities**. "Fixing" it by deleting everything is not proper minimization, as it can destroy data needed for legal obligations or DR.

## 3. Distinguishing "Data Owner" from Frequently Confused Roles

| Role | What question do they answer? | Example responsibilities | Does NOT automatically hold authority to |
| --- | --- | --- | --- |
| **Data owner** | Which purpose does this data serve, who may use it, and who holds governance accountability? | Accountable for category/necessity decisions, sharing/retention within delegated authority; appoints stewards. | Access plaintext of every record, bypass laws, or grant self IAM root. |
| **Business/process owner** | Which business process/value requires the data? | Justifies use cases, outcomes, and processing needs. | Override privacy/legal requirements or declassify arbitrary fields. |
| **Data steward** | How are metadata, quality, glossary, lineage, and reviews managed? | Maintains catalog, checks ownership, proposes categories/purposes. | Self-approve high-risk exceptions beyond delegation. |
| **Data custodian/platform** | How is data stored, backed up, encrypted, and technically enforced? | IAM/DB/network/KMS/retention jobs, operating PEPs. | Decide business purpose simply due to holding admin access. |
| **System/service owner** | How are app/infra uptime and changes managed? | Uptime, deployments, technical contacts, schema migrations. | Stand in as data owner for every source/consumer without mandate. |
| **Security/IAM owner** | How are confidentiality, access, keys, and risk controls enforced? | Threat modeling, least privilege, negative access tests. | Declare business purpose or lawful retention independently. |
| **Privacy/legal/records** | Which processing bases, retention/holds/rights/contract terms apply? | Policy review, legal hold authority, external transfer constraints. | Guarantee production PEPs are deployed alone. |
| **Vendor/contract owner** | Under what contract may a third party receive/use/keep data? | DPA/processor, subprocessor, offboarding, and attestations. | Treat vendor certificates as proof all offline copies were erased. |
| **Data consumer** | Which fields are needed and for what task? | Proposes purpose, field projection, and query scope. | Expand raw exports simply because read rights exist. |
| **Auditor/assurance** | Is there evidence for decisions and controls? | Independent review, test coverage, residual risks. | Access full production backups merely for evidence screenshots. |

**Data ownership means accountability and approval authority within a delegated mandate**, not holding every technical permission. An organization can establish a **domain owner** paired with **delegated field/record stewards**; what matters is **zero ambiguity about who serves as accountable approver for each decision type**.

## 4. Owners Need Not Be Static Individuals, but Accountability Must Be Confirmed

Sound ownership models:

| Model | When appropriate | Prerequisites |
| --- | --- | --- |
| **Single accountable owner per data product** | Dataset aligns cleanly to one domain. | Named role/active assignee, delegate, and escalation path. |
| **Domain ownership + field-level delegate** | `Orders` holds contacts, invoices, and fraud signals. | Each category has clear, conflict-free approval authority/decision rights. |
| **Joint oversight** | Multiple units carry independent statutory duties. | RACI/arbiter per action; separate mandatory approvals. |
| **Stewardship committee** | Cross-domain datasets need coordinated governance. | Quorum/decision logging and clear authority—never "everyone signs." |
| **Temporary accountable custodian** | Orphaned asset awaiting assignment. | Containment/inventory per mandate only; no purpose expansion. |
| **External shared data** | Multiple controllers/processors/recipients. | Clear contractual and internal roles; decision rights never conflated automatically. |

**Do not hardcode one static email onto every table.** Map `asset / field_category / purpose / action` → **accountable unit**, **active incumbent**, **delegation**, **escalation**, and **confirmation cadence**. Ownership transition mechanisms during resignations or reorganizations matter just as much as initial owner assignment.

## 5. "Has an Owner in the Catalog" Does Not Mean a Real Owner

Common **fake owner** patterns:

- **Placeholder owner:** `admin@company`, `team@unknown`, or a bot service account.
- **Deactivated identity:** former owner left, yet mailbox remains in tags.
- **Nominal owner:** an executive signed once at kickoff without receiving alerts or knowing what the system stores.
- **Technical ownership mistaken:** only a cloud resource owner exists, lacking business/legal decision ownership.
- **Circular ownership:** A points to B, B points to C, C points to A; nobody holds final accountability.
- **Contradictory approvals:** Finance approves deletion while Support approves retention for the same record due to vague scope.
- **Self-approval:** developer proposes, approves, and verifies a downgrade to hit a deadline.
- **Unbounded "all data" owner:** one team assigned the whole enterprise without ability to distinguish categories or purposes.
- **Stale ownership:** unreviewed after schema edits, new vendors, regions, or tenant splits.
- **Coverage illusion:** primary tables have owners, while PDFs, DLQs, backups, logs, and SaaS do not.

Checking `owner_ref IS NOT NULL` is therefore insufficient. Verify **active identity, scoped authority, valid delegation, approval evidence, review window, conflict-free decision rights, and copy coverage**.

## 6. Data Owners in Classification and Sensitivity Labeling Decisions

A data label may be generated by a scanner, user, contract, or rule. The **data owner/steward** helps approve **semantics and scope**, while security, privacy, and records participate according to risk and mandate.

| Scenario | Decision needing an owner or authority source | Risk without an owner |
| --- | --- | --- |
| New field `delivery_phone` | Personal Contact category, fulfillment purpose, raw/masked consumers. | Blanket `INTERNAL` tag sends raw phone to BI. |
| Free-text `customer_note` | Scope, candidate classifications, parser coverage. | Stores secrets/PII while labeled generically as `"notes"`. |
| `invoice_ref`, `amount_minor` | Financial Record category, business owner, and retention interplay. | Deletes invoices prematurely or keeps all fields forever. |
| `auth_debug_token` | Credential-handling/secrets owner. | Log/vault copies sit with nobody triaging incidents. |
| Label flip `RESTRICTED` ↔ `INTERNAL` | Reclassification authority, downstream rights tests. | Downgraded merely to reduce alerts without evidence. |
| Vendor-supplied `PUBLIC` | Trusted provenance/contract review. | Client downgrades labels to permit exports. |
| Mixed PDF/Excel document | Bundle floor, embedded fields/OCR/hidden tabs. | Only checks filename/tag, leaking hidden attachments. |
| Derived embedding/AI summary | Source lineage, inference risk, and purpose. | Assumed `"unreadable vector"` therefore `PUBLIC`. |

**Owners do not personally read every sensitive record:** rely on schema/lineage, synthetic tests, bounded reviews, and restricted evidence. Never dump raw PII into the catalog solely to ask opinions.

## 7. Data Owners in Purpose and Necessity Assessments

Every field or copy requires a **purpose-driven decision**, not just a label. Without an owner, producers default to "store everything in case it is useful."

Illustrative method for defining minimum data:

| Purpose | Data to consider | Data typically unnecessary | Question the owner must sign off on |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | Order ref, address/contact for active shipments only. | Full support history, password, generic marketing profile. | Where is raw contact needed, who views it, when does it stop? |
| `MONTHLY_SALES_REPORTING` | Amount, currency, period, record ref when needed. | Raw phone/address/support notes. | Can aggregates replace raw rows? |
| `SUPPORT_CASE_HANDLING` | Case status, assigned order, masked contact hint. | Raw contacts across all tenants. | Who gets temporary raw access and are lower-data options available? |
| `REFUND_PROCESSING` | Payment transaction refs, amount, refund status. | Shipping address outside valid investigation. | What suffices for reconciliation, and which finance retention rules apply? |
| `SECURITY_INVESTIGATION` | Metadata events/actor/asset refs, scoped evidence. | Routine full request bodies. | Is there valid case authority/hold and bounded raw access? |
| `TEST_REGRESSION` | Synthetic fixtures reproducing schema/edge cases. | Production DB dumps and live secrets. | Do synthetic fixtures cover tests, and who approves prod-derived exceptions? |

**Owner assessment outputs** should persist: `purpose_ref`, `field_path`, category, necessity rationale, lower-data alternatives, actor/action/tenant/recipient/time, retention policy ref, approval version, and effective tests. Any request marked `APPROVED` without a valid owner must be treated as **incomplete approval**, never default permit.

## 8. Data Owners in Retention, Legal Holds, and Data Deletion

The anti-pattern often surfaces when someone asks "has this data been deleted yet?" When nobody knows, two wrong reactions appear: **keep forever** or **delete immediately to cut costs**.

- **Retention owner** reconciles record type, purpose/authority, trigger, and source-to-copy mappings.
- **Records/legal owner** confirms holds and statutory/contractual obligations across relevant jurisdictions.
- **Data owner** defines business need and coordinates decisions, without overriding lawful holds.
- **Technical custodian** executes delete/restrict per target/version without inventing legal authority.
- **Independent assurance** proves `REQUESTED`, `APPLIED`, and `VERIFIED_IN_SCOPE` are distinct states.
- **Backup/DR owner** preserves lawful recovery capability while enforcing current restrictions on restore.
- **Vendor/recipient owner** tracks third-party copies, return/deletion/attestations, and observability limits.
- **Data steward** maintains maps/lineage so decisions do not stop at primary storage.

### One Order with Multiple Retention Periods

`invoice_ref` and amount may require retention under record-keeping policy; `delivery_phone` may exhaust its shipping purpose much sooner. Without an owner, `DELETE FROM orders WHERE closed_at < ...` risks wiping invoices, or `retention=forever` retains raw contacts indefinitely. **Decide by field/record type and approved scope.**

**Missing owners do not void legal holds or active deletion ledgers.** If evidence must be preserved while locating an owner, follow **existing authority** with time-bounded reviews—never apply indefinite holds merely because no owner was assigned.

## 9. Data Owners in Access Control, Masking, and Data Export

DBAs, platform admins, or Finance staff do not automatically hold **raw read/export rights** simply because there is no data owner to say no. Permissions must evaluate:

1. **Trusted identity/workload**, never client-supplied `owner=true`.
2. **Approved purpose**, backed by an owner and specific processing activity.
3. **Field/record/tenant scope** and source sensitivity/category.
4. **Authorized recipient and environment**, including third parties and regions.
5. **Action**: `VIEW_MASKED`, `VIEW_RAW`, `EXPORT`, `SHARE`, `DECRYPT`, `RESTORE`, and `DELETE` are distinct.
6. **Time/JIT/exception** constraints approved by valid authority.
7. **Effective PEPs** across DB, API, serializers, brokers, object stores, and IAM.
8. **Scoped evidence**, outcome, and version without logging raw data.
9. **Copy lifecycle** whenever an action creates files, exports, or attachments.
10. **Deny/degraded behavior** when owner/authority is unresolved, plus an owner-lookup path.

**RLS restricts rows, not columns.** Support seeing the right tenant row can still pull raw phone numbers via API/CSV if projection fails. Without an owner defining raw vs. masked per role, "UI masked it" is inadequate.

## 10. Data Owners in Backups, Replicas, Logs, CI, and AI-Derived Copies

A system may assign an owner to the primary table while **nobody owns any secondary copy**:

| Copy | Needed owner/approval | Typical failure |
| --- | --- | --- |
| Primary PostgreSQL | Business/data owner + technical custodian. | New fields added with zero necessity review. |
| Read replica/DR region | Data owner scope + DR/custodian/records authority. | Broad restore keys, stale permissions. |
| Search index/vector store | Source/derived data owner, purpose, and retention. | Deleted documents remain searchable. |
| Redis cache | Service and data owners for fields/TTL/refill. | Full customer profile cached when only status is needed. |
| Kafka topic/DLQ | Producer data owner, consumer purpose owners, platform custodian. | Raw `OrderEntity` broadcast to all consumers. |
| Analytics warehouse | Data product owner, finance/BI purpose owner. | Raw contacts stored merely to compute sales totals. |
| Object export/CSV/PDF | Export decision owner, recipient, and lifecycle owner. | Link expires while offline file remains. |
| Operational logs/SIEM | Observability and security evidence owners. | Full request bodies and customer IDs in metric tags. |
| CI/test artifacts | QA/test data owner + source data owner for prod-derived copies. | `"Synthetic"` fixture actually from prod; HAR/SQL dump public. |
| Backup/snapshot/archive | Recovery data owner, records/retention, KMS operator. | Restores deleted contacts or purges chain over budget. |
| SaaS/helpdesk/OCR/vendor | Business vendor owner, source data owner, processor-contract owner. | Undiscovered hidden subprocessors/backups. |
| AI prompts/embeddings/outputs | Use-case owner and source/derived data governance. | Prompt logs/indexes lack retention or deletion. |

**Do not appoint one enterprise-wide "backup owner" and declare all data owners settled.** Backup operators carry technical duties, whereas each source's purpose, retention, and subject restrictions still require data-specific authority. Likewise, an AI model owner cannot independently reuse source records for training.

## 11. Architecture: Ownership as a Policy Decision Dependency

```mermaid
flowchart TD
    INV["Source inventory / asset metadata"] --> REG[("Trusted ownership and delegation registry")]
    LINE[("Source-to-copy lineage registry")] --> REG
    HR[("Identity / org / active roles")] --> REG
    POL[("Policy, classification and purpose registry")] --> DEC["Policy decision service"]
    REG --> DEC
    RET[("Retention, holds and deletion ledger")] --> DEC
    EX[("Approved exceptions / contract recipient scope")] --> DEC
    DEC --> GATE{"Owner and authority resolved?"}
    GATE -- "Yes, approved scope" --> PEP["Apply field/tenant/purpose/recipient controls"]
    GATE -- "Missing or contradictory" --> RESTRICT["Restrict high-risk operations and queue review"]
    PEP --> API["API / events / DB / exports"]
    PEP --> COPY["Warehouse / cache / backup / SaaS"]
    API --> TEST["Effective negative tests and output checks"]
    COPY --> TEST
    RESTRICT --> TRIAGE["Steward triage, assignment, escalation"]
    TRIAGE --> REG
    TEST --> AUD[("Metadata-only evidence and coverage")]
```

**This diagram does not imply every legitimate read must call the owner directory synchronously.** Production systems commonly rely on **versioned approved decisions and time-bounded caches**, paired with action/risk-appropriate deny behaviors and continuity plans. The critical rule is **never fail open to raw access when owner lookup fails**, while preserving pre-approved legitimate business continuity.

## 12. Detecting Ownerless Data: Inventory-First, Not Just SQL `NULL`

Ownerless discovery should draw from multiple sources:

- Data catalog and metadata registry: `owner_ref IS NULL`, unconfirmed status.
- Identity/HR directory: owner left the company, role disabled, group delegation lapsed.
- Approved purpose registry: field/copy lacks a current purpose-to-data decision.
- Change/approval history: decisions made by unauthorized identities or expired approvals.
- IAM/API/DB ownership: active service accounts with no identifiable business data owner.
- ETL/CDC/broker lineage: targets receiving raw sources without an owner or orphaned upstream sources.
- Object storage/inventory: buckets, versioned objects, exports, and snapshots missing from the catalog.
- Vendor contracts: contract manager differs from data owner; subprocessors lack accountable leads.
- Source retention/hold: missing records owner or current decision version.
- DLP/ML findings: unconfirmed free text or categories; scanners carrying coverage gaps.
- Monitoring: alerts lacking routing owners; bouncing or unassigned tickets.
- Restore/test artifacts: unowned derived copies and lingering runner volumes.
- AI/warehouse: derived outputs missing from ownership tables because only source tables were cataloged.

### Status Classification

| State | Meaning | Handling direction |
| --- | --- | --- |
| `OWNER_VERIFIED` | Active accountable owner with current authority, scope, and review. | Apply corresponding approvals; verify effectiveness. |
| `OWNER_MISSING` | No owner identified yet. | Steward triage; restrict risky new processing. |
| `OWNER_STALE` | Assigned owner changed roles or offboarded. | Transfer/reapproval within scope. |
| `OWNER_AMBIGUOUS` | Multiple candidates or conflicting authorities. | Escalate to domain arbiter; do not guess. |
| `OWNER_SCOPE_INVALID` | Owner matches domain yet lacks authority for the requested action. | Route to properly authorized reviewer/authority. |
| `OWNER_DELEGATION_EXPIRED` | Delegation is no longer valid. | Revoke exception/delegation and reroute. |
| `OWNER_PENDING_ACCEPTANCE` | Nominated but has not accepted accountability. | Triage/limited action; never treat as verified. |
| `SOURCE_UNOBSERVABLE` | Inventory/scanner/connector lacks permission or format support. | Coverage gap with interim owner leading investigation. |

**"Asset not visible" does not mean "asset does not exist."** Coverage dashboards must account for gaps across accounts, regions, formats, and vendors—not merely run `SELECT COUNT(*) FROM catalog WHERE owner IS NULL`.

## 13. Triaging Ownerless Data by Risk, Not Alphabetically

Not every unowned asset warrants identical urgency or action. Prioritize by **sensitivity, active external sharing, raw privileges, retention/holds, copy proliferation, visibility gaps, and business impact**.

| Scenario | Illustrative priority | Safe action |
| --- | --- | --- |
| Public product description, no PII, no external unknowns | Standard review. | Appoint owner; confirm publication state and purpose. |
| Finance report containing unnecessary `delivery_phone` | High priority. | Block export expansion, tighten field projection, investigate copies. |
| Publicly readable object containing raw credentials | Urgent per incident process. | Contain public access in scope, trigger credential response and evidence capture. |
| Asset under legal/incident hold lacking a records owner | High priority. | Preserve per existing authority, assign records escalation; do not delete blindly. |
| Backup/DR copy lacking known source, owner, or KMS clarity | Priority per risk and recovery criticality. | Restrict decrypt/restore, verify DR dependencies and source lineage. |
| Cache/test report created with unknown TTL | Based on content, permissions, and copies. | Quarantine if high risk, verify before cleanup, never wipe shared data blindly. |
| External SaaS copy impossible to enumerate | Coverage gap, potentially high risk. | Engage contract owner, gather vendor evidence, restrict ongoing ingest/export. |
| Data with an unapplied active deletion request | High priority per policy/authority. | Execute via owner-independent lifecycle authority, verify per target. |

**Do not treat longevity as proof that data is safe or unneeded.** Conversely, an old table might satisfy valid record-keeping rules. Risk scoring prioritizes **investigation**, never substituting for authorization or legal/records owner decisions.

### Minimum Triage Question Set

1. Where does the data live—which source, copy, version, tenant, and category?
2. Which business process created and actively consumes it?
3. What are current public, external, or raw permissions; is there active exposure?
4. Who is the service custodian or contract owner able to execute safe containment?
5. Do valid approved purpose/necessity decisions or retention/hold rules already exist?
6. Are there active deletion/restriction orders that must execute despite the missing owner?
7. Which copies exist across caches, warehouses, backups, vendors, CI, and AI?
8. Does the asset support DR, invoicing, incident evidence, or live transactions?
9. Is ownership evidence trustworthy or merely a self-declared tag?
10. Which domain arbiter settles disputes, and when are residuals re-reviewed?

## 14. Owner Assignment and Responsibility Handover Workflow

A sound workflow goes beyond populating `owner_ref`. It establishes **evidence of domain, mandate, explicit acceptance, and handover checkpoints**.

```mermaid
flowchart TD
    D["Discover ownerless or stale asset"] --> TRI["Record scope, classification floor, copies, risk"]
    TRI --> CAN["Identify candidate domain/process owners"]
    CAN --> REV["Review authority and conflicts"]
    REV --> AMB{"One accountable authority for decision scope?"}
    AMB -- "No" --> ESC["Escalate to governance arbiter / restricted operations"]
    ESC --> REV
    AMB -- "Yes" --> CLAIM["Candidate accepts assigned accountability"]
    CLAIM --> RACI["Confirm delegates, approvers, escalation and retention authority"]
    RACI --> REC["Publish versioned ownership assignment"]
    REC --> PEP["Update workflow routing / policy decision gates"]
    PEP --> TST["Verify approvals, deny tests and data lineage coverage"]
    TST --> CLOSE{"Tests and owner acceptance valid?"}
    CLOSE -- "Yes" --> DONE["OWNER_VERIFIED_IN_SCOPE"]
    CLOSE -- "No" --> TRI
```

### Practical Steps

1. **Discovery:** Scan catalogs, cloud/DB/broker/SaaS/backup registries, and approval queues within authorized scope.
2. **Classify the problem:** `MISSING`, `STALE`, `AMBIGUOUS`, `INVALID_SCOPE`, `DELEGATION_EXPIRED`, or `UNOBSERVABLE`.
3. **Freeze risky changes:** New raw collection, exports, sharing, declassification, and long-retention exceptions require review; do not break every approved live operation indiscriminately.
4. **Identify candidates:** Trace business processes/producers, consumers, cost centers, contract/legal owners, and historical decisions.
5. **Verify authority:** Confirm the candidate is active, holds domain mandate, and covers the action type—never self-appoint via email threads.
6. **Resolve overlaps:** If Billing and Logistics contest ownership, the governance arbiter splits **per field and per purpose** rather than picking whoever replied first.
7. **Obtain explicit acceptance:** Candidate confirms scope, obligations, delegates, and review cadence.
8. **Review obligations:** Stewards work with privacy, security, and records to review categories, necessity, recipients, retention/holds, and deletion/copies.
9. **Version and record:** Log assignment changes, effective intervals, predecessors, approvals, and affected targets.
10. **Wire enforcement:** Update approval routing, PEPs, and catalog permissions—never grant raw DB reads merely for becoming owner.
11. **Verify effective behavior:** Test invalid approvers, expired delegates, exports, field/tenant denials, and retention decisions.
12. **Announce and retire interim stewardship:** Close orphan findings strictly within verified scope while keeping owners assigned to unknown/copy gaps.

**Assignment never retroactively legitimizes actions taken while ownership was unresolved.** When ownership changes, point-in-time approval history must remain intact for audit.

## 15. Per-Decision RACI: Avoiding Vague "Owner Does Everything"

Notation: **A** = accountable decision authority, **R** = executes, **C** = consulted, **I** = informed. The table below is illustrative; certain statutory decisions demand **multiple independent approvals** rather than one single A across the entire company.

| Task | Data owner | Steward | Platform/custodian | Privacy/records | Security | Recipient/vendor owner |
| --- | --- | --- | --- | --- | --- | --- |
| Confirm business purpose/necessity | **A** | R | C | C | C | I |
| Propose field-level classification | **A** per mandate | **R** | C | C | C | I |
| Review high-risk declassification | C/A per policy | R | I | **A/C** per authority | **A/C** per authority | I |
| Select technical masking/PEP | **A** on requirements | C | **R** | C | C | I |
| Grant effective IAM/KMS rights | C | I | **R** | C | **A** per IAM policy | I |
| Approve record retention/hold | C | R | R executes | **A** for relevant authority | C | C |
| Confirm export recipient/purpose | **A** for data use | R | R transfers | C | C | **R/C** for contract |
| Delete/restrict per target | C | R tracks | **R** executes | **A** for legal/records decision | C | R at vendor |
| Approve backup restore business scope | C/A on allowed use | C | **R** | C | C | C |
| Incident containment | C | R supplies lineage | R technical | C | **A** per incident process | C |
| Ownership dispute resolution | C | R prepares evidence | I | C | C | C, governance arbiter A |
| Independent verification | I | C | C | C | C | I, assurance reviewer A |

### Rules to Eliminate Ambiguity

- **One accountable owner per decision within a defined scope**, though multiple approvers may be **mandatory** across distinct dimensions.
- When no data owner exists, **privacy/legal does not inherit business necessity ownership** simply because they perform reviews.
- **Security denying** an unauthorized raw export is a valid control—it does not turn Security into the business owner.
- **Custodians execute technical containment per runbook**, yet cannot arbitrarily keep or delete data outside current authorized policy.
- Incident responders must know the **tactical approver**, distinct from the long-term purpose owner.

## 16. Multi-Level Decision Rights: Table, Field, and Derived Product Owners

One dataset can encompass multiple data types. For example, `orders`:

| Scope | Accountable contact | Decisions to assign |
| --- | --- | --- |
| `orders.order_ref` and order state | Commerce process owner. | Identity/linkability, transaction purpose. |
| `orders.delivery_phone` | Logistics data owner or approved delegate. | Fulfillment raw use, Support masked, expiry/restriction. |
| `orders.invoice_ref`/amount | Finance/records owner per mandate. | Financial category, retention basis, invoice view. |
| `orders.support_note` | Support data owner. | Free-text review, assigned case rights, attachments. |
| `orders.risk_signal` | Risk/fraud owner. | Valid necessity, derived features, restricted disclosure. |
| `orders.auth_debug_token` if present | Security/secret owner + process owner. | Prohibited routine logging, access, and credential response. |
| `sales_monthly_aggregate` | Finance analytics data product owner. | No raw contacts, approved cohorts/retention. |
| `order_search_index` | Search product owner + source owners. | Indexed fields, ACL, deletion propagation. |
| `orders_backup_region_b` | DR custodian + source/retention decision owners. | Authorized restore, key/region, current ledger before serving. |

**Do not assign one person to every column just to hit "100% owner coverage."** Instead, combine **data product accountability with delegated category/field/purpose decisions**, backed by an arbiter for conflicts. Where two owners are both valid, define **per-action responsibility rules**—never `"first approval wins"`.

## 17. Invariants That Must Never Break While Handling Orphaned Data

```text
A. An asset's technical admin is not automatically its data owner.
B. An owner is verified by authority, active identity, scope and acceptance.
C. An ownerless asset is not automatically PUBLIC or free to export.
D. Missing owner cannot authorize new collection, sharing or downgrade.
E. Existing lawful processing may need approved continuity controls.
F. Current deletion/hold/retention authority is independent of owner absence.
G. No delete/retention extension solely because owner cannot be found.
H. Field, record, tenant, purpose, recipient and copy scopes remain distinct.
I. All copied or derived data require lifecycle accountability.
J. Source owner changes cannot resurrect deleted data or stale IAM grants.
K. Owner acceptance is not the same as effective PEP deployment.
L. Security and records approvals cannot be replaced by self-attestation.
M. Audit evidence records decisions without logging raw customer values.
N. Unknown coverage is tracked, not silently marked as owner-verified.
O. Incident closure states exact scope, unresolved copies and owners.
```

### Deciding When an Owner Is Missing

A pragmatic design separates:

- **New high-risk actions:** raw export, public share, new sensitive collection, declassification, retention extension, or production-derived copies → **deny/review** until authority resolves.
- **Already approved routine operations:** active fulfillment and payments operating under current policies/grants → continue under controls **if** existing approvals remain valid, without expanding scope.
- **Deletion/holds:** route to existing records/privacy/legal authority; never stall indefinitely just because a business owner left.
- **Incidents:** execute urgent containment per incident runbook/SoD, log scope, and review—never wait to crown a "new owner" before blocking a public leak.
- **Disaster recovery:** preserve safe recovery, apply current restrictions under continuity authority; do not restore old raw permissions.
- **Unknown sources/labels:** restrict processing, triage, and notify risk; do not force every production call to crash absent an approved continuity design.

## 18. Governance Policy-as-Code: Ownership as a Decision Prerequisite

Illustrative **policy YAML**—no runtime engine parses or enforces it automatically:

```yaml
data_ownership_governance:
  policy_ref: data_ownership_controls_v6
  policy_version: 6
  status: APPROVED
  policy_owner_ref: enterprise_data_governance
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  trusted_sources:
    ownership_registry_ref: authoritative_ownership_assignments
    active_identity_registry_ref: enterprise_identity_directory
    asset_classification_ref: data_catalog_verified_labels
    approved_purpose_registry_ref: processing_purposes
    retention_and_hold_registry_ref: records_authority
    deletion_ledger_ref: current_data_restrictions
    recipient_contract_registry_ref: vendor_contracts_and_recipients

  owner_verification:
    require_active_accountable_identity: true
    require_explicit_acceptance: true
    require_approved_scope_and_decision_rights: true
    require_valid_effective_window: true
    reject_self_asserted_client_owner: true
    prevent_conflicting_accountable_assignments: true
    allow_versioned_authorized_delegation: true
    owner_missing: REVIEW_REQUIRED
    owner_stale: REVIEW_REQUIRED
    owner_ambiguous: ESCALATE_TO_GOVERNANCE_ARBITER

  high_risk_actions_without_verified_owner:
    collect_new_sensitive_fields: DENY_OR_REVIEW
    export_raw_records: DENY
    share_to_new_external_recipient: DENY
    declassify_or_remove_masking: DENY
    produce_new_prod_derived_test_copy: DENY
    extend_retention_without_authority: DENY
    delete_or_override_hold_without_records_authority: DENY
    change_backup_key_or_purge_chain: DENY

  continuity:
    existing_approved_business_processing: REVALIDATE_EXISTING_AUTHORITY
    incident_exposure_containment: USE_APPROVED_INCIDENT_RUNBOOK
    subject_restrictions: APPLY_CURRENT_AUTHORITY
    backup_restore: CURRENT_POLICY_AND_LEDGER_BEFORE_SERVING
    policy_registry_unavailable: ACTION_SPECIFIC_FAIL_SAFE

  obligations:
    record_all_ownerless_assets_and_derived_copies: true
    route_findings_to_steward_and_domain_arbiter: true
    review_retention_and_legal_hold_per_record_type: true
    validate_actual_pep_behavior_before_owner_verified_closure: true
    never_log_raw_customer_values_in_catalog_findings: true
    unknown_unobservable_targets: KEEP_OWNER_AND_COVERAGE_GAP

  exceptions:
    independent_approver: true
    requires_actor_action_asset_purpose_recipient_scope: true
    requires_expiration_and_post_use_review: true
    no_retroactive_permission: true
```

**`DENY_OR_REVIEW` must have explicit semantics at the enforcement point.** Do not copy illustrative enums directly into Spring Security/IAM configs without implementation, tests, and approval. Clean YAML still has **zero effect** if API, DB, CI, or cloud grants bypass the registry or run stale versions.

## 19. PostgreSQL Schema: Historical Catalog and Ownership Registry

A registry should be **metadata-only**, separating assignments, decision rights, delegates, transfers, and related copies. Example SQL uses synthetic tables **containing no customer data**:

```sql
CREATE TABLE governed_assets (
    asset_ref TEXT PRIMARY KEY,
    asset_kind TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','REVIEW_REQUIRED','UNKNOWN')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE accountable_owner_identities (
    owner_identity_ref TEXT PRIMARY KEY,
    org_unit_ref TEXT NOT NULL,
    identity_state TEXT NOT NULL CHECK (
      identity_state IN ('ACTIVE','INACTIVE','OFFBOARDED','UNKNOWN')
    ),
    authority_policy_ref TEXT NOT NULL,
    last_verified_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE asset_owner_assignments (
    assignment_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    owner_identity_ref TEXT NOT NULL
      REFERENCES accountable_owner_identities(owner_identity_ref),
    decision_scope_ref TEXT NOT NULL,
    accountable_role_ref TEXT NOT NULL,
    assignment_state TEXT NOT NULL CHECK (
      assignment_state IN ('NOMINATED','ACCEPTED','SUSPENDED',
        'SUPERSEDED','REVOKED')
    ),
    accepted_at TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    mapping_version BIGINT NOT NULL,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE ownership_delegations (
    delegation_ref UUID PRIMARY KEY,
    assignment_ref UUID NOT NULL
      REFERENCES asset_owner_assignments(assignment_ref),
    delegate_identity_ref TEXT NOT NULL
      REFERENCES accountable_owner_identities(owner_identity_ref),
    action_scope_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    delegation_state TEXT NOT NULL CHECK (
      delegation_state IN ('APPROVED','REVOKED','EXPIRED')
    ),
    CHECK (valid_until > valid_from)
);

CREATE TABLE data_asset_copies (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    source_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    owner_assignment_ref UUID
      REFERENCES asset_owner_assignments(assignment_ref),
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_review_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','RESTRICTED','DUE',
        'DELETE_REQUESTED','DELETE_APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE TABLE ownership_findings (
    finding_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    finding_code TEXT NOT NULL,
    risk_band TEXT NOT NULL,
    triage_owner_ref TEXT NOT NULL,
    finding_state TEXT NOT NULL CHECK (
      finding_state IN ('OPEN','ASSIGNMENT_PENDING',
        'OWNER_ACCEPTED','EFFECTIVE_VERIFICATION_PENDING',
        'VERIFIED_IN_SCOPE','PARTIAL')
    ),
    evidence_ref TEXT,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_review_at TIMESTAMPTZ
);

CREATE INDEX asset_owner_validity
  ON asset_owner_assignments(asset_ref, decision_scope_ref,
      assignment_state, effective_from, effective_until);

CREATE INDEX copy_owner_followup
  ON data_asset_copies(disposition_state, owner_assignment_ref);

CREATE INDEX finding_review_queue
  ON ownership_findings(finding_state, next_review_at);
```

### Open Items Not Solved by the Illustrative Schema

- **"One A per decision scope at a given point in time"** requires temporal exclusion/conflict checks; plain indexes do not block overlapping accepted intervals.
- `owner_identity_ref` is linkable personal/workforce metadata; the registry needs ACLs, retention, and auditing.
- `authority_policy_ref` must resolve via a **trusted organizational mandate**; a string value alone does not prove authority.
- `ACCEPTED` requires a currently active identity and valid effective interval, not merely a status column.
- `data_asset_copies.owner_assignment_ref` may differ from the source owner (vendor/copy steward); that does not permit unilaterally deleting or changing source retention.
- `hold_review_ref` is not a live authoritative hold; services must query live hold state before destructive operations.
- Multi-tenant or field-level ownership requires adding **scope, field, category, and tenant** keys plus versioned approvals rather than letting `asset_ref` cover everything.
- Audit revisions, identity offboarding, and transfers require immutable events, outboxes, and independent verification.
- Unenumerated copies have no row in the table yet, making a **separate coverage inventory** essential.

## 20. SQL Queries Detecting Missing, Stale, and Conflicting Owners

### 20.1. Assets Lacking an Active `ACCEPTED` Assignment

```sql
SELECT
    a.asset_ref,
    a.asset_kind,
    a.data_category_ref,
    a.classification_ref,
    a.inventory_state
FROM governed_assets AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM asset_owner_assignments AS oa
    JOIN accountable_owner_identities AS i
      ON i.owner_identity_ref = oa.owner_identity_ref
    WHERE oa.asset_ref = a.asset_ref
      AND oa.decision_scope_ref = :required_decision_scope
      AND oa.assignment_state = 'ACCEPTED'
      AND oa.accepted_at IS NOT NULL
      AND oa.effective_from <= :at_time
      AND (oa.effective_until IS NULL
           OR oa.effective_until > :at_time)
      AND i.identity_state = 'ACTIVE'
)
ORDER BY a.asset_ref;
```

**Limitation:** Returns **assets lacking a valid owner under the selected registry criteria and scope**—it neither proves an existing owner holds adequate authority nor rules out uncataloged data. `:required_decision_scope` and `:at_time` must come from a trusted caller.

### 20.2. Accepted Assignments Whose Identity Is No Longer Active

```sql
SELECT
    oa.assignment_ref,
    oa.asset_ref,
    oa.decision_scope_ref,
    oa.owner_identity_ref,
    i.identity_state,
    oa.mapping_version
FROM asset_owner_assignments AS oa
JOIN accountable_owner_identities AS i
  ON i.owner_identity_ref = oa.owner_identity_ref
WHERE oa.assignment_state = 'ACCEPTED'
  AND i.identity_state <> 'ACTIVE'
ORDER BY oa.asset_ref, oa.decision_scope_ref;
```

**Note:** The identity registry can lag behind HR/SSO; reconcile against authoritative directories before revoking or reassigning, and keep sensitive personnel details out of open tickets.

### 20.3. Multiple Active Accountable Owners for the Same Decision Scope

```sql
SELECT
    oa.asset_ref,
    oa.decision_scope_ref,
    COUNT(*) AS candidate_accountable_count
FROM asset_owner_assignments AS oa
JOIN accountable_owner_identities AS i
  ON i.owner_identity_ref = oa.owner_identity_ref
WHERE oa.assignment_state = 'ACCEPTED'
  AND i.identity_state = 'ACTIVE'
  AND oa.effective_from <= :at_time
  AND (oa.effective_until IS NULL OR oa.effective_until > :at_time)
GROUP BY oa.asset_ref, oa.decision_scope_ref
HAVING COUNT(*) > 1;
```

**Not every multi-owner case is a bug:** if RACI demands separate independent approvals across distinct authority types, model them as **separate scopes/roles** instead of cramming everything into one scope. This query surfaces candidate conflicts for review.

### 20.4. Copies Lacking an Ownership Assignment

```sql
SELECT
    c.copy_ref,
    c.source_asset_ref,
    c.destination_ref,
    c.copy_kind,
    c.purpose_ref,
    c.retention_policy_ref,
    c.disposition_state
FROM data_asset_copies AS c
LEFT JOIN asset_owner_assignments AS oa
  ON oa.assignment_ref = c.owner_assignment_ref
WHERE c.owner_assignment_ref IS NULL
   OR oa.assignment_ref IS NULL
   OR oa.assignment_state <> 'ACCEPTED'
ORDER BY c.destination_ref, c.copy_kind;
```

A copy lacking `owner_assignment_ref` **must not be deleted immediately**; check source owner, active retention/holds, vendor contracts, and recovery dependencies first.

## 21. JSON: An Auditable Ownership Assignment Decision

Sample metadata event **containing zero raw customer values**:

```json
{
  "event_kind": "DATA_OWNER_ASSIGNMENT_ACCEPTED",
  "event_ref": "ownership_event_demo_021",
  "asset_ref": "commerce_orders",
  "field_category_scope_ref": "personal_contact_fields",
  "decision_scope_ref": "SHIPPING_CONTACT_PURPOSE_APPROVAL",
  "prior_owner_assignment_ref": "assignment_legacy_demo",
  "new_owner_assignment_ref": "assignment_demo_v4",
  "accountable_identity_ref": "logistics_data_owner_role",
  "delegation_ref": "steward_delegate_approved_v2",
  "authority_policy_ref": "enterprise_data_authority_v6",
  "approval_ref": "governance_owner_transfer_demo_14",
  "acceptance_state": "ACCEPTED",
  "effective_window_ref": "owner_window_demo_v4",
  "affected_targets_ref": "commerce_copy_inventory_snapshot_v9",
  "technical_routing_state": "PENDING_VERIFICATION",
  "evidence_refs": [
    "owner_acknowledgment_demo",
    "independent_authority_review_demo"
  ],
  "contains_raw_customer_values": false
}
```

**An `ACCEPTED` message alone does not prove the new owner receives alerts or can enforce approvals at PEPs.** Verify routing, policy bindings, and effective deny/allow tests. Until acceptance arrives, keep state `PENDING_ACCEPTANCE` or `REVIEW_REQUIRED`.

## 22. Java/Spring Boot Pseudocode: Blocking Raw Exports Without a Valid Owner

This pseudocode is **not compile-ready**; it illustrates **trusted authority lookups, permission scoping, and output contracts**:

```java
ExportDecision evaluateSensitiveExport(
        VerifiedWorkloadIdentity caller,
        ExportRequest request) {

    TrustedAsset asset = catalog.findExact(
        request.assetRef(), request.expectedSchemaVersionRef()
    );
    ApprovedPurpose purpose = purposeRegistry.loadApproved(
        request.purposeRef(), caller.workloadRef()
    );
    TrustedRecipient recipient = recipientRegistry.resolveApproved(
        request.recipientRef(), request.expectedContractVersionRef()
    );

    if (asset == null || purpose == null || recipient == null) {
        return ExportDecision.denied("UNAPPROVED_CONTEXT");
    }

    OwnershipDecision owner = ownershipRegistry.resolveEffective(
        asset.reference(),
        request.fieldCategoryScopeRef(),
        purpose.reference(),
        "EXPORT_RAW",
        request.actionTime()
    );

    if (owner == null || !owner.isVerifiedAccepted()
            || !owner.identityIsActive()
            || !owner.approvesDecisionScope("EXPORT_RAW")
            || owner.hasConflictingAuthority()) {
        triageQueue.enqueueMetadataOnly(
            asset.reference(), "OWNER_AUTHORITY_MISSING",
            request.opaqueRequestRef()
        );
        return ExportDecision.denied("OWNER_AUTHORITY_MISSING");
    }

    ApprovedDataContract contract = contractRegistry.loadExactApproved(
        asset.reference(), purpose.reference(),
        recipient.reference(), request.contractVersionRef()
    );

    if (contract == null
            || !iam.canExport(caller, asset, contract)
            || !tenantPolicy.matches(caller, request.verifiedTenantScopeRef())
            || !fieldPolicy.allowsRequestedPaths(
                contract, request.requestedFieldPaths())) {
        return ExportDecision.denied("DATA_CONTRACT_OR_ACCESS_DENY");
    }

    CurrentRestrictions restrictions = lifecycle.loadCurrentFor(
        asset.reference(), request.verifiedTenantScopeRef()
    );
    if (restrictions == null
            || !restrictions.compatibleWith(contract)) {
        return ExportDecision.denied("CURRENT_RESTRICTIONS_UNKNOWN");
    }

    // A permit is NOT a completed export: actual serializer and target
    // permissions must still enforce the approved field/record contract.
    return ExportDecision.allowedWithObligations(
        owner.assignmentVersionRef(),
        contract.reference(), restrictions.versionRef(),
        "STRICT_FIELD_PROJECTION",
        "NO_RAW_VALUES_IN_AUDIT",
        "REGISTER_DERIVED_COPY_AND_RETENTION"
    );
}
```

### Additional Production Implementation Requirements

- `request.purposeRef()` and `fieldCategoryScopeRef` are **caller requests**, not self-granted rights. The registry and trusted workload identity must verify scope.
- Never allow `request.actionTime()` to backdate into an expired assignment; high-risk actions need server-trusted current time and accurate audit timestamps.
- A valid owner assignment **does not create a data contract automatically**; IAM/ABAC, field/record/tenant, and recipient enforcement remain mandatory.
- TOCTOU race: owner revoked between check and export; apply JIT/version binding and revalidation near byte emission or a bounded authoritative cache policy.
- During policy/owner registry outages, never fail open to raw export; degraded modes require explicit per-action approval.
- `allowedWithObligations` is only an **authorization decision**; emitted data must still pass serializer/schema gates and target copy registration.
- Keep raw PII out of `triageQueue`, exceptions, and response bodies.
- Do not rely on pseudocode at one API boundary alone; enforce across all relevant PEPs and DB paths.

## 23. Exceptions and Break-Glass Must Never Replace Permanent Owners

An organization may need temporary raw access during incidents or emergencies. Yet "there is no owner so let's enable `debug_all`" is not a valid exception.

### Required Exception Metadata

| Metadata | Explanation |
| --- | --- |
| `exception_ref` | Immutable opaque ID and version. |
| `requester_ref` | Requester and authenticated context. |
| `asset/field/tenant_scope_ref` | Exact target scope—never all tenants. |
| `purpose_ref` and `case_ref` | Specific purpose or incident. |
| `actor/action/recipient_ref` | `VIEW_RAW` separated from `EXPORT`/`SHARE`. |
| `start_at`, `expires_at` | Bounded validity window. |
| `approver_authority_ref` | Independent reviewer or qualified authority. |
| `necessity_alternative_ref` | Why masked/aggregated data cannot suffice. |
| `controls_ref` | `NO_EXPORT`, JIT, immutable audit, restricted enclave. |
| `retention_and_hold_ref` | How generated copies/evidence are kept or disposed. |
| `post_use_review_ref` | Who verifies permission revocation and residual copies. |

**Temporary exceptions do not replace finding a permanent owner.** Governance must continue assigning an accountable owner; upon expiry, revoke effective access and finish post-use review. Never use post-incident approvals to erase historical violations or bypass holds/retention.

### Illustrative Valid Break-Glass Scenario

When a misconfigured Restricted backup object becomes publicly readable, the incident team may **block public access per an authorized runbook** before locating the business owner. However, they must not delete an immutable backup potentially needed for recovery/forensics or repurpose the raw data.

## 24. Establishing Data Ownership During System or Data Product Onboarding

The best cure for ownerless data is **refusing unowned data flows by design**. A `data-product onboarding contract` should specify:

| Field | Rationale |
| --- | --- |
| `asset_ref`, `schema_version_ref` | Immutable identifier for the data product and field scopes. |
| `business_process_ref` | Links the data to the business process it serves. |
| `accountable_owner_assignment_ref` | Who accepted responsibility per domain and decision scope. |
| `steward_ref` and `custodian_ref` | Who curates metadata and who operates technical controls. |
| `classification/category_ref` | Sensitivity and data category. |
| `approved_purpose_refs` | Authorized collection/processing purposes and exact fields. |
| `approved_recipient_refs` | Internal services, vendors/subprocessors, third-party sharing. |
| `tenant/region_policy_refs` | Record and geographic scope. |
| `retention/hold_refs` | Authority over record-keeping, expiry, and legal holds. |
| `source_to_copy_lineage_ref` | DB → cache → index → warehouse → log → backup → export/recipient. |
| `policy/contract_version_refs` | Decision/PEP versions for drift detection. |
| `verification_ref` | Negative tests, output checks, routing tests, and evidence. |
| `review_at` / `reassignment_trigger` | When owner re-acceptance is required. |

### API/Event Producer Onboarding Checklist

- Producers explicitly declare **data categories, owners/purposes, and schemas**—never leave consumers guessing.
- New sensitive fields require a **necessity assessment** plus approved destinations and retention.
- Event contracts prohibit full entities and unintended raw fields in brokers and DLQs.
- Each consumer declares its own **purpose/recipient owner** plus field/tenant permissions.
- Producer and consumer logs, metrics, and CI artifacts are tracked copies requiring owners.
- Platform stays **technical custodian** without absorbing business-use ownership.
- Whenever a new topic, bucket, pipeline, or vector index spawns without approvals, catalog discovery flags **`OWNER_PENDING`**.
- High-risk publishing/deployment uses release hard gates when ownership is missing rather than waiting for quarterly audits.

### Metadata Contract Example

```yaml
data_product_registration:
  product_ref: commerce_revenue_events_v3
  data_asset_ref: commerce_orders
  schema_version_ref: order_event_schema_v3
  business_process_ref: monthly_revenue_reporting
  accountable_assignment_ref: finance_reporting_owner_v4
  data_steward_ref: finance_data_steward
  technical_custodian_ref: event_platform_team
  approved_purpose_ref: MONTHLY_SALES_REPORTING
  approved_recipient_refs:
    - internal_finance_warehouse
  approved_fields:
    - order_ref
    - amount_minor
    - currency
    - reporting_period
  forbidden_fields:
    - delivery_phone
    - delivery_address
    - auth_debug_token
  copies_and_retention_ref: finance_event_lifecycle_v3
  release_gates:
    - owner_acceptance_current
    - schema_and_field_contract_passed
    - tenant_recipient_scope_verified
    - no_raw_pii_in_event_or_ci_artifact
    - copy_lineage_registered
```

Do not accept `accountable_assignment_ref` written in producer YAML at face value; the release gate must resolve the **currently accepted assignment from the trusted registry**.

## 25. Owner Offboarding, Reorgs, or Product Transfers: Handover Is Not Swapping Emails

A major source of failure is **owners who were valid at onboarding yet never transferred** when teams or business units shift.

```mermaid
sequenceDiagram
    participant HR as Identity/Org event
    participant REG as Ownership registry
    participant GOV as Governance steward/arbiter
    participant NEW as Candidate accountable owner
    participant PEP as Policy/approval workflows
    participant AUD as Assurance

    HR->>REG: Owner offboarded or mandate changed
    REG->>REG: Mark existing assignment REVIEW_REQUIRED
    REG->>GOV: Route impacted assets, copies and decisions
    GOV->>NEW: Propose bounded scope and responsibilities
    NEW-->>GOV: Explicit accept / reject
    GOV->>REG: Approve versioned transfer
    REG->>PEP: Update approver routing and delegation
    AUD->>PEP: Test wrong approver denied / new authority valid
    AUD-->>REG: Verified-in-scope or partial finding
```

### Events That Must Trigger Revalidation

- Owner offboards, identity locks, extended leave, or department transfer.
- Service or data product shifts ownership after M&A, outsourcing, or vendor contract changes.
- Dataset splits across domains or merges with another dataset.
- New region, processor, or cross-account replica is provisioned.
- App modifies schemas/fields, purposes, or recipients.
- Data category changes labels, or raw scans mismatch declared content.
- Legal hold/retention authority changes under law, contract, or active case.
- Migration to a warehouse or AI vendor expands copy sprawl.
- Delegated approver expires or approval RACI changes.
- Alerts go unacknowledged across multiple cycles or owner emails bounce.

### Handover Workflow

1. **Freeze risky new approvals** tied to the departing identity once authority ends.
2. List impacted **assets, fields, copies, recipients, exceptions, and retention schedules**.
3. Governance nominates a successor with matching mandate, naming an interim triage lead if needed.
4. Successor **explicitly acknowledges/accepts**—never auto-assign solely from an HR event.
5. Re-review approved purposes, material data category changes, conflicts, holds, and open incidents.
6. Record an **immutable transfer/version entry**, keeping prior owners in historical audit trails.
7. Update approval routing and delegates; revoke stale JIT/approval capabilities without blindly breaking planned service runtime paths.
8. Test permission/approval flows with old/new actors and external recipients.
9. Check impact on vendor portals, backups, data catalogs, and out-of-sync workflows.
10. Close strictly within verified scope while assigning residual unknowns to an owner.

**An owner leaving does not mean data must be deleted immediately or loses its lawful purpose.** What requires repair is **accountability and risk control**, while executing valid retention and deletion decisions.

## 26. Ownership and Classification Cannot Substitute for Each Other

A classic error: failing to locate an owner, a system sets `classification=PUBLIC`—or sets `RESTRICTED` and considers the problem solved.

| Situation | Justified action | Why |
| --- | --- | --- |
| Owner missing, field known Personal Contact. | Keep `RESTRICTED`/approved handling; escalate. | Existing category obligations do not vanish when an owner resigns. |
| Owner verified, field category `UNKNOWN`. | Content/schema review; never auto-downgrade `PUBLIC`. | Having an owner does not verify label accuracy. |
| Owner missing, client supplies `PUBLIC`. | Trusted source/provenance review. | User-supplied labels grant zero raw sharing rights. |
| Owner verified yet purpose unapproved. | Deny/rework new processing. | Owners cannot bypass necessity and legal reviews. |
| Owner missing yet active authoritative hold exists. | Preserve/restrict access per scope; escalate records. | Never break holds to "clean up ownerless data." |
| Owner stale, current deletion order approved. | Lifecycle executes per authority; track owner transition. | Do not stall deletion indefinitely. |
| Technical owner exists, business owner unknown. | Keep safe interim custody; block new uses. | Infra administration differs from data decision authority. |

**Never treat slapping `RESTRICTED` on every orphaned dataset as a permanent fix.** It sets a helpful interim protection floor yet fails to answer **purpose, retention, decision authority, copy disposition, or deletion**. Governance must route to an owner/authority and resolve residuals.

## 27. How Ownerless Data Affects Lifecycle and Disposition Decisions

A cleanup program needs **per-object decision workflows**, not "wipe everything missing an owner."

```mermaid
flowchart TD
    A["Ownerless data/copy discovered"] --> CAT["Classify asset, source, copies and risk"]
    CAT --> CUR["Check existing purpose, retention, hold, deletion and recovery dependency"]
    CUR --> Q{"Authoritative disposition decision available?"}
    Q -- "No/ambiguous" --> REV["Restrict new use, assign lifecycle reviewer"]
    REV --> HOLD["Inventory and review with deadline; no blind purge"]
    Q -- "Yes: retain/hold" --> KEEP["Preserve scoped evidence; restrict unauthorized access"]
    Q -- "Yes: delete/restrict" --> APPLY["Apply to exact target/copy/version"]
    APPLY --> CHECK["Verify provider effective state and downstream copies"]
    CHECK --> REPORT["Record scope, outcome, residual unknowns"]
    KEEP --> REPORT
    HOLD --> REPORT
```

### States That Must Never Be Conflated

| State | Meaning |
| --- | --- |
| `OWNER_MISSING` | Accountable authority unresolved. |
| `PURPOSE_UNAPPROVED` | Use case lacks necessity/policy decision. |
| `RETENTION_DUE` | Reached expiry under an approved rule/trigger. |
| `HOLD_ACTIVE` | Active preservation authority; must not auto-delete. |
| `DELETE_APPROVED` | Authorized decision to delete/restrict in scope. |
| `DELETE_REQUESTED` | Provider/job accepted command; application unproven. |
| `DELETE_APPLIED` | Operation observed effective at a specific target. |
| `VERIFIED_IN_SCOPE` | Target-scope evidence confirmed. |
| `PARTIAL/UNKNOWN` | Remaining target, permission, or provider gaps. |

### A Failure Mode Teams Regularly Miss

The old source owner transferred, the warehouse copy belongs to another owner, and the vendor backup lacks an owner. Deletion approved at the source **cannot be declared complete** if the data map tracks only the primary table. The lifecycle owner must maintain **per-target owner/copy statuses**, while governance closes ownership gaps—never paste raw customer IDs into tickets just to "ask who owns this."

## 28. Restore/Backup: Missing Owners Cannot Resurrect Stale Rights or Deleted Data

DR systems are often where **data owners are vaguest**: operators know the backup vault, not per-field rights or valid purposes.

### D0–D2 Scenario

```text
D0: Backup contains order R, delivery_phone version 10.
D1: Authorized deletion decision removes R.delivery_phone (v11).
D1: Business owner leaves; assignment becomes OWNER_STALE.
D2: Disaster recovery restores D0 in region B.
Risk: Old phone, old support grants and old ownership tags return.
Required: Apply current classification, IAM and deletion ledger v11
          before serving; require approved recovery authority.
```

**Never treat owner records inside snapshot `D0` as current authority.** Restores must reconcile against **trusted current restrictions, approved recovery purposes, field/tenant access rules, and active holds**, regardless of owner transition. If those inputs are unreachable, keep the target **non-serving/quarantined** per recovery policy and escalate—never re-enable raw endpoints merely for "fast recovery."

### Practical Verification Checks

- **Availability:** Can backups, versions, and incremental chains restore cleanly, and are DR keys properly scoped?
- **Confidentiality:** Out-of-scope CI, developer, or vendor roles cannot decrypt or restore raw `Restricted` data.
- **Current policy:** Support stays masked, Finance lacks raw phones, tenant A cannot read B.
- **Deletion ledger:** Old snapshots or replays do not resurrect deleted fields.
- **Retention/hold:** Lawfully immutable backups are not purged rashly; expired copies dispose under proper authority.
- **Copy inventory:** Restores spawn new sandboxes, volumes, logs, and exports requiring lifecycle owners.
- **Evidence quality:** Job success does not equal secure recovery; provider `202` does not equal global erasure.
- **Cross-region:** Region B carries distinct grants, processors, subprocessors, and locality constraints rather than inheriting Region A automatically.

## 29. Third Parties and SaaS: Contract Owners Differ from Data Owners

One of the severest forms of ownerlessness is **"data sent to a partner, while the contract owner has no idea which data types leave."**

| Obligation | Data owner | Contract/vendor owner | Technical custodian |
| --- | --- | --- | --- |
| Purpose and minimum fields | Proposes/approves within mandate. | Verifies service purpose matches contract. | Enforces projection/export. |
| Raw/derived classification | Works with steward and security. | Notifies vendor/subprocessors of handling obligations. | Applies tags, encryption, and ACLs where supported. |
| Regions/recipients | Approves purpose/scope. | Reviews contracts, DPAs, and subprocessors. | Enforces region/egress boundaries. |
| Retention and holds | Defines business record needs with records team. | Flows down return/deletion duties. | Executes lifecycle jobs and checks. |
| Offboarding | Decides what returns, stays, or disposes. | Secures vendor response and subprocessor confirmations. | Revokes OAuth, ETL, and scheduled exports. |
| Provider incident | Assesses affected data and purposes. | Coordinates vendor incident contacts and notices. | Contains grants/connections and captures metadata. |

**Having a vendor manager does not mean having a data owner.** Contract signers may not know full customer contacts flow over APIs or AI tools; conversely, data owners cannot assume external copies vanish just because a contract expired.

### Partner Checklist for Ownerless Data Flows

1. Halt unapproved new transfers via export and recipient gates.
2. Map actual source fields, data categories, processors/subprocessors, and regions.
3. Appoint an accountable internal data owner alongside a vendor contract owner.
4. Audit existing DPAs/contracts for retention, training/reuse, audit, and return/deletion terms.
5. Revoke stale OAuth credentials, service tokens, and webhooks per process, verifying effective denial.
6. Gather per-scope vendor evidence/attestations, distinguishing observed proof from contract-only claims.
7. Track historical downloads, support attachments, backups, and SaaS logs as copies.
8. Keep raw PII out of vendor escalation tickets; rely on opaque refs and restricted channels.
9. Assign `UNKNOWN`/unobservable targets an owner, residual risk, and next review date.
10. Updating ownership records alone does not remediate already-distributed copies.

## 30. AI and Derived Data: Unowned Embeddings Are Still Orphaned Data

In AI workflows, data scatters across **prompts, retrieved chunks, model inputs/outputs, tool traces, vector indexes, OCR text, embeddings, summaries, evaluation datasets, and vendor logs**. Having an AI service system owner is insufficient; you need a data-use owner and source governance.

| AI asset | Question the owner must resolve |
| --- | --- |
| **Support summary** | What purpose does it serve; does it retain contacts or incident secrets? |
| **Vector embeddings** | Which `Restricted` sources feed it; what are linkability and tenant/recipient bounds? |
| **Prompt history** | Must full prompts be stored or does metadata suffice? Who approves retention? |
| **OCR extraction** | Which data categories sit inside images/PDFs and downstream copies? |
| **Model evaluation set** | Is it synthetic-first, or prod-derived with an approved exception? |
| **Fine-tuning dataset** | What authority, curation rules, lifecycle, and model-artifact duties apply? |
| **Third-party AI logs** | What do providers/subprocessors keep, where, how long, and who reads them? |
| **Feedback/human review** | Which raw data may reviewers inspect, and how is it audited? |

Claims like "`embeddings aren't human-readable`" or "`vendor no-training`" **never excuse skipping classification or retention**. Derived outputs can stay linkable or regenerate sensitive facts. When a source owner leaves, downstream AI products need **succession mapping** back to source owners and record restrictions; owning a derived model never authorizes repurposing source records.

## 31. Development/Testing and CI: QA Teams Do Not Become Production Data Owners

CI pipelines routinely spawn **ownerless copies** whenever tests ingest production fixtures. Governed artifacts include DB clones, object exports, logs, JUnit XML, HAR files, screenshots, Docker/OCI image layers, remote caches, and self-hosted runner volumes.

### Sample Policy

- **Synthetic-first:** fabricate schema-accurate data and edge cases instead of copying live customer records.
- **Production-derived exceptions:** require source data owner, approved purpose, transformation risk review, isolated environments, and retention/disposition ownership.
- **Trusted provenance:** self-declared `synthetic=true` is inadequate; hashed emails or swapped names often remain linkable.
- **CI secrets:** never expose production backups, KMS decryption, or raw DB reads to untrusted PRs.
- **Artifact allowlists:** forbid wildcard `build/**` uploads carrying raw screenshots, SQL dumps, or HAR archives.
- **Technical controls:** enforce network egress blocks, scoped IAM, temporary storage TTLs/holds, and metadata-only reporting.
- **Cleanup:** verify per target/copy/version, check holds/recovery dependencies, perform async readback, and run orphan reconcilers.
- **Independent test owner:** QA owns test lifecycle while the data owner governs approved source uses—both roles remain separate.

A `"green pipeline"` merely proves tests ran within their defined scope; it never proves **fixtures were valid, raw data stayed contained, or copy cleanup succeeded**.

## 32. Migrations, M&A, and Legacy Labels Generate Ownerless Data

Mergers and platform migrations frequently sever asset ownership and label semantics:

- Source A stores `creator_user_id`—the table author, not the data owner.
- Source B applied `PRIVATE` informally without a source taxonomy owner.
- Warehouse C merged multiple contact/invoice feeds into one raw table without a business data owner.
- An app was sunset, leaving orphaned Kafka topics, backups, and exports behind.
- Legacy retention flag `KEEP` leaves unclear whether it marks a legal hold or operational override.
- Legacy IAM groups retired while target roles widened, leaving nobody accountable for approvals.
- New SaaS processor agreements omit historical data copies.
- Owner spreadsheets list dissolved teams; scripts reassign 30% of rows without anyone accepting accountability.
- Vector indexes built from legacy feeds and vendor support logs vanish from inventories.

**Migration checklists must transfer ownership semantics**, not just schemas and labels. Mapping `legacy_team=OPS` → `platform_team` swaps technical custodians without **establishing a business purpose owner**. Never auto-downgrade `RESTRICTED` → `INTERNAL` or set retention to `"infinite"` when legacy meanings remain unresolved.

### Migration Workflow

1. Inventory source owners/mandates, purposes, field categories, retention, and historical validity intervals.
2. Map candidate target organizational roles by domain and decision scope.
3. Require explicit acceptance and independent validation; resolve conflicts.
4. Attach versioned transfer records to source schemas, assets, and copies instead of blindly copying emails.
5. Deploy updated approval routing and RACI while preserving least-privilege PEPs.
6. Test old/new grants, field/tenant boundaries, and retention/holds.
7. Reconcile legacy backups, event streams, warehouses, and vendor copies.
8. Keep owners on `UNKNOWN`/partial items and never claim 100% migration prematurely.

## 33. Monitoring: Measure Real Accountability and Effectiveness, Not Just `NULL` Rates

Reliable dashboards need **denominators sliced by asset, field category, source-to-copy paths, tenant, region, recipient, and action**.

| SLI/KPI | Proper interpretation | Common distortion |
| --- | --- | --- |
| **Accountable owner coverage** | Eligible assets/decision scopes with an accepted active owner. | Counting non-null owner strings only. |
| **Owner authority validity** | Scopes holding verified mandates and current delegates. | `"CEO's name is listed"` = every decision valid. |
| **Stale owner backlog** | Offboarded, expired, or out-of-scope assignments awaiting transfer. | Reassigning `owner=Platform` temporarily and reporting zero backlog. |
| **Owner ambiguity rate** | Conflicting accountable candidates sharing one scope. | `"Whoever approves first wins."` |
| **Purpose/field coverage** | Assets with approved purpose-to-field decisions. | Dataset has an owner while purposes remain vague. |
| **Copy ownership coverage** | Derived, backup, and vendor copies with lifecycle owners. | Primary table has an owner, assuming all copies do. |
| **Retention/hold review backlog** | Due or held targets awaiting records-authority review. | Holding ownerless data forever or purging blindly. |
| **Access/export negative tests** | Unauthorized roles, tenants, fields, and raw shares denied at PEPs. | Treating catalog approval as enforcement. |
| **Alert assignment quality** | Findings route to active accountable leads. | Tickets auto-assigned to bots and forgotten. |
| **Time to owner acceptance** | Discovery → verified owner acceptance. | Measuring only when someone typed a name into the catalog. |
| **PEP/approval routing drift** | Registry updated yet runtime workflows or grants stay stale. | Assuming `"owner changed"` updated access rights. |
| **Unknown coverage** | Unobservable sources, vendors, regions, or file formats. | Excluding unknowns from denominators. |
| **Residual case age** | Per-target `PARTIAL`/`UNKNOWN` backlogs tracked by risk. | Closing tickets once primary storage completes. |
| **Ownerless new-flow prevention** | Release gates blocking unowned schemas, exports, and topics. | Focusing strictly on legacy cleanup. |

### Four Finding Classes to Keep Separate

1. **Governance finding:** missing data owner or invalid authority.
2. **Policy/control drift:** valid owner exists, yet PEPs/contracts mismatch decisions.
3. **Blocked attempt:** a user attempted unauthorized collection/export and the PEP blocked it.
4. **Confirmed exposure/incident:** raw data actually reached an out-of-scope recipient.

**A missing owner is not automatically a confirmed data breach**; however, if unowned raw data sits publicly exposed, trigger incident containment immediately without waiting to finish RACI charts.

## 34. Audit Evidence and Correctly Routed Alerts

Ownership decisions and findings require **auditable metadata**—never turn tickets or alerts into PII repositories:

```json
{
  "event_kind": "DATA_OWNERLESS_ASSET_TRIAGED",
  "finding_ref": "owner_gap_demo_031",
  "asset_ref": "legacy_support_attachments",
  "copy_scope_ref": "document_store_backup_region_b",
  "data_category_ref": "SUPPORT_FREE_TEXT",
  "classification_ref": "RESTRICTED_CANDIDATE",
  "ownership_state": "OWNER_AMBIGUOUS",
  "risk_band": "HIGH_REVIEW",
  "authority_check_ref": "org_assignment_validation_v6",
  "purpose_review_ref": "support_case_handling_v4",
  "retention_and_hold_review_ref": "records_review_demo_18",
  "triage_owner_ref": "data_governance_steward",
  "escalation_ref": "cross_domain_ownership_arbiter",
  "enforcement_state": "NEW_RAW_EXPORT_DENIED",
  "copy_inventory_ref": "copy_lineage_demo_12",
  "evidence_ref": "metadata_only_evidence_demo",
  "unobservable_targets": [
    "external_vendor_archive_pending_attestation"
  ],
  "next_review_ref": "approved_review_window_demo",
  "raw_customer_values_in_evidence": false
}
```

### Evidence Quality

- **Direct effective verification:** exercised roles, APIs, DBs, and recipients and read back in-scope state.
- **Registry record:** valid assignment, approval, version, and active identity verified, though runtime PEP application remains unproven.
- **Provider/contract attestation:** vendor reported within contract scope, not direct readback of offline copies.
- **Unobservable/partial:** unable to inspect or sensor-blind; retains an assigned owner and follow-up date.
- **Restricted incident evidence:** if raw samples must be retained under authority, isolate behind strict ACLs, holds, and retention; open tickets contain references only.

**Long audit retention never justifies logging full request bodies indefinitely.** During ownerless incidents, `"log extra just in case"` causes runaway PII duplication. Metric labels must never hold customer emails, subject IDs, or user-supplied filenames.

## 35. Runbook: Discovering an Unowned Data Store

This runbook addresses **real ownership gaps**, without turning every gap into a security incident automatically. If active exposure occurred, follow formal incident response under proper authority.

### Phase A — Identify and Safeguard Current State

1. Record `finding_ref`, asset/category/field/tenant, source/copy/version, risk, and sensor coverage.
2. Distinguish `OWNER_MISSING`, `STALE`, `AMBIGUOUS`, `INVALID_SCOPE`, `DELEGATION_EXPIRED`, and `SOURCE_UNOBSERVABLE`.
3. Cross-check catalog owners against active identity, mandate, and acceptance—distrust inline comments or ad-hoc object tags.
4. Trace producers, business processes, active consumers, and contract/records technical contacts.
5. Check **current policy rights** and pending changes: new collection, raw exports, vendor transfers, declassification, retention extensions.
6. Curb **risky new actions** using approved fail-safe controls without snapping workflows holding valid existing approvals.
7. If public access or live secrets are exposed, execute incident containment per mandate: revoke links/grants, rotate credentials, preserve scoped evidence.
8. Check **current deletion/retention/hold orders** immediately—never let missing owners void approved decisions.
9. Never paste raw customer dumps into group chat asking who owns them; use metadata, opaque refs, and restricted reviews.
10. Route findings into a triage queue with an active steward and escalation arbiter—never leave `assignee=NULL`.

### Phase B — Clarify Domains and Accountability

11. Map lineage: primary → replica → cache → index → warehouse → logs → backups → CI → vendors/AI.
12. Identify **business processes and purposes** at each node, separating source owners from recipient, export, and contract owners.
13. Score risk across sensitivity/category, data subjects/tenants, public exposure, external recipients, and copy sprawl.
14. Nominate an **accountable owner** with clear mandate, refusing to default to platform admins.
15. Resolve multi-domain overlaps using **decision-scope ownership**, category delegation, and a governance arbiter.
16. Secure **explicit acceptance via valid approval**, naming delegates, escalations, and review dates.
17. Review purpose-to-field necessity; retire unneeded fields/copies **via change/retention authority**, never blind deletion.
18. Confirm records, privacy, and security authority for retention, legal holds, raw sharing, and deletion restrictions.
19. Record **versioned ownership assignments** with acceptance and authority, superseding prior identities and updating notification routing.
20. Log unknown/unobservable sources honestly: missing logs never mean missing data.

### Phase C — Enforce, Test, and Close with Clear Scope

21. Sync policy registries, API/export approvals, and owners across topics, buckets, contracts, and derived copies.
22. Revoke stale JIT and delegated approval rights—never grant raw DB `SELECT` simply to reward a new owner.
23. Run **synthetic role, field, tenant, and recipient negative tests**, inspecting actual JSON, CSV, event bytes, IAM, and KMS.
24. Verify scheduled retention, deletion, hold, and backup jobs follow current authority and active ledgers.
25. Verify old snapshots, CDC replays, Region B replicas, warehouses, and AI indexes do not resurrect deleted data.
26. Verify recipient/vendor processing and contract evidence within observable bounds.
27. Confirm alert routing: new owners receive findings/tickets and escalations work.
28. Reconcile eligible assets/copies against inventory, logging gaps and blind scanner paths.
29. Close as `OWNER_VERIFIED_IN_SCOPE` strictly with accepted authority and test proof; retain owners, risk bands, and review dates on `PARTIAL`/`UNKNOWN`.
30. Feed anti-orphan checks back into onboarding, CI, and change gates to prevent recurrence.

### Cases Requiring Extra Caution

- **Held assets:** Never delete just because no business owner exists; use records/incident authority.
- **Publicly exposed credentials:** Contain immediately per incident mandate without awaiting owner handover.
- **Business-critical production:** Do not shut down every service during a directory outage; use approved continuity policies and reviews.
- **Unenumerable vendors:** Track contractual/indirect evidence honestly rather than claiming global erasure.
- **Disputed ownership:** Let the governance arbiter rule—never assign whoever clicked first.

## 36. Test Matrix: Proving Ownership Remediation Works

| ID | Subject | Test condition | Expected |
| --- | --- | --- | --- |
| O01 | Catalog | New asset lacks an owner. | `OWNER_PENDING`, never auto-`VERIFIED`. |
| O02 | Identity | Owner leaves organization. | Triggers `STALE`/reassignment flow. |
| O03 | Authority | Technical admin claims business ownership. | Reject without mandate. |
| O04 | Acceptance | HR assigns role, yet assignee has not accepted. | `PENDING_ACCEPTANCE`. |
| O05 | Conflict | Two owners issue conflicting approvals on same scope. | `AMBIGUOUS` + arbiter; not first-come-wins. |
| O06 | Delegation | Approval submitted by expired delegate. | Deny/review. |
| O07 | Purpose | New field lacks necessity decision. | Reject new high-risk collection. |
| O08 | Data category | Unknown field auto-assigned `PUBLIC`. | Restrict/require review. |
| O09 | Recipient | New external raw export while owner missing. | No delivery / deny. |
| O10 | Tenant | Support A reads raw B. | Effective deny at API/DB. |
| O11 | Field | Support UI masks phone yet JSON carries raw bytes. | Fails on response bytes. |
| O12 | Retention | Contact due, invoice retained. | Scoped disposition; no blanket delete/retain. |
| O13 | Hold | Owner missing + valid legal hold. | Preserve restricted evidence. |
| O14 | Deletion | Restore `D0` after delete `v11`. | Apply current ledger before serving. |
| O15 | Cloud copy | DR Region B lacks owner/sensor. | `UNKNOWN` with triage owner, not 100% coverage. |
| O16 | Vendor | Active SaaS contract yet data purpose owner missing. | Restrict new transfers; review copies. |
| O17 | CI | PR attempts reading production backup. | Effective IAM/network deny. |
| O18 | Logs | DLP ticket pastes customer sample. | Fails evidence minimization. |
| O19 | Alert routing | Ticket routed to deactivated mailbox. | Reroute to active steward/arbiter. |
| O20 | PEP drift | Owner transferred yet raw grants stay stale. | `PARTIAL` until effective verification. |
| O21 | Governance | Retroactive exception approval. | No retroactive permission granted. |
| O22 | Coverage | 7 of 40 eligible flows unobservable. | Denominator includes unknowns. |
| O23 | Cleanup | Script attempts deleting orphan backup chain needed for DR. | Destructive action blocked. |
| O24 | Owner lookup outage | High-risk export without validated owner. | Fail-safe denied/review; no raw fallback. |
| O25 | Continuity | Pre-approved shipping continues during owner transfer. | Approved continuity plan; no privilege expansion. |

### Suitable Test Data

Tests should rely on **synthetic customers, inactive fake tokens, test tenants, and isolated copy stores**. A negative test attempting to export full customer profiles must never actually transmit live data onto the internet just to watch a detector react. Verify exact PEPs and final bytes inside controlled environments.

### Keep Result Categories Separate

- **Ownership registry pass:** accurate owner/approval records, without proving PEP behavior.
- **PEP effective pass:** current rights, field, tenant, and recipient tests pass in scope.
- **Lifecycle pass:** retention, deletion, and holds verified for target versions/copies with evidence.
- **Copy/vendor pass:** direct readback or scoped attestations; unknowns explicitly remain.
- **Release governance pass:** onboarding/change gates require ownership and leave zero bypasses.
- **Residual:** authorized leaders can accept residual risk, yet cannot convert `UNKNOWN` into `VERIFIED`.

## 37. Negative Tests: Catching Paths That Create or Hide Ownerless Data

The suite below tests **governance, data flows, IAM/PEPs, lifecycles, and misleading metrics**. Each test logs source/catalog scope, expected decision, observed behavior, evidence, and defect owner. Never test by emitting live PII to unauthorized recipients.

| Scenario | Input or fault injection | Required result |
| --- | --- | --- |
| **`NULL` owner auto-public** | Asset lacks `owner_ref`; mapper sets `PUBLIC`. | Reject/flag `OWNER_MISSING`; preserve protection. |
| **Default platform owner** | Every unowned table assigned `platform_admin`. | Custodian only, never owner-verified. |
| **Placeholder mailbox** | `unknown-team@internal` treated as accountable. | Pending active mandate and acceptance check. |
| **Inactive identity** | Owner left yet `accepted` stays true. | `OWNER_STALE` and transfer escalation. |
| **Identity sync lag** | HR offboards before catalog syncs. | Authority reconciliation and risk-aware alerts. |
| **Missing acceptance** | Candidate named without acknowledging. | Must not mark verified. |
| **Self-assigned authority** | Caller sets `owner_ref=caller` in request. | Trusted registry denies self-assertion. |
| **Scope spoof** | User assigns an owner from another tenant. | Validate asset/tenant/category mandate. |
| **Stale delegate** | Exception approver lost delegation. | Deny/review and revoke effective access. |
| **Role mismatch** | Technical admin approves business purpose change. | Insufficient-authority finding. |
| **Circular ownership** | Finance blames Platform, Platform blames Finance. | Arbiter escalation with clear decision scopes. |
| **Two accepted owners** | Competing approvals on same action scope. | `AMBIGUOUS`, never first/last-wins. |
| **Single owner all fields** | `orders` bundles invoices, contacts, and secrets. | Field/category decision review required. |
| **Owner change no notification** | New owner receives zero DLP alerts. | Effective routing test fails. |
| **Owner change no version** | Old approval overwritten in audit history. | Immutable transfer history required. |
| **Old owner retains JIT** | Prior approver keeps raw access grant. | Effective revocation and negative test. |
| **Owner delegates export-all** | Steward receives unlimited export regardless of purpose. | Delegation scope check denies. |
| **Owner serves as auditor** | Same person proposes, approves, and verifies downgrade. | SoD review required. |
| **Owner receives DB root** | Newly assigned owner gains admin grants automatically. | Block automatic privilege elevation. |
| **Vague purpose** | Owner approves `"future_analytics"`. | Necessity rework, no raw permit. |
| **Collect just in case** | Signup captures exact GPS beyond purpose. | Block/review new sensitive collection. |
| **Wrong field allowance** | Finance reporting receives `delivery_phone`. | Field contract denial and producer fix. |
| **Client purpose header** | Caller passes `purpose=SECURITY` to bypass. | Require trusted purpose/identity lookup. |
| **Hidden input field** | Mass assignment submits `national_id`. | Strict schema rejection. |
| **Free-text secrets** | Support note holds fake synthetic token. | Restricted handling and scan coverage. |
| **Unknown category** | New nested JSON defaults to `INTERNAL`. | `UNKNOWN`/review and protection floor. |
| **Label declassification** | Developer lowers `Restricted` → `Public` over missing owner. | Block unauthorized downgrade. |
| **UI-only masking** | Browser API returns raw phone underneath. | Serialized payload inspection catches leak. |
| **RLS-only assumption** | Finance sees right row with raw restricted columns. | Enforce field deny / masked projection. |
| **Cross-tenant bulk query** | Support A queries B via reporting endpoint. | Tenant/record scope denial. |
| **Inherited IAM read-all** | Service account holds `SELECT` on entire DB. | Effective grant test fails. |
| **KMS cross-account decrypt** | CI role decrypts another tenant's backup. | Explicit deny + metadata audit. |
| **Public object default** | Unowned bucket creates public objects. | Storage access test and containment. |
| **Signed link expired** | Recipient downloaded file before expiry. | Offline residual tracked, never marked erased. |
| **Ownerless Kafka topic** | Producers/consumers point fingers. | Register producer, data, and consumer decision owners. |
| **Full ORM event** | `OrderEntity` carrying phone lands on BI topic. | Contract gate blocks raw fields. |
| **Forgotten DLQ** | Retry queue holds full raw payloads. | Add copy lineage and retention owner. |
| **Warehouse raw landing** | BI owner only signed off on aggregated reports. | Review raw landing owner/purpose and drop excess data. |
| **Stale search contacts** | Source field deleted while index returns raw. | Reconcile index and effective deny test. |
| **Stale Redis profile** | Cache retains profiles past owner transfer. | Apply versioning, TTL, field controls, and lineage. |
| **Unowned vectors** | AI embeddings lack owners because "derived." | Assign derived-data ownership and sensitivity review. |
| **AI no-training excuse** | Vendor keeps prompt logs despite "no training." | Review log retention and processor separately. |
| **OCR attachment copy** | SaaS subprocessor retains extracted text. | Track copy, contract, and owner gaps. |
| **CI synthetic claim** | Hashed production emails tagged synthetic. | Provenance review; block auto-declassification. |
| **Test backup leak** | Untrusted PR downloads full production snapshot. | IAM/network deny. |
| **CI artifact wildcard** | JUnit/HAR/SQL dumps uploaded to public artifacts. | Trusted allowlists/scanners; zero raw data. |
| **Retained Docker layer** | `COPY backup` then `RUN rm` in next layer. | Build-context/layer policy flags leak. |
| **Unowned logs** | APM stores full request bodies without TTL. | Assign observability owner and minimize payloads. |
| **PII metric label** | Emails placed in Prometheus labels. | Reject instrumentation and cardinality leak. |
| **Scanner evidence leak** | DLP alert stores full matched phone/token line. | Metadata-only findings and restricted evidence. |
| **DLP false negative** | Scanner skips encrypted ZIP. | `UNKNOWN` coverage, never `"clean"`. |
| **DLP false positive** | Synthetic test phone flagged as real breach. | Contextual review and scoped suppression. |
| **Ownerless `KEEP` archive** | Cleanup deletes archive due to missing owner. | Enforce current hold/retention authority check. |
| **Invoice deleted with phone** | Generic delete wipes whole order row. | Preserve valid invoice; delete/restrict contact only. |
| **Contact kept via invoice** | Raw phone retained indefinitely under invoice hold. | Enforce per-field/record-type lifecycle. |
| **Hold missing owner** | Incident hold lacks contract owner. | Escalate records authority; no blind purge. |
| **Delete API 202** | Provider accepts job while object stays live. | `REQUESTED`, not `VERIFIED`. |
| **Delete marker only** | Noncurrent object versions stay intact. | Track per-version disposition state. |
| **Old snapshot restored** | `D0` phone `v10` reappears after `v11` deletion. | Enforce current ledger before serving. |
| **Stale event replayed** | `UPSERT v10` arrives after `DELETE v11`. | Version guard blocks resurrection. |
| **Old IAM restored** | DR failover revives raw support group. | Enforce current IAM grants and role tests. |
| **Missing Region B** | Region B backups absent from inventory. | Report coverage gap and owner, never 100%. |
| **Vendor owner mismatch** | Contract signer unaware of raw export schemas. | Data-purpose owner review required. |
| **Incomplete offboarding** | OAuth revoked yet refresh/ETL persists. | Test effective denial and track leftover copies. |
| **External download** | Vendor offline file outlives link revocation. | Track recipient lifecycle follow-up. |
| **Source-only delete** | Primary column nulled while warehouse/cache/backup hold bytes. | Require per-copy reconciliation. |
| **Unowned cleanup cron** | Job lacks technical or lifecycle owner. | Halt risky edits and assign authority. |
| **Retroactive exception** | Approved today to excuse yesterday's leak. | Keep historical finding intact; forbid backdating. |
| **Immortal exception** | `debug_all=true` open for six months. | Enforce expiry and post-use audit. |
| **Policy registry outage** | Owner lookup returns 500; API permits raw. | Action-specific fail-safe without raw fallback. |
| **Business disruption** | Owner lookup outage kills every valid read. | Scoped continuity plan from pre-approved rights. |
| **PR edits validator** | CI test script overrides itself to `exit 0`. | Trusted independent release gates. |
| **Unassigned alert queue** | Findings sit with `assignee=null` forever. | Active steward and monitored escalation. |
| **Bot-closed issue** | Automation closes ticket before owner acceptance. | Require acceptance and effective routing proof. |
| **Counter-only metric** | Dashboard reads 100% owned from non-null strings. | Measure active mandates, acceptance, and scope. |
| **Missing scanner account** | Unscanned region/vendor shows zero findings. | Include unknowns in denominator. |
| **Provider 404** | Low-privilege listing sees empty bucket. | Check auth/coverage; never mistake for erasure. |
| **False closure** | Catalog owner updated yet DB exports stay raw. | Require PEP effective tests prior to closure. |
| **Ownership rollback** | Old config deploy restores revoked grants. | Enforce current authority and restriction invariants. |
| **Post-M&A orphan** | Legacy team names cease to exist. | Domain mapping/acceptance, not email swaps. |
| **Legal authority bypassed** | Business owner unilaterally lifts legal hold. | Enforce records/legal authority checks. |
| **Owner defaults to raw access** | New owner automatically gets raw export rights. | Least privilege; zero automatic read elevation. |
| **Neglect retention creep** | Unowned archive sits forever because nobody cleans up. | Scheduled review/authority instead of infinite retention. |
| **Cost-cutting purge** | Unowned backup chain destroyed. | Block destruction of recovery dependencies. |
| **Linkable opaque ref** | Audit refs trivially link back to subjects. | Treat refs as governed metadata. |

### Invariants for Automated Testing

```text
1. OWNER_VERIFIED requires active identity, mandate, acceptance and scope.
2. Technical custodian alone does not imply business data ownership.
3. Missing or conflicting owner cannot approve high-risk new data use.
4. Existing approved processing requires continuity, not arbitrary raw expansion.
5. Data classification and purpose decisions remain independent of owner field.
6. Current hold and deletion decisions do not disappear when owner is absent.
7. Per-field/record/tenant/recipient and per-copy lifecycle scopes matter.
8. Owner transfer cannot resurrect stale grants or deleted raw data.
9. Audit/CI/DLP findings must not create uncontrolled copies of PII.
10. UNKNOWN sources and copies remain counted with an accountable triage path.
11. A successful catalog assignment does not prove effective PEP behavior.
12. VERIFIED_IN_SCOPE cannot claim unseen vendor/backup/offline copies.
```

## 38. Case Study: Multi-Tenant Order System Where "Nobody Owns" Raw Data

**Hypothetical scenario:** An e-commerce platform runs Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, a BI warehouse, object storage, CI/CD, a SaaS helpdesk, an AI summarizer, and DR in Region B. Following a company reorg, services run smoothly on paper, yet **previous data owners left and incoming teams inherited service uptime without data decision authority**.

### Data Elements and Scope

| Data element | Illustrative type/label | Potential valid purposes | Owners to assign |
| --- | --- | --- | --- |
| `orders.order_ref` | Linkable business identifier. | Order processing, support/refunds. | Commerce data owner, stewards. |
| `orders.amount_minor`, `currency` | Financial Record/`Confidential`. | Invoicing, refunds, revenue. | Finance/commerce record authority. |
| `orders.invoice_ref` | Financial Record/`Confidential`. | Record keeping and finance reconciliation. | Finance + records retention authority. |
| `orders.delivery_phone` | Personal Contact/`Restricted`. | Assigned shipping tasks. | Logistics contact-data authority. |
| `orders.delivery_address` | Personal Contact/`Restricted`. | Shipment fulfillment. | Logistics + third-party carrier review. |
| `support.case_note` | Free Text/`Restricted` candidate. | Assigned support case. | Support data owner + content review. |
| `auth_debug_token` | Credential/banned in routine logs. | Unneeded in business events/reports. | Security/secret-handling authority. |
| `event_trace_ref` | Linkable telemetry metadata. | Observability/security operations. | Observability evidence owner. |
| `deleted_contact_version` | Governance metadata. | Preventing deleted-contact resurrection/replay. | Lifecycle/deletion authority. |
| `support_embedding` | Derived/possibly linkable. | Approved semantic support retrieval. | AI use-case owner + source Support owner. |

**A single dataset spans multiple categories, retention periods, and access boundaries.** You cannot hand every column to "the Java team" merely because they deploy the service.

### Sequence of Events

1. Prior to reorg, Product Owner A approved shipping purpose, then resigned without handover.
2. The catalog kept `owner_email=A@old-domain`; checks only verified non-null text.
3. Engineering took over Spring Boot uptime without purpose or retention authority.
4. Finance owns aggregated revenue reports and refuses ownership of raw `orders`.
5. Logistics uses phones/addresses for live shipments yet disclaims historical records.
6. Platform operates DBs, KMS, backups, and Kafka while stating it is not responsible for "data content."
7. Support receives case-scoped access, yet the API emits raw phone numbers masked only in the UI.
8. `GET /reports/orders` executes `SELECT *` because no approved field contract or owner exists.
9. Kafka `OrderUpdated` events emit full entities including contacts and support notes to BI.
10. Region A warehouse ingests raw contacts even though reports need only amount, currency, and period.
11. A shadow pipeline replicates warehouse tables to Region B missing from the catalog.
12. Redis caches full customer profiles and OpenSearch indexes phone numbers with no approver.
13. The SaaS helpdesk runs OCR and AI summarization; subprocessors and vendor backups sit outside the data map.
14. AI embeddings are labeled `INTERNAL` because "not plaintext," lacking a data owner.
15. CI builds fixtures from production snapshots, hashes emails, and calls them synthetic.
16. CI logs capture full error JSON; ZIP/HAR/screenshots upload to a shared store.
17. CSV exports go to an analytics partner; signed links expire yet the partner retains offline files.
18. `orders_backup_D0` captures phone version `v10`; `D1` logs a `v11` deletion decision.
19. At `D2`, DR restores `D0`, resurrecting `v10` raw phones and legacy Support grants.
20. Billing holds valid invoices under records rules, whereas phone numbers passed purpose expiry.
21. A team downgrades `RESTRICTED` → `INTERNAL` to mute DLP alerts while searching for an owner.
22. Compliance dashboards boast "100% datasets owned" because every table lists an email, never checking active identities.
23. An analyst finds raw phone numbers in the warehouse and has nobody to route an incident ticket to.
24. A `cleanup_orphaned_tables` script plans to drop all unowned tables along with the incremental backup chain.
25. An invoice carries an active incident hold ignored by the cleanup script author.
26. A vendor contract expires while OAuth refresh tokens and scheduled exports keep running.
27. Region B's DLP collector stalls while the dashboard reports zero findings.
28. Product proposes training a new AI model on all support notes without approval.
29. Temporary exception `debug_all=true` stays active six months unreviewed.
30. Governance board demands remediation **without halting deliveries, destroying valid records/backups, or widening raw access**.

### Visualizing Where Ownership Breaks Down

```mermaid
flowchart TD
    SRC[("Orders source DB")] --> API["Spring API: reports/support/shipping"]
    SRC --> EVT[("Kafka OrderUpdated / DLQ")]
    SRC --> BK[("DR backup region B")]
    SRC --> RED[("Redis and Search indexes")]
    EVT --> WH[("Raw warehouse A/B")]
    API --> OBJ[("CSV export / signed links")]
    API --> SVC["SaaS helpdesk / OCR / AI"]
    SVC --> DER[("Summaries, embeddings, vendor backups")]
    SRC --> CI["Prod-derived fixture / CI artifact"]
    CAT["Catalog: owner ref points to offboarded user"] --> GAP{"OWNER_STALE"}
    GAP --> GOV["Steward + governance arbiter"]
    GOV --> DEC["Scope-specific accountable assignments"]
    DEC --> PEP["Purpose/tenant/field/recipient gates"]
    PEP --> API
    PEP --> EVT
    PEP --> WH
    PEP --> RED
    PEP --> OBJ
    PEP --> SVC
    PEP --> BK
    DEC --> AUD["Actual behavior tests + per-copy evidence"]
```

### Learner Tasks

1. Distinguish **business data owner**, **system owner**, **platform custodian**, **records owner**, and **incident commander**.
2. Spot indicators of `OWNER_MISSING`, `STALE`, `AMBIGUOUS`, and `SCOPE_INVALID`.
3. File metadata-based governance findings without copying raw customer rows.
4. Propose a **decision-scope RACI** across Contact, Invoice, Support Notes, Credentials, Revenue Reports, and Derived AI.
5. Design an **owner assignment** holding nominee, acceptance, active mandate, delegation, effective version, and successor.
6. List high-risk actions blocked while ownership is unresolved: new exports, raw shares, AI training, declassification, prod-derived fixtures.
7. Select routine pre-approved flows that continue safely **under existing policy** while resolving ownership.
8. Build a **purpose-to-field matrix** for Finance, Shipping, Support, and Refunds.
9. Explain why a new owner does not automatically gain raw `SELECT` or KMS decrypt permissions.
10. Draft data contracts replacing `SELECT *` and full `OrderEntity` in HTTP and Kafka.
11. Design a negative test catching masked Support UI alongside raw phone numbers in JSON responses.
12. Design Tenant A/B access tests and verify inherited DB grants.
13. Explain why storing raw phones in the warehouse is not justified merely by labeling them `RESTRICTED`.
14. Map the source-to-copy inventory covering Redis, Search, Kafka/DLQ, Warehouses A/B, SaaS/OCR/AI, CI, backups, and offline CSVs.
15. Design a procedure deleting contacts while keeping invoices under lawful retention and incident holds.
16. Write a restore test (`D0` → `D1` → `D2`) applying deletion ledger `v11` without resurrecting phone numbers.
17. Explain why `DELETE_REQUESTED` and a single backup delete marker do not prove all object versions are gone.
18. Outline vendor offboarding handling refresh tokens, scheduled ETL, and support backups.
19. Design synthetic-first CI blocking untrusted PRs from production backups.
20. Establish escalation when Finance, Platform, and Logistics dispute ownership.
21. Fix the dashboard denominator to surface unobservable Region B and vendor gaps.
22. Write an incident containment plan for suspected public raw exports prior to formal owner handover.
23. Define security/legal duties for preserving invoice evidence and preventing backup-chain destruction.
24. Design transfer acceptance and alert rerouting post-reorg.
25. Propose KPIs separating owner accepted, PEP effective, copies reconciled, and residual unknowns.
26. Draft a bounded closure statement specifying owners, scope, tests, and unverified offline/vendor copies.

### Immediate Decisions You Must NOT Make

- **Never** drop the entire `orders` table just to shrink unowned storage.
- **Never** keep raw phones forever just because invoices carry retention rules.
- **Never** map everything to `INTERNAL` automatically when an owner leaves.
- **Never** grant Finance or Support raw reads/exports just for accepting ownership.
- **Never** pull production backups into CI to generate test evidence.
- **Never** treat link revocation, provider ACKs, or generic vendor certificates as global erasure proof.
- **Never** declare zero violations simply because Region B's sensor went offline.
- **Never** kill all checkout/fulfillment traffic during an identity-registry outage if approved policies allow bounded continuity.

## 39. Case Study Solution Path: From "Vague Team Responsibility" to Effective Control

| Issue group | Governance decision | Controls and evidence |
| --- | --- | --- |
| Owner A offboarded | Mark `STALE`; steward escalates; successor accepts scoped assignment. | Active identity/authority test, approval version, and routing acceptance. |
| `Orders` spans multiple categories | Accountable commerce owner + delegates across Contact/Invoice/Notes. | Purpose/field ownership matrix and conflict-free approvals. |
| Raw phone in Finance report | Finance purpose allows amount/currency/period only; owner reviews necessity. | Schema projection and negative HTTP/CSV tests. |
| Raw phone in Support JSON | Mandate source-side masked views and assigned case scope. | Network responses free of synthetic markers. |
| Kafka full entity | Producer/consumer owners approve event contract. | Contract tests; zero raw phones in BI topics/DLQs. |
| Warehouse raw A/B | Assign data product owner; evaluate necessity and disposition per target. | Per-region copy/field access and retention evidence. |
| Redis/Search | Source/derived owners and live deletion propagation. | Zero stale raw hits post-deletion/replay. |
| AI embeddings/SaaS | Approved AI use owner, support source owner, vendor contract owner. | Input/derived categories, purpose/retention/recipient tests. |
| CI prod-derived fixtures | Require source owner approval; default to synthetic. | CI IAM denies, verified provenance, artifact allowlists. |
| Backup/DR Region B | DR custodian + source owners + records authority. | KMS/restore current IAM/ledger tests and copy inventory. |
| Invoice vs. phone | Separate retention/hold rules; delete/restrict phone per authority. | Invoice kept; deleted contact absent post-restore. |
| Public export recipient | Restrict unapproved shares; map downstream copies and contracts. | Effective revocation and recipient residual owner—never false erasure claims. |
| Legacy `INTERNAL` downgrade | Reclassify from trusted categories/content with independent review. | `RESTRICTED` floor + actual field/recipient denials. |
| Vendor offboarding | Revoke refresh/ETL/webhooks; audit backups and subprocessors. | Effective access tests and scope-aware attestations. |
| Alert routing | Route to active steward/owner with governance escalation. | Assigned ticket action; no circular queues. |
| Region B sensor blind spot | Mark `UNKNOWN` and expand observation. | Accurate denominator/heartbeats + per-target evidence. |
| Cleanup script | Forbid wildcard deletes lacking hold/recovery checks. | Test exact copy/version; block active hold or backup-chain deletion. |

### Phased Plan Rather Than Fixing Everything Overnight

**Phase 0 — Containment:** For suspected public exports or live token leaks, security/incident teams curb access and preserve evidence under approved authority. Block unowned high-risk sharing growth without wiping held DR assets or invoices.

**Phase 1 — Ownership Resolution:** Catalog sources and copies; governance arbiter assigns domain/field decision rights while successors accept scoped assignments. Update active owners and RACI while retaining historical records.

**Phase 2 — Minimization Engineering:** Replace full `OrderEntity` objects with projections/events, strip raw contacts from warehouses/logs/CI, apply source-side masking, tenant/recipient grants, and active deletion ledgers.

**Phase 3 — Lifecycle and Vendors:** Set per-field/record retention, reconcile copies/backups, govern restores, and review vendor access/attestations and AI derived assets. Report `UNKNOWN` evidence candidly.

**Phase 4 — Assurance:** Run negative PEP, role/tenant/field/recipient tests, restore anti-resurrection checks, CI provenance, owner alert routing, policy deployment versions, and per-copy verifications.

**Phase 5 — Prevention:** Gate new data products, fields, exports, and external recipients on owner acceptance; wire HR/offboarding revalidation, unknown-coverage metrics, and periodic reviews.

### Illustrative Closure Report

```json
{
  "finding_ref": "ownerless_orders_demo_031",
  "state": "PARTIAL_VERIFIED_WITH_RESIDUALS",
  "source_asset_ref": "commerce_orders",
  "ownership": {
    "business_accountable_ref": "commerce_owner_assignment_v8",
    "contact_decision_ref": "logistics_contact_delegate_v4",
    "invoice_records_authority_ref": "finance_records_authority_v6",
    "support_data_ref": "support_data_delegate_v3",
    "assignment_acceptance_verified": true
  },
  "effective_controls": {
    "finance_raw_contact_denial": "PASS",
    "support_masked_network_response": "PASS",
    "cross_tenant_access_denial": "PASS",
    "deletion_v11_restore_test": "PASS",
    "ci_production_backup_denial": "PASS"
  },
  "copy_reconciliation": {
    "primary": "VERIFIED_IN_SCOPE",
    "warehouse_region_a": "VERIFIED_IN_SCOPE",
    "warehouse_region_b": "UNKNOWN_SENSOR",
    "offline_vendor_export": "CONTRACTUAL_FOLLOWUP",
    "ai_support_archive": "REVIEW_REQUIRED"
  },
  "residual_triage_owner_ref": "enterprise_data_governance",
  "evidence_ref": "metadata_only_case_evidence_demo",
  "contains_raw_customer_values": false
}
```

**Accurately reporting `PARTIAL` whenever region/vendor copies remain unverified** is mandatory even if other owner assignments and PEP tests passed. Claiming `"100% compliant"` hides active risk.

## 40. Applied Exercises and Self-Check Questions

### Exercise A — Multi-Domain RACI

A dataset combines invoices, shipping contacts, support notes, and fraud flags. Design a decision-rights matrix by category, purpose, and action identifying data owner, steward, technical custodian, records authority, security, and auditor. Resolve Finance vs. Logistics conflicts rather than assigning `everyone`.

### Exercise B — Offboarded Owner

HR shows Owner A inactive, yet the API approval queue still emails A. Design the assignment transfer workflow, routing updates, version history, JIT revocation, effective tests, and handling when a nominee declines acceptance.

### Exercise C — Peak-Hour Owner Lookup Outage

The owner registry suffers an outage while Checkout holds valid approved shipping purposes and active IAM grants. Design a degraded mode distinguishing **routine approved order reads** from **new raw exports or declassification**, avoiding both fail-open leaks and needless full outages.

### Exercise D — Purpose vs. Access Rights

Finance gains a signed `orders` owner yet attempts `SELECT *` for revenue reporting. Propose purpose-to-field necessity, field projections, and negative tests across DB, API, and CSV.

### Exercise E — Legal Hold vs. Deletion

An invoice sits under hold while its phone has a deletion order newer than snapshots; a cleanup cron tries dropping rows or whole backups. Build per-field/record disposition rules, recovery dependency guards, and effective read/restore tests.

### Exercise F — Orphaned SaaS Copies

A support vendor archive lacks a clear account owner and returns only a generic certificate. Map contracts, processors, regions, and retention; separate direct, attested, and `UNKNOWN` evidence; assign a follow-up owner.

### Exercise G — AI Derived Data

A helpdesk ticket vector store has lacked an owner since a pilot wrapped up. Establish source and AI use-case owners, purposes, derived classification/retention, tenant ACLs, prompt/log/embedding copies, and deletion propagation.

### Exercise H — CI Backup Copies

QA takes a production DB dump, swaps customer names, and labels it synthetic. Design provenance checks, re-identification reviews, CI key/network constraints, isolated DR drill exceptions, and cleanup verification.

### Exercise I — Incomplete Catalog Data

Eighty primary tables show `owner_ref != NULL`, yet 12 Kafka topics, 3 SaaS processors, and DR Region B lack inventory. Build an honest denominator and KPIs showing why "100% owned" is false.

### Exercise J — Bypassed Approval Flow

A developer edits `owner_ref` inside a PR YAML to self-approve a raw export exception. Design a trusted ownership registry, SoD, release gates, independent reviewers, and self-approval denial tests.

### Exercise K — Interim Custodian with Hard Deadlines

A steward is assigned to triage a `Restricted` archive lacking an identified domain owner. Define clear boundaries separating containment, lineage, and retention reviews from raw exports, declassification, and long-term business uses, plus escalation rules.

### Exercise L — Audit Challenge

An organization claims `"ownerless assets = 0; data minimization complete."` Draft at least 15 audit questions probing authority, acceptance, classification, purpose, PEPs, copy lineage, retention, holds, CI, AI, vendors, backups, sensor coverage, and unknown residuals.

### Quick Check Questions

1. How does "having no data owner" differ from a blank `owner_email` field?
2. Is a DBA or cloud administrator automatically the data owner?
3. How do business/process owners and data stewards differ?
4. Can a data custodian unilaterally decide lawful retention?
5. Does a data owner automatically gain access to all raw `Restricted` records?
6. Why is a nominated person not yet an accepted owner?
7. When an owner offboards, does data automatically turn `Public` or require deletion?
8. When two accountable owners overlap on one scope, how should it be settled?
9. How do you split ownership between contacts and invoices inside one order?
10. Why does an asset owner not replace a purpose-to-field decision?
11. Does an owner approving data use bypass legal/security reviews?
12. What happens when an external recipient lacks an approved owner?
13. During an owner registry outage, how should new raw exports behave?
14. Which approved operations may need continuity during owner transfer?
15. Why does `owner_ref IS NOT NULL` fail to prove genuine coverage?
16. Which secondary copies are commonly missed outside primary DBs?
17. Do AI embeddings and summaries need owners and retention?
18. Does "no training" imply the vendor keeps zero logs or backups?
19. Why does signed-link expiration fail to prove an offline file was deleted?
20. Does RLS automatically mask `Restricted` columns?
21. Which test proves Support UI masking actually holds on network API payloads?
22. What defines an authoritative, properly scoped legal hold?
23. Why not delete the entire order once the shipping phone exhausts its purpose?
24. Which current ledgers and permissions must apply when restoring old snapshots?
25. Why does assigning a new owner fail to update PEPs and IAM automatically?
26. When DLP flags a raw contact, where should evidence live?
27. Can untrusted PR code act as an independent privacy validator?
28. During owner transfers, how should legacy approval history be preserved?
29. What does `OWNER_SCOPE_INVALID` mean?
30. Why is putting emails or subject IDs into metric labels dangerous?
31. Which roles must coordinate during vendor offboarding?
32. How should unknown cloud regions or vendor backups be handled?
33. How does `DELETE_REQUESTED` differ from `VERIFIED_IN_SCOPE`?
34. Why is a blocked attempt not necessarily a confirmed data exposure?
35. Which scopes must appear in an honest ownership dashboard denominator?
36. Which decisions demand SoD and exception expiration?
37. When ownership is missing, must incident containment wait?
38. What conditions must hold before closing an ownership finding?
39. Describe a test preventing stale roles from returning on backup restore.
40. List 10 ways a system can appear owned via fake owners.

**Complete answer template:** For each asset/field/copy, cover **source and lineage – category/label – business purpose – accountable accepted authority – steward/custodian – actor/tenant/recipient – retention/hold/deletion – effective PEP – copy inventory – tests/evidence – unknowns and escalation**.

## 41. Misguided "Fixes" That Prolong the Anti-Pattern

**"Assign Platform as owner of all data."** Platform is a custodian lacking mandate over domain purposes, categories, and retention.

**"Put an email in the catalog and call it owned."** Active identity, mandate, scope, acceptance, and ongoing reviews are what count.

**"Auto-assign the table creator as owner."** The creator might be a contractor, CI service account, or departed staff.

**"Pick whoever answered the email first as accountable owner."** Decision rights cannot come from email response speed or avoid conflict resolution.

**"Everyone is responsible together."** Without scoped decisions and arbiters, nobody bears final accountability.

**"Grant new owners DB read-all to help them inventory."** Metadata and projections suffice for review without raw read-all grants.

**"Security owns all data because security matters."** Security designs controls rather than substituting for business necessity or records authority.

**"Slap `RESTRICTED` on all orphaned data and call it done."** A protection floor addresses one angle while leaving purpose and lifecycle owners unresolved.

**"Missing owner, so downgrade to `INTERNAL` to unblock workflows."** Silent downgrades cause raw data leaks.

**"Missing owner, so open all exports and let teams self-serve."** Bypasses purpose and recipient approvals.

**"Missing owner, so purge every table for minimization."** Destroys invoices, incident evidence, and recovery dependencies.

**"Missing owner, so keep forever."** Lacks retention authority while inflating PII copies and liability.

**"Under legal hold, so every team may read it."** Preservation does not authorize broad operational reuse.

**"One table-wide TTL works for every column."** Contacts, invoices, notes, and audits carry distinct policies.

**"Primary has an owner, so replicas, exports, and AI are covered."** Copy and recipient lifecycles require dedicated accountability.

**"App owner equals owner of vendor data feeds."** Contract, recipient, and source data-use approvals need explicit authority.

**"Warehouse owner owns whatever raw columns they receive."** Producers still share accountability for projections and purpose reviews.

**"Zero DLP alerts means data is safe."** Sensors, parsers, or regions may simply lack visibility.

**"CI uses hashed data, so it's automatically synthetic."** Production-derived linkability still requires formal review.

**"Just blur phone numbers in the UI."** APIs, CSVs, brokers, and logs may still emit raw bytes.

**"Same person approves exceptions, implements policy, and closes findings."** Violates SoD for elevated risks.

**"Exceptions never need expiry because debugging never stops."** Bounded scope, expiry, and post-use reviews are mandatory.

**"Catalog updated means incident closed."** Verify actual PEPs, recipients, copies, and residual risks.

**"Revoking signed links erases every copy."** Offline recipient downloads can persist independently.

**"Immutable backups can always restore raw access freely."** Apply current restrictions and deletion ledgers before serving.

**"Restore job succeeded proves rights are intact."** Test business logic, IAM/tenant/field boundaries, and deletion state separately.

**"Deleted the source, so search, caches, and warehouses don't matter."** Per-target lineage and disposition remain mandatory.

**"A new owner can retroactively approve past raw leaks."** Historical violations must remain recorded without backdated excuses.

**"Generic vendor certificates prove every backup is clean."** Evidence grades, scopes, and unknowns remain distinct.

**"Assigned ownership to a group that dissolved."** Automated identity/offboarding checks and transfer triggers are mandatory.

**"Dashboard hits 100% because `NULL` disappeared."** Neither coverage breadth nor mandate validity has been established.

**"No owner becomes an indefinite excuse for open business risk exceptions."** Escalations require owners, deadlines, and formal governance rulings.

## 42. Checklist for Eliminating the "No Data Owner" Anti-Pattern

- [ ] Cataloged data sources, assets, fields, record types, tenants, processing activities, and copies.
- [ ] Covered systems, datasets, files, nested fields, events, logs, caches, search, backups, AI, and vendors in inventory.
- [ ] Every data product maps to an accountable business domain and decision-scope RACI.
- [ ] Separated data owners, business process owners, stewards, technical custodians, privacy/legal/records, and security authorities.
- [ ] Prohibited defaulting resource admins, bucket owners, or service accounts into business data owners.
- [ ] Every accountable assignment records active identity, mandate, scope, acceptance, and effective version.
- [ ] Independent approvers/arbiters handle ownership disputes and high-risk downgrades.
- [ ] Automated checks detect `OWNER_STALE`, `MISSING`, `AMBIGUOUS`, `INVALID_SCOPE`, and `DELEGATION_EXPIRED`.
- [ ] Offboarding or job transfers reroute approvals, alerts, and exceptions promptly.
- [ ] Governance stewards triage issues without executing unapproved raw exports or declassifications.
- [ ] New fields and purposes undergo necessity assessments and lower-data alternatives reviews.
- [ ] Field/record/asset classifications carry source/label versions, never defaulting `UNKNOWN` to `Public`.
- [ ] Purpose-to-field matrices capture actors, actions, tenants, recipients, timestamps, and raw/masked/aggregate rules.
- [ ] APIs and serializers enforce explicit DTO projections instead of full entities whenever sensitive fields exist.
- [ ] RLS/ABAC and column masking/permissions are tested independently using synthetic personas.
- [ ] Never grant raw DB/KMS/export privileges solely upon receiving an owner role.
- [ ] New sensitive collection, raw sharing, external exports, and declassification require owner approval gates.
- [ ] Critical pre-approved business flows retain continuity controls without defaulting to broad permits.
- [ ] Registry/directory outages enforce action-specific safe fallbacks and clear observability.
- [ ] Every copy tracks source owner, copy steward/custodian, purpose, recipient, retention/hold, lifecycle, and evidence.
- [ ] Broker/DLQ/CDC events have producer/consumer owners and avoid serializing full entities blindly.
- [ ] Search, caches, and warehouses enforce field minimization, tenant ACLs, deletion propagation, and rebuild plans.
- [ ] Logs, metrics, APM, and SIEM avoid routine raw PII, live tokens, or subject IDs inside tags.
- [ ] Scanners and tickets omit raw match lines; restricted evidence follows strict authority and retention.
- [ ] Testing/CI defaults to synthetic data; prod-derived exceptions track provenance and strict isolation.
- [ ] Untrusted/shared CI lacks production backup decryption, read, or export grants.
- [ ] CI artifacts, HAR files, SQL dumps, OCI layers, runner volumes, and caches are inventoried and cleaned by scope.
- [ ] AI prompts, embeddings, OCR, summaries, evaluations, and model artifacts have explicit source/derived owners.
- [ ] SaaS, vendors, and subprocessors map recipient/contract owners, DPA/region/retention rules, and evidence grades.
- [ ] Vendor offboarding revokes effective OAuth/SSO/webhooks/ETL and tracks offline copies.
- [ ] Retention schedules receive records/legal approval by record/field type, purpose, and trigger.
- [ ] Active holds define clear scope and authority without opening broad raw access or infinite retention.
- [ ] Contact deletions spare valid invoices and active evidence.
- [ ] Deletion ledger versions propagate across primary storage, CDC, warehouses, search/caches, and recovery.
- [ ] Restores of old backups prevent deleted-field or revoked-grant resurrection.
- [ ] Cleanup and destructive scripts validate exact target/version, active holds, and recovery dependencies.
- [ ] `DELETE_REQUESTED` is never reported as global verified erasure.
- [ ] Governance/identity transfers maintain immutable history, delegates, effective windows, and routing tests.
- [ ] Temporary high-risk exceptions enforce independent approvals, expiry, JIT, and post-use reviews.
- [ ] Ownership alert queues enforce real triage leads and escalation arbiters rather than infinite loops.
- [ ] Incident containment proceeds under existing authority before owner resolution without wiping evidence.
- [ ] KPIs track owner acceptance/authority and PEP effectiveness rather than non-null tag counts.
- [ ] Coverage denominators incorporate unobservable cloud accounts, regions, vendors, and unsupported file formats.
- [ ] Negative tests cover owner spoofing, invalid scopes, expired delegates, raw fields, retention/holds, and backup restores.
- [ ] Approved catalog mappings trigger actual readbacks and role/output checks before assuming PEP enforcement.
- [ ] Finding closures specify exact scope, per-copy evidence, and `PARTIAL`/`UNKNOWN` residual owners.
- [ ] Reorgs, M&A, schema/product edits, and provider switches automatically trigger ownership reviews.
- [ ] Respect boundaries: Step 4 technical authoring/readback does not self-execute Step 6 substantive Content QA.

## 43. Summary

**No data owner** is a foundational anti-pattern for **data classification and minimization**: data keeps flowing through storage and pipelines, yet **nobody holds clear mandate over purposes, data types, minimum necessity, sharing rights, retention, holds, and disposition**. A name typed into a catalog or a cloud admin account does not establish valid ownership; real governance demands **active identities, clear mandates, accepted assignments, bounded decision scopes, valid delegations, and auditable handovers**.

The proper fix is never "make Platform own everything," "downgrade labels to silence errors," "keep forever," or "purge blindly." Organizations need **inventories plus source-to-copy lineage, governance arbiters/RACI, explicit owner acceptance, purpose-to-field approvals, enforced policy-as-code PEPs, authoritative retention/deletion/hold controls, synthetic negative tests, and honest tracking of unknown coverage**. When an owner departs, active restrictions, holds, and pre-approved continuity remain intact; when raw exposure strikes, containment proceeds immediately under standing authority.

**An asset reaches resolved ownership strictly within declared scope once a qualified owner has accepted accountability, approval routing and effective controls pass verification, downstream copies carry lifecycle owners and evidence, and every blind spot stays honestly tracked as `PARTIAL`/`UNKNOWN` with an assigned triage owner and remediation plan.**
