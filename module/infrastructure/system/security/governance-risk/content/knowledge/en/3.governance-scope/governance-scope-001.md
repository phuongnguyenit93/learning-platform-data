# Defining Program Scope

Program scope defines which organizations, activities, assets, information, systems, locations, and external relationships fall under the information security risk governance mechanism. It also clarifies which governance activities are performed, who is accountable, where boundaries lie, and which interfaces need to be coordinated. A clear scope helps an enterprise know what the program must protect, which decisions need to be governed, and what evidence must be collected.

In the **SECURITY_GOVERNANCE_RISK** module, defining scope is the foundation for identifying assets, understanding risk context, establishing risk appetite, assessing impact, selecting response measures, and monitoring residual risk. Scope also helps determine where policies apply, how responsibilities are allocated, and which records are needed to support decision-making and audits.

Scope is not merely a list of servers or applications. It describes the governance boundary of a program within the enterprise. This boundary may cover a single legal entity, multiple business units, a critical service, a supply chain, or the entire enterprise. The appropriate scale depends on objectives, context, risk level, and governance capability.

## 1. What Does Program Scope Mean?

An information security risk governance program is an organized set of objectives, roles, policies, processes, monitoring activities, and decision-making mechanisms designed to manage risks related to information and technology. Program scope answers four core questions:

1. **What is governed?** Which objectives, risk types, assets, information, processes, systems, and relationships belong to the program?
2. **Where and to whom does it apply?** Which legal entities, units, locations, personnel groups, vendors, or partners lie within the boundary?
3. **How is it governed?** Which policies, processes, decisions, controls, reporting activities, and assurance activities are coordinated by the program?
4. **Where are the boundaries and interfaces?** Which components are managed by other units, what is excluded, and how does the program coordinate with stakeholders?

Scope must be specific enough to be applied and verified. Phrases such as "all critical systems" are not clear enough if the enterprise has not defined "critical," has not designated who has the authority to classify, and lacks an inventory to reference. Conversely, listing every workstation or every account in a program-level scope statement can make the document difficult to maintain. Boundaries should be described at an appropriate level and then linked to separately managed asset inventories and detailed records.

## 2. Distinguishing Types of Scope

The word "scope" is often used across many activities. It is necessary to state explicitly which scope is being defined to avoid using a single statement for different purposes.

| Scope Type | Question to Answer | Example |
|---|---|---|
| Governance program scope | Which units, objectives, and activities does the information security risk governance mechanism apply to? | Digital service operations units, customer data processing workflows, and critical vendor management activities |
| Risk assessment scope | Which assets, processes, threats, and time period does this assessment examine? | Risk assessment for the online payment service prior to launching a new version |
| System or service scope | Which components, data, users, environments, and interfaces make up the system/service? | Customer application, APIs, databases, hosting platform, operations team, and authentication provider |
| Control scope | Which controls apply, to which targets, and under what criteria? | Privileged access reviews on systems processing sensitive data |
| Audit or compliance assessment scope | Which units, requirements, period, and evidence will be examined? | Testing exception approvals and periodic access reviews over one fiscal year |

These scopes are related but not identical. A program may cover the entire enterprise, while a single risk assessment focuses on one service. An audit may sample several controls within the program scope. Assessment or audit results may lead to adjustments in program scope, but they do not automatically replace an approved scope statement.

## 3. Dimensions to Consider When Defining Scope

To avoid missing important parts, scope should be examined across multiple dimensions. Not every program needs to include every component to the same depth; what matters is evaluating each dimension and documenting the decision.

### 3.1. Objectives and Expected Outcomes

Start by identifying which objectives the program exists to support. Objectives may include protecting customer data, maintaining critical services, safeguarding intellectual property, fulfilling partner commitments, managing technology risk, or providing a basis for executive accountability.

Objectives need to be linked to observable outcomes. For example, if the objective is to control vendor risk, the program must identify the in-scope vendor groups, criticality classification criteria, control points across the contract lifecycle, and issue-tracking mechanisms. If objectives are written only as slogans, it will be difficult to decide which activities belong to the program and how to evaluate effectiveness.

