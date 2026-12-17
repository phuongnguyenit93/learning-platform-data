# In-Scope Business Units

When defining information security governance scope, an organization must clarify which business units must adhere to the governance mechanism, provide risk information, implement controls, and take accountability for decisions within their operations. This scope may encompass business lines, subsidiaries, branches, product or service units, and supporting departments that influence information security.

Identifying in-scope units helps the organization know where policies must be applied, who must participate in risk assessments, who owns assets, and who is responsible for executing treatment measures. This is a vital part of information security risk governance: the organization must identify assets and activities, understand impact, allocate accountability, select response measures, and monitor residual risk. If scope omits a unit that holds data access or operates a critical service, the governance mechanism may fail to cover actual risks.

## 1. What Is a Business Unit in Governance Scope?

A business unit is a part of the organization assigned a specific set of objectives, activities, products, services, or markets, with responsibility for managing resources to achieve those objectives. Depending on the organizational model, a unit may be a business line, subsidiary, branch, product unit, service center, or operational department with independent decision-making authority.

In information security governance, this concept must be understood according to actual activities and responsibilities, not merely the organizational chart. A unit might not be labeled a "business line" yet still fall within scope because it processes sensitive data, operates critical systems, manages vendors, or makes decisions affecting risk.

For example, the customer care department may not directly generate revenue like the sales department, but it routinely accesses identity information and transaction histories. This department needs to fall within governance scope if its activities can impact the confidentiality, integrity, or availability of customer data.

### 1.1. Types of Units to Consider

| Unit Type | Examples | Reason to Consider in Scope |
|---|---|---|
| Business line or functional department | Finance, HR, sales, operations, customer care | Processes data, executes workflows, or makes business decisions |
| Product or service unit | Digital banking, e-commerce platform, payment service | Accountable for product, service, data, and availability levels |
| Subsidiary or legal entity | Subsidiary company, entity in another country | May carry distinct legal, contractual, and governance obligations |
| Branch or operating location | Regional office, retail store, operations center | Has on-site users, devices, data, and local processes |
| Technology and shared services unit | Infrastructure, data center, identity platform, information security | Provides shared capabilities across multiple units and creates cross-unit dependencies |
| Research or project unit | R&D lab, new product development group | May use sensitive data, test environments, or critical intellectual property |

External vendors are generally not internal business units. However, a vendor may be a dependent party within governance oversight scope, especially when storing data, operating systems, or providing critical services. This relationship must be clearly recorded so internal accountability is not confused with third-party management obligations.

## 2. Principles for Identifying In-Scope Units

Scope must reflect where risk originates and where the organization holds responsibility for managing risk. A unit should be considered for inclusion when it exhibits one or more of the following characteristics:

- The unit owns, manages, or uses critical information assets.
- The unit collects, accesses, processes, transmits, or stores data requiring protection.
- The unit operates a process or service with significant impact on business continuity.
- The unit holds authority to approve, change, or grant access to systems and data.
- The unit must comply with legal requirements, industry regulations, contracts, or customer commitments.
- The unit manages vendors or dependencies that can affect information security objectives.
- The unit can generate significant impact if an incident occurs, even if it does not directly manage technology systems.

The following principles make identification more consistent:

### 2.1. Based on Actual Activities and Information Flows

The organizational chart is a starting point, but it is necessary to verify what the unit actually does, where data travels, and who can affect systems. A single process often crosses multiple units: sales collects information, customer care updates records, finance reconciles transactions, and technology operates the platform. If only the application-owning unit is brought into scope, data processing points in other departments may be missed.

### 2.2. Based on Control Authority and Accountability

A unit holding decision authority or ability to influence risk needs corresponding accountability. Distinguish between:

- **Ownership:** accountable for the objective, asset, data, or service.
- **Management:** organizing resources and decisions within delegated authority.
- **Operation:** performing day-to-day tasks and controls.
- **Usage:** accessing or using assets, systems, and data under granted permissions.

One unit may hold multiple roles, but roles must be explicitly documented. For example, the technology unit may operate the platform while the business unit is the service owner accountable for confirming acceptable risk levels.

### 2.3. Applying a Risk-Based Approach

Not every unit carries the same level of impact. The organization must assess criticality based on data type, operational scale, dependency level, disruption impact, access privileges, and applicable obligations. Units can be grouped to determine appropriate levels of controls, reporting, and review.

