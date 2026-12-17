# Criticality classification

An organization may use hundreds of third parties: cloud providers, payment processors, software vendors, storage services, data center operators, consultants, maintenance contractors, and data processing partners. The impact if each party stops delivering a service, suffers a compromise, or fails to meet obligations varies greatly. Applying the same level of scrutiny to all of them can cause the organization to spend excessive resources on low-impact vendors while overlooking dependencies that could disrupt critical services.

**Third-party criticality classification** is the process of determining how important a vendor, partner, or outsourced service is to the organization's objectives, operations, data, and obligations. Classification results determine pre-engagement due diligence depth, contractual requirements, information security controls, monitoring frequency, assurance levels, and relationship exit plans.

In the SECURITY_GOVERNANCE_RISK module, criticality classification is an input to third-party risk governance. The organization must examine the actual service, data and access, disruption impact, substitutability, dependencies, and related obligations. Results must have rationale, an owner, a review date, and a link to the third party's risk assessment.

## 1. What is third-party criticality?

Criticality describes the extent to which an organization depends on a third party or its service to sustain objectives and operations. A high-criticality third party typically has one or more of the following characteristics:

- Delivers an essential service or supports critical business processes.
- Processes, stores, or transmits sensitive data, personal data, or confidential information.
- Holds privileged access, deep connectivity, or the ability to alter organizational systems.
- Disruption can cause major outages, significant loss, or customer impact.
- Hard to replace, long transition time, or lacks viable fallback options.
- Creates concentrated dependency or simultaneously impacts multiple business units.
- Plays a role in meeting legal, regulatory, licensing, or contractual commitments.

Criticality does not solely reflect vendor size or contract value. A small vendor can be highly critical if it operates a single component that a critical service depends on. Conversely, a high-value contract may not have high criticality if the service is easily replaced and does not touch important data or systems.

## 2. Distinguishing criticality from third-party risk level

Criticality and risk rating are related but answer two different questions.

- **Criticality:** If this relationship or service is disrupted, compromised, or unavailable, how severely will the organization be affected and how dependent is it?
- **Third-party risk:** Given the context, threats, vulnerabilities, and current controls, what is the likelihood and impact of a risk scenario?

High criticality for a third party does not automatically mean a high risk rating. An essential service provider may have mature controls and strong evidence, bringing residual risk to an acceptable level. Conversely, a medium-criticality vendor can still carry high risk if it has severe vulnerabilities, weak controls, or signs of incidents.

| Concept | Focus | Typical question |
|---|---|---|
| Criticality | Importance and organizational dependency | Can this service be replaced? If it stops, which operations are affected? |
| Inherent third-party risk | Risk before factoring in control effectiveness | What scenarios can occur before considering controls? |
| Residual third-party risk | Remaining risk after reviewing actual controls | To what extent do organizational and vendor controls reduce risk? |
| Supplier performance | Ability to meet obligations and service quality | Does the vendor meet SLAs, quality, and commitments? |
| Financial viability | Financial capacity to sustain operations | Does the vendor have sufficient financial strength to keep delivering the service? |

A single "High" label should not be used for all these concepts. Clear terms such as Criticality Tier, Inherent Risk Rating, and Residual Risk Rating should be used to prevent confusion in reporting.

## 3. Classifying by specific service and relationship

One vendor may deliver multiple services with differing criticality. For example, the same company might provide a customer record storage platform and an internal document printing service. The same tier should not be automatically assigned to every service simply because they share one legal entity.

Classification targets should be defined by service relationship:

- **Third-party entity:** the supplying legal entity or organization.
- **Service/product:** the specific service or product in use.
- **Business relationship:** the partnership, contract, or outsourcing scope.
- **Data processing activity:** the data processing performed by the third party.
- **Subcontractor/fourth party:** a subcontractor or subsequent party involved in delivering the service.

A profile may hold a tier per service and an aggregated level for the vendor. When an overall vendor level is needed, it may take the highest tier among active services or apply an approved aggregation rule. Links to individual services must be preserved so scope differences are not obscured.

## 4. Objectives of classification

Criticality classification helps the organization:

1. Prioritize due diligence resources for high-impact relationships.
2. Determine appropriate security, privacy, availability, and recovery requirements.
3. Establish pre-contract or pre-access check levels.
4. Define contract clauses, audit rights, incident notification, and support obligations.
5. Determine monitoring frequency, reassessment cadence, and evidence requirements.
6. Identify concentrated dependencies and cascading risks across units.
7. Plan business continuity, alternatives, and relationship termination.
8. Provide a consistent view for risk owners, procurement, legal, compliance, security, and executive management.