### 3.2. Organizational Boundaries

Identify which legal entities, subsidiaries, branches, business units, departments, and functional groups fall within scope. Consideration should be given both to units that directly operate technology and to units that make decisions, own data, procure services, or hold responsibility toward customers.

Organizational boundaries should be based on control authority, accountability, and information flows. A department that does not directly manage servers may still fall within scope if it determines the purpose of data processing, approves access rights, selects vendors, or accepts risk. Similarly, an entity outside the enterprise's legal structure can create significant influence through contracts or service operations.

### 3.3. Business Processes and Operations

List processes that create, process, transmit, store, use, or destroy information; operational support activities; and decision-making processes that affect risk. Examples include product development, customer care, payments, recruitment, human resources management, procurement, infrastructure operations, backup, incident response, and change management.

Processes should be described by objectives and workflows rather than solely by department names. A single process may cross multiple units and systems. If only the initiating unit is brought into scope while downstream processing units are omitted, the enterprise may overlook where data is copied, transferred, or retained.

### 3.4. Assets, Data, and Information

Identify the types of assets and information the program must govern: personal data, financial data, authentication credentials, trade secrets, source code, HR records, configurations, logs, internal documents, devices, and intellectual property. Both originals, copies, exports, backups, test data, and data held by third parties must be considered.

The level of protection depends on value, usage requirements, and the consequences if information is disclosed, altered, or unavailable. Scope needs to show how it connects to information classification rules and asset owners. If a data type is created in one system but processed across multiple services, the boundary must follow the actual data flow and accountability.

### 3.5. Systems, Technology, and Environments

Examine applications, APIs, databases, servers, endpoints, networks, cloud platforms, identity services, development tools, monitoring systems, test environments, and backup/disaster recovery environments. Include on-premises components, outsourced services, software as a service (SaaS), and employee-selected technologies if they process work information.

One should not assume every technical component carries the same level of relevance. A supporting system may not directly process sensitive data yet still affect the availability or integrity of a critical service. Connection paths, privileged accounts, data flows, operational dependencies, and potential cascading impacts must be examined.

### 3.6. Locations and Geographic Scope

Identify office locations, data centers, operating regions, data storage locations, and locations from which personnel or vendors access systems. Geographic scope can affect contractual obligations, storage requirements, data transfers, support operations, and response capabilities.

One should not rely solely on the headquarters address. Data may be processed in another region, support teams may work remotely, and vendors may use multiple sub-locations. Locations significant to risk and obligations must be recorded, along with information sources to update records when vendors change.

### 3.7. Third Parties and Dependencies

Examine service providers, integration partners, outsourcing vendors, contractors, cloud platforms, software vendors, and parties with access to or processing of information. Distinguish between bringing a vendor into the program's organizational boundary and bringing the vendor's service into the governance scope.

An enterprise usually does not directly manage a vendor's internal operations. However, the enterprise still needs to govern the portion of the relationship within its responsibility: vendor selection and classification, pre-contract assessment, security requirements, audit rights, incident notification, performance monitoring, change management, and service termination. Contracts and assessment records are important evidence for defining responsibility boundaries.

### 3.8. Lifecycle and Timing of Applicability

Scope must cover relevant lifecycle stages: planning, design, development or acquisition, testing, deployment into production, operation, change, incident response, transition, and decommissioning. A decommissioned asset can still create risk if data, backups, accounts, or contracts remain.

State the effective date, applicability period, and review milestones clearly. For programs rolled out in phases, identify what is already within current scope, what will be added in subsequent phases, and the conditions for expansion.

## 4. Criteria for Including or Excluding a Component from Scope

Scope decisions must have a consistent basis. A component should be considered for inclusion when it:

- directly supports a critical objective or service;
- creates, processes, stores, transmits, or has access to information under the enterprise's responsibility;
- can affect the confidentiality, integrity, availability, or resilience of assets and services;
- holds decision-making authority, approval authority, or responsibility for risk, policy, or controls;
- has connections, dependencies, or data flows capable of impacting other components;
- falls under identified legal, contractual, customer commitment, or governance obligations;
- carries significant risk if disrupted, compromised, or placed outside control.

A component may be excluded from direct scope if there is substantiated justification showing it is not materially relevant to the objectives and risks being governed, or if responsibility is clearly regulated through another boundary. An exclusion must document the rationale, approver, impact, alternative measures or interface controls, and conditions requiring the decision to be revisited.

Excluding a component from scope does not make the risk disappear. For example, a vendor's infrastructure may sit outside the enterprise's direct operational control, but the risk of depending on that infrastructure must still be recorded and governed through vendor assessments, contractual clauses, service monitoring, and business continuity planning.

## 5. Process for Defining Program Scope

This can be carried out in the sequence below. In practice, several steps may iterate as additional dependencies are discovered or as leadership adjusts objectives.

```mermaid
flowchart TD
    A[Receive mandate and define objectives] --> B[Gather context and obligations]
    B --> C[List units, processes, assets, and services]
    C --> D[Analyze data flows, dependencies, and interfaces]
    D --> E[Assess risk and criticality criteria]
    E --> F[Propose inclusions, exclusions, and rollout phases]
    F --> G[Consult owners and relevant functions]
    G --> H[Approve scope statement]
    H --> I[Communicate, retain evidence, and monitor]
    I --> J[Review upon changes]
    J --> B
```

### Step 1. Receive Mandate and Define Objectives

Clarify who requested the program, which executive level sponsors it, what problem needs to be solved, and which decisions the program must support. Determine business objectives, expected information security outcomes, authority limits, and projected resources. If the program serves multiple objectives, establish priority order when conflicts arise.

The output may be a program charter or mandate document stating objectives, sponsor, executive owner, authority, reporting principles, and scope approval milestones.

### Step 2. Gather Context and Obligations

Understand the business model, organizational structure, products, customers, partners, data handling practices, technology, locations, and planned changes. Record relevant interested parties, contractual requirements, legal obligations, and internal commitments. Distinguish confirmed requirements from assumptions pending verification.

The output is a context summary and a list of obligations or criteria to be cross-checked when deciding scope.

### Step 3. List Units, Processes, Assets, and Services

Collect information from business, data, system, HR, procurement, legal, compliance, and operations owners. Create an initial inventory of legal entities, units, processes, services, data types, systems, locations, and vendors. For each component, record an owner or point of contact able to confirm it.

Do not treat the initial inventory as immediately complete. Cross-check existing inventories against data flows, service diagrams, contracts, and discussions with direct operators to uncover omitted components.

### Step 4. Analyze Data Flows, Dependencies, and Interfaces

Map or describe how information moves between users, processes, systems, locations, and vendors. Identify where data is created, copied, stored, transmitted, accessed, transformed, and deleted. Record technical connections, shared accounts, identity services, monitoring platforms, and dependencies that could affect operations.

Pay particular attention to boundaries where accountability shifts from one unit to another. For example, a business department may determine the purpose of data processing, the technology team operates the application, and a vendor hosts the database. All three parties hold different roles within the same information flow.

### Step 5. Assess Criticality and Risk

Examine the consequences if a component is compromised, disrupted, altered without authorization, or unrecoverable. Evaluate impacts on customers, operations, finances, obligations, reputation, and dependent services. Consider likelihood, exposure, data sensitivity, privilege level, and detection or recovery capability.

Compare results against approved risk criteria and risk appetite. If criteria do not yet exist, record this as a governance gap and request an appropriate decision; do not invent thresholds and treat them as official risk appetite.

### Step 6. Propose Inclusions, Exclusions, and Roadmap

Build a decision table for each component group: in current scope, phased into scope, governed through an interface with another party, or conditionally excluded. Each decision must include rationale, impact, owner, governance measures, and conditions for re-evaluation.

