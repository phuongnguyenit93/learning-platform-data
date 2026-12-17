# Risk Propagation

Risk propagation describes how an event, weakness, or change in one asset, business unit, or third party can transmit impacts to other components, generating additional risks or amplifying initial consequences. In a heavily interconnected system, an incident does not necessarily stop where it begins. A compromised account can open paths to multiple applications; an identity provider outage can lock users out of many services; a shared misconfiguration can affect multiple environments simultaneously.

Propagation analysis helps an enterprise see the links between individual risks and the system-wide risk picture. Rather than asking only "what damage can the initial event cause?", assessors also ask "where can that event transmit, what does it trigger next, which components depend on it, and which objectives can the consequences reach?". This perspective helps identify concentration points, single points of failure, dependency chains, and places where controls must be placed to prevent cascading effects.

Within the **SECURITY_GOVERNANCE_RISK** module, risk propagation connects asset identification, likelihood and impact assessment, risk appetite, risk treatment, and residual risk tracking. It is an essential part of risk aggregation: organizations must understand not only individual risks, but also how they interact, depend on one another, and jointly impact services, data, customers, and business objectives.

## 1. What Is Risk Propagation?

Risk propagation is the process by which a risk or impact transmits from one component to another through technical, operational, organizational, contractual, or economic relationships. The initiating component may be an asset, service, process, person, vendor, or external event. Receiving components may depend directly on the source or sit at a further tier along the chain.

For example, an identity service provider suffers an outage. Enterprise login systems cannot authenticate users; staff cannot access support systems; customer request handling slows down; and some response activities are impacted if admin tools use the same identity mechanism. The initial vendor event has propagated across multiple services and processes.

Propagation can increase:

- the number of affected assets, services, and business units;
- the scope of impacted data or users;
- outage duration and recovery time;
- severity of consequences;
- likelihood of secondary events occurring;
- degree of reliance on a vendor or shared component;
- difficulty in coordination, response, and recovery.

Propagation does not inevitably cause all risks to increase. Effective controls, isolation mechanisms, or redundancy options can block the transmission path and contain the incident within its initial scope.

## 2. Distinguishing Propagation, Aggregation, and Related Concepts

These concepts are related yet describe different perspectives.

| Concept | Focus | Key Question |
|---|---|---|
| Risk propagation | How events or impacts move through dependency relationships | Which components can a risk transmit to and through what mechanism? |
| Risk aggregation | Risk picture at the portfolio, unit, or enterprise level | When examining multiple risks together, what is total exposure? |
| Correlation | Degree to which events or variations tend to appear together | Do risks rise or fall together due to a common factor? |
| Dependency | One component requiring another to operate | If the providing component is unavailable, how is the consuming component affected? |
| Concentration risk | Many operations relying on the same source or control point | How many services can an outage at one vendor or platform affect? |
| Cascading failure | One failure triggering subsequent failures in a chain | Can an incident in one place push other components past thresholds into failure? |
| Contagion | Impact spreading across a network of relationships, often fast and hard to control | Can an incident at one organization or partner spread to others? |

Propagation describes transmission paths; aggregation describes combining risk levels and impacts at a higher level. Propagation analysis provides critical inputs to aggregation, though the two do not replace each other.

Correlation is also not synonymous with propagation. Two systems may fail together due to a common cause, such as a data center power outage, without either system causing the other to fail. Conversely, an incident can transmit directly via a dependency relationship even when historical data is insufficient to compute correlation.

## 3. Components of a Propagation Path

Analyzing propagation requires describing nodes, edges, initiating events, transmission mechanisms, and consequences.

| Component | Meaning | Example |
|---|---|---|
| Source / initiating event | Origin or triggering event | Identity provider outage |
| Node | Asset, service, process, person, or organization in the network | Customer portal, support system, operations staff |
| Edge / dependency | Connection or dependency between nodes | Customer portal requires identity service for authentication |
| Propagation mechanism | Mechanism transmitting impact to the next node | Unable to issue tokens, request queue builds up, staff unable to process |
| Intermediate event | Triggered intermediate occurrence | Users cannot log in, requests backlog |
| Secondary risk | Secondary risk emerging from initial impact | SLA delays, manual errors, inability to support customers |
| Impact endpoint | Final objective or stakeholder bearing consequences | Customers, revenue, service obligations, reputation |
| Control / barrier | Measure preventing, detecting, or limiting propagation | Backup identity, safe caching, emergency access workflow |