For instance, a unit processing identity and payment data typically requires stricter requirements than a unit managing only public information. Still, do not exclude a unit solely because of small size if it holds a privileged account or acts as a single point of dependency for a critical service.

### 2.4. Covering Organizational and Geographic Boundaries

Scope must consider relevant subsidiaries, branches, locations, markets, and legal jurisdictions. An overseas unit may be subject to data protection regulations or storage requirements different from headquarters. The organization must define group-wide baseline requirements, local requirements, and how differences between them are handled.

Belonging to the same corporate group does not automatically mean every policy or access right applies identically. Legal entity status, control authority, intercompany service agreements, local obligations, and governance enforcement capability must be examined.

### 2.5. Documenting Clear Inclusion or Exclusion Rationale

Each scope decision should include justification, a confirming authority, and an effective date. If excluding a unit, document the rationale, associated risks, alternative accountable party, and conditions requiring the decision to be revisited. "Not on the org chart" or "does not directly generate revenue" are generally insufficient reasons for exclusion.

## 3. Building the In-Scope Units Inventory

A scope identification process can be executed in the following steps:

1. **Compile an initial list:** collect divisions, departments, subsidiaries, branches, product units, and shared services units from the organizational chart and existing activity catalogs.
2. **Describe functions:** record each unit's objectives, services, processes, markets, locations, and unit head.
3. **Identify related assets and data:** map relationships between the unit and the systems, applications, data, devices, accounts, and vendors it owns, manages, or uses.
4. **Assess impact level:** examine data sensitivity, business impact, decision authority, obligations, and dependency levels.
5. **Make scope decisions:** determine whether the unit is in full scope, in scope under specific requirements, or excluded with justification.
6. **Confirm accountability:** require unit leadership to confirm details and designate appropriate points of contact and risk or asset owners.
7. **Approve and publish:** submit to the authorized authority for approval, communicate scope, and guide units in fulfilling obligations.
8. **Maintain and review:** update whenever changes occur in organization, services, data, systems, vendors, or obligations.

### 3.1. Information Recommended in the Scope Register

The business unit scope register should follow a consistent structure for ease of review and traceability. Reference fields include:

| Field | Information to Record |
|---|---|
| Unit ID and name | Unique identifier and official unit name |
| Unit type | Business line, legal entity, branch, product unit, shared services unit |
| Geographic scope | Country, region, location, or operating market |
| Functions and services | Primary objectives, processes, and services of the unit |
| Unit head | Person accountable for managing the unit |
| Governance point of contact | Person coordinating policies, risks, controls, and reporting |
| Key assets and data | Related systems, data, devices, or information assets |
| Criticality level | Basis and classification of organizational impact |
| Applicable obligations | Legal requirements, industry regulations, contracts, or internal policies |
| Scope status | In scope, conditionally in scope, or excluded |
| Basis and approval | Decision rationale, approver, effective date |
| Next review date | Timeframe for re-confirming details and decisions |

Not all fields must be managed in a single spreadsheet. The organization can link this register to its asset management system, service catalog, legal entity records, or risk register. What matters is that each unit has a clear identifier and that links among units, assets, risks, and controls are traceable.

### 3.2. Classifying Scope Status

Three statuses can be used to clarify applicability:

| Status | Meaning | How Applied |
|---|---|---|
| In scope | Unit must fully implement governance requirements applicable to its functions | Has point of contact and owners, participates in risk assessments, executes and provides control evidence |
| Conditionally in scope | Only certain activities, assets, locations, or obligations of the unit fall in scope | Record exact applicable portion, boundary, and accountable point of contact |
| Excluded | Unit or activity is outside defined scope at time of approval | Record rationale, interface risks, approver, and conditions for re-evaluation |

The "conditionally in scope" status must be described specifically enough. For example, a branch may be in scope for customer data handling and endpoint devices, while core infrastructure is operated centrally by a shared unit. In that case, responsibilities between the branch and the technology unit must be clearly delineated so no control gap arises.

## 4. Defining Boundaries and Inter-Unit Relationships

A unit rarely operates in isolation. It may use systems managed by the technology division, share data with other departments, procure services from a subsidiary, or rely on vendors. Therefore, the unit list must be accompanied by an interface and dependency map.

