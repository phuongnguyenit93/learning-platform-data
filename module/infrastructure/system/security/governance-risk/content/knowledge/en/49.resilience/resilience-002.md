# Important business service

## 1. What is an important business service?

An **important business service** is a service whose disruption or degradation beyond a threshold could cause intolerable impact to customers, users, markets, partners, or the organization's ability to fulfill its obligations. This concept focuses on the outcome the organization delivers to service recipients rather than looking solely at an individual application, department, or process.

An important business service is typically delivered across multiple units, processes, systems, data sets, personnel, facilities, and suppliers. For example, an online payment service may depend on customer-facing apps, authentication, payment gateways, fraud detection systems, databases, networks, cloud providers, partner banks, and operations teams. If one critical dependency stops working, customers may be unable to complete transactions even while most systems remain up.

Identifying important business services helps an organization focus resilience capabilities on the services with the greatest disruption consequences. The organization determines which services require priority protection, the maximum tolerable disruption level, which dependencies must be controlled, and how to prove the service can continue or recover under severe yet plausible scenarios.

Within the **SECURITY_GOVERNANCE_RISK** module, governing important business services connects impact assessments, the risk register, business continuity, disaster recovery, incident governance, supplier management, and monitoring. The objective is to protect service outcomes and dependent parties while establishing a basis for decision-making, accountability, and audit.

## 2. Focusing on service outcomes

To determine whether a service is important, the organization must describe the outcome customers or recipients need to achieve. Examples:

- Customers can pay for goods or services.
- Patients can book appointments and access necessary records.
- Employees can receive payroll on schedule.
- Citizens can submit applications or receive outcomes from a public service.
- Partners can send and receive transactions required to sustain the supply chain.
- Customers can access accounts and perform essential financial operations.

Descriptions like "CRM system," "operations department," or "production server cluster" are insufficient to define an important business service. Those are supporting systems, organizational units, or components. A service must be described from an end-to-end outcome perspective, including start point, end point, recipients, and completion criteria.

For example, "payment platform" is the name of a system or technology group. "Customers can complete payments successfully and receive transaction confirmation" is a service outcome. One service may use multiple platforms, and one platform may support multiple important services.

## 3. Distinguishing important business services from related concepts

| Concept | Focus | Example |
|---|---|---|
| Important business service | End-to-end outcome delivered to customers or recipients that could cause intolerable impact if disrupted | Customer completes a payment |
| Business process | Internal sequence of activities producing an output or supporting a service | End-of-day transaction reconciliation |
| Business function | Capability or responsibility of an organizational unit | Financial management, customer care |
| Product | Commercial package or value proposition offered to the market | Electronic payment account |
| IT service | Technology service supporting users or systems | Identity service, DNS, database |
| Application/system | Specific technology component | Mobile app, API gateway |
| Critical asset | Asset playing a critical role in service delivery | Transaction database |

A business process can support multiple services; a service can depend on multiple processes and IT services. Do not equate a system classified as "critical" with an important business service. A system may be critical because it underpins multiple services, but resilience assessment requires identifying the end-to-end service and the impact if its outcome can no longer be delivered.

### 3.1. Important business service vs. critical business function

Some organizations use the term "critical business function" to describe operations that must be maintained. Important business service emphasizes the outcome delivered to customers or recipients and the impact when that outcome is disrupted. The two concepts may overlap but do not always coincide. When using them, the organization should define terminology in internal methodology so different units do not classify things inconsistently.

## 4. Why identify important business services?

If every system and process is treated as equally important, an organization struggles to allocate resources and prioritize what to protect first. Identifying important business services helps:

- Focus investment on services whose disruption causes major impact.
- Clarify accountability boundaries and end-to-end service owners.
- Understand technical, human, data, site, and supplier dependencies.
- Establish impact tolerances grounded in acceptable impact levels.
- Prioritize BIA, BCP, DR, incident response, and resilience testing.
- Identify risk concentration points and single dependencies.
- Support decisions on risk acceptance, redundancy investment, or architectural change.
- Provide an auditable basis for reporting to leadership, customers, partners, and auditors.

Identifying important services also prevents two extremes: overlooking a high-impact service because it spans multiple units, or labeling too many systems as critical without evaluating end-to-end impact.

