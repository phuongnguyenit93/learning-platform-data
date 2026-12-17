# Dependencies in recovery

When a critical service is disrupted, organizations often focus on restoring the specific failing system. However, that system may remain inoperable if user identities are not ready, networks are not restored, encryption keys are unreachable, data is unsynchronized, or a dependent supplier remains down. An application with healthy servers that cannot reach its database, DNS, or payment gateway still cannot serve customers.

**Dependencies in recovery** are the relationships among business activities, processes, people, information, technology, facilities, and third parties that an organization needs to sustain or restore operations after a disruption. Dependency analysis reveals which components must be ready first, which can recover in parallel, where bottlenecks sit, and which risks could cause a recovery plan to fail.

In the SECURITY_GOVERNANCE_RISK module, managing recovery dependencies connects business impact analysis, asset identification, risks, controls, suppliers, and business continuity plans. Organizations must know which resources a critical activity requires, how those resources depend on one another, the logical recovery sequence, and what evidence demonstrates that recovery capability has been tested.

## 1. What are dependencies in recovery?

A dependency is a relationship in which an activity, service, or asset requires another component to function. The required component may be internal or external; physical or technical; people, data, information, technology, or services.

For example, an online order-processing workflow may depend on:

- Customer service representatives and operations teams.
- Order management application.
- Customer and order databases.
- Identity and authentication services.
- Network links, DNS, and cloud services.
- Payment gateways and shipping providers.
- Configuration data, encryption keys, and operational runbooks.
- Power, Internet connectivity, and workspaces.

If one essential component is unready, the activity may fail to recover even when other components are running. Recovery plans must therefore address the full dependency chain rather than only the system named in the plan.

Recovery dependencies have two critical dimensions:

1. **Operational dependencies:** components required for the process to perform its work.
2. **Recovery dependencies:** components required to restore the process or another component itself.

These two dimensions can differ. For instance, an application needs the identity system for users to sign in during normal operations; however, to restore the identity system itself, technicians may need break-glass emergency accounts, independent MFA devices, configuration backups, and key management systems. These recovery prerequisites must be identified separately.

## 2. Why analyze dependencies?

A plan may thoroughly detail restoration steps for individual systems yet remain unworkable if sequence or dependency prerequisites are missed.

Dependency analysis enables organizations to:

- Identify the full set of resources needed for critical activities.
- Order recovery steps by prerequisite relationships.
- Uncover bottlenecks and shared components.
- Spot single points of dependency lacking fallback options.
- Identify supplier and supply chain risks.
- Evaluate feasibility of meeting RTO, RPO, and maximum tolerable disruption limits.
- Plan phased recovery waves.
- Identify backup resources and workarounds.
- Avoid restoring one component only to overload or expose another.
- Establish the basis for exercises, testing, and resilience investments.

Without understanding dependencies, an organization may restore an application before data is ready, boot services before identity works, or fail over to a standby site that shares the exact disrupted network carrier.

## 3. Distinguishing dependency maps, asset inventories, and BIA

These three artifacts complement one another while serving distinct purposes.

| Artifact | Primary Question | Content |
|---|---|---|
| Asset inventory | Which assets does the organization have? | Catalog of systems, devices, data, services, owners, and attributes |
| Business Impact Analysis (BIA) | Which activities matter and what impact does disruption cause? | Criticality, tolerance limits, RTO, RPO, and priorities |
| Dependency map | Which components does an activity need and how do they connect? | Dependency relationships, directionality, prerequisites, and bottlenecks |
| Recovery plan | How do we sustain or restore operations? | Strategy, sequence, roles, resources, procedures, and verification criteria |

BIA defines recovery needs. The dependency map explains the prerequisites to satisfy those needs. The recovery plan turns results into action.

For example, BIA establishes that payment processing must recover within a target duration and tolerate only bounded data loss. The dependency map shows this process requires IAM, transaction databases, networking, encryption keys, payment gateways, and on-call staff. The recovery plan specifies how to restore each component, in what order, by whom, and how to verify.

