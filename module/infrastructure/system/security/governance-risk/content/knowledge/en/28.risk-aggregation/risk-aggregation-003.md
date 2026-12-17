# Concentration Risk

Concentration risk is the risk that an organization suffers major losses or widespread disruption because multiple assets, processes, services, or operations depend on the same source, vendor, technology, location, personnel group, or control. When a shared dependency fails, multiple parts of the organization can be affected simultaneously.

Within the **SECURITY_GOVERNANCE_RISK** module, concentration risk must be examined when aggregating risk records and assessing dependencies across assets, vendors, technology platforms, data, and controls. An individual risk may be rated low or medium, yet total exposure can become severe when multiple critical services rely on a single component. The goal is to identify concentration points, understand simultaneous impact scenarios, establish thresholds, and reduce reliance to a level aligned with risk appetite.

## 1. Understanding Concentration Risk Properly

Concentration risk arises when an organization accumulates substantial exposure at a single point or a group of factors capable of failing together. A concentration point may be a vendor, geographic region, cloud platform, identity service, network circuit, technology, data store, key personnel, or a shared control.

For example, an enterprise operates many business applications, yet all share a single identity service. If that service goes down or is compromised, multiple applications may simultaneously lose login capability or suffer unauthorized access. Each application may maintain its own risk assessment, but shared dependency creates enterprise-level concentration risk.

Concentration risk is not solely about counts. An organization may retain many vendors yet remain concentrated if most critical services reside with a single vendor. Conversely, a small vendor may not pose significant concentration risk if the service is non-critical, viable alternatives exist, and there are no cascading dependencies.

The core question is: **If a shared source or component fails, how many organizational assets, processes, and objectives could be affected at once?**

## 2. Distinguishing Concentration Risk from Risk Aggregation

Risk aggregation is the activity of combining information from multiple records to understand risk levels at the portfolio, business unit, or enterprise level. Concentration risk is a form of exposure in which risks or assets share dependency, potentially causing losses to cluster or occur simultaneously.

| Concept | Focus | Example |
|---|---|---|
| Risk aggregation | Combining multiple risk records for a higher-level view | Aggregating risks by unit, asset, or impact category |
| Concentration risk | Multiple exposures concentrated in one source or shared dependency | Multiple critical systems depending on one cloud provider |
| Correlated risk | Risks that tend to rise or occur together | An outage at an identity platform increases disruption risk across multiple apps |
| Single point of failure | A component whose failure can disable critical functionality | A single network circuit connecting a data center |
| Systemic risk | An incident capable of spreading broadly and affecting many organizations or systems in an ecosystem | Widespread outage at a shared infrastructure provider |

Risk aggregation reveals portfolio scale and structure. Concentration analysis uncovers parts of the portfolio vulnerable to the same shock. Both activities must be performed together, not used interchangeably.

## 3. Why Is Concentration Risk Important in Information Security?

Modern systems routinely use shared platforms to reduce cost and simplify operations. One vendor may support hosting, identity, monitoring, backups, and data processing for many services. Sharing brings efficiency, yet can amplify impact when the shared component experiences an incident.

Concentration risk can cause:

- Multiple services to halt simultaneously.
- A single account or admin point to expand access across many systems.
- A single misconfiguration to spread across multiple environments.
- A vendor to be unable to meet recovery demands for multiple customers or services concurrently.
- An incident in one geographic region to affect both primary and backup infrastructure simultaneously.
- One specialist team or approver to become a bottleneck during response and recovery.
- Multiple controls to lose effectiveness together because they rely on a shared platform or data source.

Risk can arise in both architectural design and operating models. Thus, merely inventorying vendor or system counts is insufficient; dependencies, control rights, replaceability, and impact severity must be understood.

## 4. Common Concentration Dimensions

Concentration risk can appear along multiple dimensions. A single record often involves several dimensions at once.

| Concentration Dimension | Indicators | Example |
|---|---|---|
| Vendor | Multiple services or datasets rely on one party | Most business applications run on the same SaaS provider |
| Platform / technology | Multiple systems share one technology or version | Multiple servers use the same vulnerable software component |
| Infrastructure / geography | Backups sit in the same region or site with shared risks | Primary and backup centers face the same natural disaster zone |
| Identity and admin privileges | Multiple systems rely on one identity service or admin account | One privileged account holds access across multiple environments |
| Data and storage | Multiple datasets or services reside on one platform | Backups and production data are subject to deletion by the same account |
| Network and connectivity | Multiple services share one circuit or point of interconnection | A single WAN link serves multiple branch offices |
| People and knowledge | One person or small team holds irreplaceable knowledge | Only one administrator knows how to recover a critical system |
| Controls | Multiple risks depend on the same control | Many systems rely on one monitoring tool or one approval workflow |
| Business processes | Multiple operations rely on the same process or processing hub | Multiple sales channels depend on one payment system |