## 5. Criteria for determining criticality

Organizations need a clear, consistent, and approved methodology. Commonly evaluated criteria include:

| Criterion | Assessment question | Example impact |
|---|---|---|
| Customer impact | Do customers lose the ability to fulfill essential needs? | Unable to pay or access committed services |
| Scale and reach | How many people, organizations, or regions could be affected? | Many customers or multiple branches disrupted simultaneously |
| Time criticality | How quickly does impact escalate over time? | Transactions cannot be delayed until the next business day |
| Substitutability | Is there a practical alternative with sufficient capacity? | No alternative channel exists for transactions |
| Financial impact | How large could direct and indirect financial losses be? | Lost revenue, remediation costs, or compensation |
| Legal and contractual impact | Which obligations or commitments could be breached? | Missing service delivery or notification deadlines |
| Safety and wellbeing | Could disruption affect health, safety, or basic rights? | Healthcare or emergency support services unavailable |
| Market/system impact | Could the incident cascade to partners, markets, or linked services? | Interbank transactions affected |
| Vulnerable users | Do vulnerable user groups experience greater impact? | Users without viable alternative channels |
| Reputational impact | Could loss of trust cause lasting damage to the organization? | Customers stop using services after prolonged outages |

Do not simply sum criterion scores to reach an automatic conclusion. Impacts such as human safety, mandatory obligations, or loss of essential service capability can be decisive even if the number of affected individuals is small. Methodology must define thresholds, weights (if used), mandatory override criteria, and approval authority.

## 6. Defining service boundaries

A service must have clear boundaries so teams assess the same object. Scope descriptions should cover:

- Service name and end outcome.
- Customers, users, or service recipients.
- Legal entities and units accountable for delivery.
- Start point and end point of the service journey.
- Delivery channels and operating hours.
- Geographic regions and user segments.
- In-scope transaction types, data, and functions.
- Exclusions and rationale.
- Links to products, processes, and technology services.

For example, an "online payment" service might start when the customer initiates a payment instruction and end when the transaction is accepted or declined with a clear status. Scope must clarify whether refunds, disputes, reconciliation, or customer support are included. If those activities are managed as separate services, document the relationships between them.

### 6.1. Avoiding overly broad or overly narrow boundaries

Boundaries that are too broad, like "all banking operations," make specific thresholds and dependencies hard to define. Boundaries that are too narrow, like "payment API server," describe only a technical component and may miss the customer journey. Select a service granularity specific enough to measure impact yet broad enough to encompass all components needed to deliver the outcome.

### 6.2. Defining start and end points

For each service, determine:

1. What event initiates demand for the service?
2. Who initiates the request or transaction?
3. What steps must complete to deliver the outcome?
4. When is the service considered complete?
5. If incomplete, what impact does the recipient experience?
6. Are there exception, cancellation, refund, or manual handling flows?

Clear boundaries make it possible to measure disruption duration and determine when a component failure actually prevents the service from delivering its outcome.

## 7. Methodology for identifying important business services

This can be carried out in the following steps:

### Step 1. Collect the service inventory

Compile inventories of products, services, processes, customer commitments, technology services, and externally facing activities. Consult business units, operations, risk management, legal, and data owners.

### Step 2. Describe end-to-end outcomes

Write each service from the recipient's viewpoint: who needs what outcome, via which channels, and under what completion criteria. Avoid naming services after departments or systems.

### Step 3. Define boundaries

Document start points, end points, user groups, legal entities, regions, operating hours, data scope, and exclusions.

### Step 4. Analyze disruption impact

Evaluate impact over time, scale, user segments, substitutability, obligations, and cascading effects. Examine both partial degradation and total outage.

### Step 5. Assess substitutability and endurance time

Identify which channels customers can switch to, actual alternative capacity, and activation time. Do not treat manual workarounds as viable substitutes if staffing, data, or capacity are insufficient.

### Step 6. Rank and propose

Apply approved criteria, documenting rationale and confidence levels. Propose important services, monitored services, or out-of-scope services.

### Step 7. Cross-functional validation

Cross-check against customer data, contracts, BIA, risk register, architecture, and dependencies. Require owners to confirm boundaries, impacts, and classification outcomes.

