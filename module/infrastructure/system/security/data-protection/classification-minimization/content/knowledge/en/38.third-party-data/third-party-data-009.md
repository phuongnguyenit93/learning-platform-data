# Vendor audit — Auditing vendors by real data flows, permissions, and evidence

A **vendor audit** in data-protection governance is a scoped, evidence-backed evaluation of a **vendor, partner, contractor, SaaS platform, cloud provider, subprocessor, or integration tool** that currently or potentially **receives, stores, accesses, processes, forwards, backs up, or deletes data** on behalf of or alongside an organization. Rather than simply asking `"does the vendor hold a security certificate?"`, an audit determines **which data traverses the vendor, why it is necessary, who and which systems can read it, actual privileges and purposes, what copies exist, which residual risks are accepted, and how commitments are verified**.

For example, an enterprise subscribes to a customer support SaaS. The SaaS needs only `ticketRef`, status, approved message text, and a contact relay to handle tickets. If the connector defaults to syncing the full `CustomerProfile`, notes, location, payment metadata, and document links, a questionnaire checkbox stating `"data encrypted at rest"` proves neither that sharing is **minimal and purpose-bound** nor that copies in exports, logs, AI features, and backups follow proper lifecycles.

In the **Third-party** chapter of **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Vendor audit** links directly to **data inventories, classification and labeling, sharing purposes and scopes, masking/tokenization, collection and access restrictions, retention, deletion, backups/copies, logs, test data, and subprocessor transfers**. Learners must shift from `"vendor self-claims"` to **auditable data-flow controls** and issue grounded verdicts: **`APPROVE` / `APPROVE_WITH_CONDITIONS` / `RESTRICT` / `REJECT` / `SUSPEND`**.

> **Core principle:** Assess vendors based on **live data flows, exact purposes and recipients, effective privileges, and verifiable evidence**. Certificates, contracts, and questionnaire replies represent **distinct evidence layers**; no single layer proves data is minimized, shadow copies are absent, or deletion completed cleanly. When evidence falls short, record **`UNKNOWN`, `NOT_VERIFIED`, `PARTIAL_COVERAGE`, or `EXCEPTION`** — never upgrade gaps to `PASS`.

## 1. What a vendor audit is — and is not

A vendor audit answers: **"Is this data-processing relationship appropriate and operating strictly within its authorized scope?"** It runs at multiple points: pre-contract, pre-integration, periodically by risk, post-material change, and at contract exit.

| Activity | Primary question answered | What it does not prove alone |
| --- | --- | --- |
| **Vendor selection / procurement** | Should we purchase this service? | That all features and data flows are governed. |
| **Security due diligence** | Which controls does the vendor assert or evidence? | That our connector enforces least privilege/fields. |
| **Privacy / data-sharing assessment** | Which data, purposes, roles, recipients, and onward flows? | That runtime enforces those bounds accurately. |
| **Contract / DPA review** | How are duties, notices, assistance, subprocessors, and disposal agreed? | That the vendor fulfills every obligation live. |
| **Technical integration audit** | What do OAuth scopes, payloads, ACLs, regions, logs, and exports actually do? | That vendor internal storage holds zero extra copies. |
| **Evidence review** | Which claims do reports, attestations, tests, logs, and configs back? | That every system, period, region, and feature is in scope. |
| **Continuous monitoring** | Has drift, an incident, a new subprocessor, or a retention gap occurred? | That nothing changed outside observed channels. |
| **Exit / offboarding audit** | Are access revoked, data returned, copies handled, and evidence captured? | That third-party bytes vanished physically without proof. |

### Audits never authorize unauthorized intrusion

Auditing never grants license to scan vendor infra unsolicited, bypass auth, touch foreign tenants, or pull unauthorized vendor log tables. Every technical check requires defined **scope, test environment, synthetic fixtures, accountable owners, and written permission**. For unobservable vendor internals, rely on scoped assurances and document explicit limits rather than claiming internal verification.

### "Right vendor" can still mean "wrong data sharing"

A vendor with mature internal security can still ingest excessive fields due to misconfigured connectors. **Supplier control audits and integration-specific data-flow audits are two mandatory complementary layers** — neither replaces the other.

## 2. Why vendor audits are critical to data minimization

Once data leaves direct custody, organizations lose visibility and control over **derivative copies, retention durations, vendor staff privileges, onward subprocessors, and backup restores**. One over-shared sync spawns downstream copies even after origin APIs get patched later.

| Risk | Example | Consequence |
| --- | --- | --- |
| **Over-sharing** | Full `Customer` object sent instead of ticket summary | Vendor ingests unneeded PII. |
| **Over-broad access** | OAuth token can read all contacts/lists | High blast radius and purpose creep. |
| **Shadow processing** | AI analysis toggle enabled by default | Data flows through unvetted models/subprocessors. |
| **Untracked copies** | Logs, CSV exports, caches, backups, DLQs | Unknown where deletes/corrections must reach. |
| **Onward transfers** | Vendor hires new support/analytics subcontractors | Unreviewed recipients ingest organizational data. |
| **Region drift** | Backups, telemetry, or remote support run elsewhere | Violates data-location restrictions. |
| **Tenant isolation failures** | Vendor workspace exposes cross-tenant tickets | Cross-customer data exposure. |
| **Weak deletion proof** | Vendor replies only `"we deleted it"` | Live vs derived vs backup scopes unclear. |
| **Excessive retention** | Data lingers in trials, debug dumps, default analytics | Processing continues post-purpose expiry. |
| **Opaque incident reporting** | Unclear categories, tenants, or exposure windows | Slows scoping and accurate breach response. |

### Source classification survives transfer to vendors

If source data is `CONFIDENTIAL`, uploading it in a CSV keeps that classification. **Encryption in transit or hosting with certified vendors** never downgrades source sensitivity. Reduced projections or aggregates can undergo separate classification, yet **originals, mappings, logs, and backups** preserve proper labels.

## 3. Vendor types and data relationships to audit

Vendors play varied roles and exhibit widely differing data-handling capabilities:

| Type | Illustrative data flow | Audit focus |
| --- | --- | --- |
| **Cloud infrastructure** | VMs, object storage, managed DBs, backups | IAM, regions, encryption/keys, snapshots, logging, support access. |
| **SaaS business platforms** | CRM, ticketing, HR, marketing | Field scope, workspaces, sharing, exports, feature flags, retention. |
| **Payment services** | Payment tokens, transaction statuses | Token boundaries, applicable PCI scope, logs, refunds, retention. |
| **Messaging providers** | Email/SMS/push recipients and bodies | Template minimization, sandbox isolation, delivery logs, downstream routes. |
| **Analytics/observability** | Events, traces, errors, IP/device IDs | Raw payload capture, identifier labels, regions, replay, default SDK behaviors. |
| **AI/ML providers** | Prompts, attachments, tool outputs, embeddings | Model access, storage/training toggles, retention, tools, subprocessing. |
| **Data enrichment providers** | Hashes, contact records, scores | Linkability, secondary reuse, matching, lawful scope, deletion. |
| **BPO/support contractors** | Staff accessing tickets/docs remotely | Human privileges, scopes, audits, exports, endpoints, offboarding. |
| **Security scanning services** | Code, secrets, artifacts, DLP matches | Scanners themselves become recipients of sensitive payloads/secrets. |
| **Backup/DR vendors** | Full DB snapshots, replicas, WAL logs | Restore-point classification, key scopes, deletion, ransomware recovery. |

### Vendors vs subprocessors

Contracted vendors engage downstream providers to run subsets of processing. **Subprocessor** does not blindly mean every supplier a vendor buys from; roles, contracts, and data paths hinge on concrete relationships and laws. Audits need an **onward recipient register mapped to exact data flows**, not a generic vendor org chart.

### Never collapse processor/controller roles universally

Legal obligations depend on **who dictates processing purposes and means, contractual terms, and applicable law**; a vendor may act on instructions in one use case while acting independently for its own product data. This lesson teaches a **technical and governance audit framework**, without asserting one legal liability model globally.

## 4. Audit unit: one vendor relationship is not one blanket `PASS` label

Effective audit units combine **vendor + service/feature + integration/tenant/workspace + data category + purpose + recipient + region + timeframe/contract version**.

~~~text
vendorAuditScope = {
  vendorRef: "support-saas-vendor",
  serviceRef: "ticketing-workspace",
  integrationRef: "crm-support-sync@3",
  tenantScopeRef: "commerce-production",
  purposeRefs: ["CUSTOMER_SUPPORT"],
  sourceDatasetRefs: ["support_ticket", "customer_contact_projection"],
  dataCategoryRefs: ["CONTACT", "SUPPORT_FREE_TEXT"],
  recipientRefs: ["support-saas-tenant", "approved-subprocessors"],
  regionRestrictionRef: "approved-data-region-policy",
  auditPeriodRef: "2026-q4",
  decisionRef: "vendor-audit-opaque-45"
}
~~~

Last year's report may have covered **core storage only**, omitting a newly toggled AI add-on. Never carry over a vendor-wide `PASS` across unvetted features, regions, or recipients.

### Version everything

- **Data contract version:** allowed fields and JSON paths.
- **Integration config version:** OAuth scopes, workspace, endpoints, feature flags.
- **Vendor service/version:** controls, regions, and features covered in scope.
- **Policy/risk version:** label taxonomy, purposes, and handling restrictions.
- **Evidence period:** exact window verified and whether coverage remains current.

## 5. Data classification is an essential input

Vendor audits cannot evaluate sharing without knowing **what data is transmitted and how sensitive it is**. Tie labels to business semantics, linkability, owners, purposes, record classes, retention, and usage permissions.

| Data category | Examples | Audit questions |
| --- | --- | --- |
| **CONTACT** | Email, phone, support relay | Does the vendor truly need raw contacts, or will a relay/token suffice? |
| **IDENTITY** | Document numbers, ID images/refs | Who can read/download? Do previews or thumbnails persist? |
| **LOCATION** | Full street address, GPS | Is coarse region sufficient instead of exact location? |
| **PAYMENT** | Payment instrument refs, billing details | Properly tokenized? Keep PANs/secrets out of general logs? |
| **AUTH_SECRET** | API keys, OAuth tokens, sessions | Scoped, vaulted, rotated, and kept out of logs? |
| **SUPPORT_FREE_TEXT** | Tickets, chat transcripts | Hidden PII/secrets inside notes, attachments, or AI indexes? |
| **INFERRED_PROFILE** | Fraud scores, predictive segments | Clear purpose and authority to share inferred attributes? |
| **LINKABLE_IDENTIFIER** | `customerRef`, `deviceId`, hashed emails | Can vendor datasets join these back to real people? |
| **OPERATIONAL** | `orderStatus`, `retryCount` | Are personal or tenant identifiers needed alongside? |
| **DERIVED_DATA** | Aggregate reports, embeddings | Re-identification, membership inference, or secondary reuse risks? |

### Severity labels do not replace granular policies

Assuming `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`, `RESTRICTED` demands tighter access, yet **you cannot infer region or retention directly from a label** without specific policies. Two `CONFIDENTIAL` datasets can differ sharply in **purpose, legal holds, onward transfers, and retention windows**.

### Reference links can carry payload-equivalent power

A `documentRef`, presigned URL, or signed download link lets recipients fetch underlying sensitive files. Never dismiss them as `"harmless metadata"` when they act as **capabilities or lookup keys** — audit **dereferencing APIs/ACLs, TTLs, and logs**.

## 6. Accountability, owners, and RACI in vendor audits

Vendor audits must clearly establish **who holds business need, who supplies evidence, who verifies technically, who accepts residual risk, and who tracks post-approval conditions**.

| Role | Illustrative responsibility |
| --- | --- |
| **Business sponsor** | Justification, success criteria, purpose/necessity, budget. |
| **Data owner** | Source classification, minimum fields, recipients, retention/record classes. |
| **Privacy/legal** | DPAs/terms, role mapping, applicable transfer rules, data subject rights. |
| **Security/vendor risk** | Threat models, control mapping, evidence quality, findings, risk treatment. |
| **Integration owner/engineering** | API field projections, OAuth scopes, feature flags, logging, tests, rollbacks. |
| **Identity/IAM owner** | Principals, least privilege, tenant isolation, vendor/admin support access. |
| **Procurement/contract manager** | Agreements, subcontracting, audit rights, exit terms, commercial lock-in. |
| **Compliance/internal audit** | Independent charter-aligned checks, traceability, closure verification. |
| **Vendor control owner** | Live settings, staff controls, training, retention evidence, breach response. |
| **Authorized risk acceptor** | Approving strictly time-boxed, scoped, conditional residual risk. |

### Separation of duties

An integration developer must never unilaterally **downgrade payload sensitivity and self-sign audit `PASS`** on their own connector. While not every routine check needs a formal committee, **high-risk flows, persistent exceptions, and raw `RESTRICTED` transfers** require independent owner/reviewer sign-off.

## 7. Data flow maps and copy lineage

Before testing controls, map **source -> transform/projection -> egress -> vendor ingress/storage -> internal tools/subprocessors -> outputs/copies -> deletion/return**.

~~~mermaid
flowchart TD
    SRC["Classified SoR: customer/ticket/order"] --> N["Purpose + field necessity decision"]
    N --> PROJ["Narrow projection / masking / relay"]
    PROJ --> API["Connector, OAuth scope, egress gateway"]
    API --> V["Vendor ingestion + tenant/workspace"]
    V --> DB["Vendor primary store and indexes"]
    V --> LOG["Vendor logs, traces, DLQ, support tools"]
    DB --> AI["Optional AI/analytics processing"]
    DB --> EXP["Vendor export, webhook or downstream SaaS"]
    DB --> BK["Backup, replica, archive"]
    AI --> SUB["Approved AI or analytics subprocessor"]
    LOG --> LIFE["Retention + access + disposition evidence"]
    EXP --> LIFE
    BK --> LIFE
    SUB --> LIFE
    R["Data inventory, labels, contract/recipient registry"] --> N
    R --> LIFE
    LIFE --> OFF["Exit, return, revoke, delete/reconcile"]
~~~

### Never treat "Vendor SaaS" as a single black box

