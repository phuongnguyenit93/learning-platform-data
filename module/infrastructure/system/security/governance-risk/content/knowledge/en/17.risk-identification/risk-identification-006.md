# Dependency Analysis

In information security risk governance, an asset or service rarely operates independently. Applications depend on databases, identity services, networks, cloud platforms, operations personnel, and external vendors. A change or incident in a single component can impact many others, including systems outside the initial assessment boundary.

**Dependency analysis** is the activity of identifying, describing, and assessing relationships in which an asset, process, or service relies on another component to operate, process data, maintain controls, or recover. It helps an organization trace pathways along which risk can propagate, determine which components are critical, spot concentration points, and decide where to prioritize protection or redundancy.

This lesson presents how to map dependencies, evaluate criticality, identify single points of failure and cascading risks, verify evidence, and translate findings into governable risk scenarios. The material is positioned within information security risk governance: from identifying assets and risk sources to assessing impact, selecting response options, and monitoring residual risk.

## 1. What is a dependency?

A **dependency** is a relationship in which one component needs another component to perform a function, deliver a service, process or protect information, satisfy obligations, or restore operations. The supported component is commonly called the *dependent*; the component providing capability or input is called the *dependency*.

For example, a customer service portal depends on:

- Identity service to authenticate customers and support agents.
- Database to store case records and request statuses.
- DNS, network, and load balancing so users can reach the service.
- Cloud platform to host application workloads and store data.
- Email or SMS provider to send notifications to customers.
- Operations staff to monitor, handle incidents, and restore service.
- Backup systems and encryption keys to recover data securely.

If the identity service goes offline, users cannot sign in even while the application and database remain running. If the email provider suffers an outage, the portal may continue receiving requests while customers miss notifications. Both situations involve dependencies, yet they affect different functions and objectives.

Dependency analysis does not merely ask "which systems connect to this system?". It must determine which component delivers what capability, to whom, under what conditions, at what level of necessity, and whether viable substitutes exist.

## 2. Distinguishing dependency from connections, assets, and risks

A technical connection can provide evidence of a dependency, yet not every connection constitutes a critical dependency. Two systems may exchange data infrequently without disrupting core operations when the link drops. Conversely, a service without a direct network link can still be a vital dependency—such as a custodian holding decryption keys, a manual approval step, or a vendor maintaining software licenses.

| Concept | Meaning | Example |
|---|---|---|
| Asset | Anything of value to the organization requiring protection or management | Customer data, applications, servers, brand |
| Connection | Pathway exchanging signals, data, or access between components | API from the service portal to the payment system |
| Dependency | Required relationship enabling a component to function or meet objectives | Service portal needs the identity system for authentication |
| Risk source | Element or combination of elements with the potential to give rise to risk | Identity provider; misconfiguration; lack of backup staff |
| Risk event | Event that can occur and produce consequences | Identity service outage preventing customers from logging in |
| Consequence / impact | Outcome and effect on objectives | Transaction disruption, SLA breach, lost revenue or trust |

A dependency is a structural relationship in the operating model. By itself, a dependency is not automatically a risk. Risk arises when adverse conditions affect the dependency, degrading function or control and causing consequences to objectives. Risk records must therefore capture both the dependency relationship and plausible event scenarios.

## 3. Types of dependencies to identify

A system typically involves multiple dependency types simultaneously. Categorization helps analysts avoid overlooking elements hard to spot on technical architecture diagrams.

| Dependency type | Scope | Example |
|---|---|---|
| Applications and services | Software components needing external services for functionality | Application calling identity, payment, or notification APIs |
| Infrastructure and platforms | Operations requiring power, network, DNS, storage, servers, virtualization, or cloud | Application cluster relying on shared network zones and storage services |
| Data | Processing requiring source data, reference data, sync, or accurate records | Billing system needing current price tables and customer profiles |
| Identity and access | Operations requiring accounts, authentication, provisioning, or privilege management | Administrators needing IAM and secrets vault to log in |
| Cryptography and keys | Data protection or use needing keys, certificates, HSMs, or KMS | Application needing KMS keys to decrypt stored data |
| People and skills | Workflows needing specific individuals, specialist teams, or approval authority | Only a small team can restore the database |
| Processes and controls | Operations needing approvals, checks, reconciliations, or handoffs | Change deployment needing approval and independent verification |
| Vendors and third parties | Services needing goods, services, support, or commitments from external entities | SOC provider, data center, telecom carrier, or SaaS vendor |
| Locations and physical environment | Operations needing sites, power, cooling, physical access control, or transport | Server room needing cooling and backup power |
| Legal and contractual | Operations needing usage rights, licenses, consents, or contract compliance | Service needing software licenses and data processing authorization |
| Recovery and response | Restoration needing backups, runbooks, personnel, keys, and standby environments | System restore needing backups, encryption keys, and emergency accounts |

