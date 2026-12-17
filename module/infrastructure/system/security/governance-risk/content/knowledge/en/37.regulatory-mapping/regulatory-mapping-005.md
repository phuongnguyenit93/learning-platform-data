# Jurisdictional requirements

An organization may be incorporated in one country, provide services to customers across multiple countries, store data on a cloud platform, and engage vendors in another region. Under such conditions, its operations may simultaneously be governed by multiple legal systems, regulators, contract clauses, and industry standards. Requirements applicable at the place of incorporation are rarely the only ones; the place of service delivery, location of data subjects, location of data processing, and industry sector may also create obligations.

**Jurisdictional requirements** are legal obligations, sector-specific regulations, licensing conditions, or other binding requirements that apply due to the nexus between the organization's activities and a specific country, territory, or legal jurisdiction. Mapping jurisdictional requirements is the process of identifying those nexuses, assessing applicability, recording specific obligations, mapping them to risks and controls, and maintaining records as laws or operations change.

In information security risk governance, regulatory mapping helps the organization know which data, systems, services, and processes are subject to which requirements; who is accountable; what evidence is required; and how to handle overlapping or differing requirements across multiple jurisdictions.

## 1. What are jurisdictional requirements?

A jurisdiction is the scope within which a competent authority or legal system may regulate a subject, activity, transaction, or data. Legal boundaries do not always coincide with the physical boundaries of servers or offices.

For example, an enterprise incorporated in Vietnam may provide an application to users in Europe, process data via a cloud provider hosted in another country, and engage a technical support team in a third region. Depending on activities, roles, and data types, the enterprise may need to evaluate requirements from its place of incorporation, place of service delivery, location of data subjects, locations of data processing or transfer, and relevant sector-specific rules.

Jurisdictional requirements may originate from:

- Statutes and subordinate legal instruments.
- Regulations, binding directives, or decisions of regulatory authorities.
- License conditions and sector-specific requirements.
- Decisions, remediation orders, or reporting mandates from competent authorities.
- Contract clauses or commitments governed by a specified legal system.
- Standards referenced by law, license, or contract that create binding obligations.

Not every document titled "guideline," "framework," or "standard" carries identical legal force. During mapping, distinguish mandatory legal obligations, regulatory authority guidance, contractual commitments, and voluntary practices.

## 2. Why is jurisdictional mapping needed?

If an organization applies one generic set of requirements across all operations, it risks missing market-specific obligations or misapplying requirements in a given region. Conversely, building isolated control sets per country without a common structure drives up operational cost and creates inconsistencies.

Jurisdictional mapping helps:

1. **Define exact obligation scope:** clarify which rules apply to specific legal entities, services, data, customers, and activities.
2. **Detect extraterritorial obligations:** identify cases where a law may apply to cross-border activities even when the organization has no local office in that region.
3. **Manage data flows:** understand where data is collected, accessed, processed, stored, transferred, and deleted.
4. **Avoid missing sector-specific rules:** identify distinct requirements for finance, healthcare, telecom, digital services, or licensed sectors.
5. **Build consistent controls:** use a common baseline and add local requirements where needed.
6. **Support contracts and vendor selection:** incorporate obligations on security, data processing, storage, notification, and audit rights into appropriate agreements.
7. **Prepare for change:** determine which new requirements affect systems, processes, budgets, and deadlines.
8. **Demonstrate accountability:** maintain rationales, applicability determinations, owners, controls, and evidence.

Good mapping does not guarantee the organization complies with every rule. It is a mechanism for identifying obligations and organizing fulfillment; final conclusions still require verification against active regulations, actual facts, and specialist authority.

## 3. Distinguishing jurisdiction, country, and operating region

In practice, organizations often use the terms country, business region, storage region, and jurisdiction interchangeably. When mapping, distinguish:

