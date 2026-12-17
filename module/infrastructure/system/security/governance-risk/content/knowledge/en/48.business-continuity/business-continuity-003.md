# Critical business service

In the **Business Continuity** chapter, a **Critical Business Service (CBS)** is a business service whose disruption beyond the organization's tolerance threshold would cause unacceptable impact on customers, users, markets, organizational obligations, or essential operations. Properly identifying critical services enables the organization to focus impact analysis, manage dependencies, and build capabilities to sustain or recover the most important outcomes when disruption occurs.

In the **SECURITY_GOVERNANCE_RISK** module, critical business service governance connects Business Impact Analysis (BIA), risk management, asset management, information security, vendor management, and business continuity planning. Units must understand to whom a service is delivered, which outcomes must be sustained, what disruption duration can be tolerated, which resources support the service, and what scenarios could cause service failure. A list of important applications or highly classified systems is insufficient to define a CBS; the starting point must be the service itself and the impact on service recipients.

## 1. What is a Critical Business Service?

A **Critical Business Service** is a service provided by the organization to customers, users, partners, or a beneficiary group that is critical enough that prolonged disruption or severe degradation could cause unacceptable consequences.

A business service typically delivers a recognizable outcome to the recipient, such as:
- Customers can execute and receive confirmation of payments.
- Citizens can access essential public services.
- Patients can be admitted and treated.
- Customers can access and manage their accounts.
- Business units can receive, process, and fulfill orders.
- Employees can receive salaries on schedule.
- Partners can send and receive transaction data per commitments.

Criticality does not depend solely on revenue. A service generating little direct revenue may still be critical if it involves human safety, customer rights, legal obligations, market functioning, or maintaining essential operations.

A CBS can be described using four elements:
1. **Service recipients:** customers, users, partners, agencies, or beneficiary groups.
2. **Service outcome:** what recipients need to obtain or accomplish.
3. **Delivery scope and conditions:** channels, locations, operating hours, customer segments, and service levels.
4. **Disruption impact:** consequences over time and levels of degradation.

## 2. Distinguishing Critical Business Service from other concepts

The concepts below are related but not interchangeable.

| Concept | Focus | Example |
|---|---|---|
| Critical Business Service | Important service outcome delivered to recipients | Processing payments for customers |
| Business Process | Sequence of activities producing an outcome | Order intake, validation, posting, and reconciliation |
| Product | Product or value package offered | Digital banking app |
| Business Function | Internal function or department | Operations, finance, customer service |
| IT Service | Technology capability supporting users or systems | Identity service, API gateway, database |
| Application / System | Technology component executing functionality | Transaction processing system |
| Critical Asset | Asset requiring protection because it affects objectives | Transaction database or signing keys |
| Critical Activity | Activity whose disruption significantly impacts operations | Authenticating and recording transactions |

One CBS may be supported by multiple processes, systems, and units. Conversely, one system may support multiple CBS. Therefore, a list of important applications should not be treated as a list of critical business services.

For example, a digital banking app is a delivery channel. Business services may include checking balances, transferring funds, and making payments. If the app malfunctions but customers can still transfer funds via another channel, the impact on the funds-transfer service differs from when all payment processing capacity is disrupted.

## 3. Why identify Critical Business Services?

Identifying CBS enables the organization to know what to prioritize maintaining when resources are constrained or major disruption occurs.

Key objectives:
- Identify services capable of causing severe impact if disrupted.
- Focus BIA and risk assessments on critical business outcomes.
- Define acceptable disruption limits and degradation levels.
- Identify dependent systems, data, people, locations, and suppliers.
- Determine recovery sequence and resource allocation.
- Design appropriate business continuity and recovery arrangements.
- Clarify accountability of service owners and supporting units.
- Establish the basis for scenario testing and resilience evaluation.
- Support reporting to leadership, customers, auditors, and regulatory authorities where applicable.

Without defining services at the outcome level, an organization may invest in restoring a system quickly yet remain unable to deliver the service due to missing personnel, data, suppliers, or business processes.

