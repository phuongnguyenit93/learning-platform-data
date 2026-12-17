# Criticality-Based Scope

In information security risk governance, an organization must identify which units, processes, systems, data, and third-party relationships belong within governance scope. However, not every object carries the same level of impact on organizational objectives. A payment service, shared identity system, or customer data repository typically requires higher oversight and assurance than a low-impact internal tool.

**Criticality-based scope** is an approach to defining applicability scope and governance intensity based on an object's degree of impact on operations, data, obligations, and organizational objectives. This approach helps the organization focus resources where incidents carry severe consequences while maintaining baseline information security requirements across the organization.

## 1. Governance Scope and Criticality

Governance scope answers two questions:

- **Which objects are in scope?** For example: business units, processes, locations, systems, applications, data, infrastructure, personnel, vendors, and outsourced services.
- **What level of governance applies to each object?** For example: approval level, control requirements, assessment frequency, monitoring depth, evidence requirements, and reporting level.

Criticality indicates how an object contributes to or affects organizational objectives. This level does not depend solely on purchase price or asset replacement cost. A service with low build cost can still be highly critical if it authenticates users for many systems, coordinates essential operations, or stores sensitive data.

Therefore, defining criticality-based scope requires combining business, data, technical, legal, and operational dependency perspectives. Tiering helps determine appropriate governance rigor; it does not automatically eliminate an object's risks or replace specific risk assessments.

### Distinguishing Related Concepts

| Concept | Core Question | Example |
|---|---|---|
| Governance scope | Which objects and activities must follow governance mechanisms? | All systems processing customer data and vendors with access rights |
| Criticality or materiality | How critical is the object to objectives and operations? | The identity service is critical because many applications depend on it |
| Information classification | What level of protection does information require by sensitivity and usage? | Sensitive personal data is classified into a high-protection tier |
| Risk assessment | What could happen, with what likelihood and consequences? | Compromised privileged accounts could expose data |
| Control scope | Which controls apply to the identified object and risk? | Multi-factor authentication, access management, and access logging |

These concepts are interconnected but not interchangeable. A critical system may process multiple data types of varying sensitivity; sensitive data may reside across multiple systems. The organization must document those relationships to fully define scope and protection requirements.

## 2. Why Differentiate Scope by Criticality?

If every object receives the exact same level of processes and controls, the organization may over-invest in low-impact areas and under-resource critical services. Conversely, focusing exclusively on systems labeled critical while ignoring supporting components allows risk to enter through an overlooked link.

Differentiating scope by criticality helps:

- Prioritize assessment and treatment of risks capable of causing major disruption, significant loss, or breach of obligations.
- Determine management involvement and corresponding approval authorities.
- Design control requirements commensurate with impact severity and data sensitivity.
- Allocate budget, staffing, testing time, and monitoring activities in priority order.
- Identify dependent systems, vendors, and processes that must be brought into scope.
- Explain to leadership, customers, regulators, and auditors why an object is subject to a specific governance level.

The goal of SECURITY_GOVERNANCE_RISK is to help organizations identify assets, define risk appetite, assess impact, select response measures, and track residual risk. Criticality tiering provides context to execute those activities consistently, tie accountability to owners, and produce evidence for decisions.

## 3. Criteria for Determining Criticality

Do not rely on a single criterion. The organization must select criteria suited to its operations, industry, obligations, and risk appetite. Dimensions commonly examined include:

### Impact on Operations and Business Objectives

Assess the disruption if a process or service cannot operate. Consider tolerable downtime, number of affected customers or units, availability of workarounds, and impact on revenue, service commitments, or strategic objectives.

For instance, an order intake system may be critical during peak season. An internal document tool may be less critical if copies and suitable manual workarounds exist.

### Sensitivity and Value of Information

Examine the types of data collected, processed, stored, or transmitted; required confidentiality, integrity, and availability; record volume; data linkability; and consequences if data is exposed, altered, or lost.

Personal data, financial data, trade secrets, credentials, and data supporting essential operations typically demand thorough evaluation. Data classification must account for both legal requirements and contractual commitments.

