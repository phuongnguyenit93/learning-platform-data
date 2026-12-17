# Audit Universe

Internal audit needs a complete view of the activities, systems, processes, and relationships that can generate risk for the organization. If planning relies solely on ad hoc audit requests or system lists supplied by individual units, the audit function may miss material areas, shared dependencies, or recent changes in the operating model.

The **audit universe** is a structured collection of objects, domains, or units that may be examined in internal audit activities. The audit universe provides a coverage framework for internal audit to define auditable scope, assess risk, plan engagements, track coverage, and adjust priorities when context changes.

In information security risk governance, the audit universe may cover information security governance, identity and access management, infrastructure operations, data protection, vendor management, incident response, business continuity, change management, software development, and critical digital services. Building the audit universe must reflect the entity's strategy, objectives, organizational structure, and actual dependencies.

## 1. What is the audit universe?

The audit universe is a structured catalog of auditable objects defined clearly enough to assess risk and consider for inclusion in the audit plan. An object may be an organizational unit, process, function, information system, program, project, location, vendor, service, or a cross-cutting theme spanning multiple units.

For example, in a digital services enterprise, the audit universe may contain:

- Information security governance and strategy.
- Asset management, data classification, and access rights.
- Software development, testing, and deployment.
- Network, server, cloud platform, and database operations.
- Vulnerability, patch, and secure configuration management.
- Information security monitoring and incident response.
- Backup, recovery, and service continuity.
- Third-party and service provider risk management.
- Personal data protection and compliance obligation fulfillment.
- Change, release, and configuration management.

The audit universe does not necessarily have to list every individual technical asset. It needs a level of granularity sufficient for planning and assigning audit engagements. For instance, thousands of servers may be grouped by service, platform, owner, or criticality; a shared identity service may need to be a separate object because it affects many processes.

## 2. Purpose and value of the audit universe

The audit universe helps internal audit apply a comprehensive and consistent approach when deciding what to audit, when, and to what depth.

Key purposes include:

1. **Defining auditable scope:** clarifying which activities, processes, systems, and relationships fall within internal audit's responsibility.
2. **Supporting risk assessment:** creating an input catalog to identify high-risk, emerging, or significantly changed areas.
3. **Risk-based audit planning:** supporting selection of audit topics, timing, scope, and resources.
4. **Tracking coverage:** identifying areas not audited for a long period or lacking appropriate independent assurance.
5. **Identifying gaps:** detecting important activities, vendors, data, or dependencies not yet included in the plan.
6. **Adapting to change:** updating as the organization expands, restructures, adopts new technologies, or faces new risks.
7. **Communicating with leadership and governing bodies:** explaining the rationale behind plan selection, covered areas, and remaining limitations.

The audit universe is a planning support tool. Including an object in the catalog does not guarantee it will be audited in the current year; not selecting it does not mean the object carries no risk.

## 3. Distinguishing the audit universe from other governance inventories

The audit universe relates to several organizational inventories but has its own purpose and organization.

| Inventory | Primary question | Example content |
|---|---|---|
| Audit universe | Which areas can be audited? | Processes, functions, systems, projects, vendors |
| Risk register | Which risks may affect objectives and how are they managed? | Risk scenarios, likelihood, impact, owners, treatment measures |
| Asset inventory | Which assets does the organization own or use? | Servers, applications, data, devices, accounts, licenses |
| Process inventory | Which business processes are being performed? | Payments, recruiting, customer support, change management |
| Compliance obligations register | Which obligations must the organization meet? | Laws, regulations, contracts, customer requirements, standards |
| Control inventory | Which controls are designed and operated? | MFA, change approvals, backups, monitoring, access reviews |
| Audit plan | Which objects will be audited in a specific period? | Audit topics, objectives, scope, schedule, and resources |

One audit universe object may link to multiple risks, assets, processes, obligations, and controls. Conversely, one risk may affect multiple audit objects. Therefore, the audit universe should not be replaced by the risk register or asset inventory.

For example, "identity and access management" may be an object in the audit universe. This object links to risks such as excessive privileges, unrevoked accounts, incomplete MFA coverage, and privileged account abuse; links to assets such as the IAM system, user directory, and applications; and links to controls such as access provisioning approvals and periodic access reviews.