### Step 8. Approve and publish

Submit the inventory to the appropriate authority for approval. Record version, effective date, approver, and review triggers.

### Step 9. Link to resilience governance

Assign service owners, set impact tolerances, build service maps, assess dependencies, establish continuity plans, and run scenario tests.

### Step 10. Review periodically and on change

Review when new products launch, or when markets, data, suppliers, architectures, operating models, or incidents alter understanding of impact.

~~~mermaid
flowchart TD
    A[Collect service inventory] --> B[Describe end-to-end outcomes]
    B --> C[Define boundaries and recipients]
    C --> D[Analyze disruption impact]
    D --> E[Assess substitutability]
    E --> F[Apply ranking criteria]
    F --> G[Cross-functional validation]
    G --> H[Approve inventory]
    H --> I[Set impact tolerances and build service maps]
    I --> J[Test and review]
~~~

## 8. What is impact tolerance?

**Impact tolerance** is the maximum level of disruption or degradation an organization determines it can tolerate for a service before the impact becomes intolerable. Thresholds must be grounded in consequences for customers, service recipients, and the organization, rather than current technical capabilities or easily met internal targets.

Impact tolerance can be expressed as outage duration, volume of unprocessed transactions, failed request rate, number of affected people, backlog size, level of functional degradation, or a combination of multiple metrics.

For example, a payment confirmation service may have both a maximum outage duration threshold and a threshold for pending/stalled transactions. Measuring uptime alone may miss cases where the system still responds but produces wrong confirmations or fails to finalize transactions.

### 8.1. Impact tolerance is not RTO

Related concepts serve different purposes:

| Concept | Meaning | Question |
|---|---|---|
| Impact tolerance | Maximum acceptable impact threshold for a service | At what point does customer impact become intolerable? |
| RTO – Recovery Time Objective | Target time to recover a system, process, or service after disruption | How quickly must it be recovered? |
| RPO – Recovery Point Objective | Time-based amount of data loss acceptable during recovery | What is the maximum timeframe of data loss tolerated? |
| MTPD/MAO | Maximum period of disruption or outage an organization can bear before severe consequences | How long can the organization withstand the disruption? |
| SLA | Service level committed to customers or partners | What service level has the organization committed to deliver? |
| SLO | Internal or technical service level objective | What measurement target do operations teams set? |

RTO and RPO are vital targets for technology and data recovery. They must support keeping the service within impact tolerance, but they do not replace impact tolerance. A service can recover within RTO yet still cause intolerable impact due to transaction backlogs, data discrepancies, or excessive customer wait times.

### 8.2. Impact tolerance is not a standalone uptime commitment

Uptime measures the technical status of a component but does not fully reflect service outcomes. The organization must check whether the service can complete transactions, provide accurate data, process in the right sequence, and support customers. A system that is "up" yet returns erroneous results can still cause the service to fail.

## 9. Setting impact tolerances

Setting thresholds requires participation from service owners, business owners, risk owners, operations, technology, and relevant functions.

### 9.1. Time-based impact analysis

Describe impact as disruption duration increases across time intervals. For example:

- Initial phase: some transactions slow down and can be retried.
- Later: backlog grows, customers begin contacting support.
- Next: partners cannot complete dependent processes, losses accrue.
- Extended phase: the organization fails commitments or obligations, impact spreads widely.

Milestones must be grounded in data, experience, obligations, and realistic analysis. Do not adopt an existing RTO as impact tolerance without analyzing consequences.

### 9.2. Selecting metrics

A single service may require multiple metrics:

- Continuous duration during which the service cannot deliver its outcome.
- Number of transactions unable to complete or stuck in pending state.
- Failed request rate within a measurement window.
- Number of affected customers or organizations.
- Backlog volume and time required to clear the backlog.
- Volume of lost, corrupted, or unreconciled data.
- Duration during which essential data is inaccessible.
- Availability and actual capacity of alternative channels.

Metrics must have clear definitions, units, data sources, measurement windows, alert thresholds, and owners.

### 9.3. Considering affected groups

Impact is not distributed evenly. A service might continue working for most customers while cutting off vulnerable user groups. Assess users with few alternatives, time-sensitive customers, users requiring special assistance, and critical service recipients.

