# Dependency concentration

Dependency concentration is a condition in which multiple services, systems, or processes of an organization rely on a small number of components, capabilities, suppliers, or failure domains. When a shared dependency suffers an outage, is compromised, loses delivery capability, or becomes inaccessible, multiple activities can be impacted simultaneously.

Within the **SECURITY_GOVERNANCE_RISK** module, managing dependency concentration is part of resilience governance. Organizations must understand direct and indirect dependencies, identify common causes, measure the exposure of critical services, evaluate substitutability, and verify that redundancy options are genuinely independent. The goal is to sustain essential capabilities when one component or a group of components fails together.

Dependency concentration is not limited to having one supplier hold a large spend share. An organization might purchase services from several vendors while all of them run on the same cloud platform, identity service, network path, key management system, or operations specialist team. On the surface there appear to be multiple choices, yet an incident at the shared point can disrupt all of them.

The core governance question is: **Which services and objectives will be impacted together if a shared dependency becomes unavailable, loses integrity, or is compromised; and can the organization maintain or recover those capabilities within an acceptable timeframe?**

## 1. The role of dependency concentration in resilience

Resilience is the ability to prepare for, withstand, adapt to, recover from, and continue delivering critical activities during disruptions. An organization can scarcely achieve this without understanding the dependencies that constitute its services.

Analyzing dependency concentration helps:

- Identify single points of failure and common causes capable of affecting multiple services.
- Understand cascading effects across technology, data, people, and suppliers.
- Evaluate the independence of primary and standby infrastructure.
- Determine capabilities to maintain when a supplier or platform goes down.
- Prioritize investments in redundancy, diversification, and switchover capability.
- Design stress test scenarios and recovery exercises.
- Support decisions on conditional concentration acceptance or dependency reduction.
- Provide evidence for BIA, risk registers, and continuity plans.

A service may achieve high SLAs under normal conditions yet remain vulnerable to widespread outage if redundant components share a single failure domain. Therefore, resilience must be evaluated through failure scenarios and functional continuity rather than uptime metrics alone.

## 2. Distinguishing dependency concentration from related concepts

| Concept | Focus | Example |
|---|---|---|
| Dependency | Component or capability a service needs to operate | An app requires DNS and a database |
| Dependency concentration | Multiple services relying on a small number of components or failure domains | Multiple apps sharing one identity system |
| Single point of failure | A component whose failure can cause loss of a critical function due to lack of an effective alternative | A single gateway with no redundancy |
| Common-cause failure | One cause capable of making multiple components fail together | A power outage affecting two server clusters at the same site |
| Vendor concentration | Reliance concentrated on a single supplier or supplier group | Most critical services using one CSP |
| Correlated failure | Failures tending to occur together due to shared dependencies or conditions | Two standby regions impacted by one control plane |
| Systemic risk | Broadly propagating risk across an ecosystem or network | A shared platform outage affecting multiple organizations |
| Resilience | Ability to maintain, adapt, and recover | Shifting workloads to a tested alternative environment |

These concepts are related but not synonymous. A single point of failure is a directly observable case of concentrated reliance; dependency concentration can exist at the network or ecosystem level and reveal itself only when multiple services fail together.

## 3. Dimensions of dependency concentration

Dependencies can concentrate along multiple dimensions simultaneously. Counting suppliers or servers alone does not capture true exposure.

| Dimension | Evaluation question | Example |
|---|---|---|
| Suppliers | Do multiple services rely on the same party? | Multiple SaaS tools running on one CSP |
| Infrastructure | Do systems share clusters, networks, power, or data centers? | Both primary and standby systems at one site |
| Geography | Are components exposed to the same natural disaster or regional event? | Two deployment zones within one natural-hazard region |
| Technology | Do multiple services share platforms or software components? | Multiple apps using the same authentication library |
| Identity and admin rights | Could one identity service or admin account impact many systems? | One IdP granting access across all applications |
| Data | Do multiple processes depend on the same data store or encryption keys? | Multiple apps sharing one KMS |
| Connectivity | Do multiple services share network circuits, DNS, or CDN? | A single connectivity circuit to the cloud |
| People and knowledge | Does one team or individual hold irreplaceable operational capability? | Only one engineer understands a legacy system |
| Supply chain | Do multiple direct suppliers rely on the same subcontractor? | Services sharing one notification platform |
| Process | Do multiple activities rely on one manual workflow or approver? | Every recovery requiring approval from a single person |