A SaaS platform processes data inside **search indexes, knowledge bases, ticket attachments, portals, AI summaries, audit logs, cold storage, export generators, and backups**. Wherever vendors fail to map internals, mark **`EVIDENCE_GAP`** and restrict shared fields/features meanwhile.

### Mapping sources to derived copies

| Source | Recipient / use case | Derived copies to inspect |
| --- | --- | --- |
| `customer.contactEmail` | Support SaaS — approved proactive outreach | Search indexes, notification logs, agent exports, CRM syncs. |
| `support.message` | Support SaaS — ticket resolution | AI summaries, attachment previews, audit histories, analytics tools. |
| `order.status` | Merchant webhook — status updates | Retries, dead-letter queues, broker replays, vendor logs. |
| `paymentRef` | Payment processor — fulfillment | Ledgers, settlement reports, chargebacks/support logs. |
| `identityDocRef` | Verification provider | Media previews, OCR text, human review queues, backups, callbacks. |

### Copy lineage needs zero live customer records

Inventories record **opaque `datasetRef`/`fieldRef`/`copyRef`, categories, versions, owners, policies, regions, and lifecycle states** — never turn audit registries into shadow archives of raw emails or payloads.

## 8. Verifying field necessity before sending questionnaires

Effective audits ask **"Why does the vendor need this field?"** before asking `"How well does the vendor protect this field?"`

| Candidate field | CRM support use case | Preliminary decision |
| --- | --- | --- |
| `ticketRef` | Ticket correlation | Keep as opaque reference. |
| `status`, `priority` | Routing/triage | Permitted when needed under contract. |
| `contactEmail` | Customer outreach | Prefer contact relays or narrowly scoped contacts where truly needed. |
| `deliveryAddress` | Irrelevant to generic ticket statuses | Omit; separate carrier workflows demand distinct reviews. |
| `paymentToken` | Never needed for general support | Prohibit. |
| `identityDocumentRef` | Outside routine support tickets | Prohibit; tight case-scoped exception if justified. |
| `freeTextTicket` | Potentially needed, carries unpredictable inputs | Classify fields; enforce redaction, tight ACLs, retention. |
| `internalFraudRiskScore` | Outside routine support scope | Do not export. |
| `tenantRef`/`customerRef` | Lookup/isolation correlation | Pass opaque scoped refs; never treat as auth proof. |

**Never jump from `"the vendor can secure sensitive data"` to `"let's send sensitive data."`** Hold integrations or test solely with synthetics/minimal data until purposes and field necessity are formally approved.

## 9. Action-scoped audits vs generic vendor audits

A single service principal may be allowed **`READ_STATUS`** while banned from **`EXPORT_CONTACT_LIST`, `REPROCESS_ALL_TICKETS`, or `RUN_AI_SUMMARY_ON_RAW_DOCS`**.

| Action | Distinct risk | What to verify |
| --- | --- | --- |
| **INGEST** | Pulling excess fields or whole entities | Payload schema allowlists and source projections. |
| **READ/SEARCH** | Vendor staff viewing raw PII | Roles, tenant/record bounds, field masking. |
| **EDIT/CORRECT** | Vendor storing stale edits or overwriting source | SoR/correction propagation and event ordering. |
| **EXPORT** | Bulk downloads outside approved purpose | Explicit approval, volume caps, recipients, logs. |
| **SYNC** | Scheduled full-dataset cloning | Incremental projections, filters, scope-change gates. |
| **SHARE/INVITE** | External guest/workspace collaboration | Guest ACLs and link expiries. |
| **AI_PROCESS** | Prompts/chunks hitting models/subprocessors | Opt-in/feature gates, classification, telemetry limits. |
| **BACKUP/RESTORE** | Sensitive historical records resurfacing | Retention schedules, restore isolation, current decision ledgers. |
| **DELETE/RETURN** | Unmanaged lingering copies | Per-copy states, holds, proof, vendor limits. |

### Service accounts carry zero implied "purpose rights"

An OAuth token holding technically valid scopes can still query **out-of-scope fields or rows**. Audits inspect **actual serialized fields, row filters, recipient ACLs, and effective runtime permissions** rather than reading `"read"` in a scope string.

## 10. Audit lifecycle: pre-contract, onboarding, operations, change, and exit

**Vendor audits are never one-time procurement checkboxes.** Embed explicit gates across the lifecycle:

| Phase | Key question | Expected output |
| --- | --- | --- |
| **Discovery/shortlist** | Which data does it require; is a lower-exposure alternative viable? | Inventory, necessity matrix, initial risk tier. |
| **Due diligence** | Which controls, roles, subprocessors, and evidence exist? | Evidence register, gaps, findings/conditions. |
| **Contract approval** | Are scope, onward transfers, retention, incident, and exit clear? | Approved agreements/schedules, owner sign-off. |
| **Technical onboarding** | Do live configs and payloads enforce approved scope? | Scoped credentials, synthetic tests, egress allowlists. |
| **Go-live gate** | Are critical controls and contract versions verified? | `APPROVE` / `CONDITIONAL` / `RESTRICT` / `REJECT` decision. |
| **Operate/monitor** | Have fields, privileges, features, recipients, or regions drifted? | Drift alerts, periodic evidence refreshes, finding tracking. |
| **Material change** | New AI add-on, M&A, subprocessor, breach, or new category? | Event-driven reassessment on altered scope. |
| **Offboarding** | Access revoked, data returned, copies/holds handled? | Exit checklist, disposal evidence, documented unresolved scope. |

### Bind state transitions to explicit conditions

For example, **`APPROVED_FOR_SANDBOX`** never allows live customer traffic across the connector. **`APPROVED_WITH_CONDITIONS`** holds only while conditions remain strictly attached and enforced on concrete actions — never a generic green badge. A vendor can be **approved for order-status webhooks while `RESTRICT`ed against contact CSV exports**.

## 11. Risk tiering by exposure and control capability

Audit rigor scales with **data sensitivity, access reach, record volume, criticality, onward transfers, and missing evidence** — not contract price or vendor fame.

### Risk dimensions

| Dimension | Questions |
| --- | --- |
| **Data sensitivity** | Involves `RESTRICTED` IDs, auth secrets, sensitive free text, or derived inferences? |
| **Population/volume** | How many subjects, tenants, or records; possible bulk exports? |
| **Privilege/action** | Status-only webhook vs read/write/admin/export power? |
| **Purpose/secondary use** | Single operational flow vs analytics or model training reuse? |
| **Exposure lifetime** | Ephemeral transit vs backups, multi-year storage, and restores? |
| **Recipients/subprocessors** | Large support teams, guest links, nested vendors? |
| **Residency/transfers** | Do locations and remote access satisfy rules? |
| **Isolation & reversibility** | Effective tenant fences, masking, pseudonymization, key separation? |
| **Criticality/availability** | Would vendor failure halt operations, deletions, or restores? |
| **Evidence confidence** | Is proof verifiable, correctly scoped, fresh, and thorough? |

### Illustrative tiering model

| Tier | Typical relationship | Audit effort |
| --- | --- | --- |
| **LOW** | PII-free status webhook, narrow recipient, short TTL | Baseline security/privacy checks + payload validation. |
| **MODERATE** | SaaS ingesting contacts for narrow approved purpose | Questionnaire, config/field tests, retention/subprocessor checks. |
| **HIGH** | SaaS holding free-text tickets, attachments, multi-agent pools | Deep scope review, control testing, subprocessor/backup/incident/exit proof. |
| **CRITICAL** | Vendors touching raw IDs/secrets, bulk customer stores, or privileged roles | Governance/independent review, deep assurance, strict go-live & continuous gates. |

**Tier labels are examples only — never apply universal scores or fixed audit cycles across all industries.** Even a `LOW` integration with a **confirmed leak** demands incident response; a `HIGH` vendor isn't auto-rejected if justified controls and risks pass governance approval.

### Never let certifications cancel out over-sharing risk

Independent reports raise confidence over internal vendor controls, yet if your connector ships **full identity records unnecessarily**, vendor certs cannot undo over-sharing. **Mitigation often means shrinking emitted data rather than demanding more paperwork.**

## 12. Inherent risk, control effectiveness, and residual risk

**Inherent risk** reflects exposure before controls; **control effectiveness** weighs verified controls in practice; **residual risk** captures what remains afterward.

~~~text
Data-flow inherent risk:
  sensitive category + volume + allowed actions + recipient/copy spread

Controls and evidence:
  field projection + tenant isolation + scoped identity + encryption
  + data use/retention + subprocessor restrictions + monitoring

Residual risk assessment:
  risk after applying only controls with evidence for the current scope

Decision:
  APPROVE | APPROVE_WITH_CONDITIONS | RESTRICT | REJECT | SUSPEND
~~~

### Never confuse risk scores with legal permission

Likelihood × impact matrices guide prioritization, yet **never establish lawful authority to share**. Whenever purpose or processing grounds fail, **never approve flows because a numeric risk score looks low**. Treat mandatory go/no-go controls as hard blockers uncompensable by peripheral features.

### Example audit finding

An audit confirms IP allowlists, TLS, and encryption at rest, yet finds OAuth scopes holding **`read-all-contacts`** and an AI add-on reading transcripts beyond approved purposes. The sound decision is **`SUSPEND` free-text syncing or `RESTRICT` to ticket metadata** while fixing scopes and reviewing AI features — without having to condemn every legitimate use case wholesale.

## 13. Evidence taxonomy: assertion, configuration, observation, and independent reports

Different evidence types prove fundamentally different things. Record **claim, source, timeframe, scope, trust tier, validity, and limitations**.

| Evidence type | Example | What it proves well | Limitations |
| --- | --- | --- | --- |
| **Self-attestation** | Vendor questionnaire/letter | Official claims, owners, and commitments | May lack detail or independent testing. |
| **Contractual commitment** | DPA, data schedule, SOW | Binding legal obligations and rights | Does not prove runtime execution. |
| **Independent assurance** | SOC report, ISO audit/cert | Controls audited within scope/period | Carve-outs, exceptions, CUECs, and scope limits apply. |
| **Configuration evidence** | Settings screenshot / API export | Configuration state at capture time | May drift; proves config, not runtime enforcement. |
| **Technical tests** | Synthetic tenant/field export probes | Real behavior on tested paths/roles | Leaves vendor backups/internals unseen. |
| **Access/flow logs** | Connector events, delivery metadata | Observed actions, timings, recipients | Missing logs never guarantee zero access. |
| **Data inventory/lineage** | Vendor architecture & copy diagrams | Declared processing locations/flows | Can go stale or miss shadow copies. |
| **Deletion evidence** | Job results, provider letters, lifecycle logs | Scoped disposition step executed | Rarely proves every physical backup block wiped. |
| **Incident/postmortem** | Timelines, affected categories, fixes | Response maturity and remediation | May miss visibility or leave findings open. |

### Evidence grading by coverage

Tag claims individually as **`OBSERVED`, `INDEPENDENTLY_ASSESSED`, `VENDOR_ATTESTED`, `CONFIGURED_NOT_TESTED`, `NOT_VERIFIED`, or `UNSUPPORTED`**. Never report a vendor-attested claim as if your engineers directly inspected vendor servers.

### Exact scope beats thick PDFs

A cloud provider's data-center SOC report covers zero aspects of **third-party SaaS apps, customer misconfigurations, AI add-ons, contractor tools, or your buggy connector**. Map every claim directly to **service, environment, control owner, audit period, and covered datasets**.

## 14. Reading SOC/ISO and third-party assurance reports properly

**SOC 2 reports, ISO 27001 certificates/SoAs, and pentest summaries** assist reviews only when inspected closely for **scope, criteria, observation windows, exceptions, subservice orgs, and customer responsibilities (CUECs)**.

### Verification questions

1. Does the report cover the **exact vendor entity, product, service, region, and features** we use?
2. When did the period end? Are **bridge letters** or fresh audits current?
3. Are there **qualified opinions, deviations, exceptions, or management responses** needing mitigation?
4. Which **subservice organizations** are carved out vs inclusive?
5. Which **Complementary User Entity Controls (CUECs)** fall on our engineering team?
6. Do criteria cover **privacy, retention, encryption, and logical access**, or purely infrastructure availability?
7. Does it verify **per-customer record deletion**, payload limits, or tenant isolation on our exact connector?
8. Who may access the report? Do NDAs mandate locked-down evidence vaults?

### Never claim "ISO certified = full privacy compliance"

Certifications cover **management systems or defined controls inside bounded scopes**; they **never establish legal bases, field-level minimization, or absence of out-of-purpose vendor access**. Likewise, pentest summaries never replace DPA, retention, or offboarding reviews.

### Evidence freshness

Tie **`reviewDueAt` or `reviewTrigger`** to risk tiers and material events. A technically unexpired report turns stale the moment a vendor launches a new subprocessor or AI feature — review immediately rather than waiting for next year's audit cycle.

## 15. Contracts, DPAs, SOWs, and data processing schedules

Agreements must align **commercial scope with data-flow reality**. **DPAs** (where applicable) capture processing duties, while **SOWs/order forms** govern exact features, data categories, and business purposes.

### Alignment checks against live implementation

| Topic | Audit question |
| --- | --- |
| **Purpose/instructions** | Which tasks are authorized? Any secondary analytics/marketing/training rights? |
| **Categories/subjects** | Do contacts, IDs, tickets, payments, secrets, and free text match actual flows? |
| **Processing operations** | Ingest, store, export, analytics, support access, AI, backups, deletions? |
| **Technical/org measures** | IAM, encryption, segmentation, monitoring, vetting, vulnerability patching? |
| **Subprocessors** | Lists, change tracking, notice/objection/approval mechanisms? |
| **Locations/transfers** | Hosting, backup, remote support, and cross-border conditions? |
| **Retention/disposal** | End-of-purpose triggers, backup cycles, holds, return/delete options? |
| **Assistance** | Subject access/correction/erasure requests, audits, breach support? |
| **Incident reporting** | Channels, timelines, affected scopes, cooperation, evidence? |
| **Audit rights** | Evidence types, self-assessments, independent reports, authorized tests? |
| **Exit/portability** | Export formats, schemas, transition aid, residual copy erasure? |

### Never invent universal legal deadlines