| Concept | Meaning | Example |
|---|---|---|
| Country / territory | Geographic territory and corresponding legal system | Vietnam, Singapore, Germany, United States |
| Jurisdiction | Scope of regulatory authority of an agency or legal system | A regulation may govern certain cross-border activities |
| Service delivery market | Where the organization offers or delivers services | An application offered to customers in multiple countries |
| Data subject residence / location | Where individuals or entities associated with the data are located | Users residing in a specific country |
| Data processing / storage location | Location of systems or vendors performing processing/storage | Cloud region or data center |
| Place of incorporation / establishment | Location of legal entities, branches, or operating establishments | Headquarters, offices, branches |
| Vendor service region | Scope of infrastructure, support, or subprocessors | Support engineers accessing from another country |

Selecting a cloud region to store data does not automatically determine all legal obligations. Conversely, not storing data in a country does not automatically eliminate all obligations under that country's laws. Applicability criteria of each regulation must be examined.

## 4. Factors that may trigger jurisdictional requirements

No single factor determines all obligations. Analysis usually requires combining multiple factors:

| Connecting factor | Questions to consider | Example scenario |
|---|---|---|
| Place of incorporation | Which legal entity signs contracts, operates services, or controls data? | Parent company and subsidiaries in different countries |
| Place of establishment | Where are offices, branches, staff, or regular operations located? | Support team located in another country |
| Target market | In which regions are services actively offered, marketed, or localized to users? | Website has language, pricing, and support tailored for a market |
| Data subjects / customers | Which legal systems cover the individuals or customers? | Data of users across multiple countries |
| Activity type | What does the organization collect, analyze, store, transmit, sell, or provide? | Payment processing, medical record storage, or identity services |
| Legal role | Is the organization controller, processor, vendor, agent, or sector-regulated entity? | Processing data under customer instructions |
| Processing and storage location | Where is data processed, backed up, accessed, or recovered? | Backup copies in another region |
| Cross-border data transfer | From which region to which region is data provided or accessed? | Overseas support team accessing customer data |
| Vendors and subprocessors | Which third parties have access to or process data? | Cloud, SOC, email platform, analytics service |
| Business sector | Is the organization in a regulated sector or subject to licensing conditions? | Financial services, healthcare, telecom, or critical infrastructure |
| Contract and choice of law | Which governing law, dispute venue, or local obligations does the contract specify? | Contract requires meeting a specific security criteria set |

These factors are inputs for applicability analysis, not automatic tests. For example, having users in a country is insufficient to conclude all laws of that country apply; examine the specific law, activity types, and connecting conditions required by the text.

## 5. Common requirement categories in information security

Jurisdictional requirements may regulate multiple aspects of information security and data governance.

| Requirement category | Content to map |
|---|---|
| Data protection and privacy | Lawful basis, transparency, data subject rights, purpose limitation, security, and accountability |
| Data storage and transfer | Cross-border transfer conditions, storage location, copies, remote access, and localization mandates if any |
| Cybersecurity | System protection obligations, risk management, reporting, or cooperation with competent authorities |
| Incident management | Incident classification, notification deadlines and recipients, evidence preservation, investigation coordination |
| Record and log retention | Data types to retain, retention duration, retrievability, protection, and destruction |
| Access management | Authentication, authorization, privileged accounts, reviews, and revocation |
| Cryptography and data protection | Encryption at rest/in transit, key management, access limits, and technical specifications |
| Vendor management | Due diligence, contracts, monitoring, audit rights, incident notification, and subprocessor handling |
| Continuity and recovery | Contingency plans, recovery times, testing, and infrastructure dependencies |
| Governance and reporting | Accountable roles, oversight mechanisms, periodic reporting, and accountability |
| Audit and assurance | Inspection rights, record provision, evidence retention, and finding remediation |
| Sector-specific requirements | Standards or controls dedicated to conditional or sector-supervised activities |

One regulation may contain requirements across multiple categories. Split them into assignable, testable obligations while preserving links to the original clause to avoid losing context.

## 6. Distinguishing legal obligations, guidance, and contractual commitments

When building a regulatory map, do not collapse all requirement sources into one "mandatory" status without recording the basis.