A propagation path can branch. A single source incident can simultaneously impact applications, monitoring systems, support processes, and recovery capacity. Shared nodes must be identified because they often generate broad blast radii.

### 3.1. Describing a Propagation Scenario

A useful scenario should answer:

1. What is the initiating event and where does it occur?
2. What conditions allow the event to begin?
3. Which component receives the initial impact?
4. Which dependency relationship transmits the impact?
5. What mechanism causes the next component to be affected?
6. What branches or secondary events exist?
7. Which controls can prevent or slow propagation?
8. What is the final impact on assets, services, and objectives?
9. How fast can propagation unfold and how long can it last?

Do not describe propagation as a string of system names lacking causal links. Clearly state why node A can affect node B.

## 4. Common Types of Risk Propagation

### 4.1. Direct Propagation via Technical Dependencies

One service calls an API, database, identity platform, or network infrastructure of another service. When the providing component suffers an incident, the consuming component can lose functionality.

Example: the order management system depends on a central database. Database unavailability prevents the app from reading orders, staff cannot process fulfillment, and customers receive no updates.

### 4.2. Cascading Propagation

An event causes the first component to fail, and that failure triggers subsequent failures. The chain may continue until halted by a control, resource limit, or independent component.

Example: a slow authentication service causes apps to retry logins repeatedly; rising requests overload the gateway; gateway overload causes many other services to stop responding; operations teams cannot reach admin tools to remediate.

### 4.3. Propagation via Common Cause

Two or more components are impacted simultaneously by one common cause. This may be a power zone, data center, network provider, cloud platform, software library, or shared admin account.

Example: two supposedly redundant environments sit in the same infrastructure region or share one DNS service. A failure at the shared point can disable service capacity in both environments.

### 4.4. Propagation via Supply Chain and Third Parties

Risk can travel from a primary vendor to subcontractors, integration platforms, customers, or other partners. A vendor holding broad access or supplying a shared component can become a propagation channel.

Example: a vendor's support account is compromised; the attacker uses remote access to enter customer environments, then accesses data or deploys malware across connected systems.

### 4.5. Propagation via Trust Relationships and Access Rights

Trusted connections across networks, applications, tenants, service accounts, or organizations can create lateral paths. When an account or trust domain is breached, impact can extend beyond the initial system.

Example: a shared admin account across environments is exposed; that access enables configuration changes across both development and production.

### 4.6. Propagation via Processes and People

Technical incidents create operational pressure, leading to manual workarounds, skipped verification steps, or improper use of emergency accounts. Conversely, a process error can trigger a technical incident.

Example: monitoring outage stops staff from receiving alerts; operations switches to manual handling without dual verification; an incorrect configuration change spreads the incident further.

### 4.7. Cross-Propagation Between Risk Types

A cybersecurity incident can concurrently generate confidentiality, integrity, availability, privacy, compliance, financial, and reputational risks. Impact on one dimension can trigger risk in another.

Example: unauthorized customer data access leads to investigation and notification obligations, complaints, legal costs, loss of trust, and operational disruption.

### 4.8. Delayed Propagation

Not all consequences emerge immediately. A compromised account may be used quietly to gather intelligence over a long period before destructive action occurs. A vendor changing terms or losing financial viability may only affect the enterprise after inventory, contracts, or alternatives run out.

Analysis must consider time lags between initiating events and final impact, as delays can hinder detection and cause early indicators to understate building severity.

### 4.9. Amplifying Feedback Loops

One impact can create conditions that intensify subsequent impacts, forming a feedback loop. For instance, a slow service causes users to retry repeatedly; retries overload the system further; overload triggers more retries. Loops can turn a minor glitch into a widespread outage.

## 5. Factors Increasing Propagation Likelihood

Certain architectural and operational traits allow incidents to travel farther or become harder to contain:

- **Tight coupling:** multiple services require one component to function.
- **Concentration:** multiple apps share one vendor, infrastructure region, account, or platform.
- **Overly broad privileges:** accounts, API keys, or connections can access many assets.
- **Lack of segmentation:** an incident in one zone can move into another zone.
- **Single points of failure:** a component lacks an independent alternative.
- **Low replaceability:** inability to switch to another vendor or process in suitable time.
- **Shared controls:** multiple services rely on the same monitoring tool or protection mechanism.
- **Low observability:** difficulty seeing how far impact has spread.
- **Constrained resources:** queues, connections, memory, or staffing are easily overwhelmed.
- **Interdependent recovery:** restoring one service requires restoring another component first.
- **Lack of integration testing:** components are tested individually without testing cascading failures.
- **Incomplete vendor governance:** unclear subcontractors, access privileges, and notification duties.

A central node in a dependency network can exert huge impact even if it processes no sensitive data itself. Thus, criticality must consider both connectivity roles and transmission potential.

## 6. Modeling Propagation Paths

Modeling helps teams see component relationships and identify control points. Specialized software is not mandatory; diagrams, dependency tables, and structured scenarios suffice for smaller scopes.

### 6.1. Node-and-Link Diagrams

In a diagram, nodes represent assets, services, vendors, processes, or objectives. Arrows show dependency or impact transmission direction. Annotate the meaning of each link, such as data, authentication, network, access rights, operational support, or contractual obligation.

Illustrative example:

~~~mermaid
flowchart LR
    A[Identity Provider] -->|Authentication| B[Customer Portal]
    A -->|Authentication| C[Support System]
    A -->|Admin Login| D[Operations Tools]
    B -->|Service Requests| E[Order System]
    C -->|Ticket Handling| F[Customer Care Process]
    D -->|Monitoring & Recovery| G[Response Team]
    E -->|Order Status| F
~~~

If the identity provider is disrupted, multiple branches can be impacted at once. If operations tools also depend on the same provider, the response team may lose a critical access channel during the incident itself.

### 6.2. Dependency Table

| Providing Component | Dependent Component | Dependency Type | Consequence When Providing Component Is Lost |
|---|---|---|---|
| Identity platform | Customer portal | Authentication | Customers cannot log in |
| Identity platform | Operations tools | Admin login | Staff struggle to investigate and recover |
| DNS service | Multiple applications | Name resolution | Applications cannot locate target services |
| Cloud provider | Order system | Compute/storage infra | Order processing disrupted |
| Telecom provider | Support center | Connectivity | Staff cannot contact customers |

Tables must be updated alongside architectural and contractual changes. Dependencies are not merely technical links; they can also be key personnel, approval workflows, data, licenses, or support services.

### 6.3. Describing Meaningful Links

Each link should include attributes:

- direction of dependency or impact transmission;
- relationship type;
- conditions required for impact to pass through;
- criticality level;
- tolerable duration when dependency is lost;
- fallback options;
- controls preventing or limiting propagation;
- information owner.

Do not draw every technical connection as an identical arrow. Read-only data access differs from admin rights able to alter configuration; a service with caching and fallback modes differs from one that halts completely when a source dependency drops.

## 7. Risk Propagation Analysis Process

A practical process can consist of nine steps:

~~~mermaid
flowchart TD
    A[Select critical risk or service] --> B[Identify initiating event]
    B --> C[Map assets and dependencies]
    C --> D[Identify transmission mechanisms & secondary branches]
    D --> E[Assess amplification & blocking points]
    E --> F[Build propagation scenarios]
    F --> G[Assess aggregated impact & risk]
    G --> H[Select controls & recovery plans]
    H --> I[Monitor metrics & update model]
    I --> C
~~~

### Step 1. Select Analysis Scope

Choose a critical service, important asset, vendor, or scenario likely to affect multiple units. Define the analytical objective: understanding single points of failure, assessing third-party risk, preparing response, designing redundancy, or supporting investment decisions.

### Step 2. Identify Initiating Event

Describe the event and triggering conditions, such as compromised admin account, vendor outage, misconfiguration, connectivity loss, malware, or data corruption. Distinguish the initiating event from final consequences.

### Step 3. Map Assets and Dependencies

Identify related systems, data, services, processes, units, vendors, and people. Gather architecture diagrams, data flows, contracts, asset inventories, identity relationships, and recovery plans.