Capture both technical and organizational dependencies. A standby plan with dedicated infrastructure yet no staff holding permissions and skills to activate it can still fail when needed.

## 4. Defining analysis scope

Before mapping, define scope and unit of analysis. Start from a critical service, a business process, a technology platform, or the full service portfolio.

Identify:

- Services or processes to maintain.
- Recovery objectives and minimum service levels.
- Supporting assets, data, and components.
- Direct and indirect suppliers.
- Essential sites, regions, networks, and utilities.
- Identities, privileges, and governance systems.
- Required staffing, skills, and knowledge.
- Dependencies shared with other services.
- Disruption timeframes and scenarios under consideration.

Scope must be broad enough to spot common causes yet specific enough to drive action. Inspecting a single app in isolation may miss shared identity or DNS services. Mapping the entire enterprise at too high a level makes it difficult to tell which components need redundancy.

## 5. Classifying dependencies

A dependency catalog needs a consistent taxonomy for analysis and comparison.

Categories may include:

- **Technology dependency:** hardware, software, platforms, runtimes, databases.
- **Infrastructure dependency:** power, cooling, networking, data centers, cloud regions.
- **External service dependency:** SaaS, CSP, payment services, DNS, CDN, telecoms.
- **Data dependency:** master data, data stores, backups, KMS, metadata.
- **Identity dependency:** IdP, directory, MFA, PAM, federation.
- **People dependency:** specialists, approvers, support teams, contractors.
- **Process dependency:** approvals, reconciliations, manual operations, emergency workflows.
- **Supply-chain dependency:** subcontractors, libraries, packages, foundational services.
- **Facility dependency:** workplaces, recovery sites, physical equipment.

A single dependency may span categories. For instance, a cloud service is simultaneously an external service and a technology/infrastructure dependency, while also creating data and identity dependencies. Record primary types and supplementary tags rather than forcing every item into one bucket.

## 6. Building a dependency register

A dependency register catalogs critical dependencies and their relationships to services, assets, and suppliers. It serves as input to concentration analysis, BIA, continuity planning, and risk assessment.

Suggested fields:

| Field | Purpose |
|---|---|
| Dependency ID | Stable identifier |
| Name and type | Identify component or capability |
| Owner | Business/technical owner |
| Provider | Supplier or operating unit |
| Dependent services | Services utilizing the dependency |
| Criticality | Level of criticality |
| Failure domain | Failure domain or common cause |
| Location / region | Relevant sites and regions |
| Data / access | Data and access rights |
| Upstream / downstream | Upstream and downstream dependencies |
| Alternatives | Alternative options |
| Recovery targets | RTO/RPO or recovery time |
| Evidence | Contracts, diagrams, tests, confirmations |
| Review date | Next scheduled review date |

Update the register when architecture, suppliers, data flows, deployment regions, or operating models change. Static lists quickly go stale as systems scale.

## 7. Mapping direct and indirect dependencies

Direct dependencies are components a service calls or uses directly. Indirect dependencies sit behind another component yet can still impact the service.

For example, an application directly uses a SaaS CRM. That SaaS CRM uses a CSP, an identity service, an email platform, and support subcontractors. If one of those underlying components suffers an outage, the organization's application can still be impacted.

Maps should show:

- Business services at the top layer.
- Applications and platforms in the middle layer.
- Suppliers, infrastructure, and utilities at the bottom layer.
- Data, authentication, and connectivity flows.
- Co-dependency relationships among services.
- Failure domains, locations, and administrative control.
- Confidence levels of the underlying data.

Do not map technical links alone. Indicate whether a dependency is strictly required for core functions or supports only secondary features. This clarifies which capabilities can stay up when a component loses availability.

~~~mermaid
flowchart TD
    A[Critical service] --> B[Direct dependencies]
    B --> C[Indirect dependencies]
    C --> D[Failure domains and common causes]
    D --> E[Cascading impact scenarios]
    E --> F[Assess criticality and residual risk]
    F --> G[Diversification, redundancy, or fallback]
    G --> H[Test recovery and update risk register]
~~~

## 8. Failure domains and common causes