Do not treat a dependency map as a copy of an architecture diagram. Architecture diagrams typically depict technical topology; recovery dependency maps must also capture business prerequisites, people, suppliers, data, capacity, and restoration sequence.

## 4. Dependency categories to consider

Analysis scope must extend beyond technical infrastructure. An activity may rely on numerous resource categories.

| Dependency Category | Examples | Recovery Question |
|---|---|---|
| People | Skilled staff, approvers, on-call specialists | Who can execute and who holds decision authority? |
| Processes | Operating guides, approvals, fallback procedures | Which workflows must initialize first? |
| Data and information | Databases, records, configs, docs, keys | Which data must be restored and from which source? |
| Applications | ERP, CRM, transaction systems, internal apps | Which applications must come up first? |
| Infrastructure | Servers, storage, networks, virtualization, containers | Which platforms are prerequisites? |
| Identity and security | IAM, MFA, PKI, secret stores, key systems | Can we authenticate and administer safely if primary systems drop? |
| Facilities | Power, cooling, offices, data centers | Are sites and utilities available? |
| Telecommunications | Internet, WAN, DNS, voice, private links | Are alternate circuits and comms channels available? |
| Suppliers | Cloud, SaaS, MSP, payment gateways, shipping | What recovery commitments and capability do suppliers hold? |
| Finance and logistics | Emergency budgets, spare hardware, transport | Can resources be mobilized in time? |
| Legal and compliance | Notification, retention, data usage rights | Do conditions constrain recovery choices? |
| Customers and partners | Input data, transaction confirmations, comms channels | What must external parties do for the service to function? |

Not all dependencies carry equal weight. Tie each dependency to specific activities, impact when unavailable, and timing needed during recovery.

## 5. Distinguishing direct, indirect, and shared dependencies

### 5.1. Direct dependencies

Components an activity interacts with directly to perform its function. For example, a sales application directly requires the order database to record transactions.

### 5.2. Indirect dependencies

Components not used directly by the activity, yet required for another dependency to function. For example, the database requires storage, and storage requires networking and power.

### 5.3. Shared dependencies

Components supporting multiple activities or services. For instance, one IAM platform may authenticate users for ERP, CRM, customer portals, and support tools.

Shared dependencies can generate wide-ranging impacts. If a shared component drops, numerous processes may simultaneously fail to recover. Assess concentration levels and establish redundancy for shared components.

### 5.4. Hidden dependencies

Relationships absent from official documentation or revealed only during disruption—for example, an operations team needing corporate email to receive recovery verification codes while email itself depends on the broken identity system.

Hidden dependencies are commonly surfaced via interviews, exercises, log analysis, workflow reviews, and practical recovery testing.

## 6. Identifying dependencies from business activities

Start from the business activities and outcomes to sustain, then trace backward to required resources. Starting solely from server lists risks missing processes, staff, partners, and critical data.

A structured approach:

1. Select an activity or service identified as critical by BIA.
2. Describe inputs, outputs, customers, and operating hours.
3. Identify primary business steps.
4. Ask what people, data, applications, infrastructure, and external parties each step needs.
5. Identify downstream dependencies of each resource.
6. Record relationship direction, owners, and required readiness timing.
7. Verify with frontline operators.
8. Test relationships under disruption and recovery conditions.

For example, customer support ticket handling may require staff, a ticketing tool, customer data, email, telephony, and an identity platform. If email stops, teams may need backup channels. If the ticketing tool is down, manual workflows may need forms and secure storage.

## 7. Mapping dependency relationships

A dependency map depicts relationships between activities and required components. Maps may use diagrams, tables, or data models; what matters is traceability, maintainability, and usability for recovery sequencing.

A simple illustration:

~~~text
Order processing activity
       |
       +--> Operations staff and workflows
       |
       +--> Order management application
       |        |
       |        +--> IAM / authentication
       |        +--> Order database
       |        |        |
       |        |        +--> Storage
       |        |        +--> Encryption keys
       |        +--> DNS and networking
       |
       +--> External payment gateway
       |
       +--> Shipping service
       |
       +--> Operational data and runbooks