### Legal, Regulatory, and Contractual Obligations

A process may be small in scale yet still fall under strict governance scope due to legal obligations, regulatory requirements, contract terms, or customer commitments. Mandatory obligations must be flagged separately and never ignored merely because an overall criticality score is low.

### Dependencies and Architectural Role

Evaluate the number and criticality of systems, processes, or units depending on the object. Identity systems, core networks, key management platforms, or backup services can broadly affect many other services even when end users do not interact with them directly.

Examine both upstream and downstream dependencies: which components the object requires to operate, and which components are affected if the object suffers an incident.

### Exposure and Susceptibility

Consider whether the object connects to the Internet, permits remote access, shares data externally, uses privileged accounts, or relies on legacy technology. Exposure can raise governance priority, though it does not determine criticality alone. Combine it with likelihood and consequences of risk scenarios.

### Recoverability and Workarounds

Assess recovery time, tolerable data loss, ability to switch to manual workflows or backup services, copy availability, and support team capacity. A system may be critical yet its practical impact reduced if a tested workaround can operate within the required timeframe.

### Impact on People, Reputation, and Partners

Examine effects on customers, employees, partners, communities, and trust in the organization. An incident can damage reputation or harm individuals' rights even when direct financial loss is modest.

### Suggested Criteria Table

| Criterion | Assessment Question | Evidence Available |
|---|---|---|
| Operations | If disrupted, which workflows stop and for how long? | BIA, SLA, business continuity plans |
| Data | Is data sensitive, high-volume, or personally identifiable? | Data inventory, processing records, information classification |
| Legal and contractual | Do mandatory obligations or commitments apply? | Contracts, obligations register, legal opinions |
| Dependencies | How many critical services depend on the object? | Architecture diagrams, data flow diagrams, dependency maps |
| Exposure | Does the object interface with the Internet or third parties? | Network diagrams, access configurations, attack surface assessments |
| Recovery | Can it recover or switch to alternatives within required time? | Exercise results, backup tests, recovery plans |
| People and reputation | Who could an incident harm, or how could it erode trust? | Impact analysis, complaints, incident records |

## 4. Criticality Tiering Model

Organizations may build their own classification tiers. The example below uses four tiers for illustration; tier names, thresholds, and requirements must be tailored to each organization's context.

| Tier | Typical Characteristics | Illustrative Examples |
|---|---|---|
| **Tier 1 – Critical** | Incident can disrupt essential operations, cause severe consequences, create broad impact, or breach critical obligations; few immediate workarounds | Core payment platform, shared identity system, essential operational database |
| **Tier 2 – High** | Incident significantly impacts a unit, customer segment, important data, or multiple services; alternatives exist but require time and resources | Customer management system, case processing platform, key partner integration service |
| **Tier 3 – Medium** | Incident causes limited impact, recoverable or replaceable within reasonable time; impact on objectives remains manageable | Application supporting one business group, internal reporting portal |
| **Tier 4 – Low** | Minor impact, narrow user base, no sensitive data processed, and simple workarounds exist | Test tool containing no real data, non-critical internal utility |

These tiers are a governance classification tool, not a universal risk scoring scale. A Tier 4 object must still comply with baseline requirements, internal policies, and applicable legal obligations. If an object processes sensitive data or faces a mandatory mandate, apply the corresponding requirements regardless of low operational tier.

### Handling Divergent Criterion Results

A system may carry medium operational impact yet process sensitive personal data. A tool may store no sensitive data yet serve as the authentication component for multiple critical systems. Therefore, do not simply average scores to downgrade criticality.

Organizations can apply one of the following principles:

- Use the criterion with the most severe consequence as the floor for the classification tier.
- Apply escalation rules when legal obligations, sensitive data, or critical dependencies exist.
- Separate service criticality, data classification, and risk level so distinct perspectives remain clear.
- Require a committee or authorized authority to resolve conflicting criteria and record rationale.