A failure domain is the scope of components that can be impacted together by a single fault or event. Identifying failure domains verifies whether standby options are genuinely independent.

Common failure domains:

- A server, cluster, or rack.
- An availability zone or region.
- A data center or geographic area.
- A cloud account, tenant, or control plane.
- An identity service or management system.
- A network circuit, carrier, or DNS provider.
- A power utility or facility provider.
- A storage or key management platform.
- A build/deploy pipeline or artifact registry.
- A staff team, contractor, or approval unit.

Common-cause failure occurs when one cause strikes multiple components. For example, two server clusters sit in separate rooms yet share one power feed and cooling plant. They appear separated yet share a failure domain.

Identify common causes based on real architecture and operations, not logical diagrams alone.

## 9. Identifying single points of failure

A single point of failure (SPOF) is a component whose loss or failure can remove a critical function due to the absence of an effective alternative.

Examples:

- A sole router connecting to a cloud provider.
- A DNS resolver lacking an independent backup.
- A sole admin account authorized to recover all systems.
- A backup repository shared by both primary and standby environments.
- A sole person holding operational details and access keys.
- A manual procedure executable only by one team.

Not every SPOF can or needs to be eliminated immediately. Assess criticality, likelihood, recovery time, cost, and mitigation options. For unavoidable SPOFs, establish compensating controls, monitoring, and explicit residual risk decisions.

## 10. Distinguishing redundancy from independence

Redundancy means having spare components or capacity. Independence means the degree to which standby options are insulated from causes that can bring down the primary component.

A system with two servers still lacks independence if both:

- Reside at the same site.
- Share one power feed or network circuit.
- Use one control plane.
- Share one storage system or encryption key.
- Are administered by one sole account.
- Deploy from one compromised pipeline.

Therefore, evaluate redundancy by failure domain. Having multiple replicas does not guarantee recoverability against every cause. A standby option is useful only when it can be activated, has adequate capacity, and does not depend on the failing component itself.

## 11. Assessing dependency criticality

Criticality reflects how vital a dependency is to sustaining business objectives.

Criteria may include:

- Number of dependent services.
- Criticality of those services.
- Necessity for performing minimum functions.
- Tolerable disruption duration.
- Data and privileges held by the dependency.
- Substitutability and switchover duration.
- Propagation blast radius upon failure.
- Independence of standby options.
- Legal and contractual obligations.
- Recoverability and test evidence.

A dependency may appear minor for one application yet become organizationally critical if many applications use it. Assess both local criticality and aggregate criticality.

## 12. Measuring concentration exposure

No single metric captures dependency concentration completely. Measure across dimensions and publish scope, denominators, and assumptions.

### 12.1. Share of critical services relying on a component

\[
\text{Exposure}_d =
\frac{\text{Number of critical services relying on }d}
{\text{Total critical services in scope}}
\times 100\%
\]

This simple indicator highlights components with wide coverage. However, it weights every service equally; if criticality varies, use weighted exposure.

### 12.2. Weighted exposure

\[
\text{Weighted Exposure}_d =
\frac{\sum_{i \in d} w_i}
{\sum_{i=1}^{n} w_i}
\times 100\%
\]

Where \(w_i\) is the weight of service \(i\), derived from BIA or approved criteria. When a service has multiple dependencies, apply allocation rules to avoid double counting.

### 12.3. Count of shared dependencies

Count direct services, processes, or suppliers relying on the same downstream component. Useful for spotting concentration points, provided it is paired with criticality and substitutability.

### 12.4. Switchover time

Measure estimated or tested time to switch to an alternative. Distinguish planned estimates from actual exercise timings.

### 12.5. Concentration index by share

HHI may be used when groups are measured in consistent units and scope:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Where \(s_i\) is the share of each supplier or dependency group. HHI describes distribution concentration but does not capture common causes, criticality, or recoverability. Do not automatically apply market-competition HHI thresholds to judge resilience risk.

## 13. Network-based concentration analysis

With multiple dependency layers, view the system as a network rather than a flat list. Nodes represent services, components, suppliers, or failure domains; edges represent dependencies required to operate.

Network analysis helps spot:

- Nodes with high numbers of dependent services.
- Intermediary components capable of severing multiple paths.
- Clusters of services converging on one downstream node.
- Alternative paths and bottlenecks.
- Circular dependencies or complex relationships.
- Components holding administrative control across multiple domains.