~~~

Maps must show at minimum:

- Source nodes and dependent nodes.
- Relationship direction: which component requires which.
- Relationship type: mandatory, conditional, or substitutable.
- Criticality and required readiness timing.
- Owners and points of contact.
- Fallback or redundancy options.
- Verification source and update date.

For large environments, divide maps by service, business domain, or scenario. Maintain cross-map links so cross-system relationships are not lost.

## 8. Recording criticality and nature of dependencies

Not every dependency must recover ahead of everything else. Document necessity and substitutability.

Suggested classifications:

| Relationship Type | Meaning | Example |
|---|---|---|
| Mandatory | Activity cannot execute if component is unavailable | Transaction database required for order processing |
| Conditional | Needed only for select functions or situations | Reporting service needed for end-of-day exports |
| Substitutable | Approved alternative option exists | Primary Internet link has a backup circuit |
| Temporary | Needed only during recovery phase | Data transfer tool needed only during migration |
| Supporting | Aids efficiency but deferrable within limits | Non-essential analytics dashboard |
| Shared | Multiple activities depend on one component | Shared IAM or DNS platform |

In addition to relationship type, record:

- Timing needed: immediately at start, prior to a specific step, or after service resumes.
- Minimum capacity level: throughput, storage, headcount, or bandwidth.
- Required availability window.
- Required data point/state.
- Security and access prerequisites.
- Fallback options and their constraints.

## 9. Linking dependencies to BIA, MTPD, RTO, and RPO

Dependency analysis must tie to recovery objectives to establish what must be ready and when.

- **MTPD (Maximum Tolerable Period of Disruption):** maximum outage duration an organization can tolerate before impact becomes unacceptable.
- **RTO (Recovery Time Objective):** target duration to restore an activity or system to required condition.
- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically expressed as a data timespan.
- **Minimum service level:** lowest capacity or functionality needed to continue operations during recovery.

RTO typically needs to stay under MTPD and account for testing, verification, and handoff after restoration. RPO is not recovery time; it specifies recoverable data points and tolerable data loss.

For example, an activity carries a 4-hour RTO target and 15-minute RPO. If the database needs 3 hours to restore, IAM needs 2 hours, and network needs 1 hour, do not naively sum those numbers if tasks run in parallel. Determine prerequisite ordering, start timestamps, validation time, and readiness conditions.

Per-component targets must derive from activity needs and recovery architecture rather than mechanically copying the activity's RTO onto every supporting system. A foundational component may need earlier restoration than the main activity because it is a prerequisite.

## 10. Determining recovery sequence and critical path

When components depend on one another, the organization must build a restoration sequence. Some activities run in parallel; others must wait for prerequisites.

For example, a sequence may require:

1. Restore power and connectivity.
2. Restore virtualization or cloud platform.
3. Restore storage and databases.
4. Restore identity and key management in feasible order.
5. Boot applications.
6. Verify integrations and data.
7. Reopen traffic to user groups in phases.
8. Monitor and confirm service levels.

The **critical path** is the chain of dependent tasks where delay in any single task delays completion of the overall goal. If a component on the critical path lacks a fallback, it governs total recovery duration.

Factor in wait times for suppliers, approvals, access provisioning, data checks, and business validation. Server startup time does not equal service readiness time.

### Distinguishing sequential and parallel recovery

- **Sequential:** the next step starts only after the previous step completes and passes verification.
- **Parallel:** independent steps execute simultaneously to compress duration.
- **Conditional:** a step may begin yet completes only once a dependency is confirmed.

Plans must explicitly depict these relationships. Do not assume teams can work in parallel if they share the same personnel, access permissions, or environment.

## 11. Detecting bottlenecks and single points of dependency

A **bottleneck** is a component or capacity constraint that throttles recovery speed for the entire operation. A **single point of dependency** is a component whose loss leaves no viable fallback within required timeframes.

Examples:

- Only one individual holds system recovery knowledge.
- A single provider manages all encryption keys.
- One network circuit serves both primary and standby centers.
- A shared identity system covers every service without emergency access mechanisms.
- Backups reside inside the same environment affected by the incident.
- A workflow can execute only at a single disrupted site.

To surface these, ask:

- How many independent ways exist to deliver this component?
- Is the backup arrangement genuinely independent?
- Do primary and backup share power, networking, identity, suppliers, or geographic zones?
- Are competent alternates available?
- Can recovery succeed if the primary component is totally lost?
- Has the fallback actually been tested?

Never conclude redundancy exists merely because a second system exists. If both systems share power, failure regions, admin accounts, or sub-providers, both may fail together.

## 12. Analyzing supplier and supply chain dependencies

Suppliers can be indispensable links in the recovery chain. Organizations must know which services are outsourced, dependency depth, recovery commitments, and coordination capability during disruptions.

Questions to verify:

- Which activities and assets does the supplier support?
- Does the service rely on subcontractors or underlying platforms?
- How are the supplier's SLA, RTO, and RPO defined?
- Does the supplier provide incident notifications and status updates?
- Are after-hours on-call contacts and escalation mechanisms in place?
- Can the organization access data, configurations, and evidence during outages?
- Are migration options or alternate suppliers available?
- Do switching lead times fit within MTPD and RTO?
- Do contract terms cover recovery support, data return, and termination?

A supplier SLA does not automatically guarantee internal activity RTO. The organization must add time for detection, contact, verification, integration, testing, and bringing the service into use.

For critical suppliers, assess their own resilience and fourth-party dependencies. If visibility is insufficient, record the limitation and consider compensating measures such as redundancy, independent data copies, or reducing dependency.

## 13. People, skill, and decision authority dependencies

A recovery plan can fail if only one person knows the steps or if authorized approvers cannot be reached.

Identify:

- Required roles at each recovery step.
- Required skills and access privileges.
- Minimum headcount to operate.
- Alternates and handoff mechanisms.
- Ability to work remotely or from standby sites.
- Communication channels when email or corporate directories fail.
- Emergency approval authorities and their limits.
- Documentation, runbooks, and knowledge requiring maintenance.

Cross-training mitigates single-person reliance. Exercises should verify whether alternates can execute procedures without assistance from the primary knowledge holder.

Emergency contacts and recovery docs should have copies accessible independently of disruptable systems, yet protected via access controls, encryption, and governance.

## 14. Data, backup, and encryption key dependencies

Restoring an application without accurate data or the ability to decrypt data yields no usable service.

Map:

- Data sources and authoritative systems.
- Primary databases, replicas, snapshots, and archives.
- Backup frequency and recoverable data points.
- Dependencies among applications, schemas, and data versions.
- Encryption keys, key management services, and access permissions.
- Transaction logs and synchronization mechanisms.
- Post-recovery integrity verification procedures.
- Retention, preservation, and privacy obligations.

Pay particular attention to these scenarios:

**Backups dependent on the primary environment:** if backups sit in the same account, admin domain, or failure zone, a single incident can destroy both.

**Unavailable encryption keys:** restored data cannot be decrypted if keys or key access rights are lost.

**Data version skew:** newer applications may be incompatible with older data or unmigrated schemas.

**Inconsistent backups:** transactional components restored to mismatched timestamps cause relational inconsistencies.

Consequently, recovery tests must verify data is readable, decryptable, reconcilable, and usable by applications.

## 15. Identity, network, and foundational platform dependencies

Certain foundational services serve as prerequisites for numerous downstream systems.

### Identity and authentication

IAM, SSO, MFA, PKI, and key management services may be needed just to log into systems and perform recovery. Maintain controlled, monitored emergency access arrangements that do not depend entirely on the systems being restored.

### DNS and networking

DNS, routing, firewalls, VPNs, Internet links, and internal networks can prevent applications from reaching one another. Plans must define configurations, admin privileges, backups, and alternate communication channels.

### Compute and storage platforms

Virtualization, container platforms, orchestration, storage, database services, and cloud control planes create layered dependencies. Know which layers recover first and which can use substitute services.