Organizations should identify key dimensions based on their architecture and objectives. There is no need to create a new taxonomy category for every detail; attributes and relationships can be stored for filtering, analysis, and reporting.

## 5. Identifying Shared Points of Dependency

A shared point of dependency is a component or resource that multiple assets, services, or processes need to operate. Dependency points can be technical, organizational, contractual, or geographic.

Useful information sources include:

- Application and infrastructure architecture diagrams.
- Asset, service, and vendor catalogs.
- Data flow and integration diagrams.
- Inventories of identity, DNS, network, storage, and monitoring services.
- Privileged account lists and trust relationships.
- BIA records and critical business processes.
- Contracts, SLAs, data processing agreements, and subcontractor lists.
- Recovery exercise results, redundancy tests, and incident reports.
- Key personnel records, on-call schedules, and succession plans.

When mapping, identify both direct and indirect dependencies. An application may not connect directly to a DNS provider yet still need DNS for user access. A backup system may use separate admin accounts yet still rely on the same identity service for authentication.

Do not rely solely on outdated architecture diagrams. Verify with operations teams, system owners, and vendors to understand actual configurations, exceptions, and undocumented changes.

## 6. Building a Dependency Map

A dependency map shows relationships among business services, systems, assets, vendors, and shared components. It helps answer which components are concentration points and how far consequences can reach.

A simple modeling approach:

~~~mermaid
flowchart TD
    A[Sales process] --> B[E-commerce application]
    C[Customer care process] --> D[CRM]
    E[Payment process] --> F[Payment gateway]
    B --> G[Shared identity service]
    D --> G
    F --> H[Integration platform]
    B --> H
    D --> H
    G --> I[Identity SaaS Provider]
    H --> J[Cloud Provider]
    B --> J
    D --> J
    F --> K[Payment Provider]
~~~

The diagram shows how an identity provider or cloud platform can affect multiple services. During assessment, supplement it with criticality, redundancy plans, recovery time, and migration feasibility.

A good map should record:

- Component or vendor.
- Dependent services and processes.
- Criticality level of each service.
- Direct and indirect relationships.
- Geographic regions and deployment environments.
- Administrative privileges and authentication mechanisms.
- Redundancy plans and degree of independence.
- Owner, updater, and verification date.

## 7. Assessing Vendor Concentration

Vendor concentration risk arises when multiple critical services, datasets, or functions depend on one vendor or a group of vendors sharing the same weakness.

Consider:

- Percentage of critical services supported by each vendor.
- Percentage of sensitive data processed or stored by each party.
- Number of business processes affected if a vendor halts operations.
- Difficulty of migrating to another vendor.
- Time and cost required to exit the service.
- Reliance on subcontractors or underlying infrastructure platforms.
- Vendor capacity to support multiple customers during a widespread outage.
- Ability to retrieve and recover data when contracts terminate.

A vendor with large market share is not automatically an unacceptable risk. Assess resilience, financial capacity, service assurances, redundancy architecture, subcontractor transparency, and exit plans.

Vendor diversification also carries costs. Using multiple platforms can increase complexity, expand attack surface, complicate integration, and raise skill demands. The goal is to reduce dangerous dependency, not to increase vendor count at any cost.

## 8. Assessing Technology and Platform Concentration

Multiple systems may share reliance on a single technology, library, operating system, container platform, identity service, or security tool. A vulnerability or bug in a shared component can affect many assets simultaneously.

Questions to ask:

- How many systems share the component or version?
- Is the component updated and supported?
- Is there cross-cutting inventorying and vulnerability tracking?
- Can a single misconfiguration propagate across multiple environments?
- Can systems be isolated or upgraded in phases?
- Are compatibility or replacement options available when a component reaches end-of-life?
- Do backup systems share the same technology and the same weaknesses?

For example, multiple applications use the same authentication library. If the library has a critical vulnerability, the organization may have to remediate many applications concurrently. Having separate applications does not create true diversity if they share the same vulnerable component.