A heavily connected node is not necessarily high risk if independent, easily substitutable alternatives exist. Conversely, a lightly connected node can be highly critical if it is the sole path to an essential function.

Combine graph analysis with failure scenarios and BIA. Diagrams raise questions; risk assessments and testing confirm endurance.

## 14. Concentration in cloud platforms and control planes

Cloud offers elasticity and multiple availability zones, yet retains shared dependencies at service and management layers.

Examine:

- Cloud accounts, tenants, and organization hierarchies.
- Control planes and managed services.
- IAM, federation, and administrative accounts.
- Regions, availability zones, and inter-region networking.
- DNS, CDN, network gateways, and service endpoints.
- KMS, secret managers, and certificate authorities.
- Backup, snapshot, and storage control planes.
- Deployment pipelines and artifact registries.
- Shared platform services used across workloads.

Multi-region does not guarantee independence automatically. Two regions can rely on one identity provider, one control plane, one network config, or one management key. Identify which services continue running if the control plane fails and how to recover admin access safely.

## 15. Concentration in identity and administrative privileges

Identity providers, directories, MFA, and PAM commonly act as shared dependencies because many applications rely on them for authentication and authorization.

Risks can include:

- IdP unavailability blocking user access across many services.
- Compromised admin accounts creating a wide blast radius.
- MFA or federation failures disrupting sign-ins.
- Identity recovery workflows relying on the failing system itself.
- Untested or unmonitored break-glass accounts.

Assess emergency access options, privileged identity management, directory recoverability, backup credential storage, and controls when the primary IdP fails. Protect, test, and log break-glass accounts; never create broad unmonitored backup admin accounts.

## 16. Concentration in networking, DNS, and telecommunications

Connectivity and name resolution underpin most services.

Points to review:

- Carriers and physical cable routes.
- Routers, firewalls, and gateways.
- Authoritative and recursive DNS.
- CDN, WAF, and DDoS mitigation services.
- VPN and remote access.
- Dedicated links to cloud or partners.
- Network management appliances and configurations.
- IP addressing and certificate issuance systems.

Two circuits can traverse the same conduit, carrier, or exchange point. Two DNS resolvers can rely on the same provider. Verify diversification across physical, supplier, configuration, and operational layers.

## 17. Concentration in data, storage, and encryption keys

Multiple services may rely on one data store, storage system, backup platform, or key management service. If the shared point loses availability or integrity, both primary systems and recovery paths can be compromised.

Evaluate:

- Shared data stores and storage systems.
- Backup repositories and immutable backups.
- KMS/HSM and key management permissions.
- Metadata, catalogs, and schema management systems.
- Replication and synchronization mechanisms.
- Storage zones and failure domains.
- Permissions to delete, alter, and restore data.
- Recoverability when keys or control planes are unavailable.

Backups hold value only if data can be read and restored during a primary outage. If backups share credentials, keys, or admin domains with production, a single incident can compromise both.

## 18. Concentration in software and supply chains

Applications may be business-independent yet share libraries, frameworks, container images, package registries, or deployment pipelines.

Concentration risk arises when:

- A shared library contains a vulnerability affecting multiple products.
- An unavailable package registry halts builds.
- A compromised artifact deploys across multiple services.
- A pipeline or signing key holds permissions across environments.
- A software vendor ends support for a critical component.

Maintain an appropriate SBOM or component inventory, track live versions, protect artifact sources, segregate pipelines, and manage signing keys. Trusted artifact mirrors or resilient build procedures may be required when primary registries fail.

Do not merely count packages. Determine which components sit on execution paths, which services they affect, and whether alternatives exist.

## 19. Concentration in people and knowledge

Human dependencies are often under-documented yet can slow or block recovery.

Examples:

- Only one person knows how to recover a legacy system.
- One individual holds supplier contact details and portal access.
- Only one group is authorized to approve emergency changes.
- A sole specialist understands a proprietary data format.
- Outdated runbooks understood only by veteran operators.

Identify critical skills, deputies, delegation rights, operating documentation, and knowledge transfer plans. Cross-training and drills reduce personal dependency. Yet documentation never fully replaces experience; test whether others can follow instructions to execute procedures.