### Step 4. Identify Transmission Mechanisms

For each link, explain why an event at the upstream node can affect the downstream node. Examine authentication flows, data, access rights, connectivity, resources, processes, and obligations.

### Step 5. Locate Amplification and Blocking Points

Identify shared components, single points of failure, broad privileges, feedback loops, easily overloaded queues, and blind spots. Simultaneously identify segmentation, resource limits, redundancy, manual procedures, and controls capable of stopping propagation.

### Step 6. Build Propagation Scenarios

Draft one or more chronological scenarios. Document conditions, affected nodes, propagation timing, secondary branches, stopping conditions, and assumptions. Do not build only worst-case scenarios; include baseline and plausible adverse scenarios.

### Step 7. Assess Aggregated Impact and Risk

Evaluate impact on confidentiality, integrity, availability, customers, finances, obligations, reputation, and recoverability. Determine concentration levels, count of impacted services, and whether risks share a common cause. Avoid summing scores or counting the same consequence multiple times.

### Step 8. Select Controls and Recovery Plans

Consider controls at the source, along the transmission path, and at receiving components. Add segmentation, least privilege, resource caps, independent redundancy, cross-service monitoring, emergency procedures, or vendor exit options.

### Step 9. Monitor and Update

Assign owners to critical dependencies, monitor warning indicators, exercise scenarios, and update maps when architecture or vendors change.

## 8. Analyzing Propagation Severity and Node Criticality

Not all nodes in a network carry equal influence. A component may have low standalone risk yet serve as a junction for many services. If it fails, impact can spread widely.

### 8.1. Dependency Count

Count components directly or indirectly dependent on a node. Many dependencies signal broad blast radius, though each dependency's criticality and replaceability must be weighed.

### 8.2. Centrality and Bridging Role

In network analysis, centrality describes ways a node occupies an important position. For example, a node with many direct links may be a concentration hub; a node lying on many paths between clusters may act as a bridge. These are indicators for deeper investigation, not automated risk scores.

### 8.3. Chain Depth

An event may travel across multiple tiers: vendor → shared platform → application → process → customer. Longer chains provide more opportunities for controls to block impact, yet can also introduce secondary consequences and delays.

### 8.4. Replaceability

A dependency may be important yet less hazardous if a tested fallback can activate in adequate time. Distinguish "holding a backup contract" from "proven ability to fail over."

### 8.5. Propagation Speed and Response Time

If impact travels faster than detection and response times, containment capability will be low. For instance, malware can move laterally across a network faster than ops teams receive alerts. Enterprises need to know detection, isolation, decision, and recovery times at each tier.

### 8.6. Shared Impact Scope

Multiple services may share a component or face the same external cause. Identify how many services, customers, locations, and objectives could be affected simultaneously. This is essential when assessing concentration risk.

## 9. Distinguishing Propagation Paths from Correlation

Two risks may appear together due to a common cause without transmitting impact to each other. For example, a power outage simultaneously affects network and server systems at one site. That is a common-cause risk.

Conversely, one system can cause another to fail through a dependency relationship. For example, a slow authentication service causes apps to continuously retry requests, overloading the gateway. That is a propagation path with a causal mechanism.

| Indicator | Propagation | Correlation / Common Cause |
|---|---|---|
| Relationship | Transmission path or triggering mechanism between nodes | May share an influencing factor without directly affecting each other |
| Sequence | Typically has ordering or triggering conditions | May occur nearly simultaneously |
| Evidence to seek | Dependency flows, privileges, data, resources, or event chains | Shared factor, geographic scope, vendor, or environmental condition |
| Controls | Block transmission path, isolate, restrict privileges, redundancy | Source diversification, geographic distribution, reducing shared dependencies |

In practice, one scenario may combine both. A shared vendor can act as a common cause across services, after which failure in one service propagates to another process. Describe each mechanism separately to avoid confusion.

## 10. Assessing and Controlling Amplification Points

Amplification points are components or conditions that make impacts spread farther, faster, or more severely. Controls should be placed across multiple layers.

### 10.1. Controls at the Source

- protect privileged accounts and credentials;
- manage vulnerabilities and configuration changes;
- control vendor access;
- monitor anomalous behavior;
- verify integrity of software and updates;
- improve reliability of critical initiating components.