## 9. Identity and Admin Privilege Concentration

Centralized identity services enable consistent access management but can become risk concentration points. If an administrative account or identity platform is compromised, blast radius can extend far beyond one application.

Assess:

- Number of systems federated with a single identity provider.
- Privilege scope of administrative and emergency accounts.
- Protection of keys, tokens, certificates, and credentials.
- Segregation between production, test, and administration environments.
- Ability to log in when the primary identity service is unavailable.
- Procedures to revoke access and handle compromised accounts.
- Ability to monitor privileged activity independently of the identity platform.

Measures to reduce concentration may include independently protected emergency accounts, administrative privilege segregation, strengthened authentication, limiting trust scope, and exercising identity outage scenarios. Emergency accounts must be strictly controlled, logged, and reviewed after use.

## 10. Geographic and Infrastructure Concentration

Multiple systems may be deployed across different regions or data centers yet still carry shared geographic risk. For example, two sites may rely on the same power grid, same telecom carrier, same natural disaster zone, or same legal jurisdiction.

When assessing, consider:

- Distance and environmental risk zones between primary and backup sites.
- Power, network, telecom providers, and routing paths.
- Climate, natural disaster, geopolitical, or infrastructure disruption risks.
- Data residency and processing regulations.
- Ability of personnel to physically reach the backup site.
- Capacity and resilience when multiple customers fail over to the region together.
- Independence of backups, keys, and management systems.

A backup data center in the same area may help against localized hardware faults, but is insufficient protection against widespread incidents. Define which scenarios the redundancy plan is designed to handle, and which scenarios remain out of scope.

## 11. Data and Backup Concentration

Data may concentrate in one repository, storage region, or management platform. This supports consistent management yet can escalate consequences if an account, key, or vendor is compromised.

Data concentration risk can arise when:

- Multiple systems send sensitive data to the same repository.
- Production data and backups are controlled by the same admin privilege.
- Replicas reside in the same region or under the same account.
- Encryption keys are centrally managed without independent recovery mechanisms.
- One vendor can access or delete multiple datasets.
- Bulk data exports are unrestricted or unmonitored.

Assess concentration by sensitivity, recoverability, access rights, storage location, and dependencies. Do not treat replica count as sufficient evidence of resilience; test actual independence and restorability.

## 12. People and Knowledge Concentration

An organization may rely too heavily on one individual or small group to operate systems, approve changes, manage keys, or recover from incidents. If that person is absent, leaves, or cannot participate, operations may stall.

Signs of people concentration:

- Only one person holds critical access or knowledge.
- No qualified backup personnel exist.
- Operational documentation is missing or outdated.
- Administrative and approval rights sit with one individual.
- Critical tasks lack segregation of duties or independent review.
- A vendor provides only one technical support contact.

Mitigations can include cross-training, task rotation, documentation, handover processes, privileged access management, designated backups, and exercises. Do not solve this by sharing accounts or passwords; grant individual accounts, log activity, and ensure accountability tracing.

## 13. Control Concentration and Common Failure Points

Multiple risks may be reduced by the same control. If that control fails, multiple risk records increase in severity together. This is concentration risk at the defense layer.

Examples:

- Multiple applications rely on the same EDR tool.
- Multiple systems share a SIEM platform or log collection service.
- Multiple processes require the same access approval group.
- Multiple backups depend on one admin account.
- Multiple services use the same DNS or key management service.

Examine whether controls are independent or rest on a shared component. An organization with multiple control layers that all depend on the same identity source or monitoring channel can still suffer a common failure.

When assessing control effectiveness, test operational capability when dependent components are unavailable. For example, response workflows may need to function offline when SIEM or email systems go down.

## 14. Analyzing Correlation and Concurrent Incidents

Correlation expresses the tendency of risks to change or occur together. In information security management, correlation can stem from a common cause, a vendor, a vulnerability, a geographic region, or an attack campaign.

For example, a vulnerability in a shared library can make multiple applications exploitable at once. A cloud provider outage can take down many services simultaneously. A compromised admin account can affect multiple environments.

Distinguish:

- **Common-cause correlation:** one event or weakness impacts multiple assets.
- **Dependency-driven correlation:** failure in one component causes dependent services to fail together.
- **Temporal correlation:** risks rise together due to an attack campaign, environmental change, or external event.
- **Shared-control correlation:** multiple risks rely on the same protective measure.