These categories are not mutually exclusive. A cloud service can simultaneously act as an infrastructure, vendor, data, identity, and recovery dependency. When mapping, record the function provided by each component rather than forcing every component into one rigid label.

## 4. Direction and criticality of dependencies

### 4.1. Upstream and downstream dependencies

An *upstream dependency* is a component supplying prerequisites or inputs to the system under review. A *downstream dependency* is a system, process, or recipient relying on outputs from the system under review.

Example in an order processing chain:

```text
Identity provider ───────┐
                         ↓
                   Order portal
                         ↓
                   Order service
                    ↙          ↘
           Warehouse            Payment
              ↓                    ↓
      Delivery service     Accounting reconciliation
```

If the order service goes down, downstream systems lack data to proceed. If the upstream identity provider fails, users cannot initiate orders at all. Examining both directions helps assess cascading impact and pinpoint who must be notified during changes or incidents.

### 4.2. Direct and indirect dependencies

A direct dependency exists when two components interact or supply inputs directly to each other. An indirect dependency arises across one or more intermediary components.

For instance, a business application calls the identity service directly. A reporting platform may depend indirectly on the identity service through a data warehouse and analytics pipeline. When a shared component sits near the head of the chain, impact can cascade to many systems even if they never invoke that component directly.

### 4.3. Mandatory, substitutable, conditional, and degradable dependencies

- **Mandatory:** if the component is unavailable, the associated function cannot proceed or meet minimum requirements.
- **Substitutable:** an alternative provides equivalent capability, though switching time, capacity, and contract terms must be verified.
- **Conditional:** required only at specific times, transaction types, or situations—for example, a digital signing service needed only during contract approval.
- **Degradable:** the system continues operating when the dependency fails, but loses partial functionality, performance, or assurance.

Do not classify a dependency as "substitutable" merely because alternative vendors exist on the market. Verify data portability, compatibility, usage rights, deployment lead time, substitute vendor capacity, legal constraints, and failover test results.

### 4.4. Unidirectional and circular dependencies

In some architectures, two components wait on each other or both depend on a third service. Circular dependencies complicate startup sequences, incident troubleshooting, and recovery. For example, a monitoring platform requires the identity service for login, while operations staff rely on the monitoring platform to diagnose an identity service outage. Without emergency break-glass accounts and an out-of-band monitoring path, the organization can lose visibility into the exact component it needs to recover.

## 5. Why dependency analysis matters for risk identification

Dependency analysis broadens risk identification from isolated assets to end-to-end service delivery chains. An application can be well hardened internally yet still carry major risk due to unmanaged dependencies on vendors, data, staff, or underlying infrastructure.

This analysis helps:

1. **Uncover overlooked assets and stakeholders.** Critical systems may rely on shared services, service accounts, certificates, keys, contracts, and support personnel.
2. **Understand cascading impact.** An error in a central component can disrupt multiple downstream processes and services.
3. **Spot single points of failure.** One component lacking a viable substitute can halt an entire critical function.
4. **Detect concentration risk.** Multiple services may rely on the same vendor, geographic region, platform, or team.
5. **Assess criticality accurately.** A small technical component can be highly critical if multiple services cannot run without it.
6. **Design appropriate responses.** Findings pinpoint where redundancy, decoupling, monitoring, SLA terms, or vendor exit plans are needed.
7. **Improve response and recovery.** Response teams learn restoration order, escalation contacts, and prerequisites for restarting services.

For instance, a reporting server might seem non-critical based on direct user count alone. Yet if that server is the sole feed delivering timely regulatory filings, data dependencies and compliance obligations elevate its criticality above initial estimates.

## 6. How to conduct dependency analysis

Start from a scoped service, process, or asset. Trace inputs, outputs, and supporting capabilities until all dependencies material to objectives are mapped. There is no need to chart every minor technical link; focus on relationships capable of altering risk, operations, or recovery.

### Step 1: Select scope and objectives

