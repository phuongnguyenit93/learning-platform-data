# What Is Cross-Border Data Transfer?

> **Chapter:** Cross-Border Data Transfers  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: defining purpose before processing, data minimization, transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Product, Data Engineering, Cloud/Platform, Security, Privacy/Legal, Vendor Management, Compliance, SRE, and personnel responsible for data processing activities.  
> **Lesson Outcome:** Identify a data flow with cross-border characteristics, describe roles and paths, distinguish technical risks from legal requirements of each jurisdiction, prepare control records, and know when to stop for assessment.

> **Important Limitation:** This is training material, not legal advice or approval for a specific data transfer transaction. Legal definitions, exceptions, transfer mechanisms, procedures, and timelines vary by country and may change. Examples are hypothetical; Privacy/Legal must verify the regulations in force and the entire recipient chain before deployment.

## 1. Problem Statement: Data Does Not Only Reside Where the Server Is Located

An online learning platform in Vietnam uses a cloud located in Singapore to store learner progress. Support staff of the provider in another country have remote access; error logs are sent to an observability service in yet another region; the Data team tries sending part of the learning history to an AI API for analysis.

Users see a Vietnamese-language application, log in with domestic accounts, and pay in VND. The product team may assume that “the data still belongs to the Vietnamese enterprise,” but in reality there are many questions:

- In which countries are personal data records or copies being stored, processed, and read?
- Who decides the purpose, who processes under instructions, and who is the onward recipient?
- Are any flows considered **cross-border transfer of personal data** under the relevant laws?
- What legal conditions and assessment/dossier obligations must be fulfilled before or during the activity?
- How does data flow through vendors, subprocessors, APIs, backups, telemetry, or AI?
- If a learner requests rectification, deletion, restriction of processing, or if an incident occurs, how is data located abroad handled?

**Cross-border data transfer** is a general term for data being transferred, disclosed, made accessible, or brought into processing activities across national/jurisdictional boundaries. However, the **exact legal scope** cannot be inferred from this everyday definition: each legal regime sets different criteria, cases, and procedures.

### Core Mindset

An architecture diagram showing a database in Vietnam and the label “TLS” on the connection path **does not prove that all activities remain domestic**, nor is it sufficient to conclude that the transfer flow is valid. You must trace **the data, identities, storage locations, access locations, recipients, purposes, and downstream copies**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish storage, transmission, remote access, processing on a foreign platform, and onward transfer.
2. Recognize indicators of cross-border transfer in cloud, SaaS, API, webhook, support personnel, backup, and AI architectures.
3. Assign exporter/importer and controller/processor/subprocessor roles by processing activity, not by company name.
4. Understand the difference between assessing the lawfulness of a **processing activity** and assessing a **cross-border transfer mechanism**.
5. Describe typical legal approaches of the GDPR and Vietnam without conflating the two systems.
6. Build a transfer inventory, flow map, risk assessment, data reduction options, and technical controls.
7. Design checklists/experiments to verify locations, permissions, vendors, data subject rights, retention, and incidents.

## 2. Distinguishing Key Terms

| Term | Operational Explanation | Guiding Question |
| --- | --- | --- |
| **Personal data** | Information relating to an identified or identifiable person under applicable law | Who can this field be linked to, directly or indirectly? |
| **Data export** | Sending or making data available from the current system/role to another recipient | Exported via which API, file, SDK, stream, or account? |
| **Cross-border transfer** | General concept of data activities crossing borders; legal criteria vary | Which law applies, and what are the source/destination? |
| **Cross-border access** | A person/system abroad can access the data | Who accesses it, from where, and is it downloaded/logged? |
| **Remote processing** | Processing work is performed from another location | Where is processing performed and within which legal entity? |
| **Data localization** | Specific requirements on storage/processing location under specific laws | Are there localization rules for this data/service type? |
| **Data residency** | Choice/characteristic of where data is stored | Primary storage only, or also logs, backups, and support? |
| **Data sovereignty** | Relationship between data and legal jurisdiction/control | Which laws and access demands are relevant? |
| **Exporter / importer** | Exporting party and receiving party under specific terminology/mechanisms | Who provides to whom, and in what role? |
| **Onward transfer** | Recipient further transfers data to another party | Where is the subprocessor or next destination located? |
| **Transfer mechanism** | Legal mechanism/condition permitting the transfer under applicable law | Is there adequacy, safeguards, or corresponding dossier/conditions? |
| **Transfer impact/risk assessment** | Assessment of impacts or risks caused by the transfer within the applicable rules/mechanisms | Are there records, decisions, measures, and reviews? |

### 2.1. “Transfer” Does Not Necessarily Mean Sending a File

A CSV file uploaded to a foreign server is an intuitive example. But the actual processing flow may be **an API call**, a cloud system processing requests in another region, remote support permissions, log synchronization, BI access, feature store synchronization, or automated backups.

### 2.2. “Having Internet” Does Not Automatically Mean a Legal Transfer

Traffic traversing a foreign network node, an individual traveling with a device containing data, or a user independently sending information to another service may be classified differently under relevant rules. It is necessary to **identify the data subjects, recipients, legal relationships, and actual activities**, rather than imposing one conclusion on everything.

### 2.3. “Encrypted Data” Does Not Mean It Is No Longer Personal Data

If the recipient holds the decryption key or the exporter retains the ability to link it, the data may still fall within the scope of personal data. Encryption is a risk-reduction measure; it does not automatically render a transfer exempt from law or exempt from all procedures.

## 3. Practical Scenarios Requiring Review

| Scenario | How Can Data Cross Boundaries? | What Must Be Checked |
| --- | --- | --- |
| Foreign SaaS CRM | Syncing customer profiles via API | Recipient, role, processing country, purpose |
| Cloud in another region | DB, object storage, compute services | Region, replica, backup, support, logging |
| Remote technical support | Vendor staff abroad open screen/console | Identity, legal entity, data viewed/exported |
| CDN and telemetry | IP, request path, identifiers, and logs processed across the network | Configuration, log region, retention, and recipients |
| Email/SMS provider | Contacts, templates, or metadata sent to vendor | Minimum fields, subprocessors, sending mechanism |
| App analytics SDK | Device, events, IDs sent to foreign server | When collected automatically, purpose, conditions |
| AI API | Prompts, documents, embeddings, logs, outputs | Whether input has PII, training/retention, vendor |
| Disaster recovery | Snapshots/backups copied to another region | Restore, keys, retention, transfer obligations |
| Global HR platform | Employee records stored on SaaS | Legal classification, specific cases, and procedure exemptions if any |
| Cross-border group company | Team in another country receives data from local entity | Legal entities, roles, contracts, onward sharing |
| Outsourced call center | External party listens to/reads customer tickets | Access location, records/call recordings, permissions |
| Model experimentation | Datasets/features sent to notebook/model registry | Research purpose, data reduction, deletion path |

**Do not draw conclusions solely based on a vendor having a `.com` domain, a foreign name, or an invoice from a global company.** You must know the exact activity, where the data goes, where it is accessed, and the actual legal entities.

## 4. Three Layers That Must Be Assessed Separately

### Layer A — Personal Data Processing Activity

What is the purpose, what data, which data subject groups, is there an appropriate condition/legal basis, what does transparency look like, and are there rights to restrict/withdraw consent or other requests? If the processing activity does not meet the conditions, choosing a domestic or foreign server does not fix the root issue.

### Layer B — Cross-Border Transfer/Disclosure Activity

Does applicable law consider this flow a transfer? What conditions, mechanisms, impact assessments, dossiers, notifications, or procedures apply? Do specific exemptions apply? Is the recipient allowed to share onward?

### Layer C — Security and Operational Controls

Are identity/authorization, encryption/key management, processing regions, network egress, logs, subprocessors, DSAR, backups, incidents, and offboarding configured and verified?

| Has A? | Has B? | Has C? | Assessment |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Basis to proceed with review and deployment within the approved scope |
| Yes | Missing | Yes | Do not substitute security for a transfer mechanism |
| Missing | Yes | Yes | Do not substitute a transfer mechanism for processing conditions |
| Yes | Yes | Missing | Insufficient controls for actual risks |
| Unclear | Unclear | Unclear | Do not export real data to “test” and assess later |

In a real system, the three layers also depend on sectoral laws, sensitive data, contractual obligations, data subject rights, and requests from competent authorities.

## 5. Legal Roles and Data Flows

An organization can simultaneously be a data controller for its own service and a processor acting on instructions in another service. **Roles are tied to specific processing activities, not just the organization’s name.**

### Common Relationships

| Relationship | Example | Questions to Answer |
| --- | --- | --- |
| Controller → Processor | Enterprise puts customer data into SaaS to send notifications | Instructions, DPA, security, rights and deletion support |
| Processor → Subprocessor | SaaS uses another cloud to store/monitor | Conditions for using subprocessors and onward transfers |
| Controller → Independent controller | Two organizations use data for independent purposes | What does each decide, under what legal basis and responsibility? |
| Joint controllers | Two parties jointly determine parts of purposes/means | Allocation of responsibilities under applicable law |
| Internal within same legal entity across locations | Company employees access from another country | Transfer rules of each regime and security obligations still need review |
| Legal entities within the same corporate group | Subsidiary in another country processes data | Different legal entity; do not assume “internal exempt from procedures” |

### Exporter/Importer Do Not Automatically Replace Controller/Processor

The terms exporter and importer are used in transfer mechanisms. There are cases where the exporter is a processor and the importer is a subprocessor or controller. Each activity needs a **map of legal entities, contractual relationships, decision-making authority, processing locations, and onward recipients**.

### Onward Sharing Also Matters

A flow Vietnam → Country A → subprocessor in Country B may carry additional obligations, even if the first recipient has a complete contract. Do not just record the first API endpoint and ignore the onward transfer chain.

## 6. Diagram Illustrating a Cross-Border Transfer Chain

~~~mermaid
flowchart LR
    U["Learners in Vietnam"] --> A["Learning Platform<br/>Controller"]
    A --> VDB[("Primary Data Store<br/>VN")]
    A --> C["Cloud / SaaS<br/>Foreign Region A"]
    C --> SP["Subprocessor<br/>Foreign Country B"]
    C --> L["Logs / Analytics<br/>Region C"]
    C --> SUP["Remote support<br/>Country D"]
    C --> BK[("Backup / DR<br/>Region E")]
    A --> AR["Transfer register<br/>+ policy"]
    AR -.-> C
    AR -.-> SP
    AR -.-> L
    AR -.-> SUP
    AR -.-> BK
~~~