## 4. Principles for identifying critical services

Identifying CBS should adhere to the following principles:

- **Start from service recipients:** define the outcome customers or beneficiaries need.
- **Evaluate by impact:** criticality is determined by disruption consequences, not simply cost or technical complexity.
- **Evaluate over time:** impact may escalate over minutes, hours, or days.
- **Consider partial degradation:** a service may still run but at reduced capacity, quality, or scope.
- **Include all delivery channels:** applications, branches, call centers, APIs, and manual processes.
- **Trace cross-organizational dependencies:** include suppliers, subcontractors, and shared services.
- **Evidence-based with approvers:** criticality decisions must rest on data, assumptions, and authority.
- **Review upon change:** a service may become more critical as it scales, adds data, or shifts business models.
- **Avoid isolated evaluation:** consider simultaneous impacts across multiple services sharing resources.

## 5. Criteria for assessing criticality

The organization must define criteria aligned with context, risk appetite, and applicable obligations. Typical dimensions include:

| Assessment Dimension | Questions to Answer |
|---|---|
| Customers and beneficiaries | How many people are affected? Do they have alternatives? |
| Safety and health | Could disruption cause harm or delay essential services? |
| Financial | What level of losses, stalled transactions, or remediation costs could arise? |
| Legal and compliance | Are mandatory obligations, deadlines, or operating conditions affected? |
| Market and partners | Could supply chains, settlements, or partner operations be disrupted? |
| Reputation and trust | What degree of trust loss and long-term impact could occur? |
| Internal operations | Which functions cannot continue when the service stops? |
| Data | Is there risk of data loss, corruption, unavailability, or exposure? |
| Substitutability | Are feasible alternate channels, suppliers, or workarounds available? |
| Geographic scope | Does the incident affect one site, one region, or the entire organization? |

Each criterion needs clear scales and thresholds. For example, customer impact may be measured by count, customer type, essentiality, and outage duration. Legal impact must record specific obligations and consequences rather than merely labeling them "high."

## 6. Distinguishing criticality from business priority

**Business priority** reflects priority order in planning or resource allocation. **Criticality** reflects the severity of consequences if a service is disrupted.

A project may carry high priority due to launch deadlines, yet the launched service may not be a CBS. Conversely, a service running stably for years may be a CBS despite having no active change projects.

When compiling the inventory, separately record:
- Service criticality level.
- Recovery priority during an incident.
- Dependency depth and substitutability.
- Current risk level.
- Approved recovery requirements.

A single composite score should not replace all decisions. A high-impact service with strong fallback options may follow a different recovery strategy than an equally impactful service with no viable substitute.

## 7. Defining service boundaries

A service can be assessed consistently only when its boundaries are clearly defined.

Document:
- Service name and delivered outcome.
- Customer or beneficiary segments.
- Service start and end points.
- Delivery and support channels.
- Locations, regions, and operating hours.
- In-scope products or features.
- Core processes and supporting activities.
- Owning unit and participating units.
- Success, degradation, and failure conditions.
- Involved external services or suppliers.

Boundaries should be expressed in terms of outcomes visible to recipients. For example, the "online payment execution" service may start when a customer submits a valid payment instruction and end when the result is confirmed, recorded, and accurately reflected to relevant parties. This boundary may span authentication, limit checks, transaction processing, payment network connectivity, ledger posting, and outcome notification.

## 8. Defining service levels and degraded states

A service does not merely have two states—operational or down. Delivery levels must be described to evaluate impact accurately.

Examples:
- **Normal operation:** meets full scope, quality, and committed response times.
- **Degraded:** still operating, but slower, missing features, or capped in transaction volume.
- **Minimum sustained operation:** processes only priority transaction types or segments.
- **Single-channel outage:** one channel is down while another still serves demand.
- **Complete outage:** unable to deliver the service outcome.
- **Partial recovery:** service resumes, but backlogs or constraints persist.