Define the service, process, product, dataset, or system under review. State objectives to sustain, users, operating hours, obligations, and impact if capability degrades.

For example, scoping "customer service portal" requires clarifying whether authentication, intake, record lookup, notifications, archiving, and operational support are included. Overly broad scopes yield unwieldy maps; overly narrow scopes leave critical dependencies outside the boundary.

### Step 2: Identify core functions and workflows

Describe core functions and end-to-end processing flows. Identify inputs, outputs, checkpoints, actors, and timing requirements. Process diagrams, architecture diagrams, data flows, asset inventories, and BIA records serve as helpful inputs.

### Step 3: Trace technical and non-technical dependencies

For each function, ask:

- Which component provides data, services, or access rights?
- Which infrastructure, network, DNS, power, storage, or platform does the system require?
- Which vendors, data processors, support providers, or licenses are involved?
- Who holds specialized skills or elevated rights to operate, modify, and recover it?
- Which approvals, reconciliations, handoffs, or controls must complete?
- During recovery, which keys, certificates, emergency accounts, backups, or runbooks are needed?

Trace both direct and indirect dependencies. For shared components, document every relying service to expose full blast radius.

### Step 4: Record relationships in the dependency map

Each relationship record should capture provider component, consumer component, supplied function, direction, dependency type, owner, and evidence source. Add necessity level, tolerable outage window, substitutability, and how failure is detected.

### Step 5: Assess criticality

Evaluate impact if the dependency is lost, degraded, compromised, or delivers corrupt data. Assess across confidentiality, integrity, availability, privacy, compliance, financial, human safety, and reputational dimensions as relevant. Distinguish short-term versus prolonged impact, and direct versus cascading impact.

### Step 6: Identify structural weaknesses in dependencies

Inspect for single points of failure, missing redundancy, concentration, common fault domains, excessive privileges, shared admin channels, poor monitoring, missing workarounds, and single-person reliance. Verify whether backup components are genuinely independent rather than sharing power, networking, credentials, cloud regions, or vendors.

### Step 7: Formulate risk scenarios

Connect risk sources, dependent components, events, consequences, and impacted objectives. Describe conditions causing impact to propagate. A solid scenario identifies which systems or processes are affected, which capabilities degrade, and which duration or condition makes consequences significant.

### Step 8: Verify with owners and evidence

Cross-check maps with engineering teams, process owners, data owners, vendor managers, and operations staff. Verify through configurations, logs, contracts, diagrams, test outputs, and direct observation. Mark verified facts separately from assumptions and assign confirmation owners.

### Step 9: Prioritize and update records

Prioritize remediation by criticality, propagation reach, replacement lead time, recoverability, concentration level, and residual risk. Update asset/dependency maps, the Risk Register, treatment plans, vendor records, and response playbooks per organizational procedures.

## 7. Dependency maps and fields to capture

Dependency maps can be represented as tables, flowcharts, or directed graphs. For smaller systems, relationship tables suffice. For larger landscapes, layered diagrams or directed graphs clarify shared components and propagation paths.

Each relationship record should capture:

| Field | Description |
|---|---|
| Dependent | Component or service requiring support |
| Dependency | Component providing capability or input |
| Dependent function | Data, authentication, compute, storage, notification, operations, or recovery |
| Direction and tier | Upstream/downstream; direct/indirect |
| Necessity level | Mandatory, conditional, degradable, or substitutable |
| Tolerable outage window | Duration the component can be unavailable before objectives suffer significantly |
| Criticality | Impact on services, data, obligations, and recovery capability |
| Owner / contact | Accountable person or unit and incident contact |
| Fallback option | Redundancy, manual procedure, alternative vendor, or workaround |
| Evidence and verification date | Diagrams, configurations, contracts, tests, logs, and check date |

Example relationship table:

| Dependent component | Dependency component | Function | Characteristics | Items to verify |
|---|---|---|---|---|
| Customer portal | Identity service | User authentication | Mandatory for login | Are emergency accounts and IdP-outage fallbacks in place? |
| Customer portal | Profile database | Read/write records | Mandatory | Do backups, restore tests, and segregated permissions exist? |
| Order service | Payment service | Capture funds and receive status | Mandatory for online checkout | Is reconciliation active on timeouts or ambiguous outcomes? |
| Monitoring system | Logging platform | Event collection | Critical for detection | Are logs lost if the shared platform fails? |
| Recovery workflow | Encryption key vault | Decrypt backups | Mandatory for encrypted restores | Do backup custodians and secure emergency access exist? |