Selection rules must be predefined, applied consistently, and explainable. If using a matrix or scoring scheme, publish scoring logic, weights, thresholds, and exception conditions. Illustrative numbers should not be treated as mandatory thresholds for every organization.

## 5. Process for Defining and Maintaining Scope

### Step 1: Define Organizational Boundaries and Objectives

Clarify the units, locations, activities, services, data, and third-party relationships in assessment scope. Identify business objectives, legal obligations, contractual commitments, and service boundaries governance must support.

Boundaries must cover internal and external components affecting service delivery. For example, a customer application may depend on an identity service, cloud platform, notification vendor, and support team.

### Step 2: Build Inventory and Assign Owners

Compile inventories of processes, services, applications, infrastructure, data, devices, privileged accounts, and vendors. Link each object to its consuming unit, business owner, technical owner, and risk-accountable person.

The inventory needs stable identifiers, usage purpose, environment, location or storage place, data types, connections, and primary dependencies. If an owner has not been identified, flag that as a governance gap requiring remediation.

### Step 3: Assess Impact and Criticality Criteria

Gather evidence from business impact analyses, data classifications, architecture diagrams, contract requirements, vendor assessments, and recovery results. Evaluate each criterion against approved definitions.

Where information is incomplete, document assumptions, confidence level, and the person responsible for verification. Do not default a system to a low tier merely because impact data is lacking.

### Step 4: Tier and Scope Dependencies

Apply tiering rules to assign criticality levels. Then review supporting components, data flows, accounts, connections, and vendors that can alter incident consequences.

For shared services, evaluate aggregate impact on consuming services. A shared platform may require high governance due to broad blast radius, even if individual functions appear simple.

### Step 5: Apply Commensurate Governance Requirements

Define requirements for policies, risk assessments, change approvals, access rights, vendor management, monitoring, backups, incident response, testing, and evidence. Clearly specify baseline organization-wide requirements and tier-enhanced requirements.

Requirements must tie to control objectives and risk scenarios. Do not simply attach a "critical" label without defining specific responsibilities, activities, and evidence.

### Step 6: Approve and Document Decisions

Business owners confirm operational impact; technical owners confirm architecture and dependencies; information security or risk governance guides methodology and checks consistency. The authorized authority approves classifications per policy.

Record criteria, input data, results, rationale for upgrading or downgrading, approver, and effective date. Exceptions must include rationale, owner, compensating measures, and review deadline.

### Step 7: Monitor and Re-Assess

Review periodically according to criticality and re-assess upon material changes. Trigger events include:

- Launching, replacing, or retiring a service or system.
- Changing data types, data volume, or processing purposes.
- Integrating vendors, expanding connections, or altering access rights.
- Changing architecture, dependencies, locations, or operating environments.
- Discovering incidents, vulnerabilities, or weaknesses that alter impact.
- Changes in laws, contracts, business objectives, or recovery requirements.
- Exercise results showing fallback plans fail to meet required timeframes.

Reviews must update inventories, tiers, treatment plans, and evidence. An object may be upgraded or downgraded with justification; all changes must be approved and logged.

## 6. Tailoring Governance Intensity by Tier

Tiering only adds value when it drives clear governance requirements. The table below illustrates how requirements scale by criticality. Organizations must adapt specific frequencies and standards based on obligations, risk, and resources.

| Governance Activity | Tier 1 – Critical | Tier 2 – High | Tier 3 – Medium | Tier 4 – Low |
|---|---|---|---|---|
| Ownership and oversight | Management-level owner; periodic executive reporting | Designated owner; governance-cycle reporting | Business or technical owner | Tool manager or user group |
| Risk assessment | Detailed assessment, with independent review where appropriate | Full assessment per standard workflow | Assessment covering scope and primary risks | Risk screening and baseline verification |
| Change and release | Formal approval, testing, and rollback plan | Impact review and approval before major changes | Standard change workflow | Simplified workflow with audit trail |
| Privileged access | Tight controls, strong authentication, frequent review, and monitoring | Least privilege, strong authentication, and periodic review | Role-based provisioning and cyclical review | Need-based provisioning, revoked when unused |
| Continuity and recovery | Approved recovery objectives, frequent exercises | Recovery plans tested per impact level | Appropriate backups and recovery options | Copies or methods to rebuild data/config when needed |
| Vendors | Deep due diligence, strict clauses, and enhanced monitoring | Risk-based due diligence and periodic review | Check relevant service conditions | Confirm baseline conditions and access rights |
| Monitoring and incidents | Priority monitoring, response workflow, and rapid reporting | Risk-based monitoring, clear response contact | Log and route handling per workflow | Basic incident reporting and handling channel |
| Evidence and assurance | Full, auditable records; planned independent testing | Control evidence and cyclical review | Evidence for primary controls | Minimal evidence of owner and compliance |

