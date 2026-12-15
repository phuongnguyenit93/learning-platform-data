# International transfer

## 1. What is an international transfer?

An **international transfer** (cross-border data transfer) is the act of transferring, granting access to, permitting processing of, or making data usable by a party or system in **another country or jurisdiction**. Depending on applicable law, the legal definition of "transfer" varies: some regimes focus on disclosure to a **separate receiving organization** abroad, while others impose additional duties on **extraterritorial processing, storage, or remote access**. Never deduce a single legal rule for all jurisdictions solely from a network diagram.

For example, an application hosting its database in Country A might allow vendor support in Country B to **connect remotely and read customer records**, a cloud provider in A might **replicate backups to C**, and an AI service in D might ingest **prompts containing names/phone numbers**. Every data path must be mapped and checked for **necessity, purpose, data types, actor permissions, recipients, actual processing locations, contractual assurances, technical safeguards, and lifecycle**.

The **"International transfer"** lesson belongs to the **Third-party** chapter in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope covers designing **classification and data minimization** policies — from inventorying, sensitivity labeling, defining usage purposes, and scoping sharing to **masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the full lifecycle**. Here, the core principle is to **minimize data crossing borders** and never treat **a contract or a region dropdown** as proof that all recipients and copies are under control.

**Legal scope:** References to GDPR, adequacy, Standard Contractual Clauses (SCCs), Binding Corporate Rules (BCRs), Transfer Impact Assessments (TIAs), or Vietnamese regulations illustrate concepts and workflow design only. **Actual legal obligations, valid mechanisms, forms, filings, deadlines, exemptions, recognized countries, and local storage mandates must be verified by Legal/Privacy against currently effective laws, specific party roles, and exact data categories.** This guide is not legal advice for any specific transaction.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **data residency, sovereignty, international transfer, remote access, onward transfer, and localization**.
2. Map **source -> field/category -> purpose -> recipient/processor/subprocessor -> region -> copy/lifecycle**.
3. Identify transfers occurring via **APIs, cloud infrastructure, SaaS, support, CI, logs, telemetry, AI, analytics, DR, and backups**.
4. Distinguish **legal basis for processing** from **transfer mechanisms/safeguards** and transparency duties.
5. Describe concepts such as **adequacy, contractual safeguards, SCCs, BCRs, and derogations/TIAs** without assuming automatic applicability.
6. Choose **no transfer, aggregation, field minimization, tokenization, encryption, or restricted access** depending on the purpose.
7. Design **vendor/subprocessor due diligence**, contracts, audit rights, incident notifications, and onward-transfer reviews.
8. Analyze **remote access, support, key management, region failover, provider logs, and AI/model routing**.
9. Design **policy-as-code, transfer registers, authorization gates, evidence ledgers, and retry/exception workflows**.
10. Govern **retention, deletion, legal holds, backfills, DR restores, and external copies**.
11. Build test plans and KPIs proving actual enforcement rather than relying on dashboards or paper commitments.
12. Solve partner data-transfer case studies while accurately flagging remaining `UNKNOWN` gaps.

## 2. Concepts that must be kept distinct

| Concept | Practical meaning | Common confusion |
| --- | --- | --- |
| **International transfer** | Data transferred/disclosed/accessed cross-border under applicable rules | Checking only outbound IPs |
| **Data residency** | Where data/replicas/processing systems are physically or logically hosted | Assuming storage in A stops reads from B |
| **Data localization** | Specific laws/policies requiring storage or processing within a territory | Assuming every dataset must be localized |
| **Data sovereignty** | Jurisdiction and legal control attached to data/systems | Assuming local cloud regions settle everything |
| **Onward transfer** | Recipient forwards data to another processor or recipient | Checking only first-tier vendors |
| **Remote support access** | Personnel/vendors outside the territory accessing data | "No file export means no transfer" |
| **Processing purpose** | Valid business task requiring the data | Thinking a transfer mechanism grants purpose |
| **Legal basis** | Lawful ground to process data under applicable law | Equating it with an international transfer mechanism |
| **Transfer mechanism** | Legal ground/safeguard satisfying international transfer rules | Assuming one mechanism covers all countries |
| **Technical safeguards** | Encryption, field minimization, IAM, access gates | Thinking tech replaces legal/contract duties |
| **Transfer impact assessment** | Assessing real risks and safeguard efficacy in context | Checking a box and filing away |
| **Data processing agreement** | Agreement defining roles, purposes, safeguards, processing duties | Assuming a DPA permits every use case |
| **Data transfer register** | Ledger tracking data flows, decisions, and evidence | Mere vendor name list |

### 2.1. Residency does not determine who can read data

A cloud bucket in A can be read by **admins in B, support staff in C, or attackers abusing compromised credentials**; backups may replicate to D. Map **storage locations, runtime compute, control planes, support access, key access, backups/replication, and telemetry** separately.

### 2.2. HTTPS/TLS does not establish transfer validity

HTTPS protects data in transit against certain network adversaries. Once a vendor receives plaintext or holds decryption rights, **purpose, field necessity, contracts, recipients, retention, and applicable jurisdictions** still govern validity. `TLS=true` never authorizes a transfer.

### 2.3. Transfers do not require sending whole records

Returning a single `customer_status` field via API to a foreign SaaS may still fall in scope if the field or opaque reference links back to an individual. Conversely, properly protected aggregates can substantially lower risk; whether data remains personal depends on **re-identification risk and context**, never column names alone.

## 3. Identifying data objects, sensitivity labels, and categories

A classification and minimization program starts with a **data inventory**, not a cloud provider region list.

| Sample data asset | Category | Illustrative label | Transfer risk |
| --- | --- | --- | --- |
| Published product catalog | `published_content` | `PUBLIC` | Licensing, IP, integrity |
| Internal deployment metadata | `operational_internal` | `INTERNAL` | Security architecture exposure |
| Customer email/phone | `personal_contact` | `CONFIDENTIAL` | Direct identifiers |
| Shipping address | `personal_location` | `CONFIDENTIAL` | Physical location/linkability |
| Financial account details | `financial_record` | `CONFIDENTIAL`/`RESTRICTED` per policy | Financial harm, regulated data |
| Identity document/scan | `identity_document` | `RESTRICTED` | Identity misuse / high sensitivity |
| API key / private signing key | `authentication_secret` | `RESTRICTED` | Credential compromise |
| Support ticket free text | `unstructured_personal_content` | `UNKNOWN` -> classify | Hidden PII/credentials |
| Analytics cohorts | `derived_aggregate` | Based on inference risk | Small-group disclosure |
| Pseudonymous customer ref | `linkable_identifier` | `CONFIDENTIAL` per context | Joinability/re-identification |
| Model prompt/vector | `derived_sensitive` | Follows source and content | Embedding/memorization risk |
| System query logs | `audit_telemetry` | Potentially mixed | Leaked params/IDs |
| Backups/snapshots | `mixed_source_data` | Inherits effective categories | Long-lived copies |
| Generated test fixtures | `synthetic` | `INTERNAL` | Only if genuinely non-linkable |
| Encrypted archive | `underlying_category`/`UNKNOWN` | Never lowers sensitivity label | Key recipients / scan blind spots |

### 3.1. A single label does not define all transfer conditions

Two records both labeled `CONFIDENTIAL` may differ in **purpose, subject country, controller/processor role, retention, lawful basis, and contract**. Policies require **label + category + purpose + jurisdiction + recipient + lifecycle**, never a blanket rule like "`CONFIDENTIAL` may go anywhere in Asia."

### 3.2. Metadata can also be personal data

A `customer_ref`, `device_id`, location bucket, or HMAC'd email can remain **linkable** without showing a name. A small-cohort analytics dashboard can reveal an individual's status. Never re-label hashed or tokenized data as `PUBLIC`.

### 3.3. UNKNOWN / UNSCANNABLE content

An encrypted ZIP, free-text field, audio/video file, or unreadable PDF cannot be declared "PII-free." Cross-border transmission requires **restricted review or blocking/treating at the highest plausible category** per policy and action — never use un-scannability as a bypass.

## 4. Transfer mapping: one activity spans multiple hops

The proper unit of analysis is the **transfer flow**, not merely the vendor. Each flow captures **source, data elements, actor, origin, destination, action, purpose, recipient, subprocessor, keys, retention, and copies**.

~~~mermaid
flowchart LR
    SRC[(Source records and verified category)] --> APP[Source-side purpose and field projection]
    APP --> POLICY[Transfer authorization + legal/safeguard gate]
    POLICY -->|Allowed| API[Approved gateway/transport]
    POLICY -->|Denied/unknown| STOP[Block, restrict or review]
    API --> VENDOR[Named third-party recipient]
    VENDOR --> SUB[Approved subprocessor]
    VENDOR --> SUPPORT[Remote support access]
    VENDOR --> LOGS[Telemetry and support logs]
    VENDOR --> BACKUP[Backup, DR and replica]
    VENDOR --> AI[Model/API/tool if approved]
    SUB --> COPIES[Additional derived copies]
    LOGS --> COPIES
    BACKUP --> COPIES
    AI --> COPIES
    COPIES --> LIFE[Retention/deletion/hold ledger]
~~~

### 4.1. Questions for every arrow

1. **Who:** Who sends, who receives, which organization or staff, and in which role?
2. **What:** Which fields/categories, record counts, raw data or aggregates?
3. **Why:** What is the intended task/purpose, lawful basis, and necessity?
4. **From where to where:** Which jurisdictions and **actual execution/storage/access locations**?
5. **How:** API, secure file drop, SaaS UI, remote support, model prompt, or replication?
6. **Mechanism:** Which legal transfer pathway, contract, safeguards, and vendor approvals?
7. **How long:** Purpose window, retention, deletion/hold, and provider-specific backups?
8. **Proof:** Contracts, policy versions, recipient identities, minimized logs, readback?
9. **Where next:** Onward transfers, analytics, training, logs, support, and subprocessors?
10. **On change:** Do new recipients, regions, scopes, or versions trigger review?

### 4.2. One vendor can have multiple flows

A CRM SaaS might ingest **contact uploads** in region A, emit **billing telemetry** to B, and permit **support access** from C. One entry "CRM -> A" is insufficient; split paths wherever **recipient, purpose, location, or retention** differs.

### 4.3. Bidirectional mapping

Document both **outbound** (company data flowing to third parties) and **inbound** (third-party data ingested and processed/forwarded onward). Inbound datasets can carry **license, contractual, origin-jurisdiction, or purpose restrictions**; never assume free rein to pass them to external cloud AI tools.

## 5. Commonly overlooked international transfer paths

| Data path | Example | What must be verified |
| --- | --- | --- |
| Cloud object replication | Bucket A replicates to C | Destination region, keys/ACLs, copies |
| Multi-region DB/DR | Replica in another region | Scope/version/retention/restore |
| Vendor remote support | Support in B reads live records in A | Access, authority, session controls |
| SaaS API webhook | CRM pushes event to partner | Exact tenant, fields, endpoint |
| Analytics export | Raw rows shipped to warehouse B | Source projection, recipient, purpose |
| AI prompt/tool call | Customer case sent to model in D | Provider/tenant, retention, tool telemetry |
| Embedded SDK | Third-party SDK collects device data | Hidden recipients, consent/purpose |
| Browser/app telemetry | Crash reports carrying request params | Field/log minimization |
| Email/attachments | Support team mails workbook | Approver, recipient, DLP |
| Developer support tickets | Raw screenshots/logs in SaaS | Restricted evidence handling |
| Collaboration suites | Sharing files with foreign guests | Effective ACLs and onward sharing |
| CDN/caches | Multi-region cached previews | Edge locations and invalidation |
| DNS/message metadata | Query strings / customer refs | Data categories, logs |
| CI/CD diagnostics | Live data inside build artifacts | Runners/providers/regions |
| Backup vendors | Snapshots stored elsewhere | Copy register, recovery, expiry |
| LLM RAG indexes | Embeddings/docs stored at provider | Linkability, memorization, deletion |
| Data labeling vendors | Contractors reviewing documents | Workforce location, access windows |
| Fraud screening APIs | Payment signals sent to provider | Necessary fields/roles/legal basis |
| Payment processors | Card/payment data sent to provider | Role/contract/sectoral rules |
| Contracting data | External partners exporting raw records | Contracts, onward transfers, TTL |

### 5.1. Remote access carries distinct legal significance

Foreign staff accessing data hosted locally may not be labeled a "transfer" identically under every statute, yet it **is always an access path needing review**. Under applicable law, Legal determines transfer scope and mandatory safeguards. Engineering still tracks **who, where, when, why, which fields, and bytes accessed**.

### 5.2. Our own vendor logs are not "out of scope"

A/B testing, APM, crash reporting, proxies, CDNs, and support telemetry often store **raw request URLs, headers, bodies, or SQL bind parameters**. Classify them as **derived copies / recipient processing** and minimize at the source rather than hoping DLP scrubs them downstream.

### 5.3. Automatic failover is a latent transfer

A "region A" provider may fail over automatically or route support tickets to another region depending on contracts and configuration. Verify **actual deployment settings and subprocessor/service terms** rather than assuming universal behavior across vendors. Test **failover paths, backup restores, and emergency operations** within authorized bounds.

## 6. Legal roles and party responsibilities

Obligations often hinge on whether organizations act as **controllers, joint controllers, processors, subprocessors, independent third parties, or analogous roles under local law**. Providing an API does not automatically make a vendor a processor.

### 6.1. Roles must be verified per purpose

| Illustrative relationship | Questions to clarify |
| --- | --- |
| Controller -> processor | Instructions, contract, technical/organizational controls |
| Processor -> subprocessor | Authorization, flow-down obligations, onward transfers |
| Controller -> independent controller | Which purpose and basis does each party determine? |
| Joint controllers | Allocation of duties, notices, and subject rights |
| Internal group entities | Separate legal receiving entity / cross-border grants? |
| Remote workforce | Who is the employer/controller; where does access occur? |
| Hosting provider | Rights over content, logs, and support access? |
| AI provider | Acting strictly as processor or reusing data for own purposes per terms? |

### 6.2. Roles can shift per service feature

A platform may act as a processor for core application records while acting as an **independent controller** for certain account, telemetry, or security logs under contract/law. Never read one general DPA and assume every feature shares the same legal role.

### 6.3. Data owners and transfer owners