## 4. Principles for building the audit universe

The audit universe must be useful for audit decisions and maintainable over time. Key principles include:

### 4.1. Cover organizational objectives and activities

The catalog should reflect strategy, business model, services, support functions, obligations, and stakeholders. It should not focus solely on department org charts or technology systems.

### 4.2. Base on risk and materiality

Objects should be evaluated based on potential impact on objectives, data sensitivity, service criticality, dependency levels, and change. A small system that is a mandatory dependency for many services may warrant high priority.

### 4.3. Maintain consistent structure and granularity

Objects should be grouped according to clear criteria. Avoid mixing objects at wildly different levels—such as one item being "information technology" and another being a single server—without a clear hierarchy rule.

### 4.4. Avoid duplication and gaps

An activity may involve multiple units, so boundaries must be defined to prevent duplicate audits or omissions. For cross-cutting processes, document inputs, outputs, participating units, and the overall owner.

### 4.5. Maintain internal audit independence

Internal audit may consult information and receive input from leadership, risk management, compliance, information security, and business units. However, internal audit must retain independent authority to assess scope, risks, and audit priorities in accordance with its function and approved charter. Participating in catalog construction does not mean internal audit assumes risk management or control design/operation responsibilities on behalf of executive management.

### 4.6. Keep updatable and traceable

Each object needs an identifier, description, information owner, update date, and related links. Change history helps explain why an object was added, merged, split, or removed from the catalog.

## 5. Ways to structure the audit universe

No single structure fits every organization. Multiple perspectives may be combined, provided audit objects and boundaries remain clear.

### 5.1. By organizational unit

Partition by department, business unit, subsidiary, branch, or location. This aligns easily with the org chart and management owners.

Examples: Technology Division, Operations Division, Business Division, HR Department, Finance Department, Data Center, and subsidiaries.

A limitation of this approach is that a process may cross multiple units. Auditing strictly by department may miss risks at handoff points or cross-functional responsibilities.

### 5.2. By business process

Partition by the chain of activities creating products or services—such as customer onboarding, authentication, transaction processing, settlement, support, and reconciliation.

This helps examine end-to-end flows, segregation of duties, control points, and inter-unit dependencies. The overall process owner and supporting systems must be identified.

### 5.3. By function and risk theme

Partition by governance domains such as access management, data protection, vulnerability management, incident response, business continuity, vendor management, and change governance.

This suits thematic audits or deep-dive information security audits, though overlap must be managed when a theme spans many processes.

### 5.4. By system and technology platform

Partition by applications, infrastructure, cloud platforms, networks, databases, identity systems, monitoring platforms, and shared services.

This is useful when evaluating architecture and technical controls. Systems must be linked to business services and processes to avoid prioritizing purely by technology footprint.

### 5.5. By program, project, and major change

Digital transformation programs, data migrations, ERP implementations, system consolidations, or vendor transitions may be included in the audit universe during execution and post-deployment stabilization.

### 5.6. By third parties and supply chain

Cloud providers, data centers, SOCs, payment processors, data hosting providers, SaaS applications, and data processors may be audit objects or audit topics. Scope must consider access rights, contracts, assurance reports, shared responsibilities, and contractual audit rights.

## 6. Hierarchical structure and object boundaries

An audit universe often has multiple tiers connecting strategic categories to specific engagement scopes.

Example structure:

```text
Audit universe
├── Governance and oversight
│   ├── Information security risk governance
│   ├── Policies and accountability delegation
│   └── Leadership oversight
├── Business processes and services
│   ├── Customer onboarding and authentication
│   ├── Transaction processing
│   └── Customer support and care
├── Technology and data
│   ├── Identity and access management
│   ├── Cloud infrastructure and network
│   └── Data protection and databases
└── Third parties and resilience
    ├── Critical service providers
    ├── Incident response
    └── Backup and recovery
```

To make boundaries clear, each object should describe:

- Primary objective or function.
- Processes, systems, locations, or stakeholders in scope.
- Content excluded or belonging to other objects.
- Business owner or information point of contact.
- Key upstream and downstream dependencies.
- Related risks, obligations, and controls.
- Other audit universe objects that may overlap or intersect.