### 10.2. Controls Along the Transmission Path

- network segmentation and admin plane isolation;
- least privilege and scoping of tokens/API keys;
- rate limiting, timeouts, retry caps, and circuit breakers;
- service-to-service authentication and data flow controls;
- filtering, inspection, and limiting third-party connections;
- resource quotas so failures cannot exhaust shared capacity.

### 10.3. Controls at Receiving Components

- input validation and integrity checking;
- graceful handling when dependent services are unavailable;
- controlled degraded operating modes;
- bounded queues and replay mechanisms;
- alerting when dependencies breach thresholds;
- dual-verified manual procedures for critical operations.

### 10.4. Recovery Controls

- redundancy independent across region, network, identity, and power;
- isolated backups and restore testing;
- vendor fallback plans;
- isolation and prioritized recovery runbooks;
- cross-service incident exercises;
- independent emergency communication channels and access rights.

Redundancy is truly independent only if it does not share a failure cause. Two systems on separate servers within the same region, sharing admin accounts and the same identity platform, can still fail concurrently.

## 11. Cascading Scenario Analysis

Scenario analysis tests how an incident can unfold over time and where it can be interrupted. An event table can be used:

| Time | Event | Affected Component | Transmission Mechanism | Control Opportunity |
|---|---|---|---|---|
| T0 | Identity provider outage | Authentication service | Unable to issue tokens | Switch to backup identity mechanism |
| T1 | Apps cannot authenticate users | Customer portal, support system | Direct dependency | Degraded mode, status notices |
| T2 | Support requests backlog | Customer care process | Secondary operational impact | Backup queues and priority triage |
| T3 | Staff cannot access admin tools | Operations team | Tools use same identity | Independently controlled emergency accounts |
| T4 | Prolonged recovery time | Customers and services | Multiple dependencies impacted together | Cross-service runbooks, out-of-band comms |

The table does not predict every exact development. It helps teams identify conditions, sequencing, timing, and intervention points. In workshops, one assumption can be varied to test how the system responds.

## 12. Linking Propagation to Risk Aggregation

When aggregating multiple risks, enterprises must account for propagation paths and dependencies to avoid underestimating or double-counting impacts.

### 12.1. Do Not Mechanically Sum Risk Scores

Likelihood and impact ratings typically use ordinal scales. Adding scores across risks does not automatically yield a meaningful enterprise risk level. If multiple risks depend on one component, a single shared scenario may exist rather than multiple independent events.

For example, an identity provider outage may appear in risk records for the customer portal, operations tools, and support system. During aggregation, do not count it as three independent incidents if all stem from one cause. Represent one common-cause scenario with multiple consequences.

### 12.2. Avoid Double-Counting Losses

One incident can produce multiple related consequences. For example, service disruption causes lost revenue, recovery costs, and SLA penalties. If a cost is already included in disruption loss or compensation, avoid counting it again.

Identify:

- initiating event and distinct consequences;
- which consequences are sub-components of other consequences;
- which cost items are already included in estimates;
- which risks share a single source;
- which scenarios can occur concurrently;
- affected timeframe and scope.

### 12.3. Aggregate by Objectives and Services

Beyond grouping by risk category, aggregate by critical service, customer, process, geographic region, and vendor. A report grouped under "cybersecurity" may hide the fact that diverse risks threaten one single service.

### 12.4. Consider Concentration and Correlation

If multiple services share a vendor or platform, total risk may exceed what individual service views suggest. Examine shared events, concurrent blast radius, replaceability, and backup independence.

## 13. Metrics for Tracking Propagation

Metrics should reflect dependency levels, concentration, observability, and containment capability.

| Metric Group | Example | Meaning |
|---|---|---|
| Dependency | Number of critical services dependent on one component | Identifies concentration points |
| Vendor | Percentage of critical services sharing one vendor or region | Measures shared reliance |
| Access rights | Number of accounts/API keys with multi-system access | Identifies privilege-based propagation paths |
| Segmentation | Percentage of zones/systems with tested boundaries and controls | Measures lateral containment |
| Redundancy | Percentage of critical dependencies with exercised fallbacks | Measures fault tolerance |
| Detection | Time to detect impact on dependent components | Evaluates observability |
| Isolation | Time from detection to isolating the propagation path | Measures amplification prevention |
| Recovery | Time to restore dependent services in priority order | Measures end-to-end chain recovery |
| Linked incidents | Number of incidents affecting multiple services concurrently | Identifies propagation trends |
| Testing | Percentage of cross-service scenarios exercised satisfactorily | Evaluates cascading response readiness |