This is a tiering guide, not an exhaustive control list. Legal, contractual, and baseline policy requirements still apply across all tiers. If a specific requirement is mandatory for a data type or activity, the organization must enforce it regardless of general criticality tier.

### Principles of Sound Tiering

- **An enterprise-wide baseline:** every object must have an owner, appear in an appropriate inventory, follow policy, and have an incident reporting path.
- **Scale rigor by impact:** objects with major consequences require deeper approvals, monitoring, testing, and evidence.
- **Protect by data:** data protection requirements follow data classification and processing obligations, not system tier alone.
- **Account for dependencies:** supporting components may require high governance if their failure disrupts multiple critical services.
- **Allow accountable exceptions:** exceptions must have an owner, approval, expiration, compensating measures, and closure criteria.

## 7. Practical Example: Scoping a Customer Service Platform

An organization provides an online customer service portal. The portal lets users log in, view records, submit support tickets, and receive notifications. The platform depends on a shared identity service, customer database, mail delivery service, and cloud infrastructure provider.

### Identifying Objects and Dependencies

The initial inventory covers the web portal, APIs, customer database, identity service, notification system, cloud platform, support team, and vendors. Record data flows between components and accounts holding administrative privileges.

### Assessing Criticality

| Object | Criticality Factors | Illustrative Tier |
|---|---|---|
| Customer service portal | Primary transaction channel; disruption affects many customers | Tier 1 – Critical |
| Customer database | Holds personal data and transaction history; high confidentiality and integrity needs | Tier 1 – Critical |
| Shared identity service | Many apps depend on it; compromise causes widespread impact | Tier 1 – Critical |
| Notification service | Affects message delivery; temporary alternate channels exist | Tier 2 – High |
| Internal reporting tool | Supports analytics; can tolerate brief delays | Tier 3 – Medium |
| Test environment without real data | Narrow user scope; rebuildable | Tier 4 – Low |

These tiers must be confirmed via BIA, data classification, contract requirements, and actual recovery capability. If the test environment uses a copy of real customer data, corresponding data protection requirements still apply even if the environment ranks Tier 4 for operational impact.

### Designing Governance

Service leadership is accountable for the customer portal's objectives and criticality. The data owner confirms data classification and usage requirements. The platform owner defines architecture, dependencies, and recovery plans. Information security supports risk assessment, control requirements, and monitoring. The infrastructure vendor must satisfy security clauses, incident notification, audit rights, and support obligations under contract.

For Tier 1 components, the organization requires formal change approval, privileged access controls, logging, priority monitoring, recovery testing, and periodic risk reviews. The Tier 2 notification service is evaluated on experience impact and messaging obligations; the Tier 3 reporting tool follows appropriate change and backup workflows. The Tier 4 test environment still requires control over accounts, configurations, and used data.

### Outcomes and Re-Evaluation Conditions

Tiering helps the governance team prioritize components capable of causing broad impact. However, if the vendor changes storage regions, the customer portal begins handling more sensitive data, or the identity service is adopted by multiple new systems, the organization must re-assess scope and criticality. Tiering decisions, rationales, and approvers are stored in the inventory for oversight and audit.

## 8. Responsibilities and Evidence in Scope Governance

Scope definition requires participation from multiple roles. Information security may manage the methodology, yet business owners must take responsibility for confirming the impact of activities they oversee.