### 9.4. Threshold approval

Impact tolerances must be approved by the appropriate authority with documented rationale, version, effective date, and accountable owner. Thresholds must be reviewed when services, customers, obligations, markets, or operating models change.

## 10. Service mapping – end-to-end service mapping

Service mapping describes how a service is delivered through people, processes, technology, data, facilities, and third parties. The goal is to understand which dependencies can disrupt the service and how impact propagates.

A service map may cover:

1. **People:** personnel, roles, skills, shifts, deputies, and decision authorities.
2. **Process:** business workflows, controls, operating guides, and manual workarounds.
3. **Technology:** applications, infrastructure, networks, cloud, databases, APIs, devices, and shared platforms.
4. **Information and data:** transaction data, configurations, logs, keys, backups, and operational information.
5. **Facilities:** offices, data centers, power, telecoms, and work locations.
6. **Third parties:** cloud providers, SaaS, partner banks, subcontractors, and support providers.
7. **Governance:** owners, approvals, contracts, audit rights, escalation procedures, and monitoring mechanisms.

### 10.1. Mapping by service flow

Start from the customer request and trace every step producing the outcome. For a payment service:

1. Customer initiates a transaction in the application.
2. Identity service authenticates the user.
3. System checks balance and limits.
4. Fraud prevention mechanism evaluates the transaction.
5. Payment gateway sends the request to the payment partner.
6. System receives the outcome and updates the transaction ledger.
7. Customer receives confirmation and receipt.
8. Reconciliation and discrepancy resolution activities run.

Each step must link to processes, people, applications, data, vendors, and controls. Do not draw infrastructure diagrams alone, as they may omit business steps and decision points.

### 10.2. Identifying failure points and dependency paths

For each component, ask:

- If this component stops working, can the service continue?
- Are there substitutes and standby capacity?
- Is data synchronized and consistent?
- Who has authority to switch to the fallback option?
- How long does fallback activation take?
- Has the option been tested under realistic conditions?
- Does a single supplier or region underpin multiple components?

A component need not be a large system to be a single point of failure—for example, a single admin account, an expiring certificate, or a single person who knows how to recover.

## 11. Assessing dependencies and concentration risk

**Concentration risk** arises when multiple services or components rely on the same supplier, site, platform, team, or technology. An incident at a concentration point can affect multiple services simultaneously.

Examples:

- Multiple applications sharing one identity provider.
- Multiple services depending on one cloud region.
- Critical systems sharing a single telecommunications carrier.
- One subcontractor operating logging or backups for multiple vendors.
- Only one small team holding access and knowledge to recover the platform.

When building a service map, document shared relationships across services and identify cascading impacts. Having individual DR plans per service does not guarantee the organization can recover if all those plans depend on the same underlying platform.

### 11.1. Assessing substitutability

A dependency is considered substitutable only if the alternative:

- Is approved and can be activated within the required timeframe.
- Has sufficient capacity and access rights.
- Has the necessary data, configurations, and information.
- Does not introduce greater risk.
- Has trained personnel.
- Has been tested with supporting evidence.

A contract with a second supplier or a data replica does not by itself prove switchover capability. Time, capacity, compatibility, usage rights, and real-world conditions must be verified.

## 12. Linking important business services to BIA and BCP

**Business Impact Analysis (BIA)** evaluates consequences when operations or services are disrupted, establishing recovery priorities and resource needs. Important business services provide the end-to-end objects for BIA analysis.

The workflow can connect as follows:

- Identify services and outcomes to protect.
- Assess time-based impact and affected groups.
- Define impact tolerances and recovery objectives.
- Build service maps and identify dependencies.
- Develop business continuity plans (BCP) and disaster recovery plans (DRP).
- Test plans and verify ability to stay within tolerance.

BCP focuses on maintaining business operations at an acceptable level during disruption. DRP focuses on recovering technology and data. Both plans must coordinate because restoring systems does not automatically restore the entire service.

## 13. Designing service continuity and recovery plans

Resilience plans must be built on service maps and impact tolerances. They may include:

- Infrastructure, network, region, or site redundancy.
- Data replication and protected backups.
- Manual operating procedures or alternative channels.
- Backup suppliers and support terms.
- Alternate staffing and cross-training.
- Switchover, failover, and rollback procedures.
- Prioritization mechanisms for transactions or customer segments when capacity is constrained.
- Customer notification and support methods during disruption.
- Data recovery and reconciliation procedures once the service returns.

### 13.1. Do not equate backups with resilience

Backups help restore data, but do not ensure applications, identity, networks, staffing, and processes can continue operating. An untested backup may fail to restore within the needed timeframe. Resilience must address the end-to-end ability to deliver the service outcome.

### 13.2. Designing degraded mode

In some cases, a service can deliver partial functionality instead of stopping completely. Examples:

- Pausing non-essential features while keeping inquiry/lookup capabilities up.
- Throttling transaction volume to protect the system.
- Switching to manual processing with limits and additional controls.
- Prioritizing urgent transactions or user groups.

Degraded mode requires activation criteria, defined scope, an owner, time limits, risk controls, and criteria for returning to normal operation. Do not use degraded mode if it corrupts data or violates mandatory obligations.

## 14. Testing service resilience

Having plans on paper is not enough. Organizations must test whether services can continue or recover under severe yet plausible scenarios.

### 14.1. Developing scenarios

Scenarios may include:

- Loss of a cloud region or physical site.
- Outage of a critical supplier.
- Identity provider unavailability.
- Network or telecommunications loss.
- Ransomware or incidents rendering data inaccessible.
- Compromised administrative accounts or disabled access.
- Prolonged shortage of key personnel.
- Simultaneous disruption of multiple shared dependencies.
- Data corruption or inability to reconcile.

Scenarios must define severity, duration, scope, and assumptions clearly. It is not necessary to assume every disaster strikes simultaneously, but tests should check shared dependencies that could defeat multiple redundancy measures at once.

### 14.2. Testing formats

| Format | Description | Evidence |
|---|---|---|
| Tabletop exercise | Group discusses scenario, decisions, and responsibilities | Minutes, decisions, gaps |
| Walkthrough | Stepping through a plan to verify details and information | Checklists, documents, validation notes |
| Technical test | Testing failover, restore, rerouting, or standby configuration | Logs, test outputs, timings |
| Simulation | Controlled scenario simulation to test coordination | Timelines, actions, bottlenecks |
| End-to-end service test | Testing service outcomes from start point to end point | Transaction rates, timings, data, responses |

### 14.3. Evaluating results against impact tolerance

Results must be compared against approved thresholds:

- How long was the service disrupted?
- How many users or transactions were affected?
- Was any data lost or corrupted?
- Did alternative channels meet actual demand?
- Did recovery time stay within tolerance?
- Did any dependencies fail to recover as assumed?
- Were decisions and communications executed properly?

If tolerance is breached, identify root causes, assess risk, create remediation plans, and retest. Do not relax tolerances simply to make test results pass; any threshold adjustment requires impact analysis and appropriate independent approval.

## 15. Governance and responsibilities

| Role | Responsibilities |
|---|---|
| Board / Executive leadership | Approve direction, risk appetite, and impact tolerances; oversee critical services |
| Important business service owner | End-to-end accountability for definition, scope, tolerance, service map, and improvement plans |
| Business process owner | Manage processes delivering service outcomes and workarounds |
| Risk owner | Assess risks, residual risk, treatment, and decisions within authority |
| Technology / service owner | Manage applications, infrastructure, capacity, operations, and recovery |
| Data owner | Define data, classification, quality, access rights, and recovery |
| Vendor manager | Manage supplier dependencies, contracts, evidence, and escalation |
| Business continuity manager | Coordinate BIA, BCP, exercises, and continuity plans |
| Security team | Assess threats, controls, incident response, and security evidence |
| Internal audit / assurance | Perform independent assurance per assigned scope and plan |

Each important business service needs a single end-to-end owner even when multiple teams contribute to delivery. The owner does not have to execute every task personally, but is accountable for ensuring dependencies, decisions, and actions are coordinated.

## 16. Monitoring and managing service changes

Service inventories and service maps must be updated when:

- New products, channels, or customer segments launch.
- Service boundaries, legal entities, or regions change.
- Architecture, cloud, networks, or shared platforms change.
- Vendors/subprocessors are added, replaced, or terminated.
- Processes, key personnel, or on-call models change.
- Incidents, exercises, or audits reveal previously unknown dependencies.
- Impact tolerances, obligations, or substitutability change.

All material changes must be assessed through change governance. Update service maps, BIA, risk register, BCP/DRP, vendor register, and control mappings when impacted.

### 16.1. Monitoring metrics

Metrics may include:

- Service delivery duration and outage duration.
- Count of incomplete transactions or requests.
- Success rates across primary and alternative channels.
- Backlog age and time to clear backlogs.
- Count of critical dependencies lacking tested workarounds.
- Count of open findings on service maps or controls.
- BCP/DR testing status and overdue actions.
- Count of vendor incidents affecting the service.
- Count of alert threshold or impact tolerance breaches.

Each metric requires a definition, source, cadence, threshold, owner, and action upon breach. Do not monitor infrastructure uptime alone if business outcomes can fail while systems still respond.

## 17. Practical example: online payment service

### 17.1. Service description

An organization provides a service enabling customers to pay online and receive transaction confirmation. The service operates via web and mobile apps, integrating with an identity system, account management system, payment gateway, and partner banks.

The outcome to protect is that customers can initiate transactions, authenticate, have transactions processed accurately, and receive a final status. Merely rendering the UI or accepting requests without confirming outcomes does not count as service completion.

### 17.2. Impact analysis

If the service is disrupted:

- Customers cannot complete payments.
- Orders or transactions may get stuck.
- Merchant partners cannot confirm orders.
- Backlogs grow and require manual reconciliation.
- Risk of duplicate transactions or inconsistent states arises during recovery.
- Support receives high inquiry volume and must notify customers.

### 17.3. Illustrative impact tolerance

The thresholds below illustrate structure only and are not universal standards:

| Metric | Illustrative threshold | Measurement method |
|---|---|---|
| Duration service cannot complete transactions | Not exceeding 60 continuous minutes | Synthetic test transactions and processing status monitoring |
| Abnormal failed transaction rate | Not exceeding approved threshold in a 15-minute window | Ratio of valid transactions failing to complete |
| Transactions in unknown state | Must be reconciled within defined deadline | Pending transaction count and backlog age |
| Loss of confirmed transaction data | Zero loss of successfully recorded transactions | Ledger, log, and backup reconciliation |
| Customer support capability | Notification and status lookup channels must remain available via standby plan | Alternative channel checks and throughput verification |

Final impact tolerances must be based on impact analysis, actual data, obligations, and formal approval. If a metric breaches threshold, the service requires escalation and activation of defined plans.

### 17.4. Condensed service map

| Service step | Component | Dependencies | Key controls |
|---|---|---|---|
| Initiation | Web/mobile app | CDN, DNS, network | Application protection, availability monitoring |
| Authentication | Identity provider | MFA, directory, federation | IAM, logging, credential protection |
| Transaction check | Payment service | Database, risk engine | Authorization, integrity checks |
| Payment processing | Payment gateway | Vendor, partner bank | Vendor monitoring, API security |
| Outcome recording | Transaction ledger | Database, message queue | Replication, backup, reconciliation |
| Notification | Notification service | Email/SMS/push vendor | Retry, delivery monitoring |
| Reconciliation | Operations process | Ledger, partners | Segregation of duties, audit trail |

### 17.5. Test scenario

The organization tests a scenario where the payment gateway becomes unavailable while internal apps and systems remain operational. The team evaluates:

- Does the system detect the gateway failure?
- Are transactions moved to a safe state or duplicated?
- Can traffic fail over to a backup partner?
- Is transaction data kept consistent?
- Do customers receive accurate notifications?
- Can operations reconcile after recovery?
- Do duration and affected transaction counts stay within impact tolerance?

If testing shows failover to the backup partner cannot occur within tolerance, review capacity, contracts, technical integration, and manual procedures. Results must generate actions with owners, due dates, and retesting.

## 18. Important business service record template

The YAML below illustrates a record structure. IDs, dates, tolerances, and figures are illustrative for study purposes and must be replaced with verified, approved data.