The minimum acceptable service level (Minimum Business Continuity Objective or equivalent term per the organization's methodology) must be established. The minimum level must suffice to prevent unacceptable impact, without necessarily matching normal capacity.

## 9. Business Impact Analysis for Critical Business Services

**Business Impact Analysis (BIA)** is the process of analyzing how disruption affects organizational activities and objectives over time, thereby determining priorities, recovery requirements, and needed resources.

For a CBS, BIA should focus on:
1. Service outcome and recipient groups.
2. Impact severity when the service degrades or stops.
3. Rate of impact escalation over time.
4. Maximum tolerable disruption duration.
5. Minimum service level to maintain.
6. Data and transactions requiring preservation.
7. Required resources and dependencies.
8. Alternate options or manual processing.
9. Consequences of out-of-order recovery.
10. Conditions for returning to normal operation.

BIA requires participation from business owners, operations, technology, security, risk, compliance, vendor management, and relevant units. IT should not unilaterally determine service criticality based solely on system architecture.

## 10. Assessing impact over time

Disruption impact typically increases with duration. A service may tolerate minutes of interruption yet cause major harm if it stretches across many hours.

Example of impact progression:

| Disruption Duration | Potential Impacts |
|---|---|
| 0–15 minutes | Rising transaction errors, user retries, queues begin building |
| 15–60 minutes | Customers fail to complete transactions, call center receives surging inquiries |
| 1–4 hours | Backlogs grow, partners affected, manual workarounds initiated |
| 4–8 hours | Service commitments or business deadlines may be breached |
| 8–24 hours | Financial losses, widespread impact on customers and partners |
| Over 24 hours | Legal consequences, trust erosion, and severe threat to operational continuity |

These intervals only illustrate the analysis method. Organizations must construct impact curves from actual data, contracts, obligations, and service characteristics. Some services have very short tolerance thresholds; others can operate longer via alternate arrangements.

## 11. Impact tolerance, MTPD, RTO, and RPO

Timeframe objectives must be distinguished to prevent misuse across BIA and recovery plans.

| Term | Meaning | Question Answered |
|---|---|---|
| Impact tolerance | Maximum disruption or degradation an organization can tolerate before harm becomes unacceptable | How much disruption can the service withstand before causing unacceptable harm? |
| MTPD / MAO | Maximum tolerable disruption duration per the organization's BCP methodology | After how long does the activity become unacceptable? |
| RTO | Target time to restore a system, process, or service after disruption | How soon must it be restored? |
| RPO | Maximum acceptable data loss, expressed in time | How much data (in time) can be lost? |
| MBCO | Minimum operational level to sustain during disruption | What minimum capability must be maintained? |

Impact tolerance is generally defined at the service level and tied to recipient impact. RTO and RPO are typically used to engineer recovery capability for systems, data, and supporting components. MTPD/MAO are standard terms across many BCP methodologies; exact usage may vary by organization.

Objectives must align. If a service's impact tolerance is 4 hours while a dependent system requires 10 hours to recover, the current architecture fails to meet requirements. If database RPO exceeds the data loss the service can tolerate, backup, replication, or transaction processing arrangements must change.

## 12. Defining minimum service levels

Minimum service levels must specify what must continue operating in degraded situations.

Example for a payment service:
- Continue processing select essential transaction types.
- Prioritize transactions for key customer segments or channels.
- Cap transaction value or volume.
- Temporarily suspend non-essential features.
- Provide status confirmations and customer guidance.
- Record pending transactions for post-recovery reconciliation.

MBCO must define:
- Priority customer or recipient scope.
- Retained transaction types or functions.
- Minimum capacity.
- Quality and response times.
- Control and approval conditions.
- Handling of backlogs and pending transactions.
- Duration for which minimum operations can be sustained.

Minimum service levels must be feasible across staffing, technology, data, and suppliers. Do not specify a target exceeding actual capability without an investment or testing plan.

## 13. Mapping service dependencies

A CBS typically depends on numerous resources. Service mapping identifies everything required to deliver the outcome.

Dependency categories:
- **People:** operations staff, specialists, approvers, and emergency contacts.
- **Processes:** intake, processing, controls, reconciliation, and support.
- **Technology:** applications, servers, cloud, networks, APIs, databases, and endpoints.
- **Data:** transaction data, catalogs, keys, configurations, and backups.
- **Locations:** offices, data centers, branches, and alternate workspaces.
- **Suppliers:** cloud providers, telecoms, payment networks, SOC, and subcontractors.
- **Information:** operational documentation, runbooks, directories, and guides.
- **Internal services:** IAM, DNS, email, logging, monitoring, and service desk.

Dependency maps should depict bidirectional relationships: which components a service depends on, and which services a shared component can affect.

~~~mermaid
flowchart TD
    A["Critical Business Service: Payments"] --> B["Transaction processing flow"]
    A --> C["Customer channels"]
    A --> D["Operations and support"]
    B --> E["Payment application / API"]
    B --> F["Core ledger and database"]
    B --> G["Bank / payment network links"]
    C --> H["Internet / Mobile / Web"]
    D --> I["SOC and Incident Response"]
    E --> J["Cloud platform"]
    F --> K["Backup and key management"]
    G --> L["Connectivity providers"]
    D --> M["On-call staff and runbooks"]
~~~

Maps require an owner, data source, and update date. Technical architecture diagrams may serve as inputs, but a service map must show how components affect the service outcome.

## 14. Identifying single points of failure and shared dependencies

A Single Point of Failure (SPOF) is a component whose failure can render the service unable to continue without an adequately effective fallback.

Examples:
- A single telecom provider serving transaction channels.
- A single admin account or lone individual holding recovery authority.
- A single cloud region hosting both applications and backups.
- An encryption key lacking suitable recovery mechanisms.
- A shared identity service supporting multiple systems.
- A subcontractor operating an irreplaceable component.

Both technical and organizational SPOFs must be examined. A process with dual redundant systems yet only one operator trained to run them still harbors a capability SPOF.

Assessments should record:
- Component and affected services.
- Dependency depth and replacement lead time.
- Detection and switchover capability.
- Prerequisites for fallback operation.
- Test evidence.
- Dependency reduction actions and owners.

## 15. Managing supplier and supply chain dependencies

One supplier may support multiple CBS, or one CBS may rely on multiple suppliers. Cascading effects when a supplier or subcontractor fails must be evaluated.

Required details:
- Inventory of direct suppliers and critical subcontractors.
- Services and components provided.
- Data and access rights.
- Delivery and data processing locations.
- SLAs, RTO/RPO, and notification clauses.
- Recovery capability and assurance reports.
- Substitution and transition plans.
- Concentration level on a single provider.
- Audit rights, evidence provision, and investigation support.
- Obligations upon contract termination.

Do not assume a supplier's SLA equals the CBS's continuity objective. An SLA may measure availability of one component, whereas the business service requires end-to-end outcomes across many components and organizations.

## 16. Classifying and tiering services

Organizations may classify services into criticality tiers, provided criteria and approval mechanisms are defined.

Example:

| Tier | Description | Governance Approach |
|---|---|---|
| Critical | Disruption beyond threshold causes unacceptable harm to customers, essential operations, or obligations | Detailed BIA, impact tolerance, recovery strategy, scenario testing, and leadership oversight |
| High | Major impact, but tolerates longer disruption or has effective fallback | BIA, recovery targets, continuity plan, and periodic testing |
| Medium | Limited impact; sustainable via manual procedures or alternate services | Appropriate disruption plan; recovered after critical services |
| Low | Low impact, minimal dependencies, easily substituted | Basic recovery procedures and standard management |

Do not assign tiers purely by average scores. A service with severe safety or mandatory compliance impact may require Critical status even if other dimensions score low. Rationale, data, and approvers must be recorded.

## 17. Process for identifying Critical Business Services

A practical process may follow 10 steps:

~~~mermaid
flowchart TD
    A["Compile service inventory"] --> B["Describe recipients and outcomes"]
    B --> C["Define boundaries and channels"]
    C --> D["Assess impact over time"]
    D --> E["Define impact tolerance and MBCO"]
    E --> F["Map dependencies"]
    F --> G["Assess SPOFs and fallbacks"]
    G --> H["Tier and propose CBS"]
    H --> I["Cross-functional review and approval"]
    I --> J["Register, monitor, and re-review"]
~~~

### Step 1: Compile service inventory

Gather inputs from product catalogs, customer services, business processes, SLAs, contracts, CMDB, supplier inventories, and operational units. Do not infer CBS solely from system inventories.

### Step 2: Describe recipients and outcomes

Write concise structured statements: what outcome the organization delivers, to whom, via which channels, and under what conditions.

### Step 3: Define boundaries

Specify start and end points, functional, geographic, and temporal scope, plus alternate channels.

### Step 4: Assess impact over time

Evaluate consequences when the service halts or degrades across time intervals suited to business characteristics.

### Step 5: Define impact tolerance and MBCO

Propose maximum tolerable disruption/degradation and minimum service levels to sustain. Document rationale and assumptions.

### Step 6: Map dependencies

Identify required processes, people, systems, data, locations, suppliers, and internal services.

### Step 7: Assess SPOFs and fallbacks

Check components lacking redundancy, switchover times, and feasibility of manual procedures.

### Step 8: Tier and propose CBS

Compare against criteria, thresholds, and appetite. Record rationale for inclusion or exclusion from the critical list.

### Step 9: Cross-functional review and approval

Business owners, operations, risk, security, technology, compliance, and vendor management confirm their respective responsibilities. Authorized governance approves the list.

### Step 10: Register, monitor, and re-review

Enter the service into the CBS Register with owner, BIA, service map, continuity plan, KRIs, and review date.

## 18. Critical Business Service Register

The CBS Register is the authoritative record of critical services and their governance baseline.

Recommended fields:

| Category | Data Fields | Purpose |
|---|---|---|
| Identification | CBS ID, service name, description | Consistent identification |
| Recipients | Customer segments, beneficiaries, partners | Identify impacted groups |
| Outcomes | Outcome, functions, delivery channels | Describe actual service |
| Scope | Legal entities, units, geography, operating hours | Define boundaries |
| Criticality | Criticality tier, criteria, rationale | Explain classification |
| Impact | BIA, impact dimensions, time profile | Record impact over time |
| Tolerance | Impact tolerance, MTPD/MAO, MBCO | Set limits and maintenance levels |
| Recovery | RTO/RPO and recovery priority | Translate needs into technical targets |
| Dependencies | Process, people, technology, data, site, supplier | Map resources |
| Risk | Risk ID, SPOF, concentration, residual risk | Link risk management |
| Controls | Continuity controls, monitoring, tests | Track resilience capability |
| Accountability | Service owner, process owner, approver | Establish ownership |
| Lifecycle | Approval date, review date, changes | Maintain currency |

The Register requires stable identifiers linked to the BIA, Business Continuity Plan, Disaster Recovery Plan, Asset Register, Vendor Register, Risk Register, and Incident Register.

## 19. Business continuity strategies for CBS

After identifying CBS and dependencies, the organization selects maintenance or recovery strategies. Strategies must satisfy impact tolerances and practical capability.

Strategy categories:
- **Prevention:** reduce disruption likelihood through controls, maintenance, segregation, and change management.
- **Redundancy:** maintain alternate capacity such as standby sites, secondary regions, or dual suppliers.
- **Transfer/Failover:** shift load, transactions, or staff to alternate channels.
- **Minimum operation:** sustain essential functions at capped capacity.
- **Manual:** operate controlled fallback procedures when technology is unavailable.
- **Recovery:** restore systems, data, processes, and backlogs.
- **Exit or replacement:** migrate away from non-performing suppliers or platforms.

Strategies must be evaluated for activation triggers, capacity, cost, staffing, data, and lead times. A fallback option has value only if it can be activated and operated under realistic incident conditions.

## 20. Linking CBS with Business Continuity Plans and Disaster Recovery

A Business Continuity Plan (BCP) describes how to sustain operations at an acceptable level during disruption. A Disaster Recovery Plan (DRP) focuses on restoring technology, systems, and data. Both plans must support the same service outcome.

| Component | Focus | Question |
|---|---|---|
| CBS Register | Which services are critical | Which outcomes must be protected? |
| BIA | Impacts and priorities | How does disruption affect outcomes over time? |
| BCP | Sustaining business operations | How do we continue at minimum levels? |
| DRP | Restoring technology | How are systems and data restored? |
| Incident Response Plan | Event handling | How do we detect, contain, and investigate incidents? |
| Crisis Management Plan | Executive decisions | Who coordinates and communicates during crises? |

A DRP may restore a database within RTO yet leave the CBS inoperable if staff, connectivity providers, or reconciliation processes are missing. Testing must be end-to-end at the service level, not merely on isolated components.

## 21. Testing service resilience

Testing must prove that the service can be sustained or recovered in plausible scenarios within defined impact tolerances.

Testing types:
- Tabletop exercises to check decisions and coordination.
- Testing BCP and manual procedures.
- Restore tests for data and systems.
- Failover tests across regions or sites.
- Testing loss of a supplier or connectivity.
- Testing loss of key personnel.
- Testing capacity degradation or backlog surges.
- End-to-end service chain recovery tests.
- Communication drills with customers and partners.

Scenarios should consider concurrent failures—such as a cloud region outage coinciding with telecom degradation. Test results must record scope, assumptions, actual timings, failure points, corrective actions, and owners.

## 22. Managing incidents affecting CBS

When a CBS is disrupted or risks breaching impact tolerance, the organization needs detection, classification, escalation, and coordination mechanisms.

High-level workflow:
1. Detect event via monitoring, employees, customers, or suppliers.
2. Identify affected CBS, scope, channels, and recipient groups.
3. Assess degradation severity and elapsed disruption duration.
4. Compare against escalation thresholds and impact tolerances.
5. Activate incident response, BCP, or crisis management as needed.
6. Assign incident commander and service owner.
7. Prioritize protecting people, data, and transactions.
8. Activate fallback procedures or minimum service levels.
9. Notify customers, partners, and authorities per applicable obligations.
10. Track recovery, clear backlogs, and verify outcomes.
11. Conduct post-incident review and update BIA, risks, and service maps.

Do not wait until impact tolerance is breached before escalating. Early warning thresholds are required so operations teams have time to trigger contingencies.

## 23. Monitoring and risk indicators for CBS

CBS must be monitored via both technical metrics and service-outcome metrics.

| Metric / KRI | Example Measurement | Meaning |
|---|---|---|
| Service availability | Available service time / total defined time | Measures delivery readiness |
| Transaction success rate | Successful transactions / total valid attempts | Measures actual outcome |
| Backlog age | Age of pending requests or transactions | Detects risk of breaching tolerance |
| Recovery time | Duration from disruption to target service level | Compared against recovery target |
| Data loss window | Interval of lost or reconstructed data | Compared against RPO |
| Capacity headroom | Remaining capacity vs. demand | Detects overload risk |
| Supplier health | SLAs, incidents, and status of critical suppliers | Tracks external dependencies |
| Dependency test coverage | Percentage of critical dependencies tested | Measures verification coverage |
| Open continuity actions | Number of open test or audit actions | Tracks weaknesses |
| Impact tolerance proximity | Remaining time or degradation margin before threshold | Escalation warning |
| Manual workaround readiness | Readiness of staff, docs, and manual tools | Assesses sustainment capability |

Formulas, data sources, frequencies, and owners must be defined. High availability metrics do not prove service delivery if transactions stall or customers cannot complete their goals.

## 24. Change governance and CBS review

A service's criticality may shift when:
- Adding products, channels, or customer segments.
- Expanding geography or operating hours.
- Altering processes or operating models.
- Migrating systems to the cloud or changing suppliers.
- Modifying architecture, data, or integrations.
- Mergers, divestitures, or legal entity changes.
- Legal, contractual, or SLA obligation changes.
- Growth in transaction volume or dependency depth.
- Incidents or test results showing tolerances are misaligned.

Change processes should require:
1. Identifying affected CBS.
2. Assessing impacts on recipients and service outcomes.
3. Updating BIA and impact tolerances if needed.
4. Updating service maps and dependencies.
5. Assessing new risks and controls.
6. Confirming BCP/DRP capability and resources.
7. Testing before releasing changes into operations.
8. Approving and updating the register.

Reviews must occur periodically per policy as well as upon events. Do not wait for the annual BIA cycle if a service has undergone significant change.

## 25. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Board / Executive management | Approve risk appetite, CBS list, and oversee resilience |
| Business service owner | Accountable overall for service outcomes and criticality |
| Process owner | Manage processes delivering service outcomes |
| Business continuity manager | Coordinate BIA, BCP, exercises, and improvements |
| Risk / GRC | Support assessments, appetite, registers, and reporting |
| IT / Service owner | Manage systems, SLAs, operations, and recovery |
| Security / CISO function | Assess information security risks and protective controls |
| Data owner | Define data, quality, access, and recovery requirements |
| Vendor manager | Manage supplier dependencies and commitments |
| Incident commander | Coordinate response when incidents affect services |
| Crisis management team | Make organization-wide decisions and coordinate communications |
| Internal audit | Independently evaluate design and effectiveness within scope |

The business service owner holds accountability for the end-to-end service, even when parts are outsourced. Technology and supplier owners are accountable for components within their scope; clear coordination and reporting mechanisms are essential.

## 26. Governance reporting and evidence

A CBS record must provide traceability from criticality decisions to BIA, dependencies, plans, and test results.

Records to maintain:
- CBS Register and approval decisions.
- Service descriptions and service boundaries.
- BIA and impact-over-time curves.
- Impact tolerance, MTPD/MAO, RTO, RPO, and MBCO.
- Service maps, data flows, and dependency maps.
- Risk Register and risk scenarios.
- Business Continuity Plan and Disaster Recovery Plan.
- Supplier inventory and supporting contracts.
- Test results, exercises, and post-exercise actions.
- KRIs, dashboards, and incident reports.
- Review, change, and approval logs.
- Communication records and emergency contacts.

Evidence must show version, date, scope, author, and approver. If a recovery target exists only on paper without testing, explicitly mark it as a design target rather than proven capability.

## 27. Example: Payment processing Critical Business Service

An organization delivers digital payment services to retail and enterprise customers. Customers use mobile apps, websites, and partner APIs to initiate transactions.

### 27.1. Service description

- **Name:** Payment processing service.
- **Recipients:** Customers, merchant/payment partners, and settlement institutions.
- **Outcome:** Valid transactions are accepted, authenticated, processed, recorded, and accurately confirmed.
- **Channels:** Mobile app, website, and API.
- **Scope:** Transactions within defined service regions and markets.

### 27.2. Impact assessment

Impact dimensions include:
- Customers cannot pay or do not know if transactions succeeded or failed.
- Transactions stall or are processed twice.
- Partners cannot reconcile.
- Backlogs grow and cause overload upon recovery.
- Contractual or regulatory obligations may be impacted.
- Customer trust drops if status information is inaccurate.

### 27.3. Proposed tolerance and minimum levels

The organization sets thresholds based on BIA, contracts, and transaction data. Illustrative examples:
- Service must not remain disrupted beyond approved time thresholds.
- When degraded, prioritize essential transactions and display clear status notices.
- Never confirm success without a reliable processing result.
- Pending transactions must be stored for post-recovery reconciliation and processing.
- Data loss must remain within approved RPO.

Specific values must derive from BIA and tested capability; illustrative examples should not be treated as universal standards.

### 27.4. Dependency mapping

Service dependencies:
- Transaction intake and authentication processes.
- Payment API, database, and ledger.
- IAM, KMS, and secret management.
- Cloud platform, network, and DNS.
- Banking connectivity providers.
- SIEM, SOC, and incident response.
- Operations, reconciliation, and customer support staff.
- Backups, replicas, and recovery regions.

### 27.5. Strategy and testing

The organization establishes:
- Redundancy for critical components.
- Minimum processing channels when one channel fails.
- Procedures for pending transaction handling and deduplication.
- Backup and restore tests.
- Failover exercises.
- Supplier and partner contact arrangements.
- Communication runbooks and customer status updates.

Exercise outcomes are compared against impact tolerances. If actual durations exceed thresholds or data cannot be reconciled, open corrective actions and re-evaluate risk.

## 28. Common mistakes

- **Equating CBS with critical systems:** ignoring service outcomes and recipients.
- **Considering revenue only:** overlooking safety, customer rights, and obligations.
- **Overly broad service descriptions:** failing to define boundaries and owners.
- **No time-based impact assessment:** assigning only a static High/Medium/Low label.
- **Confusing RTO with impact tolerance:** technical targets do not fully reflect service impact.
- **Omitting MBCO:** failing to know which functions to sustain during degradation.
- **Ignoring external dependencies:** overlooking suppliers, subcontractors, and shared services.
- **Drawing only technical diagrams:** failing to link components to service outcomes.
- **Not checking SPOFs:** assuming redundancy exists merely because multiple servers or regions exist.
- **Skipping end-to-end testing:** individual systems meet targets yet the service still fails to recover.
- **Missing owners:** register lists service names without accountable individuals.
- **Failing to update after changes:** BIA and service maps quickly become outdated.
- **Using supplier SLAs as service requirements:** overlooking remaining dependencies.
- **Treating plans as proven capability:** lacking testing or stored evidence.

## 29. Checklist for identifying and governing Critical Business Services

1. Is the service described in terms of the outcome customers or beneficiaries need?
2. Are recipients, channels, scope, and service boundaries clear?
3. Do criticality criteria include customer, financial, legal, operational, and safety impacts?
4. Are impacts analyzed over time and across degraded states?
5. Are impact tolerance, MTPD/MAO, RTO, RPO, and MBCO distinguished and approved?
6. Is the BIA backed by data, contracts, obligations, and documented assumptions?
7. Does the service map cover people, processes, technology, data, locations, and suppliers?
8. Have SPOFs, concentration risk, and fallbacks been assessed?
9. Does the CBS have clear service owners and dependency owners?
10. Do BCP, DRP, and Incident Response support the same service outcome?
11. Do test scenarios reflect realistic disruptions and simultaneous dependencies?
12. Are test results compared against impact tolerances with corrective actions?
13. Can KRIs and escalation thresholds warn before tolerances are breached?
14. Do service, data, architecture, and supplier changes trigger re-assessment?
15. Are the register, BIA, service map, plans, and evidence linked and kept current?

## 30. Practice exercise

An organization delivers customer profile management and online support request handling. The service is provided via web app, mobile app, call center, and partner APIs. Systems run on the cloud, relying on an identity provider, email platform, SMS service, and technical support contractors.

Build a Critical Business Service profile:
1. Describe service outcomes and recipient groups.
2. Define boundaries, channels, and degraded states.
3. Propose criticality determination criteria.
4. Analyze impact over time for customers, operations, finance, and obligations.
5. Propose justified impact tolerance and MBCO.
6. Define RTO/RPO for supporting systems and check consistency.
7. Build a service map covering people, processes, technology, data, locations, and suppliers.
8. Identify SPOFs, shared dependencies, and fallback options.
9. Propose BCP, DRP, and end-to-end test scenarios.
10. Define service owner, KRIs, escalation thresholds, and review schedule.

Results must be recorded in the CBS Register and linked to the BIA, Risk Register, Asset Register, Vendor Register, BCP, and DRP. Any untested target must be marked as unverified.

Critical Business Services enable organizations to pinpoint exactly which outcomes must be protected during disruption. When services are described from the recipient's perspective, impacts are analyzed over time, endurance limits are approved, dependencies are mapped, and continuity/recovery capabilities are tested, the organization can prioritize resources appropriately and govern resilience based on evidence.