| Role | Primary Responsibilities |
|---|---|
| Leadership or governing board | Approve principles, risk appetite, and tiering mechanism; oversee critical objects |
| Business/service owner | Define objectives, disruption impact, customers, and service requirements; confirm criticality |
| Data owner | Classify data, define usage, sharing, retention, and protection obligations |
| System/technical owner | Maintain technical inventory, dependencies, connections, environments, and recovery plans |
| InfoSec / risk governance | Define methodology, guide assessments, check consistency, and consolidate risks |
| Legal / compliance / privacy | Identify relevant legal, regulatory, and contractual obligations |
| Control owner | Implement controls per tier and supply operational evidence |
| Internal audit | Independently evaluate scope definition, tiering, and governance operations |

Scope governance records should include:

1. Approved criticality tiering policy and criteria.
2. Inventory of in-scope objects, identifiers, purposes, owners, and statuses.
3. Impact assessment results, data classifications, obligations, and dependency maps.
4. Criticality tier, assessment date, evidence, assumptions, and tiering rationale.
5. Governance requirements applicable to each tier and supplemental requirements by data or obligation.
6. Approval decisions, exceptions, compensating measures, and deadlines.
7. Review schedule, trigger events, and tier change history.

Records must maintain versioning, updater tracking, and proper access controls. Technical details or sensitive information in the inventory must be protected. Keeping an unmaintained or ownerless inventory is insufficient to prove governance scope is under control.

## 9. Metrics for Tracking Scope Differentiation Effectiveness

Organizations can track several metrics to know whether scope is complete and tiering remains appropriate:

| Metric | Meaning |
|---|---|
| Percentage of objects with owners | Measures clarity of accountability |
| Percentage of critical objects with impact assessments | Shows whether high-impact services have been assessed |
| Percentage of objects with valid classification and evidence | Measures inventory quality and freshness |
| Number of undocumented critical dependencies | Reveals gaps in architecture and service maps |
| Number of overdue tiering exceptions | Indicates temporary decisions awaiting re-evaluation |
| Percentage of major changes triggering re-assessment | Measures ability to keep scope current as environment evolves |
| Number of incidents involving out-of-scope objects | May indicate blind spots in governance boundaries |

Metrics must be interpreted in context. For instance, a rise in Tier 1 objects may reflect expanded service scope, or overly broad tiering criteria. The goal is not to force every ratio to 100% by altering how items are counted; use metrics to surface gaps and drive action.

## 10. Common Mistakes

- **Tiering solely by asset cost:** ignoring impact on operations, data, people, obligations, and dependencies.
- **Assessing only visible systems:** forgetting identity services, networks, backups, encryption keys, privileged accounts, and supporting vendors.
- **Treating low tiers as exempt from controls:** every object must still follow baseline requirements and applicable obligations.
- **Collapsing all criteria into a single average score:** can obscure a mandatory obligation or severe consequence in one specific dimension.
- **Failing to evaluate data separately from systems:** test environments or reporting tools can still handle sensitive data.
- **Classifying once and leaving static:** changes in services, architecture, data, and vendors can shift criticality.
- **Lacking owners:** inventories go unmaintained and no one takes responsibility for confirming accuracy.
- **Failing to connect criticality tiers to concrete requirements:** labels mean nothing unless followed by responsibilities, controls, monitoring, and evidence.
- **Using tiering to downplay risk:** tiering sets governance rigor; risk assessments must still analyze specific scenarios and consequences.

## 11. Conclusion

Criticality-based scope helps an organization know which objects require governance, what oversight intensity fits, and where resources should be prioritized. Quality tiering must rest on operational impact, data sensitivity, obligations, dependencies, exposure, and recoverability, while being confirmed by authorized owners.

Governance scope must be maintained as a living inventory. When objects, data, services, or third-party relationships change, the organization must re-evaluate criticality, update requirements, and retain evidence. Consequently, risk governance decisions remain traceable, explainable, and supportive of oversight and audits.
