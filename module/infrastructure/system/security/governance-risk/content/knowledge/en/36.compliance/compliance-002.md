# Identifying compliance obligations

Identifying compliance obligations is the process of recognizing, verifying, and translating legal, regulatory, contractual, licensing, committed standard, and internal policy requirements into specific requirements that an organization must fulfill or has committed to fulfill. In information security risk governance, this process helps an organization know which data, systems, services, and activities are governed; which requirements apply; who is responsible; what controls are needed; and what evidence must be retained to prove fulfillment.

Compliance obligations can come from many sources and have varying scopes. A legal requirement may apply because the organization operates in a certain sector or processes a certain type of data. A contractual clause may apply only to a service provided to one customer. A standard may be voluntary, yet become a commitment when incorporated into a contract, license, policy, or certification condition. Therefore, one cannot simply list document titles and conclude that the organization is compliant.

An effective process must move from organizational context to obligation sources, applicability criteria, verifiable requirements, owners, controls, evidence, and change-tracking mechanisms. When a requirement is unclear or open to multiple interpretations, the uncertainty should be recorded and routed to the right specialist for verification rather than assuming a convenient interpretation.

## What is a compliance obligation?

A compliance obligation is a requirement that an organization must meet or has voluntarily committed to meet within a defined scope. In information security, obligations may relate to data protection, access control, record retention, vendor management, incident response, service continuity, auditing, notification, and stakeholder rights.

Common sources of obligations:

- **Laws and statutory instruments:** acts, decrees, circulars, rules, and instruments in force applicable to the organization or specific activities.
- **Regulatory requirements:** licenses, operating conditions, decisions, reporting requirements, or directives that are mandatory within the applicable scope.
- **Contracts and agreements:** customer contracts, data processing agreements, non-disclosure agreements, service level agreements, security clauses, and partner requirements.
- **Licenses and terms of use:** licensing conditions, usage rights for software, services, or intellectual property.
- **Standards and codes of practice:** industry standards, technical standards, professional codes, or certification programs that the organization chooses or commits to adopt.
- **Internal policies and regulations:** information security policies, processes, configuration standards, retention rules, and governance requirements approved by the organization.
- **Public commitments:** privacy notices, security commitments, terms of service, or public disclosures that the organization is responsible for fulfilling.

Not all sources carry the same binding force. Laws and licensing conditions may create mandatory obligations; contracts create obligations between parties; internal policies bind per the organization's governance; voluntary standards can become obligations when referenced or committed to. Records must clearly document the basis and nature of each requirement.

## Distinguishing obligation sources, requirements, and controls

Three layers of information need to be separated:

- **Obligation source:** the document, clause, license, standard, or policy that creates the requirement.
- **Compliance requirement:** what the organization must do, must avoid, or must prove within a specific scope and timeframe.
- **Control:** the measure the organization deploys to meet the requirement or reduce the risk of not meeting it.

For example, a contractual clause requires a vendor to protect customer data and notify the customer when an incident occurs per an agreed mechanism. This is the obligation source and requirement. Controls may include access control, encryption, monitoring, an incident response process, points of contact, and a reporting mechanism. Evidence may include configurations, logs, exercise records, notifications, and handling minutes.

One control can support multiple obligations; one obligation may require multiple controls. Having a control should not be treated as automatic proof that the entire requirement is met. It is necessary to identify which part the control covers, which part is still missing, and how evidence demonstrates effectiveness.

## Defining context to know which obligations apply

Before searching for obligation sources, the organization needs to describe its operating context. Applicability typically depends on the following factors:

1. **Legal entity and location:** which entity signs contracts, where does it operate, and are any branches or affiliates involved?
2. **Sector and role:** is the organization a service provider, data controller, data processor, contractor, or infrastructure provider?
3. **Customers and data subjects:** does the organization serve individuals, enterprises, public agencies, or groups with specific requirements?
4. **Data types:** is personal data, sensitive data, financial data, HR records, trade secrets, or classified information processed?
5. **Processing activities:** collecting, storing, accessing, analyzing, sharing, transferring, backing up, or deleting data?
6. **Systems and services:** which applications, cloud platforms, APIs, data centers, devices, and outsourced services are in scope?
7. **Data flows and processing locations:** through which countries, legal entities, vendors, or environments does data travel?
8. **Timing:** from when is the requirement effective, and are there transition periods, expiration dates, or upcoming changes?

An organization may be subject to multiple layers of obligations simultaneously. For instance, the same customer dataset may be subject to privacy laws, corporate customer contract clauses, commitments in a privacy notice, and internal retention policies. Scope must be determined by actual activities and roles, not merely by industry name or product name.

## Information sources for identifying obligations

Identification must use authoritative and up-to-date sources. Sources may include:

- legal databases and official gazettes;
- websites, notices, and guidance from competent regulators;
- licenses, decisions, registration dossiers, and official correspondence;
- signed contracts, addenda, data processing agreements, and service commitments;
- customer security requirements, vendor assessments, and procurement terms;
- standards, industry codes, and publications from standards bodies;
- internal policies, processes, technical standards, and internal decisions;
- legal counsel, specialist opinions, and prior compliance assessment results;
- changes in products, business models, architecture, vendors, and data flows.

Do not rely solely on secondary articles, newsletters, or summaries when determining binding requirements. Those sources can help detect changes, but the original text, version, effective date, and applicable scope must be verified. If official sources are unclear or conflicting, log the issue for the legal department or competent specialists to verify.

## Process for identifying compliance obligations

A process can be implemented through the following steps:

1. **Define context:** profile legal entities, sectors, roles, data, services, locations, and stakeholders.
2. **Collect sources:** gather relevant instruments, licenses, contracts, standards, commitments, and policies.
3. **Verify sources:** check authenticity, version, validity, issuing authority, and binding force.
4. **Assess applicability:** compare scope, roles, activities, data, locations, and triggering conditions.
5. **Extract requirements:** translate source content into specific requirements that can be assigned and verified.
6. **Assign owners:** identify the unit responsible for interpreting, implementing, operating, and providing evidence.
7. **Link risks and controls:** map requirements to processes, controls, assets, contracts, and evidence.
8. **Assess gaps:** identify unmet, partially met, or insufficiently evidenced requirements.
9. **Approve and communicate:** confirm understanding, responsibilities, deadlines, and report to relevant units.
10. **Track changes:** monitor new sources, amendments, expirations, new contracts, and operational changes.

```mermaid
flowchart TD
    A["Define organizational and operational context"] --> B["Collect obligation sources"]
    B --> C["Verify source, version, and validity"]
    C --> D["Assess applicable scope"]
    D --> E["Extract verifiable requirements"]
    E --> F["Assign owners and deadlines"]
    F --> G["Link risks, controls, and evidence"]
    G --> H["Assess gaps and approve"]
    H --> I["Track changes and reassess"]
    I --> B
```

The process must be executed when establishing new operations, signing new contracts, expanding locations, changing data processing roles, or deploying new technologies; a periodic review cycle is also required. Do not wait until an audit period to update obligations.

## Evaluating whether a requirement applies

For each source, applicability conditions must be checked rather than merely searching keywords. A requirement may depend on:

- type of legal entity or license;
- size, sector, or role of the organization;
- type of data or group of data subjects;
- specific activities such as collecting, processing, storing, sharing, or transferring data;
- location of the organization, customers, data subjects, or vendors;
- thresholds, conditions, or triggering events stated in the source;
- start date, transition period, and applicable deadline.

Assessment results should be recorded with clear statuses:

| Status | Meaning | How to handle |
|---|---|---|
| Applicable | Basis indicates the organization/activity falls within the requirement's scope | Extract requirement, assign owner, and assess controls |
| Not applicable | Basis indicates conditions or scope do not fit | Record reason, rationale, and confirmer; revisit when context changes |
| Needs verification | Insufficient information or unclear interpretation | Assign to competent specialist to verify, set deadline, and keep issue open |
| Conditionally applicable | Obligation triggers only when a specific activity or event occurs | Record trigger condition, tracker, and preparatory actions |
| Expired / Superseded | Source has expired or been replaced by a new version | Retain history and assess transition requirements and surviving obligations |

Do not mark "not applicable" simply because the organization has not yet deployed the related activity if that activity is planned or can be triggered under a contract. Distinguish current status from future applicability conditions.

## Translating text into verifiable requirements

Source documents often contain many clauses, definitions, exceptions, and conditions. To manage them, each relevant portion must be translated into a requirement that can be assigned and tested. A good requirement should answer:

- **Who:** which legal entity, unit, role, or party must perform it?
- **Do what:** what is the specific action, outcome, or prohibition?
- **For whom/what:** which data, system, customer, vendor, or process?
- **When:** continuously, event-driven, periodically, or before what deadline?
- **Under what conditions:** which scope, exceptions, thresholds, or triggering events apply?
- **Proven by what:** which records, logs, reports, configurations, approvals, or test results must be retained?

For example, instead of writing broadly "protect customer data," split it into requirements such as: only authorized persons may access data; permissions are reviewed on an approved schedule; sharing with processors is governed by agreement; data is retained per defined retention periods; and deletion requests are processed per procedure with appropriate evidence. Each requirement must link to its source and applicable scope.

Do not interpret too broadly or lose conditions from the original text. If a clause has multiple obligations, split it into separately testable requirements while keeping the reference to the same source clause. If the clause uses technical terms or has exceptions, preserve the reference and document the confirmed interpretation.

## Building a Compliance Obligations Register

The compliance obligations register is where applicable sources and requirements are stored for the organization to manage, assign, and track. A record may represent an obligation source or an extracted requirement; the two levels should be distinguished using separate codes or a source–requirement relationship.

Typically useful data fields:

| Field | Content |
|---|---|
| Obligation ID | Unique identifier of the requirement |
| Source ID and source title | Document, contract, standard, license, or policy creating the requirement |
| Issuing authority / party | Regulator, customer, partner, standards body, or internal body |
| Type and binding nature | Legal, regulatory, contractual, committed standard, or internal |
| Version and clause | Document number, issue date, article/clause, or reference section |
| Validity and deadlines | Effective date, expiration date, transition period, or execution milestone |
| Applicability status | Applicable, not applicable, needs verification, conditional, or expired |
| Applicability rationale | Legal entity, activity, data, location, and related conditions |
| Requirement content | Action or outcome to be met, written clearly and verifiably |
| Scope | Related units, services, systems, data, and vendors |
| Owner | Person/unit responsible for interpreting and fulfilling the requirement |
| Linked controls | Related control IDs, processes, and assets |
| Evidence | Records or data demonstrating fulfillment |
| Gaps and actions | Fulfillment level, issues, measures, deadline, and assignee |
| Review schedule | Most recent confirmation date, tracking source, and next review |

The register must have change history and appropriate update permissions. When a source is replaced, do not delete the old record; preserve the status, applicability end date, and link to the new version so the organization can explain which requirements applied at an earlier point in time.

## Linking obligations to risks, controls, and evidence

A compliance obligation can create risk if unmet. Conversely, one risk can arise from multiple different obligations. Linking helps the organization understand why controls exist and which requirements a control supports.

The linkage can be represented as follows:

```mermaid
flowchart LR
    S["Obligation source"] --> O["Compliance requirement"]
    O --> R["Risk of non-fulfillment"]
    R --> C["Controls and processes"]
    C --> E["Evidence"]
    E --> A["Assessment and assurance"]
    A --> D["Decisions, remediation, and tracking"]
```