Diagrams should include a legend and update date. Arrows must clearly indicate service or data delivery direction. Diagrams showing bare connecting lines without function or direction make failure impact analysis difficult.

## 8. Assessing single points of failure, concentration, and cascading impact

### 8.1. Single points of failure

A single point of failure is a component or condition whose loss disables a critical function due to the absence of an effective alternative. It may be a server, network zone, vendor, administrative account, encryption key, specialist, or sole approval step.

Not every solitary component is a single point of failure. Examine the impact of losing it, tolerable downtime, redundancy design, and tested failover. A single server is not a single point of failure if the service fails over automatically to an independent standby cluster; conversely, two redundant servers can still fail together if they share power or a fault domain.

### 8.2. Concentration dependency

Concentration dependency arises when multiple services, processes, or units rely on the same component, vendor, site, technology, or team. That element becomes capable of triggering widespread impact.

For instance, multiple apps sharing one identity platform means an outage there locks users out of numerous services simultaneously. Relying on one vendor can lower cost and complexity yet elevate concentration. Organizations must assess tolerance, substitutability, and continuity plans.

### 8.3. Cascading impact and common causes

*Cascading impact* occurs when a failure in one component propagates across dependency links and degrades other components. A *common cause* is a condition able to impair multiple seemingly independent components at once—such as regional power loss, propagated misconfiguration, expired root certificates, compromised shared admin credentials, or an outage at a common vendor.

To uncover these, ask:

- If this component fails completely, which services stop or degrade?
- If this component returns slow or corrupt data, can downstream consumers detect and handle it?
- Are backup options independent across sites, networks, identities, power, data, and vendors?
- How many environments can a single misconfiguration or bad update reach?
- Can the failing component be isolated while preserving essential functions?
- Do startup and recovery sequences contain circular or undocumented dependencies?

### 8.4. Example of cascading impact

Suppose an organization relies on the same identity service for its customer portal, support platform, operations console, and cloud administration portal. A configuration change in the identity service breaks authentication. Customers cannot sign in; support staff cannot open ticketing tools; operations engineers struggle to reach the admin console; recovery slows further because emergency break-glass accounts have never been tested.

The initial fault occurred in one service, yet impact cascaded widely because multiple functions depended on it. Analysis must record affected services, dependency severity, alternative admin paths, out-of-band communications, and recovery sequence. Evidence can include integration diagrams, IdP settings, login logs, drill records, and emergency account lists.

## 9. Linking dependency analysis to BIA, architecture, and vendor management

Dependency analysis complements other governance functions. Results should be reconciled across teams to avoid fragmented inventories or conflicting conclusions.

| Activity | Connection to dependency analysis | How results are used |
|---|---|---|
| Business Impact Analysis (BIA) | Identifies resources and services needed to sustain or recover processes | Feeds dependencies into impact analysis, RTO/RPO, and recovery order |
| Asset management | Identifies components, owners, classification, and lifecycle | Enriches asset records with dependency links and criticality |
| System architecture | Describes components, interfaces, data flows, and fault domains | Spots shared links, circular dependencies, and single points of failure |
| Vendor management | Assesses external services and supply chain reliance | Identifies critical vendors, fourth parties, audit rights, and exit plans |
| Business Continuity / Disaster Recovery | Defines prerequisites to sustain and restore operations | Shapes drill scenarios, recovery order, and fallback options |
| Change management | Assesses impact when adding, removing, or altering components | Updates dependency maps and evaluates risk pre-deployment |
| Incident management | Determines blast radius and involved components | Scopes containment, alerts proper contacts, and prevents recurrence |

BIA typically centers on disruption impact to business processes and recovery timelines. Dependency analysis adds clarity on which components are required for processes to operate and which links could cause recovery to fail. Both activities exchange data: BIA reveals critical dependencies; dependency maps keep BIA from missing supporting layers.

For vendors, trace sub-dependencies whenever feasible. A SaaS provider may rely on another vendor's cloud infrastructure, identity platform, or data center. While full visibility into deep tiers is not always accessible, require transparency aligned with criticality, reviewing assurance reports, incident notification clauses, audit rights, and vendor continuity plans.

## 10. Practice case: dependency analysis for a payment processing system

An enterprise operates an online payment system. Customers initiate transactions on the app; the system authenticates users, checks order status, sends payment requests to an external payment gateway, updates database status, and sends notifications.