If resources are insufficient to cover everything, rollout may be prioritized based on risk. The roadmap must clearly state current limitations, residual risk from uncovered areas, interim measures, expansion timelines, and the authority accepting that portion of risk.

### Step 7. Consult and Confirm Boundaries

Share the proposal with business, data, system, HR, procurement, legal, compliance, information security, and relevant stakeholders. Check whether any unit has been missed, any interface remains unclear, any accountability conflict exists, or any requirement has been overlooked.

Consultation helps identify gaps, yet an authorized authority must still approve the scope. If a party disagrees, document the issue, impact, and decision level needed to resolve it.

### Step 8. Approve, Communicate, and Operationalize

Issue the scope statement with version, effective date, author, reviewer, and approver. Communicate it to affected units; update related inventories; and link the scope to policies, risk assessment workflows, controls, reporting, and audit plans.

Scope only has operational value when teams understand their duties and responsibilities. Maintain a version-controlled document repository and a mechanism to receive change requests.

### Step 9. Review and Maintain

Review according to the defined cycle and whenever events alter the context. Compare the approved scope against current asset inventories, system diagrams, contracts, and organizational structures. Record changes, approver, and effective date of the new version.

## 6. Handling Boundaries, Dependencies, and Exceptions

Scope is rarely a simple border line. Many components share resources or are controlled by different units. Therefore, interfaces and coordination mechanisms must be described.

| Situation | How to Define Boundaries and Govern |
|---|---|
| System shared across multiple units | Identify the service owner, consuming units, each party's data, decision rights, and accountability allocation mechanism |
| Vendor-operated infrastructure | Define vendor services and obligations; govern via contracts, assessments, monitoring, incident notification, and audit rights |
| Data transferred across multiple systems | Track data flows, copies, access rights, and accountability at each handoff point |
| Newly merged or acquired unit | Assess differences in assets, systems, policies, obligations, and risk levels; onboard into scope under an approved roadmap |
| Legacy system not yet replaceable | Document rationale, dependencies, risks, compensating controls, risk acceptor, and remediation plan |
| Small unit or low-relevance activity | Assess actual impact and obligations; if excluded, document the basis and how interface risks are handled |

When exceptions exist, avoid vague descriptions such as "legacy systems are excluded." Identify specific systems or identification criteria, owner, rationale, risks, alternative controls, expiration date, and exit criteria. Exceptions must be revisited if the system changes, risk increases, or compensating measures lose effectiveness.

## 7. Scope Statement and Records to Retain

A scope statement is the formal document describing program boundaries. Depending on scale, the document may be brief or detailed, but it should contain at least the following contents:

| Element | Information to Record |
|---|---|
| Program name and objective | What the program governs and which objectives it supports |
| Sponsor and owner | Sponsorship level, accountable person, approver, and coordination point of contact |
| Organizational boundary | In-scope legal entities, units, role groups, and locations |
| Processes and services | Governed business processes, services, and activities |
| Assets and information | Relevant data categories, assets, systems, and environments |
| Third parties and interfaces | Vendors, partners, connections, and responsibilities at contact points |
| Inclusions and exclusions | Scope decisions, rationale, and impact of each significant exception |
| Obligations and criteria | Relevant legal, contractual, policy, and risk criteria requirements |
| Timing and roadmap | Effective date, rollout phases, expansion deadlines, and review cycle |
| Approval and history | Version, author, reviewer, approver, and change history |

Supporting records should include inventories of units, processes, assets, and systems; data flow diagrams; vendor inventories; responsibility matrices; obligation bases; consultation minutes; risk assessments; inclusion or exclusion decisions; and approval evidence. It is not necessary to copy entire detailed inventories into the scope statement. References may point to record repositories with clear owners and update processes.

Example scope statement template:

```text
Program Name: Information Security Risk Governance
Objective: Govern risks to customer data and critical digital services.
Organizational Scope: Digital Product, Technology, Service Operations, and Customer Care divisions.
Operational Scope: Design, development, procurement, operation, change, and decommissioning of digital services.
Assets/Information: Customer data, authentication credentials, source code, configurations,
                    related logs, and backups.
Third Parties: Hosting, authentication, and operational support vendors with permission to process
               in-scope data or access in-scope systems.
Interfaces: Vendor responsibilities are governed via contracts, assessments, and monitoring.
Exclusions: Record each component, basis, risk, and approver; do not use
            blanket exclusions without an inventory.
Program Owner: [Designated role]
Approver: [Authorized authority]
Effective Date / Version: [Date] / [Version]
Review Cycle and Trigger Events: [Cycle] / [Trigger events]
```

Fields in square brackets represent information the enterprise must determine when drafting the actual document, not default values.

## 8. Roles in Defining and Maintaining Scope

Scope involves multiple functions, so responsibilities must be allocated from the outset.

| Role | Typical Responsibilities |
|---|---|
| Governing body or delegated executive management | Approve objectives, boundaries, resources, and exceptions with risk exceeding normal authority |
| Program owner | Coordinate scope definition, consolidate input, maintain the statement, and report material changes |
| Business owner | Confirm processes, services, business impact, and operational requirements |
| Data/asset owner | Confirm information types, criticality, usage flows, and protection responsibilities |
| System/service owner | Confirm technical components, interfaces, environments, dependencies, and related vendors |
| Information security and risk governance | Propose methodology, risk criteria, impact analysis, and control requirements |
| Legal and compliance | Clarify legal obligations, contracts, commitments, and reporting requirements |
| Procurement/vendor management | Provide contract inventories, outsourced services, clauses, and assessment information |
| Internal audit or assurance function | Independently assess completeness, consistency, and adherence to the scope approval process |

One individual may hold multiple roles in smaller organizations. However, the scope proposer, risk owner, and approver must be clearly separated and identified. Material exceptions should have appropriate approval levels and retained evidence.

## 9. Tracking Changes and Triggering Scope Reviews

A scope approved at one point in time can become outdated as the enterprise evolves. Both periodic review cycles and out-of-cycle review triggers must be established.

Events that typically require scope re-examination include:

- establishment, dissolution, merger, acquisition, or restructuring of units;
- launch, modification, or retirement of critical products, services, and processes;
- deployment of new systems, platforms, environments, or data types;
- changes in vendors, contractors, processing locations, or data flows;
- changes in legal obligations, contracts, customer requirements, or internal policies;
- severe incidents, audit findings, or significant shifts in threats;
- risks exceeding appetite, failure of critical controls, or expiration of exceptions;
- significant changes in objectives, budget, or risk tolerance.

The scope change process should require the proposer to state the rationale, affected components, risk impact, responsibility changes, documents requiring updates, and effective date. After approval, communicate to stakeholders, update inventories, and align corresponding assessment, control, reporting, or audit activities.

## 10. Measuring Scope Quality

A good scope is not only complete on paper but also maintainable and actionable in decision-making. Several indicators can be tracked:

- percentage of critical units, services, or assets with a confirmed owner;
- percentage of critical systems with up-to-date dependency and data flow diagrams;
- number of unapproved, expired, or unmitigated exceptions;
- elapsed time from a material change to scope review completion;
- number of findings regarding omitted components in assessments or audits;
- percentage of critical vendors with confirmed service and responsibility records;
- percentage of scope update actions completed on schedule.

Metrics need definitions, data sources, owners, frequency, and action thresholds. For example, a high percentage of assets with owners may give an impression of good coverage, but if the asset inventory misses new systems or data copies, the result remains unreliable. Cross-check multiple sources and examine data quality.

## 11. Example: Defining Scope for an Online Customer Care Service

A retail enterprise deploys an online service allowing customers to log in, view orders, and submit support requests. Executive management wants to establish an information security risk governance program for this service before expanding into multiple markets.

**Defining objectives:** The program needs to protect customer data, maintain service availability, and control risks from technology providers. The sponsor designates a program owner and risk approval authority.