For example, the "privileged access management" object may cover requesting, approving, provisioning, using, monitoring, reviewing, and revoking access on production systems. If an audit is limited only to MFA configuration, it must explicitly note that other aspects are out of scope so readers understand the assurance boundary.

## 7. Information sources for building the audit universe

The catalog should be synthesized from multiple sources rather than relying on a single org chart or system list.

| Information source | Extractable information | Value for audit universe |
|---|---|---|
| Strategy and objectives | Business priorities, growth plans, critical services | Identifies strategically impactful domains |
| Org chart and functional structure | Units, responsibilities, reporting relationships | Identifies owners and management spans |
| Process catalog | End-to-end processes, handoff points, support processes | Identifies process-based objects |
| Asset and system inventory | Applications, data, infrastructure, owners, and classification | Identifies technology objects and dependencies |
| Risk Register | Inherent/residual risks, trends, treatment plans | Identifies risk topics requiring audit |
| Compliance obligations | Laws, regulations, contracts, and commitments | Identifies areas with mandatory obligations |
| BIA and BCP/DR | Critical services, RTO/RPO, recovery dependencies | Identifies areas with major operational continuity impact |
| Vendor inventory | Outsourced services, criticality, data locations | Identifies third-party objects and concentration risk |
| Incident and breach reports | Incidents, near misses, losses, and trends | Identifies areas with actual operational issues |
| Prior audit reports | Findings, recommendations, recurring weaknesses | Identifies objects needing re-audit or follow-up |
| Risk management line assessments | Self-assessments, KRIs, exceptions, control failures | Adds perspective on risk and control effectiveness |
| Changes and projects | System transformations, vendor changes, mergers | Identifies new or significantly changed objects |

Information sources must be checked for currency, scope, and ownership. For example, the asset inventory may not reflect SaaS apps independently procured by business units; the org chart may not fully capture outsourced operational responsibilities. Gaps must be documented and verified with relevant units.

## 8. Process for building the audit universe

### Step 1: Define objectives, scope, and authority

Clarify the organizational scope, legal entities, subsidiaries, locations, services, and activity types internal audit is responsible for reviewing. Cross-check against the internal audit charter, governing body mandates, and operating model.

### Step 2: Gather information sources

Collect strategy, org charts, process catalogs, assets, systems, vendors, obligations, risk registers, incident reports, and prior audit results. Record sources, timestamps, and reliability levels.

### Step 3: Categorize auditable areas

Group information into objects with clear objectives and boundaries. Categorize by unit, process, function, system, program, or third party. Choose a structure aligned with the audit department's planning approach.

### Step 4: Define boundaries and granularity

Describe inclusions, exclusions, inputs/outputs, systems, and involved units. Check granularity to ensure objects can be risk-assessed and translated into an engagement with specific objectives.

### Step 5: Link to risks, objectives, and obligations

Map each object to related risks, strategic objectives, obligations, and controls. Linking helps evaluate impact if the object fails or controls break down.

### Step 6: Identify owners and dependencies

Record the accountable business unit, technical contact, vendors, and related objects. Clarify shared dependencies, concentration points, and cross-functional relationships.

### Step 7: Check for overlaps and gaps

Compare objects to detect overlapping scope or uncovered activities. For cross-cutting themes, determine how to divide responsibilities and boundaries across engagements.

### Step 8: Validate information with stakeholders

Engage with unit leaders, process owners, risk management, compliance, information security, and vendor management to verify descriptions and data. Validating information does not transfer independent scope decision-making to the auditee.

### Step 9: Approve structure and manage versions

Submit to the appropriate authority for review per the governance model. Record version, effective date, updater, rationale for additions/merges/splits, and change history. Define data maintenance responsibility.

### Step 10: Assess risk and link to the audit plan

Once the catalog is established, assess each object's risk to support prioritization. Select audits based on risk, resources, mandatory requirements, and existing assurance from other sources.

## 9. Risk assessment of audit objects

The audit universe serves as input for audit risk assessment. The goal is to determine which objects need auditing first, which scopes require greater depth, and what timing is appropriate.

Factors commonly considered:

| Factor | Guiding questions |
|---|---|
| Strategic criticality | Does the object support critical objectives or services? |
| Risk exposure | Are inherent or residual risks high? |
| Potential impact | If it fails, how severe is the impact on data, customers, finances, compliance, or operations? |
| Recent changes | Have there been changes in technology, staff, vendors, processes, or business model? |
| Incidents and findings | Have there been incidents, near misses, breaches, or recurring findings? |
| Complexity | Does the object involve many dependencies, integrations, or third parties? |
| Control effectiveness | Is there evidence of weak controls, exceptions, or failures? |
| Legal/contractual requirements | Are there mandatory assessment periods, reports, or obligations? |
| Time since last audit | Has it been long unaudited, or have major changes occurred since the last audit? |
| Assurance from other sources | Is there reliable independent evaluation from another assurance line? |
| Auditability | Are appropriate data, skills, access rights, and resources available? |

Time elapsed since the last audit should not be the sole ranking criterion. A new object may never have been audited yet carry high risk; a recently audited object may still warrant re-examination if major changes or a serious incident occurred.

### 9.1. Illustrative scoring model

Organizations may use qualitative or semi-quantitative scales. For example, each factor is scored from 1 to 5 and approved weights are applied.

| Factor | Illustrative weight |
|---|---:|
| Strategic and service criticality | 20% |
| Risk and potential impact | 25% |
| Changes, incidents, and findings | 20% |
| Complexity and third-party dependencies | 15% |
| Recent audit/assurance coverage | 10% |
| Legal and contractual obligations | 10% |

The composite score may be calculated as:

\[
\text{Priority score} = \sum_{i=1}^{n}(\text{factor score}_i \times \text{weight}_i)
\]

This is only an illustrative design. Weights and scales must fit the organization's appetite, objectives, and governance model. Composite scores do not replace professional judgment; override conditions are needed for severe incidents, material changes, or mandatory legal requirements.

### 9.2. Using qualitative assessment

If data is insufficient for numerical scoring, objects may be rated high, medium, or low using predefined criteria. Rationale, data sources, assumptions, and assessors must be documented. Avoid producing numbers that appear precise when input information does not support them.

## 10. From the audit universe to the internal audit plan

The audit universe provides the set of objects to consider; the audit plan selects specific engagements for a given period. Conversion requires balancing risk, resources, specialist competence, timing, mandatory requirements, and existing assurance.

The planning process typically includes:

1. Assessing risk across objects in the audit universe.
2. Identifying priority areas and emerging changes.
3. Reviewing requirements from the governing body, laws, regulators, and contracts.
4. Evaluating existing coverage from prior audits, risk management, compliance, testing, and external assurance.
5. Defining objectives, scope, timeline, and resources for each engagement.
6. Balancing audit team capacity, technical specialists, and budget.
7. Submitting the plan to the authorized body for approval per governance.
8. Updating the plan when new risks or material changes arise.

The audit plan must be flexible enough to respond to unexpected incidents or changes. If a serious data incident or critical vendor disruption occurs, internal audit may need to reprioritize and reallocate resources through the approval workflow.

## 11. Audit coverage and gaps

Coverage indicates the extent to which objects in the audit universe have been audited or assured by appropriate sources. Measuring coverage helps identify unexamined objects, though it should not merely count the number of audits.

For instance, an access management audit might cover multiple systems but test only user provisioning, omitting privileged accounts or vendor access. Actual scope and objectives must be examined before marking an object as covered.

Aspects to track:

- Objects audited within a defined cycle or timeframe.
- Portions of scope tested versus portions unexamined.
- Results and significant findings.
- Open recommendations and remediation deadlines.
- Assurance from management lines, compliance, independent testing, or external parties.
- Reliability and independence of other assurance sources.
- Changes occurring since the last audit.

Management self-assessments should not be treated as equivalent to an independent audit. Work by other assurance providers may be relied upon if their competence, scope, objectivity, and methodological quality are evaluated; final responsibility for internal audit conclusions remains with internal audit.

## 12. Audit universe in information security risk governance

In the SECURITY_GOVERNANCE_RISK module, the audit universe should span governance activities as well as technical, operational, third-party, and compliance controls.