For example, a contractual requirement on customer data protection can link to unauthorized access risk, access control and encryption controls, and evidence such as permission lists, configurations, logs, and review results. One access control can simultaneously support legal, contractual, and internal policy requirements. When a control changes, its impact on all linked obligations must be evaluated.

Do not create only a one-way link from obligations to policies. It must be possible to trace backward from a control or piece of evidence to the requirements it supports, and from a requirement to its owner, fulfillment status, gaps, and evidence.

## Assigning responsibilities

Compliance obligations typically involve multiple units. It is necessary to distinguish the person responsible for source interpretation from those implementing and operating controls.

- **Leadership / Governing body:** approves policies and appetite, resolves matters beyond delegated authority, oversees material obligations and resources.
- **Legal:** verifies legal sources, validity, scope, and legal interpretation; advises when conflicts or ambiguities arise.
- **Compliance / Risk management:** maintains methodology and register, coordinates applicability assessments, tracks gaps, and reports.
- **Information security:** translates relevant requirements into technical criteria and controls, advises on risks, and evaluates evidence.
- **Business / Service owners:** define actual operations, customers, data, and scope; accountable for fulfillment within processes they own.
- **Control owners:** design, operate, maintain evidence, and handle deviations.
- **Procurement / Vendor management:** incorporates requirements into contracts, tracks clauses, assesses vendors, and manages service changes.
- **HR and training:** supports requirements related to personnel, roles, awareness, and discipline.
- **Internal audit:** independently evaluates process and evidence quality; does not replace executive management's compliance responsibility.

One person may hold multiple roles in a small organization, but it must be clearly documented who has authority to confirm interpretations, who is responsible for execution, and who approves residual risk. Do not assign full responsibility to the compliance department when business units are the ones controlling operations and data.

## Assessing compliance gaps

After identifying requirements and existing controls, the gap between requirements and actual status must be assessed. A status scale may include:

| Fulfillment status | Interpretation | Action |
|---|---|---|
| Compliant | Control is implemented and has sufficient evidence for the requirement in scope | Maintain, monitor, and review periodically |
| Partially compliant | Part of the scope or conditions is not yet covered | Identify gaps, prioritize, and plan completion |
| Non-compliant | No suitable control exists or the requirement has not been implemented | Assess risk, deploy actions, and escalate if needed |
| Unverified | Insufficient evidence or interpretation not yet confirmed | Collect evidence or request specialist verification |
| No longer applicable | Source or condition has expired within the examined scope | Retain rationale and history, review replacement obligations |

Assessments must consider both design and operating effectiveness. A published process that has not been executed cannot be considered full fulfillment of an operational requirement. Likewise, having evidence of a one-time execution does not necessarily prove the control was maintained throughout the period.

Gaps must be assessed by risk level, deadline, consequences, and remediability. If a requirement has mandatory deadlines or notification conditions, escalate quickly per process; do not wait for the next register review cycle.

## Obligations from vendors and the supply chain

An organization may bear obligations related to services performed by vendors, especially when critical data or activities are processed externally. It is necessary to determine:

- what types of data the vendor processes and under what instructions;
- roles and responsibilities of each party;
- security, retention, deletion, and data return requirements;
- support access, monitoring, and audit rights;
- incident notification and investigation coordination;
- sub-providers and processing locations;
- service term, renewal, termination, and transition support;
- evidence the vendor must provide and how to verify it.

Contractual clauses must be translated into requirements with owners and evidence. A vendor certification report can support assessment, but does not automatically prove every contract clause is met or that all services in use fall within the report's scope.

The organization needs to maintain traceability of obligations from contracts to services, data, and controls. When changing vendors or service models, reassess transition obligations, remaining stored data, and access rights needing revocation.

## Tracking changes and maintaining the register

Compliance obligations change when sources are issued, amended, interpreted, or expire, or when the organization's activities change. Tracking mechanisms must cover both external and internal changes.