Exact breach-notice hours, retention ceilings, or formal DPA/consent rules depend on **jurisdiction, role, contracts, regulators, and record classes**. Never hardcode arbitrary global day/hour thresholds without authoritative sign-off.

### Contracts claiming "de-identified data" require strict definitions

Vendors frequently seek rights over `"de-identified data"` for product analytics. Audits must demand **exact transformation methods, join risks, non-re-identification commitments, retention, usage limits, output reviews, and derivative controls** — never treat hashed or masked fields as automatically anonymous.

## 16. Subprocessors and onward transfers

Data flows through **subprocessors, cloud dependencies, remote support contractors, observability vendors, hosting layers, and AI providers**. Build **specific mappings for active enabled services/features**.

### Subprocessor register fields

- **PartyRef / legal entity, processing role, and service/feature**.
- **Exact data categories and dataset paths**, avoiding vague `"customer data"` labels.
- **Purposes, operations, and recipients**, including downstream onward hops where relevant.
- **Primary regions, backup sites, remote human access locations**, and restrictions.
- **Change notification/approval rules** per contract.
- **Control evidence and assurance validity** for the downstream party.
- **Retention/return/deletion capabilities** and inquiry owners.
- **Review dates/scopes**, impacted tenants, and opt-out/stop-sync workflows.

### New features spawn new recipients

Turning on generative ticket summaries inside an approved helpdesk routes **ticket text, attachments, and context** to external AI model providers distinct from core CRM hosts. Even with the same primary vendor, **data flows, recipients, retention, training, and logging** require fresh review — `"approved vendor"` never auto-approves AI add-ons.

### Remote support constitutes access too

Subprocessing extends beyond server locations. Overseas vendor staff may **remotely view or export** records; audit access paths, JIT controls, approvals, logs, and session boundaries wherever contracts permit.

## 17. Cross-border flows, residency, and remote access

**Data residency** describes storage placement; **cross-border processing** covers transmission, remote human views, backups, analytics, AI inference, and support diagnostics. Related, yet fundamentally distinct.

| Data path | What to verify | Risk |
| --- | --- | --- |
| **Primary storage** | Exact physical data center / cloud region | Violates approved region rules. |
| **Replicas/backups** | Secondary copy sites and DR regions | Unapproved regional copies. |
| **Telemetry** | Where traces, errors, and SDK logs land | Raw PII escapes to foreign observability. |
| **AI inference** | Model endpoint, provider storage/logging | Prompts/attachments leave approved scope. |
| **Support personnel** | Geographic location of remote staff | Access location diverges from storage region. |
| **Exports/downloads** | Where vendor/client users download files | File downloads bypass region locks. |
| **CDN/edge** | Where personalized responses cache | Sensitive edges leak across regions. |

**Never declare residency compliant simply because a dashboard displays `"EU/Asia hosting."`** Verify categories, operations, backups, remote access, and legal/contract restrictions with authorized owners — no single global cross-border rule applies everywhere.

## 18. IAM, OAuth scopes, SSO, and vendor human access

Vendor audits evaluate **effective privileges**, not marketing descriptions of UI roles. High-risk rights include **`read-all`, bulk exports, user impersonation, user admin, share-link creation, subprocessor grants, integration setup, and delete/restore**.

### Controls to audit

| Control | Audit question |
| --- | --- |
| **SSO/MFA** | How do staff/vendor accounts authenticate? Are break-glass and service accounts covered? |
| **Least privilege** | Are connector scopes and RBAC bound to fields/records/actions rather than full workspaces? |
| **Tenant isolation** | Do scoped tests confirm one tenant/staff member cannot read another tenant? |
| **Provisioning/deprovisioning** | Are leavers and role-changers revoked promptly? |
| **JIT elevation** | Do privileged reads carry approvals, TTLs, and full audit trails? |
| **OAuth token security** | Where live tokens reside, how are they rotated/revoked, and kept out of logs? |
| **API credentials** | Dedicated service accounts, clear owners, no shared keys, tight scopes/rotation? |
| **Guest/external sharing** | External invites, public links, and export/download guards? |
| **Support access** | Are vendor engineers strictly governed when inspecting customer workspaces on tickets? |
| **Audit trails** | Do events log actor, action, resource, timestamp, and decision without raw PII? |

### Joint isolation verification example

Using **synthetic Tenants A/B** and an authorized test role, verify Role A reads solely Ticket A, fails bulk contact exports, cannot open out-of-scope sensitive attachments, and loses all API access post-revocation. **Never touch live tenant data to test isolation** whenever synthetics work.

### Customer-side misconfigurations bypass vendor controls

Even if a vendor ships granular RBAC, a customer admin handing out wildcard scopes re-exposes everything. Audit **complementary customer controls** owned internally rather than blaming vendors for customer configuration drift.

## 19. Encryption, keys, and limits of "data encrypted"

Transit and storage encryption reduce specific threats yet never guarantee **that only authorized recipients and purposes read plaintext**. Audits ask **where plaintext exists, who holds decrypt rights, which keys protect it, whether copies/logs share equivalent safeguards, and how deletion works**.

### Distinguishing cryptographic models

| Model | Required evidence | Limitation |
| --- | --- | --- |
| **TLS transport** | Approved endpoints, protocols, configs, transport tests | Vendor sees plaintext immediately post-TLS termination. |
| **Storage/volume encryption** | Service coverage, key access, backup encryption | Application roles read plaintext normally. |
| **Database TDE** | Storage-layer controls, scope, restore keys | Queries, logs, and exports emit plaintext. |
| **Field-level encryption** | Specific columns/paths, pre-send encryption, key custody | Authorized decryptors read plaintext. |
| **Envelope encryption / KMS** | DEK/KEK design, key ownership, rotation, grant scopes | Shared keys create blast-radius and erasure dependencies. |
| **Client-side encryption** | Decryption boundary, metadata/keys, feature trade-offs | Vendors may still view metadata or client-decrypted outputs. |
| **Pseudonymization/tokenization** | Mapping/key vaults, reversibility, recipient access | Linkability and mapping lifecycles still need protection. |

### Probing "BYOK/CMEK" claims

Customer-managed keys bolster grant governance without guaranteeing **end-to-end confidentiality or erasure-via-revocation**. Audit **plaintext ingestion, search indexes, backups, fallback keys, service grants, restores/cold storage, and support tools**. Destroying a shared key to erase one person destroys valid records of others.

### Encryption never lowers underlying field sensitivity

Encrypted `contactEmail` retains source category `CONTACT`. Whenever vendor APIs decrypt it back into readable form, sensitivity never drops. If sending hashed emails for matching, assess **dictionary/linkage exposure and secondary reuse** — never call hashes anonymous.

## 20. Minimize first: masking, tokenization, and scoped projections

Often the strongest safeguard is **omitting the field**. If Support SaaS needs order status, omit `contactPhone` upfront instead of passing it and masking in the UI. Apply **narrow source projections before egress**, reserving masking/tokenization where substitutes are genuinely required.

| Option | When appropriate | What to verify |
| --- | --- | --- |
| **Field omission** | Vendor does not need the field | Server allowlists; absent from logs, headers, exports. |
| **Row/tenant scoping** | Vendor handles assigned records/tenants only | Trusted identities, authz filters; reject client-asserted scopes. |
| **Precision reduction** | BI needs coarse region or time buckets only | Small-cohort inference and differencing queries. |
| **Static masking** | QA/analytics copies need no raw values | Residual PII inside free text, JSON, attachments, histories? |
| **Dynamic masking** | Vendor roles need partial signals only | Can raw tables, exports, or admin paths bypass masks? |
| **Tokenization / contact relay** | Vendor triggers notices or correlates within scope | Vault security, TTLs, blocking cross-purpose re-linking. |
| **Aggregation** | Dashboards and trends | Unique cells, differencing, auxiliary linkability. |
| **Synthetic substitution** | PoCs, QA, demos, audit probes | Zero real customer records or live credentials. |

### Verify egress using actual output inspection

Inject **inert synthetic canary values** into prohibited fields, execute approved connector flows, and inspect **serialized gateway payloads, vendor receipts, and permitted storage views**. Checking DTO code alone misses SaaS SDK metadata auto-capture or raw-entity fallbacks.

### Before every change

Adding fields to origin tables or enabling new webhooks triggers **schema drift**. Require audits over **new JSON paths, classifications, recipient necessity, API permissions, contract versions, and tests** — banning `SELECT *` or blind full-entity dumps.

## 21. Vendor application security and isolation controls

Even minimized data flows still require defense against **unauthorized reads, broken tenant boundaries, over-exports, integration flaws, weak sessions, and malware/ransomware**.

### Core control groups

| Group | Evidence to review |
| --- | --- |
| **Secure development** | SDLC reviews/tests, dependency governance, flaw remediation within scope. |
| **Vulnerability management** | Triage SLAs, ownership, risk-aligned remediation/exceptions — not just `"scans enabled"`. |
| **Application authorization** | Object, field, tenant, and action-level checks. |
| **Session/token security** | MFA/SSO, rotation, revocation, short TTLs, log sanitization. |
| **Configuration hardening** | External sharing, public links, default AI analytics, export toggles. |
| **Network exposure** | API gateways, origin/egress allowlists, private connectivity where available. |
| **Segmentation** | Data plane, tenant, prod/non-prod isolation, privileged admin boundaries. |
| **Change management** | Reviewed approvals and rollbacks for feature and config shifts. |
| **Penetration testing** | Scoped reports, audit dates, critical findings, retests (authorized tests only). |
| **Data-plane auditing** | Read/export/delete/privilege events with integrity, access ACLs, and retention. |

### Never equate "zero known vulnerabilities" with full safety

A vendor holding a clean web-UI pentest may still leave **API exports, legacy migrations, media processors, or connector OAuth flows** out of scope. Document scope gaps and run authorized checks along actual integration paths.

## 22. Vendor logging, telemetry, support diagnostics, and hidden sinks

Vendor telemetry stores **request/response bodies, query params, bearer tokens, screenshots, traces, ticket notes, AI prompts, and object versions** — often inside separate infrastructures with independent retention.

| Source | Audit questions |
| --- | --- |
| **API gateway access logs** | Capture URL params, emails, or tokens? Full header/body logging enabled? |
| **Application error logs** | Do exceptions dump raw payloads or ORM bind variables? |
| **APM / tracing** | Do span attributes record `customerRef`, phones, or SQL? Which third party hosts them? |
| **Support diagnostics** | Can agents dump live workspaces or raw screenshots? |
| **Search indexes** | How do support notes/attachments index and expire? |
| **AI telemetry** | Are prompts, tool outputs, and responses logged, shared, or trained on? |
| **Retries / DLQs** | Where do failed payloads and historical retries sit? |
| **Audit event stores** | Record action metadata only or full before/after snapshots? |
| **Client/SDK telemetry** | Do web/mobile SDKs auto-emit device IDs or URLs? |

### Use synthetic canaries for technical verification

Push **inert synthetic marker strings** safely through scoped test flows, then inspect permitted logs or query the vendor on which sinks captured the markers — ensuring zero real emails, SMS, or payments fire. Where vendor raw logs stay hidden, document **`vendor attestation + limitations`** without unauthorized probing.

### Audit logs are not exempt from minimization

Legitimate audits require integrity and traceability while staying **minimal in content, tightly permissioned, retention-bound per record class, and free of needless raw PII**. Never dump full payloads forever under `"security logging."`

## 23. Storage copies: primary, search, caches, exports, snapshots, and backups

Updates or deletes inside a SaaS primary database leave **search indexes, event archives, cold backups, user CSV exports, and subprocessor stores** untouched unless coordinated. Audits require mapping every layer.

### Per-asset inspection questions

| Asset | Copy & classification questions |
| --- | --- |
| **Primary DB** | Stored records/fields, tenant isolation, encryption, ACLs? |
| **Object/attachment stores** | Raw files, thumbnails, OCR text, metadata, object versions? |
| **Search/vector indexes** | Derived text/embeddings, ACLs, erasure/reindexing behavior? |
| **Caches / CDNs** | Personalized payloads, private/shared keys, cache invalidation? |
| **CSV/report exports** | Exportable fields, staged file TTLs, downstream recipients? |
| **Snapshots/replicas** | Regions, restore ACLs, backup TTLs, key scope, current labels? |
| **WAL/PITR/log segments** | How long deleted/corrected histories remain recoverable? |
| **Message queues / DLQs** | Replay windows, stored versions, tenant-scoped retention? |
| **Third-party integrations** | Downstream storage, logs, processing, and exit handling? |

### Unmapped copy tiers are audit findings

Do not audit retention solely on the primary table. If AI summaries or attachment previews lack lifecycle mapping, log **`COPY_INVENTORY_INCOMPLETE`**. Where vendors lack physical backup erasure proof, document **backup expiry windows, restore-suppression gates, and evidence limits**.

## 24. Retention: purposes, record classes, triggers, and legal holds

No single universal retention window fits every category. **Classification dictates protection tier**, while **retention policies** bind **record classes, approved purposes, triggers, legal duties, and valid holds**.

### What audits must check

1. **Purpose / record class:** tickets, transactions, delivery proof, billing logs, and security events follow distinct schedules.
2. **Start/stop triggers:** account close, ticket resolved, contract end, case closure, subject erasure request.
3. **Policy version alignment:** matching configured rules to exact datasets, tenants, and regions.
4. **Tiered storage:** hot primaries, archives, backups, diagnostics, and subprocessors.
5. **Valid holds:** record/case scope, authority, rationale, review/expiry — blocking indefinite tenant-wide holds.
6. **Deletion mechanics:** logical delete, hard purge, snapshot aging, or key destruction where valid.
7. **Restore handling:** preventing erased records from re-serving post-restore.
8. **Evidence:** job outcomes, readback samples, attestations, and outstanding copy backlogs.

### "Retain 30 days" rarely covers all layers equally

When active tickets purge while **backups outlive them and logs differ**, vendors must document **layer-by-layer retention scopes** and restore behavior. Never accept `"deleted in 30 days"` without checking which layers it governs — nor invent static statutory timelines.

## 25. Deletion, correction, access requests, and subject lifecycles