## 20. Concentration in suppliers and supply chains

Multiple direct suppliers can depend on the same subcontractor or platform. Thus, contract counts do not reflect real diversity.

Identify:

- Parent companies and affiliates.
- Subcontractors processing data or operating services.
- Shared CSPs, identity platforms, and connectivity services.
- Payment, email, SMS, or notification services.
- Support providers and operations centers.
- Geographic regions and executing legal entities.
- Substitutability of sub-suppliers.
- Notification rights when supply chains change.

Where complete visibility is unavailable, document unknowns, uncertainty levels, and conditions for acceptance. Never assume suppliers are independent simply because brand names differ.

## 21. Assessing substitutability and lock-in

Substitutability reflects whether the organization can migrate off a current dependency within needed timeframes and conditions.

Factors:

- Are viable alternative suppliers or technologies available?
- Can data be exported and imported completely?
- Can configurations and workflows be rebuilt?
- Are there dependencies on proprietary APIs or formats?
- Are skills and staff sufficient to operate the new solution?
- Does switchover duration fit within RTO?
- Can systems run in parallel during transition?
- Do contracts cover exit assistance and costs?
- Can services continue if the current supplier is uncooperative?

Exit plans must be tested. Contractual termination clauses do not prove the organization can move data or sustain operations.

## 22. Linking to BIA, MTPD, RTO, and RPO

BIA defines critical processes, disruption impacts, and tolerable downtime. Dependency concentration analysis uses BIA to spot dependencies capable of defeating recovery targets.

- **MTPD/MAO:** maximum tolerable disruption period before impact becomes intolerable.
- **RTO:** target time to recover a service or function.
- **RPO:** maximum acceptable data loss expressed as time.
- **MBCO:** minimum operating level to sustain during disruption.

Check whether dependencies can recover within the service's RTO. If an application has a two-hour RTO while the identity service needs six hours to recover, the application target may be unrealistic.

RPO likewise depends on data paths and storage systems. Backing up data without backing up configs, metadata, or keys can leave recovery incomplete.

## 23. Scenario analysis and cascading impacts

Dependency concentration scenarios should describe the shared point, triggering event, affected services, and consequences.

Suggested structure:

**Shared dependency → cause/event → lost or degraded component → dependent services → business and information security impact.**

Example:

> Multiple critical applications share one IdP. If the IdP becomes unavailable or its admin privileges are compromised, users cannot sign in or attackers can escalate access across multiple apps, causing simultaneous outages and unauthorized data access risks.

Scenarios should record:

- Dependency ID and failure domain.
- Linked services, assets, and data.
- Causes and trigger conditions.
- Blast radius and duration.
- Existing controls.
- Standby options and limitations.
- RTO/RPO and impacts.
- Risk owner and action owner.

Do not assume all services fail together unless a shared mechanism is established. Ground scenarios in architecture, operational data, and evidence.

## 24. Risk assessment by likelihood and impact

Dependency concentration can amplify impact because multiple services fail concurrently. Likelihood considers event probability at the shared dependency; impact considers aggregate consequences and correlation.

Assessment factors:

- Dependency reliability and incident history.
- Probability of common-cause events.
- Exposure and attack surface.
- Number of dependent services and processes.
- Criticality of each service.
- Isolation and switchover capability.
- Detection and recovery times.
- Independence of standby plans.
- Concentration of admin privileges.
- Obligations and customer impacts.

Do not mechanically sum service impacts if consequences overlap or correlate. Define aggregate scenarios and avoid double counting the same harm. Risk scoring must follow organizationally approved methodology.

## 25. Diversification and designing alternative options

Strategies to reduce concentration may include:

- Using independent suppliers or platforms for selected critical services.
- Distributing workloads across genuinely distinct failure domains.
- Maintaining internal operating capability or manual fallbacks.
- Standardizing data and APIs to improve portability.
- Segregating admin privileges and credentials.
- Storing backups independently from primary environments.
- Maintaining copies of artifacts and operating documentation.
- Cross-training multiple staff on critical capabilities.
- Securing contracts and exit support rights.
- Eliminating unnecessary dependencies.

Diversification is not always required for every component. Diversification can raise complexity, cost, attack surface, and operational burden. Weigh resilience benefits against newly introduced risks and realistic organizational capacity.