### Monitoring and operational tools

Logging, alerting, configuration management, and deployment pipelines may be needed to verify recovery. If they share the same failure domain, arrange independent monitoring options.

## 16. Facility and utility dependencies

Technology recovery still requires physical conditions. Examine:

- Primary power, generators, and fuel supplies.
- Cooling and environmental controls.
- Telecom circuits and carriers.
- Alternate sites and accessibility.
- Endpoints, network gear, and spare parts.
- Workspace for recovery teams.
- Physical security and badge access.
- Transport of hardware, documents, and personnel.
- Supply sources and repair services.

A standby center may lack true independence if situated in the same disaster zone, sharing power feeds, or using the same carrier. Evaluate shared failure domains and test practical operability.

## 17. Dependency matrices and data fields

A matrix converts dependency maps into manageable, updatable records.

Recommended fields:

| Field | Purpose |
|---|---|
| Dependency ID | Unique relationship identifier |
| Dependent activity/service | Activity requiring the component |
| Required component | Person, system, data, supplier, or utility |
| Dependency owner | Person confirming the relationship and readiness |
| Dependency type | Mandatory, conditional, substitutable, shared |
| Relationship direction | Which component requires which |
| Timing needed | Recovery phase requiring the component |
| Minimum capacity | Throughput, storage, headcount, or service level |
| Associated RTO/RPO | Applicable recovery objective |
| Fallback option | Method to sustain if primary dependency fails |
| Supplier/subsequent dependency | Deeper dependency chain |
| Common failure domain | Shared power, network, cloud region, account, or site |
| Evidence | Contracts, diagrams, tests, and confirmations |
| Verification date | Most recent validation date |
| Status | Verified, needs update, at risk, or unknown |

### Example matrix

| Activity | Dependency | Type | Timing Needed | Fallback Option |
|---|---|---|---|---|
| Order processing | IAM | Mandatory | Before user access | Controlled emergency accounts |
| Order processing | Database | Mandatory | Before opening transactions | Tested backup restoration |
| Order processing | Payment gateway | Mandatory for online pay | Before processing transactions | Approved alternate payment method |
| Customer support | Ticketing system | Temporarily substitutable | At intake start | Secure manual logging workflow |
| Management reporting | Analytics dashboard | Conditional | After core service stabilizes | Extracts from authoritative source |

Illustrative entries do not replace real assessments. Each fallback must be checked for capacity, permissions, security, and activation time.

## 18. Prioritizing dependencies and recovery order

Prioritization must derive from activity criticality, prerequisite relationships, and time demands—not simply restoring whichever systems are ready or easiest first.

A sequencing approach:

1. Identify critical activities and recovery objectives.
2. List all direct and indirect dependencies.
3. Flag mandatory versus substitutable dependencies.
4. Spot shared components and bottlenecks.
5. Estimate recovery durations and wait times.
6. Identify steps executable in parallel.
7. Calculate the critical path and buffers.
8. Organize recovery waves.
9. Define criteria to transition from minimum service to full service.
10. Confirm with business and operational owners.

### Do not rely solely on isolated RTOs

A system with a longer standalone RTO may still need earlier recovery if it is a prerequisite for short-RTO activities. Conversely, a short-RTO system supporting only secondary functions may wait until essential services run.

Distinguish:

- **Business priority:** which activities must recover first.
- **Technical priority:** which components must exist first for others to start.
- **Resource priority:** which staff, hardware, or suppliers are scarce.
- **Data priority:** which datasets must restore first to preserve consistency.

These priorities must be reconciled. When multiple activities contend for one component or engineering team, record explicit allocation decisions and trade-offs.

## 19. Managing circular and reverse dependencies

Circular dependencies arise when A needs B to operate, yet B needs A to start or administer. A classic example is an administration console requiring SSO via IAM while IAM needs that console to recover.

Examples include:

- Recovery tooling needs email, while email needs recovery tooling.
- IAM needs DNS, while the DNS console needs IAM.
- Backup tooling needs the cloud control plane, while the control plane needs data or keys protected by backups.
- Recovery teams need documentation stored on the disrupted storage system.
- Approval workflows need managers reachable only through the affected communication channel.

Mitigation steps:

1. Spot circular relationships in maps.
2. Establish independent bootstrap steps or alternate access paths.
3. Set up controlled emergency accounts, config copies, or out-of-band communication channels.
4. Store recovery docs in an independent, appropriately protected location.
5. Designate personnel authorized to activate fallbacks.
6. Test execution when primary systems are down.
7. Revoke or close temporary privileges after recovery.

An independent option must genuinely sit outside the same failure domain. For instance, an emergency account fails if its MFA depends wholly on the disrupted phone system or identity service.

## 20. Managing change in dependency maps

Dependencies shift when organizations deploy new systems, switch suppliers, relocate data, refactor architectures, change personnel, or adjust workflows.

Events that must trigger review:

- Adding or retiring an application or service.
- Changing data flows or integrations.
- Changing suppliers, subprocessors, or network carriers.
- Modifying authentication, keys, or secret management.
- Changing sites, cloud regions, or data centers.
- Adjusting RTO, RPO, or minimum service levels.
- Changing owners or operations teams.
- Discovering new dependencies during incidents or exercises.
- Modifying contracts, SLAs, or support terms.
- Compliance changes affecting recovery approaches.

Update workflows should include: proposing the change, identifying affected maps and plans, verifying with owners, assessing risks, approving, updating docs, communicating, and retesting where needed.

Do not update architecture diagrams while leaving recovery plans, contact lists, contracts, runbooks, and BIA records outdated.

## 21. Testing dependencies and recovery exercises

A dependency map holds value only when verified. Interviews and documents may miss actual runtime behaviors when a component disappears.

Testing formats:

- **Walkthrough:** step through procedures and verify dependencies, roles, inputs, and outputs.
- **Tabletop exercise:** discuss disruption scenarios and recovery decisions.
- **Technical recovery test:** restore a component or service in a test environment.
- **Dependency failure test:** simulate or perform controlled testing when a dependency is unavailable.
- **End-to-end recovery exercise:** test the entire chain from base resources to business workflows.
- **Supplier exercise:** verify suppliers can meet commitments and coordinate per plan.

Verify business usability rather than merely system startup. Successful login does not prove order workflows complete; test data, integrations, approvals, and outputs.

### Test criteria

- Dependencies in scope are completely identified.
- Recovery sequence is feasible.
- Resources and operators are ready.
- RTO/RPO objectives meet criteria.
- Data integrity is verified.
- Fallback options perform within limits.
- No new security weaknesses are introduced.
- External dependencies are confirmed.
- Evidence and lessons are archived.

## 22. Metrics for managing recovery dependencies

Metrics help evaluate how well dependencies are understood and controlled.

| Metric | Meaning |
|---|---|
| Percentage of critical activities with verified dependency maps | Measures coverage |
| Percentage of critical dependencies with assigned owners | Measures accountability |
| Percentage of dependencies with tested fallbacks | Measures redundancy readiness |
| Count of unresolved single points of dependency | Highlights weaknesses |
| Count of hidden dependencies discovered via exercises | Gauges mapping quality |
| Percentage of supplier dependencies with verified recovery info | Measures supply chain readiness |
| Percentage of recovery scenarios meeting RTO/RPO | Measures actual capability |
| Count of unresolved circular dependencies | Tracks bootstrap risk |
| Percentage of maps updated post-change | Measures update discipline |
| Count of overdue corrective actions | Tracks lingering weaknesses |

Define scope, numerator, denominator, measurement period, and data source clearly. Do not aim to eliminate every single point of dependency regardless of cost; weigh risk, tolerance, and justified compensating controls.

## 23. Governance evidence and records

Records must prove the organization identified dependencies, assessed criticality, assigned ownership, and tested recovery capability.

Evidence may include:

- BIA and critical activity lists.
- Asset, service, and owner catalogs.
- Dependency maps and relationship matrices.
- Architecture, data flow, and integration diagrams.
- Supplier catalogs, SLAs, and emergency contacts.
- RTO, RPO, MTPD, and minimum service levels.
- Recovery plans and restoration sequences.
- Single-point-of-dependency lists and mitigation plans.
- Test, exercise, and supplier verification results.
- Map change logs and approvals.
- Residual risks, exceptions, and action plans.
- Post-exercise or post-incident review minutes.

Evidence requires source, version, verification date, owner, and scope. Diagrams without update dates or owners lose trustworthiness as architectures evolve.

## 24. Practical example: recovering an online retail service

A retailer operates an online sales platform. Order intake and processing require web portals, APIs, databases, IAM, DNS, networks, payment services, shipping providers, and operations teams.

### 24.1. Defining activities and targets

BIA flags order processing as a critical activity. The organization sets recovery time and acceptable data loss targets from the approved BIA.

### 24.2. Dependency map

~~~text
Order intake and processing
  |
  +--> Operations / support staff
  |
  +--> Web and APIs
  |      |
  |      +--> DNS / networking
  |      +--> IAM / authentication
  |      +--> Order database
  |             |
  |             +--> Storage / backups
  |             +--> KMS / encryption keys
  |
  +--> Payment gateway
  |
  +--> Shipping service
  |
  +--> Monitoring and alerting
~~~

### 24.3. Defining recovery sequence

Connectivity and base platforms may need restoration first, followed by admin access, keys, storage, and databases. Once data is checked, apps and APIs boot, payment and shipping integrations are verified, and only then is customer traffic reopened.

Some tasks run in parallel—such as mobilizing staff, contacting suppliers, and checking configs. Exact ordering must match architecture and exercise outcomes.

### 24.4. Spotting bottlenecks

The team finds KMS and IAM both depend on a single admin account. If that account is locked out, both data decryption and system administration stall.

Remediation may include designing independent emergency access, segregating privileges, securely storing recovery docs, and periodic testing. Emergency mechanisms require logging and post-use review or revocation.

### 24.5. Verifying recovery

Do not just check whether the webpage loads. Verify login, order creation, data persistence, environment-appropriate test payments, shipping dispatch, transaction reconciliation, and log capture. Business owners confirm minimum service levels before scaling traffic.

## 25. Practical example: IAM dependency in recovery

An organization relies on centralized SSO and MFA across almost all administrative tooling. When the IAM platform suffers an outage, the recovery team cannot sign into the cloud console, backup tools, or monitoring systems to remediate.

### Analysis

IAM is a shared dependency and creates a circular dependency: the recovery team needs IAM to administer systems, while IAM needs infrastructure and admin access to recover.

### Management controls

- Identify systems and roles relying on IAM.
- Maintain strictly scoped and tightly controlled emergency break-glass accounts.
- Protect credentials and backup MFA factors.
- Separate IAM admin rights from admin rights on dependent components.
- Store config copies, procedures, and contacts in an independent location.
- Test login and break-glass usage during exercises.
- Log and review every use.
- Revoke or rotate secrets after the incident ends.

Avoid creating unmonitored or overly broad emergency accounts. The aim is sustaining recovery capability while preserving accountability and auditability.

## 26. Common mistakes

**Listing systems only.** Recovery equally depends on people, data, suppliers, utilities, access rights, and processes.

**Recording only direct dependencies.** Indirect or shared components are often the real bottlenecks.

**Assuming a standby system suffices.** Verify shared failure domains, access rights, data, capacity, and activation capability.

**Mechanically summing RTOs.** Analyze sequential steps, parallel steps, wait times, and the critical path.

**Overlooking IAM, DNS, and encryption keys.** These foundations can block recovery itself.

**Ignoring subcontractors.** Dependencies often extend through multiple supplier tiers.

**Not checking minimum capacity.** A service may come up yet lack capacity to serve essential demand.

**Not verifying with frontline operators.** Official docs may miss actual workflows or hidden dependencies.

**Not updating after changes.** Stale maps break recovery sequence and contact lists.