Do not conclude two risks are independent simply because they belong to different taxonomy categories. Likewise, do not assume every risk with the same vendor will occur simultaneously; build scenarios with supporting evidence.

## 15. Aggregating Risks Without Double-Counting

When aggregating a portfolio, determine whether records describe independent events or different facets of the same event. If a single incident can cause multiple consequences, adding the full loss value of each record may double-count.

For example, a cloud provider incident may disrupt CRM, payment gateway, and reporting systems. If each record includes the full shared response cost, total portfolio loss is overstated.

Conversely, keeping only one vendor-level record while ignoring process-specific impacts can underestimate effects on customers, obligations, and operations.

Appropriate approach:

1. Identify the root event and sub-scenarios.
2. Distinguish shared costs or consequences from distinct consequences.
3. Link records by causal, dependency, or common-event relationships.
4. Define aggregation scope and deduplication rules.
5. Report both component-level risks and enterprise-level impacts.
6. Document assumptions, limitations, and methodology verifiers.

For expected loss, expectations of distinct loss items may be summed if those items are defined without overlap. Dependency and correlation remain vital when assessing joint occurrence probability, overall loss distributions, and extreme scenarios. Do not use summed ALE as if it fully captures tail risk or maximum loss.

## 16. Measuring Concentration Levels

Both quantitative and qualitative indicators can be used. No single metric fits every type of concentration.

### Exposure Share

The share of a vendor or component can be calculated as:

\[
\text{Share}_i =
\frac{\text{Exposure at component } i}
{\text{Total exposure in scope}}
\times 100\%
\]

For example, if 70 of 100 critical services depend on one vendor, service-count share is 70%. This figure must be interpreted alongside criticality; 70% of low-importance services does not equate to 70% of critical processes.

### Largest Group Share

Track the share of exposure sitting with the largest vendor or largest component group. This metric is intuitive but does not reflect the distribution of the remaining portfolio.

### Herfindahl-Hirschman Index (HHI)

HHI is the sum of squared shares across groups within a scope:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Where \(s_i\) is the share of group \(i\), expressed as a decimal. When groups hold equal shares, HHI is lower; when one group dominates, HHI is higher.

For example, four vendors with shares of 40%, 30%, 20%, and 10%:

\[
HHI = 0.4^2 + 0.3^2 + 0.2^2 + 0.1^2 = 0.30
\]

HHI is merely a distribution indicator; it does not by itself state whether risk is acceptable. Organizations must define measurement scope, exposure units, and internal thresholds. Do not mechanically apply thresholds from other industries.

### Count of Critical Dependencies

Counting critical processes or services relying on one component defines blast radius. Weighting by criticality or BIA impact can avoid treating all services equally.

## 17. Selecting Appropriate Units of Measure

Concentration shares depend on the unit of measure. The same vendor might account for 80% of applications yet process only 20% of sensitive data, or vice versa.

Units of measure may include:

- Number of services or applications.
- Percentage of critical business processes.
- Volume or sensitivity of data.
- Share of dependent transactions or revenue.
- Number of assets and administrative accounts.
- Share of workloads or infrastructure capacity.
- Number of controls relying on the same platform.
- Time and cost needed to transition away from a vendor.

Measure across multiple units when risk is multifaceted. Document the denominator, scope, timestamp, and formula so reporting periods remain comparable.

Do not use raw asset counts as a proxy for risk level when asset importance varies widely. Criticality tiering or approved weighting may be used, provided methodology is clearly stated.

## 18. Setting Thresholds and Appetite for Concentration Risk

Concentration risk appetite reflects the level of dependency the organization is willing to maintain. Thresholds can be set by exposure share, count of critical services, transition time, dependency severity, or recovery capacity.

Examples of limits to consider:

- Maximum share of critical services dependent on one vendor.
- Number of essential processes allowed to rely on the same geographic region.
- Share of sensitive data stored in one environment.
- Number of privileged accounts holding access across multiple systems.
- Maximum transition time to exit a critical service.
- Number of critical controls sharing reliance on one platform.
- Presence of single points of failure in critical services.

Thresholds must reflect BIA, resilience capacity, technology strategy, contracts, and replaceability. Do not copy a generic ratio across all organizations.

When thresholds are breached, define recipients, review deadlines, interim controls, and decision-making authority. If dependencies touch mandatory obligations or human safety, apply corresponding escalation rules.