| Source type | Characteristics | Management approach |
|---|---|---|
| Active laws / regulations | Mandatory obligations for specified subjects and scope | Record clause, scope, effective date, issuing authority, and applicability method |
| Regulatory decisions / license conditions | May create specific obligations for an organization or service | Record subject, conditions, deadlines, competent authority, and evidence |
| Regulatory authority guidance | May explain expectations or implementation methods; binding force depends on text and legal system | Clearly record guidance status, scope, and how the organization uses it |
| Voluntary standards | Not automatically law unless referenced or committed | Record basis of applicability: certification, contract, policy, or internal target |
| Contracts / customer commitments | May create contractual obligations within agreed terms | Record clause, accountable party, deadlines, and remedies/handling measures |
| Internal policies | Internal requirements approved by the organization | Record owner, covered subjects, and oversight mechanism |

For example, an information security standard may be voluntary for an organization, yet become a contractual commitment when requested by a customer. In that case, the register must record the obligation-creating source as the contract clause referencing the standard, while storing the applicable standard version.

## 7. Process for jurisdictional applicability analysis

To avoid inferring solely from country names or server locations, the organization should use a traceable analysis process.

### Step 1: Identify legal entities and activities

Identify contracting legal entities, service-delivering units, data-processing units, operating establishments, and related roles. A group with multiple subsidiaries must distinguish each legal entity's obligations.

### Step 2: Map markets and operational flows

Record where services are delivered and where customers, users, staff, partners, and vendors are located, as well as where activities take place. Trace data flows from collection to usage, sharing, storage, backup, and deletion.

### Step 3: Classify data and activities

Determine data types, sensitivity, purposes, processing roles, scale, involved subjects, and transaction types. The same system may process multiple data groups governed by different requirements.

### Step 4: Identify potentially relevant jurisdictions

From the connecting factors, compile a list of jurisdictions to analyze. Do not exclude a jurisdiction merely because data is not stored there or the organization has no office there; verify concrete applicability conditions.

### Step 5: Consult official sources

Locate texts in official legal databases, official gazettes, regulators, or authoritative official portals. Verify active status, amendments/supersessions, effective dates, and transitional clauses.

### Step 6: Analyze applicability conditions

Read clauses defining covered subjects, territorial scope, activities, data types, exceptions, and legal roles. Record applicability or non-applicability rationale, along with assumptions and questions requiring Legal opinion.

### Step 7: Split requirements into concrete obligations

Translate legal content into assignable requirements, such as access control, log retention for a set period, vendor assessment, or executing a notification process under applicable conditions.

### Step 8: Assign owners and controls

Assign obligation owners, control owners, executing units, and approvers. Map requirements to policies, procedures, configurations, contracts, and evidence.

### Step 9: Assess gaps and risks

Compare requirements against existing controls, evaluating unmet portions and potential consequences. Record residual risk, actions, deadlines, and escalation conditions.

### Step 10: Legal review and approval

Submit significant conclusions, conflicts, or unclear items to Legal/Compliance and competent authorities. Store reviewer, rationale, conclusion date, and limitations.

### Step 11: Update and monitor

Place obligations into the compliance register and change-monitoring mechanism. Periodically verify applicability when legal entities, markets, services, data, or vendors change.

## 8. Finding and evaluating reliable legal sources

A mapping can fail from the outset if it relies on outdated texts, unofficial translations, or unauthoritative summaries. Organizations must establish source precedence and document the sources used.

Sources typically requiring review:

- Official gazettes, legal portals, or official national statutory databases.
- Websites and official publications of competent regulatory authorities.
- Enacted, amending, superseding instruments, guidance, and related decisions.
- License dossiers, licensing decisions, and official regulator correspondence.
- Signed contracts, addenda, data processing agreements, and contract amendments.
- Official publications of standards bodies when standards are referenced or committed to.

When checking a source, record:

1. Document title and number/identifier if any.
2. Issuing authority or signing parties.
3. Issue date, effective date, and transition period.
4. Status: in force, amended, superseded, expired, or proposed.
5. Version, language, and access source.
6. Relevant clauses and applicability scope.
7. Reviewer and verification date.

Drafts, press releases, or secondary analyses should not be treated as effective instruments. Those sources can help spot changes, yet must be verified against official texts or information before updating conclusions.