**Note:** Arrows indicate processing paths that need investigation; do not automatically conclude all of them are “cross-border transfers” under a single legal regime. The actual country, role, or access capability may not yet be known; mark them as UNKNOWN and require provider verification instead of filling them in based on marketing region names.

### The Diagram Must Include Hidden Data

Even when the primary database is in Vietnam, **crash logs, support access, CDN requests, object thumbnails, AI prompts, metrics, backups, emails, and file exports** may contain personal data or indirect identifiers. A data map should include both automated and manual flows.

## 7. What Data Should Be Included in the Transfer Inventory?

A transfer inventory does not just list “full name, email.” It needs to classify personal data and re-identification context.

| Data Category | Examples | Risk Points |
| --- | --- | --- |
| Direct identifiers | Name, phone, email, ID documents | Direct contact, fraud, identity exposure |
| Indirect identifiers | Stable ID, cookie, IP, device ID | Can be combined across sources to identify |
| Operational/business | Orders, learning progress, interactions, location | Inferring behavior or relationships |
| Free-form content | Tickets, chat, audio, images, uploaded files | Arbitrary data of multiple data subjects |
| Sensitive data | Health, biometrics, or legally special data categories | High protection/condition requirements depending on law |
| Children and represented persons | Student records, guardians | Rights/representation obligations require assessment |
| Derived data | Profiling scores, embeddings, feature store | Can still be linked to individuals |
| Operational telemetry | Logs, error traces, auth metadata | Easily copied across many places |
| Transformed data | Hashed/pseudonymized identifiers | Not automatically anonymous |
| Backups/snapshots | Full or partial dataset copies | Long retention; restore resurrects data |

### Understanding Who Is Affected

An order has a buyer and a recipient; a ticket has a customer, a support agent, and mentioned persons; learning data may include learners, teachers, and guardians. Do not limit the transfer inventory solely to users who have accounts.

## 8. Transfer, Storage, Access, and Data in Transit: Distinguishing Correctly

### 8.1. Storage Abroad

An organization proactively placing user records into a database or object storage located outside Vietnam is an easily recognized scenario. You need to know the primary location, replicas, backups, search indexes, and logs.

### 8.2. Access from Abroad

Vendor staff may open a support portal and read records without downloading a file. From a risk perspective, **data has been accessed by an actor in another location**, so identity, roles, permissions, logging, and the appropriate legal scope must be controlled. In some legal systems, not every remote access constitutes a transfer under that specific mechanism’s definition.

### 8.3. Transfer to a Foreign Legal Entity

A company belonging to the same corporate group in another country may be a legally independent recipient. Do not use the “intra-group” label to bypass controller/processor relationships, contracts, and transfer requirements.

### 8.4. International Platform Processing Despite a Domestic Interface

An application running in Vietnam that sends events/queries to a foreign AI or SaaS service may fall under the transfer definition of certain laws. Do not assume that merely not storing data long-term abroad means no transfer occurs.

### 8.5. Transit or Network Routing

Packets may traverse multiple network hops. Every technical hop should not be treated as the same transfer transaction under every legal system. Cross-check **who actually receives/is granted access, what processing occurs, and which rules apply**, while still assessing transmission channel security.

### 8.6. Data Transferred by the Data Subject Directly

When a user sends their own data directly to a foreign service, roles and obligations may differ from transfers initiated by an enterprise. Do not assume exemption from all obligations when the enterprise subsequently collects/receives/processes that data.

### 8.7. Domestic Storage Does Not Guarantee All Access Is Domestic

Region selection may only cover primary storage; the provider may perform remote support, store logs in another region, or trigger DR elsewhere. Contractual and control-plane boundaries must be verified, not just checking “region = VN” in a dashboard.

## 9. Which Law Applies to a Transfer Activity?

**Wrong question:** “The data goes to Singapore, so we only need to look at Singapore law.”

**Better question:** “Whose data is it, who exports, who receives, which legal regimes do the organizations and processing activities fall under, what are the transfer rules of each regime, and how do they interact?”

| Factor | Must Verify |
| --- | --- |
| Data subjects and nexus | Do not use nationality alone as the sole criterion |
| Exporter | Legal entity, place of establishment, processing activity |
| Importer | Legal entity, role, processing location, independent activities |
| Source/destination | Where data is located, accessed from, and location after transfer |
| Applicable law | Territorial/activity rules, sectoral laws, contractual obligations |
| Purpose | What it is used for, within what scope |
| Transfer mechanism | Dossiers, measures, decisions, or conditions under each regime |
| Onward transfer | Under what mechanism the recipient may transfer onward |
| Rights and incidents | Enforceability, notification, remediation, and deletion |

### Do Not Equate GDPR Concepts with Vietnamese Law

The GDPR uses a structured transfer test under the EDPB criteria in Chapter V. Vietnamese law defines scenarios in its own statutes. **You cannot use an EDPB three-criteria checklist as a substitute definition for Article 20 of Vietnam’s Personal Data Protection Law, or vice versa.**

### There Is No Universal “Global Permit”

A vendor contract, security certification, SCC, or adequacy decision in one regime does not automatically satisfy all data transfer rules of other countries. An activity must be assessed under each applicable regime, avoiding conclusions that a single document has global validity.

## 10. GDPR: When Is a Flow Considered a Transfer Under Chapter V?

In the guidance of the **European Data Protection Board (EDPB), Guidelines 05/2021, final version dated 24/02/2023**, there are three cumulative criteria to identify a transfer under GDPR Chapter V:

1. A controller or processor **is subject to the GDPR for the given processing**.
2. That party (**exporter**) discloses by transmission or otherwise makes personal data available to **another controller, joint controller, or processor** (**importer**).
3. The importer is in a **third country** or is an **international organisation**, irrespective of whether the importer is also subject to the GDPR in respect of the given processing.

This is an **assessment approach within the GDPR scope**, not a universal definition for all laws. See [EDPB Guidelines 05/2021, final version](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en).

### 10.1. Example Meeting All Three Conditions

An enterprise subject to the GDPR transmits customer data to a processor **that is another legal entity** in a third country to provide a service. Chapter V must be assessed, in addition to general processing principles and conditions.

### 10.2. Example Requiring Different Analysis

An employee of the **same legal entity** travels abroad on business and remotely accesses data controlled by the enterprise. Under EDPB guidance, the absence of an importer that is **another** controller/processor may mean this scenario does not meet the Chapter V transfer test. However, **security risks and obligations, access permissions, device controls, and other laws still remain**.

Conversely, a support contractor belonging to **another legal entity** in a third country granted access to data may constitute a transfer scenario under the GDPR mechanism, even without downloading a file.

### 10.3. Do Not Assess Solely by Where the User Resides

The GDPR has territorial scope rules in Article 3. A controller/processor not established in the EU does not automatically escape the GDPR for certain activities; and **an importer being subject to the GDPR** does not automatically remove the requirement to examine Chapter V when the transfer criteria are met.

### 10.4. Where Data Travels Is Necessary but Not Sufficient

A hostname outside the EU, an international network route, or a remote-working employee does not alone determine the entire test. You need to know **the exporter, importer, roles, disclosure of data, and applicable countries/territories**.

## 11. GDPR: Transfer Pathways Regulated in Chapter V

GDPR Chapter V (Articles 44–50) requires transfers to third countries/international organisations to meet corresponding conditions, including onward transfers. Categories to distinguish:

| Mechanism | General Meaning | Do Not Infer |
| --- | --- | --- |
| **Adequacy decision — Article 45** | Decision by the European Commission on an adequate level of protection for a country/territory/sector/organisation within scope | That any recipient, any field, or any purpose is automatically valid |
| **Appropriate safeguards — Article 46** | Measures ensuring enforceable rights and effective legal remedies under prescribed conditions | That merely signing paperwork suffices if protection is impossible in practice |
| **Binding Corporate Rules — Article 47** | Internal group binding rules approved under applicable conditions | That any “corporate policy” is a valid BCR |
| **Certain derogations — Article 49** | Exceptions for specific situations under strict conditions | That it is a default mechanism for regular, large-scale transfers |

### 11.1. Adequacy Is Not a Speculative List

Check the **official decision, validity status, and actual scope** (specific country, territory, sector, or framework). Do not assume a country “having good privacy law” means it has adequacy under the GDPR.

### 11.2. What Are SCCs?

**Standard Contractual Clauses (SCCs)** are a form of standard contractual clauses used as an appropriate safeguard in prescribed cases. SCCs do not eliminate the need to assess **the enforceability of protection at the destination**, public authority access issues, and supplementary measures where needed.

### 11.3. What Are BCRs?

**Binding Corporate Rules** are a framework subject to conditions/approval for transfers within a corporate group under the GDPR. Do not unilaterally rename an HR policy or corporate security rules as BCRs.

### 11.4. Derogations Are Not a Shortcut

Article 49 provides specific cases (such as certain situations with explicit consent after being informed of risks, or specific contractual necessity under applicable conditions). Do not habitually pick an item in Article 49 to replace assessing primary pathways. Privacy/Legal must examine necessity, scope, repetitiveness, and strict conditions of each case.

### 11.5. Chapter V Does Not Replace All Other GDPR Obligations

Even with an appropriate transfer mechanism, the controller/processor must still address **purpose, minimization, transparency, rights, Art 28 processing arrangements, security, DPIA if required, and accountability**. The GDPR may apply to data collected or processed outside the EU within the scope of Article 3; do not look solely at server geography.

Source: [GDPR on EUR-Lex, Chapter V](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).

## 12. Transfer Impact Assessment (TIA) in GDPR Practice

When relying on certain transfer mechanisms such as SCCs, an organization may need to assess the circumstances of the transfer and **the ability to protect data in practice**, including the laws and practices of the destination and supplementary measures if necessary. This practice is commonly called a **Transfer Impact Assessment (TIA)**.

### 12.1. Important Inputs

| Category | Examples to Investigate |
| --- | --- |
| Data flow | Each source–destination, purpose, frequency, onward transfers |
| Recipient | Legal entity, role, location of receipt/access, subprocessors |
| Data | Categories, sensitivity, linkability, scale |
| Transfer mechanism | Adequacy, safeguards, or specific cases that apply |
| Destination laws and practices | Requirements that may affect data protection/access |
| Contractual assurances | Instructions, rights, audit, notifications, challenge requests |
| Supplementary measures | Encryption, key management, minimization, pseudonymization, segregation |
| Residual risk | What remains unverified or cannot be remediated? |
| Decision | Proceed, redesign, restrict, or do not execute |

### 12.2. A Single Question “Is the Data Encrypted?” Is Not Enough