## 26. Multi-cloud and multi-provider do not automatically create resilience

Using multiple CSPs or vendors can reduce certain dependencies while introducing integration and operational challenges.

Verify:

- Do providers have independent failure domains?
- Do they share an IdP, DNS, network, or KMS?
- Do backups sit outside the primary workload's failure domain?
- Does operations have skills and permissions in each environment?
- Can data and configurations migrate within RTO?
- Are security policies consistent?
- Does monitoring span all environments?
- Has actual switchover been tested?

If both clouds rely on one federated admin account, one pipeline, or one network carrier, shared risks persist. The goal is not provider count, but the ability to continue functions when one failure domain fails.

## 27. Redundancy, failover, and graceful degradation

Several approaches sustain services when a dependency fails:

- **Active-active:** multiple components handle live load.
- **Active-passive:** standby component waits for activation.
- **Warm standby:** standby environment kept near-ready.
- **Cold standby:** standby environment needs prep before use.
- **Manual fallback:** manual workflows or temporary workarounds.
- **Graceful degradation:** disabling non-core features while keeping essential functions up.

Each approach carries requirements for data, synchronization, capacity, permissions, staffing, and testing. Active-active can boost availability yet introduces data sync and fault propagation risks. Cold standby lowers cost yet may miss tight RTOs.

Define minimum sustainable functions and criteria for accepting degradation. Not every secondary feature needs recovery alongside core services.

## 28. Verifying standby independence

Standby plans must be verified across layers:

- Physical site and geographic region.
- Power, cooling, and networking.
- Suppliers and subcontractors.
- Identity providers and admin privileges.
- Control planes and management systems.
- KMS, secret stores, and certificate authorities.
- Backup repositories and delete permissions.
- Pipelines, artifacts, and configuration sources.
- Staffing and approval workflows.
- Contracts, licenses, and support capacity.

Ask: if the primary dependency disappears entirely, can operations access and activate standby? If the primary IdP fails, can emergency admin authentication proceed? If the control plane fails, does the data plane keep running and remain recoverable?

Test outputs must record assumptions, limits, and evidence. Never mark an option "independent" simply because region or vendor names differ.

## 29. Stress testing and scenario testing

Stress tests evaluate endurance against adverse events beyond normal operating conditions.

Scenarios may include:

- Extended outage of a critical CSP or SaaS provider.
- Primary IdP unavailability during an active incident response.
- Disruption of DNS or primary network connectivity.
- Isolation of a region or site.
- KMS inability to grant decryption rights.
- Compromised or inaccessible backup repository.
- Disrupted package registry or pipeline.
- Outage of a shared sub-supplier.
- Unavailability of specialist operations staff.
- Multiple dependencies failing due to a single common cause.

Each test must define objectives, scope, assumptions, participants, success criteria, abort conditions, and production safeguards. Never induce live production failures without approval and safety measures.

## 30. Measuring and monitoring concentration risk

Dashboards must show concentration levels, criticality, independence, and recoverability.

Suggested metrics:

| Metric | Meaning | Notes |
|---|---|---|
| Critical service dependency share | Share of critical services sharing one component | Clarify denominators |
| Weighted dependency exposure | Exposure weighted by BIA | Publish weighting methodology |
| Common failure domain count | Services residing inside one failure domain | Verify actual relationships |
| Single point of failure count | Unmitigated SPOFs | Categorize by criticality |
| Dependency mapping coverage | % of critical services with dependency maps | Assess depth, not mere existence |
| Independent recovery coverage | % of services with tested independent recovery | Separate plans from test outcomes |
| Tested failover success | % of failover tests meeting criteria | Record scope and conditions |
| Tested recovery time | Actual recovery time in drills | Compare against RTO |
| Exit/portability readiness | Readiness to migrate off a dependency | Verify data and configurations |
| Critical dependency overdue review | Critical dependencies overdue for review | Assign owners and triggers |
| Open common-cause actions | Incomplete common-cause mitigations | Track by priority |

Each metric requires a definition, data source, owner, cadence, threshold, and action on breach. Avoid using raw dependency count alone; reducing count can increase concentration if remaining services converge on one point.

## 31. Change governance and updating dependency maps

Dependencies shift whenever architecture, suppliers, data, or operating workflows change. Embed dependency reviews into change management.