~~~yaml
service:
  service_id: IBS-PAY-001
  name: Online Payment Service
  description: >-
    Enables customers to initiate, authenticate, and complete payment transactions,
    and receive final transaction status.
  service_outcome: Customers complete payments successfully or receive a clear decline status
  service_owner: Payment Service Owner
  business_unit: Digital services
  legal_entities:
    - Service-providing legal entity
  channels:
    - Web
    - Mobile
    - Partner API
  customer_groups:
    - Retail customers
    - Merchant partners
  operating_window: 24x7
  importance_status: Important
  approval:
    approver: Delegated Risk Committee
    approved_date: 2026-12-03
    version: 1.0

scope:
  start_event: Customer initiates transaction
  end_event: Transaction reaches final status and notification is delivered
  included:
    - Customer authentication
    - Transaction checks
    - Processing via payment gateway
    - Outcome recording and notification
    - Transaction reconciliation
  exclusions:
    - Partner merchant sales services

impact_tolerance:
  - metric: Maximum continuous service disruption
    threshold: 60 minutes
    measurement: Synthetic test transaction monitoring and service status tracking
  - metric: Unknown transaction backlog
    threshold: Not exceeding approved threshold
    measurement: Pending transaction count and backlog age
  - metric: Confirmed transaction data loss
    threshold: Zero confirmed transactions lost
    measurement: Ledger and log reconciliation
  approval_owner: Risk committee
  review_trigger:
    - Service or customer segment change
    - Payment gateway change
    - Major incident

dependencies:
  people:
    - SOC on-call
    - Payment operations
    - Platform engineering
  processes:
    - Transaction processing
    - Reconciliation
    - Incident response
  technology:
    - Mobile and web applications
    - Identity provider
    - Payment gateway
    - Transaction database
    - Message queue
    - Monitoring platform
  third_parties:
    - Cloud provider
    - Payment gateway provider
    - Banking partner
    - Notification provider

risks:
  - risk_id: RSK-PAY-AVAIL-01
    scenario: Payment gateway outage prevents transaction completion
    owner: Payment service risk owner
    treatment: Redundant provider and tested failover
  - risk_id: RSK-PAY-DATA-01
    scenario: Transaction state becomes inconsistent during recovery
    owner: Data owner
    treatment: Durable messaging and reconciliation

resilience:
  continuity_plan: BCP-PAY-01
  recovery_plan: DR-PAY-01
  test_frequency: Per approved schedule
  last_test_date: 2026-11-15
  open_actions:
    - action_id: ACT-PAY-01
      description: Test failover to backup payment gateway
      owner: Payment platform team
      status: Planned

review:
  next_review_date: 2027-03-03
  triggers:
    - Architecture or supplier change
    - Impact tolerance change
    - Threshold breach incident
    - Obligation or service scope change
~~~

Actual records must link to BIA, risk register, service map, BCP/DRP, vendor register, and test evidence. Do not use illustrative values as operational tolerances or commitments without approval.

## 19. Change management and service inventory review

The important business service inventory is not static. Organizations must review it when:

- Launching or retiring products, services, or channels.
- Changing customer segments, markets, or legal entities.
- Expanding data types or processing purposes.
- Migrating platforms, cloud, locations, or suppliers.
- Changing processes, capacity, operating hours, or commitments.
- An incident reveals greater actual impact than initially assessed.
- Testing shows tolerances cannot be met.
- Obligations, contracts, or risk appetite change.

Changes must update service descriptions, boundaries, impact tolerances, service maps, and linked plans. If a newly identified service is classified as important, assign an owner and incorporate it into BIA, resilience testing, and reporting cycles.

## 20. Common mistakes when identifying important business services