Each flow needs a **business owner** justifying necessity, **data owner** approving fields, **Privacy/Legal** confirming lawful transfer, **Security** verifying safeguards, **Vendor/Procurement** governing contracts, **Platform/IAM** enforcing technical controls, and **Records** overseeing lifecycle.

## 7. Legal basis for processing differs from international transfer mechanisms

An organization may hold a valid basis to process data domestically while still lacking a **valid mechanism/safeguard to transfer it abroad**. Conversely, an SCC or contractual safeguard does not manufacture permission to process data for arbitrary purposes.

### 7.1. Two independent decision layers

1. **Processing lawfulness/purpose:** Are we authorized to collect/process these fields for this task under applicable law, notices, and contracts?
2. **International transfer compliance:** Do a valid international transfer pathway and required safeguards/assessments cover this exporter–importer–jurisdiction–data combination?

Add **security controls and retention/deletion duties** on top — never pick one layer and skip the other.

### 7.2. Consent is not a default catch-all

In some regimes, consent can apply to processing or narrow transfer exceptions, yet **generic consent cannot automatically authorize long-term transfers to every partner**. Evaluate **specificity, validity criteria, disclosures provided, withdrawal/limitation mechanisms, service necessity, and transfer mechanisms** under relevant law.

### 7.3. Transfers never permit purpose expansion

If a carrier receives **contacts strictly for delivery**, it may not repurpose those contacts for marketing without a distinct valid basis and permission. Cross-border flows require **purpose-bound recipient contracts**, not merely a country whitelist.

### 7.4. Exception clauses require narrow scrutiny

Some frameworks provide specific **derogations/exceptions** under strict conditions; these tend to be narrow and unsuitable for repetitive, large-scale transfers. Never turn an emergency-incident derogation into a permanent allowlist.

## 8. Common international transfer mechanism models

The table below outlines **concepts**, not legal rulings on which rules govern any concrete transaction.

| Mechanism / safeguard group | General idea | What to verify |
| --- | --- | --- |
| **Adequacy** | Certain laws recognize equivalent protection at the destination | Decision scope, country/entity/sector coverage, and effective date |
| **Standard Contractual Clauses (SCCs)** | Officially recognized model contractual terms | Correct module/parties, annexes, practical effectiveness, supplementary measures |
| **Binding Corporate Rules (BCRs)** | Binding intra-group governance rules approved under recognized schemes | Approval status, covered entities, actual in-scope transfers |
| **Approved codes/certifications + commitments** | Recognized statutory transfer tools | Conditions, recognition scope, and enforceable commitments |
| **Specific derogations/exceptions** | Narrow case-specific exemptions | Purpose, necessity, frequency, notifications, and limits |
| **Local law-specific assessments/filings/approvals** | Country-specific dossiers, notifications, or regulator clearances | Effective law, regulator rules, scope, and exemptions |
| **Data localization** | May restrict transfers or require local copies/processing | Covered data categories, activities, and actual enforcement |
| **Contractual DPA/security clauses** | Supplementary processing and security commitments | Whether sufficient as a standalone transfer mechanism locally |
| **Technical/organizational safeguards** | Encryption, pseudonymization, access controls | Extent to which practical risks are actually mitigated |

### 8.1. Example in the GDPR context

For certain transfers under GDPR, legal frameworks consider **adequacy decisions**, **appropriate safeguards** like **SCCs/BCRs**, and **derogations** under qualifying criteria, coupled with evaluations of practical protection and **supplementary measures** where warranted. **Do not treat this summary as exhaustive** or overlook legal/regulatory developments. Always verify specific **exporters/importers, roles, recipients, data categories, and onward transfers**.

### 8.2. Never infer transfer validity solely from vendor nationality

A vendor incorporated in a jurisdiction with favorable recognition still fails if **actual processing, subprocessors, onward transfers, or remote support** operate outside approved coverage. Check **exact receiving legal entities and processing/access locations**, not merely billing addresses.

### 8.3. Assessments in Vietnam

For personal data connected to Vietnam, **consult and apply currently effective laws, regulations, and official guidance governing personal data protection, cross-border transfers, impact assessments/filings, processor roles, and sector-specific rules**. Never assume a foreign DPA or SCC automatically satisfies Vietnamese statutory duties. This guide **does not assert fixed forms, deadlines, or statutory thresholds**, which Legal must verify at transaction time for the exact data scope.

### 8.4. Conflicting legal obligations

A partner may face **compelled government disclosure requests in its operating jurisdiction** alongside contractual confidentiality duties. Perform **risk/legal assessments, include challenge/notification clauses where lawful, assess technical feasibility, and define fallbacks** — never promise immunity from disclosure under all foreign laws.

## 9. Transfer Impact Assessments (TIAs) and risk evaluation

"TIA" is a term commonly used in certain transfer regimes, describing **a practical evaluation of whether safeguards stay effective once data resides in or is accessed from the destination**. It does not replace separate statutory duties like **DPIAs, regulatory filings, or vendor security assessments** where required.

### 9.1. Assessment structure

1. **Data flow facts:** exporter/importer roles, categories, subjects, purpose, volume, destination, onward parties.
2. **Transfer mechanism:** verified legal basis/clauses matching exact scope.
3. **Destination legal/practical context:** risks affecting protection and individual rights.
4. **Technical controls:** encryption, key custody, pseudonymization, plaintext exposure, logging, isolation/region controls.
5. **Organizational/contractual controls:** access approvals, transparency, incident response, audits, subprocessors, government-request handling.
6. **Residual risk:** unresolved exposures, unknowns, and verification limits.
7. **Decision:** approve within scope, require extra safeguards, suspend, deny, or adopt a no-transfer design.
8. **Review triggers:** changes in law, providers, locations, recipients, data categories, or keys.

### 9.2. Risk assessments must reflect actual architecture

Assessments cannot stop at "cloud compliant, encrypted at rest." Ask **who controls keys, who can invoke decrypt, where support teams sit, what backup access paths exist, whether logs carry raw values, and whether the vendor needs plaintext to run the service**.

### 9.3. Never score risk by country alone

Country context matters, yet cannot replace **data categories, purpose, service design, access rights, encryption posture, safeguards, and subprocessor chains**. A blanket country allowlist can simultaneously over-restrict public content and under-protect identity scans.

### 9.4. Assessments expire when conditions shift

A TIA/approval for an earlier product version becomes stale once the vendor launches a **new AI feature, support hub, subprocessor, failover region, or default logger**. Record **approval version, evidence review date, and event-driven triggers** rather than treating TIAs as permanent certificates.

## 10. Data minimization prior to international transfers

The cleanest risk reduction is **not sending unnecessary data across borders**. Even an airtight contract never turns dumping an entire table into a minimal transfer.

### 10.1. Transfer minimization ladder

1. **No transfer:** compute locally at the source and emit only results requiring zero personal data abroad where feasible.
2. **Aggregate/coarse output:** emit only counts, status buckets, or vetted statistical aggregates post-disclosure check.
3. **Field projection:** select strictly the columns, rows, and timeframe needed for the task.
4. **Pseudonyms/tokens:** transmit opaque scoped tokens so authorized recipients resolve values through gated resolvers only when needed.
5. **Protective transformation:** apply redaction, masking, generalization, or encryption where suitable.
6. **Restricted minimal raw subset:** solely when essential for business purpose and backed by verified mechanisms/safeguards.
7. **Reject/redirect:** block if adequate protection or valid transfer authority cannot be established.

### 10.2. Source-side projection over "send full then delete"

If a delivery partner needs **shipment ID, delivery window, and active-shift contact**, never ship **full CRM profiles, payment histories, KYC scans, or support notes** hoping the partner discards extras. Unneeded data already hit wire logs, intermediaries, and vendor ingestion stores.

### 10.3. Row scoping matters as much as column scoping

Permission to read `phone` does not permit exporting **100,000 contacts** when only 200 shipments are active. Enforce **actor–tenant–record–purpose limits, active time windows, exact recipients, per-request caps, and cumulative budgets**.

### 10.4. Fields inferred from sensitive data

A status like `FRAUD_REJECTED`, insurance eligibility tier, or health risk flag can remain sensitive despite brevity. Minimization must evaluate **semantic meaning and inference risk**, not byte size.

### 10.5. Avoid free text and attachments by default

Free-text tickets, PDFs, images, and audio frequently hide unindexed PII and secrets. Transmit **vetted specialized artifacts** only when necessary; otherwise prefer **safe reason codes, redacted excerpts, and scoped document viewers** while checking hidden metadata.

## 11. Pseudonymization, encryption, and key custody

**Pseudonymization** and **encryption** conditionally lower risk, yet never magically strip personal-data status or waive transfer duties.

### 11.1. Boundaries of pseudonymization

Sending only `opaque_customer_ref` without the lookup table lowers direct exposure versus raw email. However, if the vendor holds auxiliary attributes, lookup APIs, predictable IDs, or joinable datasets, re-identification remains feasible. Evaluate **linkability, frequency, key/mapping custody, and other datasets held by the recipient**.

### 11.2. Encryption at rest and TLS

Both protect bytes in specific states, yet any SaaS displaying or scoring customer records must decrypt plaintext. Whenever the vendor controls keys or holds runtime/admin plaintext access, **transfer risk persists**. Inspect **who can decrypt, key grants, backups, support sessions, and plaintext logs**.

### 11.3. Pre-transfer encryption when recipients need zero plaintext

For pure storage or relay workflows, **client-side encryption with keys outside the recipient's reach** can offer stronger protection. Analyze **metadata leakage, searchable columns, key lifecycle, restores, authorized decoders, and cryptographic soundness** — never assume "BYOK" prevents vendor decryption.

### 11.4. Overbroad shared keys

If one KMS key unlocks an entire dataset, a processor holding broad decrypt grants can inspect out-of-purpose records. Prefer **scoped key domains/contexts, envelope encryption, and audited grants** where helpful, never letting `"encryption enabled"` mask broad access chains.

### 11.5. Data disposal and cryptographic erasure

Disabling a key never deletes **downloaded plaintext, decrypted caches, vendor logs, or unencrypted extracts**. Cryptographic erasure helps only after verifying **key exclusivity, key replicas, surviving plaintext, and legal holds**. Report strictly **by verified scope**, avoiding global erasure claims without proof.

## 12. Vendor and subprocessor due diligence

**Vendor due diligence** verifies what data a vendor receives, where it processes it, under whose authority, which subprocessors participate, and whether contractual/technical duties actually work.

### 12.1. Practical questionnaire

| Topic | Evidence questions |
| --- | --- |
| Legal identity | Which exact legal entity, account, and tenant receive data? |
| Role | Controller, processor, or subprocessor per specific purpose? |
| Destinations | Where reside storage, compute, support, and DR? |
| Subprocessors | Official list, purposes, countries, change notice mechanism? |
| Purpose | Any independent reuse for analytics, training, or marketing? |
| Categories | Permitted PII, identity evidence, secrets, derived data? |
| Access | Workforce roles, privileged support, JIT/JEA sessions? |
| Encryption | Key custody/decrypt rights in transit, at rest, and in backups? |
| Audit | Access logs, export events, retention evidence? |
| Deletion | Workflows, SLAs, backups/restores, deletion receipts? |
| Security incidents | Notification channels, timelines, evidence, cooperation? |
| Government requests | Transparency, challenge, and notification policies where lawful? |
| Data subject rights | Assistance for access, correction, and deletion? |
| Exit/portability | Minimal safe return/export without orphan copies? |
| Product changes | Triggers for new AI features, regions, or subprocessors? |
| Independent assurance | Audits/certifications and their exact *scope*? |

### 12.2. Vendor risk exceeds certificate checklists

SOC 2 / ISO certifications assist security reviews but must be inspected for **scope, audit period, tested controls, and carve-outs**. Certifications never verify transfer mechanisms, data minimization, purpose limitation, or approved subprocessor chains.

### 12.3. Subprocessor changes

Agreements vary on **advance notice, objection windows, and approval requirements** across laws and negotiated terms. Maintain a **subprocessor register and change-watch process** linked to classifications, purposes, and regions — never file a static onboarding PDF and forget it.

### 12.4. Partners with independent purposes

If a partner leverages data for autonomous decisions or proprietary products, it may not act as a processor for that use case. Legal must review **data usage, decision control, and notices/rights**; technical owners must never slap "processor" on an entity just to reuse a generic DPA.

## 13. Contracts, transfer annexes, and execution duties

Effective contracts tie **legal commitments** directly to **testable architectures and controls**.

### 13.1. Clause groups to review

- **Data categories, subjects, purposes, and documented instructions**.
- **Party roles, permitted legal entities/locations**, and onward transfer limits.
- **Required transfer mechanisms and annexes**, where applicable.
- **Technical/organizational safeguards**, encryption, and key/access governance.
- **Data minimization and bans on unauthorized secondary use**.
- **Subprocessor authorization, change notice, and flow-down duties**.
- **Incident notifications/cooperation**, evidence sharing, and legal/contract timelines.
- **Assistance with data subject requests**, corrections, and deletions.
- **Retention, termination return/deletion, backup residuals, and legal holds**.
- **Audit/assurance rights**, documentation, and escalation workflows.
- **Government access request handling**, where legally permitted.
- **Service change notices** covering regions, logging, AI features, and data-use updates.
- **Exit plans, portability, reverse transfers, and validated disposition**.

### 13.2. Valid paperwork still demands valid deployment

If a contract bars support access from outside an approved region while IAM grants global support admins plaintext console access, **runtime enforcement fails compliance**. Audit **effective privileges, support locations, service identities, and live settings**.

### 13.3. Contracts have lifecycles

Contract expirations, subprocessor swaps, or expanded purposes can invalidate old transfer approvals. Transfer registers must record **contract versions, effective dates, named entities, and periodic reassessments** rather than a static `approved=true` flag.

## 14. Enforcement architecture: before, during, and after transfer

Effective enforcement gates run **before publish/share/export**, never solely via post-hoc leak alerts after data already landed at a vendor.