Review triggers:

- Adding or replacing suppliers.
- Shifting regions, sites, or network paths.
- Adding new identity services or integrations.
- Changing KMS, backups, or storage.
- Upgrading shared platforms, runtimes, or libraries.
- Altering admin privileges and support models.
- Merging systems or consolidating platforms.
- Subprocessor changes.
- Changing business processes or criticality tiers.
- Incidents or near misses revealing shared dependencies.

Material changes must update the dependency register, risk register, BIA, and continuity plans. If full map updates cannot precede deployment, document interim scope, accountable owners, and completion deadlines.

## 32. Integration with business continuity and disaster recovery

Dependency concentration must feed into BCP and DRP to ensure recovery does not depend on the very component that failed.

Check:

- Dependencies required to activate BCP/DRP.
- Access rights when primary systems are down.
- Alternative communication channels and command systems.
- Access to runbooks and backup configurations.
- Recoverability of identity, DNS, networking, and keys.
- Recovery sequencing among dependent services.
- Supplier capacity during wide-area scenarios.
- Minimum sustainable service levels.
- Manual procedures and criteria for returning to normal.

A DR plan can stall if operators cannot reach admin accounts, docs, or keys. Test dependencies supporting the recovery process itself.

## 33. Risk register for dependency concentration

Risk records should clearly describe the shared dependency and aggregate consequences.

Suggested fields:

~~~yaml
risk_id: RISK-RES-026
title: Multiple critical services rely on one identity provider
dependency_ids:
  - DEP-IDP-001
failure_domain: central_identity_control_plane
dependent_services:
  - customer_portal
  - finance_platform
  - operations_console
scenario:
  cause: IdP unavailability or compromised admin privileges
  event: Multiple services cannot authenticate or suffer unauthorized access
  consequence: Simultaneous outage and data exposure risk
inherent_risk:
  likelihood: Medium
  impact: High
existing_controls:
  - replicated_directory
  - privileged_access_monitoring
treatment:
  strategy: Mitigate
  actions:
    - test_emergency_access
    - isolate_break_glass_controls
    - validate_recovery_runbook
risk_owner: identity_service_owner
residual_risk: Pending validation
review_trigger:
  - identity_architecture_change
  - major_authentication_incident
~~~

This is an illustrative example, not a mandatory schema. Organizations must standardize fields, allowed values, scoring methodology, and links to the dependency register, BIA, and continuity plans.

## 34. Roles and responsibilities

Managing dependency concentration requires coordination across business, architecture, operations, information security, and third-party governance.

| Role | Responsibilities |
|---|---|
| Business owner | Define critical services and tolerable outage levels |
| Service owner | Manage service dependencies and recovery plans |
| Enterprise architect | Maintain architecture and dependency maps |
| Infrastructure / platform owner | Identify failure domains and technical options |
| Network / identity / data owner | Manage specialized foundational dependencies |
| Vendor owner / procurement | Track suppliers and subcontractors |
| Information security | Assess compromise risk, admin privileges, and controls |
| Business continuity | Link BIA, BCP, DRP, and testing |
| Risk management | Aggregate concentration risk, appetite, and residual risk |
| Legal / privacy / compliance | Evaluate obligations and contractual terms |
| Leadership / approver | Approve appetite, exceptions, and de-concentration investments |
| Internal audit | Conduct independent assurance per plan |

Every critical dependency needs an owner. The enterprise risk owner aggregates concentration risk; service owners are accountable for their service's dependencies and recoverability.

## 35. Practical example: Multiple applications sharing one IdP

An enterprise operates a customer portal, finance platform, and operations console. Three apps built by separate teams all rely on one IdP for authentication.

**Identification:** dependency mapping shows the IdP sits in the access path of all three services. The IdP's standby system also shares the same control plane and admin accounts.

**Scenario:** IdP unavailability or compromised admin accounts can block logins or impact multiple apps concurrently.

**Assessment:** determine critical services, RTO, admin privileges, emergency authentication options, and directory replica independence.

**Treatment:** test controlled break-glass access, segregate admin privileges, store runbooks outside the IdP, define access steps when federation fails, and test recovery.

**Verification:** exercise loss of primary IdP; measure recovery time, verify logs, and test emergency access.

