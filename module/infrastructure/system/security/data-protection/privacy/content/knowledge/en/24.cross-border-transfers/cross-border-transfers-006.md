# Risk Assessment for Cross-Border Data Transfers

> **Chapter:** Cross-Border Data Transfers  
> **Scope:** Assessing risks to **individuals** and governance conditions when personal data is transferred, stored, accessed, or processed across borders, including clouds, SDKs, APIs, AI, partners, subcontractors, and remote support access. This lesson connects with Privacy by Design/Default, purpose limitation, minimization, transparency, subject rights, sharing controls, retention/deletion, and privacy impact assessments.

> **Legal Note:** This content is educational material, not legal advice for a transaction. Laws and transfer mechanisms must be verified by **date, territorial scope, data source, party roles, sector, and data categories**. Vietnam/EU examples below rely on materials cross-checked as of **30/11/2026**; real projects require Legal/Privacy confirmation of current regulations and guidance before processing.

## Learning Objectives

After this lesson, learners can:

1. Explain why **cross-border data transfers** are more than uploading files abroad; using foreign platforms, replication, CDNs, SDKs, or remote access may also require assessment under specific laws.
2. Distinguish **data transfer risk assessment**, **transfer impact assessment dossiers** under applicable statutory procedures, **Transfer Impact Assessment – TIA** in the GDPR context, and **PIA/DPIA**; avoid treating these names as the same form.
3. Map **exporter → importer → subprocessor → onward recipient**, identifying data, countries, activities, purposes, access permissions, retention, and actual paths.
4. Analyze risks to individuals: unauthorized access, surveillance, misuse of purpose, difficulty exercising rights, re-identification, discrimination, integrity loss, and inability to delete.
5. Assess destination country/region variables: **laws and practices on data access, availability of redress, supervisory authorities, local requirements**, avoiding judging a country “safe” by gut feeling.
6. Determine **inherent risk**, technical/contractual/organizational measures, **residual risk**, and gaps not solved by numeric scores alone.
7. Separate legal mechanisms permitting transfers from **practical risk-reduction measures**, especially adequacy, SCCs, BCRs, and supplementary measures when GDPR applies.
8. Prepare transfer records, registers, and `APPROVE_SCOPED` / `REVIEW_REQUIRED` / `SUSPEND` decisions with evidence and owners.
9. Build illustrative guards using YAML, PostgreSQL, Java 17/Spring Boot, and test APIs/SDKs/workers without using source code to automatically “rule on legality.”
10. Recognize review triggers: changes in recipients, countries, data fields, purposes, subprocessors, encryption keys, laws, incidents, and subject rights.

## 1. Opening Scenario: Cloud Abroad, Keys at Home

A learning platform collects emails, progress, quiz scores, and usage logs from learners in Vietnam. The Product team wants to:

- Store profiles in a cloud region outside Vietnam to improve availability.
- Send event statistics to a foreign analytics provider via SDK.
- Allow a support team in another country to access when tickets arrive.
- Transfer detailed learning history to an AI provider for course recommendations.
- Back up data in another region within the same cloud provider group.

Engineering says: “Everything uses TLS and encryption at rest. Zero risk.” Legal says: “Just get a contract with the cloud.” Both statements **lack sufficient facts**.

You must know specifically:

1. Which data flows down **each branch**? Do SDK events carry learner IDs or aggregate counts?
2. Who are the sender and recipient, and who decides purpose? Does the provider use data for its own purposes?
3. Who can actually **decrypt or access plaintext**, including support staff and subprocessors?
4. Which countries/regions participate in **storage, processing, remote access, logs, backups, onward transfers**?
5. Which laws apply and what do they require on **dossiers, conditions, notices, transfer mechanisms, rights**?
6. Can the purpose be achieved with **aggregated data, fewer fields, source-side processing, or storage in an appropriate region**?
7. If an individual requests access/rectification/deletion or objects under applicable rights, can the system/recipient execute it?
8. If the recipient is compelled to disclose data under local law, which controls work in that specific scenario?
9. If an incident occurs, who is harmed and how severely?
10. Who has authority to accept **residual risks within permitted scope**, and who has authority to halt flows?

Risk assessment is **an examination of a concrete flow**, not a blanket pass for a provider or country.

## 2. What Is a Cross-Border Transfer, and When Should It Be Examined?

Operationally, flows worth putting in the inventory may include:

- Moving files or databases from domestic servers to foreign servers.
- Sending API payloads from an app to an organization abroad.
- Using a **platform outside the country** to process data collected domestically.
- Cloud backups, disaster recovery, object replication, or log shipping to another region.
- Staff/contractors in another country accessing for support, debugging, account admin, or screen viewing.
- Browser/mobile SDKs/pixels sending IPs, device IDs, URLs, hashed emails, or events directly to foreign recipients.
- Merging data into an international warehouse, AI inference, training, or embedding service.
- Direct recipients forwarding onward to **subprocessors** in other regions.
- Publishing profiles publicly on the Internet; beyond public exposure risks, separately analyze whether this is a transfer under applicable law.

**Do not assert that every form of remote access from abroad is always defined everywhere as a “transfer” under identical provisions.** An example may belong in operational risk assessment without meeting a specific legal definition of transfer in a given case. Separate the two layers.

### 2.1. Distinguishing Data Location from Accessibility

| Scenario | Questions to Review |
| --- | --- |
| DB placed in Vietnam, foreign support has read access | Does remote access fall under transfer scope per relevant law? Who sees plaintext? |
| DB placed abroad, Vietnamese staff administer | Storage/backup regions, vendor, and what legal conditions? |
| Encryption keys held by exporter | Which plaintext or metadata can the recipient process? |
| Vendor holds only ciphertext | Who holds keys; can they link data/metadata? |
| Domestic cloud region, yet telemetry sent abroad | Which network, SDKs, APM/logs, support, and subprocessors? |
| Pseudonymized data remains linkable | May still be personal data; who can combine it? |
| Aggregated data reduced identifiability | Can small groups, repeated queries, or background data enable re-identification? |

**Data residency does not equal data access residency.** A region name on a contract does not prove all processing and support stay restricted there.

## 3. Three Frequently Confused Assessment Types

| Concept | Core Question | Output |
| --- | --- | --- |
| **Cross-border privacy risk assessment** | What harm can the activity cause individuals, and how to mitigate? | Risk register, options, evidence, and residual risk |
| **Transfer impact assessment dossier under Vietnamese law where applicable** | Must the activity prepare/submit or update a dossier under current regulations? | Dossier/annexes and procedures per statutory templates, scope, exemptions |
| **Transfer Impact Assessment – TIA (GDPR context)** | With the chosen transfer mechanism, do destination laws/practices affect safeguard efficacy and require supplementary measures? | Specific transfer assessment, laws/practices, safeguards, and conclusion |
| **PIA/DPIA** | How does a processing activity impact rights/freedoms across lifecycle, and when is it required? | Privacy/processing impact assessment per applicable framework |
| **Vendor security assessment** | Does the provider have adequate security controls for system risks? | Security evidence, remediation, contract inputs |

They **can share facts**, yet **do not replace each other**. For instance, a low internal risk score does not waive a required statutory dossier. Conversely, submitting a statutory dossier does not prove all future flows are safe and purpose-aligned.

### 3.1. Two Independent Decision Gates

- **Legal gate:** are the required mechanisms, bases, conditions, dossiers, and procedures in place to conduct the activity?
- **Practical privacy/security gate:** does implementation protect individual rights adequately, minimize residual risks, and enforce real controls?

An activity must satisfy requirements of **both**—never “compensate” for missing legality with encryption, nor “compensate” for dangerous design with contracts.

## 4. Vietnamese Legal Framework to Cross-Check as of 30/11/2026

Per the Government Legal Portal, **Personal Data Protection Law No. 91/2025/QH15** was enacted on 26/06/2025 and took effect on **01/01/2026**. **Decree 356/2025/NĐ-CP** was issued on 31/12/2025, also effective **01/01/2026**, guiding certain provisions of the Law.