**External changes** may be new instruments, regulatory amendments, regulator guidance, standard changes, template contract clauses, or new customer requirements.

**Internal changes** may be launching services, processing new data types, cross-border data transfers, changing legal entities, cloud adoption, mergers/acquisitions, vendor changes, or process changes.

Every change must be screened to determine:

1. which source and version changed;
2. which legal entities, services, data, and activities are affected;
3. which requirements are added, modified, replaced, or terminated;
4. which controls, contracts, processes, and evidence need updating;
5. owner and implementation deadline;
6. how completion is verified and the effective date of the change.

Alerts from regulators, regulatory update services, contract notifications, and change management mechanisms can be used to detect changes. Tools assist detection, but do not replace verifying sources, assessing applicability, and approving interpretations.

## Example: identifying obligations when providing a SaaS service processing customer data

An enterprise provides a SaaS platform to corporate customers. The platform stores account information, contact data, and transaction history; a cloud provider hosts the data and a support vendor can access the environment when approved.

The compliance team begins by identifying the contracting legal entity, the enterprise's role regarding data, customer locations, storage locations, and data flows. The team gathers relevant sources including applicable legal requirements, customer contracts, data processing agreements, privacy commitments, cloud contracts, and internal policies.

After verifying versions and scope, the team extracts requirements such as data usage purpose limitation, access control, protection of data in transit and at rest, sub-provider management, handling data subject requests, data retention/deletion, incident coordination, and providing contractual evidence. Each requirement is tagged with applicability status, rationale, owner, and deadline.

Requirements are linked to risks and controls: IAM and access reviews, encryption, key management, logs, data request procedures, incident response procedures, vendor assessments, and end-of-service deletion mechanisms. Corresponding evidence is identified, such as access lists, encryption configurations, logs, tickets, due diligence records, and deletion certificates.

During review, the team discovers the cloud contract has a data deletion clause, yet no procedure exists to verify backups and sub-provider data. The requirement is rated partially compliant; the service owner is assigned to clarify deletion scope, update offboarding procedures, and require evidence. If the vendor changes processing locations or adds sub-providers, applicability and contract assessments must be reviewed again.

The example shows that obligations do not reside in a single document. The organization must combine legal context, contracts, public commitments, internal controls, and vendor dependencies to build a manageable picture.

## Common mistakes

- **Only making a list of documents:** failing to extract requirements, owners, controls, and evidence.
- **Treating every standard as mandatory like law:** failing to distinguish binding nature and basis of commitment.
- **Relying on secondary sources:** overlooking original texts, versions, and effective dates.
- **Not assessing applicability:** misapplying or omitting requirements due to failing to examine legal entities, roles, data, and locations.
- **Writing overly broad requirements:** unable to determine who must do what, when, and what evidence is needed.
- **Assigning all responsibility to compliance:** operational units take no accountability for their own activities.
- **Equating having a policy with compliance:** failing to check implementation and operating effectiveness.
- **Overlooking contracts and sub-providers:** failing to identify specific commitments or external data flows.
- **Not tracking changes:** the register becomes outdated when laws, contracts, services, or data change.
- **Deleting old sources when new versions arrive:** losing traceability of obligations at prior points in time.
- **Concluding on one's own when requirements are ambiguous:** failing to escalate issues to legal or competent specialists.

## Self-check for the compliance obligation identification process

Before confirming an obligation, check that the source is authentic and the right version; binding nature and effective date are clearly recorded; applicable legal entity, role, data, activity, and location are identified; conditions and exceptions are properly understood; the requirement is written specifically enough to verify; owner and deadline are assigned; risks, controls, and evidence are linked; fulfillment status and gaps have rationale; vendors and dependencies are considered; source history and decisions are saved; and change detection mechanisms have an assigned owner. If it is not yet possible to explain why a requirement applies or does not apply, keep the status under verification rather than recording a definitive conclusion.