| Mistake | Consequence | How to improve |
|---|---|---|
| Labeling an application an important service | Misses end-to-end outcomes and external dependencies | Describe services by recipient needs and outcomes |
| Defining service boundaries too broadly | Unable to measure impact or assign clear owners | Split into measurable outcomes while preserving links between services |
| Defining boundaries too narrowly by server | Misses service journey and cascading effects | Map the service end-to-end |
| Looking only at revenue | Ignores safety, customer rights, obligations, and societal impact | Use multi-dimensional impact criteria |
| Classifying every system as important | Unable to prioritize resources | Distinguish service, process, IT service, and asset |
| Setting tolerance equal to current RTO | Threshold reflects existing capability rather than acceptable impact | Analyze impact independently before setting recovery targets |
| Measuring uptime only | Misses erroneous transactions, lost data, or backlogs | Use service-outcome and impact metrics |
| Assuming manual workarounds always work | Plans lack staffing or capacity during incidents | Test capacity and activation conditions |
| Failing to identify shared dependencies | Multiple services fail together when one vendor or platform goes down | Analyze concentration risk and shared dependencies |
| Building service maps only once | Diagrams become stale after changes | Review on events and through change governance |
| Not assigning an end-to-end owner | Teams shift responsibility onto each other | Appoint a service owner and RACI |
| Testing only components | Unknown whether end-to-end service meets tolerance | Conduct end-to-end service testing |
| Lowering tolerance after failed tests without analysis | Masks resilience gaps | Perform impact analysis, get approval, and record rationale |

## 21. Practical exercise

An enterprise provides a service booking and payment platform for customers. The platform consists of a mobile app, identity service, booking system, payment gateway, database, and SMS provider. When SMS goes down, customers do not receive confirmation codes; when the payment gateway goes down, customers cannot complete payment; when the booking database fails, staff cannot confirm appointments.

Complete the following tasks:

1. Propose an end-to-end service outcome description and define boundaries.
2. Distinguish the business service from applications, processes, and IT services.
3. Assess criticality based on customer impact, time criticality, substitutability, and obligations.
4. Identify dependencies across people, processes, technology, data, and vendors.
5. Propose an impact tolerance with at least three metrics, including units and measurement methods.
6. Distinguish impact tolerance from RTO, RPO, and SLA.
7. Identify concentration risks and single points of failure.
8. Propose continuity/degraded-mode and recovery approaches.
9. Design a severe yet plausible test scenario.
10. Specify owners, evidence, and review cadence.

**Analysis hint:** The service should be described by the outcome that customers can book appointments and complete payments, then receive confirmation. SMS may be one confirmation channel, so evaluate whether an alternative channel exists; the payment gateway and database may be direct dependencies preventing completion. Tolerances should consider duration unable to book, pending request volume, unknown-state transactions, and manual handling capacity. Database RTO does not replace impact thresholds for the full journey. Test scenarios should examine simultaneous loss of the gateway and reconciliation capability, or loss of the shared identity service. Compare results against tolerances, log gaps, and retest after remediation.

## 22. Pre-approval checklist for an important business service

- [ ] Service is described by the end-to-end outcome for customers or recipients.
- [ ] Start point, end point, and scope are defined.
- [ ] Customer segments, legal entities, regions, and delivery channels are documented.
- [ ] Criticality criteria are justified and consistently applied.
- [ ] Time-based impact and vulnerable user groups are considered.
- [ ] Substitutability is evaluated using actual capacity.
- [ ] Impact tolerance specifies metrics, thresholds, units, measurement windows, and owner.
- [ ] Impact tolerance is distinguished from RTO, RPO, MTPD, and SLA.
- [ ] Service map covers people, process, technology, data, facilities, and third parties.
- [ ] Shared dependencies and concentration risks are identified.
- [ ] Shared responsibility and vendor evidence are reviewed.
- [ ] BCP, DRP, incident response, and change governance are linked.
- [ ] Test scenarios reflect severe yet plausible situations.
- [ ] Test results are compared against impact tolerance.
- [ ] Gaps have owners, actions, deadlines, and verification criteria.
- [ ] Service owner and approval authority are defined.
- [ ] Inventory, service map, and tolerance have review schedules and update triggers.

## 23. Conclusion

An important business service is defined by the end-to-end outcome an organization delivers and the intolerable impact if that service is disrupted or degraded. To govern such services, an organization must define boundaries, assess criticality, set impact tolerances, build service maps, and identify dependencies alongside concentration risks. BIA, BCP, DR, incident response, and testing plans must connect to actual services. With clear owners, metrics, evidence, and review mechanisms, organizations can prioritize resources appropriately, test end-to-end resilience, and make decisions grounded in impact on customers and stakeholders.