## 9. Regulatory mapping register

A regulatory mapping register is a catalog linking regulatory sources with specific obligations, applicability scope, owners, controls, and evidence. The register must be detailed enough to answer "which requirement applies where, why, and how it is satisfied."

Suggested data fields:

| Field | Content |
|---|---|
| Mapping ID | Record identifier |
| Jurisdiction | Country/territory or legal jurisdiction |
| Authority | Issuing/supervising authority or obligation-creating party |
| Source type | Law, regulation, license, contract, standard, policy |
| Source reference | Title, number, official URL, or contract reference |
| Version/status | Version, effective status, amendments/supersessions |
| Effective date | Effective date and transition milestones |
| Clause/article | Specific clause or paragraph |
| Requirement | Obligation interpreted into a testable requirement |
| Applicability basis | Basis of applicability by legal entity, activity, data, market, or role |
| Scope | Services, systems, data, processes, units, and vendors |
| Obligation owner | Accountable obligation owner |
| Control mapping | Control ID, objective, and control activity |
| Evidence | Evidence type, source, and frequency |
| Compliance status | Compliant, partial, non-compliant, not assessed, not applicable, or pending verification |
| Risk/impact | Risk ID, impact if unmet |
| Gap/action | Gap, action, owner, and deadline |
| Legal review | Reviewer, date, and conclusion/limitations |
| Last reviewed/next review | Review date and next cycle |

Do not collapse an entire instrument into one row if it contains multiple independent obligations. Create one record per obligation or per obligation group sharing the same owner and controls, while preserving links back to the original clause.

## 10. Mapping jurisdictional requirements to risks, controls, and evidence

After identifying obligations, translate requirements into executable and testable activities. One obligation may link to multiple controls; one control may also support multiple obligations across different jurisdictions.

Illustrative examples:

| Requirement topic | Obligation to verify | Risk if unmet | Applicable controls | Evidence |
|---|---|---|---|---|
| Data access rights | Only authorized persons may access | Unauthorized access, confidentiality breach | IAM, MFA, least privilege, periodic reviews | Entitlement matrix, tickets, logs, review minutes |
| Cross-border data transfer | Transfer data only when applicable conditions are met | Unfounded transfer or missing required safeguards | Data flow assessment, transfer approval, clauses, and safeguards | Data flow map, assessment, contracts, approvals |
| Incident notification | Assess and notify authorities/partners when trigger occurs | Missed deadlines, incomplete information, breach of obligation | Incident process, triage, timeline, notification approval | Incident record, decision, notification copy, delivery receipt |
| Log retention | Retain log types and durations per applicable requirements | Insufficient evidence, unmet retention mandate | Logging policy, centralized store, retention, and access control | Configurations, logs, retention reports, retrieval tests |
| Vendors | Ensure processors meet corresponding obligations | Loss of data control, third-party incident | Due diligence, contract clauses, monitoring, and audit rights | Assessment dossier, contracts, assurance reports, review minutes |

This example is a methodological template and does not assert that a specific requirement applies in every country. Actual obligations must be determined by applicable texts, roles, and conditions.

## 11. Handling multiple jurisdictions with overlapping requirements

One service may fall under multiple requirement sets simultaneously. Requirements may complement one another, differ in granularity, or contain seemingly incompatible conditions.

### 11.1. Compatible requirements

If multiple jurisdictions share a similar objective, the organization can build one shared control satisfying all of them, provided the control fully meets each requirement and evidence suffices for every scope.

For example, multiple contracts or regulations may require access control. One unified IAM process can support them, yet criteria for review periods, account types, evidence, and scope may vary.

### 11.2. Requirements differing in detail or timeframe

One requirement may set a different retention or notification period than another. The organization must identify each requirement's scope, subjects, and triggering events, then design schedules or workflows capable of meeting each case.

Do not automatically apply the longest or shortest duration to all data. Retaining longer may create privacy risks or conflict with deletion mandates; retaining shorter may violate retention obligations. Classify data and apply durations based on each distinct basis.