Classification is a mechanism for calibrating governance effort. It does not replace information security due diligence, privacy assessments, legal reviews, financial evaluations, or risk acceptance decisions when those activities are required.

## 5. Criticality assessment criteria

The organization should select criteria reflecting how a third party can affect objectives. The criteria below serve as a reference set; weights and thresholds must be tuned to industry, size, obligations, and risk appetite.

### Operational and service impact

- Does the service support critical processes or essential operations?
- If the service stops, how long an outage can be tolerated?
- Does it affect revenue, transactions, customers, or service delivery capability?
- Can manual operations or fallback options be used?
- Does impact spread across multiple BUs or systems?

### Data sensitivity

- Does the third party process personal data, financial data, credentials, or confidential data?
- What is the volume, number of data subjects, and processing scope?
- Where is data stored, accessed, transmitted, or copied?
- Can the third party access raw data directly, or only de-identified data?
- What are the consequences if data is exposed, altered, lost, or unavailable?

### Access and connectivity

- Does the third party hold administrative rights, remote access, or privileged accounts?
- Is there direct connectivity to networks, APIs, production systems, or cloud environments?
- Can it deploy code, change configurations, or access other systems?
- Does it use organizational identities, keys, certificates, or service accounts?

### Substitutability and transition time

- Are suitable alternative vendors available?
- How long do transition, data migration, and testing take?
- Are there proprietary technology dependencies or hard-to-migrate data formats?
- Can operations continue if the vendor terminates the service?

### Dependency and concentration

- How many services or BUs depend on the vendor?
- Does the vendor rely on critical subcontractors or a shared platform?
- Is there a single point of failure?
- Do multiple vendors depend on the same underlying infrastructure or subcontractor?

### Legal, regulatory, and contractual obligations

- Does the service involve data or operations subject to specific legal requirements?
- Does the organization have notification, retention, audit, or operational continuity obligations?
- Are there commitments to customers, partners, regulators, or licensing conditions?
- Does the vendor perform a delegated function or act on behalf of the organization?

### Geography and resilience

- In which region is the service or data located?
- Is there dependency on a single site, cloud region, or network path?
- Does the vendor have redundancy, disaster recovery, and response capabilities?
- Are there relevant geopolitical, natural disaster, or infrastructure disruption risks?

## 6. Building a scoring scale and weights

One approach is scoring each criterion on a 0–4 scale and converting by weight. This aids comparison and explanation, though scores are meaningful only when clearly defined and calibrated with actual data.

### Reference scoring scale

| Score | Level | General interpretation |
|---:|---|---|
| 0 | Negligible / Not applicable | No significant dependency or impact within relationship scope |
| 1 | Low | Limited impact, easy to replace, restricted data and access |
| 2 | Medium | Manageable impact, alternatives exist but require time or resources |
| 3 | High | Significant impact, clear dependency, sensitive data, or complex transition |
| 4 | Very high / Critical | Essential service, wide impact, hard to replace, or severe consequences |

### Example weights

| Criterion | Illustrative weight |
|---|---:|
| Operational and service impact | 25% |
| Data and privacy | 20% |
| Access and connectivity | 15% |
| Substitutability and transition time | 15% |
| Dependency and concentration | 10% |
| Legal/regulatory/contractual obligations | 10% |
| Geography and resilience | 5% |
| **Total** | **100%** |

Total score can be calculated using the formula:

\[
Criticality\ Score = \sum_{i=1}^{n} w_i \times \frac{s_i}{4} \times 100
\]

Where `w_i` is the decimal weight of criterion `i`, and `s_i` is the score from 0 to 4. The result ranges from 0–100 if weights sum to 1.

For example, a service scoring 4, 3, 4, 3, 4, 2, and 3 respectively across the criteria above:

\[
\begin{aligned}
Score ={}& 0.25\times\frac{4}{4}\times100 + 0.20\times\frac{3}{4}\times100 \\
&+ 0.15\times\frac{4}{4}\times100 + 0.15\times\frac{3}{4}\times100 \\
&+ 0.10\times\frac{4}{4}\times100 + 0.10\times\frac{2}{4}\times100 \\
&+ 0.05\times\frac{3}{4}\times100 = 83.75
\end{aligned}
\]