| Object group | Example audit areas | Risks to examine |
|---|---|---|
| Information security governance | Strategy, policies, roles, risk appetite | Unclear accountability, appetite not translated into operational limits |
| Risk management | Identification, assessment, treatment, residual risk tracking | Incomplete Risk Register, inconsistent assessments, threshold-breaching risks not escalated |
| Asset and data management | Inventory, classification, ownership, data lifecycle | Unmanaged assets, unidentified sensitive data |
| Identity and access | Provisioning, MFA, privileged rights, account revocation | Excessive rights, accounts persisting after offboarding |
| Architecture and infrastructure | Network, servers, cloud, baseline configurations | Single points of failure, shared failure domains, insecure configurations |
| Development and change | SDLC, testing, approvals, deployment | Vulnerabilities pushed to production, unauthorized changes |
| Vulnerability management | Scanning, triage, patching, exceptions | Critical vulnerabilities remaining overdue |
| Monitoring and response | SOC, logs, detection, investigation, handling | Incidents undetected or slow response |
| Backup and recovery | Backup, restore tests, BCP/DR | Unrecoverable backups or shared dependencies |
| Vendors | SaaS, cloud, data centers, data processing | Concentration dependency, insufficient audit rights, third-party incidents |
| Compliance and privacy | Legal/contractual obligations, personal data processing | Non-compliance, lack of evidence, late notifications |
| Personnel and awareness | Training, onboarding, offboarding, segregation of duties | Capability gaps, conflicting privileges, unrevoked accounts |

### 12.1. Cross-unit objects

Areas such as identity management, data, vendors, and incident response may span multiple departments. When adding them to the audit universe, decide whether to audit them as cross-cutting themes or split them into unit/system objects. The decision should rest on audit objectives and the ability to form an overall conclusion.

For example, a vendor management audit may examine enterprise-wide policy and process, then sample critical vendors. A separate cloud vendor audit may dive deeply into data classification, shared responsibility, logs, recovery, and contract clauses.

## 13. Practical example: building an audit universe for a digital services enterprise

An enterprise operates customer applications, a payment gateway, and a support platform. Infrastructure runs in the cloud; authentication uses a centralized identity service; customer data is processed by several vendors.

### 13.1. Initial catalog

| Code | Audit object | Primary scope | Information owner |
|---|---|---|---|
| AU-01 | Information security governance | Policies, roles, reporting, risk appetite | Executive Management / CISO |
| AU-02 | Identity and access management | IAM, MFA, privileged access, access revocation | IAM / IT Operations |
| AU-03 | Software development and deployment | SDLC, CI/CD, testing, change approvals | Engineering |
| AU-04 | Cloud platform operations | Cloud accounts, network, configuration, monitoring | Cloud Operations |
| AU-05 | Customer data protection | Classification, encryption, sharing, retention, deletion | Data Protection / Data Owner |
| AU-06 | Payment processing | Transactions, reconciliation, partner integrations | Payment Operations |
| AU-07 | Monitoring and incident response | SOC, logs, alerts, investigation, exercises | Security Operations |
| AU-08 | Backup and recovery | Backup, restore tests, DR, key dependencies | Infrastructure / BCM |
| AU-09 | Critical vendor management | Due diligence, contracts, SLAs, monitoring | Procurement / Vendor Risk |
| AU-10 | Compliance and privacy | Obligations, impact assessments, data subject requests | Legal / Compliance / Privacy |

### 13.2. Identifying dependencies and risks

Initial assessment indicates AU-02 (IAM) is a shared dependency for customer apps, the payment gateway, support systems, and management platforms. AU-09 includes a cloud provider supporting multiple critical services. AU-05 ties to privacy obligations and customer contracts. These relationships elevate the importance of these objects even though some do not directly generate revenue.

### 13.3. Illustrative audit priorities

| Object | Risk / change | Illustrative priority | Rationale |
|---|---|---|---|
| AU-02 IAM | Shared service with privileged and vendor accounts | High | Wide blast radius if authentication or access controls fail |
| AU-05 Customer data | Personal data, multiple sharing flows and processors | High | Privacy, contractual, and reputational impact |
| AU-09 Critical vendors | Concentrated cloud dependency and outsourced services | High | Disruption and third-party concentration risk |
| AU-07 SOC / response | Need to assure incident detection and handling | High | Ability to contain incident duration and scope |
| AU-03 SDLC | Frequent releases and API changes | Medium/High | Vulnerability and uncontrolled change risk |