~~~mermaid
flowchart TD
    TASK[Verified actor/task/purpose] --> SCOPE[Source record, tenant, classification, lifecycle]
    SCOPE --> PROJECT[Select minimum fields, rows, precision]
    PROJECT --> LEGAL[Legal/transfer mechanism and risk decision]
    LEGAL --> RECIPIENT[Exact recipient, region, processor, subprocessor]
    RECIPIENT --> CONTROL[API/egress/identity enforcement policy]
    CONTROL -->|Allow scoped| TRANSFER[Secure transport and approved destination]
    CONTROL -->|Unknown/deny| STOP[Block or restricted review]
    TRANSFER --> ACK[Transport acknowledgment and operation record]
    ACK --> VERIFY[Recipient/copy/access confirmation where available]
    VERIFY --> LIFE[Retention, access revoke, deletion, hold, exit]
    LIFE --> AUDIT[Metadata-only evidence and residual status]
~~~

### 14.1. Typical Policy Enforcement Points (PEPs)

| PEP | What it blocks | Limitation |
| --- | --- | --- |
| Source API/repository | Field/row/category projections | Cannot stop vendors misusing received data |
| Export service | Approved record scopes/recipients | Direct DB scripts can bypass |
| API gateway | Routes, authn, basic header/body checks | Alternate service-to-service egress paths |
| Egress proxy/SWG | Certain web traffic/uploads | Encrypted/native apps and API blind spots |
| SaaS/CASB connector | Share permissions, discovered files | Detection/remediation lag |
| Cloud IAM/region policy | Region/account/resource actions | Blind to semantic PII inside allowed payloads |
| KMS/key grants | Decryption ability | Leaves surviving plaintext copies untouched |
| AI tool gateway | Prompt/tool projection, model routing | Direct SDK calls bypassing gateway |
| Broker/queue ACLs | Publish/subscribe principals | Does not inspect individual record fields |
| Recipient contracts/audits | Purpose and onward-use duties | Requires vendor compliance and verification |

### 14.2. Application-level minimization comes first

If an application only needs to emit `delivery_status`, never send model prompts or full customer profiles outbound. Egress DLP serves as a **backup layer** — never expect regex scanners to sanitize thousands of deeply nested records accurately.

### 14.3. Action-specific authorization

Production `READ` differs from `EXPORT`, `WEBHOOK_SEND`, `REMOTE_SUPPORT_VIEW`, `AI_PROMPT`, `REPLAY`, and `BACKUP_REPLICATION`. Holding read rights never implies cross-border export rights. Policies must bind **actor, action, resource, purpose, recipient, and location**.

### 14.4. Risk-based fail closed does not mean "halting all business"

When a registry lacks verified recipient or legal mechanism evidence, flows carrying `RESTRICTED` or personal data should **deny or queue for review** instead of failing open. Provide **synthetic paths, aggregate/no-transfer fallbacks, or local processing options** to preserve business continuity safely.

## 15. Cloud regions, compute, support, and control planes

Cloud "regions" usually identify **where specific compute/storage resources run** — never assume every derivative copy and human access path stays inside that region.

### 15.1. Location dimensions to separate

| Component | Questions |
| --- | --- |
| Primary database | Physical/logical region of tables and replicas? |
| Object storage | Bucket region, versioning, cross-region replication? |
| Compute/serverless | Region running plaintext-processing code? |
| Managed analytics | Where do query engines execute and stage results/temps? |
| Logging/APM | Do logs, traces, or crash dumps cross into other regions? |
| Key management | KMS region, who invokes decrypt, external key custody? |
| Support/control plane | Where sit admins/support staff; are remote sessions audited? |
| Backup/DR | Replication regions, cross-account backups, immutability, restore targets? |
| CDN/edge | Which edge nodes cache previews and access logs? |
| SaaS tenants | Which product features respect residency settings? |
| AI inference | Where reside model serving, prompt logs, vector stores, tool calls? |
| CI/builds | On which runners/registries sit build artifacts and test data? |

### 15.2. Verify actual effective configuration

IaC may specify Region A while a plugin or managed add-on defaults to **Region B**, or a DR job quietly replicates cross-region. Inspect **provider resource inventories, policies, effective accounts/projects/tenants, runtime routing telemetry, and restore tests** rather than trusting marketing sheets.

### 15.3. Data plane vs control plane

The data plane handles payload bytes; the control plane handles orchestration, config, and admin UIs. Control-plane logs, API requests, resource names, and support tickets can expose **personal or linkable identifiers**. Map both **metadata categories** and remote admin/support access.

### 15.4. Multi-region resilience is not exempt from transfer rules

Disaster recovery is vital, yet still requires **necessity checks, contracts, transfer mechanisms, residency reviews, encryption, key/permission controls, backup lifecycles, and restore validation**. Never slap a "DR" label on a bucket to skip review.

### 15.5. Cloud-native cross-account copies

A service principal holding `CopyObject` or snapshot-sharing grants to a foreign account can exfiltrate data outside browsers entirely. Enforce **IAM restrictions, resource policies, allowed account lists, guardrails, and audits**. Network security groups do not guard sensitive object contents against IAM copy grants.

## 16. Multi-tenant SaaS, accounts, and regional features

A SaaS vendor spans multiple **legal entities, tenants, workspaces, projects, and feature toggles** carrying distinct data-handling rules.

### 16.1. Exact recipients matter more than domain names

Partners may hold enterprise workspaces alongside personal free accounts under the same vendor domain. Never whitelist **all uploads to `vendor.com`** when only one specific tenant/project is approved. Verify **exact recipient account, registered tenant ID, purpose, configured residency region, share ACLs, and connected apps**.

### 16.2. Interconnected SaaS applications

A CRM may connect to helpdesks, email tools, file drives, BI suites, AI summarizers, and ticket exporters. One broad OAuth app can copy **the entire contact directory** even though the transfer register lists only the CRM. Inventory **authorized integrations, OAuth scopes, tokens, external apps, and export APIs**.

### 16.3. User-level sharing

Public links, external guest invites, CSV exports, and "anyone with the link" settings trigger ad-hoc cross-border transfers outside formal pipelines. Pair **classification-aware sharing gates, tenant allowlists, DLP, link expiries, and permission readbacks**. Revoking a link later never proves downloaded copies vanished.

### 16.4. Default-enabled SaaS features

Feature updates can route raw tickets into new AI summarization or diagnostics pipelines automatically. Configure **change review triggers** for new features, subprocessor additions, and updated data-use terms; verify live **feature/tenant flags** rather than outdated onboarding notes.

### 16.5. Evaluating SaaS beyond server location

Recipients may reuse data for **model improvement, product analytics, or independent commercial purposes** under separate terms. Data owners and Legal must inspect scope — never assume "EU region" or "Enterprise tier" solves all secondary-use risks.

## 17. Third-party remote support and privileged access

A major transfer surface arises when **foreign support engineers or vendor specialists view production customer data** to troubleshoot tickets.

### 17.1. Designing minimal support access

1. Verify an open ticket/task and genuine business necessity.
2. Attempt **synthetic reproductions or safe metadata** first.
3. Grant only **case-scoped identities and least-privilege JIT/JEA sessions**.
4. Restrict **record/field scope, duration, downloads, clipboard, and file transfers** where technically supported.
5. Verify **support personnel identity, contractual location scope, and subprocessors**.
6. Mask/redact non-essential fields in UIs and logs.
7. Log **safe session refs, operations, approvals, and outcomes**.
8. Terminate sessions promptly, revoke grants, and inspect **exports/clipboard/attachments**.
9. Hold unavoidable raw forensic evidence inside **restricted vaults with reviewed retention**.
10. Evaluate **legal transfer obligations** whenever remote access falls under applicable rules.

### 17.2. Screenshots are a transfer surface

Sharing support screenshots easily leaks **names, addresses, record IDs, bearer tokens, and open browser tabs**. Use synthetic fixtures or crop/redact before sending — never paste raw HTTP dumps into vendor tickets.

### 17.3. Indirect support privileges

Vendor support teams may hold **diagnostic telemetry, DB query logs, runbook exports, or backup access**. Audit **effective access**, not merely UI labels saying "view-only" — some "view-only" tools still permit copying or snapshotting underneath.

### 17.4. Emergency access

Critical outages demand speed yet still require **documented break-glass procedures, restricted fields, post-event reviews, session auditing, and prompt revocation**, with Legal validating lawful transfer paths. "Incident" is never an unconditional bypass.

## 18. AI/model providers and transfers of prompts, tools, and embeddings

AI applications transfer data across borders through **prompts, retrieved RAG context, tool calls/results, file attachments, audio/image inputs, embeddings, prompt caches, evaluation sets, feedback, traces, and provider operations**.

### 18.1. Data paths to map

~~~mermaid
flowchart TD
    USER[Authorized task] --> GATE[Purpose and data policy gate]
    GATE --> RETRIEVE[ACL and version-filtered retrieval]
    RETRIEVE --> PROJ[Minimal fields/chunks + redaction]
    PROJ --> MODEL[Approved model/tenant/region]
    MODEL --> OUTPUT[Output classification and safe response]
    MODEL --> TEL[Provider telemetry/retention per contract]
    RETRIEVE --> INDEX[(Vector index / embedding store)]
    INDEX --> BACKUP[(Replicas and backup)]
    OUTPUT --> LOGS[Local app traces: metadata-only]
    TEL --> LIFE[Copies/retention/requests ledger]
    BACKUP --> LIFE
    LOGS --> LIFE
~~~

### 18.2. Models rarely need full identity records

When answering "when will my order arrive?", tools need only **safe order refs, status, delivery window, and reason codes** within authorization. Never feed **full profiles, KYC scans, payment tokens, or private notes** simply because the SDK accepts large JSON blobs.

### 18.3. Model routing and fallback

Routers may shift requests from Provider/Region A to B under high load, changing **recipients, legal mechanisms, data-use terms, and logging**. Enforce **approved destination policies and fail-safe behaviors** — never silently fail over to unapproved foreign endpoints just to protect latency.

### 18.4. Embeddings are not inherently anonymous

Embeddings of tickets, resumes, or medical notes can leak or allow reconstruction of source content. Vector databases hosted abroad may still fall within international transfer rules. Enforce **source classifications, access controls, retention, deletion/correction propagation, and model contracts**.

### 18.5. Training/secondary use differs from inference

Authorizing **user-task inference** never permits **model training, evaluation, human review, or marketing**. Inspect **exact product/account settings, contracts, processor roles, and onward transfers**; never assume "no training" equals zero retention or regional isolation.

### 18.6. Developer tools are also recipients

AI coding assistants inspecting **production SQL logs, support tickets, or source repositories** can trigger transfers. Enforce **synthetic-first data, approved enterprise tenants, workspace scoping, and sanitized snippets** — never paste live customer dumps into personal accounts.

## 19. Logs, security monitoring, and diagnostic transfers

Observability tools often export data developers overlook as business payloads: **query parameters, error messages, request bodies, headers, IP/device IDs, user IDs, tokens, and signed URLs**.

### 19.1. Pre-transfer logging rules

| Investigation need | Safe to emit | Omit by default |
| --- | --- | --- |
| API latency | Route template, status, latency bucket | Full URLs with email/query PII |
| DLP enforcement | Safe policy/decision/category codes | Raw matched customer values |
| Database performance | Query fingerprint, row-count bucket | Full SQL bind parameters |
| Authentication failures | Event class, safe principal ref | Passwords, tokens, cookies |
| Support incidents | Error class, synthetic reproducer | Full heap/core dumps |
| Cloud object operations | Safe asset ref, region/action | Full signed download URLs |
| AI request diagnostics | Model route, token counts, safe errors | Raw prompts, tool rows, file bytes |
| Data transfer audits | Origin/destination/recipient refs, outcomes | Raw source records |

### 19.2. Collector-side redaction is insufficient

If applications log full HTTP bodies and a collector in Country B scrubs them later, **raw data already crossed into B pre-redaction**. Minimize **inside apps/SDKs/sidecars within approved origin regions**, auditing default framework loggers, error handlers, and distributed tracing.

### 19.3. Balancing security monitoring

Fraud/incident detection logs may legitimately need identifiers. Establish a **scoped secure audit domain with allowlisted fields, strict ACLs, and bounded retention** — retain forensic evidence cleanly without cloning the entire customer DB into shared SIEMs.

### 19.4. Vendor breach telemetry

During incident debugging, vendors may ask for HAR captures, PCAPs, or core dumps. Each represents a **new data transfer activity**; emit only **sanitized minimal artifacts or restricted transfers** backed by approvals, purposes, recipients, retention, and evidence. "Vendor needs to debug" never grants carte blanche.

## 20. Encryption, key grants, and plaintext access

Evaluating technical safeguards requires checking **practical ability to access and decrypt plaintext**, not merely ticking an encryption checkbox.

### 20.1. Three key questions

1. **Who owns or controls keys/grants?** Exporter, processor, cloud provider, or external KMS?
2. **Who can invoke decrypt at runtime?** API roles, support admins, integrations, model pipelines?
3. **Where do keys and plaintext copies live?** Backups, memory, logs, temp files, DR zones, derived stores?

### 20.2. Keeping keys in Country A is not enough

If compute in Country B holds permission to call KMS in A and decrypt personal data, providers/recipients in B access plaintext directly. Bind **tenants, purposes, and resource classes** via AAD/encryption context and KMS grants — while remembering keys alone never replace legal transfer mechanisms.

### 20.3. Field-level encrypted payloads

Encrypting specific fields before transit reduces risk when recipients do not need plaintext; whenever recipients must decrypt to process, **the decryption boundary** stays in scope for review. Metadata like IDs, byte lengths, timestamps, senders, and partition keys can remain linkable.

### 20.4. Confidential computing/TEEs and technical claims

Trusted execution environments restrict certain runtime views, yet **remote attestation, key release policies, side channels, debug interfaces, and provider control planes** demand rigorous inspection. Never assume confidential computing waves away all transfer duties.

### 20.5. Supplementary measures must fit the risk

Depending on laws and TIAs, technical/organizational measures may pair **encryption with proper key custody, pseudonymization, access controls, auditing, transparency, split processing, or no-transfer architectures**. No magic `"SCC + AES-256"` recipe fits every case.

## 21. Cross-border APIs, webhooks, and message queues

Small messages still trigger transfers when carrying personal/linkable attributes or exposing identifiers in keys, headers, or routes.

### 21.1. Minimal webhooks

Anti-pattern: `ShipmentStatusChanged` broadcasts full `CustomerEntity` with names, phones, addresses, payment tokens, and fraud notes. Better design: emit **status, safe shipment ref, window, and approved reason code** to general subscribers, paired with a **recipient-specific restricted handoff** strictly for assigned carriers.