### 11.3. Seemingly conflicting requirements

Conflicts can arise when one obligation requires retaining or providing data, while another restricts transfers or mandates deletion. Restrictions may also exist on foreign authority access, data transfers, or information disclosure.

When facing a conflict:

1. Pinpoint exact clauses and involved subjects.
2. Verify scope, hierarchy, exceptions, conditions, and deadlines for each obligation.
3. Distinguish true legal conflicts from differences resolvable via data classification, system partitioning, or processes.
4. Consult Legal and specialists across the relevant jurisdictions.
5. Assess risks, impacts, and technical/contractual options.
6. Escalate to competent authority for decision; record rationale, assumptions, and limitations.
7. Update controls, contracts, procedures, and risk records.

Do not resolve a conflict by picking the seemingly "stricter" requirement without analysis. Being stricter in one dimension may fail to resolve another obligation and may create a new violation if applied to the wrong scope.

## 12. Building a common baseline and local addenda

For organizations operating across multiple jurisdictions, a useful approach is establishing a shared information security baseline, then adding requirements tailored to specific regions, sectors, contracts, or data types.

### 12.1. Common baseline

A baseline can define foundational controls such as:

- Asset management and data classification.
- Identity, authentication, and least-privilege access.
- Data encryption and key management.
- Logging, monitoring, and evidence protection.
- Vulnerability, configuration, and change management.
- Incident response and internal notification.
- Backup, recovery, and continuity.
- Vendor and subprocessor management.
- Training, responsibility segregation, and reviews.

A baseline reduces fragmentation and establishes a consistent control floor. However, it does not automatically replace applicability analysis for each jurisdiction.

### 12.2. Local addendum

A local addendum captures supplemental or adjusted requirements for a specific jurisdiction: legal entity scope, data categories, data transfer conditions, reporting deadlines, record retention, sector mandates, or regulator procedures.

Each addendum should include:

- Applicable jurisdiction and legal entity/service.
- Official source and clauses.
- Effective date and review date.
- Specific obligations and supplemental controls.
- Owners, evidence, and fulfillment criteria.
- Link to the common baseline and points of divergence.
- Approver and legal rationale.

### 12.3. Avoiding duplicate control sets

If one shared control satisfies multiple obligations, use one Control ID linked to multiple mapping records. If parameters or evidence must vary by jurisdiction, record local variants rather than cloning the entire control into out-of-sync copies.

## 13. Cross-border data transfers and data localization

Cross-border data transfers and localization requirements are easily oversimplified. An organization should not assume all data must stay in-country or that merely placing a server in a country satisfies all obligations.

When assessing, determine:

- Which data is transferred or accessible remotely?
- Who are the sender, recipient, controller, and processor?
- Where are primary storage, replicas, backups, logs, caches, and recovery regions located?
- Can staff or vendors in another country access the data?
- Is data combined, analyzed, or onward-transferred to other parties?
- Do regulations require specific conditions, safeguards, assessments, notifications, registrations, or approvals?
- Are there exceptions, thresholds, data types, or special activities?
- Do contracts and technical measures align with each party's role?

### 13.1. Data flow mapping

A data flow map must depict the data lifecycle from collection to deletion. A simple diagram:

```text
Users / Customers
          ↓
Application ingesting data
          ↓
Classification and purpose determination
          ↓
Primary data store ────→ Analytics service
          ↓                       ↓
Backup / DR               Subprocessor
          ↓                       ↓
Recovery / deletion ←──── Data return / service termination
```

For each flow, record data category, purpose, legal entity, recipient, processing/storage location, access rights, safeguards, and transfer basis if applicable. Include remote access, logs, backups, and technical support—not just the primary database location.

### 13.2. Distinguishing storage from access

Data may be stored in one region while accessed from another. Depending on the regulation, remote access may be treated as a form of data processing or cross-border provision requiring assessment. Therefore, the data flow map must record both storage locations and where staff or vendors can access data.

## 14. Managing sector-specific requirements by jurisdiction

Beyond general data and cybersecurity requirements, certain sectors carry specialized regulations. Identify both sector regulators and general obligations applying concurrently.