Organizations must handle valid **access, correction, deletion/restriction, or portability** requests extending into vendor stores. Audits evaluate live vendor capabilities per **record class and stored payload** instead of trusting a UI Delete button.

| Operation | Expected capability | Failure mode |
| --- | --- | --- |
| **Record discovery** | Query subjects via trusted scoped IDs | Vendor lacks indexes or requires full dumps to search. |
| **Corrections** | Propagate updates cleanly to primary and derived stores | Stale values linger in search, AI summaries, or caches. |
| **Deletion / restriction** | Act on active policies across permitted copies | Soft-deletes stay exposed to search indexing or training. |
| **Hold preservation** | Pause wipes strictly inside valid scoped holds | Blanket holds freeze entire tenants forever. |
| **Subprocessor cascade** | Route scoped instructions downstream accurately | Subprocessor lacks APIs or refuses requests. |
| **Outcome proof** | Task/copy/version/timestamp-bound evidence | `"Done"` omits scope details. |
| **Restore reconciliation** | Reapply current restrictions before serving | Stale backups resurrect deleted/corrected values. |

### Avoid sharing extra identifiers just to delete

Prefer **opaque `subjectRef`** lookups or internally managed mappings rather than sending identity documents just to erase one support ticket when narrow keys suffice. Keep lookup mappings themselves classified and locked down.

### Capability != authorization

Holding a vendor `deleteAll` API never grants permission to wipe legally held histories; conversely, lacking granular subject deletion may disqualify a **service or feature at onboarding**.

## 26. Backups and restores: auditing recovery access and resurrection risk

Checking `"backups encrypted?"` and `"RPO/RTO"` leaves major blind spots: restoring old snapshots brings back **corrected PII, deleted users, and stale labels/permissions**.

### Auditing restore workflows

~~~text
Proposed restore
  -> Approve purpose, source backup/restore point and roles
  -> Classify backup content at capture time
  -> Restore into isolated/private environment
  -> Apply current deletion/correction/hold and label decisions
  -> Re-evaluate IAM, tenant access, keys, external sync and logging
  -> Verify no protected records are served/exported unexpectedly
  -> Record restore copy, owner, TTL and disposition
  -> Only then enable intended service or test access
~~~

### Evidence required

Review **procedures, DR/tabletop drill summaries, scoped execution logs, key policies, backup TTLs, and reconciliation steps**. Never demand production customer datasets to prove DR works — validate with **synthetic deletion markers and multi-tenant A/B fixtures** instead.

### RPO/RTO vs privacy compliance

Meeting tight availability SLAs fails an audit if quick restores leak Tenant B data or serve wiped production PII live.

## 27. Incident notifications, containment, and vendor cooperation

Audits probe how vendors detect and handle **unauthorized reads, mis-exports, misconfigurations, leaked secrets, cross-tenant leaks, wrong-region transfers, and subprocessor breaches**.

### Key questions

| Area | Questions |
| --- | --- |
| **Detection coverage** | Which controls alert on anomalous reads, bulk exports, or egress spikes? |
| **Escalation ownership** | Who notifies whom, via which channels, under what contract terms? |
| **Affected data scope** | Can the vendor pinpoint categories, subjects, tenants, records, regions, features, and windows? |
| **Containment** | Fast OAuth revocations, feature/export kills, destination blocks, key rotations? |
| **Forensics** | Actor/action/timestamp/copy evidence without duplicating raw PII? |
| **Subprocessor cooperation** | Do downstream breaches flow cleanly to the vendor and onward to you? |
| **Remediation** | Root-cause fixes, regression tests, monitoring hardening? |
| **Customer assistance** | Supplies facts required for statutory/contractual breach notices? |
| **Post-incident review** | Triggers reassessment of risk tiers and feature approvals? |

### Never fabricate notification timelines

Breach notice windows depend on law and contracts. Audits reference exact **contractual commitment refs and statutory authority refs** — never asserting uniform deadlines across all vendors.

### Scrutiny over "no breach occurred" claims

Missing logs or checks confined to primary DBs mean `"no incident spotted"` applies strictly within **that observability scope**. Never mistake **absence of evidence for evidence of absence**.

## 28. Availability, continuity, and vendor concentration risk

Vendor audits also address **processing outages, blocked deletion/correction workflows, single-vendor concentration, and vendor insolvency/exit** — while prohibiting privacy bypasses during emergencies.

| Risk | Audit questions |
| --- | --- |
| **Outages** | Do queues/logs buffer raw customer payloads unsafely during downtime? |
| **Disaster recovery** | Where restore targets spin up, who approves, and do extra copies persist? |
| **Concentration** | How many critical apps rely on one shared vendor/subprocessor? |
| **Insolvency / exit** | Usable export schemas, key custody recovery, clean revocation, deletion support? |
| **Data portability** | APIs/dictionaries returning exact authorized fields/records cleanly? |
| **Backlog recovery** | Do delayed deletion/correction queues execute accurately post-recovery? |
| **Ransomware** | Immutable backups, tested isolated restores, robust key protections? |
| **Feature sunsetting** | Governed data disposition whenever SaaS features retire? |

### Business continuity never suspends privacy

Spinning up an **emergency fallback vendor** creates a **new external recipient**. Never dump full customer DBs into emergency replacements unreviewed — pre-design **minimal contingency data contracts** before crises hit.

## 29. Offboarding audits: revocation, data return, deletion, and reconciliation

**Plan exits prior to go-live.** Vendors offering only tenant-wide exports without selective erasure may fail business fit before signing contracts.

### Offboarding checklist

| Step | Expected evidence |
| --- | --- |
| **Freeze writes/syncs** | Scoped integrations halted; zero fresh copies spawned. |
| **Data return/export** | Approved fields, schemas, integrity checks, owners, verified targets. |
| **Successor transition** | Separate purpose/recipient audit completed for incoming vendor. |
| **Revoke machine access** | OAuth tokens/keys, webhooks, SSO/SCIM apps, service principals disabled. |
| **Revoke human access** | Guests, vendor agents, impersonation, and remote support sessions terminated. |
| **Delete primaries** | Verifiable job outcomes scoped by object/dataset/tenant/case. |
| **Purge derived copies** | Search/AI caches, summaries, attachments, exports, replay queues, DLQs addressed. |
| **Handle backup lifecycles** | Expiry windows, restore suppression controls, lifecycle proof tracked. |
| **Manage valid holds** | Scoped authorities, review dates, strict access isolation preserved. |
| **Subprocessor disposition** | Downstream delete/return receipts gathered within contract bounds. |
| **Post-exit access verification** | Synthetic credential/role probes confirm APIs deny and exports stopped. |
| **Close audit dossier** | Residual unknowns, attestations, and risk sign-offs archived cleanly. |

### "Connection revoked" != "data deleted"

Disabling OAuth blocks **future reads**, leaving previously synced tables, backups, exports, and subprocessor copies intact. Track full **return, retention, backup/restore, offline files, and downstream chains** rather than closing exits upon disconnect.

### Graded exit evidence

Record exact per-layer states: **`PRIMARY_PURGED_VERIFIED`, `SEARCH_INDEX_REINDEXED`, `EXPORTS_DISPOSITION_PENDING`, `BACKUPS_EXPIRE_PER_POLICY`, `SUBPROCESSOR_ATTESTED`, `UNKNOWN_COPIES`**. Never paraphrase a vendor attestation letter as `"every physical storage block wiped clean."`

## 30. Vendor access across dev, support, QA, and sandboxes

Vendors maintain **sandboxes, demo tenants, QA tools, and preview workspaces** — frequently with looser controls, verbose debug logging, and prolonged retention.

### Key hazards

| Practice | Risk | Control |
| --- | --- | --- |
| Cloning production CRM to SaaS sandbox | Exposes raw PII in weaker tiers | Use synthetics or vetted masks; ban raw prod clones. |
| Enabling HTTP recording in support mode | Captures tokens/PII in traces | Use synthetic test fixtures, redaction, evidence reviews. |
| Attaching customer screenshots to bugs | Leaks live PII into vendor trackers | Reproduce synthetically; strip metadata/media. |
| Testing live tickets in AI eval sandboxes | Routes real PII to external models | Strict input minimization, approvals, retention bounds. |
| Load testing with live contacts | Fires real emails/SMS/charges | Dedicated test domains, inert sinks, egress locks. |
| Leaving data post-trial expiry | Data lingers past trial end | Enforce trial expiry and cleanup gates. |

### Never grant "demo exceptions"

Viewers record demos and save exports. Rely strictly on **verified synthetic data** or thoroughly vetted safe outputs rather than `"it's only up for five minutes."`

## 31. Vendor AI features and secondary data flows

Vendors embed AI for **ticket summaries, recommendations, semantic search, fraud scoring, document triage, and chatbots**. Audits must trace **prompts, RAG contexts, attachments, embeddings, outputs, and telemetry**.

### AI audit questions

1. **Feature state:** Enabled by default, opt-in, per tenant, or per user?
2. **Data categories:** Which exact fields enter prompts, tool calls, and retrieved chunks?
3. **Purposes and reuse:** Any product-improvement, analytics, or training reuse under live terms/settings?
4. **Recipients:** Model providers, vector DBs, eval tools, human moderators, subprocessors?
5. **Storage:** Where do prompts, outputs, embeddings, caches, feedback, and traces sit, and for how long?
6. **Field/tenant ACLs:** Does retrieval filter by source labels and user permissions *before* hitting the model?
7. **Model outputs:** Can summaries re-expose extracted PII or ID-document details?
8. **Deletions:** When tickets erase or update, how do vector indexes, caches, and summaries update?
9. **Residency:** From which regions run inference endpoints and remote support?
10. **Verification:** Can authorized teams verify behavior via synthetic canaries and tenant isolation checks?

### Prompt instructions never replace data minimization

Telling an LLM `"never leak PII"` does not stop excess fields from **leaving to the model provider**. Where tasks need ticket categories, build **narrow input projections** stripping contacts and IDs upfront, and classify generated summaries whenever sensitive links remain.

### Never generalize policies across AI vendor brands

Retention and training rules shift across **SKUs, enterprise plans, deployments, regions, and contract addenda**. Verify settings and versioned evidence against the **exact running service** rather than trusting brand reputations.

## 32. Data-flow-driven vendor questionnaires (beyond Yes/No)

Effective questionnaires anchor every prompt to **claims, evidence types, control owners, and exact datasets/use cases** rather than bare checkboxes like `"Do you encrypt customer data?"`

| Domain | Questions demanding explanations + evidence |
| --- | --- |
| **Inventory** | Exact fields, categories, subjects, tenants, and datasets ingested? |
| **Purposes** | Exact purpose per flow; how are secondary uses disabled or denied? |
| **Onward sharing** | Exact subprocessors, API recipients, and enabled features? |
| **Access** | Human/workload controls: RBAC, JIT, tenant/object/field/export bounds? |
| **Encryption** | Where does plaintext appear; who decrypts; backup, support, and KMS rights? |
| **Masking** | Supports minimal projections and pre-ingestion dropping? |
| **Locations** | Primary stores, replicas, backups, telemetry, AI inference, remote support sites? |
| **Retention** | Which stores retain per trigger; explicit TTLs on raw logs and exports? |
| **Deletion** | Field/record/subject deletion granularity, cascade, backup suppression, proof? |
| **Corrections** | Do source edits invalidate or update derived stores/indexes cleanly? |
| **Logging** | Are bodies, bearer tokens, ticket notes, or PII captured in error/AI traces? |
| **Admin/support** | Session approvals, log coverage, offboarding speed, breach access? |
| **Incidents** | Detection, breach timelines, affected-scope forensics, cooperation? |
| **BCP/DR** | Do restores enforce current tenants, erasures, and access grants? |
| **Security testing** | Report scope, periods, exceptions, remediation timelines, CUECs? |
| **Changes** | Advance notices for subprocessors, regions, AI add-ons, retention shifts? |
| **Exit** | Export schemas, revocation speed, copy disposal, attestation limits? |

### Mandatory follow-ups on "Yes" answers

If a vendor replies `"Yes, we delete data,"` probe **which categories, which stores, triggers, contractual SLAs/exceptions, restore safeguards, and exact proof provided**. Never mark `PASS` while scope stays murky.

### Handling vendors withholding sensitive internals

Reluctance to publish raw internals often reflects legitimate confidentiality rather than malice. Leverage **redacted reports, supervised viewing rooms, independent attestations, or contractual audit rights**. Still, whenever essential controls lack any verification tier, flag **`UNVERIFIED`** with formal risk treatment instead of dropping the finding.

## 33. Audit test plans: verifying safely with synthetics and authorization

For pipelines under buyer control, exercise **test identities, synthetic records, and approved sandboxes** to test **live egress and recipient behavior**.

### Illustrative test plan

| Test | Setup | Expected outcome |
| --- | --- | --- |
| **Field minimization** | Synthetic ticket carrying fake `identityDocumentRef` and `contactPhone` | Only approved fields emit; banned fields absent from serialized wire JSON. |
| **Tenant isolation** | Sandboxes for Tenant A/B with scoped roles | Role A blocked from reading, searching, or exporting B. |
| **OAuth scopes** | Token scoped purely to status sync | Blocked from bulk contact or attachment endpoints. |
| **Export limits** | Support role attempts full tenant CSV dump | Denied or routed through approved export gate with metadata logs. |
| **Revocation** | Revoke service token / agent account | Subsequent API reads/exports fail per revocation policy. |
| **Retention rules** | Trigger synthetic ticket expiry | Primary/search/cache honor scope; backups match policy. |
| **Deletion** | Delete synthetic subject/case | Unretrievable across primary, index, and views post-reconciliation. |
| **Restore test** | Stale synthetic snapshot carrying deleted record | Current deletions/holds reapply prior to serving. |
| **AI feature gates** | Synthetic prompt/attachment canary | Banned fields stripped pre-egress; telemetry honors feature bounds. |
| **Logging sinks** | Send inert synthetic token marker | Absent across prohibited observable log sinks. |
| **Residency** | Check live regional config and routing | Flows hit approved destinations only. |
| **Webhook replays** | Re-emit legacy v1 payload carrying deprecated fields | Replay gate strips banned fields. |