### 10.1. Mapping the dependency chain

| Function | Dependencies | What happens if the dependency fails? |
|---|---|---|
| Login | Identity service, DNS, network | Customers cannot start transactions |
| Order check | Order database, pricing service | Transactions are rejected or use stale data |
| Payment processing | Payment gateway, network link, certificates | Transactions time out or status is not received |
| Status update | Database, message queue | Order status diverges from payment status |
| Notification | Email/SMS provider | Customers do not receive confirmation |
| Reconciliation | Gateway settlement reports, accounting system | Hard to verify whether transactions succeeded or failed |
| Recovery | Backups, encryption keys, admin accounts | Slow restore or unusable data |

### 10.2. Identifying risk scenarios

A notable scenario arises when connectivity to the payment gateway drops after the provider processes the charge but before the internal system receives the response. If the application automatically retries without idempotency or reconciliation, customers may be double-charged or order statuses may become inaccurate.

The scenario can be written as:

> Because connectivity to the payment provider can drop and transaction handling cannot verify final status, payment requests may be retried or order statuses updated inaccurately. This can result in duplicate charges, customer disputes, accounting discrepancies, and remediation costs.

Risk sources include network outages, vendor service faults, and incomplete timeout handling design. Critical dependencies are the payment gateway and status callback flow. The event is unconfirmed or duplicated transaction processing; consequences are financial discrepancies and degraded customer experience.

### 10.3. Proposed controls and evidence

The organization can enforce unique transaction IDs, idempotency mechanisms, controlled retry queues, status queries prior to retries, end-of-day reconciliation, and alerts for transactions stuck in unknown states past a threshold. Test connection drops at varying stages, log outbound requests and responses, verify access permissions, and retain reconciliation evidence.

For vendor dependencies, clarify SLAs, incident support channels, notification mechanisms, transaction query APIs, recovery times, and dispute handling duties. If the vendor cannot provide sufficient support capabilities, re-evaluate reliance and examine fallback providers or compensating controls.

## 11. Integrating results into risk registers and treatment plans

Dependency analysis should deliver actionable governance outputs. Depending on scope, outputs may include relationship maps, critical dependency lists, single-point-of-failure registers, vendor profiles, risk scenarios, control requirements, and improvement plans.

A dependency-related risk record might contain:

| Field | Example content |
|---|---|
| Objective / service | Maintain customer service portal |
| Dependent component | Centralized identity service |
| Dependency relationship | Both customer portal and support tools require the IdP for authentication |
| Risk sources | Misconfiguration, vendor outage, compromised admin account |
| Event | Identity service unavailable or rejecting valid authentications |
| Consequences | Customers cannot log in; staff struggle to assist; recovery time increases |
| Propagation scope | Customer portal, support system, and operations console |
| Existing controls | Monitoring, standby setup, emergency accounts, notification workflow |
| Gaps | Emergency accounts never rehearsed; standby shares same network zone |
| Actions | Test independent fallback, enhance monitoring and failover workflow |
| Owner / evidence | Service owner; architecture diagrams, logs, drill results |

Align proposed actions with the identified dependency path. For instance, if risk stems from multiple systems sharing one vendor, options include independent redundancy, reducing concentration, strengthening contracts, or improving portability. If risk stems from one person holding sole recovery knowledge, apply documentation, cross-training, and handover drills.

Dependencies do not always need elimination. Shared services or specialized vendors can raise efficiency and control quality. The right choice balances criticality, substitutability, contract terms, cost, and residual risk. The objective is understanding and governing dependencies commensurate with their importance.

## 12. Maintaining and updating dependency maps

Dependency maps quickly become stale unless integrated with change management and asset lifecycles. Relationships shift when apps migrate environments, vendors alter infrastructure, data moves regions, new APIs launch, staff change, or recovery plans evolve.

Update maps when:

- Creating, upgrading, replacing, or retiring a system or service.
- Adding APIs, data flows, service accounts, or partner integrations.
- Changing vendors, deployment regions, network architecture, or storage platforms.
- Modifying business workflows, recovery objectives, or data classifications.
- Incidents, near misses, failed recovery tests, or newly spotted single points of failure occur.
- Key personnel, administrative rights, or support vendors change.