The result 83.75 is an illustrative criticality score. It is not an incident probability or residual risk score.

### Reference classification thresholds

| Score | Tier | Criticality level |
|---:|---|---|
| 75–100 | Tier 1 | Critical |
| 55–74.99 | Tier 2 | High |
| 30–54.99 | Tier 3 | Medium |
| 0–29.99 | Tier 4 | Low |

These weights and thresholds are examples for building a methodology. The organization must calibrate them based on context, assessment results, outage tolerance, and applicable requirements. There is no single mandatory set of weights or score thresholds for all organizations.

## 7. Mandatory tier escalation rules (override)

Scoring can mask a single severe criterion if other criteria are low. Therefore, mandatory conditions should be defined to escalate a tier or trigger specialist assessment regardless of total score.

Example triggers to consider elevating to Tier 1 or Tier 2:

- The third party operates an essential service or a component without a viable substitute.
- Holds privileged access to production environments or critical systems.
- Processes sensitive personal data, financial data, or confidential information at large scale.
- Can simultaneously affect multiple BUs or multiple critical services.
- Is a sole supplier or creates significant concentrated dependency.
- Performs an important function under applicable legal or regulatory obligations.
- A vendor incident could prevent the organization from meeting recovery requirements or customer commitments.

Override rules must specify the trigger, minimum tier, confirming party, and evidence. If specialist review concludes tier escalation is unnecessary, the rationale and exception approver for the rule must be recorded.

## 8. Tiers and corresponding governance requirements

Classification results must translate into concrete governance requirements. If a tier is merely a reporting label without changing due diligence or monitoring intensity, it provides little value.

| Tier | Characteristics | Suggested governance level |
|---|---|---|
| Tier 1 – Critical | Essential service, highly sensitive data, deep access, hard to replace, or wide impact | Deep pre-engagement due diligence; security/privacy/legal assessments; detailed contract review; audit/assurance rights; continuous or quarterly monitoring; recovery testing and exit plan; executive reporting |
| Tier 2 – High | Important service, processes sensitive data or significant connectivity; replaceable but takes time | Full due diligence; key control checks; security, incident, dependency, and termination clauses; periodic review at least per organization-defined cycle; action and KRI tracking |
| Tier 3 – Medium | Supports operations with more limited impact, viable alternatives exist | Risk-based standard due diligence; appropriate control verification; basic security clauses; periodic review or upon material change |
| Tier 4 – Low | Low-impact service, no sensitive data processing, and no significant access | Minimum checks on legal entity, contract, basic security, and conflicts of interest; event-driven or appropriate cycle review |

Specific frequencies must be defined in policy and adjusted based on changes, incidents, monitoring outcomes, or legal requirements. The table above is a reference model and does not replace mandatory obligations or industry regulations.

## 9. Criticality classification process

A process can be implemented in eight steps:

### Step 1: Identify the relationship and service

Record legal entity, service/product, consuming unit, contract scope, term, and known subcontractors. Classify at the service level when one vendor supplies multiple services with different characteristics.

### Step 2: Gather information from business units

Determine supported objectives, service criticality, disruption impact, tolerance time, and alternatives. Require the business owner to confirm the information.

### Step 3: Identify data and access rights

Clarify data types, volume, processing locations, access rights, system connections, privileged accounts, and processing performed on the organization's behalf.

### Step 4: Assess dependencies and substitutability

Examine subcontractors, shared platforms, concentration level, data migration time, vendor switching feasibility, and business continuity plans.

### Step 5: Score and apply overrides

Score each criterion against the approved scale, calculate the total score if using a quantitative model, and check tier escalation triggers. Record rationale and confidence level.

### Step 6: Cross-functional review

Procurement, business owner, Information Security, Privacy, Legal, Compliance, IT/Architecture, and Risk/GRC participate as relevant. Disagreements on tier must be documented and resolved per authority.

### Step 7: Approve and register

The authorized approver confirms the tier, rationale, scope, governance requirements, and next review date. Save the result in the third-party inventory and link to the risk register.

### Step 8: Review on schedule and upon events

Reassess when service, data, access, subcontractors, organizational structure, or dependency levels change; also review on the defined cycle.

```mermaid
flowchart TD
    A[Register vendor and service] --> B[Gather business information]
    B --> C[Identify data, access, and connectivity]
    C --> D[Assess dependencies and substitutability]
    D --> E[Score criticality]
    E --> F[Check tier escalation triggers]
    F --> G[Cross-functional review]
    G --> H[Approve and record in inventory]
    H --> I[Apply due diligence/monitoring by tier]
    I --> J[Periodic or change-driven review]
    J --> E
```