**Never probe foreign vendor tenants, brute-force endpoints, or inject real customer data.** Where vendor interiors stay off-limits, rely strictly on scoped attestations and document boundaries clearly — audits stay strictly inside written test authorizations.

## 34. Managing findings: severity, owners, mitigations, and expiries

Findings must pinpoint **concrete gaps between required controls and live evidence** inside audit scope — never vague complaints like `"vendor feels risky."`

~~~text
finding:
  findingRef: VENDOR-FINDING-OPAQUE-042
  controlRef: DATA_EGRESS_FIELD_PROJECTION
  vendorServiceRef: SUPPORT_TICKETING_CONNECTOR@3
  affectedDataCategoryRefs: [CONTACT, SUPPORT_FREE_TEXT]
  observedProblem: FULL_CUSTOMER_OBJECT_EXPORTED
  evidenceRefs: [synthetic-egress-test-opaque-12]
  severityRef: HIGH_BY_APPROVED_RISK_CRITERIA
  mitigation:
    action: REPLACE_FULL_ENTITY_WITH_ALLOWLIST
    actionOwnerRef: integration-owner
    duePolicyRef: RISK_ACCEPTED_REMEDIATION_WINDOW
  interimControls:
    - DISABLE_UNAPPROVED_FREE_TEXT_SYNC
    - RESTRICT_VENDOR_OAUTH_SCOPE
  closureCriteria:
    - EXACT_OUTPUT_FIELDSET_PASS
    - NO_UNAPPROVED_RECIPIENT_FOUND
    - RETENTION_COPY_LINEAGE_REVIEWED
  status: IN_REMEDIATION
~~~

### Severity requires rationale

Rate `HIGH` or `CRITICAL` from **categories, volume, reach, likelihood, impact, exploitability, and business context** — never static spreadsheet lookups. Findings exposing **unapproved purposes** can trigger immediate `NO-GO` blockers regardless of score.

### Bound every exception by scope and expiry

Avoid `"accept all vendor risk for 1 year."` Bind exceptions strictly to **vendor/service/feature, categories, actions, recipients, accountable owner, compensating controls, expiry/review triggers, and authorized sign-off**, forcing fresh reassessment rather than silent auto-renewals.

### Close strictly on fresh proof

A vendor email saying `"fixed"` triggers verification — closure requires **updated config checks, re-tests, or fresh attestations** matching severity. Never close findings purely because ticket statuses changed.

## 35. Evidence manifest JSON: binding claims to scope and sources

Replace flat `vendor-audit-passed.pdf` files with **versioned manifests tying audit scope, control claims, evidence, and limits together**. Below illustrates a synthetic support SaaS audit using placeholder refs and dates.

~~~json
{
  "auditRef": "vendor-audit-opaque-0042",
  "auditVersion": "2",
  "auditedAt": "2026-11-30T10:00:00Z",
  "vendorRef": "support-saas-example",
  "vendorServiceRef": "ticketing-workspace",
  "integrationRef": "support-ticket-sync@3",
  "dataOwnerRef": "customer-support-data-owner",
  "auditOwnerRef": "vendor-security-auditor",
  "policyRef": "VENDOR_DATA_AUDIT@3",
  "dataFlowScope": {
    "sourceDatasetRefs": ["support_ticket", "customer_contact_projection"],
    "sourceSchemaVersionRef": "support-data-contract@8",
    "purposeRefs": ["CUSTOMER_SUPPORT"],
    "approvedCategories": ["CONTACT_RELAY", "TICKET_METADATA", "SUPPORT_FREE_TEXT"],
    "excludedCategories": ["ID_DOCUMENT", "PAYMENT_SECRET", "UNNECESSARY_PROFILE"],
    "approvedRecipientRefs": ["vendor-primary-workspace"],
    "approvedSubprocessorRefs": ["subprocessor-opaque-1"],
    "regionPolicyRef": "DATA_REGION_REQUIREMENTS@4",
    "retentionPolicyRef": "SUPPORT_RECORD_LIFECYCLE@3"
  },
  "evidence": [
    {
      "evidenceRef": "contract-dpa-opaque-14",
      "claimRef": "PROCESS_ONLY_APPROVED_PURPOSES",
      "type": "CONTRACTUAL_COMMITMENT",
      "coverageRef": "support-saas-ticketing-scope",
      "assurance": "CONTRACT_REVIEWED",
      "validity": "CURRENT_CONTRACT_VERSION",
      "limitations": ["DOES_NOT_PROVE_RUNTIME_BEHAVIOR"]
    },
    {
      "evidenceRef": "connector-egress-test-opaque-27",
      "claimRef": "FIELD_ALLOWLIST_ENFORCED",
      "type": "SYNTHETIC_TECHNICAL_TEST",
      "coverageRef": "ticket-create-and-update-api",
      "assurance": "OBSERVED_IN_SCOPED_TEST",
      "limitations": ["DOES_NOT_COVER_VENDOR_INTERNAL_BACKUPS"]
    },
    {
      "evidenceRef": "vendor-backup-letter-opaque-31",
      "claimRef": "BACKUP_RETENTION_AND_PURGE",
      "type": "VENDOR_ATTESTATION",
      "coverageRef": "vendor-declared-backup-systems",
      "assurance": "VENDOR_ATTESTED",
      "limitations": ["PHYSICAL_COPY_DISPOSITION_NOT_INDEPENDENTLY_VERIFIED"]
    }
  ],
  "findings": [
    {
      "findingRef": "finding-opaque-8",
      "controlRef": "AI_FEATURE_SUBPROCESSOR_SCOPE",
      "state": "RESTRICTED_PENDING_EVIDENCE",
      "severityRef": "HIGH",
      "actionOwnerRef": "vendor-integration-owner",
      "effectiveRestriction": "DISABLE_RAW_TICKET_AI_SYNC"
    }
  ],
  "decision": {
    "status": "APPROVE_WITH_CONDITIONS",
    "allowedActions": ["CREATE_MINIMAL_TICKET", "UPDATE_TICKET_STATUS"],
    "restrictedActions": ["AI_PROCESS_RAW_TICKET", "BULK_CONTACT_EXPORT"],
    "decisionOwnerRef": "authorized-vendor-risk-acceptor",
    "conditionsRef": "vendor-conditions-opaque-6",
    "reviewTriggerRefs": ["new-subprocessor", "schema-change", "retention-policy-change"]
  },
  "copyLineageRef": "vendor-copy-graph-opaque-20",
  "unverifiedScopeRefs": ["vendor-cold-backup-physical-erasure"],
  "nextReviewPolicyRef": "RISK_BASED_REASSESSMENT"
}
~~~

### Keep live sensitive data out of manifests

Manifests store **metadata refs** — never API secrets, PII samples, raw audit PDFs, or signed URLs. Store vendor confidential assurance reports inside **ACL-governed vaults** matching contract redistribution bounds rather than attaching them to public pull requests.

### Why document explicit limitations?

`"Field allowlist enforced"` observed on an API test leaves **vendor AI pipelines, manual CSV exports, backups, and telemetry** unverified. Stating limits anchors approvals accurately to **real evidence coverage**.

## 36. Policy-as-data YAML: Vendor data audit baseline

This conceptual model guides **governance registries and release gates** — never drop-in config for cloud IAM, SaaS platforms, or Java runtimes. Enforcement relies on **contracts, connector configs, API projections, catalogs, CI suites, and reviewer controls**.

~~~yaml
vendorDataAuditPolicy:
  policyId: VENDOR_DATA_AUDIT
  version: "3.0"
  approvalState: APPROVED
  vendorRiskOwnerRole: vendor_risk_manager
  dataOwnerRole: dataset_owner
  legalPrivacyReviewerRole: privacy_legal
  integrationSecurityReviewerRole: appsec_engineer
  riskAcceptorRole: authorized_risk_acceptor
  classificationRegistryRef: TRUSTED_DATA_LABELS
  purposeRegistryRef: APPROVED_PROCESSING_PURPOSES
  vendorRegistryRef: AUTHORITATIVE_VENDORS
  contractRegistryRef: APPROVED_VENDOR_CONTRACTS

  dataFlowInventory:
    requireVendorServiceAndFeatureIdentity: true
    requireSourceDatasetAndFieldCategories: true
    requirePurposeActionAndRecipient: true
    requireTenantAndSubjectScope: true
    requireApprovedDataLocationPolicy: true
    requirePrimaryDerivedAndBackupCopyMap: true
    unknownRecipientsAction: RESTRICT_AND_REVIEW
    unknownSourceLabelAction: RESTRICT_AND_REVIEW

  minimization:
    requireFieldNecessityByRecipient: true
    enforceSourceSideProjectionWhenFeasible: true
    prohibitUnreviewedSelectAllOrFullEntityEgress: true
    reviewNestedJsonFreeTextAndAttachments: true
    reviewLinkabilityOfPseudonymousIdentifiers: true
    requireExportPurposeSeparateFromRead: true
    prohibitRawIdentityAndSecretsInDefaultConnector: true

  vendorControls:
    requireEvidenceForScopedLeastPrivilege: true
    requireEffectiveTenantIsolationReview: true
    requireTransportAndAtRestProtectionReview: true
    requireKeyCustodyAndDecryptAccessReview: true
    requireAuditLogMinimizationAndAccessReview: true
    requireIncidentAndCustomerAssistanceProcess: true
    requireBackupRestoreAndDeletionReview: true
    requireSubprocessorAndRemoteAccessMap: true
    requireSourceCorrectionPropagationPlan: true
    requireVendorExitAndDataPortabilityPlan: true

  assurance:
    distinguishAssertionFromObservedEvidence: true
    bindEvidenceToServiceRegionFeatureAndPeriod: true
    requireExceptionsAndScopeLimitations: true
    requireOwnerForEveryCriticalControl: true
    requireReviewOfStaleEvidenceOnMaterialChange: true
    prohibitAutomaticPassFromCertificationAlone: true
    prohibitVerifiedDeletionClaimFromLetterAlone: true

  integrationTests:
    requireSyntheticEndToEndDataFlow: true
    requireForbiddenFieldPayloadTest: true
    requireCrossTenantNegativeTestWhereApplicable: true
    requireOAuthScopeAndRevocationChecks: true
    requireExportAndGuestSharingReview: true
    requireApprovedAIAndSubprocessorFeatureFlags: true
    requireNoUnapprovedRawPayloadLogging: true
    requireCopyLineageAndRetentionEvidence: true

  decisions:
    states:
      - APPROVE
      - APPROVE_WITH_CONDITIONS
      - RESTRICT
      - REJECT
      - SUSPEND
    criticalFailureAction: BLOCK_UNAPPROVED_EGRESS
    conditionsRequireEnforcedActionScope: true
    residualRiskAcceptanceRequiresAuthorizedRole: true
    requireFindingOwnerAndClosureEvidence: true
    exceptionsRequireScopeReasonReviewAndExpiry: true

  monitoring:
    monitorNewFieldAndConnectorScope: true
    monitorNewSubprocessorOrAIFeature: true
    monitorVendorIncidentAndControlDeviation: true
    monitorRegionOrRetentionChanges: true
    monitorUnauthorizedExportOrGuestAccess: true
    monitorDueAssuranceEvidenceRefresh: true
    monitorDeletionAndExitBacklog: true

  lifecycle:
    requireRecordClassPurposeAndRetentionRef: true
    requireScopedValidHoldReview: true
    requireDataReturnAndAccessRevocationOnExit: true
    requireDeletionAndRestoreSuppressionReview: true
    trackVendorAndSubprocessorCopies: true
    requireHonestAttestationVsVerificationStatus: true

  reassessmentTriggers:
    - new_sensitive_data_category
    - new_processing_purpose_or_recipient
    - new_subprocessor_or_remote_access_region
    - new_ai_feature_or_model_provider
    - new_bulk_export_or_saas_integration
    - source_schema_or_data_label_change
    - vendor_security_incident
    - material_contract_or_privacy_terms_change
    - retention_deletion_or_hold_policy_change
    - ownership_tenant_or_iam_scope_change
    - vendor_exit_or_service_termination
~~~

### Meaning of conditional approvals

**`APPROVE_WITH_CONDITIONS`** should unlock **strictly tested actions and fields**, holding everything else `RESTRICT`ed until evidenced. Marking a YAML policy `APPROVED` secures nothing by itself — reconcile **live OAuth scopes, serialized payloads, runtime recipients/regions, and ACLs**.

### Fail-safe does not demand shutting down everything

When AI evidence lags, **disable raw-ticket AI sync** while allowing **minimal ticket status updates** that passed independent checks — **progressive flow-level authorization** rather than bundling everything under one green/red switch.

## 37. SQL audit catalog: vendors, flows, evidence, findings, and copies

This PostgreSQL model illustrates **governance metadata** — not complete production DDL for authz, RLS, concurrency, constraints, or backups. It shows how to tie **evidence, controls, and verdicts to versioned vendor flows**.

~~~sql
CREATE SCHEMA IF NOT EXISTS vendor_governance;

CREATE TABLE vendor_governance.vendor_service (
    vendor_service_ref        text PRIMARY KEY,
    vendor_ref                text NOT NULL,
    service_name              text NOT NULL,
    feature_version_ref       text NOT NULL,
    business_owner_ref        text NOT NULL,
    risk_owner_ref            text NOT NULL,
    vendor_status             text NOT NULL
);

CREATE TABLE vendor_governance.vendor_data_flow (
    flow_ref                  text PRIMARY KEY,
    vendor_service_ref        text NOT NULL
        REFERENCES vendor_governance.vendor_service(vendor_service_ref),
    integration_version_ref   text NOT NULL,
    source_dataset_ref        text NOT NULL,
    approved_purpose_ref      text NOT NULL,
    data_category_ref         text NOT NULL,
    recipient_ref             text NOT NULL,
    tenant_scope_ref          text NOT NULL,
    region_policy_ref         text NOT NULL,
    retention_policy_ref      text NOT NULL,
    current_decision_ref      text NOT NULL,
    last_verified_at          timestamptz
);