Outcomes must update the risk register, BCP/DRP, and dependency register. A backup IdP qualifies as a mitigation only if it operates independently when the primary IdP fails.

## 36. Practical example: Multiple SaaS providers sharing one CSP

An organization uses three separate SaaS products for CRM, HR, and ticketing. Supply-chain assessment reveals all three run on the same CSP and shared underlying identity service.

**Mapping:** record the three SaaS tools, shared CSP, regions, IdP, storage, and relevant subcontractors.

**Scenario:** a widespread CSP or IdP outage takes down all three services simultaneously; the organization cannot fall back onto one SaaS to sustain workflows.

**Assessment:** examine criticality of each process, data, export capability, and interim manual workflows.

**Treatment:** prepare essential data replicas, manual workflows for minimum functions, request failure-domain details from suppliers, and test recovery.

**Monitoring:** review subprocessor changes, test portability, update the dependency register, and reassess concentration when onboarding new services.

Replacing all three SaaS tools is not always necessary. Impact can be reduced by ensuring essential data, identity, and continuity procedures do not share one failure domain.

## 37. Common mistakes

- Counting direct suppliers while overlooking downstream dependencies.
- Assuming multiple servers or regions are independent without verifying failure domains.
- Failing to map identity, DNS, KMS, networking, and control planes.
- Overlooking human and operational knowledge dependencies.
- Failing to link the dependency register to BIA and the risk register.
- Measuring concentration with a single metric.
- Mechanically adding service impacts and double counting consequences.
- Treating backups as independent despite shared privileges, keys, or admin domains.
- Having exit plans without testing data export and migration.
- Over-diversifying beyond operational capacity.
- Failing to test break-glass access and emergency admin rights.
- Not updating maps when architectures or subprocessors change.
- Closing actions upon writing documents without testing.
- Failing to assign owners to critical dependencies.

## 38. Dependency concentration self-review checklist

| Question | Required evidence or action |
|---|---|
| Are critical services and processes identified? | BIA, service inventory, and owners |
| Are direct and indirect dependencies mapped? | Dependency register and architecture maps |
| Are failure domains and common causes identified? | Failure-domain analysis |
| Are SPOFs logged and addressed? | Risk register and treatment plans |
| Have all concentration dimensions been examined? | Provider, infrastructure, geography, technology, identity, data, people |
| Is exposure measured with clear denominators? | Weighted exposure and measurement method |
| Are standby plans genuinely independent? | Evidence across site, network, identity, KMS, and control plane |
| Are RTO/RPO achievable given dependencies? | BIA and recovery outcomes |
| Are alternatives or fallbacks defined? | Exit plans and manual workarounds |
| Have data portability and backups been tested? | Export, restore, and integrity tests |
| Do staffing and knowledge have backups? | Skill matrices, runbooks, and cross-training |
| Have subcontractors and fourth parties been reviewed? | Subcontractor maps and assurance evidence |
| Do stress tests cover common causes? | Scenarios, exercise outputs, corrective actions |
| Are maps updated upon changes? | Change records and review history |
| Does residual risk have an owner and approval? | Risk acceptance and review dates |

## 39. Learning outcomes self-check

Upon completing this lesson, learners should be able to:

1. Explain dependency concentration and distinguish it from dependency, SPOF, common-cause failure, and vendor concentration.
2. Identify concentration dimensions across technology, infrastructure, data, identity, people, and supply chains.
3. Build a dependency register and direct/indirect dependency maps.
4. Identify failure domains and causes capable of knocking out multiple services together.
5. Evaluate criticality, weighted exposure, and limitations of concentration metrics.
6. Analyze cascading impacts and common-cause scenarios.
7. Assess independence of redundancy, backups, and recovery plans.
8. Link dependencies to BIA, MTPD, RTO, RPO, and MBCO.
9. Select appropriate diversification, fallback, and exit strategies.
10. Design stress tests, exercises, and tracking metrics.
11. Assign responsibilities, update the risk register, and manage residual risk.

Dependency concentration shows how multiple services can be fragile together even when individual components look stable. When organizations map dependency layers, identify failure domains, inspect common causes, and test alternatives, resilience rests on real evidence. The goal is to sustain essential functions when a dependency fails while explicitly managing remaining concentration within the organization's risk appetite and capabilities.