## 19. Developing Concentration Risk Scenarios

Scenarios must describe the concentration point, triggering event, impacted components, and enterprise-level consequences.

Suggested structure:

**Shared dependency point → event or cause → concurrently affected services/assets → cascading consequences → impacted organizational objectives.**

Example:

> Multiple critical applications share one identity provider. If the provider experiences a widespread outage or admin account compromise, users may lose access to multiple services or attackers may expand access, causing operational disruption and data exposure across multiple processes.

A scenario should record:

- The concentration point and why it matters.
- Dependent assets, processes, and services.
- Potential triggering events.
- Blast radius and propagation level.
- Replaceability or isolation capability.
- Recovery time and potential losses.
- Existing controls and limitations.
- Risk owner and collaborating parties.

Avoid vague statements like "too much reliance on cloud." Specify which dependency, which services, which consequences, and which scenario turns that dependency into a realized risk.

## 20. Stress Testing and Scenario Analysis

Stress testing evaluates organizational endurance against severe adverse conditions. For concentration risk, the objective is understanding what happens if the largest dependency point or multiple linked components fail together.

Scenarios may include:

- Primary cloud provider experiences a widespread outage.
- Shared identity or DNS service becomes unavailable.
- Vendor suffers ransomware or a severe security incident.
- A geographic region loses power, network, or faces a natural disaster.
- A vulnerability in shared technology forces isolation of multiple systems.
- Key personnel and backups are simultaneously unavailable.
- Vendor is acquired, alters terms, or sunsets a critical service.
- Organization must migrate services faster than normal exit timelines.

Each scenario should specify severity, duration, scope, assumptions, and success criteria. Results should pinpoint unmet requirements, missing resources, unmitigated dependencies, and priority actions.

Stress tests do not need to assume everything breaks randomly at once. Scenarios must be severe yet logically grounded in actual dependencies and conditions.

## 21. Strategies to Reduce Concentration Risk

Multiple approaches exist to mitigate concentration risk. Choices must balance resilience, complexity, cost, and newly introduced risks.

| Option | Purpose | Conditions to Consider |
|---|---|---|
| Vendor diversification | Reduce reliance on a single party | Compatibility, skills, cost, and accountability |
| Multi-region or multi-site | Reduce reliance on one location | Independence of power, network, identity, and operations |
| Independent redundancy | Ensure fallback when primary fails | Failover testing and load capacity |
| Privilege segregation | Limit blast radius when an account is compromised | Key management, emergency accounts, and monitoring |
| Data and backup isolation | Reduce risk of incidents affecting both simultaneously | Independent accounts, storage zones, and deletion rights |
| Portability standardization | Shorten time to exit a vendor | Data formats, APIs, documentation, and skills |
| Cross-training and documentation | Reduce reliance on key personnel | Practice, handover, and competency checks |
| Enhanced monitoring and alerting | Detect incidents early at concentration points | Independent log sources and on-call staff |
| Limiting dependency scope | Reduce number of impacted services | Segmentation, architecture, and connectivity rules |

Diversification must be substantive. If two vendors share the same underlying infrastructure or identity service, shared risk remains. Verify dependency chains and subcontractors rather than relying only on vendor brand names.

## 22. Evaluating Trade-offs in Diversification

Using multiple vendors or technologies can lower concentration yet introduce operational costs and new risks.

Common trade-offs include:

- Multiple platforms increase integration and monitoring complexity.
- Staff require competency across multiple technologies.
- Security configurations may become inconsistent.
- Incident response and recovery workflows grow more complex.
- Licensing, support, and operating costs increase.
- Data may fragment, making governance and residency compliance harder.
- End-to-end observability and control may degrade.

Therefore, the goal is not necessarily splitting every workload evenly. An organization may retain a primary vendor while improving exit readiness, protecting independent backups, restricting admin rights, and testing recovery plans.

A sound decision explains which concentration levels are retained, why they are appropriate, required controls, and review timing.

## 23. Managing Concentration Risk in the Supply Chain

Risk can reside deep inside the supply chain. Direct vendors may engage subcontractors for hosting, identity, support, or monitoring. Distinct direct vendors may also rely on the same underlying infrastructure.

Organizations should request and evaluate:

- List of critical subcontractors and the functions they perform.
- Material changes in the supply chain.
- Data processing and storage locations.
- Reliance on cloud, network, identity, and platform services.
- Audit rights, incident reporting, and assurance evidence.
- Ability to transition or replace subcontractors.
- Vendor business continuity and recovery plans.
- Notification mechanisms for changes or service-impacting incidents.

Organizations cannot always see the entire supply chain. Where information is lacking, state uncertainty clearly, require appropriate transparency, and assess residual risk. Do not assume direct vendors are independent without understanding key underlying dependencies.

## 24. Linking Concentration Risk to the Risk Register

Concentration risk can be managed as an enterprise-level record while linked to component risk records. Design depends on reporting purposes and treatment accountability.

Information fields may include:

| Field | Purpose |
|---|---|
| Concentration ID / Risk ID | Identifies the concentration record |
| Concentration type | Vendor, technology, geography, identity, people, or control |
| Common dependency | Shared component or dependency source |
| Related risk IDs | Linked component risks |
| Critical services / assets | Impacted services and assets |
| Exposure measure | Measurement unit and exposure share |
| Common-cause scenario | Shared incident scenario |
| Correlation / dependency notes | Dependency relationships and assumptions |
| Existing mitigations | Controls and redundancy plans |
| Concentration threshold | Applicable threshold or appetite |
| Risk owner | Accountable individual |
| Treatment actions | Actions to reduce concentration |
| Residual concentration | Remaining concentration level |
| Review trigger / date | Review events and dates |

Do not create a new record for every chart or reporting cycle. Maintaining stable IDs and updating data over time tracks trends and decision history.

## 25. Practical Example: Cloud Provider Concentration

An enterprise uses the same cloud provider for its website, CRM, data analytics system, and internal service portal. Several backups are also stored on that platform.

**Exposure identification:** the asset management team inventories services, data, deployment regions, admin accounts, and dependencies. Results show multiple critical processes depend on this provider.

**Scenario building:** a widespread vendor outage renders multiple services unavailable; an administrative incident could affect both production data and backups.

**Impact assessment:** business owners identify disrupted processes, MTPD/RTO, affected transaction volume, contractual obligations, and fallback feasibility.

**Dependency assessment:** technical teams examine backup regions, networking, identity services, admin privileges, subcontractors, and data export capability. Having two deployment regions is insufficient if both depend on the same identity service or admin account.

**Treatment:** the organization adds independent backups, segregates admin rights, tests off-platform recovery, standardizes data formats, and plans migration options for certain critical functions.

**Monitoring:** metrics include share of critical processes reliant on the vendor, exit time, restore test results, and count of unmitigated shared dependencies.

A decision to retain the primary vendor must document rationale, benefits, residual risk, thresholds, and approval authority.

## 26. Practical Example: Identity Service Concentration

An organization has dozens of applications sharing one cloud identity service. The service supports employee login, system administration, and access for several vendors.

The concentration scenario involves two vectors:

- If the identity service becomes unavailable, multiple applications cannot authenticate users.
- If an identity admin account is compromised, an attacker can affect many federated systems.

Mitigations include segregating admin accounts, limiting federation permissions, protecting emergency accounts, independent login monitoring, controlled emergency access procedures, and exercising identity service loss scenarios.

Verify which applications truly depend on it, which privileges could expand, which processes can continue operating while the primary service is down, and how privileges are revoked post-incident. Emergency accounts must never become an unmonitored backdoor; every use must be approved, logged, and reviewed.

## 27. Metrics for Monitoring Concentration Risk

Metrics should reflect exposure levels, dependency, replaceability, and redundancy effectiveness.

| Metric | Interpretation | Notes |
|---|---|---|
| Share of critical services by vendor | Portion of critical services reliant on each party | Weight by criticality |
| Share of sensitive data by platform / region | Data concentration by processing location | Distinguish stored data from processed data |
| Top-one exposure | Largest single-component share of exposure | Easy to understand but omits full distribution |
| HHI | Concentration index based on squared shares | Must define unit of measure and scope |
| Number of single points of failure | Components lacking adequate alternatives | Verify via architecture and testing |
| Percentage of dependencies with independent redundancy | Critical dependencies protected by independent options | "Documented" is not enough; testing is required |
| Exit / transition time | Time required to leave a vendor or technology | Includes data, integrations, and operations |
| Share of shared controls | Critical controls reliant on the same platform | Assess impact when platform fails |
| Number of common-cause risks | Records that can rise simultaneously | Review actual causal relationships |