CREATE TABLE vendor_governance.vendor_control_evidence (
    evidence_ref              text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    control_ref               text NOT NULL,
    evidence_type             text NOT NULL,
    assurance_state           text NOT NULL,
    evidence_scope_ref        text NOT NULL,
    evidence_period_ref       text NOT NULL,
    limitation_ref            text,
    owner_ref                 text NOT NULL,
    reviewed_at               timestamptz
);

CREATE TABLE vendor_governance.vendor_finding (
    finding_ref               text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    control_ref               text NOT NULL,
    severity_ref              text NOT NULL,
    finding_state             text NOT NULL,
    affected_category_ref     text NOT NULL,
    action_owner_ref          text NOT NULL,
    mitigation_ref            text NOT NULL,
    closure_evidence_ref      text,
    review_due_at             timestamptz
);

CREATE TABLE vendor_governance.vendor_copy (
    copy_ref                  text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    destination_ref           text NOT NULL,
    recipient_ref             text NOT NULL,
    copy_type                 text NOT NULL,
    effective_label_ref       text NOT NULL,
    retention_policy_ref      text NOT NULL,
    disposition_state         text NOT NULL,
    evidence_ref              text,
    verified_at               timestamptz
);

CREATE TABLE vendor_governance.vendor_audit_decision (
    decision_ref              text PRIMARY KEY,
    flow_ref                  text NOT NULL
        REFERENCES vendor_governance.vendor_data_flow(flow_ref),
    audit_version_ref         text NOT NULL,
    policy_version_ref        text NOT NULL,
    decision_state            text NOT NULL,
    allowed_action_scope_ref  text NOT NULL,
    condition_ref             text,
    decision_owner_ref        text NOT NULL,
    decision_reason_ref       text NOT NULL,
    decided_at                timestamptz NOT NULL
);
~~~

### Extending the schema cleanly

Flows spanning multiple categories or recipients need normalized **junction tables** rather than duplicated rows or comma-separated strings. Add **`vendor_subprocessor`, `finding_history`, `review_schedule`, immutable audit logs, and strict authz** in production, preventing reporting users from dumping entire evidence tables needlessly.

### Sensitivity of governance catalogs

Catalogs documenting vendor vulnerabilities, weak IAM, keys, or open findings are sensitive for both parties. Store **opaque identifiers/evidence refs** behind need-to-know ACLs, read auditing, and bounded retention without embedding raw secrets or vendor PDFs inline.

## 38. SQL queries for audit gaps, stale evidence, and offboarding backlogs

~~~sql
-- Data flows lacking verified control evidence.
SELECT
    f.flow_ref,
    f.vendor_service_ref,
    f.data_category_ref,
    f.current_decision_ref
FROM vendor_governance.vendor_data_flow AS f
WHERE NOT EXISTS (
    SELECT 1
    FROM vendor_governance.vendor_control_evidence AS e
    WHERE e.flow_ref = f.flow_ref
      AND e.assurance_state IN (
          'OBSERVED_IN_SCOPED_TEST',
          'INDEPENDENTLY_ASSESSED',
          'VENDOR_ATTESTED'
      )
);

-- Unreviewed evidence or unverified configs.
SELECT
    flow_ref,
    control_ref,
    evidence_ref,
    assurance_state,
    evidence_scope_ref,
    reviewed_at
FROM vendor_governance.vendor_control_evidence
WHERE reviewed_at IS NULL
   OR assurance_state IN (
       'NOT_VERIFIED',
       'CONFIGURED_NOT_TESTED',
       'UNSUPPORTED'
   );

-- Open critical/high findings lacking verified closure proof.
SELECT
    flow_ref,
    finding_ref,
    control_ref,
    severity_ref,
    finding_state,
    action_owner_ref
FROM vendor_governance.vendor_finding
WHERE severity_ref IN ('CRITICAL', 'HIGH')
  AND (
       finding_state <> 'VERIFIED_CLOSED'
       OR closure_evidence_ref IS NULL
  );

-- Copies lacking scoped disposition confirmation.
SELECT
    flow_ref,
    copy_ref,
    destination_ref,
    copy_type,
    disposition_state,
    verified_at
FROM vendor_governance.vendor_copy
WHERE disposition_state IN (
    'UNKNOWN',
    'PENDING',
    'PARTIAL',
    'PROVIDER_ATTESTED_ONLY'
)
   OR verified_at IS NULL;

-- Flows never reconciled against runtime since registration.
SELECT flow_ref, vendor_service_ref, integration_version_ref
FROM vendor_governance.vendor_data_flow
WHERE last_verified_at IS NULL;
~~~

### SQL checks never prove compliance alone

Zero rows in an `"evidence gap"` query does not mean **every control passed** — it merely shows at least one evidence entry exists in the listed states. Inspect **claim-to-evidence mappings per control, scope coverage, and dates** rather than reusing one SOC report across everything.

### Never hardcode `age > 90 days = stale` without policy

Reassessment intervals vary by **risk tier, contracts, feature updates, incidents, and policy**. Drive alerts off **owner-approved `reviewDueAt` dates** and material event triggers rather than arbitrary universal day thresholds.

## 39. Pseudocode: evaluating vendor audits by data flow and control evidence

~~~text
function evaluateVendorDataFlow(flowRef, requestedActions, actor):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_VENDOR_AUDIT", flowRef)

    flow = trustedDataFlowRegistry.resolve(flowRef)
    vendor = trustedVendorRegistry.resolve(flow.vendorServiceRef)
    if flow is null or vendor is null:
        return RESTRICT("VENDOR_OR_DATA_FLOW_UNKNOWN")

    source = trustedDataCatalog.getCurrentClassification(
        flow.sourceDatasetRefs, flow.sourceSchemaVersionRefs
    )
    purpose = trustedPurposeRegistry.resolveApproved(flow.purposeRefs)
    recipients = trustedRecipientRegistry.resolve(
        flow.vendorRef, flow.subprocessorRefs, flow.regionPolicyRef
    )
    if source.incomplete or purpose.unapproved or recipients.unknown:
        return RESTRICT_AND_REVIEW("DATA_CONTEXT_UNVERIFIED")

    permittedFieldScope = trustedNecessityRegistry.getApprovedProjection(
        flow, purpose, source.dataCategories, recipients
    )
    if permittedFieldScope.isEmptyForRequestedActions:
        return REJECT("NO_NECESSARY_DATA_FIELDS")

    agreement = trustedContractRegistry.getCurrent(flow.contractRef)
    if not agreement.covers(flow.actionsAndDataScope):
        return RESTRICT("CONTRACT_SCOPE_NOT_APPROVED")

    controls = trustedControlRegistry.requiredFor(
        source.classifications, requestedActions,
        flow.tenantPopulation, recipients, vendor.serviceCriticality
    )
    evidence = trustedEvidenceRegistry.getForExactScope(
        flow, vendor.featureVersion, controls
    )
    findings = trustedAuditVerifier.evaluate(
        controls, evidence, syntheticTestResults = flow.testRefs
    )

    if findings.containsUnresolvedGoNoGoControl:
        trustedAuditTrail.recordMetadataOnly(flowRef, "RESTRICT", findings.refs)
        return RESTRICT_WITH_ACTIONS_BLOCKED(findings.restrictedActions)

    allowedActions = intersect(
        requestedActions,
        flow.approvedActionScope,
        contractScope(agreement),
        fieldAndRecipientPolicy(permittedFieldScope, recipients),
        controls.verifiedAllowedActionScope
    )

    residual = trustedRiskModel.assess(
        source, recipients, findings, evidence.coverage
    )
    if not trustedRiskAuthority.canAccept(actor, residual, flow):
        return PENDING_AUTHORIZED_REVIEW("RISK_ACCEPTANCE_REQUIRED")

    decision = trustedAuditRegistry.persistVersionedDecision(
        flowRef, allowedActions, residual,
        findings, evidence.refs, conditions = controls.requiredConditions
    )
    if not decision.persistedAndAudited:
        return RESTRICT("AUDIT_DECISION_PERSIST_FAILED")

    return APPROVAL_ONLY_FOR_SCOPED_ACTIONS(decision.ref)
~~~

### Never turn `UNKNOWN` into `APPROVE`

Unclassified source columns, unmapped new AI subprocessor flows, and unclear summary retention **must never receive raw data silently**. Approve strictly **verified subsets** while holding unverified actions `RESTRICT`ed — enforcing **action-level decisions** rather than vendor-wide bypasses.

### Never use risk scores to legitimize unapproved purposes

Risk scoring weighs residual exposure **strictly after core legitimacy prerequisites pass**. Never greenlight unapproved purposes, recipients, or contracts simply because TLS/encryption looks solid or a vendor holds famous assurance badges.

## 40. Go-live gate and continuous audit workflow

~~~mermaid
flowchart TD
    REQ["Vendor/service/feature request"] --> INVENT["Inventory data, purpose, recipients and copies"]
    INVENT --> CLASS["Source classification + field necessity"]
    CLASS --> RISK["Risk tier + mandatory controls"]
    RISK --> CONTRACT["Contract, DPA/terms, subprocessors and regions"]
    CONTRACT --> EVID["Scope/period-specific evidence and limitations"]
    EVID --> TECH["Synthetic integration tests: payload, IAM, exports, logs"]
    TECH --> DEC{"Required controls and purpose verified?"}
    DEC -->|No| REST["Restrict/reject sensitive actions; assign findings"]
    DEC -->|Yes| ACC{"Residual risk accepted for exact scope?"}
    ACC -->|No| REST
    ACC -->|Yes| DEPLOY["Enable only approved features and fieldsets"]
    DEPLOY --> MON["Monitor schema, OAuth, recipients, vendor events and copies"]
    MON --> CHANGE{"Material change or finding?"}
    CHANGE -->|Yes| RISK
    CHANGE -->|No| MON
    REST --> FIX["Remediation + fresh evidence + reviewed exception"]
    FIX --> EVID
    MON --> EXIT["Exit/return/delete/revoke when purpose ends"]
    EXIT --> PROOF["Per-copy disposition evidence and unresolved scope"]
~~~

### Three phases that cannot be collapsed

**Design approval** verifies purposes and minimal fieldsets; **configuration deployment** applies exact scopes/policies to integrations; **runtime verification** proves live payloads, roles, copies, and recipients match. Never stamp go-live `PASS` purely from a signed contract or successful OAuth handshake.

### Reviews always bind strictly to scope

If a connector strictly creates ticket metadata, approve go-live for that narrow flow once verified while **keeping bulk exports, AI transcript summarization, and raw document uploads blocked** until separately evaluated.

## 41. Continuous monitoring: handling vendor drift post-audit

Audit validity tracks exact **versions of data flows, permissions, vendor features, and evidence**. Adding one source column, enabling a GraphQL field, or flipping a webhook toggle can breach contracts silently.

### Triggers and responses

| Trigger | Risk | Response |
| --- | --- | --- |
| **New source field** | `SELECT *` or serializer emits sensitive column | CI contract/field gates; classify pre-egress. |
| **OAuth scope expansion** | Vendor gains broader reads than needed | Block/review scopes and service principals. |
| **New vendor subprocessor** | Recipient, region, or retention shifts | Legal/privacy/risk impact review. |
| **AI feature enabled** | Prompts/attachments route to external models | Feature gate; update flow/contract/evidence. |
| **New data region** | Replicas, support, or telemetry shift | Revalidate location restrictions and safeguards. |
| **Vendor M&A / restructuring** | Receiving legal entity or controls change | Reassess roles, contracts, and subprocessors. |
| **Incident / advisory** | Anomalous reads or exposed copies | Contain affected actions; demand scoped evidence. |
| **Retention setting shift** | Extended retention or skipped purges | Reconcile against record-class policy; fix toggles. |
| **Staff/export privilege shift** | Broadened agent download rights | IAM audit, JIT/role retesting. |
| **Owner/purpose change** | Existing processing no longer justified | Trim fields/recipients, revise retention/offboard. |
| **Contract/assurance expiry** | Evidence period or terms lapsed | Apply conditional limits and refresh per tier. |
| **Vendor exit initiated** | Lingering copies and accounts | Track full offboarding/disposition. |

### Automation assists — it never approves

CI checks and audit bots **spot schema drift, scope expansions, expiring evidence, new subprocessors, and export spikes**, yet **downgrading labels, approving new recipients, or accepting residual risk** demands human authority. Never let bots flip `UNKNOWN -> APPROVE` from zero alerts.

### Curbing "scope creep"

Every added feature must re-answer: **do we still need this data; will fewer fields work; which subprocessors receive it; did retention/AI reuse shift; and can we toggle the risky sub-feature off independently?** This keeps vendor audits driving proactive minimization rather than slapping patches atop bloated flows.

## 42. Metrics and KRIs for vendor audit programs

Measure **data-flow coverage, evidence strength, control enforcement, and lifecycle closure** — not how many questionnaires vendors returned.

| Metric / KRI | Meaning | Investigation signal |
| --- | --- | --- |
| **Vendor flow inventory coverage** | Integrations mapping source, feature, purpose, recipient | Shadow SaaS, unowned OAuth apps. |
| **Field necessity approval coverage** | Emitted fields backed by rationale and owner | Full-entity exports, undefined purposes. |
| **Unknown subprocessor/region count** | Onward flows lacking verification | Unreviewed sharing boundaries. |
| **Critical control evidence coverage** | Controls carrying period-valid scoped proof | SOC reports omitting active features. |
| **Vendor-attested-only share** | Findings resting solely on self-claims | Assurance gaps needing risk treatment. |
| **Open critical findings** | Blocked go/no-go controls remaining unresolved | Live sensitive egress still running. |
| **Excessive OAuth scopes** | Connectors holding privileges beyond use case | Least-privilege drift. |
| **Forbidden field egress hits** | Live payloads emitting unapproved columns | Serializer/schema/connector drift. |
| **Cross-tenant negative pass rate** | Scoped isolation checks blocking foreign reads | Isolation regressions. |
| **Raw payload telemetry hits** | Logs/APM/vendors capturing PII/secrets | Shadow data copies outside primary DBs. |
| **Unapproved AI feature traffic** | Prompts/files hitting models out of scope | Shadow AI processing. |
| **Vendor export volume by category** | Bulk disclosure surface trends | Action/recipient misuse. |
| **Copy lineage completeness** | Mapped backups, indexes, DLQs, exports, subprocessors | Retention/deletion blind spots. |
| **Disposition backlog** | Expired copies awaiting purge/attestation | Missing delete support or hold confusion. |
| **Revocation verification rate** | Disabled tokens/accounts negative-tested | Incomplete offboarding. |
| **Overdue evidence refreshes** | Stale reports, configs, or conditions | Approvals out of sync with reality. |
| **Review trigger SLA rate** | Material shifts reassessed promptly | New features enabled pre-approval. |
| **Incident cooperation quality** | Vendors delivering categories, timings, scope clearly | Missing breach forensics. |
| **Aging residual-risk exceptions** | Long-lived or expanding risk waivers | Governance erosion. |