Metrics require definitions, data sources, owners, frequencies, and action thresholds. Do not merely count connections; distinguish critical links, write/admin privilege links, and links with fallback options.

## 14. Roles and Responsibilities

| Role | Responsibility in Propagation Analysis |
|---|---|
| Service owner | Define critical services, disruption tolerance, and dependencies |
| Asset / system owner | Provide architecture, data flows, privileges, and operating conditions |
| CISO / Information security | Assess threat-driven propagation paths, access rights, and security controls |
| Architects / platform teams | Identify technical dependencies, single points of failure, and isolation capability |
| Risk governance | Aggregate scenarios, validate links, and assess portfolio exposure |
| Vendor management | Provide supply chain info, subcontractors, and exit options |
| Operations / incident response | Build runbooks, metrics, exercises, and coordination mechanisms |
| Legal / compliance | Clarify notification duties, contracts, and related liabilities |
| Executive management | Decide on resources, acceptance levels, and concentration treatment priorities |

No single team typically holds full visibility of all dependencies. Analysis requires collaboration across service owners, technical teams, business units, vendor managers, and risk governance.

## 15. Example: Identity Provider Incident Propagating to Customer Service

An enterprise operates an online service portal. Both customers and staff use an external vendor's identity platform. Admin tools, support systems, and certain recovery workflows also use this same platform.

### 15.1. Initiating Event

The identity provider suffers a widespread error, failing to issue new tokens and responding slowly. Some already signed-in sessions remain active briefly, while new users and staff needing re-authentication cannot access systems.

### 15.2. Propagation Path

~~~mermaid
flowchart TD
    A[Identity provider outage] --> B[Customers cannot log in]
    A --> C[Support staff cannot log in]
    A --> D[Ops team struggles to access admin tools]
    B --> E[Service requests and transactions delayed]
    C --> F[Customer care queue grows]
    D --> G[Investigation and recovery slowed]
    E --> H[SLA and customer experience impacted]
    F --> H
    G --> I[Outage duration prolonged]
    I --> H
~~~

### 15.3. Secondary Risks

- customers cannot access services;
- staff cannot process requests;
- ops team struggles to access admin tools;
- queues and workloads increase;
- staff may revert to manual workarounds, raising error risk;
- prolonged downtime impacts service commitments and trust.

### 15.4. Amplification Points

The concentration point is multiple user groups and admin tools relying on one identity provider. If emergency access channels also use the same platform, the response team can lose administrative capability during the incident.

### 15.5. Measures to Reduce Propagation

- design independent, controlled, and logged emergency access mechanisms;
- evaluate switching to a backup vendor or fallback identity option;
- identify which functions can keep operating with valid sessions or degraded mode;
- cap retries and use circuit breakers to prevent load amplification;
- establish notification and coordination channels outside affected systems;
- exercise identity provider unavailability scenarios;
- monitor shared dependencies between customer services and operations tools.

### 15.6. Verification Evidence

The enterprise must verify failover time, scope of maintained services, proper adherence to emergency access procedures, log completeness, and whether actual recovery time meets targets. Merely logging "emergency accounts exist" does not prove response capability.

## 16. Example: Contagion via Vendor Account

A software support vendor holds remote access accounts into multiple customer environments. A vendor employee is phished for credentials. The attacker uses the account to access the support portal, then attempts to pivot into customer environments.

Analysis must examine:

- whether vendor accounts enforce phishing-resistant MFA;
- whether privileges are scoped by customer and time-bound;
- whether approval is required before each access session;
- whether support sessions are recorded and monitored;
- whether connections are segmented from production environments;
- whether the vendor can access multiple customers with one account;
- whether a bulk revocation procedure exists upon incident detection;
- how incident notification and joint investigation are governed.