These priority levels are illustrative only. Internal audit must verify data, review governance mandates, and apply the approved assessment methodology. This example table should not be treated as an approved audit plan.

## 14. Maintaining and updating the audit universe

The audit universe must be updated periodically and upon trigger events. The catalog can become outdated if the organization changes faster than the review cycle.

Events triggering a review include:

- Establishing, merging, spinning off, or closing a unit.
- Launching new products, services, or business models.
- Platform migrations, data migrations, or architectural changes.
- Acquisitions, consolidations, or outsourcing of critical operations.
- Changes in vendors, contracts, locations, or dependency chains.
- Serious incidents, near misses, or compliance breaches.
- Changes in strategy, risk appetite, or legal obligations.
- Recurring audit findings or overdue critical recommendations.
- Significant changes in personnel, capabilities, or control models.

An update cycle may include:

1. Collecting changes from points of contact and governance data sources.
2. Identifying new, modified, merged, split, or retired objects.
3. Updating boundaries, owners, risks, and dependencies.
4. Reassessing priorities and impacts on the audit plan.
5. Recording history, approving, and communicating the new version.

The audit universe should not be updated only during annual planning. For rapidly changing or high-risk domains, mid-year updates and impact assessments on active plans are necessary.

## 15. Audit universe data governance

For the catalog to remain usable long-term, accountable owners and consistent data structures must be defined.

An audit universe record may include:

| Field | Description |
|---|---|
| Audit Object ID | Unique identifier |
| Object name | Short, clear, and stable name |
| Group / tier | Unit, process, function, system, project, or third party |
| Description and objective | Function, goals, and reason the object exists |
| Scope included | Processes, systems, data, locations, and stakeholders |
| Scope excluded | Content belonging to other objects or out of scope |
| Business owner | Person accountable for operations |
| Technical contact | Person providing system or control information |
| Related risks | Risk IDs or primary risk categories |
| Related obligations | Applicable regulations, contracts, or commitments |
| Dependencies | Upstream/downstream objects, vendors, and shared services |
| Criticality level | Classification or materiality criteria used |
| Last audit | Date, scope, and results of the most recent audit |
| Other assurance | Source, scope, and reliability of other assurance |
| Priority level | Audit risk score or rating |
| Status | Active, new, changed, paused, or retired |
| Verification / update date | Timestamp and person confirming the information |
| Version / history | Changes and rationale for adjustments |

### 15.1. Identifiers and linkage

Object IDs should remain stable across periods to track audit history. When an object is split into multiple parts, new IDs can be created with links retained to the prior object. When merging objects, retain source relationships to trace previous reports.

### 15.2. Data owners and confirmation

Internal audit may manage the structure and versioning of the audit universe, while details on processes, systems, and vendors require confirmation from points of contact. A unit confirming information does not grant that unit the authority to remove an object from internal audit's review scope.

## 16. Roles and responsibilities

| Role | Typical responsibilities |
|---|---|
| Board / Audit Committee | Oversee internal audit function, review the plan and material coverage limitations per governance model |
| Chief Audit Executive (CAE) | Accountable for approach, audit universe structure, risk assessment, and plan proposal |
| Internal audit team | Gather information, build catalog, assess risk, update scope, and execute audits |
| Executive management | Provide strategy, change, and risk information, and support resource access |
| Process / system owners | Confirm descriptions, scope, dependencies, and supply relevant data |
| Risk management / compliance | Share risk register, obligations, KRIs, exceptions, and monitoring results |
| Information security | Provide architecture, assets, incidents, controls, and technical assessments |
| Vendor management | Provide vendor catalog, criticality, contracts, and third-party assurance info |
| External audit / other assurance providers | Share appropriate scope and results to coordinate and avoid unnecessary duplication |

The CAE must ensure the plan and risk assessment are not unduly influenced by auditees. Executive management may suggest areas for review and supply data, but internal audit's independent assessment and reporting authority must be protected under the charter and governance model.

## 17. Metrics for monitoring audit universe quality

Metrics that help evaluate catalog completeness and currency include:

- Percentage of objects with confirmed owners and scope.
- Percentage of objects reviewed within the defined cycle.
- Number of newly emerging objects not yet risk-assessed.
- Number of objects with overlapping boundaries or unclear accountability.
- Percentage of critical objects linked to the Risk Register and relevant obligations.
- Percentage of objects with clear last-audit and coverage status.
- Number of organizational/technological changes not yet reflected in the audit universe.
- Percentage of open critical recommendations linked to respective objects.

Metrics require definitions, denominators, data sources, and frequency. Do not optimize purely for the count of audited objects while neglecting scope quality, risk level, or assurance independence.

## 18. Common pitfalls

- **Using only the org chart:** missing cross-functional processes, shared systems, and vendors.
- **Equating the audit universe with the asset inventory:** asset lists do not fully capture processes, obligations, programs, and audit themes.
- **Inconsistent granularity:** some items too broad and others too granular, making evaluation and comparison difficult.
- **Failing to define boundaries:** engagements overlap or leave accountability gaps at handoffs.
- **Prioritizing solely by time since last audit:** missing emerging risks, major changes, and recent incidents.
- **Ignoring third-party dependencies:** failing to recognize vendors or shared services with wide-ranging impact.
- **Mechanical scoring:** scoring models that fail to reflect changes, incidents, or mandatory obligations.
- **Treating self-assessments as independent audits:** failing to evaluate objectivity and quality of assurance sources.
- **Failing to perform mid-year updates:** the catalog quickly becomes stale when the organization changes.
- **Letting auditees decide independent scope:** undermining internal audit independence.
- **Failing to retain history:** making it difficult to explain why objects were added, split, merged, or removed.
- **Measuring coverage by audit count:** failing to reflect actual scope and assurance quality.

## 19. Self-check exercise

A financial services company operates a mobile app, payment system, customer data platform, and customer care service. The company recently migrated part of its infrastructure to the cloud, outsourced information security monitoring, and opened APIs for partners. Last year, internal audit examined only financial and HR processes.

Propose an initial audit universe and audit prioritization approach:

1. Identify at least eight audit objects across different categories.
2. Describe the boundaries of three high-criticality objects.
3. Identify data sources to collect for audit risk assessment.
4. State dependencies or concentration risks that could affect multiple objects.
5. Propose three priority audit topics and explain the rationale.
6. State which events would trigger a mid-year update to the audit universe.

**Suggested answer:**

- Objects may include information security governance; identity and access management; cloud operations; customer data protection; application development and deployment; payment processing; partner APIs; outsourced SOC; incident response; backup and recovery; vendor management; compliance and privacy.
- Three critical objects could be identity management, customer data processing, and cloud/SOC vendor management. Specify systems, processes, data, units, vendors, and exclusions.
- Data sources include strategy, risk register, asset inventory, architecture and data flows, BIA, contracts/SLAs, incident reports, KRIs, prior audit reports, and legal obligations.
- Concentration dependencies may include the cloud platform, identity service, SOC vendor, network links, or shared data warehouse.
- Priority topics could be privileged access management, customer data protection, and critical vendor management due to wide blast radius, sensitive data, and recent changes.
- Mid-year updates trigger on severe incidents, new API launches, vendor changes, data migrations, regulatory changes, or service restructuring.

This is an illustrative approach. Actual results must be validated against the organization's strategy, risks, scope, and governance model. Not having been audited in the prior year does not automatically make an object top priority; all factors and existing assurance must be evaluated.

## 20. Connecting the audit universe to the risk governance cycle

The audit universe helps internal audit define its reviewable scope. The catalog links to objectives, risks, obligations, assets, and controls to evaluate priority. Audit results then deliver independent assurance, gap identification, and improvement inputs back into the risk governance system.

```text
Strategy, objectives, and operating model
                    ↓
       Build the audit universe
                    ↓
  Link risks, obligations, and dependencies
                    ↓
       Audit risk assessment
                    ↓
      Develop and approve audit plan
                    ↓
       Execute internal audits
                    ↓
 Reporting, recommendations, and follow-up
                    ↓
 Update audit universe and next-period priorities
```

The audit universe provides value when it accurately reflects organizational activities and changes, defines clear boundaries, links to risks, and is maintained with reliable information. A sound catalog helps internal audit make well-founded selections, safeguard independence, and deliver a comprehensive view of areas that could affect organizational objectives.