**Testing components in isolation.** Restoring one system does not prove the end-to-end business process works.

**Leaving circular dependencies unmanaged.** Recovery teams can get locked out of the very tools needed for recovery.

## 27. Case study exercise

An e-commerce company runs its order system on a cloud platform. The system depends on IAM, DNS, database, KMS, payment gateway, shipping provider, and monitoring platform. The operations team has 5 people, yet only 2 know the database recovery procedure. The cloud provider commits to platform recovery, but the organization has never tested the full recovery chain.

During an outage, the primary system becomes unreachable; operations also cannot use SSO to access the cloud console. Backups exist, yet decryption requires KMS permissions.

### Tasks

1. List direct, indirect, and shared dependencies of order processing.
2. Identify potential circular dependencies or bottlenecks.
3. Determine additional details needed to assess supplier SLAs and recovery capability.
4. Propose a recovery sequence and steps executable in parallel.
5. Propose how to handle IAM and KMS dependencies.
6. Identify ways to reduce reliance on the two database specialists.
7. Propose an end-to-end test and pass criteria.
8. Identify evidence to retain and metrics to monitor.

### Analysis hints

Direct dependencies include applications, APIs, database, IAM, DNS, KMS, payment gateway, shipping, and operations staff. Indirect dependencies may include networks, storage, cloud control plane, admin accounts, power, and comms channels. IAM and KMS are shared or prerequisite dependencies requiring special treatment because they can block recovery.

The organization must verify failure domains, emergency admin access, supplier restoration durations, data access, backup decryption, and minimum service levels. Restoring the cloud platform does not automatically restore IAM or internal team access.

Plans should specify independent emergency access, controlled KMS recovery or usage, data checks, and then application startup. Mobilizing staff, contacting suppliers, and verifying configs can run in parallel unless constrained by shared resources.

Cross-train, document procedures, and test alternates. End-to-end testing must prove operators can access, decrypt, restore data, boot services, process test transactions, and confirm outcomes within approved targets.

## 28. Knowledge self-check

**Question 1.** What are dependencies in recovery?

- A. A list of servers in a data center.
- B. Relationships between activities and resources needed to sustain or restore operations.
- C. A metric measuring service downtime.
- D. A list of contracted suppliers.

Answer: **B**. Dependencies encompass people, processes, data, technology, facilities, and third parties.

**Question 2.** How does a dependency map differ from an asset inventory?

Suggested answer: An asset inventory catalogs assets and attributes; a dependency map describes relationships, dependency direction, prerequisites, and ordering required during recovery.

**Question 3.** Why can shared dependencies pose high risk?

Suggested answer: One shared component can affect multiple activities simultaneously. Without independent fallbacks, it becomes a bottleneck or concentration failure point.

**Question 4.** How do RTO and RPO differ?

Answer: RTO is the target recovery time; RPO is the maximum tolerable data loss, typically measured as a timespan of data. Each informs different decisions.

**Question 5.** Why shouldn't all system recovery times be simply summed?

Suggested answer: Some steps run in parallel while others wait on prerequisite dependencies. Sequence, wait times, and the critical path must be analyzed.

**Question 6.** How are circular dependencies detected?

Suggested answer: Map dependency directions and check whether tools or components needed for recovery rely back on the very system being recovered. Exercises frequently surface hidden circular dependencies.

**Question 7.** Does a supplier SLA guarantee internal activity RTO?

Answer: **No**. Organizations must add time for detection, notification, verification, integration, testing, and returning the service to use.

**Question 8.** When must a dependency map be updated?

Suggested answer: Upon changes to systems, data, suppliers, personnel, sites, architecture, recovery objectives, or when incidents/exercises uncover new dependencies.

---

Managing dependencies in recovery helps organizations understand the real prerequisites to sustain and restore critical operations. When direct, indirect, shared, and hidden dependencies are mapped, assigned owners, aligned with recovery objectives, and tested against scenarios, organizations reduce bottlenecks, eliminate circular lockouts, and build far more viable business continuity plans.