Questions to clarify include:

- Which data does the unit create, receive, store, or share?
- Which systems does the unit own, and which are operated by another unit?
- Who grants and approves access permissions?
- Which processes cross multiple units, and who is accountable at each step?
- When a shared service experiences an incident, which units are affected and who coordinates response?
- Which unit manages contracts and monitors vendor risks?
- Are any data, devices, or accounts accessed across borders or between legal entities?

### 4.1. Example Interface Matrix

| Unit | Primary Activities | Interfaces or Dependencies | Governance Responsibilities to Define |
|---|---|---|---|
| Sales | Collect customer information, create orders | CRM, sales platform, customer care | Comply with data collection and usage requirements; manage user permissions |
| Finance | Reconciliation, payments, reporting | Payment gateway, banks, ERP system | Protect transaction data; enforce approval and reconciliation controls |
| Technology | Operate applications, infrastructure, and identity | Business lines, cloud providers | Manage configuration, privileged access, backups, and monitoring |
| Customer Care | Look up and update customer records | CRM, call center, sales unit | Restrict access, verify identity, and protect data |
| Procurement | Select and manage vendors | Legal, technology, service-consuming units | Integrate third-party risk assessments into the procurement workflow |

The matrix helps reveal activities involving multiple actors. In such cases, the organization must designate a single ultimately accountable owner for each risk or service, while clearly describing coordinating units. One should not assume the technical operations unit bears sole responsibility for business risk.

### 4.2. Visualizing Scope and Dependency Flows

The simple diagram below illustrates how a customer service may involve multiple units within governance scope:

```mermaid
flowchart TD
    A[Customer] --> B[Sales]
    B --> C[CRM Platform operated by Technology]
    C --> D[Customer Care]
    C --> E[Finance and Reconciliation]
    F[Procurement] --> G[Platform / Cloud Vendor]
    G --> C
    H[Governance and Risk Management] --> B
    H --> C
    H --> D
    H --> E
    H --> F
```

The diagram does not replace the scope register or responsibility matrix. It helps readers visualize connection points to further identify assets, risks, controls, and evidence that need to be managed.

## 5. Roles and Responsibilities of In-Scope Units

Once a unit is brought into scope, the organization must translate that decision into concrete responsibilities. Simply announcing "the unit is in scope" without specifying what the unit must do rarely produces operational change.

Typically, unit leadership needs to:

- Confirm functions, services, locations, assets, and data under the unit's responsibility.
- Designate a point of contact to coordinate with governance and information security functions.
- Ensure owners exist for associated assets, services, and risks.
- Participate in risk identification and assessment; provide input on likelihood and business impact.
- Approve or escalate treatment plans and risk acceptance within delegated authority.
- Allocate resources to implement controls, training, and remediation of findings.
- Maintain records and provide evidence during reviews, audits, or incidents.
- Report changes that may affect scope, such as launching new services, changing processes, or outsourcing activities.

The enterprise-level governance function is responsible for maintaining methodology, criteria, and the overall scope register; helping units understand requirements; consolidating reports; and escalating issues beyond delegated authority. The information security function advises on risks and controls. Internal audit or independent assurance evaluates objectively according to its mandate.

A RACI matrix can help delineate responsibilities among parties:

| Activity | Unit Leadership | Asset/Service Owner | Governance / InfoSec | Operations Unit |
|---|---|---|---|---|
| Confirm unit functions and scope | A | R | C | C |
| Update related asset inventory | A | R | C | R |
| Assess business risk | A | R | C | C |
| Propose treatment plan | A | R | C | R |
| Implement controls | A | C | C | R |
| Monitor and report risk | A | R | C | C |

In the table, R stands for Responsible, A for Accountable, and C for Consulted. The matrix is illustrative only; the organization must adapt it to actual structure and delegation of authority. Each activity should have one clearly identified Accountable person or role.

## 6. Example: Defining In-Scope Units at an E-Commerce Enterprise

Suppose an e-commerce enterprise has sales, marketing, customer care, finance, technology, warehouse operations, and procurement units. The enterprise operates a website and mobile application, processes customer, order, and payment data, and engages a cloud provider and a notification service.

The organization starts by listing units, then examines each unit's data, systems, processes, and decision authority:

| Unit | Related Risk Factors | Illustrative Scope Conclusion |
|---|---|---|
| Sales | Collects customer info, creates orders, accesses CRM | In scope |
| Marketing | Manages contact lists, campaigns, and analytics tools | In scope for marketing data and platforms |
| Customer Care | Looks up identity info, order history, and support requests | In scope |
| Finance | Processes payment data, refunds, and reconciliations | In scope |
| Technology | Manages platforms, infrastructure, privileged accounts, and logs | In scope |
| Warehouse Operations | Uses warehouse management system, scanners, and shipping info | In scope for operational systems and data |
| Procurement | Selects vendors and manages contracts | In scope for third-party selection and oversight activities |
| Cloud Provider | Hosts and operates part of the infrastructure | Third party to be managed under vendor governance requirements |

After agreeing on scope, the enterprise links each unit with its unit head, governance contact, assets, data, and risks. For example, finance is responsible for the refund workflow and transaction fraud risk; technology is responsible for platform operation and technical controls; procurement coordinates vendor assessments; and e-commerce service leadership is accountable for overall risk decisions within authority.

If the enterprise brought only the technology department into scope because it assumed information security is a technical issue, data processing activities in marketing, customer care, finance, and the warehouse might remain inadequately controlled. Bringing all relevant units into scope provides the basis for assigning accountability end-to-end across processes.

## 7. Maintaining and Changing Unit Scope

Governance scope is not a static list. Organizational structure, products, services, technologies, and obligations can change throughout the program lifecycle. Therefore, both a periodic review schedule and out-of-cycle review triggers are needed.

Events that typically require scope re-examination include:

- Establishing, dissolving, merging, or restructuring units.
- Acquiring a business, forming a subsidiary, or opening a branch in a new market.
- Launching, substantially modifying, or retiring products and services.
- Transferring processes to another unit, outsourcing, or changing critical vendors.
- Changing data flows, systems, architecture, or access permissions across units.
- Incidents, audit findings, or changes in legal obligations affecting scope.

The change workflow should record the proposal, impact analysis, affected units, related assets and risks, approver, effective date, and transition actions. When a unit is added, communicate applicable requirements, designate owners, update asset inventories, and bring associated risks into tracking mechanisms. When a unit is removed from scope, confirm remaining obligations, data to hand over or retain, and accountability for unrevoked assets or accounts.

Review frequency may vary by criticality. Units processing sensitive data or operating critical services should be re-confirmed more frequently. However, any major structural or operational change must trigger an immediate review rather than waiting for the next assessment cycle.

## 8. Common Mistakes When Identifying In-Scope Units

- **Relying solely on the org chart:** missing outsourced activities, project teams, shared services, or departments with data access.
- **Putting only the technology department in scope:** failing to cover business owners, data-using units, and business risk decision-makers.
- **Equating vendors with internal units:** failing to distinguish internal management authority from third-party oversight responsibility.
- **Ignoring legal entities and geography:** overlooking local obligations or assuming every subsidiary falls under an identical mechanism.
- **Unjustified exclusions:** omitting rationale, interface risks, or approver.
- **Failing to distinguish ownership from operations:** leading to situations where multiple units assume another unit is responsible.
- **Failing to link scope to assets and risks:** the unit list sits in isolation and does not clarify what needs to be controlled.
- **Failing to update when the organization changes:** new units do not receive policies, former units retain access, or risks are forgotten after handoffs.

## 9. Self-Check for the In-Scope Units Register

When reviewing governance scope, check the following questions:

- Does the list include all relevant business lines, subsidiaries, branches, product units, and shared services units?
- Have units that process data, operate services, or hold influence over critical assets been evaluated?
- Have legal entity boundaries, geographic boundaries, and contractual obligations been clarified?
- Does each unit have an appropriate unit head, coordination contact, and asset or risk owner?
- Are rationales for inclusion, conditional inclusion, or exclusion documented and approved?
- Are dependencies and data flows between units traceable?
- Are responsibilities among business units, technology, governance, and vendors clear?
- Is there a mechanism to update the register during mergers, restructurings, service changes, or incidents?

The in-scope units register holds value when it accurately reflects how the organization operates and indicates who is accountable for each slice of risk. When the register is linked to assets, data, services, decisions, and control evidence, governance covers real business operations and helps leadership see clearly where oversight, support, or decisions are required.