Every metric requires a definition, formula, data source, owner, frequency, threshold, and breach action. Do not use a single metric alone to conclude concentration is acceptable.

## 28. Governance, Reporting, and Escalation

Concentration risk often spans beyond a single system or unit, requiring enterprise-level governance mechanisms.

Roles may include:

- **Risk owner:** accountable for the concentration record and treatment plan.
- **Asset / System owner:** provides dependency maps and asset details.
- **Vendor owner / procurement:** manages contracts, vendors, and supply chains.
- **CISO / Information security:** assesses security impacts, controls, and shared scenarios.
- **Business continuity / IT operations:** determines continuity, redundancy, and recovery capacity.
- **Risk management:** aggregates, tracks thresholds, and reports.
- **Leadership / governance level:** approves appetite, exceptions, and resources for critical actions.
- **Internal audit:** independently evaluates governance and evidence.

Reports should highlight the largest concentration points, affected services, shared scenarios, threshold breaches, redundancy plans, exit timelines, and decisions required from leadership.

When thresholds are exceeded, a vendor incident occurs, or redundancy fails testing, trigger escalation per policy. Do not wait for scheduled reporting cycles if signs indicate a material shift in exposure.

## 29. Common Pitfalls

- Counting vendor totals without measuring dependency severity.
- Treating two commercially distinct vendors as independent despite shared underlying infrastructure.
- Assessing redundancy by region count without checking shared dependencies.
- Omitting subcontractors from supply chain maps.
- Using application counts as a proxy for criticality.
- Neglecting concentration of identity, admin rights, and encryption keys.
- Treating multiple control layers as independent despite resting on one platform.
- Summing losses across records without removing overlap.
- Assuming risks are independent when common causes exist.
- Using HHI or shares without defining denominators and scope.
- Over-diversifying, creating complexity and new operational risks.
- Failing to test service exit plans or independent recovery.
- Lacking a Risk owner and escalation thresholds for enterprise-level dependencies.
- Not updating maps after architectural or vendor changes.

## 30. Concentration Risk Self-Review Checklist

| Question | Suggested Evidence or Action |
|---|---|
| Have shared points of dependency been identified? | Architecture maps, asset, service, and vendor catalogs |
| Is the scope of impacted services and processes clear? | BIA, critical service list, and dependency map |
| Is there vendor or subcontractor concentration? | Contract records and supply chain files |
| Is there platform, technology, or version concentration? | CMDB, SBOM, technology inventory, and vulnerabilities |
| Are there concentration points in identity and admin rights? | Trust diagrams, privileged lists, and emergency controls |
| Are data and backups independent? | Locations, accounts, keys, and restore results |
| Is redundancy geographically and infrastructure-independent? | Region diagrams, power, network, and failover tests |
| Is there people or knowledge concentration? | Skills matrix, on-call schedules, docs, and succession plans |
| Have correlation and common-cause events been analyzed? | Common-cause scenarios and stress tests |
| Are concentration units and thresholds clear? | Formulas, denominators, appetite, and limits |
| Is double-counting avoided during aggregation? | Loss consolidation rules and risk ID links |
| Are concentration-reduction plans substantive? | Independence tests, exit plans, and recovery evidence |
| Are owners and escalation mechanisms in place? | Risk owner, approvals, and breach reporting |

## 31. Learning Outcomes Self-Check

Upon completing this lesson, learners should be able to:

1. Explain concentration risk and distinguish it from risk aggregation, correlated risk, and single points of failure.
2. Identify concentration dimensions across vendor, technology, geography, identity, data, people, and controls.
3. Map dependencies among processes, services, assets, and vendors.
4. Build common-cause scenarios and analyze cascading impacts.
5. Distinguish concentration units of measure and apply shares or HHI with clear boundaries.
6. Analyze correlation and simultaneous incidents without unsupported independence assumptions.
7. Aggregate risk records while avoiding loss double-counting.
8. Establish appetite, thresholds, and escalation mechanisms for dependency levels.
9. Select concentration-reduction measures and evaluate trade-offs.
10. Use stress testing, metrics, and evidence to monitor residual concentration risk.

Concentration risk shows that a portfolio with many individually acceptable records can still be vulnerable when those records depend on one source or face the same event. When an organization maps dependencies, measures exposure in suitable units, checks replaceability, and tests shared scenarios, leadership gains the basis to decide which concentration levels are sustainable and which actions require priority.