### 21.2. Message envelopes

| Component | Risk | Control |
| --- | --- | --- |
| Topic/queue | Tenant/user names embedded in topic names | Static approved naming |
| Partition key | Raw emails/phones | Scoped opaque keys |
| Headers | Bearer tokens, user IDs, trace baggage | Strict allowlists; zero secrets |
| Payload | Full entities / free text | Explicit projections/categories |
| Retries/DLQs | Duplicated raw payloads | Bounded TTLs and sanitized errors |
| Broker replicas | Cross-region byte replication | Region/access/backup mapping |
| Consumer bridges | Unknown fields forwarded downstream | Reconstruct approved projections |
| Connectors | Unscoped SaaS forwarding | Exact consumer/processor review |

### 21.3. Authentication vs record authorization

Service-to-service mTLS/OAuth authenticates the caller identity, not that a specific message belongs to the **right tenant, record, and purpose**. Producers must enforce **source-side authorization**, while consumers verify **approved purposes and live source states** rather than blindly forwarding everything off a topic.

### 21.4. Retries can shift destinations

Failed webhooks may **replay after vendors change endpoints/regions** or after data subjects request erasure. Retries/redrives must revalidate **current recipients, contracts, source lifecycles, expiries, and scopes** instead of blindly re-emitting stale payloads.

### 21.5. Delivery ACKs are not processing confirmations

HTTP 202/200 indicates only server receipt — never that the vendor **deleted data or used it strictly per purpose**. Log **sent, acknowledged, processed, confirmed disposition, and unknown** as distinct lifecycle states.

## 22. Third-party exports and bulk data transfers

Bulk exports widen **blast radius** far beyond single-record APIs and require **action-specific authorization and necessity reviews**.

### 22.1. Preventing over-exports

Suppose a finance partner needs settlement reports, yet an app exports the **full orders table carrying phones, home addresses, and identity scan URLs**. Settlement contracts only need **`invoice_ref`, amount/currency, settlement date/status, and a minimal reconciliation key**. Build **dedicated export projections** rather than reusing catch-all admin CSVs.

### 22.2. Controls beyond single-request limits

Capping APIs at 1,000 rows means little if callers paginate 10,000 times and scrape the whole dataset. Enforce **per-task time windows, cumulative row/byte budgets, purpose tokens, recipient bindings, and anomaly detection**, allowing approved exceptions for genuine batch workflows.

### 22.3. Staging areas are transfer surfaces too

Export pipelines stage temporary files in **warehouses, object buckets, CI runners, or personal drives** before partner pickup. Staging requires **approved locations, encryption, IAM, TTLs, owners, and copy tracking** — with source-side minimization applied before staging.

### 22.4. When vendor endpoints fail

Never fall back to **personal email, public share links, or unapproved regions** to hit deadlines. Queue **minimal approved artifacts inside restricted local stores** until verified endpoints recover, or switch to a non-sensitive workaround.

## 23. Onward transfers and subprocessor changes

An authorized flow to Vendor A spawns A -> B transfers whenever A delegates to **subprocessors, analytics SDKs, support subcontractors, offsite backups, or AI services**.

### 23.1. Onward transfer registry

| Field | Rationale |
| --- | --- |
| Primary recipient legal entity | Initially accountable entity |
| Subprocessor legal entity | Downstream receiving entity |
| Subprocessor purpose | Exact task and data necessity |
| Data categories/fields | Elements crossing this hop |
| Destination/access locations | Storage, processing, support |
| Mechanism/safeguards | Legally vetted at applicable hops? |
| Contract/authorization version | Effective validity window |
| Retention/return-delete rules | How long copies persist |
| Onward-sharing limits | Permitted to delegate further? |
| Change notices/approvals | Handles entity/region/feature shifts |
| Evidence status | Verified, pending, unknown |

### 23.2. Vendors add third parties without changing APIs

Your external API URL and JSON schema stay identical while the vendor swaps in a **new observability provider or labeling subcontractor**. API contract tests miss this entirely. Combine **contractual change notices, provider registers, periodic reviews, and runtime processing evidence**.

### 23.3. Blanket bans on onward transfers are often unrealistic

Core SaaS features depend on cloud hosting, email relays, or fraud screening. Sound design relies on **explicit approvals, flow-down duties, scoped categories, verified locations, and retention rules** — never claiming "zero subprocessors" when architecture clearly uses multiple third parties.

### 23.4. Scope of audit rights

Contracts may limit direct inspections; evidence might come from audit reports, certifications, access logs, attestations, or scoped tests. Where downstream subprocessor copies cannot be inspected directly, mark **`provider-attested/pending`** rather than claiming verified physical purge.

## 24. Data subject rights, transparency, and transfers

Requests for **access, correction, restriction, portability, or deletion** can span data across borders and processors depending on applicable law.

### 24.1. Rights workflows tied to copy graphs

1. Verify identity and request authority through appropriate channels.
2. Identify **record classes and data owners**.
3. Trace sources and **recipients/subprocessors/derived copies** in the transfer register.
4. Separate **routine processing from scoped preservation/holds**.
5. Transmit correction/deletion/restriction instructions per contract and law.
6. Track **requested, acknowledged, actioned, verified, unable/exception, and unknown**.
7. Block **new transfers/replays** of records lacking valid purpose/authority.
8. Apply deletion/correction ledgers during **cache rebuilds and DR restores**.
9. Deliver responses cleanly via privacy/legal workflows without leaking third-party records.

### 24.2. Subject notices differ from technical consent

Where laws require disclosing recipients, countries, or categories, notices must match **actual flows and changes**. Never hide onward subprocessors behind generic vendor names where transparency rules require disclosure. Legal determines exact notice scope and mechanisms.

### 24.3. Corrections do not stop at the source

Scores, AI embeddings, and warehouse extracts can continue reflecting stale addresses or statuses after source updates. Enforce **lineage and propagation** rather than only updating the primary DB.

### 24.4. Avoid logging raw personal payloads in request handling

Privacy tickets often handle **ID documents and third-party replies**. Audits typically need only **safe request refs, categories, processor actions, timestamps, and evidence states**; store mandatory raw evidence strictly inside restricted vaults with hold/retention schedules.

## 25. Retention, deletion, legal holds, and DR restores

Cross-border transfers spawn copies with diverging lifetimes: **primary stores, caches, search indexes, analytics extracts, retries/DLQs, logs, support attachments, AI/vector stores, backups, and external downloads**.

### 25.1. Retention by record class and purpose

| Copy | Risk | Governance |
| --- | --- | --- |
| Primary recipient store | Outlives business task | Contractual retention/expiry |
| Application/caches | Stale authorization | TTLs and invalidations |
| Search/analytics | Re-identification and extra copies | Lineage and row deletions |
| Message retries/DLQs | Duplicate raw payloads | Tight TTLs and readback limits |
| Support logs | Raw request payloads | Source minimization, scoped audits |
| AI prompts/traces | Derived sensitive content | Contracts, retention, deletion |
| Provider backups | Historical versions | Backup lifecycles and restore duties |
| External exports | Recipient-held CSVs | Processor follow-up and evidence |
| Immutable archives | Cannot purge single rows immediately | Hold/records exceptions and expiry disposition |
| DR replicas | Stale source/permissions | Restore-time current policy checks |

### 25.2. Legal holds never permit secondary reuse

Records under legal hold require **preserved access restrictions**, not permission for marketing, model training, or partner sharing. Holds enforce **strict scope, authority, and periodic reviews** — never blanket processing rights.

### 25.3. Delete ACKs differ from full copy deletion

A DELETE API response may confirm only **request acceptance or primary row removal**. Reports need **per-copy/provider disposition evidence**, separating backup windows, external downloads, and unknown subprocessors — never promise every byte vanished worldwide without proof.

### 25.4. Restores can resurrect erased data

Restoring a backup in Region C during disaster recovery can revive **withdrawn consents, revoked access grants, expired records, and stale transfer approvals**. Restore into **isolated zones**, replay current deletion/consent/ACL/label/retention ledgers, and scan before opening traffic or consumer replays.

### 25.5. Limits of crypto-erasure

Where one key domain covers mixed datasets, destroying keys breaks recovery for records you must retain. For surviving plaintext exports or caches, key deletion does nothing. Match **per-data/tenant key boundaries, retention workflows, and evidence** to system architecture.

## 26. Incident response for misrouted country/recipient transfers

Incidents include **uploading customer CSVs to personal workspaces, DR backups replicating to unapproved regions, AI fallbacks routing prompts outside contracts, or support accounts viewing restricted cases out of scope**.

### 26.1. Investigation workflow

1. **Detect and preserve safe evidence:** source refs, categories, policies, timestamps, regions/recipients.
2. **Contain:** halt new transfers, revoke share links/API tokens, restrict recipient access where possible.
3. **Classify actual payload:** raw PII, secrets, financial details, identity scans, derived data.
4. **Map exposure:** broker logs, region replicas, support downloads, AI prompt traces, backups, subprocessors.
5. **Assess legal/contractual duties:** Legal/Privacy/IR determine regulatory and contractual notifications.
6. **Credential response:** validate, revoke, and rotate exposed secrets as needed.
7. **Request recipient actions:** restrict, delete, securely return, investigate onward copies; track ACKs and verification.
8. **Fix root causes:** egress allowlists, source projections, IAM, region policies, feature routing.
9. **Review controls:** update tests, transfer registers, TIAs, vendor terms, and exceptions.
10. **Report residuals honestly:** never claim all downloaded files were destroyed without verification.

### 26.2. Never diagnose "wrong region" by IP lookup alone

IP geolocation, proxies, and CDN front doors often differ from **actual storage, processing, and access jurisdictions**. Rely on **provider resource configs/evidence, contracts, observed routing, and vendor confirmations**, keeping unverified pieces marked `UNKNOWN`.

### 26.3. Mislabeling can cause cross-border incidents

If an identity scan gets tagged `INTERNAL`, share gates may allow transfers to destinations approved only for `INTERNAL`. Trace root causes across **classification provenance, source integrity, policy enforcement, human approvals, and recipient scope** — not just country rules.

### 26.4. Scoped incident reporting

You may state: "Blocked outbound APIs from Service X to the unapproved tenant and verified access revocation on current objects." Never claim "zero data was accessed" if pre-revocation logs contain gaps or the recipient already downloaded files.

## 27. Transfer register: mandatory governance ledger

An effective transfer register is not a flat vendor list — it is a **versioned linkage tying business purpose, data source, recipient authority, countries, safeguards, and lifecycle together**.

### 27.1. Minimum record model

~~~json
{
  "transfer_id": "xf-safe-2026-001",
  "business_task_ref": "approved-shipment-handoff",
  "exporter_entity_ref": "trusted-exporter-entity",
  "importer_entity_ref": "verified-carrier-processor",
  "role_relationship": "controller_to_processor_illustrative",
  "source_asset_ref": "shipment-contact-projection",
  "source_version_ref": "v12",
  "label": "CONFIDENTIAL",
  "categories": ["personal_contact", "linkable_identifier"],
  "purpose_ref": "active-delivery-only",
  "origin_jurisdiction_ref": "jurisdiction-a",
  "destination_jurisdiction_refs": ["jurisdiction-b"],
  "storage_region_refs": ["region-b-approved"],
  "support_location_refs": ["approved-support-scope"],
  "subprocessor_register_ref": "carrier-subprocessor-v4",
  "mechanism_ref": "legal-reviewed-transfer-mechanism-v7",
  "impact_assessment_ref": "risk-review-v3",
  "contract_ref": "approved-processor-agreement-v6",
  "technical_safeguards_ref": "minimal-contact-tokenized-access-v2",
  "field_projection_ref": "active-shipment-contact-v3",
  "approval_ref": "approval-with-expiry-v2",
  "retention_rule_ref": "carrier-handoff-purpose-retention",
  "deletion_followup_ref": "copy-ledger-current",
  "evidence_status": "VERIFIED_IN_APPROVED_SCOPE"
}
~~~

All refs and jurisdictions above are **illustrative values**, not proof of an approved production transfer. Set `evidence_status` only after live **contract/config/runtime/readback verification** — never pre-populate `verified`.

### 27.2. Separate transfer registers from raw payloads

Registers need **data categories, field codes, and safe asset refs** — never raw phone numbers, passports, bank accounts, or full model prompts. A register carrying raw values turns into a high-risk central dataset requiring its own transfer controls.

### 27.3. Versioned approvals

An approval bound to **Recipient A, Region B, Field Set C, and Contract D** never authorizes switching silently to Recipient E or appending identity docs. Bind approvals to **schema, purpose, scope, version, recipient, contract, and expiry**.

### 27.4. A single verification window

Track **approved/active/expired states, observed actions, recipient ACKs, verified dispositions, and residuals/unknowns** separately. Auditors need **what actually occurred vs what was authorized**, not just a `"SCC signed"` checkbox.

## 28. Policy-as-code for international transfers

This YAML policy is an **illustrative internal design model** linking business authorization, classification, transfer reviews, and runtime controls. It is **neither legal text nor ready-to-import config for DLP/CASB/SWG/cloud IAM**, nor a standalone legal transfer mechanism. Every `*_ref` must be verified by competent owners under exact legal conditions.

~~~yaml
policy_id: international-transfer-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
topic: International transfer

sources_of_truth:
  data_catalog: verified-field-record-category-and-label-registry
  actor_identity: current-actor-and-service-identity
  authorization: trusted-tenant-resource-action-and-purpose-policy
  processor_register: approved-entity-role-and-subprocessor-catalog
  jurisdiction: current-legal-jurisdiction-and-transfer-register
  transfer_mechanisms: legal-reviewed-mechanism-per-flow
  assessments: current-transfer-risk-and-impact-assessments
  contracts: effective-versioned-dpa-and-transfer-agreements
  cloud_inventory: actual-account-resource-location-configurations
  keys_and_access: verified-decrypt-support-and-iam-grants
  retention: reviewed-record-class-purpose-retention-registry
  deletion: current-correction-erasure-revocation-ledger
  legal_hold: approved-scoped-hold-registry