**Defining organizational and process boundaries:** Scope covers the digital product team, customer care, technology, operations, and procurement. Relevant processes include registration and authentication, order lookup, request intake, refund processing, customer support, change management, and incident response.

**Identifying assets and technology:** Customer details, login credentials, order history, support correspondence, source code, configurations, logs, and backups are placed in the review inventory. Technology components include the web application, APIs, databases, authentication platform, ticketing system, and operating environments.

**Identifying third parties and interfaces:** A cloud provider hosts the application and database; another vendor sends notifications; an after-hours support contractor has access to the ticketing system. Vendors do not become internal units of the enterprise, but their services, access rights, and obligations are brought into the vendor governance mechanism.

**Evaluating excluded components:** The internal accounting system does not directly handle support requests and has no connection to the portal in the current scope. The project team proposes excluding the accounting system from direct technical scope, but must verify refund flows and data exchange interfaces. If an API integration between the two systems is introduced later, scope must be reviewed.

**Approval and maintenance:** The scope statement specifies the in-scope units, processes, data, systems, and vendors; states the interface with accounting; designates owners; and mandates review when adding new markets, data types, or vendors. When expanding the service, the enterprise updates the scope and re-assesses risks before changes take effect.

The example illustrates that an inclusion or exclusion decision must always rest on information flows, accountability, and impact. A department name or standalone system location alone is insufficient to define boundaries.

## 12. Common Pitfalls When Defining Scope

- **Overly broad scope without prioritization:** The program claims to cover everything without sufficient resources to execute. Objectives, criticality levels, and an approved expansion roadmap must be defined.
- **Overly narrow scope following the org chart:** Only including the technology group while data, business processes, procurement, and risk acceptance decisions sit elsewhere. Information flows and decision rights must be traced across units.
- **Listing systems only:** Ignoring processes, people, data, locations, vendors, and lifecycle. All dimensions of scope must be examined thoroughly.
- **Unjustified exclusions:** Using "managed by another party" as a rationale without defining interface responsibilities. Dependency risks and governance mechanisms via contracts or monitoring must be documented.
- **Confusing program scope with single-assessment scope:** Using a narrow assessment to conclude the program only needs to cover that part. Clear names and purposes must be assigned to each scope.
- **Failing to consult owners:** Inventories built from outdated documents miss new systems, services, or vendors. Confirm with accountable people and cross-check multiple sources.
- **Failing to update after changes:** Documentation still lists outdated units, data flows, or technologies. Trigger events and designated review owners are required.
- **Failing to retain approval rationale:** Inability to explain why a component was included or excluded. Decisions, approvers, versions, and supporting evidence must be retained.

## 13. Pre-Approval Verification Questions

Reviewers can use the following questions to check a scope statement:

1. Are the program objectives and expected outcomes clearly described?
2. Have relevant legal entities, units, roles, and locations been identified?
3. Have critical processes, services, data, assets, systems, and environments been considered?
4. Have data flows, connections, dependencies, and responsibility handoff points been described?
5. Have vendors and partners with access to or processing of information been considered?
6. Are legal, contractual, policy, and customer requirements reflected?
7. Does every material exclusion have rationale, impact assessment, approver, and governance measures?
8. Does the scope align with approved risk appetite, resources, and roadmap?
9. Have roles, authority, effective date, and review cycle been defined?
10. Are sufficient records available for others to trace how the scope was formed and approved?

If a critical question cannot be answered, record the gap, assign an owner to resolve it, and decide whether conditional approval is possible or completion is required before the program takes effect.

## Conclusion

Defining program scope is a governance decision that sets boundaries for the objectives, units, processes, assets, data, systems, and external relationships to be managed. Scope must be rooted in context and risk, clearly stating inclusions, exclusions, responsibility interfaces, approvers, and maintenance methods. When scope is documented, communicated, and reviewed upon changes, the enterprise establishes a consistent basis to identify assets, assess impacts, select response measures, monitor residual risk, and supply evidence for decisions and audits.