## 10. Timing of classification and reclassification

Classification should occur early enough to influence selection and relationship design, rather than waiting until the contract is signed and data has been transferred.

### Before engagement

Perform preliminary classification during intake/procurement to determine required due diligence. If information is incomplete, assign a conservative interim tier and require supplementary data before granting access or putting the service into operation.

### Before going live

Reconfirm the tier based on final architecture, data flows, access rights, final contract, and actual subcontractors. If scope changed from the initial proposal, reassess.

### During the engagement

Review on schedule and upon events. Common triggers:

- The third party begins processing more sensitive data types or larger volumes.
- The service is adopted by additional BUs or becomes a dependency for a critical process.
- The third party receives new access rights or deeper integration.
- Changes in subcontractors, processing locations, or service architecture.
- Incidents, breaches, audit findings, or significant performance degradation occur.
- Vendor changes ownership, financial standing, or operational capacity.
- Legal, regulatory, or contractual changes increase obligations.

### Upon relationship termination

Confirm the service has stopped, access is revoked, data is returned or deleted per agreement, assets and credentials are handled, and dependencies are transitioned. Historical tiers must be retained for traceability, while relationship status changes to inactive/terminated.

## 11. Classifying subcontractors and fourth parties

Risk does not stop at the directly contracted vendor. A third party may use subcontractors, platforms, or other infrastructure providers to deliver the service. This is the third-party/fourth-party supply chain.

During assessment, ask:

- Which subcontractors does the vendor use for the in-scope service?
- Do subcontractors process data, store data, or access systems?
- Can subcontractors be changed without notice or approval?
- Are there rights to inspect or receive evidence of subcontractor controls?
- How could an incident at a subcontractor affect the primary service?
- Is there concentrated dependency on a platform or infrastructure at a deeper tier?

Not every vendor at every tier needs classification at the same level of granularity. Assessment depth should match potential impact on the organization's services and data. For Tier 1 and Tier 2, the organization must be able to identify and oversee critical subcontractors and hold rights to notification on material changes.

## 12. Linking tiers to pre-engagement due diligence

Tier determines due diligence depth. Depending on policy, content areas may include:

| Due diligence area | Tier 1 – Critical | Tier 2 – High | Tier 3 – Medium | Tier 4 – Low |
|---|---|---|---|---|
| Entity & ownership verification | Full, deep verification | Full | Basic | Basic |
| Information security | Deep assessment, control evidence, and appropriate testing | Full assessment of key controls | Scoped questionnaire and evidence | Appropriate minimal check |
| Privacy / data | Detailed assessment of processing role, data flows, locations, and safeguards | Assessment when personal/sensitive data exists | Per data scope | Only if relevant data processing occurs |
| Business continuity / DR | Assess BCP/DR, test results, and dependencies | Assess plans and appropriate evidence | Review basic recovery capability | Per dependency level |
| Subcontractors | Map and assess critical parties | Identify relevant subcontractors | Identify if processing data/access | As relevant |
| Financial & operational | Assess service sustainability and dependencies | Appropriate assessment | Basic check | As needed |
| Legal / contractual | Detailed clause review and audit rights | Key clause review | Appropriate standard clauses | Basic clauses |

Due diligence must rely on commensurate evidence. A certificate or assurance report can support evaluation but does not automatically prove every in-scope system, location, service, and subcontractor is covered.

## 13. Linking tiers to contracts and controls

Criticality should drive contract content and control requirements. Depending on the service, the contract may need to specify:

- Service scope, SLAs, and availability/recovery targets.
- Security, encryption, identity management, and data segregation requirements.
- Access rights, remote support, and privileged account management.
- Incident notification, investigation coordination, and evidence preservation.
- Notification of changes to critical subcontractors, locations, or architecture.
- Inspection rights, receiving assurance reports, and remediating findings.
- Data retention, return, deletion, and termination confirmation obligations.
- Business continuity, recovery, and exit plan support.
- Termination rights or remedies when the vendor fails to meet requirements.

A tier does not create legal terms by itself. Legal/Procurement must translate governance requirements into contract clauses aligned with relationship type and applicable law.

## 14. Linking tiers to lifecycle monitoring

Once service usage begins, the organization must maintain monitoring aligned with tier and actual risk.