| Sector | Topics potentially needing mapping |
|---|---|
| Finance / banking / payments | Technology governance, outsourcing, business continuity, incident reporting, access control, and third-party management |
| Healthcare | Medical record security and privacy, access rights, retention, integrity, and health data sharing |
| Telecommunications and digital services | Network security, subscriber data management, logs, incidents, and license obligations |
| Energy / critical infrastructure | Operational security, system segmentation, resilience, and regulator coordination |
| E-commerce | Consumer protection, transaction data, payments, and platform governance |
| Cloud / SaaS services | Vendor accountability, data location, audits, investigation support, and service exit |

These are topic groups to verify, not a blanket list of legal obligations. An organization may fall under multiple sector regimes depending on licenses, activities, scale, and roles.

## 15. Practical example: mapping for a multi-region digital service

An enterprise incorporated in Vietnam provides a customer management platform to businesses in Vietnam, several ASEAN countries, and the European market. The platform stores contact details and support history; cloud infrastructure spans regions in two countries; technical support operates from multiple locations; and an analytics provider processes usage data.

### 15.1. Identifying connecting factors

The mapping team must gather:

- Contracting legal entity and service-operating legal entity.
- Countries of customers, users, and data subjects.
- Markets to which the service is actively offered.
- Roles of the enterprise and each vendor in data processing.
- Data categories and processing purposes.
- Storage regions, backups, DR, logs, and support access locations.
- Customer contracts, cloud contracts, and analytics vendor agreements.
- Sector mandates or licenses if activities fall under regulated scope.

### 15.2. Creating a jurisdiction analysis matrix

| Relevant jurisdiction | Connecting basis to verify | Topics to research |
|---|---|---|
| Vietnam | Entity incorporation/operation, staff, customers, and processing activities | Data protection, cybersecurity, retention, reporting, and applicable sector rules |
| ASEAN countries with customers | Service delivery market, data subjects, local entities or activities if any | Country-specific data and security rules; contracts and sector regulations |
| European region | Customers/data subjects, service offering or behavior monitoring if statutory criteria met | Data regulation applicability, transfers, data subject rights, vendors, and incident notification |
| Country hosting cloud regions | Storage location, backups, support, and vendor access rights | Vendor rules, data access, storage, and sector requirements |
| Country of analytics vendor | Processing location, accessing staff, and subprocessors | Data transfer conditions, contracts, security, and deletion |

Do not conclude that all requirements of every listed jurisdiction apply merely because the jurisdiction appears in the table. Each row represents a scope requiring verification against conditions in specific instruments.

### 15.3. Mapping an obligation to controls

Suppose an applicable clause requires protecting personal data and managing processors. Mapping can produce these records:

| Obligation to verify | Control | Evidence | Owner |
|---|---|---|---|
| Define processing role and purpose | Data inventory and purpose approval | Data flow map, processing records, approvals | Privacy / Data Owner |
| Restrict data access | IAM, MFA, least privilege, reviews | Entitlement lists, logs, tickets, and review minutes | IAM / Security |
| Manage processors | Due diligence, contract clauses, periodic assessments | Vendor dossier, DPA/clauses, assurance reports | Vendor Risk / Legal |
| Control data transfers | Flow assessment and approval process | Data flow, assessments, contracts, and approvals | Privacy / Legal |
| Handle data incidents | Triage, investigation, and notification process | Timeline, impact assessment, decisions, and notifications | Incident Manager / Legal |

### 15.4. Handling gaps

If an overseas support team is found able to access data while the data flow map omits it, verify actual permissions and activity, identify relevant jurisdictions, assess transfer/access obligations, review contracts and technical safeguards, and update both the mapping register and Risk Register. Do not merely add a country name to a diagram without assessing impacts and controls.

## 16. Managing regulatory changes by jurisdiction

Regulations may be newly enacted, amended, supplemented with guidance, superseded, or expired. Organizations need mechanisms to detect and convert changes into action.

A change management process can include:

1. Monitoring official sources per jurisdiction and sector.
2. Logging new texts, amendments, guidance, publication dates, and effective dates.
3. Verifying authenticity, status, and transitional clauses.
4. Analyzing affected jurisdictions, legal entities, services, data, and processes.
5. Assessing gaps against current policies, controls, contracts, and architecture.
6. Assigning owners, actions, resources, and deadlines.
7. Updating the mapping register, compliance register, and risk register.
8. Implementing changes in controls, contracts, training, or configurations.
9. Inspecting evidence and verifying completion before effective milestones.
10. Reporting unresolved issues and decisions requiring escalation.

Do not simply forward legal newsletters or alerts to units without identifying impacts. A change in reporting deadlines may require revising incident procedures; a change in data scope may require updating data inventories, contracts, and access permissions.

## 17. Managing risk when applicability is unclear

Sometimes the organization lacks sufficient facts to conclude whether a regulation applies. Handle this transparently instead of automatically marking "not applicable."

Statuses may include:

| Status | Meaning | Next action |
|---|---|---|
| Applicable | Sufficient basis established for applicability | Assign owner, controls, and evidence |
| Not applicable | Clear rationale exists and has been properly reviewed | Store rationale, scope, and approver; re-review if context changes |
| Needs verification | Facts missing or legal analysis needed | Collect data and request specialist opinion |
| Pending effective date | Text issued, yet obligations have not reached applicability date | Build transition plan and implementation milestones |
| Expired / superseded | Source no longer applies for current period | Retain history and link superseding text |
| Temporarily inconclusive | Complex issue or unresolved conflict | Escalate, assess risk, and apply interim controls |

While pending verification, consider prudent measures commensurate with risk without prematurely claiming compliance or non-applicability. Clearly record assignee, verification deadline, and interim decisions.

## 18. Roles and responsibilities in regulatory mapping

| Role | Responsibilities |
|---|---|
| Legal | Analyze texts, applicability scope, conflicts, and legal interpretation within authority |
| Compliance function | Maintain methodology, mapping register, change tracking, and status reporting |
| Obligation owner | Accountable for tracking requirements applicable to their activities/services |
| Control owner | Design and operate controls fulfilling obligations |
| Privacy / Data Protection | Analyze data roles, processing flows, data subject rights, and data transfers in scope |
| Information Security | Define technical measures, architecture, monitoring, logs, and evidence |
| Vendor management | Assess third-party operating regions, contracts, subprocessors, and evidence |
| Risk governance | Assess compliance risk, residual risk, appetite, and escalation |
| Service / business owner | Provide operational facts, markets, customers, and operational decisions |
| Internal audit | Independently evaluate mapping process, governance, and control effectiveness |
| Leadership / approver | Approve policies, resources, risk acceptance, and material issue resolution within authority |

Legal is responsible for legal interpretation per the organization's model; Compliance coordinates and maintains the system; business lines are responsible for fulfilling obligations in operations. Internal audit assesses independently and does not operate mapping or approve applicability on behalf of these functions.

## 19. Metrics for monitoring regulatory mapping quality

Metrics help evaluate completeness, currency, and translation of obligations into controls:

- Percentage of relevant jurisdictions reviewed with documented basis.
- Percentage of obligations with official source, clause, and effective date.
- Percentage of records with applicability determined and reviewed.
- Percentage of obligations with assigned owner and linked controls.
- Percentage of material obligations with period-appropriate evidence.
- Number of obligations pending verification or pending effective date.
- Number of legal changes without completed impact assessment prior to effective date.
- Number of overdue compliance gaps and remediation actions.
- Number of unresolved legal conflicts or issues.
- Average time from recognizing a change to completing impact assessment.

Each metric needs a definition, numerator, denominator, data source, frequency, and accountable person. Do not use a high mapping rate as sole proof of compliance if obligation content, applicability, or evidence quality remains unverified.

## 20. Common mistakes