A control at the source such as account protection reduces compromise likelihood. Path controls such as segmentation and least privilege limit scope. Receiving controls such as monitoring, blocking anomalous behavior, and verifying changes detect or prevent impact. Layering avoids dependence on a single barrier.

## 17. Exercising and Testing Propagation Containment

Dependency diagrams reflect only current design or understanding. Exercises verify assumptions in practice.

A testing program may include:

- tabletop exercises for vendor or shared platform incidents;
- failover and redundancy switching tests;
- drills isolating compromised network zones or accounts;
- service recovery tests in dependency order;
- simulating loss of monitoring or identity tools;
- out-of-band communication checks;
- testing emergency access rights and revocation workflows;
- joint exercises with vendors and subcontractors.

After each test, record detection time, isolation time, count of impacted components, recovery target attainment, bottlenecks, and improvement actions. If outcomes differ from diagrams, update dependency maps and risk assessments.

## 18. Governing Dependency Maps and Propagation Information

Dependency information changes when enterprises add applications, migrate infrastructure regions, swap vendors, alter privileges, or restructure processes. Propagation maps require an owner and update mechanisms.

Records should store:

- service/asset ID and name;
- owner and criticality level;
- providing and dependent components;
- dependency type and transmission direction;
- related vendors and subcontractors;
- privileges, data flows, and connectivity;
- single points of failure and shared components;
- fallback plans and exercise evidence;
- propagation scenarios and impacts;
- controls at source, path, and receiving component;
- metrics, thresholds, owners, and review dates.

Update upon changes in architecture, procurement, contracts, access privileges, new services, incidents, testing, or audit findings. Unowned maps or maps misaligned with actual configuration create false assurance.

## 19. Common Pitfalls

- **Assessing assets only in isolation:** missing dependency relationships. Map services and supply chains.
- **Treating all connections equally:** failing to distinguish data flows, admin privileges, and real-time dependencies. Describe link types and criticality.
- **Confusing correlation with propagation:** inferring causation solely because two incidents occur together. Identify mechanisms or common causes.
- **Ignoring subcontractors:** assessing only direct vendors. Understand dependency chains and notification duties.
- **Overlooking response tools:** admin, identity, or communication tools may be affected during an incident. Maintain independent options.
- **Assuming redundancy is independent:** two environments sharing region, accounts, or platforms fail together. Check for common causes.
- **Modeling only worst-case scenarios:** ignoring common scenarios and real control points. Build multiple plausible scenarios.
- **Mechanically summing risk scores:** distorting aggregated levels and double-counting consequences. Aggregate by scenario, dependency, and objective.
- **Omitting time lags:** tracking only immediate incidents while ignoring delayed consequences. Examine timelines.
- **Skipping exercises:** assuming fallback works without testing. Verify with evidence.
- **Failing to update maps:** architecture changes while analysis uses stale data. Establish owners and review triggers.

## 20. Quality Check Questions for Risk Propagation Analysis

Before using outputs for decisions, the assessment team can verify:

1. Are the initiating event and analysis scope clear?
2. Have relevant nodes, assets, services, processes, and vendors been identified?
3. Does each link specify a concrete dependency or transmission mechanism?
4. Have common causes, single points of failure, and shared components been examined?
5. Have secondary branches, feedback loops, and delayed impacts been considered?
6. Has propagation been distinguished from correlation?
7. Have amplification points and propagation blockers been identified?
8. Are redundancy plans independent and tested?
9. Have impacts on customers, services, data, obligations, and reputation been assessed?
10. During aggregation, have mechanical score addition and loss double-counting been avoided?
11. Are metrics, thresholds, owners, and escalation procedures defined?
12. Does the dependency map have an owner, evidence, and update schedule?

If the transmission mechanism across a critical link is unclear, gather more data or test before concluding propagation severity.

## Conclusion

Risk propagation helps an enterprise understand how an event or weakness can transmit across dependencies, trigger secondary risks, and amplify impacts across multiple services or objectives. Analysis must describe initiating events, nodes, links, transmission mechanisms, amplification points, blocking points, and consequences over time. By combining dependency maps, scenarios, layered controls, monitoring metrics, and exercises, organizations reduce cascading failure risks, identify concentration risks, and aggregate enterprise-level risks more accurately.