Service owners should validate critical dependencies on an appropriate cadence. Architecture or operations teams can maintain technical maps; risk governance aggregates relationships relevant to business objectives and the risk register. For external dependencies, vendor owners should verify details via contracts, assurance reports, periodic reviews, and change notices.

Map quality can be tracked via metrics such as percentage of critical services with validated maps, percentage of critical dependencies with assigned owners, count of unaddressed single points of failure, critical vendors lacking exit plans, and percentage of system changes with updated dependency records. Metrics need clear definitions and scopes for comparison over time.

## 13. Common mistakes

- **Mapping only technical connections:** diagrams miss people, workflows, contracts, licenses, encryption keys, and recovery dependencies. Examine both technical and operational layers.
- **Checking only direct dependencies:** shared components several hops upstream can still trigger cascading impact. Trace critical indirect dependencies.
- **Confusing redundancy with independence:** two servers or links may share power, credentials, geographic region, or vendor. Always check common fault domains.
- **Underestimating fourth parties:** outsourced services often rely on underlying infrastructure or sub-processors. Demand transparency proportional to criticality.
- **Omitting the provided function:** writing "App A depends on App B" does not clarify which capability fails or how impact unfolds.
- **Overlooking corrupt or delayed data:** dependency goes beyond uptime. Inaccurate, tampered, or late data also creates risk.
- **Leaving fallback plans untested:** another vendor or manual procedure on paper does not prove failover can execute within required timelines.
- **Maps without owners or review dates:** without maintenance accountability, diagrams rapidly lose value.
- **Prioritizing solely by infrastructure size:** a small mandatory link can be more critical than a large easily replaced system.
- **Disconnecting findings from the Risk Register:** spotting a single point of failure without assigning actions, owners, and due dates rarely yields real improvement.

## 14. Self-check exercise

A hospital operates an electronic medical record system. The system runs on a cloud platform, authenticates through a centralized identity service, pulls lab results from the laboratory system, and stores encrypted backups. Only two staff members hold access to the recovery key vault. Both the identity service and the monitoring platform are operated by the same vendor.

Perform a dependency analysis for this scenario:

1. List at least five dependencies across different categories.
2. Identify upstream, downstream, direct, and indirect dependencies.
3. Point out potential single points of failure or concentration dependencies.
4. Describe one cascading impact scenario and the affected objectives.
5. State the evidence to collect for verification and three priority risk-reduction actions.

**Suggested answers:**

- Dependencies include the cloud platform, identity service, laboratory system, encryption key vault, staff with recovery access, monitoring service, and network connectivity.
- The identity service is a direct upstream dependency of the medical record system when called for authentication. The medical record system is downstream of the identity service. Data recovery relies indirectly on backups, the key vault, access rights, and skilled personnel.
- Two staff holding key vault access may pose a human single point of failure. Having the same vendor operate identity and monitoring creates concentration dependence. Verify whether both services share infrastructure or fault domains.
- If the vendor suffers an outage, clinicians cannot sign in to patient records and staff lose monitoring tools, delaying detection, coordination, and recovery. If the key vault becomes unreachable, encrypted backups cannot be restored. Impacted objectives include availability, integrity, and safeguarding patient data.
- Evidence includes architecture diagrams, contracts and SLAs, permission lists, authentication logs, standby zone settings, backup records, key-holder rosters, and recovery drill outputs. Priority actions include cross-training additional authorized staff, testing emergency break-glass access, and evaluating independent fallback options for identity/monitoring.

Do not conclude the vendor is definitely a single point of failure solely because one company runs both services. Verify architecture, fault domains, SLAs, and failover capability. Similarly, having two key holders does not guarantee recoverability if both are unreachable or approval workflows break down during an emergency.

## 15. Connecting dependency analysis to the risk governance cycle

Dependency analysis provides context to identify risk sources, frame events, and bound consequences. Results feed into likelihood and impact assessment, comparison against risk appetite, treatment selection, ownership assignment, and residual risk tracking.

```text
Select service, process, or asset
                ↓
        Map dependencies
                ↓
Assess criticality and substitutability
                ↓
Identify SPOFs, concentration, and common causes
                ↓
       Build risk scenarios
                ↓
Assess → Treat → Monitor residual risk
                ↓
        Update upon change
```

A useful dependency map must enable governance leads to answer: what does the service need to operate; which component can disrupt multiple objectives; how fast can the organization switch or recover; who is accountable; and what evidence proves fallback readiness. Answering these questions equips the organization to prioritize resources and govern information security risk across dependencies.