- **Mapping only by server location:** omitting service delivery location, data subjects, access locations, and legal roles.
- **Assuming having users somewhere means all local laws apply:** specific conditions of each instrument must be analyzed.
- **Assuming no local office means no obligations:** some regulations carry extraterritorial scope.
- **Equating business region with jurisdiction:** markets, data locations, and legal authority may differ.
- **Reviewing only general laws:** missing sector regulations, licenses, and regulator decisions.
- **Lumping laws, guidance, standards, and contracts together:** failing to distinguish sources and binding levels.
- **Using secondary sources as final authority:** summary articles may be outdated or omit applicability conditions.
- **Not storing versions and effective dates:** unable to tell which requirements applied during an operation or incident.
- **Choosing the stricter requirement to resolve all conflicts:** may fail to satisfy other obligations and create new violations.
- **Assuming data localization is universal:** actual requirements vary by country, sector, data, and activity.
- **Ignoring remote access and subprocessors:** data flows extend beyond primary databases.
- **Not mapping to controls and evidence:** register lists only law titles without showing fulfillment.
- **Marking not applicable when lacking facts:** turning an analysis gap into a false conclusion.
- **Not tracking mid-period changes:** mapping quickly becomes stale when services, legal entities, or laws change.

## 21. Self-check exercise

A Vietnamese enterprise provides an HR management platform to domestic customers and several foreign markets. The platform stores employee records, payroll data, and identity information. Primary infrastructure runs on a cloud provider; backups are stored in another region; the provider's support team can access systems remotely. Several enterprise customers require contracts with clauses on incident notification timelines and audit rights.

Develop a regulatory mapping plan:

1. List connecting factors to verify before concluding applicable jurisdictions.
2. Identify obligation sources to research.
3. Diagram data flows and highlight points that may create cross-border activities.
4. Propose at least five records in the regulatory mapping register.
5. Map three obligations to risks, controls, and evidence.
6. State how to handle two requirements with differing data retention or deletion periods.
7. Identify which roles must participate and which decisions require escalation.

**Answer hints:**

- Verify contracting legal entity, locations of customers and data subjects, service markets, data processing roles, primary/backup storage locations, support access locations, subprocessors, data types, and contracts.
- Research official legal sources per jurisdiction, sector rules if any, customer contracts, cloud contracts, data processing agreements, and internal policies.
- The flow must show application ingestion, storage in primary cloud region, backup to another region, remote support access, and third-party processing.
- Records may cover HR data protection, access rights, data transfer, retention/deletion, incident notification, audit rights, and vendor management; each record needs clauses, scope, effective date, and owner.
- Data access obligations map to IAM/MFA and logs; incident notification maps to incident notification procedures; retention maps to data classification, retention schedules, and evidenced deletion processes.
- For differing deadlines, analyze scope, data category, purpose, clock-start trigger, and legal/contractual basis. Do not arbitrarily apply the longest or shortest period to everything. Obtain Legal input and design policies by appropriate data/subject groups.
- Legal, Compliance, Privacy, Information Security, data owners, vendor management, and service owners must participate. Conflicts, unclear obligations, material exceptions, and risks exceeding appetite must be escalated per authority.

This is an exercise in mapping methodology, not a conclusion that a specific regulatory set applies to all HR services. Applicability must be verified from active texts, processing roles, jurisdictions, data, and actual contracts.

## 22. Connecting jurisdictional requirements to the risk governance cycle

Mapping jurisdictional requirements provides inputs for compliance governance and risk management. The organization identifies legal nexus, researches obligations, records scope, translates requirements into controls and evidence, assesses gaps, and then treats and monitors changes.

```text
Legal entities, markets, data, and operational flows
                    ↓
       Identify relevant jurisdictions
                    ↓
       Research sources and applicability conditions
                    ↓
        Build regulatory mapping register
                    ↓
   Map obligations → risks → controls
                    ↓
      Collect evidence and monitor
                    ↓
     Handle gaps / conflicts
                    ↓
     Update upon legal changes
```

A quality regulatory map must explain why a jurisdiction is relevant, which clause applies, which scope and period are governed, who is accountable, which controls satisfy the requirement, and where evidence is stored. When the organization maintains these links, managing obligations across jurisdictions becomes far more trackable, testable, and defensible.