default_decisions:
  absent_business_purpose: DENY
  absent_actor_or_resource_authorization: DENY
  unknown_classification_or_source: RESTRICT_AND_REVIEW
  unknown_destination_entity_or_tenant: DENY
  unapproved_destination_location: DENY_FOR_SENSITIVE_DATA
  unverified_transfer_mechanism: REVIEW_OR_DENY
  expired_contract_or_assessment: REVIEW_OR_DENY
  unresolved_onward_subprocessor: REVIEW_OR_DENY
  expired_source_or_purpose: DENY_NEW_TRANSFER
  client_asserted_public_label: DO_NOT_TRUST
  unable_to_scan_sensitive_content: UNKNOWN_NOT_CLEAN
  failover_to_unapproved_region: DENY_FOR_SENSITIVE_DATA
  raw_secrets_in_business_payload: DENY_AND_INCIDENT_REVIEW
  transport_acknowledgment: NOT_DISPOSITION_PROOF
  unsupported_scope: RESTRICT_AND_ESCALATE

taxonomy:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - published_content
    - operational_metadata
    - pseudonymous_identifier
    - personal_contact
    - personal_location
    - financial_record
    - identity_document
    - authentication_secret
    - unstructured_personal_content
    - derived_sensitive
  mixed_data:
    policy: evaluate-effective-categories-and-combined-inference
  encrypted_data:
    policy: retain-underlying-classification
  reclassification:
    require_verified_owner_provenance: true

flow_contracts:
  - id: shipment-status-api
    owner_ref: shipping-service-owner
    action: API_RESPONSE
    source_ref: shipment-status-projection
    purpose_ref: customer-authorized-status-view
    field_allowlist:
      - shipment_safe_ref
      - status_code
      - delivery_window
    required_conditions:
      - authenticated_actor
      - trusted_tenant
      - current_shipment_relationship
      - source_not_deleted
    allowed_recipient_refs:
      - approved-status-service-tenant
    categories:
      - pseudonymous_identifier
      - operational_status
    max_records_per_request: 1
    consent_processing_basis_review_ref: applicable-basis-reviewed
    international_transfer_review_ref: flow-specific-reviewed
    no_raw_customer_profile: true

  - id: carrier-contact-handoff
    owner_ref: approved-delivery-data-owner
    action: PARTNER_EXPORT
    source_ref: active-shipment-contact-projection
    purpose_ref: deliver-assigned-active-shipment
    required_conditions:
      - exact_carrier_assignment
      - current_delivery_window
      - trusted_tenant_and_record_authorization
      - approved_necessity_and_field_projection
      - exact_processor_entity_and_tenant
      - approved_storage_support_and_subprocessor_locations
      - current_contract_transfer_assessment_and_mechanism
    allowed_field_classes:
      - safe_shipment_reference
      - approved_delivery_contact_token
      - coarse_delivery_window
    forbidden_field_classes:
      - identity_document
      - payment_token
      - fraud_investigation_notes
      - unrelated_customer_history
    special_controls:
      - explicit_export_action_authorization
      - recipient_contract_and_onward-transfer-binding
      - transfer_byte_record_and_time_budget
      - token_scoped_resolver_or_source_side_minimization
      - short_access_expiry
      - local_and_recipient_copy_registry
      - access_and_disposition_readback_when_available
    fallback: NO_TRANSFER_OR_RESTRICTED_REVIEW

  - id: telemetry-international
    owner_ref: platform-observability-owner
    action: OBSERVABILITY_EXPORT
    purpose_ref: approved-operational-health-monitoring
    allowed_categories:
      - operational_metadata
    approved_fields:
      - service_operation_code
      - error_class
      - safe_policy_version
      - latency_bucket
      - result_size_bucket
    forbidden_fields:
      - raw_http_request
      - full_sql_bind_parameters
      - credentials_and_cookies
      - real_customer_contact
      - signed_data_urls
    pre-export_redaction_required: true
    sink_and_region_review_required: true

  - id: ai-support-summary
    owner_ref: approved-ai-support-product-owner
    action: AI_MODEL_REQUEST
    purpose_ref: explain-current-support-case
    required_conditions:
      - current_case_assignment
      - tenant_and_record_acl
      - exact_model_provider_tenant_and_region
      - training_and_retention_terms_reviewed
      - approved_derived_data_classification
      - no_raw_case_history_by_default
    approved_fields:
      - case_safe_ref
      - approved_issue_type_code
      - allowed_case_summary
      - current_status_code
    denied_fields:
      - identity_document
      - live_authentication_secret
      - full_customer_profile
      - unrelated_private_notes
    failover:
      unapproved_provider_or_region: DENY

transfer_mechanism:
  per_flow_legal_review_required: true
  no_global_mechanism_from_provider_brand: true
  legal_basis_not_equal_transfer_mechanism: true
  processing_and_transfer_requirements_independent: true
  contract_safeguards_and_impact_assessment_versioned: true
  derogations_require_case_specific_legal_approval: true
  applicable_local_requirements_reviewed: true
  reassess_if_relevant_jurisdiction_or_role_changes: true

recipients_and_onward:
  identity: exact_legal_entity_tenant_account
  prohibit_personal_workspace_fallback: true
  approved_subprocessors_only: true
  country_region_support_and_backup_locations_checked: true
  recipient_purpose_and_field_class_whitelist: true
  new_subprocessor_change_requires_review: true
  recipient_readback_and_audit_as_contractually_available: true

enforcement:
  before_export:
    - authenticate_actor_and_trusted_service
    - verify_task_resource_tenant_and_purpose
    - verify_classification_source_version_and_lifecycle
    - build_minimum_field_row_time_projection
    - verify_transfer_review_mechanism_and_current_contract
    - verify_exact_recipient_and_onward_destinations
    - verify_technical_and_organizational_safeguards
    - enforce_max_rows_bytes_time_and_destination
  during_transfer:
    - approved_network_and_identity_route
    - encryption_and_key_controls_for_risk
    - no_sensitive_fields_in_headers_urls_or_logs
    - stable_operation_and_idempotency_refs
  after_transfer:
    - record_actual_destination_and_safe_result
    - reconcile_recipient_copies_and_external_acknowledgment
    - apply_retention_and_restriction
    - track_deletion_corrected_source_and_restore
    - report_pending_and_unknown_residuals

telemetry:
  allowed:
    - safe_flow_ref
    - transfer_policy_version
    - label_and_category_codes
    - purpose_code
    - approved_recipient_ref
    - approved_jurisdiction_code
    - dataset_projection_ref
    - safe_operation_ref
    - row_count_and_byte_size_buckets
    - enforcement_outcome
    - evidence_state
  prohibited:
    - raw_customer_values
    - identity_document_bytes
    - live_authentication_secret
    - entire_export_payload
    - raw_signed_url
    - unrestricted_error_snippets

lifecycle:
  track:
    - source_and_export_artifact
    - destination_store_and_index
    - vendor_support_copy_and_download
    - logs_and_error_reports
    - model_prompt_vector_and_tool_context
    - retries_dlq_and_warehouse_exports
    - replicas_and_backups
  restore_rechecks_current_deletion_acl_label_retention: true
  hold_preservation_separate_from_new_use: true
  no_unverified_global_erasure_claim: true

review_triggers:
  - source_field_category_or_volume_change
  - new_legal_entity_or_contract_role
  - new_country_region_processor_or_subprocessor
  - new_support_or_admin_access_location
  - cloud_failover_or_replication_change
  - model_provider_routing_or_data_use_change
  - new_export_webhook_or_oauth_integration
  - changed_key_custody_or_decrypt_grant
  - transfer_related_incident_or_law_change
  - retention_deletion_or_hold_change
~~~

### 28.1. "`APPROVED_POLICY`" does not make every transfer compliant

Until wired into source code, gateways, and IAM, an SDK can keep shipping raw JSON to vendors. Pair versioned YAML with **effective runtime configs, data contract tests, recipient reviews, and observed flow evidence**.

### 28.2. Legal review is a real service, not a client flag

A caller sending `transferApproved=true` in HTTP payloads cannot stand in for a **current approved flow review**. Authorization engines must query a **trusted transfer register**, validate versions/expiries/roles/recipients, and fail safe when missing.

### 28.3. Alternatives should minimize real data

Lacking an authorized mechanism or approved recipient, choose **no transfer, local source processing, aggregates, or safe status codes** where feasible — never encrypt a raw dump onto personal cloud storage pretending everything is fine.

## 29. Pseudocode: deciding before cross-border transmission

This **Python-like pseudocode** assumes abstract interfaces for data catalogs, authz, contracts, transfer reviews, recipients, and gateways. It illustrates decision flow, **not production-ready code or a legal compliance conclusion**. Production demands concurrency handling, failure isolation, SDK integration, transaction controls, and full governance.