Official sources:
- [Law No. 91/2025/QH15 – Government Legal Portal](https://vanban.chinhphu.vn/?docid=214590&pageid=27160).
- [Decree No. 356/2025/NĐ-CP – Government Legal Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

### 4.1. Article 20 of Law 91/2025/QH15: Classifying Activities

Among scenario groups described in Article 20 are:

1. Transferring personal data stored in Vietnam to a storage system outside Vietnam’s territory.
2. Organizations/individuals in Vietnam transferring personal data to organizations/individuals abroad.
3. Using **platforms outside Vietnam’s territory** to process personal data collected in Vietnam in scenarios described by the article.

The law also regulates the **cross-border personal data transfer impact assessment dossier** and a submission deadline of **60 days from the first date of transfer** where obligations apply, **excluding prescribed exemption cases**. Provisions also cover updates and handling competent authority requests.

**Do not turn the “60 days” milestone into a conclusion that all flows may transfer immediately with zero prior checks.** Before transferring, evaluate purpose suitability, data, recipients, other obligations, and ability to fulfill dossier requirements. Falling under an exemption for the **transfer impact assessment** requirement does not automatically waive all data protection duties.

### 4.2. Exemptions and Implementing Decrees Must Not Be Used Mechanically

Clause 6 Article 20 of the Law lists cases exempt from cross-border transfer impact assessment provisions, such as certain transfers by competent state authorities, data subjects transferring their own data, and scenarios specified by the Law/Government. Decree 356/2025/NĐ-CP details additional cases and **conditions, sequences, and dossier components**, including prescribed forms.

Key lesson: **do not treat an example list as an exemption advisory**. Real enterprises must:

- Check the **exact articles/clauses** of the Law and Decree currently in force.
- Assess specific conditions of each exemption, not just the activity’s name.
- Verify data protection obligations and other sectoral laws.
- Confirm with Legal/Privacy on **dossier templates, timing, filing methods, update workflows, and potential changes**.
- Keep documentation substantiating why a procedure applies or does not apply.

### 4.3. Internal Risk Assessments Are Not Automatic Copies of Statutory Dossiers

An internal `risk_score=4` or self-written technical doc does not equal the **prescribed statutory dossier**. Conversely, preparing/filing a dossier does not replace:

- Controlling SDKs, logging, backups, replication, and remote support.
- Testing permissions and field data minimization.
- Reviewing recipients/subprocessors and real locations.
- Protecting rights of access, rectification, deletion, and choice withdrawal where applicable.
- Monitoring incidents and updating live facts inside dossiers.

If processing **important, core, sectoral, or specially conditioned data**, examine interplay across statutes rather than assuming one text alone suffices.

## 5. When GDPR Applies: Transfer Mechanisms and TIAs Are Related Tasks

GDPR Chapter V establishes mechanisms for transferring personal data to third countries/international organisations within scope, aiming for protection to travel with the data.

Tools may include:

- **Adequacy decision:** decision recognizing an adequate level of protection for a country/territory/mechanism within the decision’s scope.
- **Standard Contractual Clauses (SCCs):** approved model clauses for suitable transfers; pick the right module, parties, annexes, and case.
- **Binding Corporate Rules (BCRs):** binding intra-group rules under approved conditions and applicable activities.
- Other mechanisms/derogations in prescribed scenarios and conditions.

Official references:
- [European Commission – Rules on international data transfers](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/rules-international-data-transfers_en).
- [European Commission – Standard Contractual Clauses](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/standard-contractual-clauses-scc_sw).
- [EDPB – Recommendations 01/2020 on supplementary measures for transfer tools](https://www.edpb.europa.eu/public-consultations/recommendations-012020-on-measures-that-supplement-transfer-tools-to-ensure_en).

### 5.1. TIA: Do Contractual Clauses Actually Work at the Destination?

When using an appropriate tool like SCCs in contexts requiring assessment, do not check only **whether it is signed**. Examine:

1. Who is the recipient, where are they, and what is their role?
2. Which data and purposes are transferred?
3. Could destination laws and practices affect compliance with commitments?
4. What access/demand powers do destination public authorities hold?
5. Do data subjects have effective protections/redress in that context?
6. Do supplementary **technical, contractual, and organizational** measures truly mitigate those risks?
7. Can the required level of protection be ensured for the specific transfer?
8. Must the flow stop/redesign if no effective measures exist?

**SCCs are not a risk-immunity charm**; nor is encryption automatically effective if the importer holds keys and must process all plaintext in the assessed environment. Base decisions on **recipient, data, flow, accessibility, and laws/practices**.

### 5.2. Do Not Copy an EU TIA as a Vietnamese Procedure

A TIA prepared per EDPB guidance is not automatically a cross-border transfer impact assessment dossier under Law 91/2025/QH15; nor do SCCs replace Vietnamese statutory forms/obligations.

A multinational organization may need **multiple parallel assessments**, sharing factual inputs while drawing separate legal conclusions.

## 6. Mapping the True Path of Data, Including Non-Obvious Branches

```mermaid
flowchart TD
    USER[Learners in Vietnam] --> WEB[Web / Mobile]
    WEB --> API[Learning API]
    WEB -.-> SDK[Foreign Analytics SDK]
    API --> DB[(Primary Region Database)]
    API --> MAIL[Foreign Email Provider]
    API --> QUEUE[Queue / Events]
    QUEUE --> REPORT[Warehouse / BI]
    QUEUE --> AI{AI Use Case Assessed?}
    AI -->|Not yet| BLOCK[Do Not Transmit Data]
    AI -->|Conditions met| MODEL[Approved AI Recipient]
    DB --> BACKUP[(Backup / Replica Other Region)]
    DB --> SUPPORT[Remote Support Other Country]
    MAIL --> SUB[Email Vendor Subprocessor]
    REPORT --> EXPORT{Secondary Data Export?}
    EXPORT -->|Unapproved| STOP[Do Not Export]
    EXPORT -->|Conditions met| ALLOW[Scoped Recipient]
    REG[Purpose + Transfer + Recipient Registry] -.-> API
    REG -.-> SDK
    REG -.-> MAIL
    REG -.-> AI
    REG -.-> BACKUP
```

An assessment noting only “DB in Singapore” may miss:

- SDKs sending data **directly from devices**.
- Vendors/email keeping copies in delivery logs.
- Service A shipping logs to an observability provider in another region.
- Remote support viewing plaintext during calls.
- Engineers using production data for debugging in personal notebooks.
- Warehouses exporting to global customer dashboards.
- AI vendors using prompts for independent purposes under different terms.
- Subprocessors accessing from other regions.
- Backup/recovery failovers automatically shifting storage sites.

**Inventories must capture both potential and observed paths**, marking unverified items whenever evidence is lacking.

## 7. Transfer Register: One Record per Activity, Not Just per Country

A corporate group may have multiple services in the same country processing data for distinct purposes. Conversely, one provider may process the same data across multiple regions and subprocessors.

### 7.1. Information to Collect

| Attribute | Example/Meaning |
| --- | --- |
| `transfer_activity_id` | Stable ID of each activity |
| `source_processing_purpose` | Assessed purpose of the sender |
| `exporter` / `importer` | Legal entities, services, roles, and owners |
| `onward_recipients` | Downstream processors, sub-recipients, and purposes |
| `subject_groups` | Learners, children, employees, customers |
| `data_categories` / `fields` | Categories/fields, inferred data, special data |
| `record_scope` | Subjects, tenants, record counts, timeframe |
| `processing_operations` | Store, read, infer, train, send, back up |
| `locations` | Storage, processing, remote admin, backup, and support regions |
| `access_to_plaintext` | Who holds keys/ability to view content and metadata |
| `transfer_trigger` | Event/SDK/API/worker/backup schedule |
| `legal_review_ref` | Scoped conclusion on legal mechanism and obligations |
| `risk_review_ref` | Separate risk assessment for the transfer |
| `agreement/safeguard_refs` | Contracts, deployed safeguards |
| `notice/choice/rights_ref` | Transparency, conditions, and rights execution |
| `retention/deletion_ref` | Duration and end-of-life at the importer |
| `owner/approval/version` | Accountability, validity, history |
| `runtime_evidence` | Network logs, data contracts, tests, and audits |
| `review_triggers` | Changes in country, subprocessor, keys, purpose |

### 7.2. Do Not Auto-Fill `risk=LOW` for a Country

Country is **one dimension of risk**, not the entire conclusion. Two flows to the same country can differ drastically:

- Flow A: a genuinely non-identifiable aggregated report after assessment, containing no personal data to transfer.
- Flow B: full profiles of children and health info where the recipient sees plaintext and holds broad onward-use rights.
- Flow C: ciphertext created at source where the importer lacks keys, yet metadata and processing capabilities still need checking.

Assessment results rely on **flow attributes**, not a country average applied across all three.

## 8. Purpose, Necessity, and Non-Transfer Alternatives

Before asking “under which mechanism can we legally transfer this?”, ask **is transferring personal data at this granularity strictly necessary?**

For instance, to improve lesson content, Product needs only course/week completion counts. Options:

1. Send full per-person events to an international warehouse.
2. Send nameless events with persistent UUIDs capable of linkage.
3. Aggregate within an approved region and transfer counts.
4. Do not transfer; run reports at source and return only dashboards.
5. Use synthetic mock data during experimentation.

If Options 3 or 4 meet the goal, transfer risk can **drop sharply**, though you still verify aggregates do not allow re-identification via small groups or auxiliary sources.

### 8.1. Data Reduction Dimensions

| Dimension | Question | Reduction Option |
| --- | --- | --- |
| Fields | Are email, phone, detailed grades needed? | Field allowlist, projection, summary |
| Precision | Are exact GPS/second-level timestamps needed? | Group by region/week |
| Identifiers | Does the importer need persistent IDs? | Purpose-scoped tokens, proper aggregates |
| Volume | Is full historical data needed? | Bounded timeframe, task-specific subset |
| Frequency | Need to stream every click? | Controlled batch aggregation |
| Duration | How long must the importer retain? | TTL and deletion contracts |
| Recipients | Are multiple vendors needed? | Restrict recipients, process at source |
| Further purposes | Will vendor train/market independently? | Block independent use where inappropriate |

### 8.2. Do Not Confuse Pseudonymization with Anonymization

UUIDs, hashed emails, device IDs, and embeddings can **still link to individuals**. Pseudonymization reduces risk in certain designs yet does not remove data from protection scope. Examine whether the recipient holds matching datasets, inference capabilities, and actual operations.

## 9. Risk Taxonomy: What Can Harm Individuals?

| Risk Category | Concrete Scenario | Potential Privacy Harm |
| --- | --- | --- |
| Unauthorized disclosure | Importer/remote site compromised | Phishing, fraud, harassment, loss of safety |
| Purpose creep | Vendor uses progress data for ads | Loss of control, unexpected profiling |
| Onward transfer | Subprocessor in another country gets raw data | Loss of transparency and enforceability |
| Destination authority access | Recipient compelled to disclose under local law | Privacy rights affected, hard to seek redress |
| Lack of redress | Individuals cannot file complaints or enforce rights | Hard to access/fix/delete, long-term loss of control |
| Data localization/sector limits | Flow restricted by specific statutes | Forced shutdown, violations, service disruption |
| Data integrity | Recipient copy altered or synced backward | Wrong decisions about individuals |
| Availability | Vendor shuts down without proper backups | Unable to access accounts/rights when needed |
| Linkage/re-identification | Importer joins events with identity | Surveillance, revealing private traits |
| Model inference | AI generates learner dropout-risk scores | Adverse treatment, bias, lack of explanation |
| Retention/purpose expiry | Importer keeps and uses after purpose ends | Continued processing out of scope |
| Incident coordination | Vendor fails to supply evidence/rights help | Users unprotected, delayed notifications |
| Cross-tenant/cloud config | Backups/public buckets leak to outsiders | Broad exposure |
| Key/secret mismanagement | Importer holds keys and faces demand/compromise | Encryption fails to protect as intended |

**A strong risk statement starts from the activity and harm to data subjects**, not just “vendor lacks ISO” or “country A has high risk score.”

### 9.1. Risk Statement Structure

```text
Activity / data / recipient
  → enabling risk factor
  → unwanted processing/disclosure event
  → concrete harm to subject groups
```

Example:

> “The system sends identifying learning history of child learners to a foreign AI service; the importer may use data for training and onward recipients are unclear; linking history with identity can build behavioral profiles, causing stigma, loss of autonomy, and hindering learner data deletion.”

Proposed mitigations must address the **causal factors**, such as omitting raw history, prohibiting independent training via suitable controls, verifying onward recipients, capping retention, and running live tests.

## 10. Destination Country Risk: Assessing Law and Practice, Not Intuition

### 10.1. Factors to Research

1. Laws on processing, security, surveillance, and public authority data access.
2. Practical demand patterns for that importer category and information type in the use case.
3. Safeguards, independent oversight conditions, and redress rights of affected persons.
4. Enforceability of safeguards and transfer agreements in the specific context.
5. Importer’s ability to notify regarding access demands where law permits.
6. Any domestic storage requirements or transfer restrictions on specific data/sectors.
7. Legal liabilities and handling of cross-border subject requests.
8. Subprocessors, remote support, and additional onward countries.
9. Changes in statutes, adequacy decisions, or relevant regulatory rulings.
10. Evidence quality from official texts, supervisory authorities, research, and verified practice.

### 10.2. Do Not Substitute a “Country Risk: Green” Report for Analysis

A vendor risk-scoring sheet can be an **initial signal**, never replacing:

- Sector, data category, and the specific importer entity.
- Actual purposes and fields processed.
- Whether the importer sees plaintext, receives metadata, or holds keys.
- Contractual practices and lawful demands in the destination country.
- Support access from third countries.
- Individual rights and effective legal remedies.

Lacking an adequacy decision under a European mechanism **does not automatically forbid every transfer there**; conversely, having adequacy within a certain scope does not erase security, misuse, or retention risks of a specific vendor.

### 10.3. Evidence and Uncertainty

Record:

```text
source_ref + publication_date + accessed_at
+ applicable_jurisdiction + specific_question
+ facts_supported + limitations + reviewer
```

For hard-to-verify claims like “destination authorities always demand this data type,” find credible bases or mark **unknown**. Never substitute prejudice against a country or partner for legal assessment.

## 11. Individual-Centric Impact Assessment Framework

Focus on impact if an event occurs, not just corporate losses.

| Question | Examples |
| --- | --- |
| Who could be affected? | Learners, children, staff, guardians, customers |
| What could be inferred? | Learning ability, health, behavior, location |
| Who might use the info? | Vendor staff, hackers, subcontractors, independent recipients |
| Direct harms? | Phishing, fraud, loss of safety, private info exposure |
| Indirect harms? | Stigma, surveillance, adverse decisions, or lost opportunities |
| Are individuals aware/in control? | Notices, choices, rights, redress |
| How long do impacts last? | TTL, backups, onward copies, AI artifacts |
| Are they reversible? | Practical deletion, re-identification, public copies |
| Are less intrusive options available? | Aggregates, source processing, fewer fields |
| What evidence proves mitigations? | Tests, key custody, recipient audits, rights completion |

### 11.1. Groups Requiring Closer Scrutiny

- **Children and vulnerable persons**, who may suffer disproportionate harm.
- **Sensitive data** or inferences capable of severe consequences.
- Monitored groups dependent on employers or service providers.
- People with limited ability to exercise rights or seek redress in the destination country.
- Datasets joinable with public/partner histories for re-identification.

Do not assume someone belongs to a vulnerable group based on an unproven attribute; assess by context and regulations.

## 12. Quantitative Aids for Discussion: Inherent and Residual Risk

An **internal illustrative model**, not a legal formula:

- **Likelihood (L):** 1 = very unlikely per evidence, 5 = highly likely in context.
- **Severity (S):** 1 = low impact, 5 = severe harm to individuals.
- **Risk band = L × S** prioritizes controls, **not a 0–100% probability**.

| Illustrative Score | Internal Interpretation | Suggested Action |
| --- | --- | --- |
| 1–4 | Lower priority; valid conditions still required | Basic controls, change reviews |
| 5–9 | Clear mitigation needed | Owner, tests, monitoring |
| 10–15 | High priority | Deep review, minimize data before transfer |
| 16–25 | Very high escalation required | Do not start new flow until conditions/risks addressed |

**Scores and thresholds above are illustrative teaching aids.** Never use `L×S≥15` as a legal threshold for a TIA, DPIA, or Vietnamese dossier; those duties arise from statutes and processing traits. Even a low risk score cannot “offset” missing mandatory transfer conditions.

### 12.1. Inherent Risk vs. Residual Risk

Example transferring full history including learners under 18 to AI:

```text
Before controls: L=4, S=5 → 20/25 (illustrative)
After reducing fields, separating identifiers, limiting access, capping retention,
verifying vendor & key custody:
L=2, S=5 → 10/25 (illustrative)
```

S can remain high because if an event occurs, consequences remain severe. Never lower scores simply because **“encrypted” appears in docs**. Require evidence of both mitigation efficacy and stability if laws/recipients change.

### 12.2. Numbers Do Not Replace Causal Stories

A risk register stating merely:

```text
Risk=12, owner=IT, mitigation=encrypt
```

is too vague. Include scenario, data categories, subject groups, recipient, destination, evidence, control design, tests, residual state, reviewer, and handling decision.

## 13. Step-by-Step Repeatable Assessment Process

```mermaid
flowchart TD
    REQUEST[Propose transfer or transfer change] --> MAP[Map source → recipient → onward + locations]
    MAP --> NECESSITY[Substantiate purpose, fields, scope, and alternatives]
    NECESSITY --> LEGAL[Legal: laws, roles, conditions, transfer mechanism / dossier]
    LEGAL --> THREATS[Assess destination law/practice + technical/privacy threats]
    THREATS --> RISK[Risk statements + inherent impact]
    RISK --> CONTROL[Technical, contractual, organizational measures]
    CONTROL --> EVIDENCE[Verify efficacy + residual risk]
    EVIDENCE --> DECISION{Conditions met and risks manageable?}
    DECISION -->|No| STOP[Do not enable / redesign / pick alternative]
    DECISION -->|Hold| REVIEW[Review extra evidence and permissions]
    REVIEW --> LEGAL
    DECISION -->|Yes| APPROVE[Approve exact scope and effective dates]
    APPROVE --> IMPLEMENT[Policy gates, DTOs, keys, retention, tests]
    IMPLEMENT --> MONITOR[Observe runtime, rights, incidents, changes]
    MONITOR --> MAP
```

### Step 1: Map and Inventory

Identify exporter, importer, processors, subprocessors, countries, client/backend flows, remote access, backups, logs, AI, events, and who can see plaintext.

### Step 2: Reduce Data Before Transferring

Justify every field, row, retention; check whether aggregates, genuine anonymous data, local processing, or edge computation work.

### Step 3: Separate Legal Gate

Legal/Privacy determines applicable laws, transfer scope, bases/conditions, real exemptions, procedures/dossiers, and transfer tools where required. Never let internal scores replace this decision.

### Step 4: Assess Destination/Recipient/Processing

Examine data-access laws/practices, redress rights, recipient purpose, staff access, subcontractors, security, key custody, and incident readiness.

### Step 5: Document Risks and Affected People

Each scenario states triggers, harms, impacts, likelihood, evidence, affected groups, and unknowns.

### Step 6: Design Supplementary Safeguards

Prioritize removing unnecessary data; then apply encryption/key management, segmentation, vetted pseudonymization, contracts/onward controls, access controls, audits, rights workflows, and vendor evidence.

### Step 7: Measure Efficacy / Assess Residual Risk

Do not treat controls as “present” and effective without testing. Specifically verify whether the importer can see plaintext in practice.

### Step 8: Decide and Operationalize

Open only flows meeting conditions, with authorized owners, test schedules, policies, and runtime controls. If requirements fail, **do not start or suspend** within needed scope, and redesign.

### Step 9: Event-Driven Reassessment

Changes in country, vendor, subprocessor, contract, purpose, AI model, remote permissions, law, encryption keys, retention, or incidents can invalidate past assessments.

## 14. Technical Measures: Assessing Efficacy in a Specific Threat Model

| Control | Can Help With | Does Not Solve Alone |
| --- | --- | --- |
| TLS/mTLS | Securing transit channel, authenticating services when properly configured | Importer receiving plaintext to process |
| Encryption at rest | Mitigating media/storage access risks | Admins/apps holding keys or key leakage |
| Client-side/envelope encryption with keys outside importer control | Protecting content in certain use cases | Metadata, use cases needing importer plaintext processing |
| Key separation and HSM/KMS policies | Restricting key access and usage auditing | Misconfigured admin/key export rights |
| Pseudonymization | Reducing direct linkage when mapping is separated | Importer holding auxiliary data or linkable IDs |
| Data minimization/aggregation | Reducing transferred personal data | Re-identification via small groups |
| Tenant isolation, ABAC/RBAC/ReBAC | Limiting users and records | Authorized recipient misusing for wrong purpose |
| DLP/egress allowlists | Reducing accidental sends to wrong endpoints/fields | Vendor onward use outside scope |
| Remote session JIT/recording | Limiting support permissions and monitoring | Statutory obligations or redress rights |
| Retention TTL, deletion receipts | Limiting copy persistence | Unexamined backups/AI artifacts or subprocessors |
| Incident SLAs, monitoring | Improving detection and coordination | Loss of protection prior to past incidents |

### 14.1. Crypto Measures Must Match Where Plaintext Is Needed

If the importer must read individual records to train AI, encryption in transit and at rest **does not stop the importer from seeing data during processing**. Never label that activity “zero plaintext risk.”

Conversely, when the recipient holds only ciphertext without keys, controls can be much stronger against certain risks—yet still review metadata, backups, key recovery, admin access, key-compromise events, and remote access.

### 14.2. Data Minimization Often Beats Adding More Contract Clauses

Sending less or no data removes attack scenarios or shrinks impact. For example, omitting personal profiles when a reporting vendor needs only aggregates lowers exposure even if the vendor is breached.

**Data reduction does not mean skipping law:** aggregated outputs may remain identifiable, and other transfer obligations still require situational review.

## 15. Contractual and Organizational Measures

| Measure | Efficacy Questions |
| --- | --- |
| Data processing/transfer agreement | Right roles, purposes, categories, and applicable conditions? |
| SCCs/BCRs or equivalent tools, if GDPR requires | Match flow, parties, annexes, legal status, and practice? |
| Subprocessor approval/change | Known onward recipients, locations, reasons, and advance notice? |
| Ban/limit independent use | Can vendor train/market with data; what controls back this up? |
| Government access handling | Does vendor have workflows to validate/challenge lawful demands, notify when permitted? |
| Incident notification | Real channels, contents, timelines, owners, and practical support? |
| DSAR/rights cooperation | Can find/rectify/delete/restrict data at importer and subprocessors? |
| Audits, certifications, independent reviews | Does evidence match the exact service, version, and data flow? |
| Retention/deletion/return | Execution evidence and backup/restore mechanisms? |
| Fallback/offboarding | Can halt/revoke/reclaim without creating out-of-scope transfers? |

### 15.1. Contracts Fail If Laws/Practices Block Control Operation

In a GDPR TIA context where required, if a contractual clause cannot protect content against relevant access powers, it must be deemed **insufficient** unless effective supplementary measures exist for the specific circumstances.

Never declare a country/provider adequate or inadequate solely from having or lacking one clause. Look at **legal and technical evidence**.

## 16. Case Study A: Aggregated Learning Reports Instead of Full History

**Context:** A platform in Vietnam wants to send metrics to a foreign BI provider to measure lesson completion rates.

**Initial proposal:**
```text
EXPORT learner_id, email, lesson_id, completed_at, device_id,
       test_score, referral_source
FOR ALL LEARNERS
TO external-analytics-warehouse
```

This is overly broad if only course/week completion counts are needed.

### 16.1. Alternative Design

```sql
-- Compute at source; PostgreSQL example.
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

Then assess **small-group thresholds, linkability, recipient purpose, and identifiability** before determining whether the resulting dataset remains personal data.

### 16.2. Risk Comparison Table

| Criterion | Full Event Export | Assessed Aggregated Report |
| --- | --- | --- |
| Persistent identifiers | Has email/learner ID | Not required |
| Behavioral detail | Per-person history | Period counts |
| Dataset joinability | Higher with full IDs | Lower; check small groups |
| Vendor breach impact | Broad, linked to real people | Depends on design and recipient |
| DSAR support | Many identifying copies | Fewer identifying copies if truly aggregated |
| Secondary use potential | Easier for AI/profiling | More restricted per aggregation level |
| Legal classification | Requires review | Still must verify whether personal data remains |

**Case A Conclusion:** Pick the least intrusive method meeting the goal, then verify conditions and evidence. Never conflate transfer decisions with anonymization decisions.

## 17. Case Study B: Domestic Database, Foreign Support Team Accessing Remotely

**Context:** Learner data sits in a storage region in Vietnam. The company hires a support team in another country granted `admin console` access to resolve incidents.

Operations concludes: “No transfer because the database stays in Vietnam.” This is **incomplete reasoning**. Risk assessment must look at actual data visibility and access locations; legal classification follows definitions and circumstances of applicable law.

### 17.1. Questions to Answer

| Dimension | Facts to Verify |
| --- | --- |
| Who accesses? | Legal entity, contracts, staff group, service identity |
| From where? | Remote login country/region, VPN, proxy, remote desktop |
| What permissions? | Screen view, DB queries, CSV exports, decrypt, downloads |
| Which data? | Names, emails, grades, logs, support files, sensitive docs |
| Purpose? | Specific ticket support or managing all tenants |
| Duration? | 30-min JIT, extended sessions, standing access |
| Copies? | Screenshots, clipboard, local disk, session recordings |
| Protections? | MFA, approvals, least privilege, masking, DLP, audits |
| Law? | How do remote access and extraterritorial processing classify? |
| Subject rights? | Can requests execute without creating new copies? |

### 17.2. Risk Reduction Options

1. Support only via **assigned tickets**, scoped by subject/tenant.
2. Return masked data; restrict unmask rights unless strictly necessary.
3. Run diagnostics at source, returning statuses or minimal logs.
4. Use JIT sessions, approvals, MFA, audits, and auto-revocation.
5. Disallow bulk downloads/copies when unnecessary; test DLP efficacy.
6. Assess where session recordings, screenshots, and logs are kept; they may form **another processing flow**.
7. Trigger reviews when staff, access countries, or support vendors change.
8. Confirm legal gates and residual risks before enabling operations.

**Lesson:** “Data stored domestically” may be true yet **fails to answer** whether data is processed or accessed abroad and how individual rights are protected.

## 18. Case Study C: Transferring Data to an AI Provider to Predict Dropout

**Context:** The platform proposes sending emails, lesson history, quiz scores, click behaviors, and some support notes to an AI vendor to predict dropout likelihood.

### 18.1. Separate Purposes Before Assessing Transfer

- **Inference:** predicting for learners needing support within a defined scope.
- **Training/fine-tuning:** using records to build or tune models.
- **Vendor service monitoring:** logs, troubleshooting, anti-abuse.
- **Vendor model improvement:** using customer data to enhance its own products.
- **Downstream decisions:** do predictions affect studies, priority, tuition, or benefits?

An inference agreement **does not automatically allow** independent training or profiling. Every purpose requires checking bases, notices, rights, data fields, retention, and recipients.

### 18.2. Risk Scenarios

| Scenario | Harm to Individuals | Measures to Consider |
| --- | --- | --- |
| Vendor sees full profiles | Exposes detailed behavior and private info | Reduce fields, local processing, role/field controls |
| Data used for shared training | Loss of control over further use | Independent review, contracts, technical controls |
| Embeddings link to individuals | Re-identification and tracking | Assess linkage, drop IDs/copies |
| Inaccurate predictions | Learners evaluated adversely | Human review, accuracy/fairness, applicable rights |
| Unlimited prompt logs | Data outlives use case | Vendor retention, deletion evidence |
| Unknown subprocessors | Loss of recipient/region visibility | Subprocessor mapping and change gates |
| Destination legal access demands | Individual rights may suffer | Destination assessment and safeguard efficacy |
| Data breach at importer | Phishing, harassment, sensitive records exposed | Data minimization, security, incident response |

### 18.3. Try Less Intrusive Options

- Design models relying only on **aggregates or essential features**.
- Experiment with **synthetic data** or validated mock datasets.
- Use source-side processing to limit outbound data.
- Separate identity mapping from inputs where appropriate; check re-linkability.
- Keep children’s/third-party data out unless inside the use case.
- Inspect training/inference logs, outputs, backups, and deletion rights.
- Analyze vendor protections on plaintext.
- Enable transfer only once relevant **legal conditions and privacy risks** are resolved.

**Case C Conclusion:** “Encrypt data in transit” secures the channel, yet does not solve the risk of the vendor **needing plaintext to train**. Never mark `risk_eliminated=true` just because TLS works.

## 19. Onward Transfers and Subcontractor Chains

A data path can extend beyond one hop:

```mermaid
sequenceDiagram
    participant U as Learner
    participant V as Platform in Vietnam
    participant P as Processor in Country A
    participant S as Subprocessor in Country B
    participant R as Support Team in Country C
    U->>V: Data per purpose
    V->>P: Minimal reviewed fields
    P->>S: Portion for onward processing
    R-->>P: Authorized remote support access
    P-->>V: Subprocessor / location update
    V->>V: Re-assess transfer paths + legal gates
    V-->>P: Scoped approval or halt request
    P-->>V: Evidence of rights, retention, deletion
```

This diagram **illustrates a hypothetical scenario only**, assigning no subcontractor structure to any specific vendor.

### 19.1. Processing Chain Must Be Assessed at Every Relevant Hop

- Who determines purpose at the onward step?
- Can the next party read plaintext, metadata, or only ciphertext?
- Which new countries/regions appear?
- Are there clauses, safeguards, or rules governing that onward transfer?
- Does the primary vendor know and control changes?
- Are there contractual/statutory notice/approval mechanisms?
- Do subject rights execute down the chain?
- Are deletion/return and backups coordinated?
- Which processing paths can be stopped when risk emerges?

**Do not assume a vendor having a subprocessor list means all onward processing complies with law.** Inspect **purposes, facts, locations, scopes, and evidence**.

### 19.2. Versioned Regional Reviews

A vendor may add regions or subprocessors without renaming the contract. Manage **versions** of:

```text
recipient + service + purpose + data_fields + locations
+ onward_recipients + encryption_key_custody + retention
```

Any material change in this tuple must trigger a **transfer assessment reconciliation**, not just editing a company-name list.

## 20. Detailed Risk Register: From Cause to Decision

Example for activity `learning-ai-features-v1`:

| Risk ID | Event and Harm | Inherent (Illustrative) | Mitigation | Required Evidence | Residual (Illustrative) |
| --- | --- | --- | --- | --- | --- |
| R1 | Importer sees full progress to profile out of purpose | L4×S4=16 | Reduce fields, block independent use, scoped adapter | Contract + payload test | L2×S4=8 |
| R2 | Subprocessor in unreviewed region holds copies | L4×S4=16 | Onward map, approval/change notice, egress | Register + audit | Unassessed |
| R3 | Difficult to fulfill deletion across training artifacts | L3×S5=15 | Do not train on raw PII, deletion limit evidence | Vendor demo/contract/test | Unverified |
| R4 | Remote support views wrong tenant’s data | L3×S4=12 | JIT, ABAC, tenant filters, session audits | Negative tests | L1×S4=4 |
| R5 | Access demands under destination law | Per live TIA | Key design/supplementary review | Legal analysis + crypto model | Inconclusive |
| R6 | Backup restore replays suspended transfer | L3×S3=9 | Rights/policy replay, send-time gate | Restore test | L1×S3=3 |

Values are **exercises**, not real evaluations of any country or vendor. For R5, do not assign arbitrary scores when critical legal or technical facts are missing; request expert review.

### 20.1. Fields a Risk Register Must Not Omit

- Event, cause, recipient, destination, and data scope.
- Subject groups and concrete harms.
- Evidence sources and confidence levels.
- Inherent likelihood/severity, or reasons why estimation is impossible yet.
- Technical/contractual/organizational measures **tied to exact risks**.
- Implementation owner and independent verification owner.
- Test outcomes and control limitations.
- Residual risk and remaining unknowns.
- Legal conditions checked **separately**.
- Clear statuses: `OPEN`, `MITIGATING`, `VERIFIED`, `SUSPENDED`.
- Review date, update triggers, conclusion, and approver.

### 20.2. Do Not Use Risk Acceptance to Bypass Law

Suppose `residualRisk=6`, yet the activity has not verified statutory dossier/transfer duties or transfer mechanisms under applicable law. Never mark `APPROVED` just because the score sits below an internal threshold.

Risk can be accepted only within **legal authority and statutory bounds**. When mandatory conditions remain unmet, the proper action may be **do not transfer, suspend, or redesign**.

## 21. Actionable Decision Types

| Decision | Meaning | Action |
| --- | --- | --- |
| `APPROVE_SCOPED` | Meets conditions for specific activity + recipient + fields + locations + purpose | Operate with controls and expiry |
| `CONDITIONAL` | Proceedable once stated conditions are completed | Do not enable before verifying conditions |
| `REVIEW_REQUIRED` | Insufficient facts/legal/evidence; cannot conclude | Do not run new flow; request review |
| `REDESIGN` | Flow too broad/unmitigated risk yet alternatives exist | Reduce fields, process locally, switch recipient |
| `SUSPEND` | Active flow must stop within needed scope | Block outbound, queues, tokens; track rights |
| `DENY` | Not permitted under applicable decision/grounds | Do not activate; log rationale and re-proposal path |

Decisions must contain:

```text
decision_id + legal_review_ref + risk_review_ref
+ approved_purpose + recipient + locations
+ allowed_fields + operations + subject_scope
+ valid_from/until + approver + evidence + triggers
```

`APPROVE_SCOPED` is not `APPROVE_ALL_FUTURE_DATA`.

### 21.1. Runtime Updates Must Be Timely and Properly Scoped

If a vendor is suspended, a worker caching yesterday’s permit might keep sending data. Design policy versions, TTL/invalidation, send-time checks, key revocation, and monitoring accordingly.

Conversely, **an incident in an analytics SDK** does not automatically justify halting authentication emails with a separate vendor; gate by **transfer activity**, not a single global switch breaking unrelated services.

## 22. Responsibility Governance (Illustrative RACI)

| Task | Product/Processing Owner | Data Owner | Privacy Owner | Legal/DPO per Role | Vendor Owner | Security/Engineering |
| --- | --- | --- | --- | --- | --- | --- |
| Propose transfer purpose | **A/R** | C | C | C | C | C |
| Map data/fields/subjects | C | **A/R** | C | C when needed | C | R lineage |
| Classify laws, dossiers, transfer tools | C | C | R coordination | **A/C expert** per real authority | C | I |
| Assess risks/harms to individuals | C | R data | **A/R** privacy workflow | C | C | R evidence |
| Destination law / TIA where needed | C | C | R workflow | **A/C expert** | R vendor facts | C crypto |
| Vendors/subprocessors/onward | C | C | C | C | **A/R** | R technical controls |
| Design encryption, DTOs, IAM, egress | C | C | C | I | C | **A/R** |
| Test fields, regions, keys, transfer gates | I | R scope | C | I | C | **A/R** |
| Scoped decision/approval | **A** business per authority | R fields | R privacy gate | C law | C | R implementation |
| Cross-border DSAR/retention | C | **A** data | R coordination | C exceptions | R vendor | R execution |
| Incidents and suspension | C | R impact | R privacy | C notifications | R recipient | **A/R** containment |
| Periodic/trigger re-reviews | R purpose | R fields | **A/R** coordination | C if law changes | R vendor updates | R runtime |

RACI is an **internal example**, not determining statutory controller/processor status or DPO authority. Business risk approvers cannot override mandatory legal decisions.

### 22.1. Escalation on Disagreements

If Product wants to launch AI this week while Legal lacks onward-recipient facts, Security has not verified key custody, and Privacy lacks a risk conclusion:

1. Document facts and gaps clearly.
2. Compare non-transfer/data-reduction alternatives.
3. Approve only parts **meeting conditions**, never opening the full dataset.
4. If no valid option exists, pause the affected use case.
5. Assign owners for every missing piece of evidence and condition.
6. Re-review once evidence arrives; never flip `PENDING` to `APPROVED` just for a product deadline.

## 23. YAML: Assessment Record for an Unapproved Transfer

```yaml
transfer_activity_id: learning-report-cross-border-v1
status: DRAFT
source_processing_activity: weekly-course-completion-report
sender_purpose: improve_course_content_using_weekly_aggregates
data_owner: learning-data-owner
privacy_owner: privacy-program-owner
processing_owner: learning-product-owner

exporter:
  legal_entity_ref: organization-in-vietnam
  source_system: learning-reporting-service
  trusted_service_identity: reporting-worker

importer:
  recipient_id: analytics-service-candidate
  legal_entity_ref: PENDING_VENDOR_VERIFICATION
  role_review_ref: PENDING_LEGAL_ROLE_REVIEW
  recipient_purpose: store_and_display_aggregated_report
  independent_use_allowed: false
  onward_recipients: PENDING_SUBPROCESSOR_REVIEW

data:
  subject_groups:
    - learners
  source_fields:
    - course_id
    - completed_at
  outbound_fields:
    - course_id
    - completion_week
    - completion_count
  precise_identifiers_allowed: false
  record_scope: authorized_tenant_courses_only
  reidentification_risk_review: PENDING

locations:
  exporter_region: VN
  importer_storage_country: PENDING
  importer_processing_countries: PENDING
  remote_support_countries: PENDING
  backup_countries: PENDING

legal:
  applicability_review_ref: PENDING
  vietnam_cross_border_dossier_review: PENDING
  gdpr_chapter_v_applicability: PENDING
  transfer_mechanism_ref: PENDING_IF_REQUIRED
  privacy_notice_review_ref: PENDING
  subject_rights_ref: learner-rights-workflow

risk:
  inherent_review_ref: PENDING
  destination_law_and_practice_ref: PENDING
  controls_evidence_ref: PENDING
  residual_review_ref: PENDING
  pia_dpia_screening_ref: PENDING

technical:
  approved_recipient_endpoint_ref: PENDING
  field_allowlist_version: v1-draft
  key_custody_review_ref: PENDING
  queue_and_backup_review_ref: PENDING
  deletion_and_retention_ref: PENDING

decision:
  state: NOT_APPROVED
  approver: null
  effective_from: null
  effective_until: null
  outbound_enabled: false

review_triggers:
  - new_purpose
  - new_field
  - new_recipient
  - new_country_or_remote_access
  - new_subprocessor
  - changed_encryption_key_custody
  - changed_retention_or_rights
  - new_ai_or_sdk_processing
  - relevant_law_or_incident_change
```

**This is a DRAFT illustration**, not a statutory filing under Vietnamese templates nor a completed EU TIA. `PENDING` and `NOT_APPROVED` must never be treated at runtime as transfer authorization.

## 24. PostgreSQL: Storing Scoped Transfer Decisions

This is an example schema for **governance metadata**, containing no full learner profiles.

```sql
CREATE TABLE privacy_transfer_activity (
    transfer_activity_id TEXT PRIMARY KEY,
    sender_purpose TEXT NOT NULL,
    importer_id TEXT NOT NULL,
    importer_purpose TEXT NOT NULL,
    primary_destination_country TEXT,
    owner_id TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVE_SCOPED',
        'SUSPENDED', 'RETIRED'
      )
    ),
    legal_review_ref TEXT,
    risk_review_ref TEXT,
    residual_risk_review_ref TEXT,
    rights_workflow_ref TEXT,
    retention_policy_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE privacy_transfer_allowed_field (
    transfer_activity_id TEXT NOT NULL
      REFERENCES privacy_transfer_activity(transfer_activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (transfer_activity_id, field_key)
);

CREATE TABLE privacy_transfer_destination (
    transfer_activity_id TEXT NOT NULL
      REFERENCES privacy_transfer_activity(transfer_activity_id),
    destination_country TEXT NOT NULL,
    access_mode TEXT NOT NULL CHECK (
      access_mode IN (
        'STORAGE', 'PROCESSING', 'REMOTE_ACCESS',
        'BACKUP', 'ONWARD'
      )
    ),
    PRIMARY KEY (
      transfer_activity_id, destination_country, access_mode
    )
);

CREATE TABLE privacy_transfer_decision_event (
    decision_event_id UUID PRIMARY KEY,
    transfer_activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    importer_reference TEXT NOT NULL,
    policy_version TEXT,
    outcome TEXT NOT NULL CHECK (
      outcome IN (
        'PERMIT_SCOPED', 'REVIEW_REQUIRED',
        'DENY', 'SUSPEND'
      )
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

**Limitations:** Production also requires **versioned approvals, issuer/recipient roles, subprocessor links, tenant/resource scopes, legal conditions, access controls, secure audits, incident triggers, retention evidence, storage regions/endpoints, privacy rights, and read-only registry policies**. `primary_destination_country` does not replace the table listing **all** processing locations.

### 24.1. Detecting Approved Transfers Missing Assessments

```sql
SELECT transfer_activity_id, importer_id, owner_id
FROM privacy_transfer_activity
WHERE approval_state = 'APPROVE_SCOPED'
  AND (
    legal_review_ref IS NULL
    OR risk_review_ref IS NULL
    OR residual_risk_review_ref IS NULL
    OR approved_at IS NULL
  );
```

This is a **metadata quality alert**, not a legal violation ruling. Every `NOT_APPLICABLE` must carry review and rationale, not merely left NULL or filled with fake references.

### 24.2. Checking Expired Approvals

```sql
SELECT transfer_activity_id, importer_id, effective_until
FROM privacy_transfer_activity
WHERE approval_state = 'APPROVE_SCOPED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Expired rules must **stop permitting at runtime**, including workers, queues, and caches. A database row does not prove the transfer is still occurring; reconcile against network egress and jobs.

### 24.3. Comparing Recorded Destinations Against Live Runtime

```sql
-- The actual_transfer_observation table is a HYPOTHETICAL telemetry source
-- that must be designed and protected separately in the application.
SELECT o.transfer_activity_id, o.destination_country
FROM actual_transfer_observation AS o
LEFT JOIN privacy_transfer_destination AS d
  ON d.transfer_activity_id = o.transfer_activity_id
 AND d.destination_country = o.destination_country
 AND d.access_mode = o.access_mode
WHERE d.transfer_activity_id IS NULL;
```

This lesson **does not define** `actual_transfer_observation` in the DDL above; the example illustrates reconciling the data plane with the policy plane. Telemetry must never store full PII/tokens just to measure transfers.

## 25. Java 17 / Spring Boot: Guarding Transfers by Approval and Destination

This code is an **architectural slice**, not a standalone compilable application. Catalog, principal, authentication, service identity, and adapter interfaces must be implemented. The guard **enforces reviewed policies only**; it never computes legal conclusions.

### 25.1. Defining Request and Decision

```java
import java.util.Set;

public enum TransferDecision {
    PERMIT_SCOPED,
    REVIEW_REQUIRED,
    SUSPEND,
    DENY
}

public record TransferContext(
    String transferActivityId,
    String authenticatedServiceId,
    String senderPurpose,
    String importerId,
    String destinationCountry,
    String subjectReference,
    String tenantReference,
    String resourceReference,
    String operation,
    Set<String> requestedFields
) {}

public record TransferResult(
    TransferDecision decision,
    String reasonCode,
    String policyVersion
) {}
```

### 25.2. Control-Separation Interfaces

```java
import java.util.Optional;
import java.util.Set;

public interface ApprovedTransferCatalog {
    Optional<ApprovedTransferPolicy> findCurrentApproved(
        String transferActivityId);
}

public interface ApprovedTransferPolicy {
    String version();
    boolean suspended();
    boolean actorAllowed(String serviceId);
    boolean purposeAllowed(String senderPurpose);
    boolean importerAllowed(String importerId);
    boolean destinationAllowed(
        String importerId, String destinationCountry);
    boolean operationAllowed(String operation);
    Set<String> allowedFields();
    boolean requiresCurrentSubjectChoice();
}

public interface TransferResourceAuthorization {
    boolean canTransfer(
        String serviceId, String tenantReference,
        String resourceReference, String subjectReference);
}

public interface TransferSubjectCondition {
    boolean isSatisfied(
        String subjectReference, String senderPurpose,
        String importerId);
}
```

`TransferSubjectCondition` illustrates checking subject/purpose state when an **activity requires that condition**. Never force consent onto every transfer; many conditions are vetted at the activity level, and other rights must also be implemented per use case.

### 25.3. Guard Denies Transfers by Default When Policy Is Missing

```java
import org.springframework.stereotype.Service;

@Service
public class TransferPolicyGuard {
    private final ApprovedTransferCatalog catalog;
    private final TransferResourceAuthorization resources;
    private final TransferSubjectCondition subjectConditions;

    public TransferPolicyGuard(
            ApprovedTransferCatalog catalog,
            TransferResourceAuthorization resources,
            TransferSubjectCondition subjectConditions) {
        this.catalog = catalog;
        this.resources = resources;
        this.subjectConditions = subjectConditions;
    }

    public TransferResult evaluate(TransferContext c) {
        if (c == null
                || c.transferActivityId() == null
                || c.authenticatedServiceId() == null
                || c.senderPurpose() == null
                || c.importerId() == null
                || c.destinationCountry() == null
                || c.subjectReference() == null
                || c.tenantReference() == null
                || c.resourceReference() == null
                || c.operation() == null
                || c.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var p = catalog.findCurrentApproved(
            c.transferActivityId()).orElse(null);
        if (p == null) {
            return new TransferResult(
                TransferDecision.REVIEW_REQUIRED,
                "NO_CURRENT_APPROVED_TRANSFER", "none");
        }

        if (p.suspended()) {
            return new TransferResult(
                TransferDecision.SUSPEND,
                "TRANSFER_SUSPENDED", p.version());
        }

        if (!p.actorAllowed(c.authenticatedServiceId())
                || !p.purposeAllowed(c.senderPurpose())
                || !p.importerAllowed(c.importerId())
                || !p.destinationAllowed(
                    c.importerId(), c.destinationCountry())
                || !p.operationAllowed(c.operation())
                || !p.allowedFields().containsAll(
                    c.requestedFields())) {
            return deny("ACTOR_PURPOSE_DESTINATION_OR_FIELD_OUT_OF_SCOPE");
        }

        if (!resources.canTransfer(
                c.authenticatedServiceId(),
                c.tenantReference(),
                c.resourceReference(),
                c.subjectReference())) {
            return deny("SUBJECT_RESOURCE_NOT_AUTHORIZED");
        }

        if (p.requiresCurrentSubjectChoice()
                && !subjectConditions.isSatisfied(
                    c.subjectReference(),
                    c.senderPurpose(),
                    c.importerId())) {
            return deny("SUBJECT_CONDITION_NOT_SATISFIED");
        }

        return new TransferResult(
            TransferDecision.PERMIT_SCOPED,
            "SCOPED_POLICY_PASSED", p.version());
    }

    private static TransferResult deny(String reason) {
        return new TransferResult(
            TransferDecision.DENY, reason, "none");
    }
}
```

**What this example does not yet address:**

- Caller-supplied `destinationCountry` **is not proof of where data truly goes**; adapters must resolve destinations from a **trusted importer/endpoint registry** and reconcile egress, remote access, and onward processing.
- `authenticatedServiceId`, tenant, and subject mappings must come from **verified identities**. Never trust client JSON to pick permissions.
- `findCurrentApproved` must verify authority, legal review, risk review, validity/version; never admit `DRAFT`.
- The guard checks one subject/resource; batch transfers need **set-level scoping** or per-item checks per design—never use one permit to export everyone.
- Key custody, locations, transfer tools, subprocessors, vendor agreements, retention, rights, and incident states must be governed in **policy reviews** and runtime where suitable.
- Protect against **TOCTOU** between decision and dispatch, cache invalidation, retries, and revocation on `SUSPEND`.
- `PERMIT_SCOPED` applies solely to **the exact requested fields**; data readers/DTOs must guarantee no other fields appear.
- Never use a `PERMIT` response from security code to replace legal conclusions or statutory filings.

### 25.4. Worker Sends Only Typed Payloads to Approved Adapters

```java
import java.util.Set;
import java.util.UUID;
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.stereotype.Service;

public record CourseReportPayload(
    @JsonProperty("course_id") UUID courseId,
    @JsonProperty("completion_week") String completionWeek,
    @JsonProperty("completion_count") long completionCount
) {}

@Service
public class CourseReportTransferWorker {
    private final TransferPolicyGuard transferGuard;
    private final ScopedCourseReportReader reportReader;
    private final ApprovedAnalyticsImporter importer;

    public CourseReportTransferWorker(
            TransferPolicyGuard transferGuard,
            ScopedCourseReportReader reportReader,
            ApprovedAnalyticsImporter importer) {
        this.transferGuard = transferGuard;
        this.reportReader = reportReader;
        this.importer = importer;
    }

    public void send(
            AuthenticatedWorker actor,
            UUID tenantId,
            UUID reportId,
            String subjectScopeRef) {

        var context = new TransferContext(
            "learning-report-cross-border-v1",
            actor.serviceId(),
            "improve_course_content_using_weekly_aggregates",
            "analytics-service-candidate",
            "DESTINATION_FROM_TRUSTED_REGISTRY",
            subjectScopeRef,
            tenantId.toString(),
            reportId.toString(),
            "SEND_AGGREGATE",
            Set.of(
                "course_id",
                "completion_week",
                "completion_count")
        );

        var decision = transferGuard.evaluate(context);
        if (decision.decision()
                != TransferDecision.PERMIT_SCOPED) {
            throw new TransferNotAuthorizedException(
                decision.reasonCode());
        }

        // Read scoped by tenant and resource, exact three fields;
        // importer adapter points server-side to the reviewed endpoint.
        CourseReportPayload payload =
            reportReader.readAuthorizedAggregate(
                actor, tenantId, reportId);

        importer.send(payload);
    }
}
```

`ScopedCourseReportReader`, `ApprovedAnalyticsImporter`, `AuthenticatedWorker`, and the exception are **hypothetical** components. `DESTINATION_FROM_TRUSTED_REGISTRY` is an **illustrative placeholder**, not a real country. Real apps must resolve the destination from a trusted registry **before evaluating**, never hardcoding placeholders or trusting client input.

**Note:** If the aggregated report genuinely ceases to be personal data under a credible assessment, a different legal classification may arise for output data; never assume this merely because the DTO omits names. Source data controls remain mandatory.

## 26. JUnit and E2E Testing: Denial Must Lead to Zero Outbound

### 26.1. Unit Test When No Approved Transfer Exists

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class TransferPolicyGuardTest {
    @Test
    void missingApprovedTransferDoesNotPermit() {
        var catalog = mock(ApprovedTransferCatalog.class);
        var resources = mock(TransferResourceAuthorization.class);
        var subject = mock(TransferSubjectCondition.class);

        when(catalog.findCurrentApproved("new-ai-export"))
            .thenReturn(Optional.empty());

        var guard = new TransferPolicyGuard(
            catalog, resources, subject);

        var result = guard.evaluate(new TransferContext(
            "new-ai-export",
            "learning-ai-worker",
            "train-external-model",
            "unreviewed-importer",
            "UNVERIFIED_COUNTRY",
            "learner-ref",
            "tenant-ref",
            "dataset-ref",
            "BULK_EXPORT",
            Set.of("email", "lessonHistory")
        ));

        assertEquals(
            TransferDecision.REVIEW_REQUIRED,
            result.decision());
        verifyNoInteractions(resources, subject);
    }
}
```

Unit tests only prove **the guard does not permit without policy**. They do not prove the API sends nothing, data classification is right, or legal conditions are satisfied.

### 26.2. Exact-Field JSON Contract Test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class CourseReportPayloadTest {
    @Test
    void exportsOnlyApprovedAggregateFields()
            throws Exception {
        var payload = new CourseReportPayload(
            UUID.fromString(
                "11111111-1111-4111-8111-111111111111"),
            "2026-W48", 42L);

        var mapper = new ObjectMapper();
        var json = mapper.readTree(
            mapper.writeValueAsString(payload));

        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of(
            "course_id", "completion_week", "completion_count"),
            fields);
    }
}
```

The example uses `@JsonProperty` so actual JSON wire field names match **snake_case** `requestedFields` in the policy. **Never allow field-name mismatches where the policy checks one set while the serializer emits another.**

### 26.3. E2E Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Transfer lacks approved legal/risk review | Do not send |
| Policy `SUSPENDED` | Zero outbound; worker does not retry endlessly |
| Unapproved importer | Cannot switch recipient via client URL |
| Caller-claimed destination differs from live endpoint | Guard/adapter detects and blocks/alerts |
| Adding `email` to aggregate DTO | Exact-field test fails |
| Tenant A requests Tenant B’s report | Does not read or send B’s data |
| User withdraws choice on consent-based purpose | Re-checked prior to send-time |
| Service has an independent legal basis | Does not falsely depend on marketing consent |
| Queue retries after vendor switches region | Does not use stale permit |
| SDK sends before conditions met | Zero out-of-scope network requests |
| Storage country unchanged, new remote support country | Triggers review |
| Subprocessor changes | Change gate and contract reconciliation |
| Importer holds unexpected decryption rights | Key test/control review fails |
| Report has single-person group | Alert on re-identification risk |
| DSAR deleted at source, not yet sent to vendor | Do not report rights complete end-to-end |
| Backup snapshot predating `SUSPEND` restored | State/policy reapplied prior to traffic |
| Egress connects to endpoint absent from registry | Alert and restrict per policy |
| Decision logs | Contain no tokens, payloads, or full PII |
| Contract approved yet technical egress exceeds fields | Block or trigger incident |
| Law or transfer mechanism decision changes | Re-review before/at required timing |

### 26.4. Inspect More Than API Statuses

An integration test checking only `status=403` does not prove no background send ran. Inspect network mocks/recorders, queue consumers, browser SDKs, subprocessor changes, tokens, exports, and storage replication where feasible.

## 27. Incidents and Subject Rights Across National Chains

An importer suffering an incident may hold copies across:

- Primary storage.
- Logs/telemetry and debugging.
- Search indexes, caches, queues/DLQs.
- Backups and DR in other regions.
- Notebooks, AI training artifacts, embeddings.
- Subprocessors or remote support workspaces.

### 27.1. Impact Classification

1. Was data accessed or leaked unauthorizedly? Who could see plaintext?
2. Was data altered, causing incorrect profiles/decisions about individuals?
3. Did data become unavailable or lost?
4. Was data reused for unassessed purposes?
5. Is there re-identification or linkage risk?
6. Are there incident/notification obligations in Vietnam, the EU, or relevant jurisdictions?
7. Can transfers stop while keeping essential services safe?
8. How are pending DSAR, deletion, rectification, restriction, or choice-withdrawal requests impacted?
9. Must transfer tools or territories be paused/remediated?
10. Who holds evidence and accountability for working with vendors/subprocessors?

**Never enforce a universal notification deadline for every case.** Determine applicable laws, roles, timelines, and real duties. Even without exfiltration proof, examine integrity/availability and privacy risks.

### 27.2. DSARs Do Not End Upon Emailing the Importer

```mermaid
sequenceDiagram
    participant S as Data Subject
    participant P as Privacy/DSAR
    participant O as Data Owner
    participant E as Exporter Systems
    participant I as Importer
    participant U as Subprocessor
    S->>P: Request under applicable rights
    P->>P: Verify subject and scope
    P->>O: Identify datasets, transfers, and exceptions
    O->>E: Query/restrict source data
    E->>I: Request scoped rectify/delete/restrict
    I->>U: Coordinate onward copies where needed
    U-->>I: Evidence or remaining artifacts
    I-->>E: Results and limitations
    E-->>P: Status verified/partial/exception
    P-->>S: Honest response per law
```

If the importer only **ACKNOWLEDGED**, never reply **DELETED_EVERYWHERE**. A deletion request may carry retention exceptions under verification duties; an exception for one record grants no license to reuse it for ads or unrelated AI.

### 27.3. Backup/Restore and Policy Changes

When restoring old snapshots, replay/reconcile:

- Deletion/restriction decisions and consent/objection states.
- Suspended vendors/transfer activities.
- Revoked API keys and access grants.
- Subprocessors or countries removed from scope.
- Matured data retention/disposition actions.
- Jobs/queues capable of dispatching stale data.

A technically successful backup restore **is not a privacy-compliant restore** if permissions and policies roll backward.

## 28. Post-Approval Risk Monitoring

| Metric or Evidence | Aims to Detect | Must Remember |
| --- | --- | --- |
| Outbound endpoints vs. transfer registry | New unreviewed data flows | Cover both SDKs and backends |
| Live processing locations vs. approved | Region/remote access drift | Not just primary DB region |
| New subprocessor disclosures | New onward recipients | Vendor self-reports need verification |
| Field counts and exact-field diffs | Payload expansion | Do not log full PII |
| Policy versions used by workers | Stale permits post-suspend | Test caches/queues |
| Key access and crypto controls | Importer holding unintended plaintext? | KMS logs, threat models |
| Transfer-related DSAR completion | Do rights reach importers? | ACK differs from action |
| Vendor retention/deletion evidence | Are copies governed? | Backups and subprocessors |
| Incident response and notification reviews | Proper coordination on incidents? | Roles/laws/timelines differ |
| Changes in local laws/practices | Do transfer safeguards hold? | Dated legal reviews |
| Count of unknown locations | Incomplete maps | Never treat unknown as safe |
| Approved transfers lacking active owner | Accountability gaps | Need reviews/recertification |
| PIA/DPIA/TIA legal triggers | New obligations? | Never rely on arbitrary L×S scores |
| Residual risk mitigation tests | Real control efficacy? | Evidence over promises |

### 28.1. Audit Minimization

Do not collect every email/grade into logs just to audit transfers. Audits may store:

```text
activity_id + policy_version + actor_ref
+ importer_ref + destination_category
+ operation + decision + reason_code + timestamp
+ bounded_correlation_id
```

Even these references can be personal data or sensitive metadata requiring separate permissions, retention, and protection.

## 29. Common Misconceptions

| Misconception | Why Wrong/Incomplete | Better Practice |
| --- | --- | --- |
| “DB is domestic so zero transfer risk” | SDKs, remote support, logs may cross borders | Map real data plane |
| “Using TLS makes transfers safe” | Importer can read plaintext | Analyze key custody, purpose, and laws |
| “Signed NDA/SCCs so we’re done” | Contracts alone fail against all risks | Verify right tool, TIA, and supplementary measures where needed |
| “All Vietnam activities require SCCs” | SCCs are a GDPR-context instrument | Assess separate applicable laws |
| “EU TIA equals Vietnam transfer dossier” | Legal requirements differ | Two independent legal gates when both apply |
| “Every transfer requires consent” | Bases/conditions may vary | Review by purpose and law |
| “Dossier exemption means exempt from data protection” | Procedural exemption does not waive other duties | Document exact exemption scope |
| “Country adequacy means vendor has zero risk” | Security, purpose, retention still need assessment | Vendor/flow-specific risk |
| “No adequacy means total ban on transfers” | Other mechanisms exist under GDPR conditions | Check right tools and safeguards |
| “Cloud region = sole processing location” | Logs, support, backups, and onward exist | Inventory all locations |
| “Hashed data is anonymous” | Can be re-linked | Check re-identification |
| “Risk=LOW so no legal dossier needed” | Internal score does not replace statutes | Legal assessment prior to approval |
| “Risk score 20 definitely breaks the law” | Severity does not prove statutory duty or breach | Separate harm, law, and evidence |
| “Recipient has ISO so local laws don’t matter” | Security certs do not alter local laws | Destination law assessment |
| “Importer stores ciphertext so no personal data” | Metadata, keys, context can link | Check legal and technical facts |
| “Data Owner approval suffices” | Legal/Privacy duties may remain | Govern with proper authority |
| “Vendor doesn’t know subprocessors so proceed” | Unclear recipients and permissions | Review/block insufficient scope |
| “No need for deletion rights once data goes abroad” | Rights still apply where mandated | Contractual/technical workflows |
| “Only changed region in YAML” | Data plane might remain unchanged | Egress/infra verification |
| “Queued jobs may send after suspension” | Conditions changed | Send-time recheck |
| “Shutting down DB stops all transfers” | SDKs, webhooks, backups keep running | End-to-end data-flow containment |
| “Data export has only email so low risk” | Emails tie to sensitive history and phishing | Contextual impact |
| “Vendor A approved so all A’s APIs allowed” | Services/purposes/fields differ | Activity-based transfer policies |
| “Deleting in source DB deletes at importer” | Onward/backups/caches remain | Rights orchestration and evidence |
| “Last year’s legal review lasts forever” | Laws, practices, vendors, keys change | Event-driven and periodic reviews |
| “Missing facts so record L=1” | Unknown does not mean low risk | Mark `UNKNOWN`, require evidence |

## 30. Case Exercises

### Exercise 1 — Foreign Primary Cloud

**Context:** Learner profiles from Vietnam are stored in country A’s cloud region, DR in country B. The vendor claims data “is encrypted.”

**Task:** Map flows, identify roles, regions, key permissions, data categories, items needing legal review, and 5 questions for the vendor to prove controls.

*Hint:* Check plaintext, backups, admins, subprocessors, and retention—not just encryption at rest.

### Exercise 2 — SDK Sending Events Directly from Browser

**Context:** Learning pages run an analytics SDK shipping learner UUIDs, lesson URLs, and device IDs to a foreign endpoint.

**Task:** Distinguish client/backend flows, linkability, purpose, and receiving region; design network tests and data-reduction options.

*Hint:* Backend API guards do not automatically block direct SDK egress.

### Exercise 3 — Remote Support on Domestic DB

**Context:** Database sits in Vietnam, yet vendor support abroad can view live data via control screens.

**Task:** Analyze transfer classification, access scope, JIT, screen recording, law/roles, and revocation testing.

*Hint:* Data residency differs from remote access rights.

### Exercise 4 — Dropout Prediction with AI

**Context:** An AI provider requests learning history, emails, quiz results, and private notes for training.

**Task:** Write a risk statement, propose 3 zero/low-transfer alternatives, and assess vendor independent purposes, key custody, and subject rights.

*Hint:* TLS does not hide content from a vendor needing plaintext.

### Exercise 5 — Selecting a Transfer Mechanism

**Context:** A company under GDPR scope transfers data to an importer in a third country lacking a relevant adequacy mechanism for that activity.

**Task:** List questions to pick a legal transfer tool, assess SCCs/TIA if suitable, and identify supplementary measures.

*Hint:* Never assume a derogation applies regularly; verify cases with Legal.

### Exercise 6 — Vietnamese Dossier in 2026

**Context:** A Vietnamese enterprise plans to use a foreign cloud platform to process learner data collected in Vietnam.

**Task:** Cross-check Law 91/2025/QH15 Article 20 and Decree 356/2025/NĐ-CP; identify applicability/exemption conditions, dossier types, owners, and needed technical inputs.

*Hint:* Separate statutory dossier rules from internal risk assessments; never assume exemptions solely from service names.

### Exercise 7 — Incident at Country B Subprocessor

**Context:** Country A importer notifies that Country B subprocessor suffered metadata exposure; unclear whether learner emails were affected.

**Task:** Design incident triage, questions to vendor, containment, impact, and decision re-review.

*Hint:* Separate facts, claims, unknowns; do not automatically report “all data exposed.”

### Exercise 8 — Proving Aggregation Truly Reduces Risk

**Context:** BI exports course/week completion counts; some courses have only 1 learner.

**Task:** Analyze small-group re-identification, queries, recipients, export frequency, and risk-reduction steps.

*Hint:* Aggregates are not automatically anonymous when auxiliary data exists.

### Exercise 9 — Vendor Changes Remote Support Country

**Context:** DB region stays unchanged; vendor adds a support team in a new country.

**Task:** Identify triggers, register update locations, legal/TIA/risk reviews, contracts, and JIT tests.

*Hint:* Checking storage regions alone is insufficient.

### Exercise 10 — Stale Transfer Policy Cache

**Context:** A transfer is suspended, yet the reporting worker still caches `APPROVE_SCOPED` and keeps sending via retries.

**Task:** Design versioning/invalidation, send-time gates, queue holds, outbound tests, and post-incident recovery.

*Hint:* Approvals need time bounds and scopes; retries do not inherit stale permissions.

### Exercise 11 — Misleading Key Custody

**Context:** Vendor claims “customer-managed keys,” yet their staff can trigger decryption jobs via a service role.

**Task:** Analyze trust boundaries, key usage permissions, logs, KMS grants, threat models, and conditions for encryption efficacy.

*Hint:* Marketing feature names do not prove the importer cannot read plaintext.

### Exercise 12 — Erasure Request Across Three Countries

**Context:** User requests deletion; data resides in primary DB, Country A analytics warehouse, Country B AI artifacts, and Country C backups.

**Task:** Design state machine, vendor rights workflows, retention exceptions, deletion evidence, and restore reconciliation.

*Hint:* `VENDOR_ACKNOWLEDGED` differs from `ACTION_VERIFIED`.

### Exercise 13 — Evaluating Two Architectural Options

**Context:** A: full history to a global AI vendor. B: source-side feature extraction sending only non-identifying stats when sufficient for purpose.

**Task:** Compare inherent/privacy harms, control costs, legal applicability, rights, and residual risks; draft an evidence-backed decision memo.

*Hint:* Do not score countries by prejudice; risks follow activities and importers.

## 31. Transfer Risk Assessment Checklist

### Scope and Mapping

- [ ] Specific processing purpose, Data Owner, and Processing Owner defined.
- [ ] **Exporter, importer, subprocessors, and onward recipients** identified by activity.
- [ ] Storage, processing, remote support, backup, AI log, and analytics countries/regions recorded.
- [ ] Backend, mobile/web SDKs, queues, ETL, BI, logs, and cloud replication reconciled.
- [ ] Data categories, fields, granularity, records, tenants, frequency, and retention documented.
- [ ] Ciphertext/plaintext/metadata, key custody, and linkability distinguished.
- [ ] **Zero-transfer or data-reduction** options evaluated.

### Legal and Rights

- [ ] Applicable laws determined by date, roles, territories, and data sources.
- [ ] For Vietnam where relevant, **Law 91/2025/QH15, Decree 356/2025/NĐ-CP, and new amendments/guidance** checked.
- [ ] Article 20 scope, dossier duties, exemptions, and applicable procedures verified per case.
- [ ] For GDPR where applicable, Chapter V, transfer mechanisms, and TIAs/supplementary measures checked as needed.
- [ ] Do not substitute SCCs for Vietnamese dossiers or vice versa.
- [ ] Sender/recipient purposes, independent use, contracts, and notices reviewed.
- [ ] Consent/preferences verified **for exact subject and purpose** where required.
- [ ] Rights of access, rectification, deletion, restriction, objection, and redress analyzed under applicable law.
- [ ] Data localization, sectoral, special/children’s data, and other requirements checked where relevant.
- [ ] Internal risk scores not used to waive legal obligations.

### Risks and Safeguards

- [ ] Every risk statement has an event, cause, subject group, and concrete harm.
- [ ] Destination laws/practices assessed with dated sources and explicit limitations.
- [ ] Public authority access demands reviewed in context of exact importer/flow.
- [ ] Rights enforceability and redress remedies evaluated.
- [ ] Inherent risk, mitigations, and residual risk recorded—or `UNKNOWN` when evidence lacks.
- [ ] **Effectiveness** of encryption, key separation, and access policies tested.
- [ ] Field/recipient allowlists, object/tenant checks, and egress controls exist.
- [ ] Onward transfers have matching contracts, locations, change workflows, and retention.
- [ ] Pseudonymized/aggregated data assessed for re-identifiability.
- [ ] Separate PIA/DPIA/TIA/impact dossiers created per real requirements, never conflating concepts.
- [ ] Risk acceptance not used to legitimize restricted purposes/flows.

### Deployment, Monitoring, and Lifecycle

- [ ] Approvals specify purpose, recipient, locations, fields, owner, reviewer, validity, and version.
- [ ] `DRAFT`, `PENDING`, `REVIEW_REQUIRED` never treated as runtime permits.
- [ ] Client-asserted destinations/purposes never trusted for granting access.
- [ ] DTO/projections and network contract tests restrict exact fields.
- [ ] Workers/queues/retries enforce send-time policy checks and suspend logic.
- [ ] Evidence exists for live endpoints/regions, not just vendor settings.
- [ ] Vendor support uses least privilege, JIT, and reviewed remote permissions.
- [ ] Rights workflows link importers, subprocessors, backups, and AI artifacts.
- [ ] Incident response can stop exact flows, revoke keys, and notify per law when needed.
- [ ] Restores do not resurrect stale consent/permission/transfer states.
- [ ] Review triggers exist when laws, purposes, data, recipients, countries, key custody, or retention change.
- [ ] Evidence and audits have separate access/retention rules without logging full PII.
- [ ] When effective safeguards within legal scope are unavailable, plans exist to **not transfer/suspend/redesign**.

## 32. Sample Conclusion of an Assessment Report

A report can conclude with a summary table:

| Item | Content to Fill |
| --- | --- |
| Activity | Purpose, exporter, importer, dataset, subject groups |
| Scope | Fields, recipients, locations, remote access, onward |
| Legal outcome | Applicable law, required dossiers/transfer tools, reviewer, timestamp |
| Alternatives | Local processing, aggregates, reduced fields, and comparison results |
| Main harms | Subject-centric risk statements |
| Destination assessment | Laws/practices, evidence, limitations, and reviewer |
| Safeguards | Crypto, key custody, minimization, contracts, rights, retention |
| Validation | Test IDs, dates, outcomes, open defects |
| Residual risk | By scenario, including unknowns, not just total score |
| Decision | `APPROVE_SCOPED`, `REVIEW_REQUIRED`, `REDESIGN`, `SUSPEND` |
| Conditions | Owner, internal deadlines, expiry, and re-review triggers |
| Operational controls | Policy version, egress, monitoring, DSAR, incidents |
| Sign-off | Competent authority and expert review references |

### 32.1. Example of Properly Scoped Conclusion Phrasing

> “Proposed weekly report use case sends an aggregated dataset via importer X; has not proven the importer cannot re-identify groups below the set threshold, and backup region verification remains incomplete. Legal is reviewing dossier applicability and conditions under relevant rules. **Conclusion: REVIEW_REQUIRED, do not enable new data transfer.** Data Owner checks aggregation; Vendor Owner completes regional map; Engineering runs network/field tests; Privacy/Legal re-evaluates once evidence is complete.”

This phrasing is far better than “Risk low – approved by IT” because it separates **facts, gaps, legal conditions, and accountable persons**.

## 33. Study Sources and Interpretation Scope

Official sources to verify **general legal frameworks**, not compliance certificates for a specific system:

1. **National Assembly of Vietnam**, [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), especially Articles 20–22 when assessing cross-border activities and dossiers.
2. **Government of Vietnam**, [Decree No. 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), on corresponding implementing procedures and contents.
3. **European Commission**, [Rules on international data transfers](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/rules-international-data-transfers_en).
4. **European Commission**, [Standard Contractual Clauses (SCC)](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/standard-contractual-clauses-scc_sw).
5. **EDPB**, [Recommendations 01/2020 – Supplementary Measures](https://www.edpb.europa.eu/public-consultations/recommendations-012020-on-measures-that-supplement-transfer-tools-to-ensure_en).
6. **EU legal text**, [Commission Implementing Decision (EU) 2021/914 on SCCs](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A32021D0914).

**Reference date: 30/11/2026.** In real deployments, check latest versions, amendments, authority guidance, sectoral laws, valid decisions, and obligations by organizational role. Never rely on translations or summaries when binding legal conclusions are required.

## 34. Summary

1. **Transfer risk assessment examines a specific activity**, not merely a country name or cloud provider.
2. **Real data paths extend beyond server location:** SDKs, APIs, logs, remote support, replication, AI, and subprocessors can add access points or recipients.
3. **Legal gates and risk gates are independent yet connected:** statutory dossiers/mechanisms do not prove data minimization, crypto, retention, and rights; low risk scores do not waive statutory procedures.
4. **Vietnam’s 2026 framework** and **GDPR Chapter V where applicable** have distinct requirements; never equate Vietnamese transfer impact dossiers with EU TIAs/SCCs.
5. **Risks must be framed from individuals’ perspectives:** disclosure, surveillance, purpose misuse, lack of redress, re-identification, inability to delete, and decision impacts.
6. **Supplementary safeguards must work in real circumstances:** TLS, encryption at rest, SCCs, and certifications individually fail when importers require plaintext or lack redress mechanisms.
7. **Reducing data before transfer** is often the strongest control: aggregate, minimize fields, process at source, or avoid transfer while still meeting goals.
8. **Transfers need versioning, owners, expiry, and verification:** recipient/destination/field/purpose gates, SDK/network tests, rights, retention, incidents, and event-driven re-reviews.
9. **When mandatory conditions lack or effective safeguards are missing within required scope, stop or redesign**, never overriding with `APPROVED` or risk acceptance.

> **Closing Question:** “**Whose personal data** travels through **which countries, providers, and access permissions**, for **what purpose**, risking **what harm to individuals**, governed by **what effective legal mechanisms and controls**, and what test evidence proves we can **halt, rectify, delete, or remediate** when conditions change?”