### Keep PII out of metrics

Tag metrics by **`vendorRef`, `serviceRef`, `dataCategoryRef`, `controlRef`, `decisionRef`, outcome, severity, and time window** — never put emails, phones, or raw document IDs into metric labels. Lock down audit reports exposing vendor security postures under dedicated **ACLs and retention**.

### "100% vendors audited" proves little

An assessment from last year whose **features, regions, and contracts shifted** cannot sustain blanket `PASS` ratings. KPIs must break out **verified active scope, conditional scope, unverified critical controls, and open copy backlogs** instead of counting PDF attachments.

## 43. Scenario-based vendor audit testing matrix

| Scenario | Expected outcome |
| --- | --- |
| SaaS vendor only needs ticket status | Wire payloads exclude address, payment, and identity fields. |
| Connector executes `SELECT *` / full entity | Over-sharing flagged; egress blocked/restricted. |
| Source table adds `identityNumber` | Contract/field checks halt emission pre-release. |
| New JSON key appears inside nested metadata | Flagged `UNKNOWN_FIELD`/`REVIEW_REQUIRED`; never auto-passes. |
| ISO-certified vendor lacks audit over AI add-on | Block AI raw-data sync; cert alone never approves it. |
| SOC report excludes live service or region | Log explicit evidence scope gap for treatment. |
| Questionnaire checks `encrypt=true` | Never mark tenant isolation or retention `PASS`. |
| Status connector holds `contacts.read.all` | Log excessive-privilege finding and remediate. |
| Role A queries Tenant B | Denied with metadata-only logs using synthetic fixtures. |
| Vendor support engineer downloads full workspace | Trigger JIT/approval/export-scope review. |
| Vendor guest invite enables public sharing | Restrict external shares strictly to approved purpose. |
| Admin revokes OAuth token | Subsequent API calls and syncs remain denied. |
| Human account deprovisioned | Zero read/export access survives across workspaces. |
| Customer-managed key used while app decrypts broadly | Preserve high classification; review KMS grants. |
| Vendor joins hashed emails against external datasets | Flag linkability risk; reject `"anonymous"` label. |
| Synthetic canary placed in prohibited payload field | Absent from permitted vendor receipts/logs in test scope. |
| Vendor request logs capture bearer headers | Flag raw-token logging finding and remediate. |
| Free-text ticket note embeds ID scan URL | Trigger content/attachment classification and controls. |
| Vendor enables AI summary by default | Enforce purpose/recipient/retention review pre-egress. |
| New model provider or subprocessor onboarded | Fire material-change reassessment trigger. |
| External analytics connects to CRM | Block onward exports outside approved categories. |
| Primary DB sits in approved region; logs go abroad | Surface cross-border/residency gap explicitly. |
| Remote support operates from another region | Evaluate human access location and transfer rules. |
| Encrypted snapshot restores a previously deleted row | Verify restore applies current deletion/restriction ledger. |
| Vendor soft-deletes primary ticket | Bar claiming all copies deleted. |
| Search index still hits erased contact | Flag derived-copy deletion finding. |
| DLQ replays stale v1 event carrying raw PII | Enforce version-aware retention and suppression. |
| Vendor lacks granular per-subject deletion | Flag critical functional gap instead of auto-approving. |
| Active hold covers one case | Preserve strictly scoped rows; block tenant-wide freeze. |
| Vendor letter says `"all deleted"` omitting backups | Mark attested-only with backup scope caveats. |
| Exit revokes SSO while CSV exports linger | Keep offboarding open with copy backlog. |
| Vendor outage spawns manual CSV workaround | Trigger rapid sharing-path/scope review. |
| Breach report omits impacted record count | Log evidence gap and escalate vendor cooperation. |
| Recurring exports lack an assigned data owner | Fail field-necessity authority check. |
| High finding lacks closure verification proof | Block `VERIFIED_CLOSED` transition. |
| Reviewer approves exception lacking expiration | Fail exception governance gate. |
| Read-only partner initiates bulk export | Deny; mandate separate `EXPORT` authorization. |
| CI test suite reads production PII | Enforce synthetic fixtures and isolation. |
| Vendor pentest summary covers a different SKU | Reject as irrelevant evidence for this integration. |
| Audit report uploaded to public link | Trigger evidence-confidentiality finding. |
| Live integration version diverges from audit manifest | Flag stale approval requiring reassessment. |
| Contract terminates while SaaS trial retains data | Open offboarding/retention finding. |

### Organizing test suites

**Governance tests:** owners, purposes, classifications, evidence coverage, risk approvals. **Technical integration:** payload allowlists, auth/tenant isolation, scopes, errors, telemetry, exports, caches, AI, regions. **Lifecycle tests:** corrections/deletions, backup/restore suppression, offboarding, subprocessors/copies. **Negative tests** actively probe forbidden roles and fields rather than merely running happy paths.

### Unobservable boundaries must stay explicit

If you can test **connector egress and SaaS APIs** while vendor cold backups remain off-limits, conclude **technical observation over egress/roles**, **attestation/independent evidence over backups**, and **`UNKNOWN` wherever proof fails**. Never claim whole-vendor E2E verification just because one synthetic API call passed.

## 44. Case study: vendor audit for a CRM/support SaaS platform

A multi-tenant e-commerce platform using Spring Boot and PostgreSQL integrates a **CRM/support SaaS (Vendor A)** for customer ticketing. Vendor A uses cloud hosting, an AI summary add-on, analytics, and multiple subprocessors. Business wants to turn on the AI add-on to speed up ticket handling.

### Current architecture and data map

~~~text
Source systems:
  customer_profile:
    tenantRef, customerRef, contactEmail, contactPhone,
    deliveryAddress, preferences, identityDocumentRef
  orders:
    orderRef, customerRef, status, total, paymentRef,
    internalRiskScore, supportNote
  support_ticket:
    ticketRef, customerRef, category, status, message,
    attachmentRefs, assignedAgentRef, createdAt

Current data labels:
  order.status: INTERNAL / linkable via orderRef
  contactEmail, contactPhone: CONFIDENTIAL
  deliveryAddress: CONFIDENTIAL
  identityDocumentRef: RESTRICTED
  support.message: CONFIDENTIAL / free text; may contain more
  paymentRef: CONFIDENTIAL / linkable payment reference
  internalRiskScore: CONFIDENTIAL / inferred profile

Approved purposes:
  SUPPORT_TICKET_MANAGEMENT
  ORDER_STATUS_REPLY
  CUSTOMER_CONTACT_WHEN_REQUIRED

Proposed integration:
  source: Spring Boot support service
  destination: Vendor A ticketing workspace
  adapter: OAuth API integration
  intended fields:
    ticketRef, category, status, message,
    optional contact relay, order status
  implemented payload:
    full CustomerEntity + OrderEntity + TicketEntity
  OAuth scope:
    contacts.read.all, tickets.read.write, reports.export
  vendor workspace:
    agents across multiple teams
    default external share links enabled

Vendor A products/features:
  ticketing primary data store
  search index and attachment previews
  event activity logs and support diagnostics
  analytics dashboard with CSV export
  optional AI ticket-summary add-on
  backups and regional replicas

Subprocessors and locations:
  B: cloud hosting for primary store
  C: AI model inference for summaries
  D: observability and logging
  primary store: approved region R1
  vendor docs mention remote support region R2
  AI C feature region not yet verified
  logging D retention and region unclear

Documents and evidence:
  vendor security questionnaire states encryption=true
  assurance report covers Vendor A platform but excludes AI add-on
  DPA covers core support SaaS
  subprocessor list was last refreshed before AI feature introduction
  delete API docs describe soft-delete for tickets
  vendor says backups expire according to internal schedule
  no tested procedure for correction/deletion of AI summaries

Observed technical behavior:
  integration serializes full entities to JSON
  test tenant A role can query a cross-tenant ticket by guessed ref
  error telemetry includes synthetic contactPhone marker
  AI toggle is on in default vendor test workspace
  CSV export allows agents to download full contact list
  old webhook retries retain raw ticket messages

Lifecycle events:
  a customer contact correction and deletion request is approved
  vendor claims ticket deleted, but search index shows old summary
  vendor plans to migrate AI processing to another model partner
  business wants to expand sync to identityDocumentRef
  contract renewal and possible vendor exit in next period

Initial proposed decision:
  APPROVE ALL: vendor has encryption and a security report
  ship full entities to reduce development work
  let vendor set default retention
  mark deletion complete when API returns 200
  review new AI partner at next annual audit
~~~

### Tasks

1. Build a **vendor data-flow inventory** spanning sources, purposes, fields, actions, recipients, regions, Vendors B/C/D, and copies.
2. Classify **source fields and live payloads**, highlighting risks in `customerRef`, contact relays, free text, and `documentRef`.
3. Evaluate **full-entity serialization, OAuth `contacts.read.all`/`reports.export`, and agent CSV exports** against necessity.
4. Map precisely what **questionnaires, assurance reports, and DPAs** verify vs remaining gaps.
5. Design **synthetic Tenant A/B tests** proving object/tenant authorization and egress allowlists.
6. Assess how the AI add-on spawns a new **purpose/recipient/region/retention/copy graph**, defining the go-live gate.
7. Build a **subprocessor register** scoping Vendors B/C/D and remote support.
8. Evaluate **logs, search indexes, previews, webhook retries, and backups** as independent copies.
9. Design a **correction/deletion workflow** covering primaries, indexes, AI summaries, backups, and holds.
10. Separate **continuable features** from features requiring **`RESTRICT`/`SUSPEND`** pending proof.
11. Draft **findings, owners, severities, conditions, and closure criteria** for at least five gaps.
12. Replace fixed annual cycles with **risk-based monitoring and event triggers**.
13. Plan **offboarding/contract renewal** covering return, revocation, erasure, subprocessors, and evidence.
14. Pinpoint **log/export/AI leak channels** needing immediate containment.
15. Write a disciplined audit report distinguishing **`OBSERVED`, `ATTESTED`, `UNKNOWN`, and `NOT_VERIFIED`**.

## 45. Reference solution guidance

### Step 1 — Define audit scope per flow

Split flows: **ticket create/update**, **order-status replies**, **contact relays**, **attachment uploads**, **AI summaries**, **CSV exports**, **analytics/logging**, and **deletion/restoration**. Never lump all features into one blanket `APPROVE`.

Anchor each audit unit to **`sourceSchemaVersion`, Vendor A feature/service version, tenant/workspace, Vendors B/C/D, data categories/recipients/regions, and contract evidence**, maintaining distinct findings, decisions, and **copy lineage** per flow.

### Step 2 — Fix source egress before adding vendor controls

Stop serializing full `CustomerEntity`/`OrderEntity`/`TicketEntity`. Introduce **`SupportTicketSyncDTO`** carrying solely `ticketRef`, category, status, owner-vetted messages, and optional contact relays; order updates emit strictly status and approved `orderRef`. Prohibit `identityDocumentRef`, `paymentRef`, `internalRiskScore`, and `fullAddress` for routine tickets, classifying and guarding free text carefully.

Enforce **explicit SQL/mapper projections** (no `SELECT *`) plus **CI schema/contract tests** catching unexpected fields pre-release. Any future demand for `identityDocumentRef` opens a distinct **high-risk flow review** rather than silently editing a DTO.

### Step 3 — Tighten IAM and tenant isolation

Replace `contacts.read.all` and `reports.export` with **minimum viable scopes**; if the SaaS lacks granular scopes, insert a **scoped API proxy, re-architect, or re-evaluate vendor fit** rather than granting wildcard access lacking compensating controls. Scope vendor agents to teams/assigned tickets, kill unapproved public share links, and audit export memberships.

Since synthetic Tenant A/B probes exposed cross-tenant reads — a **critical authorization flaw** — freeze impacted actions, fix isolation with the vendor, and re-verify solely via synthetic test identities before live sensitive traffic runs.

### Step 4 — Separate vendor assertions from real controls

**Encryption self-attestations** back storage encryption without proving tenant isolation, minimization, residency, or erasure. **Assurance reports** cover core services within bounds while **explicitly excluding the AI add-on**. Check the **core DPA** against AI data reuse, Vendors C/D, and retention; absent coverage leaves new flows unapproved.

Record **sources, periods, feature carve-outs, deviations, and CUECs**, leaving unverified items **`NOT_VERIFIED`/`UNKNOWN`** instead of `PASS`.

### Step 5 — Restrict or suspend high-risk flows

Recommend **`RESTRICT`/`SUSPEND` on full-entity syncs and cross-tenant paths** pending fixes. **`RESTRICT` AI raw-ticket summaries and `identityDocumentRef` syncs** until purpose, subprocessor, region, retention, and technical paths pass. Allow **`APPROVE_WITH_CONDITIONS` on minimal ticket metadata syncs** only after verifying object/tenant ACLs, field allowlists, permissions, and contract terms.

### Step 6 — Close copy and subprocessor blind spots

Map Vendors B/C/D across **fields, purposes, locations, remote access, notices, retention, and deletion limits**. Inspect **search indexes, previews, AI prompts/outputs, observability D, DLQs, CSV exports, and cold backups** — primary deletes alone leave searchable summaries intact.

### Step 7 — Deliver honest correction and deletion outcomes

Propagate authorized corrections/deletions to Vendor A and downstream copies cleanly across indexes, AI summaries, and exports; isolate backups/holds under governed lifecycles and restore suppression. HTTP 200 proves **API request receipt only** — report **`PENDING_VENDOR_ATTESTATION` / `PARTIAL_VERIFIED` / `UNKNOWN_BACKUP_SCOPE`** honestly.