| Monitoring activity | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|---|---|---|---|
| Risk profile review | Continuous by trigger and frequent periodic | Periodic per policy | Appropriate periodic | Event-driven or longer cycle |
| Security assessment | Deep evidence, planned testing | Key control review | Standard review | Upon changes or risk signals |
| Incident & SLA tracking | Close monitoring, rapid escalation | Periodic and event-driven | Per service reports | Per contract and events |
| Subcontractor review | Track changes and critical dependencies | Review relevant parties | Per processing scope | As issues arise |
| BCP/DR testing | Review results and participate in tests as needed | Review test evidence | Review recovery capability | Per dependency level |
| Exit planning | Detailed and tested plan | Appropriate plan | Basic transition option | Standard termination process |

Specific cadences must be defined by the organization. Major incidents, access changes, data changes, or service degradation can trigger immediate review without waiting for the scheduled cycle.

## 15. Example vendor classification

An organization uses four third-party services. The table below illustrates classification based on role and dependency:

| Third-party service | Characteristics | Illustrative tier | Rationale |
|---|---|---|---|
| Cloud platform running transaction app | Stores customer data, production environment, multi-BU dependency, hard to migrate quickly | Tier 1 – Critical | Major impact if disrupted or compromised; concentrated dependency |
| Payroll processor | Processes HR and bank account data, periodic processing deadlines, switchable but takes time | Tier 2 – High | Sensitive data and operational obligations, but narrower service scope |
| Marketing email service | Processes limited contact lists, can switch to another vendor | Tier 3 – Medium | Involves data and business impact but relatively easy to replace |
| Office supplies vendor | No system access, no sensitive data processing, easy to replace | Tier 4 – Low | Low information security dependency and impact |

These are illustrative results. If the marketing email service processes large volumes of sensitive personal data or has deep access, its tier may need escalation. If the payroll processor is a sole vendor and disruption would prevent meeting critical obligations, escalation triggers must be reviewed.

## 16. Example service scoring

An organization engages an identity management service to authenticate employees and administrators across multiple systems. The service has direct connectivity, processes identity data, and is difficult to replace in the short term.

| Criterion | Weight | Score 0–4 | Weighted score |
|---|---:|---:|---:|
| Operational impact | 25% | 4 | 25.00 |
| Data / privacy | 20% | 3 | 15.00 |
| Access / connectivity | 15% | 4 | 15.00 |
| Substitutability | 15% | 3 | 11.25 |
| Dependency / concentration | 10% | 4 | 10.00 |
| Obligations | 10% | 2 | 5.00 |
| Geography / recovery | 5% | 3 | 3.75 |
| **Total** | **100%** |  | **85.00** |

A score of 85 falls under Tier 1 per the illustrative thresholds. Beyond the score, the service triggers escalation criteria for deep access and multi-system dependency. Therefore, the organization must apply critical-level due diligence and monitoring while assessing service-specific risks.

## 17. Records and evidence to retain

To ensure classification can be audited and updated, records must capture:

- Vendor ID, service ID, and consuming units.
- Service description, contract scope, and effective date.
- Owning BU and business owner.
- Data types, data flows, processing locations, and access rights.
- List of dependent systems, processes, and services.
- Evaluation results per criterion, weights, total score, and tier.
- Tier escalation triggers reviewed and outcomes applied.
- Assumptions, missing data, confidence level, and exception rationale.
- Review comments from Security, Privacy, Legal, Compliance, Procurement, and Risk/GRC where appropriate.
- Approver, classification date, and next review date.
- Due diligence evidence, contracts, architecture diagrams, control reports, and test results.
- Tier change history, rationale, and confirming party.

Information about architecture, data, access, and vendors can be sensitive. Records must be classified, access-restricted, stored in an approved repository, and cross-referenced to avoid unsynchronized copies.

## 18. Third-party portfolio management metrics

Organizations can track metrics to assess classification quality and portfolio control:

| Metric | Measurement | Meaning |
|---|---|---|
| Classified vendor rate | Active relationships with assigned tier / total in-scope relationships | Measures program coverage |
| Valid Tier 1/2 due diligence rate | Tier 1/2 relationships with valid due diligence files / total Tier 1/2 relationships | Measures critical due diligence quality |
| Overdue assessments | Number of relationships due but not yet reassessed | Detects stale records |
| Confirmed classification rate | Records confirmed by business owner and approver / total records | Measures accountability and reliability |
| Tier changes | Number of relationships upgraded/downgraded in period | Reflects changes in service, data, or dependency |
| Vendor concentration | Share of services/BUs dependent on a common vendor or platform | Identifies concentration points |
| Tier 1 exit plan rate | Tier 1 relationships with reviewed exit plans / total Tier 1 relationships | Assesses substitutability and continuity |
| Incidents by tier | Incident count and impact by tier | Helps calibrate criteria and monitoring |