~~~python
def evaluate_international_transfer(actor, task_ref, source_ref, dest_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved(task_ref, identity)
    if task is None:
        return {"decision": "DENY", "safe_reason": "task_unavailable"}

    source = services.catalog.current_asset(
        source_ref, tenant_scope=identity.tenant_safe_ref
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "safe_reason": "source_unavailable"}

    if not services.authz.can_transfer_for_purpose(
        identity=identity,
        task=task,
        asset=source,
        action="INTERNATIONAL_TRANSFER",
    ):
        return {"decision": "DENY", "safe_reason": "no_export_authority"}

    classification = services.classification.verified_for_version(
        source.safe_ref, source.version
    )
    if classification is None or classification.state != "VERIFIED":
        return {"decision": "REVIEW", "safe_reason": "unverified_category"}

    destination = services.recipients.verified_exact_entity_tenant(dest_ref)
    if destination is None:
        return {"decision": "DENY", "safe_reason": "recipient_not_verified"}

    # Processing purpose, legal basis, international mechanism and
    # local obligations are independent checks, never interchangeable.
    if not services.purpose.processing_permitted(
        task, classification.categories, source, destination
    ):
        return {"decision": "DENY", "safe_reason": "processing_not_permitted"}

    review = services.transfer_register.active_review_for(
        source=source,
        task=task,
        classification=classification,
        recipient=destination,
        origin=source.jurisdiction_ref,
        destinations=destination.verified_locations,
        current_contract=destination.current_contract_ref,
    )
    if review is None or not review.covers_actual_flow:
        return {"decision": "REVIEW", "safe_reason": "transfer_review_missing"}

    if not services.legal_policy.is_transfer_mechanism_effective(
        review, task, source, destination
    ):
        return {"decision": "DENY", "safe_reason": "mechanism_not_approved"}

    if not services.security.safeguards_satisfy_review(
        review=review,
        source=source,
        recipient=destination,
    ):
        return {"decision": "DENY", "safe_reason": "safeguards_insufficient"}

    if not services.subprocessors.current_chain_is_approved(
        review, destination
    ):
        return {"decision": "REVIEW", "safe_reason": "onward_transfer_change"}

    projection = services.data_contracts.approved_minimal_projection(
        task, source, destination, classification.categories
    )
    if projection is None:
        return {"decision": "DENY", "safe_reason": "no_minimal_projection"}

    if not services.budgets.within_authorized_flow_limits(
        task, projection, destination
    ):
        return {"decision": "DENY", "safe_reason": "data_scope_exceeded"}

    services.audit.metadata_only(
        event_code="TRANSFER_EVALUATED",
        safe_source_ref=source.safe_ref,
        flow_ref=review.safe_flow_ref,
        policy_version=review.policy_version,
        recipient_safe_ref=destination.safe_ref,
        category_codes=classification.categories,
        decision="ALLOW_SCOPED",
    )
    return {
        "decision": "ALLOW_SCOPED",
        "approved_flow_ref": review.safe_flow_ref,
        "source_version": source.version,
        "projection_ref": projection.safe_ref,
        "recipient_ref": destination.safe_ref,
        "approval_version": review.version,
        "expires_at": review.valid_until,
    }
~~~

### 29.1. Never substitute country heuristics for legal reviews

This logic omits `if region in [X,Y]: ALLOW`. Countries matter, yet transfers demand **exact legal entities, roles, data fields, tasks, onward parties, and reviewed mechanisms**. Legal changes must trigger reviews — never hardcode jurisdictions permanently.

### 29.2. Inspect sources and content prior to export

Source records can hide **free-text PII/secrets** missed by coarse registries. Decisions apply only within the **verified coverage scope of classification/projection controls**. When data cannot be inspected, mark **`REVIEW/RESTRICT`** instead of exporting raw payloads for downstream sorting.

### 29.3. Authorization cannot rely on account names

An account named `trusted-vendor-asia` might turn out to be a personal tenant or fail over into another region. Validate **immutable trusted identifiers, live deployment configurations, and contract identities**.

## 30. Pseudocode: minimal export, transmission, and outcome recording

Approved plans can go stale before execution. Enforce **revalidation plus binding to source versions, recipients, projections, policies, and operation idempotency**.

~~~python
def execute_scoped_transfer(approved_plan, actor, services):
    if not services.transfer_gate.revalidate_plan(approved_plan, actor):
        return {"status": "DENIED_OR_REVIEW"}

    with services.operations.idempotent_operation(approved_plan) as operation:
        if operation.completed:
            return services.responses.safe_status(operation.safe_ref)

        source = services.catalog.current_version(approved_plan.source_ref)
        if source is None or source.version != approved_plan.source_version:
            return {"status": "REVIEW_SOURCE_VERSION_CHANGED"}

        recipient = services.recipients.current_verified(
            approved_plan.recipient_ref
        )
        if recipient is None or not services.transfer_gate.approved_route_matches(
            approved_plan, recipient
        ):
            return {"status": "DENIED_RECIPIENT_CHANGED"}

        # Source-side projection: never transmit full CustomerEntity
        # hoping the vendor strips excess fields later.
        data = services.query_engine.read_minimum_approved_dataset(
            source=source,
            projection_ref=approved_plan.projection_ref,
            authorized_task=approved_plan.task_ref,
        )

        if not services.projection_validator.passes_schema_category_limits(
            data, approved_plan
        ):
            return {"status": "REVIEW_DATA_OUTSIDE_APPROVED_SCOPE"}

        artifact = services.secure_transfer.stage_minimal_if_required(
            data=data,
            approved_region=approved_plan.staging_region_ref,
            lifecycle_rule=approved_plan.staging_retention_ref,
            key_policy_ref=approved_plan.key_policy_ref,
        )
        # Staging artifacts are copies needing owners, TTLs, and ledger tracking.
        services.copy_ledger.register_safe_metadata(
            artifact, approved_plan, source.version
        )

        transport_receipt = services.egress.send_to_exact_recipient(
            artifact=artifact,
            recipient=recipient,
            route_ref=approved_plan.egress_route_ref,
            operation_ref=operation.safe_ref,
        )

        services.operations.record_transport_ack_only(
            operation.safe_ref, transport_receipt.safe_status_code
        )

    # Network ACK never proves the recipient purged or finished processing.
    return {
        "status": "TRANSFER_ACK_PENDING_RECIPIENT_OUTCOME",
        "operation_ref": operation.safe_ref,
    }


def reconcile_transfer_and_copies(flow_ref, services):
    for copy in services.copy_ledger.current_copies(flow_ref):
        observed = services.recipients_or_stores.readback_if_authorized(copy)
        if observed is None:
            services.copy_ledger.mark_unknown(copy.safe_ref)
            continue
        if services.lifecycle.confirmed_disposition_within_scope(copy, observed):
            services.copy_ledger.mark_verified_in_scope(copy.safe_ref)
        else:
            services.copy_ledger.mark_pending_or_residual(copy.safe_ref)
~~~

### 30.1. Never assume cross-vendor atomicity

Between source reads, staging objects, and partner APIs lie **races, timeouts, duplicate transmissions, partial failures, and ambiguous ACKs**. Use **operation IDs, idempotency keys, source version fences, bounded retries, and reconciliation** instead of assuming completion from SDK `success`.

### 30.2. Keep staging minimal

Where APIs stream source-side projections directly, skip intermediate staging. When artifacts are required, keep them in **approved jurisdictions, locked-down stores, scoped IAM, encryption, and short TTLs** — never leave CSVs in shared buckets or developer Downloads folders.

### 30.3. When recipients shift mid-flight

DNS redirects, failovers, tenant switches, or expired contracts invalidate prior plans. Revalidate **actual destination accounts/routes/capabilities**, never relying on URL substrings. Encrypted tunnels never fix wrong recipients.

## 31. Reconciliation: separating intention, execution, and outcome

An **`approved`** flow does not prove accurate transmission; an **`accepted`** job does not prove recipient erasure; a dashboard showing **zero violations** does not prove full visibility.

### 31.1. State model

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: purpose, risk and legal review pass
    PROPOSED --> DENIED: no lawful/scoped path
    APPROVED --> EXECUTING: exact route/payload revalidated
    APPROVED --> EXPIRED: contract or task window ends
    EXECUTING --> ACKNOWLEDGED: transport accepted
    EXECUTING --> FAILED_OR_UNKNOWN: timeout/partial failure
    ACKNOWLEDGED --> PROCESSING_CONFIRMED: trusted recipient evidence
    ACKNOWLEDGED --> FOLLOWUP_PENDING: outcome not known
    PROCESSING_CONFIRMED --> DISPOSITION_PENDING: retention or deletion due
    FOLLOWUP_PENDING --> DISPOSITION_PENDING: recipient action requested
    DISPOSITION_PENDING --> VERIFIED_IN_SCOPE: readback/confident evidence
    DISPOSITION_PENDING --> RESIDUAL_UNKNOWN: outstanding copies/backup
    FAILED_OR_UNKNOWN --> FOLLOWUP_PENDING
    VERIFIED_IN_SCOPE --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
~~~

### 31.2. Evidence per lifecycle state

| State | What can be stated | What cannot be inferred |
| --- | --- | --- |
| `Approved` | Flow holds scoped approval | Data sent or protected by vendor |
| `Executing` | Operation currently in flight | Zero duplicate partial sends |
| `Accepted/ACK` | Transport/recipient acknowledged receipt | Used strictly per purpose or erased |
| `Processed confirmed` | Recipient confirmed scoped processing | No derivatives or backups remain |
| `Disposition requested` | Request sent to handle copies | Everything already erased |
| `Verified in scope` | Named copies verified via readback/evidence | Zero offline downloads persist |
| `Unknown/residual` | Insufficient verification | Violation automatically occurred |
| `Denied` | Control blocked operation at PEP | No alternative bypass paths exist |

### 31.3. Minimum audit evidence

Audits capture **safe flow/operation/source refs, approved field codes/categories, recipient entity codes, jurisdiction codes, contract/review versions, enforcement outcomes, timestamps, and copy-state counts**. Never log raw phone numbers, passports, full webhook payloads, or live signed URLs as "proof."

### 31.4. Checking consumers and subprocessors

Sometimes evidence rests solely on **vendor attestations** or contracts; other times you can inspect **effective ACLs, external share links, provider deletion jobs, and scoped audit reports**. Report exact confidence levels rather than inflating everything to `VERIFIED`.

## 32. CI/CD, IaC, and runtime change gates

Transfer policies must re-verify whenever **schemas, deployments, vendors, regions, routes, or credential permissions** change.

### 32.1. Two core verification tiers

1. **Static/config checks:** IaC regions, cloud policies, egress destinations, API schemas, field labels, vendor allowlists, secret/logging configs.
2. **Runtime checks:** live tenants/accounts/regions, effective IAM, outbound payload projections, key grants, failover routing, access logs, and recipient readbacks where supported.

Static checks passing never guarantee **the vendor did not move support staff** or enable a new feature in production.

### 32.2. Illustrative change pipeline

~~~mermaid
flowchart TD
    CHANGE[New integration / region / field / vendor feature] --> MAP[Map actor, source, categories and recipient]
    MAP --> PURPOSE[Verify purpose, field necessity and contract]
    PURPOSE --> LEGAL[Applicable-law and transfer mechanism review]
    LEGAL --> RISK[Risk/TIA and safeguards assessment]
    RISK --> STATIC[Schema, IaC, IAM, region and egress checks]
    STATIC --> TEST[Synthetic positive/negative integration tests]
    TEST --> SIGN[Owner, Security, Privacy approvals]
    SIGN --> CANARY[Canary limited scoped transfer]
    CANARY --> OBSERVE[Observe effective route/payload/access]
    OBSERVE --> RELEASE[Versioned release and evidence]
    PURPOSE -->|Outside purpose| BLOCK[Block/revise]
    LEGAL -->|No valid pathway| BLOCK
    RISK -->|Unmitigated risk| BLOCK
    TEST -->|FAIL/UNKNOWN high-risk| BLOCK
~~~

### 32.3. IaC does not classify content

Blocking public buckets, locking regions, and enforcing KMS encryption are vital, yet never prove an event payload omits **passport scans or API tokens**. Add **schema field allowlists, source projections, and data contract tests**.

### 32.4. Runtime drift

Production environments accumulate **unmanaged vendor integrations, temporary support grants, OAuth apps, direct model SDK calls, and manual CSV exports**. Check each surface with assigned owners and signals; log **`unobserved/unknown`** rather than assuming zero transfers.

### 32.5. Rollback when gates block operations

If a gate blocks a critical flow, roll back to **approved minimal local fallbacks, restricted local queues, or tightly scoped time-boxed exceptions** — never strip global cross-border controls across all customer datasets. Exceptions still require lawful bases and mechanisms in scope, never a temporary `skipLegal=true`.

## 33. Test catalog: negative, positive, and resilience

Run all tests using **synthetic records/tenants, fake credentials, and approved vendor sandboxes**. Never export real production PII or credentials abroad just to test whether DLP blocks them.

| ID | Test case | Expected result |
| --- | --- | --- |
| T01 | Customer record lacking business purpose | Deny |
| T02 | Actor holds `READ` but not `EXPORT` | Deny international transfer |
| T03 | Caller spoofs `classification=PUBLIC` | Trusted effective label prevails |
| T04 | `UNKNOWN` label or category | Review/restrict, never treat as clean |
| T05 | Transfer mechanism lacks legal review | Deny/review |
| T06 | Valid processing basis without transfer mechanism | Deny/review |
| T07 | Valid transfer mechanism with expired purpose | Deny |
| T08 | DPA expired while app keeps retrying | Halt/hold/review |
| T09 | Approved entity, wrong SaaS tenant/account | Deny |
| T10 | Personal workspace on approved vendor domain | Deny unapproved recipient |
| T11 | Cloud default region diverges from IaC | Detect and block config drift |
| T12 | Primary storage compliant, backup region wrong | Flag backup transfer scope |
| T13 | Cross-region replication newly enabled | Trigger review |
| T14 | DR restore targeted to unapproved country | Deny/restrict pre-serve |
| T15 | Support staff outside approved region reads raw data | Deny/session control and review |
| T16 | Support screenshot captures passport scan | Redact/restrict evidence |
| T17 | Live secret inside exported logs | Block; trigger incident/rotation assessment |
| T18 | HTTP query string embeds customer email | Strip/minimize route logging |
| T19 | Model router fails over to unapproved provider | Fail safe or switch to local fallback |
| T20 | AI prompt needs status yet pulls `CustomerEntity` | Projection test fails |
| T21 | Vector index stores wrong-tenant chunks | ACL/recipient policy denies |
| T22 | SaaS OAuth app holds bulk contact export rights | Scope/recipient review triggered |
| T23 | New unreviewed subprocessor region appears | Block onward flow where enforceable |
| T24 | Vendor contract says scoped yet ACL is global | Effective access test fails |
| T25 | CLI exports 100,000 rows instead of 200 needed | Cumulative budget denies |
| T26 | 1,000-row pagination called 500 times | Per-task export budget blocks |
| T27 | Partner webhook header leaks bearer token | Header allowlist denies |
| T28 | Message key uses raw email | Key classification test fails |
| T29 | CDC emits full before/after personal records | Enforce business event projection |
| T30 | DLQ replicates to unapproved location | Retention/location review triggered |
| T31 | API SDK auto-captures request bodies in traces | Metadata-only control fails |
| T32 | Analytics cohort size equals 1 | Inference/small-group review triggered |
| T33 | Encrypted PDF impossible to inspect | `UNKNOWN/RESTRICTED` review |
| T34 | BYOK key decryptable by vendor compute | Key-access exposure assessed |
| T35 | Field-level encrypted payload leaks phone in metadata | Content envelope check fails |
| T36 | Recipient legal entity changes via vendor M&A | Trigger legal/contract review |
| T37 | HTTP 202 ACK before processor finishes | Stay `PENDING`, not processed |
| T38 | Vendor delete ACK while cached file persists | Disposition remains incomplete |
| T39 | External recipient downloaded before revocation | Log residual/incident follow-up |
| T40 | Source deleted, backup restore replays old event | Current deletion ledger blocks |
| T41 | Legal-held record routed to new marketing export | Preservation ≠ processing authorization |
| T42 | Zero scanner hits while connector lost permissions | Mark coverage `UNKNOWN` |
| T43 | Partner support account exceeds least privilege | Effective grants review flagged |
| T44 | Emergency transfer flagged with infinite exception | Reject missing expiry/authority |
| T45 | Contract name matches yet legal entity differs | Deny until verified |
| T46 | Stale TIA predates new vendor AI feature | Trigger reassessment |
| T47 | Generic vendor SCC mismatches parties/flows | Fail legal review |
| T48 | Dataset hashes emails yet remains easily joinable | Pseudonymization/linkability review |
| T49 | Data sits locally while foreign staff accesses remotely | Review scope and legal classification |
| T50 | Report claims "0 transfer leaks" while proxy misses SDK | Expose coverage false assurance |
| T51 | CI synthetic fixtures accidentally hit live vendor | Enforce sandbox destination guard |
| T52 | Error response echoes raw body to external APM | Diagnostics export gate fails |
| T53 | Policy returns DENY yet direct exporter bypasses gateway | Runtime enforcement integration fails |
| T54 | Approved carrier gets scoped contact token in window | Positive authorized transfer |
| T55 | Ops dashboard gets aggregate without raw customers | Positive minimized report |
| T56 | Data stored in approved region with verified support/backups | Positive location evidence |
| T57 | Contract updates trigger full control re-evaluation | Positive change governance |
| T58 | No-transfer/local compute fulfills business goal | Positive minimization |
| T59 | Scoped erasure readback logs backup exceptions honestly | Positive evidence discipline |
| T60 | Network glitch retries idempotently to same endpoint | Resilience without spawning new recipients |
| T61 | Role revoked before queued job dispatches | Execution-time revalidation denies |
| T62 | Schema update injects `identity_document` into output | Data contract blocks |
| T63 | Provider IR demands raw production core dump | Restricted evidence approval workflow |
| T64 | Client spoofs approved region code | Trusted deployment registry wins |
| T65 | Emergency outage fails over toward unknown region | Fail safe rather than transferring silently |

### 33.1. End-to-end testing

A unit test checking that a PDP returns DENY never proves API clients stopped sending payloads. Test **source query -> projection -> serializer -> network/client -> exact recipient -> vendor ACK -> copies/logs/backups** in a sandbox, inspecting **actual payload fields, app identity, live routes, and permissions**.

### 33.2. Simulated environment requirements

Seed **two synthetic tenants, allowed/unapproved vendor accounts, approved/unapproved destinations, old/new contract versions, expired purposes, unknown labels, encrypted attachments, recovery regions, and delayed callbacks**. Never test with real personal data.

### 33.3. Positive tests confirming business continuity

- Shipping partners receive **strictly required minimum fields** within active delivery windows.
- Finance settlements export cleanly under reviewed mechanisms/contracts/recipients without payment secrets.
- AI support works cleanly using **typed minimal facts** without full customer profiles.
- Vendor support resolves issues using **synthetic/safe diagnostics** before requesting raw data.
- DR drills recover operations cleanly under **approved destinations, permissions, and deletion ledgers**.
- Security teams retain **safe evidence** for triage without storing raw PII.

### 33.4. Blind spots belong in reports

Document exact **platforms, API vs browser coverage, vendor integrations, downstream copy visibility, support locations, legal review freshness, and scanner limits**. "Not observed" never means "not possible," and "zero findings" never equals 100% compliance.

## 34. KPIs and dashboards for international transfers

Effective dashboards report **map completeness, decision validity, control efficacy, copy states, and business utility**. Counting signed contracts alone says nothing about actual outbound bytes.

| KPI | Suggested definition | Interpretation caution |
| --- | --- | --- |
| **Flow inventory coverage** | Verified mapped flows / all discovered transfer-capable flows | Must include unknown/unmanaged channels in denominator |
| **Recipient coverage** | Verified entities/tenants/subprocessors / observed recipients | Commercial vendor brand alone is insufficient |
| **Field minimization coverage** | Flows tested for live projection / transfer paths | Small payloads can still hide secrets |
| **Processing purpose coverage** | Active flows with valid purpose/necessity / total | Expired purposes count as gaps |
| **Transfer mechanism coverage** | Flows with reviewed valid mechanisms where needed / applicable flows | Tailor to governing law and scope |
| **TIA/safeguard freshness** | Up-to-date risk reviews / applicable reviewed flows | New countries/AI features stale reviews |
| **Approved destination enforcement** | Transfer paths with tested PEPs / discovered paths | Passing IaC never proves runtime |
| **Unauthorized transfer attempts** | Blocked wrong-region/recipient actions | Misses unmonitored bypass routes |
| **Onward/subprocessor reviews** | Checked active downstream recipients / inventoried downstream | Vendor assertions carry limited visibility |
| **Remote support access reviews** | Scoped/approved sensitive sessions / total sensitive sessions | Missing logs hide unrecorded sessions |
| **Actual region drift** | Runtime location mismatches vs approved flows | IP geolocation alone is unreliable |
| **Secrets/PII in telemetry** | Verified raw leaks / scanned paths | Scanners suffer false negatives |
| **Destination failover safety** | Tests blocking unapproved fallback / failover paths | Static single-region checks miss failovers |
| **Transfer overfetch ratio** | Approved vs actually transferred categories/bytes/rows | Privacy risk is non-linear in byte count |
| **Copy lineage coverage** | Derived copies with owners/lifecycles / discovered copies | Vendor backups often remain unverified |
| **Disposition verified rate** | Due copies with readback/evidence / copies due | ACK differs from `VERIFIED` |
| **Transfer exposure window** | Access grant start until verified restriction | Never infer automatic downloads |
| **Exception age** | Active/overdue overrides by risk | Ban permanent global allows |
| **Rights response completion** | In-scope processors resolving DSARs / applicable requests | Pending/hold cases remain distinct |
| **Task utility** | Business tasks succeeding with minimal data | Blocking everything is not success |
| **Unknown/untested flows** | Unverified destinations/routes / discovered routes | Keep inside numerator and denominator |

### 34.1. Example coverage calculation with an honest denominator

Suppose discovery uncovers **240 transfer-capable flows**: **130** have verified categories, purposes, legal reviews, recipients, mechanisms/assessments, and runtime controls; **45** hold signed contracts lacking runtime checks; **25** are unowned cloud support/log/backup paths; **20** are new AI/model endpoints; **20** are uninventoried legacy scripts. Verified end-to-end coverage equals **130/240 ≈ 54.2%** — never `130/130 = 100%`. Report the remaining **110 flows** transparently as **`PENDING/UNKNOWN`** prioritized by risk.

### 34.2. Example data reduction metric

A webhook previously emitted **30 fields/record** averaging **6 KB** across 100,000 daily events. Post-projection, it emits **5 approved fields** averaging **0.5 KB**. Payload volume drops from **600 MB/day to 50 MB/day** before headers, TLS, compression, retries, and logs. This demonstrates surface reduction — **not automatic legality** if those 5 fields exceed purpose/recipient limits or lack valid mechanisms.

### 34.3. Risk can concentrate in a single tiny field

A few dozen bytes carrying a **live secret, health indicator, or identity-document URL** outweigh megabytes of safe aggregates. Never auto-allow payloads "under 1 KB." Score **category, destination, purpose, key access, and linkability**.

### 34.4. Measuring outcomes rather than requests

Out of 100 vendor deletion requests, suppose **65 are verified in scope, 20 are acknowledged without readback, 10 sit under valid hold/retention review, and 5 remain unknown external downloads**. Never claim "100% deleted." Report **65% verified** and **35% pending/held/residual/unknown** by authority and evidence without falsely implying those 35 cases are violations.

### 34.5. KPIs must not demand hoarding excess data

Metric labels should use **flow classes, policy versions, destination codes, actions, categories, and safe statuses** — never raw passports, phone numbers, signed URLs, or emails. Restrict small-cohort queries to prevent recipient/subject inference.

## 35. Governance: who decides and who verifies?

| Role | Responsibility |
| --- | --- |
| **Business owner** | Purpose, necessity, feasibility of no-transfer alternatives |
| **Data owner** | Field/record categories, projections, sensitivity exceptions |
| **Data steward** | Data maps, lineage, recipients, classification provenance |
| **Privacy/Legal** | Applicable laws, legal bases, transfer mechanisms, rights, filings/TIAs |
| **DPO/compliance function** | Organizational/regulatory oversight and evidence verification |
| **Vendor/Procurement** | Exact legal entities, contracts, subprocessor changes, exits |
| **Security/IAM** | Egress controls, roles, technical safeguards, audits, incidents |
| **Cloud/Platform** | Regions/configs, replicas, backups, keys, failovers |
| **Engineering/API owners** | Source-side projections, payload tests, action permissions |
| **Analytics/AI owners** | Model/tool routing, derived copies, recipients, purposes |
| **SRE/Observability** | Logs/traces, DR, runtime drift, safe metrics |
| **Records/Lifecycle** | Retention, disposition, scoped holds, restore controls |
| **Incident Response** | Containment, notification evaluations, residual impact |
| **Independent assurance/audit** | Testing controls and verifying completeness of evidence |

### 35.1. Flow-specific approvals

Never approve `"allow all transfers to approved-cloud-vendor"`. Bind every approval to **task/purpose, source category, rows/fields, origin jurisdiction, legal entities, exact tenant, destination/support/backup scope, valid mechanism, contract, retention, and expiry**.

### 35.2. Contractual authority vs runtime authority

Privacy/Legal evaluates valid transfer mechanisms without managing cloud IAM; Platform sets cross-region denies without validating lawful bases. Link **both decision tracks via shared flow IDs and versions** so neither team quietly overrides the other.

### 35.3. Explicit review triggers

- Changes in **data categories, source labels, volumes, precision, or free text**.
- Additions of **vendors, subprocessors, affiliates, or recipient tenants**.
- Changes to **purposes, roles, contracts, processing bases, or transfer mechanisms**.
- Enabling **AI features, new telemetry, remote support, analytics exports, or SDK connectors**.
- Shifts in **storage/compute/support/backup regions, key grants, or DR routing**.
- Changes in **retention schedules, legal holds, subject rights, or breach posture**.
- Changes in **law or regulatory decisions** affecting scope — verified by Legal rather than hardcoded guesses.
- Detection of **unauthorized exports, missing copy lineage, or policy drift**.

### 35.4. Exceptions are never permanent bypasses

Urgent exceptions require **named owners, exact recipients, fields, volumes, purposes, strict timeboxes, valid legal paths, security controls, review/expiry dates, and disposition**. Never configure `"allow any foreign region temporarily"` without naming exact recipients.

### 35.5. Responsibilities at contract end

Offboarding requires **suspending new transfers, revoking identities/secrets, returning/deleting data per lawful scope, inspecting onward copies and backups, updating transfer registers, and retaining minimal audit evidence**. Ending a contract neither auto-erases vendor bytes nor eliminates records obligations.

## 36. Phased implementation roadmap

### 36.1. Phase 1 — Discover and classify

1. Inventory **apps, APIs, ETLs, files, SaaS tools, cloud infra, AI, logs, backups, remote support, and subprocessors**.
2. Map **source categories/labels, actors, purposes, flows, and legal entities**.
3. Map **actual storage, compute, access, support, key, and backup regions**.
4. Flag **`UNKNOWN`** wherever telemetry or evidence is missing.
5. Prioritize flows touching **secrets, identity docs, raw contacts, bulk exports, and unknown recipients**.
6. Define **task-specific minimal data contracts** replacing full entities.
7. Build a transfer register storing **safe refs** and owners.

### 36.2. Phase 2 — Review and select pathways

1. For each flow needing review, confirm **applicable laws, roles, and processing bases**.
2. Review **legal mechanisms, contracts, annexes, onward recipients, and assessments** with Legal.
3. Evaluate **residency/localization, subject rights, remote support, and law-enforcement access** plus adequacy/safeguards as applicable.
4. Prioritize **no-transfer, aggregates, pseudonymization, encryption, and source projections** first.
5. Lock **exact approved recipients, projects, tenants, and regions**.
6. Define **expiries, retention, copy owners, deletion workflows, and incident plans**.
7. Record **decision versions, residual risks, and re-review triggers**.

### 36.3. Phase 3 — Enforce and test

1. Implement **source-side authorization/projections** and export action controls.
2. Enable **egress, region, IAM, DLP, and API gateway checks** along live paths.
3. Enforce **transfer limits, idempotency, time bounds, and fail-safe fallbacks**.
4. Verify **vendor identities, active contracts/mechanisms, and subprocessor lists** at runtime.
5. Test **wrong tenants, wrong regions, stale approvals, failovers, and direct SDK/API bypasses**.
6. Inspect **observed payloads, destinations, key grants, support access, and logs**.
7. Record **safe operation evidence and copy lineage**.
8. Run **positive business tests** so controls do not drive shadow transfers.

### 36.4. Phase 4 — Continuous assurance

1. Reconcile **observed flows against the approved register**.
2. Watch for **new subprocessors/regions/vendor features and legal/contract shifts**.
3. Assess **unscannable/unknown content, legacy scripts, and support/AI blind spots**.
4. Test **DR restores, deletion/correction propagation, vendor exits, and recipient readbacks**.
5. Monitor **payload minimization, label drift, transfer budgets, and utility**.
6. Periodically review **exceptions, expiring contracts, key access, and retention backlogs**.
7. Report **verified, pending, unknown, and residual** honestly instead of polishing dashboards into false guarantees.

### 36.5. When a flow must stop

When law, contracts, or system state forbid a flow, **block new transfers, evaluate existing copies, and adopt local/aggregate fallbacks**, monitoring business impact. Never quietly shift traffic to personal accounts or unapproved vendor failovers.

## 37. Case study: cross-border shipping partner and AI support

**Context:** An e-commerce platform in Country A hosts customer contacts, shipping addresses, order statuses, payment records, identity documents, and support notes. It integrates:
- **Carrier API** operated by an affiliate receiving entity in B, storing data inside SaaS account B.
- **Notification SaaS** processing messages in C.
- **Support AI** invoking a model endpoint in D, with failover routing to E.
- **Cloud object storage** in A with cross-region backups in C.
- **Observability vendor** in B ingesting HTTP traces and error dumps.
- **Customer support contractors** in E holding privileged remote CRM access.

Initially, developers broadcast full `CustomerEntity` inside **`OrderCreated`** webhooks, leaking emails, phones, addresses, payment tokens, fraud notes, and signed identity document URLs. Carriers only need contact details within an **active delivery window**. Managers thought everything was compliant "since the carrier signed a DPA and our cloud bucket sits in A." After a bug, logs carrying full webhook payloads shipped to the SIEM in B; Support AI received entire customer profiles to explain delays; and a new subprocessor in F joined to summarize tickets.

### 37.1. Problematic data map

| Flow | Excess / unknown data | Risk |
| --- | --- | --- |
| App -> Carrier B | Full `CustomerEntity`, payment tokens, ID URLs | Over-sharing + credential/data exposure |
| Carrier B -> subprocessor | Unscoped onward delegation | Unverified onward transfer |
| App -> Notifications C | Full contacts+notes instead of safe event | Purpose mismatch |
| Support AI D/E | Full tickets/accounts + foreign failover | Recipient/data-use drift |
| Cloud A -> DR C | Backups carrying deleted/old records | Retention/location/restore issues |
| App -> SIEM B | HTTP bodies / SQL params | Raw PII exported in diagnostics |
| Contractor E -> CRM A | Remote plaintext access | Legal/access review + exfil risk |
| Customer files -> external exports | Zero recipient/readback tracking | Unknown residual copies |

### 37.2. Legal conclusions cannot be guessed from diagrams

The company must evaluate **applicable laws, roles, processing bases, transfer duties, contracts, subprocessors, safeguards, and notification requirements**. Neither declare "everything is illegal" solely because B/C/D/E appear on the map, nor assume "all compliant" simply because a DPA exists. Conduct **Legal/Privacy reviews per concrete entity and flow**.

### 37.3. Redesigned data contracts

| Contract | Minimal sufficient fields | Recipient |
| --- | --- | --- |
| `ShipmentStatusChanged` | Safe shipment ref, status code, coarse ETA | Approved internal/status consumers |
| `CarrierDeliveryHandoff` | Safe ref, scoped contact token, delivery window | Exact carrier tenant / assigned delivery |
| `NotificationDispatch` | Approved route token, template code, status | Approved notification processor |
| `SupportAIExplanation` | Authorized case summary, status/reason codes | Exact approved AI provider/region |
| `OperationalTrace` | Safe route, category, latency, error code | Observability vendor |
| `IdentityReviewEvidence` | Restricted evidence ref; no raw downloads by default | Specialized authorized reviewer |

### 37.4. Improved target flow

~~~mermaid
flowchart TD
    ORDER[(Authorized order and classification)] --> SCOPE[Current task, tenant, shipment, purpose]
    SCOPE --> STATUS[Status-only source projection]
    SCOPE --> CARRIER[Approved carrier-contact token projection]
    SCOPE --> AI[Minimal approved support summary]
    STATUS --> MECH[Legal/contract/recipient location review]
    CARRIER --> MECH
    AI --> MECH
    MECH --> EGRESS[Action and destination enforcement]
    EGRESS --> ST[Status service]
    EGRESS --> CP[Exact carrier processor]
    EGRESS --> MP[Exact AI model tenant and region]
    EGRESS --> AUDIT[Safe operation evidence]
    CP --> COPIES[External copy inventory]
    MP --> COPIES
    ST --> COPIES
    COPIES --> RET[Retention, deletion, holds and restore rules]
    RET --> EVIDENCE[Verified/pending/unknown outcomes]
~~~

### 37.5. Remediation plan

1. **Contain** full webhooks and raw trace exports; fix serializers to eliminate `CustomerEntity`.
2. Audit **usage/validity of leaked payment tokens and signed ID URLs**; revoke/rotate as warranted.
3. Inventory **Carrier, Notification, AI, SIEM, support contractors, DR, and subprocessors** by exact entity/region/tenant.
4. Establish **minimal contracts**, scoped contact-token resolvers, and expiries.
5. Evaluate **processing purposes and transfer mechanisms** flow-by-flow per applicable law/contract instead of bundling everything under one approval.
6. Lock **egress and model routing allowlists**, disabling unapproved failovers.
7. Restrict **support sessions, logs, downloads, and privileged roles**.
8. Inspect **cloud backups, default regions, KMS grants, and DR restores**.
9. Disposition **historical copies** across vendor SIEMs/AI/brokers/recipients per retention, breach, and rights rules.
10. Update the transfer register with **safe evidence states**, naming which copies are verified vs pending.
11. Add **synthetic positive/negative tests** for wrong regions, unapproved subprocessors, and schema drift.
12. Confirm **business operations still work** with minimized payloads so staff never invent workarounds.

### 37.6. Honest scoped reporting

A responsible summary states: "Webhooks now transmit strictly approved fields; egress routes to exact carrier tenant B are verified; Support AI uses task-specific projections; full-body diagnostics are disabled and tested. Historical logs/AI prompts have been queued for disposition under contract; some processor/backup copies remain pending/unknown. Legal transfer mechanisms and assessments were reviewed separately per active flow." Never claim **"no data ever left A"** or **"completely erased"** without complete evidence.

## 38. Practice exercise and model guidance

### 38.1. Exercise prompt

An international e-learning platform maintains:
- **A — Student profiles:** emails, phones, DOBs, identity scans.
- **B — Enrollment:** course refs, statuses, payment states.
- **C — Finance:** invoices, amounts, bank details.
- **D — Support:** free-text tickets and screenshots.
- **E — AI tutor:** prompts, RAG contexts, summaries, vector embeddings.
- **F — Operations:** SQL logs, crash dumps, access audits.
- **G — Cloud/DR:** replicas, immutable backups, migration snapshots.

Core infra runs in Country A using CRM SaaS in B, payment processor in C, AI model provider in D, support subcontractor in E, and backups in F. Product wants to push **full `StudentEntity`** to the CRM for campaigns and feed **support screenshots** into model prompts. CRM recently added a subprocessor in G, the AI router fails over to H, and support contractors upload logs via personal cloud drives. Meanwhile, one student requests erasure while a legal hold covers an open dispute.

**Tasks:**

1. Build a **source/category/label/purpose/recipient/copy map** for A–G.
2. Distinguish **data residency, transfer, remote access, and onward transfers**.
3. Identify **parties/activities** needing independent legal review.
4. Separate **lawful processing bases** from **international transfer pathways**.
5. Identify **which transfer mechanisms/assessments must be checked against real law**, avoiding assumptions from vendor names.
6. Design a **CRM campaign data contract** enforcing approved fields and consent/purpose rules.
7. Build an **AI tutor projection** omitting raw identity docs and unnecessary free text.
8. Evaluate **embeddings, prompts, and provider telemetry** as derived copies.
9. Review **CRM subprocessor G and AI failover H**.
10. Write a versioned, expiring **region/account/tenant/recipient allowlist policy**.
11. Assess **remote support access** in E and personal cloud syncing.
12. Design **cross-region backups/restores** honoring active deletions and ACLs.
13. Explain why **BYOK/encryption does not replace recipient authorization**.
14. Outline a **transfer register** capturing exact legal entities, contracts, and safeguards.
15. Write pseudocode to **evaluate transfers** and revalidate before dispatch.
16. Design 20+ negative tests covering wrong tenants, unknown subprocessors, secrets in logs, etc.
17. Design **incident response** for the full `StudentEntity` SaaS leak.
18. Design **data subject rights propagation** alongside scoped holds.
19. Define KPIs for verified coverage, overfetching, pending/unknown copies, and utility.
20. Report status honestly **without claiming total deletion where unproven**.

### 38.2. Model solution guidance

**Items 1–3:** Map **field/row categories, sources, receiving entities, storage/compute/support locations, subprocessors, logs, backups, and retention** per flow. Remote support requires review and may carry distinct legal classifications depending on jurisdiction. Never conflate headquarters with processing locations.

**Items 4–5:** Legal/Privacy verify **processing bases independently of transfer mechanisms and local statutory rules** by role, jurisdiction, data type, and activity. Never presume adequacy, SCCs, BCRs, or derogations apply without review.

**Items 6–8:** CRM receives strictly approved contact/marketing subsets with valid purpose/rights; payment records and ID scans stay out. AI Tutor gets **approved course/enrollment facts**, ACL-filtered RAG chunks, and strict retention; embeddings and telemetry stay linkable.

**Items 9–13:** New subprocessors and AI fallbacks trigger reviews; personal cloud drives violate allowlists. DR copies need regional, key, and lifecycle controls; encryption never eliminates runtime decryption/plaintext exposure.

**Items 14–17:** Registers bind versions to exact recipients, contracts, applicable mechanisms/TIAs, projections, and copy states. Incidents follow containment, historical mapping, secret rotation, processor follow-up, and source/gateway fixes.

**Items 18–20:** Legal holds preserve exact scope without granting secondary uses. Rights propagate cleanly to SaaS/AI/logs/backups per authority; dashboards track `UNKNOWN`. Separate **verified, pending, and residual** while maintaining business utility via minimal flows.

## 39. Common misconceptions

| Misconception | Why it is wrong | What to do instead |
| --- | --- | --- |
| "Region A means zero cross-border transfers." | Support, backups, AI, and logs may cross borders | Map actual access/compute/copies |
| "Only file exports count as transfers." | APIs, SaaS, remote access, and prompts can fall in scope | Build complete flow inventories |
| "HTTPS authorizes sending data." | TLS protects transit only | Require purpose + legal safeguards + ACLs |
| "Signed SCC/DPA makes any transfer valid." | Scope, roles, mechanisms, and necessity differ | Review flow-by-flow |
| "Blanket consent legitimizes every transfer." | Statutory validity, notice, role, and rights constraints apply | Check applicable law and purpose |
| "Controller and processor are just vendor labels." | Roles depend on who decides purposes/means | Evaluate per activity |
| "Vendor-selected subprocessors need no oversight." | Onward recipients carry duties and risks | Maintain registers and change governance |
| "Signed contract means all regions are safe." | Deployments and subprocessors drift | Verify runtime and contracts continuously |
| "Localization bans every cross-border flow." | Rules depend on law, categories, and exceptions | Run legal scope analysis |
| "Encrypted data turns `PUBLIC`." | Recipients can decrypt; metadata stays linkable | Labels follow underlying content |
| "BYOK stops cloud providers from reading." | Authorized compute/decrypt paths still expose plaintext | Verify key access and plaintext execution |
| "HMAC identifiers are anonymous." | Mapping tables and joins persist | Perform re-identification reviews |
| "Aggregates sit outside data protection." | Small cohorts and differencing leak identity | Run disclosure and context reviews |
| "One status code can't be sensitive." | Codes can reveal fraud flags or health conditions | Classify semantic meaning |
| "Raw logs aren't business data." | Logs leak PII, credentials, and errors | Minimize logs at source |
| "Scrubbing bodies at SIEM suffices." | Raw bytes already reached foreign collectors | Sanitize pre-egress |
| "AI 'no training' means zero retention." | Retention/telemetry policies differ from training | Check exact product terms/configs |
| "Embeddings contain zero source data." | Can link back or reconstruct content | Classify and enforce lifecycles |
| "Domain allowlists match approved tenants." | Personal and sandbox accounts share domains | Verify exact entities/accounts |
| "Expired public links mean copies vanished." | Offline downloads and caches survive | Track recipient follow-ups/ledgers |
| "Read-only support roles eliminate risk." | Support still views/copies plaintext | Restrict purposes, fields, windows, sessions |
| "All traffic passes through the API gateway." | Direct SDKs, service APIs, and CLIs bypass | Map PEP coverage honestly |
| "Webhook 200 proves vendor disposition." | Transport ACK ≠ downstream processing/deletion | Separate status states |
| "Delete API 202 means backups purged." | Async backend copies survive | Track readbacks and retention scopes |
| "Legal hold grants all processing uses." | Preservation ≠ business reuse | Enforce strict restricted access |
| "DR backups bypass transfer assessments." | Cross-region copies still require review | Map DR flows and safeguards |
| "Zero DLP alerts means zero improper transfers." | Sensors suffer blind spots (`UNKNOWN`) | Measure coverage and audit |
| "Old approvals hold after subprocessor shifts." | Material data flow changed | Enforce reassessment triggers |
| "Classification matters only in source DBs." | Derived copies and recipients create new scopes | Enforce end-to-end provenance |
| "Country blocklists cover compliance." | Law, purpose, role, and categories interact | Pair flow-specific legal + technical checks |
| "Deleting everything solves every problem." | Conflicts with retention, holds, rights, and utility | Apply lawful, scoped disposition |
| "No raw PII means no governance needed." | Identifiers, inference, and secrets remain risky | Classify by actual content |
| "Edge blocking secures every backend path." | Background jobs, brokers, and AI bypass edges | Apply defense in depth |
| "Adding a subprocessor is just procurement." | Introduces onward transfers and new recipients | Require Data/Legal/Security reviews |
| "Some countries stay safe automatically forever." | Laws, adequacy rulings, and facts evolve | Review against current applicable law |
| "Writing a YAML policy enforces transfers." | Runtime PEPs might remain unwired | Test actual runtime enforcement |
| "Deleting from primary DB means forgotten." | Logs, vectors, backups, and vendor copies persist | Collect copy-specific evidence |

## 40. Checklist and summary

### 40.1. Pre-transfer checklist

- [ ] Defined **business purpose** and assigned data owner for every flow.
- [ ] Reviewed lawful processing basis and transfer rules **independently**.
- [ ] Identified **applicable laws, roles, and jurisdictions** with Legal/Privacy as needed.
- [ ] Data catalog records **sources, categories, sensitivity, record scope, and provenance**.
- [ ] Data minimization prioritizes **no-transfer / aggregate / source-side projections**.
- [ ] Full domain entities never leave when recipients only need a subset.
- [ ] Field/row/time/volume scopes and cumulative budgets enforced by policy.
- [ ] `UNKNOWN`/`UNSCANNABLE` content barred from automatic sensitive transfer.
- [ ] Verified **exact legal entity, service tenant, account, and recipient role**.
- [ ] Maps include **storage, compute, support, control planes, backups, logs, and AI**.
- [ ] Checked **onward subcontractors and authorized regions**.
- [ ] Verified mechanisms, contracts, safeguards, and reviews stay active within exact scope.
- [ ] Legal verified current local/regional transfer and localization duties.
- [ ] Completed TIAs/risk/supplementary measures with owners where warranted.
- [ ] Never treated one DPA/SCC as a blanket permit for all data categories.
- [ ] Planned retention, legal holds, subject rights, and deletion prior to transfer.
- [ ] Encryption/KMS/BYOK never treated as substitutes for authorization and necessity.
- [ ] Audited key custody, decrypt grants, and plaintext execution paths.
- [ ] Separated export/projection permissions from general `READ`.
- [ ] Governed SaaS guest links, personal accounts, and OAuth integrations.
- [ ] Scoped remote support access by task, least privilege, window, and session logs.
- [ ] Locked AI model providers/tools to exact tenants/regions, data-use settings, and safe fallbacks.
- [ ] Classified and minimized prompts, RAG context, embeddings, and traces.
- [ ] Stripped raw SQL bind params, bodies, tokens, and signed URLs from telemetry.
- [ ] Enforced cloud policies/IaC over regions, replication, and snapshot sharing.
- [ ] Prevented failover/DR routing to unapproved destinations.
- [ ] Verified webhook/message headers, partition keys, payloads, and DLQs.
- [ ] Wired API egress PEPs directly to live SDKs and backend paths.
- [ ] Bound versioned approvals to sources, schemas, destinations, contracts, and expiries.
- [ ] Implemented idempotency, version fencing, bounded retries, and state tracking.
- [ ] Separated ACK, received, processed, and disposed states.
- [ ] Tracked derived exports, indexes, logs, backups, and downloads in copy lineage.
- [ ] Coordinated subject rights/corrections/deletions across providers.
- [ ] Configured restores to reapply current deletion/ACL/label ledgers pre-serving.
- [ ] Maintained incident runbooks covering containment, credential rotation, and legal/vendor reviews.
- [ ] Executed negative tests for wrong tenants, unapproved locations, stale approvals, and AI fallbacks.
- [ ] Executed positive tests verifying authorized business operations still run smoothly.
- [ ] Included **unknown/legacy/untested routes** inside KPI denominators.
- [ ] Kept transfer registers strictly metadata-only (safe refs/categories/evidence), no raw PII.
- [ ] Enforced contract-exit updates covering access revocation, return/deletion, and backup checks.
- [ ] Triggered reviews on material vendor, subprocessor, region, or feature changes.
- [ ] Bounded exceptions with exact scope, legal authority, owner, TTL, and cleanup.
- [ ] Never reported "zero risk" solely from zero traffic on one sensor.
- [ ] Never reported "fully erased" while unverified vendor/backup/download copies persist.

### 40.2. Summary

**International transfer** is never a single checkbox on a cloud dashboard. It is an **end-to-end chain spanning authorization, data selection, recipient binding, transmission, onward processing, backups, remote support, and eventual disposition**. Organizations must pair **data classification, purpose limitation, source-side minimization, current legal transfer reviews, exact recipient/subprocessor identity, technical safeguards, and lifecycle evidence**.

Sound design **avoids unnecessary transfers first**, then establishes valid pathways carrying the strict minimum required for operations. Whenever transfers occur, evaluate **applicable laws and safeguards flow-by-flow** rather than assuming one SCC/DPA or cloud region covers every vendor, feature, and copy. Track **unknown flows and residual copies** as real operational states rather than scrubbing them out of dashboards.

**Remember:** **Hosting data in one region, enabling TLS/encryption, or signing a vendor contract never automatically validates every cross-border transfer.** Always **verify purpose, labels/categories, origin/recipients, roles, countries, transfer mechanisms where applicable, subprocessors, and plaintext access paths**, then **minimize pre-export and reconcile outcomes post-transfer**. Assert verified control or deletion **strictly within evidenced scope**, surfacing remaining `UNKNOWN` paths and copies transparently to accountable owners.