### Step 8 — Contain telemetry leaks and trace impact

Seeing synthetic phone markers inside error telemetry proves **payload leakage to observability sinks**. Contain raw captures immediately, inspect Vendor D's region and retention, and sweep affected logs under authorization without dumping raw PII into audit tickets. Treat synthetic cross-tenant reads as a **control failure** requiring investigation for real-data exposure and incident escalation.

### Step 9 — Closure criteria and approval conditions

Opening ticket status syncs demands **approved field contracts, narrowed scopes/roles, passing tenant negative tests, updated subprocessor/terms maps, verified egress, sanitized logs, export guards, and copy/retention plans**. Unverifiable vendor assurances stay marked with **assurance tiers and limits**, while residual risk requires explicit time-boxed sign-off.

### Step 10 — Continuous reviews and exit plans

Wire triggers for **new source fields, AI vendor switches, retention/location shifts, OAuth growth, breaches, and DSRs**. Prepare **contracted exports/returns, OAuth/SSO/guest revocations, primary/index/export purges, and backup/subprocessor checks** upfront rather than discovering missing deletion paths at contract expiry.

### Illustrative verdict summary

| Flow / action | Reference decision | Conditions / limits |
| --- | --- | --- |
| **Ticket metadata-only sync** | `CONDITIONAL` | Post IAM/tenant/payload fixes only; zero raw profiles. |
| **Order-status updates** | `CONDITIONAL` | Narrow fields, scoped records/recipients; no full entities. |
| **Raw full-entity sync** | `RESTRICT` | Replace mappers with source projections; recheck necessity. |
| **Bulk contact CSV export** | `RESTRICT` | Separate `EXPORT` authorization, caps, audits, recipients. |
| **AI summary over raw tickets** | `SUSPEND`/`RESTRICT` | Open gaps on Vendor C, regions, purpose, training, retention, ACLs. |
| **`IdentityDocumentRef` sharing** | `REJECT` (current purpose) | Needs distinct authorized request/purpose if grounded. |
| **Cross-tenant ticket read** | `BLOCK` until fixed | Verify root cause and pass negative isolation suites. |
| **Primary ticket deletion** | `PARTIAL` evidence | Does not establish erasure across search, AI, or backups. |

This is **design guidance**, not a legal ruling or security sign-off on any live vendor. Competent authorities must weigh **live evidence and applicable duties** before production rollout.

## 46. Common anti-patterns and vendor audit mistakes

| Anti-pattern | Issue | Fix |
| --- | --- | --- |
| Certified vendor -> auto-`APPROVE` all features | Certs hold narrow scope bounds | Map exact services, features, periods, CUECs. |
| All-"Yes" questionnaire = verified proof | Self-claims don't verify runtime | Demand scoped evidence and synthetic tests. |
| Auditing once at procurement | Flows, features, regions, and terms drift | Enforce risk-based periodic & event triggers. |
| Auditing by vendor brand instead of integration | Vendors span diverse products/tenants | Scope per service, workspace, feature, flow. |
| Missing data owners | Nobody vets field necessity | Bind owners, purposes, actions, evidence. |
| Classifying only at table/DB level | `RESTRICTED` columns hidden inside mixed tables slip out | Maintain field/JSON/record inventories. |
| "Encrypted" justifies sharing everything | Vendors hold plaintext/decrypt paths | Minimize upfront + audit IAM/keys/recipients. |
| Checking contracts without testing live payloads | SDKs/serializers emit full entities anyway | Inspect live synthetic egress fieldsets. |
| Granting read-all OAuth scopes for speed | Excess reach beyond tasks | Enforce least privilege / proxies / vendor fit checks. |
| `READ` automatically grants `EXPORT` | Bulk exports amplify blast radius | Separate action-specific export controls. |
| One ticket access grants whole tenant | Missing object/tenant boundaries | Run negative tenant tests and scope roles. |
| Trusting client-supplied `tenantRef` | Callers forge tenant headers | Enforce server-side trusted authz. |
| Calling hashed `contactEmail` anonymous | Easily cracked/joined against vendor tables | Evaluate linkability and privacy risk. |
| UI masking secures primary data | Admins, exports, and backups stay raw | Minimize at source + test effective access. |
| Primary data in approved region = everything local | Logs, AI, remote support, backups cross borders | Map every access and copy location. |
| Core SaaS approved -> AI add-on auto-approved | Introduces new models, purposes, retention | Trigger separate feature & subprocessor audits. |
| Listing primary vendors without subprocessors | Downstream recipients escape review | Maintain versioned onward registers. |
| Ignoring vendor remote support as a transfer | Remote views represent active processing | Audit human access, locations, JIT sessions. |
| Zero logged incidents = zero breaches | Logs may simply lack coverage | Document evidence bounds/limitations openly. |
| DPA delete clause = verified erasure | Contracts do not run deletes | Capture per-store deletion and attestation proof. |
| API `200` on delete = all copies gone | Search, caches, backups, DLQs survive | Track copy lifecycles and restore suppression. |
| OAuth revoked = offboarding done | Historical tables and exports persist | Execute full return/delete/backup/subprocessor exit. |
| Indefinite backups `"for safety"` | Breaches purpose limits and widens risk | Enforce record-class retention and scoped holds. |
| Wiping whole backups for one subject | Breaks recovery and destroys others' data | Apply scoped decisions and backup reconciliation. |
| Retaining audit logs forever unminimized | Logs hoard PII/secrets/copies | Minimize schemas and bound retention. |
| Vendor silent -> auto-`PASS` | Critical blind spots persist | Mark `UNKNOWN`/`RESTRICT`; assign follow-ups. |
| Unsolicited pentesting/scanning vendors | Violates authorization and agreements | Use permissioned synthetic tests and attestations. |
| Using live customer PII in audit probes | Causes fresh unauthorized leaks | Use inert synthetic canaries and controlled proof. |
| Pasting SOC reports into public tickets | Exposes confidential security postures | Lock inside ACL-governed evidence vaults. |
| Letting numeric scores excuse failed blockers | High scores mask missing purpose/tenant gates | Enforce independent go/no-go controls. |
| `APPROVE_WITH_CONDITIONS` unenforced in runtime | Raw risky syncs keep running | Enforce feature/action gates in code/IAM. |
| Tenant-wide blanket exceptions | Overbroad risk waivers | Scope by principal, service, category, expiry. |
| Closing findings on vendor `"fixed"` replies | Unverified claims mask persistent flaws | Verify closure criteria via retests/attestations. |
| Mapping primary DBs only | Omits search, AI, telemetry, backups | Build full derived lineage and retention. |
| Source edits fail to update vendor AI summaries | Stale data keeps surfacing | Wire correction propagation and reindexing. |
| Fixed calendar audit cycles only | Material shifts hit mid-cycle | Pair risk cadence with event triggers. |
| Launching without exit plans | Vendor lock-in blocks returns or purges | Validate portability and deletion pre-launch. |
| Treating support sandboxes as pentest scope | Exceeds authorized boundaries | Require explicit written test scopes. |
| Claiming verified backup wipes unproven | Conflates vendor letters with proof | Separate evidence tiers and limits. |
| Security `PASS` = legal basis `PASS` | Security controls never confer lawful processing | Obtain legal/privacy sign-off per purpose. |
| Aggregating KPIs by vendor name alone | Misses service/flow/feature drift | Track opaque `flowRef` and per-control coverage. |

## 47. Self-assessment checklist for a vendor audit

- Did I identify the exact **vendor entity, service, feature, tenant, integration, and version** in scope?
- Did I distinguish **vendor audits, security due diligence, DPA reviews, technical tests, and exit audits**?
- Did I map **source -> projection -> vendor -> subprocessor -> copy -> deletion** end-to-end?
- Did I bind **data categories, sensitivity, linkability, purposes, record classes, and owners**?
- Did I classify **individual fields, free text, and attachments** instead of labeling tables broadly?
- Did I justify **each field's necessity per task/recipient**, rejecting full entities sent for convenience?
- Did I weigh **precision, cohort size, volumes, time bounds, and recipients**?
- Did I treat `documentRef`/presigned links as **capabilities exposing underlying sensitive content**?
- Did I evaluate **`READ`, `SEARCH`, `EXPORT`, `SHARE`, `AI_PROCESS`, `BACKUP`, and `DELETE`** separately?
- Did I enforce **versioned field contracts and output allowlists** on APIs, webhooks, and ETLs?
- Is **purpose and field necessity approval** independent of connector developers?
- Do I connect **risk tiers, inherent exposure, evidenced controls, and residual risk** cleanly?
- Do I prevent **numeric scores** from waiving unapproved purposes or failed go/no-go gates?
- Do I inspect **SOC/ISO/pentest reports** for service scope, periods, exceptions, and CUECs?
- Do I separate **`VENDOR_ATTESTED`, `OBSERVED`, `INDEPENDENTLY_ASSESSED`, and `NOT_VERIFIED`**?
- Do I reject upgrading `encryption=true` self-claims into whole-control `PASS` ratings?
- Do DPAs/SOWs align **categories, operations, purposes, recipients, onward chains, breaches, and exits**?
- Do I avoid inventing **generic notice/retention timelines** lacking jurisdiction/contract authority?
- Do I keep an up-to-date **subprocessor inventory** mapped to active flows and features?
- Do new AI add-ons or model swaps trigger **purpose, region, retention, and recipient reassessments**?
- Did I map **primary, backup, telemetry, AI, and remote support locations**, beyond hosting dropdowns?
- Do IAM/OAuth setups enforce **least privilege, tenant fences, field/action caps, and revocation**?
- Did I run **synthetic Tenant A/B isolation and negative role tests** inside authorized scopes?
- Do I audit **customer-owned connector scopes** alongside vendor RBAC capabilities?
- Did I verify **KMS/key custody, decrypt rights, backups, and plaintext logs** rather than stopping at TLS?
- Do I prioritize **dropping/projecting upfront**, preserving sensitivity under masking/tokenization?
- Did I check **headers, URLs, free text, attachments, JSON paths, and serializer drift**?
- Do I track **logs, APMs, crash trackers, search indexes, AI traces, and DLQs** as persistent copies?
- Did I inspect **raw response logs, debug modes, webhook retries, and DLQ TTLs**?
- Does the vendor inventory cover **primaries, derivatives, search, caches, exports, backups, versions, and subprocessors**?
- Do retention rules anchor to **record classes, purposes, triggers, and holds** instead of labels alone?
- Can the vendor execute **access, correction, deletion, and restriction** cleanly per record scope?
- Do I recognize **API delete success** never verifies backup or derivative copy erasure?
- Do DR restores **reapply current deletions, corrections, labels, and ACLs** pre-serving?
- Are **incident notifications, cooperation, and affected-scope forensics** cleanly defined?
- Do I avoid equating **missing logs with zero access**?
- Do emergency continuity fallbacks preserve **narrow data contracts** rather than dumping full DBs?
- Do exit plans enforce **returns, OAuth/SSO/guest revocations, copy disposal, and subprocessor checks**?
- Do evidence manifests bind **claims, exact services/periods, evidence types, assurances, and limits**?
- Do findings cite **`controlRef`, affected categories, severity, owners, remediation, and closure proof**?
- Are **`APPROVE_WITH_CONDITIONS`** limits technically enforced at runtime?
- Do critical `UNKNOWN` gaps trigger **`RESTRICT`/`REVIEW`** rather than default `PASS`?
- Do triggers cover **new fields, scopes, AI features, subprocessors, regions, breaches, retention, and contracts**?
- Do metrics measure **flows, field necessity, coverage, permission drift, and copy backlogs** instead of PDF counts?
- Did I keep **live PII, secrets, and confidential vendor reports** out of open logs and QA tickets?
- Does my final report separate **observed facts, vendor attestations, and `UNKNOWN` gaps**?
- Can I explain clearly **why a vendor can handle status metadata while remaining barred from raw identity documents**?

## 48. Learning outcomes and minimum vendor audit dossier

Teams applying vendor audits within **Security Data Protection – Classification & Minimization** should maintain at least four core artifact groups:

1. **Vendor data-flow inventory and field necessity matrix:** vendors/services/features, source categories and labels, purposes/actions, fields/rows, tenants, recipients/subprocessors/regions, and copy lineage.
2. **Contract/assurance/evidence register:** DPAs/SOWs, required controls, independent assurance scopes, configuration/technical test results, claims/limitations, and evidence review cadences.
3. **Policy/decision/finding records:** risk tiers, inherent vs residual risk, go/no-go blockers, `APPROVE`/`CONDITIONAL`/`RESTRICT`/`REJECT`/`SUSPEND` scopes, owners, mitigations/exceptions/expiries, and closure proof.
4. **Runtime/lifecycle/exit verification:** live egress payloads, IAM/OAuth entitlements, locations/logs/AI/backups, retention/correction/deletion/restore checks, drift monitoring, data returns, and offboarding outcomes.

Without **(1)**, you never know what vendors truly receive; without **(2)**, certificates create false comfort; without **(3)**, findings fail to curb runtime permissions; without **(4)**, excess copies linger and get misused long after approvals settle.

### Expected outcomes

Learners can **scope vendor audits per concrete data flow**, align classifications against purposes and recipients, map vendor/subprocessor copy lineage, evaluate **necessity/minimization, IAM, encryption, masking, telemetry, residency, retention, deletion, backup/restore, breach response, and offboarding**, separate **self-assertions, contracts, assurance reports, and technical tests**, and author **YAML policies, JSON evidence manifests, SQL governance catalogs, decision pseudocode, Mermaid workflows, test matrices, KRIs, and case studies** yielding strictly evidenced, clearly bounded conclusions.

**Conclusion:** A vendor audit is neither a one-time procurement survey nor a folder of PDF certificates. It is a **continuous, relationship- and version-scoped data control loop** starting with **minimizing shared data upfront**, continuing through **verifying privileges, purposes, recipients, copies, and evidence**, and closing with **change tracking, lifecycle compliance, and auditable offboarding**. Every outbound flow must prove **right data, right recipient, right purpose, right scope, and verifiable duration**.