Keeping Tier 1 counts low should not be a target if it leads to unjustified downgrades. The goal of classification is to accurately reflect criticality and enable commensurate controls.

## 19. Roles and responsibilities

| Role | Typical responsibility |
|---|---|
| Business / service owner | Describe business need, service, impact, and dependency; confirm tier |
| Procurement / vendor management | Register vendor, coordinate intake, contracts, and relationship inventory |
| Information Security | Assess access rights, data, security controls, and security evidence |
| Privacy / Data Protection | Review personal data, processing roles, data flows, and privacy obligations |
| Legal / Compliance | Assess legal, regulatory, contractual obligations, and industry requirements |
| IT / Architecture / Operations | Provide architecture, integrations, dependencies, resilience, and alternatives |
| Risk / GRC | Maintain methodology, criteria, weights, thresholds, and consistency checks |
| Finance | Support financial impact and vendor financial viability assessment as needed |
| Approver / risk authority | Approve tiers or exceptions per delegated authority |
| Internal Audit | Independently assess design and effectiveness of the third-party governance program |

The business owner must confirm the service's importance to operations. Specialist functions provide perspectives on data, security, legal, and dependencies. Risk/GRC governs methodology and provides challenge, but does not replace the service-owning unit's accountability.

## 20. Common pitfalls

- **Classifying by contract value:** ignoring dependencies, data, access, and disruption impact.
- **Classifying only by vendor name:** failing to distinguish different services supplied by the same legal entity.
- **Confusing criticality with risk rating:** treating a critical vendor as necessarily high risk or vice versa.
- **Scoring without definitions:** BUs interpret scales differently, yielding incomparable results.
- **No tier escalation triggers:** an average score obscures a single factor with severe consequences.
- **Ignoring subcontractors:** lacking visibility into deeper tiers of the supply chain.
- **Overlooking substitutability:** underestimating sole-source vendors or long transition timelines.
- **Failing to reclassify upon change:** stale tiers fail to reflect new data, access, or services.
- **Applying identical due diligence to all tiers:** wasting resources or conducting insufficient checks.
- **Treating certificates as sufficient evidence:** failing to check scope, expiration, exceptions, and covered services.
- **Missing owners and review dates:** classification results are not maintained.
- **No link to contracts and monitoring:** tiers drive no change in practical governance.

## 21. Alignment with frameworks and standards

Frameworks and standards support criticality determination, dependency analysis, and third-party governance measures. Organizations must map applicable versions and obligations for their industry.

- **ISO/IEC 27001** requires organizations to determine context, assess and treat information security risks, and control relevant supplier relationships within the management system scope.
- **ISO/IEC 27002** provides guidance on information security in supplier relationships and ICT service management; requirements must be applied according to context and risk.
- **ISO/IEC 27036** provides guidance on information security in supplier relationships; it can support designing classification, due diligence, contracting, and monitoring processes.
- **NIST Cybersecurity Framework 2.0** supports supply chain risk governance and defining roles, policies, dependencies, and monitoring activities.
- **NIST SP 800-161** provides guidance on cybersecurity supply chain risk management for systems and services; it can support vendor classification and prioritizing due diligence by criticality.
- **COBIT** helps align governance objectives, accountability, and vendor oversight with enterprise goals.

Reference documents do not mandate a single tier scale or weight set suitable for all organizations. Criteria and governance levels must be established based on the organization's context, obligations, and risk tolerance.

## Conclusion

Criticality classification enables an organization to understand which third parties create significant dependencies for operations, data, systems, and obligations. Results must be based on actual services, disruption impact, data sensitivity, access rights, substitutability, concentrated dependencies, and legal/contractual requirements.

A sound classification model features clear criteria and scales, escalation rules for special cases, confirmation accountabilities, and reclassification schedules. Tiers must drive commensurate due diligence, clauses, monitoring, and exit plans. When linked to the risk register and evidence, classification helps the organization focus resources on high-impact relationships and maintain third-party risk governance across the entire engagement lifecycle.