If the vendor must process data in plaintext and holds the decryption keys, storing ciphertext at rest does not prevent all cases of content access. A TIA/risk assessment must examine **who can actually read the data, whether data can be compelled to be disclosed, and whether measures remain effective in the specific activity**.

### 12.3. Role of Supplementary Measures

These may include retaining keys with the exporter in an appropriate design, pseudonymization with separated mapping tables, restricting support access, minimization, logging/audit, contractual commitments, and organizational safeguards. **No measure is guaranteed valid by default in every scenario**, especially when the importer requires plaintext to perform the service.

### 12.4. Do Not Confuse TIA with Every DPIA

A **Data Protection Impact Assessment (DPIA)** evaluates the risks of a processing operation under GDPR conditions, whereas a **TIA** focuses on the circumstances of the transfer/transfer mechanism. They may relate and share evidence, but **do not replace each other**.

Further reading: [EDPB Recommendations 01/2020 on supplementary measures](https://www.edpb.europa.eu/our-work-tools/our-documents/recommendations/recommendations-012020-measures-supplement-transfer_en).

## 13. Vietnam: Personal Data Protection Law and Transfer Scope

At the time of this lesson (30/11/2026), **Personal Data Protection Law No. 91/2025/QH15** is effective from **01/01/2026**. **Article 20** describes cases of cross-border personal data transfer, including:

1. Personal data stored in Vietnam being moved to a storage system outside the territory of Vietnam.
2. Agencies, organizations, or individuals in Vietnam transferring personal data to organizations or individuals abroad.
3. Agencies, organizations, or individuals in Vietnam or abroad using **platforms outside the territory of Vietnam** to process personal data **collected in Vietnam**.

These are the scenario groups stated in the law; application to a specific architecture must cross-check **the verbatim text of the law, implementing decrees, and actual facts**. For instance, remote access, web data loading, cloud regions, and platform deployment must be assessed against the statutory scope rather than inferring unilaterally from the EDPB.

Official source: [Official Gazette — Law 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578/57730.htm).

### 13.1. Impact Assessment Dossier Requirements

Article 20 prescribes preparing a **cross-border personal data transfer impact assessment dossier** and submitting it according to statutory procedures/timelines, **except in cases stipulated in Clause 6**. The statutory text states a **60-day timeline from the first date of transfer** for dossier submission within the scope of obligations in Clause 2.

This timeline should not be interpreted as “enterprises are always free to transfer for 60 days without doing anything.” You must verify all **processing conditions, protection requirements, related obligations, and detailed regulations**; internal processes should require **review before operating a flow** even when a filing timeline runs from the first transfer.

### 13.2. Cases Exempt from Cross-Border Transfer Impact Assessment Provisions

Clause 6 of Article 20 lists several cases, including:

- Cross-border transfer of personal data by competent state authorities.
- Agencies and organizations storing personal data of **their own employees** on cloud computing services.
- Data subjects **transferring their own** personal data cross-border.
- Other cases as prescribed by the Government.

**Crucial point:** This is an exception regarding **provisions on cross-border transfer impact assessments** within the scope stated in the law, **not a license exempting all protection principles, data subject rights, processing conditions, or security measures**. An HR SaaS having multiple activities and data of job applicants, relatives, contractors, or other parties cannot all be lumped into the “employee data” exemption.

### 13.3. Dossier Updates and Activity Changes

Article 22 stipulates updating processing and cross-border transfer impact assessment dossiers according to prescribed cases and timings. Vendor/transfer register systems must track **new purposes, organizational changes, providers, processing locations, subprocessors, or relevant business lines**, and escalate to Legal/Privacy to verify whether formal dossier updates are required.

### 13.4. Implementing Decree

**Decree 356/2025/NĐ-CP** details certain articles and measures to implement the Personal Data Protection Law, effective **01/01/2026**. In actual processing, detailed regulations on conditions, components, sequences, and relevant cases must be checked, not just relying on an Article 20 summary. Source: [Government Legal Portal — Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

### 13.5. Requirements That May Coexist

Depending on industry and activity, obligations from personal data protection law may coexist with regulations on data, cybersecurity, retention, finance, telecommunications, healthcare, or contracts. Do not equate **cross-border transfer impact assessment** with **data localization requirements** — they are separate legal questions to check when applicable.

## 14. Comparison Table to Avoid Misapplication

| Question | GDPR Chapter V | Vietnam under Law 91/2025/QH15 |
| --- | --- | --- |
| How flows are identified | EDPB guides three cumulative criteria with a different exporter/importer and importer in a third country/international organisation | Article 20 describes cases of storage, transfer to parties abroad, and using external platforms to process data collected in Vietnam |
| Legal mechanism | Examine adequacy, appropriate safeguards, BCRs, and specific derogations | Examine obligations/exemptions for transfer impact assessment dossiers, conditions, and procedures under the law/decree |
| Contracts | SCCs and other instruments depending on the mechanism | Processor contracts/governance must fit; do not treat SCCs as replacing Vietnamese statutory dossiers |
| Impact assessment | TIA by tool/circumstances and DPIA when Article 35 applies | Cross-border transfer impact assessment dossier under Article 20, updated under Article 22 and implementing regulations |
| Access from another country | Must assess whether there is a different importer, yet risks still must be managed | Must assess against Vietnamese statutory cases and actual activities |
| Onward transfer | Chapter V covers onward transfers within scope | Must review onward recipients and legal/contractual obligations |
| Exceptions | Article 49 has specific conditions, not a default pathway | Clause 6 Article 20 has certain cases exempt from transfer impact assessment |
| Security | Appropriate requirements; does not replace processing/transfer conditions | Appropriate protection requirements; does not replace conditions and dossiers |

**Do not use this comparison table to draw legal conclusions on your own.** It is a framework for asking **the right questions** before reading specific regulations, not an automatic conversion table between two systems.

## 15. Common Errors in Understanding “Data Transfer”

| Statement | Why Is It Insufficiently Accurate? |
| --- | --- |
| “Data still belongs to a Vietnamese company so it is not a transfer” | Owning legal entity does not determine storage location, processing location, or recipients |
| “Cloud region is in Vietnam so there is no foreign processing” | There are still support, logs, backups, subprocessors, DR, AI APIs |
| “Only remote view, no download, so nothing to review” | Remote data access carries risks and may engage definitions under specific laws |
| “GDPR always treats an employee of the same company abroad as an importer” | EDPB has a criterion that the recipient is another controller/processor; do not apply mechanically |
| “Using international SaaS is definitely always a violation” | Must examine activity, conditions, law, and transfer mechanism; do not conclude by vendor name |
| “Once encrypted or hashed, it is no longer personal data” | May still be decrypted, linked, or re-identified |
| “SCCs signed so all laws are satisfied” | SCCs are not a universal mechanism across all countries |
| “Have a DPA so no impact dossier is needed” | Contracts and assessment procedures are different obligations |
| “Using consent removes need for a transfer mechanism” | Processing conditions and transfer conditions are two separate layers |
| “Dossier exemption means exempt from all protections” | Exemptions have narrow scope and do not cancel other obligations |
| “Data goes elsewhere only when copying the database” | APIs, SDKs, remote support, and logs can also create flows |
| “Major vendor has certifications so transfer is always lawful” | Certifications do not determine roles, scope, transfer mechanisms, or onward transfers |

## 16. When One Activity Falls Under Multiple Legal Regimes

A Vietnamese enterprise provides services to EU customers, processes data from Vietnam through a cloud abroad, and has another vendor in the EU. It may need to examine:

1. **Which activities fall under GDPR** per Article 3 scope?
2. If under GDPR, **is there a Chapter V transfer** and which instrument is appropriate?
3. Which data **is collected in Vietnam** or stored/transferred from Vietnam under Law 91/2025/QH15?
4. What are the obligations and exemptions regarding Vietnam’s cross-border transfer impact assessment dossier?
5. Are there additional sectoral laws or contractual obligations?
6. Are there changes to recipients, regions, logs, backups, and subprocessors?

**Build a matrix by activity and law**, not a single line stating “GDPR compliant = global compliant.”

### Example Analysis Matrix — Not Yet a Conclusion

| Transfer ID | Source | Destination | Activity | GDPR Review | Vietnam Review |
| --- | --- | --- | --- | --- | --- |
| T-01 | VN app | Foreign cloud region | Store VN learner progress | Check Article 3 and Chapter V scope | Check Article 20 and decree |
| T-02 | VN support | Foreign vendor | Ticket support | Check exporter/importer if GDPR applies | Check transfer to foreign organization/individual |
| T-03 | EU service | Processor in third country | Share analytics | Check Chapter V and transfer tool | Applies only if facts fall under VN law scope |
| T-04 | VN Cloud | Same admin traveling abroad | Remote admin | Check different-importer criterion and risks | Check actual scenario under VN law |

Every **review** cell must have an owner, legal source, decision, and evidence; do not conclude based on intuition.

## 17. Data Flow Mapping: Finding the Real Cross-Border Transfer Paths

### 17.1. Do Not Start with the Contract

Before asking what template contracts a vendor has, **map the actual data flows**. A contract may describe “stored in Singapore,” while support logs or failover occur in another region. An accurate inventory identifies the parties needing review and verifiability.

### 17.2. Steps to Map Data

1. List systems collecting data and data subject groups.
2. List services/workloads creating, reading, updating, or deleting data.
3. Mark every API, webhook, SDK, file export, ETL, message queue, BI, and AI.
4. Identify which **legal entity** is the recipient, not just the product name.
5. Locate primary storage, replicas, backups, caches, logs, support consoles, and DR regions.
6. For each location, determine **where it is stored, from where it can be accessed, who can view it, and how long data persists**.
7. Trace subprocessors and onward transfers.
8. Attach purpose, conditions, data categories, retention, rights, owner, and legal assessment.
9. Flag information still UNKNOWN and who must verify it.
10. Re-verify using actual configurations and behavior, not just vendor sales diagrams.

### 17.3. Source–Destination Matrix

| From | To | Mechanism | Data | Different Country? | Recipient | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| VN App | Cloud DB region A | API/database replication | Progress, account | Need config verification | Cloud provider | Operations |
| Cloud DB A | Backup region B | Backup job | Snapshot | Possibly | Cloud provider | Recovery |
| VN App | Email SaaS C | HTTPS API | Contacts and templates | Possibly | Email processor | Notifications |
| SaaS C | Subprocessor D | Internal vendor processing | Delivery logs | Possibly | Subprocessor | Service delivery |
| Monitoring | Telemetry E | SDK/event exporter | IP, traces, IDs | Possibly | Observability vendor | Error detection |
| Data warehouse | AI API F | Prompt/inference | Text and ID | Possibly | AI vendor | Analysis |

Any “Possibly” or UNKNOWN cells must be **verification tasks with an owner**, not a sign of “no risk.”

### 17.4. Employee-Initiated Scenarios

Remote desktop, downloading CSVs, attaching logs to vendor tickets, sharing screenshots, or copying files to an international team’s drive can also move data outside the initial boundary. The inventory must cover manual paths and privileged access permissions, not just automated systems.

## 18. Transfer Inventory: Decision Records by Activity

An organization should not record a single line “Cloud A: approved globally.” The same vendor may receive different data types/purposes, process in different regions, or introduce new subprocessors.

### Minimum Fields

| Category | Fields and Purpose |
| --- | --- |
| Identification | transfer_id, activity_id, owner, system |
| Activity | Purpose ID, what processing occurs, why needed |
| Legal entities | Exporter/importer and roles under applicable law |
| Data | Subject groups, data categories, sensitivity, volume |
| Path | Source/destination, mechanism, region, remote access |
| Onward recipients | Subprocessors, onward transfer, support location |
| Applicable law | GDPR, VN, sectoral laws, or other reviewed regimes |
| Mechanism/conditions | Decision refs, contracts, procedures/dossiers if required |
| Risk | Impact, threat scenarios, controls, and residual risk |
| Rights and lifecycle | DSAR, consent/objection where applicable, retention/deletion |
| Evidence | Data-flow diagram, tests, settings, DPA, log metadata |
| Status | PENDING/APPROVED_FOR_SCOPE/BLOCKED/REVIEW_REQUIRED |
| Changes | last_review, next_review, triggers, and tracker |

### One Transfer May Consist of Multiple Hops

An activity sending data to a SaaS may have three hops: controller → SaaS, SaaS → cloud storage, SaaS → support/telemetry. Assessment must identify **where disclosure actually occurs, who has access, and which legal cases apply**, rather than assuming every hop is treated identically.

### Avoid Storing Raw PII in the Inventory

Do not enter emails, phone numbers, ID documents, or real data into the inventory table. Use **dataset references, categories, purposes, and case IDs**; documents containing sensitive information must have access control and separate retention.

## 19. Assessing Risks to Affected Individuals

A good transfer assessment looks at **impact on people**, not just server counts and encryption.

| Risk | Example | Mitigation or Handling |
| --- | --- | --- |
| Out-of-scope access | Vendor staff have permissions to view all tenants | JIT, tenant-scoped access, audit |
| Unclear onward sharing | Vendor uses a new subprocessor | Contract, change notification, and review |
| Secondary purpose | AI uses prompts for training | Restrict feature/contract or do not send |
| Inability to exercise rights | User requests deletion but vendor lacks support | Capability assessment, process, contract |
| Re-identification | Pseudonymized dataset combined with auxiliary sources | Check linkability, minimization, separate mapping |
| Excessive retention | Backups/logs retained indefinitely | Location-specific policy, evidence, and deletion plan |
| Data tampering/modification | Remote system alters information incorrectly | IAM, integrity, approval, rollback |
| Access per destination country demands | Legal demands may affect protection | Assess in TIA/applicable law and safeguards |
| Difficult incident detection | Telemetry or vendor provides no logs | Monitoring, notification, audit rights |
| Vendor lock-in | Cannot export/delete upon termination | Exit plan, test migration, data portability |
| Children’s/sensitive data | Student or health records | Specialized assessment, data reduction, strict controls |
| AI systems | Inputs/embeddings/outputs contain personal info | Training policy, logging, and lifecycle |

### Assess Both Likelihood and Impact

A single sensitive record leaked can cause severe consequences even at low volume. Conversely, analytics data with millions of events may enable profiling even without names. Risk tiering must consider **subject groups, sensitivity, linkability, access rights, locations, scale, duration, and revocability**.

### Unclear Data Must Not Be Marked Low Risk

When it is unknown which subprocessors a provider uses or where remote support is located, the proper status is **UNKNOWN/PENDING_REVIEW**, not assigning a “low” score simply due to lack of violation evidence.

## 20. Privacy by Design: Reducing or Avoiding Transfers When Possible

Before choosing a transfer mechanism, ask: **does this dataset need to be transferred?** Several solutions reduce data while still meeting the purpose:

### 20.1. Process Near the Data Source

Perform computation in an approved system/region and share only necessary results. For example, course completion counts can be aggregated at the source instead of sending every learner event to an external platform.

### 20.2. Share Aggregated Results

Replace person-level history with group metrics that check small-group and inference risks. Do not automatically treat aggregation as anonymous if a group has only one individual or auxiliary identifying info exists.

### 20.3. Synthetic Data for Testing

Use mock data, synthetic scenarios, and test accounts during SaaS integration, QA, and model trials. Do not send production dumps abroad merely for testing or demos.

### 20.4. Field-Level Minimization

Send only fields strictly required for the operation. A notification provider does not automatically need full purchase/learning history; an analytics API does not need ID document photos if the goal is merely statistics.

### 20.5. Controlled Pseudonymization

Direct IDs may be replaced with tokens, keeping the mapping table within a narrow scope. However, pseudonymized data can still be personal data. Assess linkability, keys, usage, and the vendor’s ability to combine with other sources.

### 20.6. Restrict Plaintext and Permissions

Encryption, key separation, access control, JIT remote support, tenant isolation, and export restrictions reduce risk. Check **whether the vendor actually needs to read plaintext** and whether measures remain meaningful when data is processed.

### 20.7. Retain and Delete on Schedule

Limit persistence at source, transit queues, destinations, analytics, logs, and backups; avoid periodic copying without need. Offboarding must also cover data at subprocessors.

### 20.8. Change Provider or Processing Model

If required protection/conditions cannot be demonstrated for a high-risk flow, consider **choosing another region, another processor, processing at source, or discontinuing the feature**. Privacy by Design may require changing the design, not just adding a clause.

## 21. Cloud Region, Data Residency, and Control Plane

### 21.1. What Does “Region” in the Console Mean?

A provider may let you select a region for the primary database or object storage, while **identity services, billing, telemetry, crash reporting, CDN, key management, snapshots, remote support, and disaster recovery** have different configurations/locations.

### 21.2. Cloud Review Template

| Component | Question |
| --- | --- |
| Primary storage | Actual location of primary data? |
| Replica | Is cross-region replication enabled by default? |
| Backup/DR | Snapshot and restore locations? |
| Compute | Where do processing workloads and memory dumps reside? |
| Control plane | Where are metadata and account info processed? |
| Identity/support | Who can access remotely, under which role? |
| Monitoring | In which region are logs/traces/metrics collected? |
| Network/CDN | Are IP/request data/cookies processed by another party? |
| AI/add-on | Are prompts/features/embeddings sent to another service? |
| Subprocessor | Which partners does the cloud provider use, and how do changes occur? |

### 21.3. No Single Switch Solves Everything

Disabling replication limits one flow but does not necessarily stop support or telemetry. Turning off logging reduces excess PII but impairs investigation; good design is **minimal, access-controlled logging in approved regions/retention**, not disabling all evidence.

### 21.4. Remote Admin from Another Country

Examine service consoles, account roles, decrypt permissions, key management, screen sharing, session recording, and export capabilities. Separate **view access**, **operations**, **copying**, and **onward sharing** to properly assess risks and legal implications.

## 22. SaaS, Vendors, and Subprocessors

### 22.1. A Contract Must Reflect Actual Operations

A DPA/data processing agreement or equivalent legal mechanism must reflect **purposes, data types, roles, instructions, security, rights, incidents, retention, audits, and termination** under applicable law. Do not assume a GDPR DPA replaces all Vietnamese obligations.

### 22.2. Due Diligence for Transfers

| Topic | Priority Questions |
| --- | --- |
| Legal entity | Primary recipient and actual legal entities receiving data? |
| Service | Which features may use data for independent purposes? |
| Processing location | Data residency, logs, backups, support, and DR regions? |
| Subprocessor | Who receives onward, where, doing what, how are changes notified? |
| Law | Transfer conditions/mechanisms, sectoral rules, and responsibilities? |
| Security | IAM, encryption, key custody, monitoring, audit evidence? |
| Subject rights | Access, rectification, restriction, deletion/return within scope? |
| Retention | How are copies, training datasets, logs, and backups kept? |
| Incident | Points of contact, timeline data, response channels, and cooperation? |
| Exit | How are data transfer/return, deletion verification, and access revocation handled? |

### 22.3. Vendor Changing Subprocessors

A new subprocessor in a third country may create an **onward transfer** or alter risks/conditions. Processes must receive notifications, check scope, assess roles/legality, processing locations, controls, rights, update contracts and data maps, and then decide under proper authority.

### 22.4. Contracts Do Not Enforce Themselves

A clause “data is processed only in approved regions” must have corresponding **configuration, egress monitoring, support-access logs, vendor attestations, or audit evidence**. Do not just file the PDF contract and mark PASS.

### 22.5. Vendor Using AI Training

If a SaaS changes terms to allow using inputs for model training or “product improvement,” this may constitute a separate activity/purpose requiring review. Do not label logs or model training as “ancillary technical processing” to bypass purpose and recipient controls.

## 23. Subject Rights, Consent, and Post-Transfer Processing

### 23.1. Transfer Conditions Do Not Replace Subject Choices

A valid transfer mechanism does not automatically authorize using data for every purpose. If an activity relies on consent, verify consent matches the specific purpose/scope; for activities on other bases, verify corresponding conditions. Do not apply marketing consent to every platform function.

### 23.2. Rights to Access, Rectification, Restriction, and Deletion

When users exercise valid rights, the system must know which recipients hold the data and how to handle it according to roles, exceptions, and applicable laws. You cannot only fix the domestic database while a foreign vendor retains copies/features.

### 23.3. Distinguish Receipt vs. Execution States

| Status | Meaning | Cannot Infer |
| --- | --- | --- |
| SENT | Organization sent the instruction | Recipient has processed it |
| ACKNOWLEDGED | Vendor received the instruction | Data has been deleted/rectified |
| EXECUTED | Vendor reported job completion | All copies have been verified |
| PARTIAL | Some locations incomplete or subject to exceptions | Rights fulfilled completely |
| VERIFIED | Reconciled against criteria/scope | No unknown copies exist anywhere in the world |

### 23.4. Data Deletion After Transfer

Deleting at the source does not automatically delete at the importer, subprocessors, search indexes, caches, feature stores, logs, backups, or manual exports. Coordinated processes and **evidence within feasible scope** are needed; lawful retention of each record type must be verified by Privacy/Legal.

### 23.5. Subjects Without Accounts Still Have Rights to Consider

For example, delivery recipients, individuals mentioned in tickets, or guardians may have their data transferred even if they do not log into the system. Data inventories and rights workflows must include them, not just user ID lists.

## 24. Retention, Restore, and Offboarding of Cross-Border Data

### 24.1. Commonly Missed Locations

- Cloud snapshots and disaster recovery in other regions.
- Caches, search indexes, CDN logs, and web analytics.
- Technical support systems and ticket file exports.
- Queues and dead-letter queues holding payloads.
- AI prompts/outputs/embeddings/model checkpoints linkable to individuals.
- Subprocessors and error monitoring services.
- Notebooks, dashboards, and BI extracts of teams across countries.

### 24.2. Retention Depends on Purpose and Obligations

Do not assign one blanket retention limit to every copy to simplify a spreadsheet. Each data category/storage needs **a purpose, defined duration or criteria, accountable owner, access permissions, deletion method, and valid exceptions**.

### 24.3. Preventing Deleted Data from Being Resurrected

Restoring old backups can bring back lawfully deleted/restricted data. Restore guards, current state/rule replay, job replay limits, and testing before restoring into operational flows are required.

### 24.4. Upon Contract Termination

1. Stop new export flows, APIs/webhooks, and synchronization.
2. Verify what data still needs to be validly returned/migrated.
3. Request handling of copies per contract and law.
4. Revoke workload identities, tokens, keys, and support permissions.
5. Check subprocessors, logs, backups, and pending rights requests.
6. Document evidence and residual risks; do not close upon a single ACK email.

### 24.5. Migration Can Duplicate Data

When changing cloud regions or vendors, data may coexist at source, target, and staging. Coexistence windows, rollback, TTL, and deletion of old copies must be designed beforehand; do not use migration as an excuse to copy full profiles anywhere.

## 25. Incidents During Cross-Border Data Transfers

An incident may be unauthorized cloud access, sending data to the wrong region, leaked keys/credentials, a vendor sharing with an unapproved subprocessor, sensitive data entering AI logs, or backups not being deleted. **A hacker is not required for a privacy incident to occur.**

### Response Process

1. **Triage:** Detection, timestamp, activity type, systems, and evidence source.
2. **Containment:** Restrict exports/APIs/webhooks, support permissions, credentials, or subprocessors per an authorized plan.
3. **Preserve minimal evidence:** Transfer ID, events, region configs, actors, access logs, policy versions.
4. **Assess data:** Subject groups, data categories, likelihood of access/disclosure, substantiated estimated volume.
5. **Trace downstream:** Vendors, regions, backups, logs, AI/models, subprocessors, and file exports.
6. **Escalate to Privacy/Legal:** Review incident handling obligations, individual rights, and reporting/notification under applicable regimes.
7. **Contact recipients through authorized channels:** Request containment, verification, deletion/return, cooperation, and evidence updates.
8. **Root-cause remediation:** Update IAM/egress, data map, contracts, policies, transfer decisions, and tests.
9. **Reconcile results:** Distinguish what was blocked, executed, verified, and cannot yet be known.
10. **Prevent recurrence:** Event-driven drift reviews, audits, and accountable owners.

### Do Not Make Unfounded Conclusions

| Claim | Must Verify |
| --- | --- |
| “Vendor did not receive data” | Were there successful requests, post-send timeouts, queues, and server-side logs? |
| “No one downloaded it” | Does auditing cover view paths, exports, backups, and support? |
| “Data abroad has been deleted” | What are the outcomes across datasets, subprocessors, copies, exceptions, and backups? |
| “Encrypted so no impact” | Who holds the keys, where is plaintext decrypted, were credentials exposed? |
| “Blocked all flows” | Have APIs, SDKs, jobs, DR, logs, and vendor subprocessors all stopped? |

### Reporting Obligations Are a Legal Decision

Do not automatically apply GDPR timelines to every incident in Vietnam, nor use an internal threshold to waive statutory duties. Record the time of discovery and escalate potentially reportable events to competent personnel **immediately within the workflow**, especially when multiple regimes apply concurrently.

## 26. Decision Workflow Before Opening or Modifying a Transfer

~~~mermaid
flowchart TD
    A["Product / service need"] --> B["Identify data, subjects,<br/>purpose, and legal entities"]
    B --> C["Map source, destination, access,<br/>copies, and subprocessors"]
    C --> D["Privacy/Legal:<br/>applicable law scope and transfer criteria"]
    D --> E{"Meets legal processing<br/>and transfer conditions?"}
    E -->|"Unclear / unmet"| X["Block real data flow;<br/>reduce data or add conditions"]
    X --> D
    E -->|"Review passed"| F["Security/Data: design<br/>technical controls"]
    F --> G["Dossiers, contracts,<br/>procedures, and approvals"]
    G --> H{"Deployment gate<br/>passed?"}
    H -->|"No"| X
    H -->|"Yes"| I["Deploy with monitoring<br/>within scope"]
    I --> J["DSAR / retention / audit<br/>incidents / change review"]
    J --> K{"Purpose, fields, region,<br/>vendor, or law changed?"}
    K -->|"Yes"| C
    K -->|"No"| J
~~~

### Distinguishing Four Decision Types

| Outcome | Meaning |
| --- | --- |
| **APPROVED_FOR_SCOPE** | Reviewed and meets conditions within the documented scope; not permanent approval for all data |
| **CONDITIONAL / PENDING** | Outstanding conditions, dossiers, evidence, or controls to resolve; do not execute unapproved parts of the flow |
| **REJECTED / BLOCKED** | No suitable condition/mechanism or unacceptable risk; redesign required |
| **REASSESSMENT_REQUIRED** | Activity changed significantly; reusing the old decision may be invalid |

### Do Not Self-Permit While Waiting for Dossiers

Legal regimes may specify different filing timings and procedures. **Internal policy operations** should require reviewing conditions before starting exports of real data; do not interpret a filing deadline as a mechanism waiving all requirements during that window.

## 27. Case Study A — Vietnamese EdTech Platform Using International Cloud

### Context

A company provides online courses to learners in Vietnam. The database holds emails, classes, progress, and support history. Primary infrastructure runs in a foreign cloud region, error-detection logs are sent to a second region, and the vendor team provides remote support.

### 27.1. Flows to Distinguish

| Flow | Data | Assessment Required |
| --- | --- | --- |
| App → foreign primary DB | Account, progress | Check conditions and cases under VN Article 20 if applicable |
| DB → backup in another region | Snapshots | Add destination and downstream transfer to inventory |
| App → observability vendor | Logs/IP/request ID | Check if logs have PII, retention, processing location |
| Vendor remote support → console | Viewable data | Staff/legal entity roles, permissions, location, evidence |
| Analytics API → another party | Events/features | Purpose, fields, recipient, separate legal basis |

### 27.2. Data Reduction Options

- Restrict fields and process in evaluated regions; avoid auto-syncing full profiles into telemetry.
- Redact request bodies and tokens from logs.
- Separate credentials, JIT remote support, and appropriate session auditing.
- Use aggregate/synthetic analytics only when meeting needs.
- Assess subprocessors, backup regions, restore, and retention durations.

### 27.3. Output Documentation Package

Data flow + vendor register + transfer assessment under applicable laws + risk review + contracts/measures + configuration evidence for regions/backups/support. Privacy/Legal assesses procedures/dossiers under Vietnam and other laws if relevant; Security verifies technical controls.

### 27.4. Acceptance Tests

No excess PII events enter logs in other regions; support permissions access only the proper tenant/case; backups stay in approved regions; when region/subprocessor changes, the activity is reviewed; subject rights have execution paths at the vendor.

**Lesson:** An application with a Vietnamese UI and a database “in one region” still requires understanding the **entire data lifecycle**, not just the primary storage path.

## 28. Case Study B — Remote Support Staff and Data-Receiving Legal Entities

### Context

An organization has customer data systems in the EU. An employee of the same legal entity travels to a third country and accesses the system remotely. In another situation, a support contractor belonging to a non-EU company accesses the system to resolve a ticket.

### Two Activities May Differ

| Factor | Employee of Same Legal Entity | Contractor of Another Legal Entity |
| --- | --- | --- |
| Accessor | Employee of exporter | Personnel of another entity |
| Role and relationship | Not automatically a different importer | May have a separate importer |
| GDPR Chapter V | Assess against the three EDPB criteria; may not meet transfer criteria | May meet criteria if other conditions also hold |
| Practical risks | Device, network, permissions, shoulder surfing, downloads | Contract, instructions, permissions, audit, and onward transfer |
| Other laws | Still must review | Still must review |

### What Must Not Be Inferred

Do not say “an employee abroad is always a GDPR transfer,” nor **say** “not GDPR Chapter V so no protection responsibilities exist.” The organization must still examine laws and risks relating to remote access, devices, file downloads, logs, and accessibility by other parties.

### Control Actions

1. Block copying/downloading outside purpose; separate view and export permissions.
2. Enforce identity/MFA, device posture, and JIT access where appropriate.
3. Log minimal audit metadata with behavior review.
4. For contractors, verify legal entity, role, contract, processing location, and subject rights.
5. Verify the scope of each law before concluding whether a transfer exists under the respective mechanism.

### Lesson

**Legal entity boundaries and activities** can be as important as geographic location. Security controls remain necessary even when a specific transfer mechanism is not triggered.

## 29. Case Study C — Employee Records on HR Cloud

### Context

A Vietnamese enterprise stores HR data of active employees on an HR SaaS located abroad. The same platform may hold records of unhired applicants, dependents, and contractors. The SaaS has an AI productivity-analysis feature and multiple subprocessors.

### 29.1. Legal Points to Distinguish

Clause 6 Article 20 of Law 91/2025/QH15 lists cases relating to **agencies and organizations storing personal data of their own employees on cloud computing services** among cases exempt from **cross-border personal data transfer impact assessment** provisions.

Do not automatically extend this example to:

- All applicant, contractor, dependent, or third-party data.
- All analytics, AI training, advertising, and onward transfer activities.
- All other obligations on rights, purpose, security, contracts, and transparency notices.

The exact scope of exemptions and implementing regulations must be assessed by Legal/Privacy.

### 29.2. Assessment Questions

| Question | Action |
| --- | --- |
| Which group does the data belong to? | Classify employees/applicants/others |
| Does SaaS only store, or also analyze for independent purposes? | Separate activities, conditions, and roles |
| Where does the vendor hold data? | Main data flow, backups, support, subprocessors |
| Are there sensitive data fields? | Separate assessment under law |
| Are employee rights supported? | Access/rectification/restriction/deletion within scope |
| Are there changes in how data is used? | Change review and corresponding dossier updates |

### 29.3. Conclusion

An **exemption from the impact assessment procedure** has narrow scope; it does not make an international HR platform risk-free. In particular, AI/analytics activities require separate purpose, accountability, and condition determinations.

## 30. Case Study D — AI SaaS and Customer Support Data

### Context

Support in Vietnam sends tickets via API to a foreign AI SaaS for summarization. Tickets contain names, emails, payment information, free-form messages, and data about persons without direct accounts. The vendor wants to use prompts to improve the model, while API logs and model checkpoints may be stored in different regions.

### 30.1. Data Map

~~~mermaid
flowchart LR
    A["Ticket system VN"] --> B["Minimization / Policy gate"]
    B --> C["Foreign AI API"]
    C --> D["Inference service"]
    C --> L[("Prompt/API logs")]
    D --> O["Summary output"]
    D -.-> M[("Model training<br/>if enabled")]
    L -.-> S["Logging subprocessor"]
    O --> A
~~~

### 30.2. Questions to Resolve First

1. Is it necessary to send raw tickets, images, ID documents, and full conversations?
2. Which data subjects does the data belong to; are there sensitive categories or children?
3. How does the inference purpose differ from training/model improvement?
4. What are the vendor and subprocessor roles regarding inputs, outputs, logs, and embeddings?
5. Are storage, processing, support, and backup regions disclosed/controlled?
6. Does the activity fall under the transfer definitions of applicable laws?
7. Which mechanisms, dossiers, contracts, and approvals must be reviewed?
8. Are rights of access/rectification/deletion or retention rules met within scope?

### 30.3. Risk Reduction Options

- Use synthetic tickets to test integration and measure baseline quality.
- Send only content needed for summarization; mask/strip excess info and partition sensitive content.
- Disable or restrict data training when no assessed basis/condition exists.
- Limit tokens, recipients, model endpoints, logs, and access; verify live configuration.
- Establish contracts, transfer conditions, and deletion processes for inputs/outputs/derivatives.
- Check whether the AI model memorizes or exposes source data within appropriate scope.

### 30.4. Learning Point

Even a short inference request can **be a processing and data transfer activity requiring assessment**, regardless of vendor claims that they “do not retain data long.” Do not use HTTPS or the AI product name as a legal basis.

## 31. RACI and Responsibilities in Data Transfers

RACI: **R = Responsible (executes); A = Accountable (final accountability for task); C = Consulted; I = Informed**. This table is a template to customize per organization and split decisions where multiple accountabilities exist.

| Task | Business/Data Owner | Privacy/Legal | Security | Platform/Data Engineering | Vendor Management | Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Define purpose, fields, and subjects | A/R | C | C | C | I | I |
| Identify applicable law and transfer mechanism/conditions | C | A/R | C | C | C | I |
| Assess legal dossiers/procedures and exemptions | C | A/R | C | I | R evidence support | I |
| Map data flows, regions, backups, and access | C | C | C | A/R | R gather vendor info | C |
| Threat modeling and security standards | C | C | A/R | R implementation | C | C |
| Verify roles, DPA, and subprocessors | C | A on legal content | C | C | R coordination | I |
| Implement IAM, egress, keys, logs | I | C | A on security standards | R | C | R operational part |
| Test live controls/flows | C | C | A on security tests | R | C | R support |
| Decide business scope of feature | A/R | C on conditions | C | C | I | I |
| Technical incident triage | I | C | A/R | R | R vendor contact | R |
| Decide legal reporting obligations | C | A/R | C evidence | C | C | I |
| Verify subject rights downstream | C | A on rights scope | C | R execution | R vendor coordination | R tracking |
| Terminate relationship and reclaim data | A on business need | A on separate legal reqs | C | R technical part | R coordination | R infra part |

**Avoid having two Accountable (A) owners for the same decision in a formal RACI:** For instance, separate “approve service termination” from “verify retention/deletion obligations” and “execute infrastructure controls.” RACI has no authority to override law or contracts.

## 32. Sample Transfer Inventory and Approval Record

The YAML sample below is **for illustration only**, not an official impact assessment dossier under Vietnamese law, an SCC form, or a DPIA. It contains no real personal information. PENDING status means **real personal data is not yet permitted** in the proposed activity.

~~~yaml
transfer_id: "TR-DEMO-EDTECH-001"
title: "Storing learning progress on foreign region cloud"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
activity:
  purpose_id: "P-LEARNING-SERVICE"
  business_owner: "Learning Product"
  data_owner: "Education Data Steward"
  description: "Store and retrieve learner progress"
  legal_processing_conditions_ref: "PENDING"
parties:
  exporter_ref: "VN-LEARNING-CONTROLLER"
  exporter_role: "to_be_verified_per_activity"
  importer_ref: "CLOUD-PROVIDER-DEMO"
  importer_role: "to_be_verified_per_activity"
  downstream_subprocessors: "PENDING_VENDOR_EVIDENCE"
data_scope:
  subject_groups:
    - "registered_learners"
  dataset_refs:
    - "DS-LEARNER-PROGRESS"
  fields:
    - "learner_reference"
    - "course_reference"
    - "completion_state"
  excluded_fields:
    - "government_id"
    - "support_ticket_text"
  sensitivity_review: "PENDING"
transfer_flow:
  source_country: "VN"
  destination_region: "PENDING_CONFIGURATION_REVIEW"
  primary_storage: "PENDING"
  backup_regions: []
  remote_support_locations: []
  onward_destinations: []
  interface_types:
    - "service_api"
    - "database_replication_if_enabled"
  data_map_ref: "flow-demo-education"
jurisdiction_review:
  vietnam:
    article20_screening: "PENDING"
    impact_assessment_applicability: "PENDING"
    procedure_and_filing_review: "PENDING"
    exemption_review: "NOT_ASSUMED"
  gdpr:
    article3_applicability: "PENDING"
    chapter_v_criteria: "PENDING"
    transfer_mechanism: "PENDING_IF_APPLICABLE"
  sectoral_or_other_laws: "PENDING"
controls:
  approved_region_enforcement: "PENDING_TEST"
  data_minimization: "PENDING_TEST"
  tenant_scoped_iam: "PENDING_TEST"
  encrypt_in_transit_and_at_rest: "PENDING_TEST"
  key_control_review: "PENDING"
  egress_recipient_allowlist: "PENDING_TEST"
  support_access_review: "PENDING"
  log_data_minimization: "PENDING_TEST"
  backup_and_restore_guard: "PENDING"
  privacy_rights_support: "PENDING"
  incident_and_vendor_contacts: "PENDING"
data_lifecycle:
  retention_rule_ref: "PENDING"
  deletion_and_restore_plan_ref: "PENDING"
  offboarding_plan_ref: "PENDING"
assessment:
  threat_model_ref: "PENDING"
  legal_review_ref: "PENDING"
  privacy_impact_review_ref: "PENDING"
  vendor_contract_ref: "PENDING"
  validation_evidence_refs: []
  residual_risks: []
approval:
  business_scope_approval: "PENDING"
  legal_privacy_review: "PENDING"
  security_review: "PENDING"
  authorized_risk_decision: "PENDING"
  deployment_status: "NOT_APPROVED_FOR_LIVE_PERSONAL_DATA"
change_triggers:
  - "new_purpose_or_subject_group"
  - "new_data_field"
  - "new_cloud_region_or_remote_support_location"
  - "new_vendor_or_subprocessor"
  - "new_ai_training_or_analytics_activity"
  - "change_in_applicable_law_or_contract"
  - "incident_or_rights_request_failure"
~~~

### How to Read the Template

1. Identify the transfer/activity so it is not confused with other activities using the same vendor.
2. Record the **actual proven country or region**, not the vendor’s headquarters address as a default storage location.
3. Vietnamese law and GDPR undergo **separate screening**, with a not-applicable field if substantiated by review.
4. Do not treat missing subprocessor info as “no subprocessors.”
5. This record is an **operational control register** and must link to formal procedures/annexes/dossiers executed by Legal if required by law.
6. Restrict register access, especially security config details, recipient lists, and contacts; do not enter raw PII.

## 33. Pseudocode: Data Transfer Control Gate

A **transfer gate** can prevent exporting data to an unapproved recipient or region. The technical gate does not decide the law itself; it enforces **an approved, versioned decision**.

~~~typescript
type TransferIntent = {
  purposeId: string;
  activityId: string;
  datasetId: string;
  tenantRef: string;
  subjectScopeRef: string;
  recipientRef: string;
  destinationRef: string;
  fields: string[];
  operation: "READ" | "EXPORT" | "SYNC";
};

type TransferDecision =
  | { kind: "ALLOW"; approvalVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function decideTransfer(
  workload: VerifiedWorkloadIdentity,
  intent: TransferIntent
): Promise<TransferDecision> {
  if (!await authorizeCallerAndTenant(workload, intent)) {
    return { kind: "BLOCK", reason: "ACTOR_SCOPE_INVALID" };
  }

  const scope = await loadActiveTransferApproval(
    intent.activityId, intent.purposeId
  );
  if (!scope) {
    return { kind: "REVIEW", reason: "NO_APPROVED_TRANSFER_SCOPE" };
  }

  if (!scope.allowsRecipientAndDestination(
    intent.recipientRef, intent.destinationRef
  )) {
    return { kind: "BLOCK", reason: "UNAPPROVED_DESTINATION" };
  }
  if (!scope.allowsDataAndOperation(
    intent.datasetId, intent.fields, intent.operation
  )) {
    return { kind: "BLOCK", reason: "DATA_OUTSIDE_APPROVED_SCOPE" };
  }

  const conditions = await verifyCurrentProcessingConditions(
    intent, scope
  );
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_SATISFIED" };
  }

  return { kind: "ALLOW", approvalVersion: scope.version };
}

async function exportApprovedData(
  workload: VerifiedWorkloadIdentity,
  intent: TransferIntent
) {
  let decision: TransferDecision;
  try {
    decision = await decideTransfer(workload, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "POLICY_UNAVAILABLE" };
  }

  auditDecisionMetadataOnly(workload, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_EXPORTED" };
  }

  // Production design must handle version changes/races near send time.
  // Only export data per approved projection and recipient.
  return executeScopedExportWithVersionCheck(
    workload, intent, decision.approvalVersion
  );
}
~~~

### Limitations That Must Not Be Overlooked

- Hypothetical functions like **loadActiveTransferApproval** must reference real legal/governance decisions and cannot be inferred automatically from country codes.
- A valid destination name is insufficient: verify identity, DNS/IP, endpoint, region, and actual egress matching the architecture.
- Purpose-based conditions can change between enqueue time and send time; recheck at the side-effect point.
- If the activity requires checking consent or processing restrictions, logic must be scoped/versioned; do not use a single boolean for all purposes.
- Real transactions, retries, idempotency, tokens, IAM, SSRF, legal filings, DPIAs, or TIAs are not described here. The code only illustrates an approval model.
- Do not base transfer conditions on a YAML file that developers can self-edit and self-approve; independent permission and audit workflows are required.

## 34. Cross-Border Transfer Flow Test Suite

| ID | Scenario | Expected Result |
| --- | --- | --- |
| XBT-01 | Synthetic dataset per contract to an approved region | Test flow works, appropriate audit recorded |
| XBT-02 | Export real data without prior review | Blocked/routed to review |
| XBT-03 | Workload alters destination via parameter | Does not transfer to unapproved destination |
| XBT-04 | Add email/ID field outside allowlist | Excess data blocked |
| XBT-05 | New SDK sends IP, URL, device ID | Detected/assessed before deployment |
| XBT-06 | Staging API token calls production vendor | Rejected or lacks permission |
| XBT-07 | Worker has wrong tenant/subject | Does not export wrong data |
| XBT-08 | Enable cross-region replica outside register | Drift detection and review |
| XBT-09 | Enable DR failover to unassessed region | Appropriate gate/alert/processing control |
| XBT-10 | Vendor adds new subprocessor | Change review before new flow under applicable conditions |
| XBT-11 | Remote support account enables full-tenant export | Least privilege control, alert |
| XBT-12 | Error log contains learner request body | Redaction and log verification |
| XBT-13 | AI API introduces new default training mode | Review and block unapproved purpose |
| XBT-14 | Hashed data remains linkable | Review does not mislabel as anonymous |
| XBT-15 | Cloud provider changes backup storage region | Evidence obtained and reassessment performed |
| XBT-16 | Transfer policy service times out | Does not fail-open for unverified flows |
| XBT-17 | Consent changes while event sits in queue | Rechecked before transfer if activity relies on consent |
| XBT-18 | DLQ replays a stale event | Does not create out-of-scope processing |
| XBT-19 | User requests deletion and vendor ACKs | Not automatically marked VERIFIED |
| XBT-20 | Vendor deletes primary store but subprocessor fails | PARTIAL status and escalation |
| XBT-21 | Restore old snapshot | Does not resurrect lawfully deleted/restricted data |
| XBT-22 | Vendor offboarded but keys remain active | Detected and revoked |
| XBT-23 | Contract specifies region A, logs show sent to region B | Investigate data residency drift |
| XBT-24 | One-time migration copies entire full production dump | Review necessity, minimization, TTL, and permissions |
| XBT-25 | Free-text field contains third-party data | Not exported outside approved scope |
| XBT-26 | Subprocessor refuses to disclose processing locations | Keep UNKNOWN; do not auto-PASS |
| XBT-27 | Missing evidence for remote support | Unverified status with assigned owner |
| XBT-28 | Vendor API returns timeout after receipt | Do not conclude failure; reconcile |
| XBT-29 | Legal policy or processing region changes | Triggers review and dossier update |
| XBT-30 | Security cert valid but scope excludes AI add-on | Review suitability; do not infer from cert |
| XBT-31 | Aggregation set has a single-person group | Check inference/re-identification risk |
| XBT-32 | User without an account exercises rights on sent data | Verification workflow and downstream coordination |
| XBT-33 | Traveling employee of same legal entity | Review GDPR criteria properly and still control remote access |
| XBT-34 | Wrong-region transfer incident occurred | Containment, evidence, legal review, and downstream handling |
| XBT-35 | Policy permits purpose A but job uses purpose B | Do not reuse permissions/mechanisms automatically |
| XBT-36 | Export via manual download instead of API | Same scope, region, owner, and audit principles |

### Verify at the Exact Data Points

To prove “no transfer to region B,” inspect **live configurations, network egress, data-plane logs, vendor consoles, or provided evidence**, rather than checking a single environment variable `REGION=A`. If verification is impossible, mark the unverified parts; do not infer compliance from the absence of logs.

### Testing Must Be Safe

Use synthetic data, mock canaries, and authorized environments. Do not attempt to send real personal data to an unapproved endpoint to see if it gets blocked. Do not actively access external systems or unauthorized regions during testing.

## 35. Change Tracking and Operational Metrics

### 35.1. Event-Driven Review

When **purpose, data categories, subjects, recipients, subprocessors, regions, support access, backups, cloud features, AI processing, contracts, or laws** change, conduct an impact analysis and update decisions/dossiers accordingly. Do not wait for the scheduled audit cycle if the data flow changed today.

### 35.2. Periodic Review

Organizations should set review cadences based on risk and policy; inspect vendor attestations, region configurations, egress, permissions, retention, DSARs, incidents, and open findings. Internal schedules must not be used to delay specific statutory procedure deadlines.

### 35.3. Useful Metrics

| Metric | Used to Track | Limitation |
| --- | --- | --- |
| % of transfers with owner and data flow | Inventory coverage | Diagrams may be outdated |
| % of transfers with clear law/role decisions | Avoid assumptions | Decisions require versioning and evidence |
| Number of unverified destinations/regions | Open blind spots | UNKNOWN does not equal LOW |
| Number of unreviewed new subprocessors | Onward transfer risk | Must examine activity scope |
| % of data exports following field allowlists | Excess data reduction | Must inspect actual payloads |
| Number of policy gate BLOCK/REVIEW events | Exception detection capability | Do not measure effectiveness by block count alone |
| % of downstream DSARs VERIFIED | Rights fulfillment capability | ACK is not VERIFIED |
| Number of backup/log region drifts | Unexpected storage detection | Must reconcile against actual architecture |
| Number of overdue residual risks | Unremediated items | Do not close formally just for KPI appearance |
| % of transfers with offboarding plans | Controlled termination capability | Having a plan alone is insufficient; must test |

### 35.4. Warning Signals

- Adding a new cloud region, account, or outbound endpoint.
- Vendor changing terms to use inputs for training.
- Foreign support team granted long-term admin permissions.
- A sensitive dataset beginning to be exported regularly via BI or API.
- An incident or deletion order stuck at a vendor/subprocessor.
- Contracts or certifications expiring/diverging from service scope.
- Backups restored from snapshots without checking current rights states.
- Test environment features starting to send real data to vendors.

Every alert needs an **owner, handling channel, evidence, risk-based SLA/escalation, and resolution**, not just an unread email.

## 36. Case Exercises

### Exercise A — Redraw the Entire Cloud Flow

A Vietnamese company stores customer data in a foreign cloud region, backs up automatically to another region, uses an international observability service, and has vendor staff providing remote support.

**Tasks:**

1. Draw a source–destination diagram with at least four processing points outside the origin system.
2. Identify data categories, subject groups, access permissions, and retention at each point.
3. State what must be assessed under Article 20 of Law 91/2025/QH15 and implementing regulations.
4. Distinguish legal decisions from IAM, encryption, key, and audit measures.
5. Propose three tests proving regions/recipients do not shift outside scope.

**Hint:** Choosing a primary region does not mean all logs and DR are in the same area. UNKNOWN status needs an owner for clarification.

### Exercise B — Same Legal Entity or Different Legal Entity?

An employee of the exporter’s own company accesses data remotely from a third country. In another scenario, the company hires a contractor in a third country to access the same data for support.

**Task:** Compare the three criteria of EDPB Guidelines 05/2021 for each case, explain why conclusions under GDPR Chapter V may differ; then propose remote access controls and name other laws requiring consideration.

**Hint:** The importer role is a key criterion in GDPR, but “not meeting Chapter V” does not mean no protection is required.

### Exercise C — HR SaaS and Exemption Scope

A Vietnamese company uses an international HR cloud holding employee records, unhired applicants, dependents, and contractors. The system has an AI performance-evaluation module.

**Tasks:**

1. Classify the different subject groups and activities.
2. Point out what scope Legal/Privacy must examine when reading Clause 6 Article 20.
3. Explain why the entire SaaS cannot automatically be considered exempt from obligations.
4. Propose data minimization and AI training control mechanisms.
5. List the required dossiers and operational evidence.

**Hint:** An exemption regarding transfer impact assessment procedures does not replace rights, security, purpose, or other obligations.

### Exercise D — Using SCCs Without Knowing Subprocessors

An enterprise with activities under GDPR wants to transfer data to a processor in a third country. The vendor provides SCCs but does not disclose all remote support locations, subprocessors, and backups.

**Task:** List the missing inputs for assessing the transfer mechanism and risks, verification options, supplementary measures to review, data that can be reduced, and criteria to BLOCK or proceed. Do not conclude SCCs alone suffice.

**Hint:** Clearly explain the importer’s ability to access plaintext and the limitations of encryption when the recipient holds keys.

### Exercise E — AI API Receiving Tickets with Sensitive Data

Support wants to send full tickets to a foreign AI API for summarization. Some tickets contain health info, family members, and attached photos.

**Task:** Design a minimal data-sharing contract, role assignment, prompt/log/model/checkpoint map, purpose decision, transfer conditions, data protection controls, and deletion rights. Compare synthetic testing, source-side summarization, and sending raw tickets.

**Hint:** AI inference does not automatically permit training. Derived data/embeddings may still relate to individuals.

### Exercise F — Cloud Migration to a New Region

An enterprise migrates its primary database to a new region. During a planned three-week window, copies in the old and new regions coexist; backups and logs reside in a third region.

**Tasks:**

1. Draw diagrams before, during, and after migration.
2. Identify where data copies multiply and who has access.
3. Verify legal decisions and transfer inventory updates required.
4. Set cutover milestones, replica termination, retention/cleanup, and restore guards.
5. Design tests confirming no leftover data remains in the old region after lawful completion.

**Hint:** “Successful migration” does not mean offboarding from the old region is complete.

### Exercise G — User Requests Deletion After Data Passed Through Three Countries

A controller sends learner data to processor A in another country; A uses subprocessor B and log processor C. The user submits a deletion request for data within an approved scope.

**Task:** Map source–destination, distinguish roles, verify rights, data permitted to be retained under obligations, how to send instructions, ACK/EXECUTED/VERIFIED states, and steps if B does not respond.

**Hint:** Do not send commands directly to a party lacking an appropriate relationship/authorization; use the chain of responsibility and escalation.

### Exercise H — Wrong-Region Transfer and Incomplete Logs

A new configuration caused request events containing stable user IDs to be sent to an unapproved region. Upon inspection, operations only has gateway logs for half of the traffic.

**Task:** Write an incident response covering containment, evidence, unknown scope, legal obligation assessment, vendor contact, copies, remediation, post-fix monitoring, and honest reporting of unverified facts.

**Hint:** Missing logs are not proof that no data was transferred. Do not conclude safety based on guesses or vendor certifications.

### Self-Assessment Rubric

Score each criterion: **0 = missing; 1 = idea present but lacks scope/evidence; 2 = has description, owner, and verification method**.

| Criterion | Achieves Level 2 When |
| --- | --- |
| Concepts and laws | Distinguishes general transfers from criteria of each regime |
| Data flows | Knows source–destination, access locations, backups, vendors, onward transfers |
| Purpose and data | Identifies subjects, purpose, minimal fields, and conditions |
| Assessment | Knows what needs Legal, dossiers/mechanisms, and residual risks |
| Controls | Has IAM, region/egress, keys, vendor controls, tests |
| Lifecycle and incidents | Has rights, retention, restore/offboarding, and incident plans |

Recommended self-study target: **10/12 points** and at least two negative tests observed at the data plane. This is not a legal compliance conclusion.

## 37. Pre-Transfer Checklist for Cross-Border Personal Data

### A. Purpose, Data, and Subjects

- [ ] Specific business need is documented; non-transfer or data reduction options have been evaluated.
- [ ] Data inventory covers subject groups, data categories, sensitivity, and derived data.
- [ ] No excess fields, free-text/attachments/stable IDs sent outside scope.
- [ ] Management plans exist for children’s data, represented persons, and non-account individuals where relevant.
- [ ] Original activities are separated from new purposes like marketing, profiling, or AI training.

### B. Legal Entities and Paths

- [ ] Exporter/importer and roles per activity are identified, not inferred from vendor name.
- [ ] Source, primary storage, replicas, backups, DR, telemetry, and remote support are mapped.
- [ ] Subprocessors, onward transfers, and processing countries/regions are inquired and backed by evidence.
- [ ] UNKNOWN items have owners and verification plans.
- [ ] Manual flows, BI exports, notebooks, APIs, SDKs, and vendor support are examined.

### C. Legal and Procedures

- [ ] Privacy/Legal identifies applicable legal regimes for the specific activity.
- [ ] GDPR Article 3/Chapter V reviewed per EDPB criteria if relevant.
- [ ] GDPR transfer mechanism selected based on specific conditions, not assuming SCCs or consent suffice.
- [ ] Vietnamese law, Article 20, Article 22, and implementing decrees reviewed when relevant.
- [ ] Exemptions, if any, assessed within narrow scope with rationale/evidence.
- [ ] Transfer impact assessment dossiers, filing procedures/timelines, and updates confirmed by authorized personnel.
- [ ] Core processing conditions, transparency, rights, and sectoral laws checked separately.
- [ ] Contracts/DPA, liabilities, subprocessors, and onward transfers match the activity.

### D. Security and Privacy by Design

- [ ] Only necessary fields/datasets transmitted, or aggregates/synthetic data used where suitable.
- [ ] Identity, tenant, subject, purpose, recipient, and operation are bound.
- [ ] TLS, encryption, key custody, and recipient decryption capability reviewed.
- [ ] Cloud region/replication/DR have configuration policies and drift controls.
- [ ] Remote support has least privilege, JIT, and risk-appropriate evidence.
- [ ] API/egress and vendor integrations do not send to unapproved recipients/regions.
- [ ] Logs, telemetry, and backups do not become out-of-scope transfer paths.
- [ ] Policy gates do not fail-open for activities with unverified conditions.

### E. Lifecycle and Accountability

- [ ] Retention and deletion/return rules exist for source, vendor, subprocessors, logs, backups.
- [ ] DSAR, restriction of processing, rectification/deletion, and choices propagate downstream when required.
- [ ] Do not equate HTTP 200, ACK, and VERIFIED.
- [ ] Restore/replay does not resurrect lawfully deleted/restricted data.
- [ ] Incident contacts, notification/escalation channels, and minimal audit data exist.
- [ ] Exit/migration plan and permission revocation conditions exist.
- [ ] Drift/negative tests exist, with owners for every FAIL/PARTIAL/UNKNOWN.
- [ ] Changes in purpose, data, region, vendor, AI, or law trigger re-review.

### Completion Criteria

An independent reviewer can trace the chain:

**Business need → Subject/data/purpose → Exporter/importer → Source/destination/remote access → Applicable law/mechanism/dossier → Controls and evidence → Onward recipients → Rights/retention → Incident/offboarding → Decision owner**.

If a critical part cannot yet be verified, do not mark “approved globally.” Mark **PENDING/REVIEW_REQUIRED**, define the unpermitted data scope, and propose remediation steps.

## 38. Self-Check Questions

1. What is cross-border data transfer in operational terms, and why is it insufficient for a legal conclusion?
2. How do data residency, data localization, and data sovereignty differ?
3. Through which paths can a database in Vietnam lead to foreign processing flows?
4. How does vendor remote access differ from copying a file abroad?
5. Is every Internet hop a “transfer” under every legal regime?
6. Is encrypted or hashed data always no longer personal data?
7. How can exporter/importer and controller/processor roles overlap or differ?
8. What is an onward transfer, and why must you ask about subprocessors?
9. What are the three cumulative criteria under EDPB Guidelines 05/2021?
10. Does an employee of the same legal entity in a third country always create a different importer under GDPR?
11. How do adequacy decisions, appropriate safeguards, BCRs, and derogations differ?
12. Why do SCCs not automatically resolve all transfer risks and other laws?
13. What questions do a TIA and a DPIA address, and do they replace each other?
14. Which three groups of transfer scenarios does Article 20 of Law 91/2025/QH15 list?
15. What type of obligation do the exceptions in Clause 6 Article 20 cover?
16. Why cannot the HR cloud exemption be used to exempt all AI/analytics activities?
17. Is a statutory dossier submission timeline measured from the first transfer a license to skip pre-review?
18. Why must a data flow map include primary, replicas, logs, backups, and support?
19. When a vendor does not disclose where subprocessors process data, can you conclude low risk?
20. Is encryption at rest enough if the importer must read plaintext to process?
21. When can transfers be reduced using synthetic data or aggregation?
22. What must be noted for a ticket containing data of multiple people before calling an AI API?
23. When a subject requests deletion, what happens to data at processors and in backups?
24. Why does an HTTP 202 not prove the importer deleted the data?
25. When restoring an old snapshot, which rights states may need to be reapplied?
26. What must trigger reassessment when a cloud provider changes regions?
27. Why should a contractual region promise not be considered sufficient without checking live config?
28. In which cases must a flow be halted when legal dossiers are unclear?
29. What evidence sources must be verified in an incident where data was sent to the wrong region?
30. How do Business Owner, Privacy/Legal, Security, and Data Engineering hold different responsibilities?

**Answer Hint:** The general definition of data crossing borders is a starting point; legal decisions require identifying the applicable laws, parties, roles, actions, and actual processing locations. GDPR and Vietnam have distinct scopes/conditions/dossiers. Do not use encryption, consent, SCCs, certifications, or region choice as a blanket conclusion for all laws. Flows must be tracked through backups, logs, subprocessors, and DSARs, with evidence and owners when conditions change.

## 39. References

### Official Texts and Guidance

1. **Vietnam — Personal Data Protection Law No. 91/2025/QH15**, effective 01/01/2026: read **Article 20** on cross-border personal data transfer, **Article 22** on dossier updates, and articles on processing activities/related rights. [Government Official Gazette — Law No. 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578/57730.htm).
2. **Vietnam — Decree 356/2025/NĐ-CP**, detailing certain articles and measures to implement the Personal Data Protection Law, effective 01/01/2026: [Government Legal Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).
3. **EU GDPR, Regulation (EU) 2016/679**, Article 3, Article 5 principles, controller/processor obligations, Chapter V (Articles 44–50), DPIA where applicable: [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
4. **EDPB Guidelines 05/2021 — Interplay between Article 3 and Chapter V**, final version 24/02/2023, especially the three criteria for identifying a transfer: [EDPB Guidelines 05/2021](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en).
5. **EDPB Recommendations 01/2020**, on measures that supplement transfer tools and assessing circumstances: [EDPB Recommendations 01/2020](https://www.edpb.europa.eu/our-work-tools/our-documents/recommendations/recommendations-012020-measures-supplement-transfer_en).

### Supporting Design and Control Frameworks

6. **NIST Privacy Framework**, guidance on managing privacy risks across processing and sharing activities: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
7. **NIST Cybersecurity Framework**, guidance on technology risk governance, protect, detect, and respond: [NIST CSF](https://www.nist.gov/cyberframework).
8. **OWASP Cheat Sheet Series**, practices for API controls, authentication, secrets, logging, data protection, and outbound HTTP: [OWASP](https://cheatsheetseries.owasp.org/).

**How to Use:** Laws and official guidance are the basis for determining scope/conditions at deployment time; NIST/OWASP frameworks support technical design. Before concluding a specific flow is permitted, check **current texts, sectoral rules, legal entity relationships, applicable cases, and real system evidence**. This article does not provide legal advice, a list of “approved transfer countries,” or procedural exemptions for any organization.

## 40. Remember and Apply

**Cross-border data transfer is not simply taking a file abroad.** It can occur via cloud, APIs, SaaS, backups, remote support, telemetry, AI, and subprocessors. To understand a flow, you must know **whose data it is, where the source is, who is provided/granted access, for what purpose it is processed, which laws govern it, and what happens after the data moves onward**.

Three things must never be equated: **meeting processing conditions**, **satisfying transfer mechanisms/obligations under each law**, and **having effective technical controls**. A flow is only truly well-governed when all three layers are linked, with accountable owners, evidence, change detection, and support for rights, retention, deletion, incidents, and vendor exit.

In a practical project, pick **a proposed international SaaS or cloud service**, map at least five sources/destinations (including a copy or subprocessor), create a transfer inventory, describe the data scope, **separate questions for Legal verification for GDPR and Vietnam**, propose three data-reduction options and five negative tests, and rehearse a region-change or DSAR scenario.

When others can read your documentation and answer **“whose data went where, under what conditions, who controls it, what copies remain, and where is the evidence?”**, you have turned *Privacy by Design* into an **accountable capability for identifying and governing cross-border personal data transfers**.
