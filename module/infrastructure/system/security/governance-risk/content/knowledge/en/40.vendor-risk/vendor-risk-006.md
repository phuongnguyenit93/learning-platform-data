# Vendor concentration

## Learning Objectives

After this lesson, learners can:

- Explain vendor concentration risk and distinguish it from individual vendor risk.
- Identify concentration across spend, services, data, technology, geography, subcontractors, and shared dependencies.
- Map direct and indirect dependencies to uncover single points of failure.
- Assess the impact when a vendor or shared component experiences an incident.
- Select qualitative, semi-quantitative, and quantitative methods to measure concentration levels.
- Design concentration-reduction measures, alternatives, and verifiable exit plans.
- Track metrics, alert thresholds, and residual risk across the vendor relationship lifecycle.

## 1. What is Vendor Concentration?

**Vendor concentration** risk is the condition where an organization depends significantly on a single vendor, a group of affiliated vendors, or a shared component in the supply chain to sustain operations, process data, or deliver critical services. When that concentrated element suffers an outage, adverse change, attack, financial distress, or service discontinuation, multiple organizational activities can be affected simultaneously.

Concentration risk does not occur only when most procurement spend goes to one vendor. An organization may spend across multiple distinct vendors that all rely on the same cloud platform, network carrier, identity service, subcontractor, or geographic region. Conversely, a vendor with small contract spend can still create severe concentration if it is the sole source of an essential component without a feasible alternative.

For example, an enterprise uses three SaaS vendors for order management, customer care, and data analytics. On contract, the enterprise appears diversified. However, all three services run on the same cloud platform and share one identity provider. If the cloud platform or identity service suffers a widespread outage, all three services can go down. This is indirect concentration via shared infrastructure and dependencies.

Concentration risk must be viewed at the service, technology, data, vendor, and enterprise levels. Assessing each vendor individually remains necessary, but is insufficient to understand combined impact when multiple services rely on a single resource.

## 2. Why Does Concentration Risk Matter?

Outsourcing gives organizations access to technology, capabilities, and scale without building every component internally. However, every external relationship can create dependency. When dependency grows without corresponding substitutability, the organization can lose control during vendor incidents or changes.

Concentration risk can lead to:

- **Simultaneous disruption:** multiple systems or processes halt because they depend on the same component.
- **Loss of data access:** data, backups, or management tools reside within the same failure domain.
- **Switching difficulty:** data, configurations, integrations, or processes become tightly coupled to one platform, extending migration timelines.
- **Reduced bargaining power:** the organization struggles to negotiate pricing, terms, or service levels without viable alternatives.
- **Incident propagation:** defects, attacks, or errors at one vendor impact multiple business units and customers.
- **Amplified external change impact:** mergers, bankruptcies, strategic pivots, location moves, or term changes at a vendor can have wide-ranging effects.
- **Compliance and privacy risks:** multiple data flows traverse a single vendor or processing region.
- **Recovery bottlenecks:** multiple services compete for the same scarce resources during an incident.

Concentration risk can exist even when individual vendors have strong security assessments, valid certifications, and compliant SLAs. Individual assessments focus on one party's capability, whereas concentration asks how the organization will be affected if a shared dependency fails.

## 3. Distinguishing Vendor Concentration from Related Concepts

| Concept | Meaning | Governance question |
|---|---|---|
| Vendor risk | Risk arising from a specific vendor | What problems could this vendor cause? |
| Vendor concentration risk | Risk from heavy reliance on one vendor or shared dependency | If the concentrated element fails, how many operations are impacted? |
| Single point of failure | A component whose failure can disrupt a service or operational chain without a sufficiently effective fallback | Which component can bring the service down? |
| Supply chain risk | Risk arising from vendors, subcontractors, and supply chain tiers | Which tier's incident could propagate to the organization? |
| Geographic concentration | Dependency on one geographic area, infrastructure region, or operating location | How many services can one regional event impact? |
| Technology concentration | Dependency on the same platform, technology, protocol, or component supplier | Do multiple services share the same technical failure domain? |
| Correlated risk | Multiple risks likely to occur simultaneously or be triggered by a common cause | Which incidents could occur concurrently due to shared conditions? |
| Exit risk | Risk when switching away from or terminating a vendor relationship | Can the organization leave the vendor within acceptable time and cost? |

An organization can have high individual vendor risk yet low concentration if multiple independent alternatives exist. Conversely, a vendor rated low risk individually can still be a critical concentration point because numerous services depend on it.

A single point of failure is one specific manifestation of concentration. However, concentration risk also covers scenarios that do not completely halt a service but degrade multiple services simultaneously, raise costs, or constrain switching options.

## 4. Dimensions of Concentration to Identify

Do not measure concentration solely by contract count or spend. Examine multiple dimensions because a vendor with minor procurement spend may still control a vital component.

### 4.1. Vendor and Corporate Group Concentration

Multiple contracts may be signed with different subsidiaries or brands belonging to the same corporate group. If those services rely on a shared operating unit, support center, platform, or governance policy, actual dependency may exceed what the portfolio appears to show.

When analyzing, identify:

- Contracting legal entity and parent company.
- Affiliated entities delivering services or support.
- Shared infrastructure and operational teams.
- Decision-making authority, support capacity, and substitutability within the corporate group.
- Events capable of simultaneously affecting multiple entities within the group.

### 4.2. Service and Process Concentration

One vendor may support multiple critical processes such as identity, payments, communications, order management, or storage. Organizations must identify the number of dependent services, criticality levels, and ability to operate alternatives if the vendor stops functioning.

Service concentration can also arise when multiple different vendors provide a function, yet the organization can run a business flow through only a single platform.

### 4.3. Technology and Infrastructure Concentration

Services with different vendor names may still share reliance on:

- One cloud platform or infrastructure provider.
- One identity service, DNS, CDN, or network carrier.
- One database, operating system, or container platform.
- One certificate authority, key management service, or authentication system.
- One backup platform or administrative plane.
- One shared software library, component, or update service.

When assessing, examine both the underlying technology layer and the user-facing service layer. Services that are contractually independent may not be technically independent.

### 4.4. Geographic and Failure Domain Concentration

Systems placed in multiple data centers may still share exposure to one region, power grid, fiber route, disaster zone, or management plane. Placing two replicas in the same failure domain does not create real redundancy.

Questions to ask:

- Are backup zones independent in location, network, power, and operations?
- Do they share reliance on one connectivity provider or identity service?
- Could one geographic event impact both primary and backup environments?
- Are support teams and recovery capacity concentrated in one location?

### 4.5. Data and Access Concentration

One vendor may store or process most sensitive data, hold backups, manage keys, or possess broad access across multiple systems. Even if the service is replaceable, migrating data and access privileges can take substantial time.

Identify data types, volumes, sensitivity, processing locations, admin privileges, backups, and data exportability. In particular, check whether one party can simultaneously access primary data, backups, and logs.

### 4.6. Subcontractor and Supply Chain Concentration

Direct vendors may engage other parties for infrastructure, support, analytics, maintenance, or data processing. If multiple direct vendors use the same subprocessor, risk can concentrate at a deeper tier.

For example, three SaaS vendors may all rely on the same notification delivery platform. An incident at that platform can simultaneously impact transactions, security alerts, and customer notifications. Identify critical sub-parties and shared services capable of causing cross-unit impact.

### 4.7. Personnel and Expertise Concentration

Some services rely on a small specialist team, key personnel, or a support team in a single location. If multiple systems require this same specialist team during an incident, the organization may face resource contention and slow recovery.

Personnel concentration also occurs when an individual or small group holds operational knowledge, access keys, or recovery procedures without backups.

## 5. How Concentration Risk Forms

Concentration risk typically builds through cumulative decisions rather than a single contract.

- **Technology standardization:** choosing one shared platform to lower costs and simplify operations.
- **Centralized procurement:** multiple units adopting one vendor due to master agreements or volume discounts.
- **Deep integration:** data, workflows, and APIs becoming coupled to a specific service, complicating migration.
- **Lack of alternatives:** few market providers meet requirements, or the organization has not evaluated alternatives.
- **High switching costs:** data, configurations, skills, and processes become tied to the incumbent platform.
- **Mergers and consolidation:** previously independent systems are consolidated onto one platform.
- **Lack of supply chain transparency:** organization is unaware that multiple vendors rely on the same fourth party.
- **Missing exit plans:** contracts lack sufficient data export rights, transition assistance, and transition windows.
- **Short-term optimization:** concentration decisions made for immediate cost savings without accounting for outage and recovery costs.

Not all concentration is negative. Standardization can reduce complexity, improve control, and achieve economies of scale. The governance issue is understanding dependency levels, consequences if the shared point fails, and whether the organization can sustain or transition operations within acceptable limits.

## 6. Process for Identifying Concentration Levels

### Step 1: Define Analysis Scope

Select the portfolio of vendors, services, units, systems, or processes to review. Define data periods, dependency types, and analysis granularity. For enterprise-wide scope, include unit-procured relationships and shared services.

### Step 2: Normalize Vendor Data

Reconcile legal entity IDs, trade names, parent companies, subsidiaries, and contractual relationships. Avoid treating two distinct brands as independent sources if they belong to one operating group or share one platform.

### Step 3: Map Dependent Services and Assets

Link each vendor to services, systems, processes, data, locations, and user groups. Identify which services are critical and the impact if delivery halts.

### Step 4: Identify Direct and Indirect Dependencies

Gather data on infrastructure, subcontractors, shared platforms, authentication services, networking, storage, backups, and support. Record verification source and confidence level for each relationship.

### Step 5: Identify Concentration Points and Failure Domains

Locate components used by multiple services, points lacking alternatives, shared admin privileges, and areas exposed to simultaneous outages. Trace propagation paths from one component to multiple services.

### Step 6: Assess Impact Levels

Examine the number of potentially affected services, units, customers, data sets, and processes; outage duration; recoverability; costs; legal obligations; and reputational impact.

### Step 7: Examine Substitutability

Evaluate time, cost, technical capability, data portability, compatibility, and contract terms. A replacement vendor on paper is not necessarily viable within the timeframe the organization needs to recover.

### Step 8: Compare Concentration Against Risk Appetite

Compare dependency levels and aggregate impact against approved limits. Identify cases requiring escalation, dependency reduction, or added redundancy.

### Step 9: Develop Treatment Plans

Select suitable measures such as diversification, independent redundancy, improved portability, data scope limitation, expanded audit rights, or improved exit plans. Assign owners and deadlines.

### Step 10: Monitor and Update

Review upon new vendors, service changes, mergers, infrastructure shifts, incidents, data expansion, or strategic changes. Update dependency maps and re-evaluate residual risk.

## 7. Dependency Mapping and Single Point of Failure Analysis

A dependency map illustrates relationships among vendors, services, technologies, data, and processes. It reveals shared nodes that standalone contract registries or vendor lists fail to expose.

### 7.1. Example Dependency Map

~~~mermaid
flowchart TD
    A[Cloud infrastructure provider] --> B[Identity platform]
    A --> C[Data storage service]
    B --> D[Order application]
    B --> E[Customer care portal]
    C --> D
    C --> F[Analytics data warehouse]
    G[SaaS vendor] --> E
    H[Notification vendor] --> D
    H --> E
    D --> I[Order processing workflow]
    E --> J[Customer support workflow]
    F --> K[Operational reporting]
~~~

The diagram illustrates one infrastructure provider supporting multiple services and one identity platform used by multiple applications. Viewing each application in isolation risks overlooking shared impact.

### 7.2. Single Point of Failure Analysis Questions

- Which components lack an alternative?
- If that component fails, which services are directly affected?
- Which services are indirectly affected via workflows or data?
- Does the backup environment share reliance on that component?
- Can manual operations continue during an outage?
- Has actual recovery time been tested?
- Who holds authority to trigger the fallback and do they have sufficient capability?

### 7.3. Map Reliability

Dependency maps require an owner, last-updated date, and data sources. Inputs may come from architecture diagrams, contracts, vendor docs, asset inventories, interviews, and test results. Mark unverified dependencies with confidence levels rather than presenting them as confirmed fact.

Do not rely solely on vendor-supplied diagrams if they do not reflect the exact service configuration used by the organization. Cross-check against contracts, configurations, data flows, and actual architecture.

## 8. Measuring Concentration Levels

No single metric captures concentration risk completely. Organizations should combine quantitative data with qualitative assessments of criticality, substitutability, and technical dependency.

### 8.1. Spend Share

Spend share for one vendor within total in-scope spend can be calculated as:

\[
\text{Spend share} =
\frac{\text{Spend on vendor}}{\text{Total in-scope spend}}
\times 100\%
\]

This metric helps identify commercial dependency and bargaining leverage. However, it does not fully reflect criticality. A low-cost service with no alternative can still create very high concentration risk.

### 8.2. Share of Critical Services or Processes

Measure the count or percentage of critical services relying on one vendor, platform, or failure domain. When calculating, clearly define what qualifies as a critical service and how to handle services with multiple dependent components.

For example, if 6 of 10 critical services share one identity service, dependency is 60% by service count. This figure does not show differing impact severity across services, so weight it by impact level or maximum tolerable downtime.

### 8.3. Distribution Concentration Index

In portfolio analysis, the Herfindahl-Hirschman Index (HHI) can describe concentration by share:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Where \(s_i\) is the share of vendor \(i\), expressed consistently as either a decimal fraction or percentage. Using percentages yields a different scale than decimal fractions; explicitly document the calculation convention.

For instance, a spend portfolio split evenly across four vendors has a lower HHI than one where a single vendor captures nearly all spend. HHI aids comparison of commercial concentration, yet does not reflect technical independence, vendor quality, substitutability, or outage consequences.

### 8.4. Dependency and Substitutability Metrics

Additional metrics may include:

- Number of critical services dependent on one vendor or platform.
- Percentage of services with tested alternatives.
- Estimated transition time to another vendor.
- Percentage of data exportable in a usable format.
- Percentage of backup components independent of the primary failure domain.
- Number of critical subprocessors shared across multiple direct vendors.
- Number of processes capable of manual operation during external outages.
- Percentage of contracts with explicit transition support and data deletion rights.

### 8.5. Qualitative Assessment

Qualitative evaluation must consider service essentiality, independence of fallbacks, migration difficulty, bargaining power, and supply chain transparency. A low/medium/high scale may be used, provided criteria and examples are defined for consistent application across units.

### 8.6. Avoid Mechanical Addition of Metrics

Spend share, dependent service count, HHI, and transition time measure different dimensions. Do not add these figures directly into one composite score without an approved methodology, weights, and interpretation rules. Reports should present each dimension, state assumptions, and explain governance conclusions.

## 9. Assessing the Impact of a Concentration Incident

To gauge risk severity, build scenarios showing one dependency failing and its cascading impact across the organization.

### 9.1. Common Scenarios

- Cloud provider suffers a regional outage or widespread control plane failure.
- Identity provider experiences an outage preventing authentication across multiple applications.
- A subcontractor suffers a security incident affecting multiple direct vendors.
- Vendor is hit by ransomware disrupting both platform and backups.
- Vendor ceases operations, goes bankrupt, or exits the market.
- Vendor alters terms, pricing, or policies, rendering the service unviable.
- A certificate, key, or foundational service expires or is revoked simultaneously across multiple systems.
- Geographic event affects data centers, networks, and support teams in the same region.
- A flawed software update propagates across multiple shared customers and services.

### 9.2. Impact Chain Analysis

For each scenario, describe:

1. Triggering event and potential root causes.
2. Affected vendor or component.
3. Dependent services, assets, and data.
4. Direct and indirect consequences.
5. Scope of affected customers, units, and processes.
6. Detection capability and time before impact spreads.
7. Continuity, recovery, or substitution options.
8. Time, cost, and resources required for recovery.
9. Residual risk if plans fail to perform as expected.

### 9.3. Considering Concurrent Events

Some redundancy models assume primary and backup failures are independent. This assumption fails if both share admin accounts, networks, subcontractors, or storage planes. During evaluation, include common-cause failure scenarios and verify whether backups are genuinely independent.

### 9.4. Multi-Dimensional Impact Assessment

| Impact dimension | Question |
|---|---|
| Operational | Which services halt or degrade? |
| Financial | What is the extent of lost revenue, added costs, or indemnification? |
| Data | Is data lost, exposed, corrupted, or inaccessible? |
| Customer | How many customers are affected and which commitments go unmet? |
| Legal/compliance | Are notification, retention, or reporting obligations triggered? |
| Reputational | Does the incident damage trust or partner relationships? |
| Recovery | How long will it take, what resources are needed, and in what recovery order? |
| Strategic | Is the organization locked into technology or unable to switch? |

## 10. Practical Example: Multiple Services Dependent on One Platform

An enterprise uses four services: customer portal, order management system, employee support platform, and analytics data warehouse. These services are purchased from three different vendors. Upon dependency mapping, the organization discovers all four run on the same cloud platform; three share the same identity provider; and two store data backups within the same administrative plane.

### 10.1. Identified Risks

If the cloud platform suffers a widespread outage, the customer portal and order system may halt. If the identity service is disrupted or the shared admin account is compromised, multiple applications may be impacted concurrently. If the backup administrative plane is also compromised, recovery capability could degrade.

### 10.2. Assessing Concentration Level

The organization does not merely count three direct vendors. It must record the cloud platform, identity service, and backup administrative plane as shared dependencies. Concentration is assessed by service count, criticality, data, tolerable downtime, and substitutability.

### 10.3. Proposed Measures

- Identify which services must continue when the primary platform is unavailable.
- Design fallback authentication and test emergency access privileges.
- Store backups in an appropriately independent administrative plane and failure zone.
- Evaluate segregating administrative accounts and credentials.
- Assess feasibility of migrating services or data to an alternate platform.
- Negotiate data export rights, transition assistance, and transition windows.
- Exercise platform-loss scenarios and measure actual recovery times.
- Assign an enterprise concentration risk owner to track cross-unit dependencies.

### 10.4. Desired Outcome

Leadership understands which services can fail simultaneously, knows which concentration points require priority remediation, and holds evidence of recovery capability. If the organization decides to keep using the shared platform for operational benefits, the decision must include limits, compensating controls, an exit plan, and monitoring mechanisms.

## 11. Concentration Risk Treatments

No single solution suits every type of concentration. Select treatments based on criticality, substitutability, cost, technical requirements, and risk appetite.

### 11.1. Vendor Diversification

Engaging multiple independent vendors can reduce single-party dependency. However, verify true independence. Two differently named vendors using the same platform, subprocessor, or region may not reduce concentration risk.

Diversification can increase costs, integration complexity, skill demands, and the number of relationships to monitor. Apply it only when risk reduction outweighs new operational costs and risks.

### 11.2. Independent Redundancy

Establish backup regions, platforms, network paths, backups, or authentication mechanisms with independent failure domains. Test periodically to verify redundancy works when the primary component fails.

A copy is useful redundancy only when the organization can access, restore, and operate it under assumed incident conditions. Untested redundancy may fail when needed.

### 11.3. Improving Portability

Reduce vendor lock-in by:

- Maintaining exportable data formats and schema documentation.
- Using interoperable interfaces and standards where suitable.
- Retaining copies of configurations and operational documentation.
- Defining how to migrate identities, permissions, logs, and keys.
- Maintaining internal skills to operate or transition.
- Testing data and service migration to an alternative.

### 11.4. Reducing Dependency Scope

Partition data, services, or processes so one vendor does not hold overly broad access or influence. Examples include restricting support accounts, separating administrative planes, segmenting networks, and isolating backups from production systems.

### 11.5. Strengthening Contractual Controls and Oversight Rights

Contract clauses can require:

- Notification of material changes, incidents, and subprocessors.
- Periodic control reports and evidence.
- Support for audits or independent assessments.
- Maintenance of service levels, continuity plans, and recovery testing.
- Assistance with data export, transition, and handover.
- Early warning if facing service discontinuation risk or strategic shifts.

Contract clauses support governance but do not replace technical and operational plans. Audit rights will not restore a service without capability or alternatives.

### 11.6. Maintaining Internal Capability

Organizations can maintain the knowledge, documentation, personnel, and access privileges needed to take over portions of operations if a vendor cannot assist. Internal capability must be tested, not merely written in a plan.

### 11.7. Conditional Acceptance

In some cases, the market offers only one suitable vendor or diversification costs are disproportionate. Organizations may accept concentration risk within authority limits, provided rationale, impact, compensating controls, monitoring conditions, review deadlines, and response plans are documented. Risk acceptance does not eliminate actual dependency.

## 12. Evaluating Multi-Vendor and Multi-Cloud Options

Using multiple vendors or cloud platforms can reduce some concentration forms, yet does not automatically guarantee resilience.

### 12.1. Potential Benefits

- Reduces reliance on one vendor or platform.
- Increases leverage when negotiating pricing and terms.
- Can distribute geographic or technical failure domains.
- Provides a transition option when one service becomes unsuitable.

### 12.2. New Costs and Risks

- Increases architectural and integration complexity.
- Requires skills to operate multiple platforms.
- Harder to unify identity, policies, and monitoring.
- Increases the number of contracts, subcontractors, and obligations to track.
- Can introduce misconfigurations and control gaps across platforms.
- May raise data transfer, storage, and operational costs.

### 12.3. Testing Independence

Before concluding diversification has reduced concentration, check:

- Do the two vendors share infrastructure or subprocessors?
- Do they depend on the same identity, DNS, or network service?
- Are operations teams and admin privileges shared?
- Are data and backups independent in administrative plane?
- Can workloads practically shift within required timeframes?
- Are sufficient skills, docs, and tools available to run both platforms?

The objective is genuine substitutability. Increasing vendor count while shared dependencies persist may simply raise management overhead without meaningfully reducing risk.

## 13. Vendor Exit and Transition Plans

An exit plan describes how to terminate or transition a service away from a vendor under normal or incident conditions. It is essential for mitigating concentration risk and vendor lock-in.

### 13.1. Components of an Exit Plan

| Component | Details to define |
|---|---|
| Trigger conditions | Prolonged outage, severe breach, price hike, capability loss, expiration, or strategic decision |
| Scope | Services, data, systems, users, and dependencies to migrate |
| Replacement option | New vendor, internal capability, or interim operational workaround |
| Data | Formats, export methods, completeness, integrity, and timelines |
| Identity and access | Provisioning new environment access, revoking old access, and handling service accounts |
| Integrations | APIs, connections, certificates, keys, DNS, and data flows |
| Staffing and skills | Transition team, owners, specialists, and approvers |
| Timeline | Preparation, migration, testing, and decommissioning milestones |
| Contract | Notices, transition support, fees, data rights, and post-termination obligations |
| Testing | Acceptance criteria, rollback plan, and exercise results |
| Data deletion | Confirmation of deletion for backups and subprocessor copies |
| Residual risk | Uneliminated dependencies and authorized risk acceptance |

### 13.2. Distinguishing Exit Plans from Backup Plans

Backup plans focus on sustaining or restoring service after disruption. Exit plans focus on transitioning away from or terminating a vendor relationship. Both may share activities, yet they are distinct.

For example, restoring from a vendor's backup may bring a service back online, but does not address a vendor permanently losing delivery capability. Exit plans must address migrating data, configurations, integrations, and processes to another environment.

### 13.3. Testing the Exit Plan

Test plans commensurate with criticality. Exercises can include test data sets, sample exports, spinning up replacement services, verifying access controls, or simulating termination. Record duration, costs, errors, dependencies, and improvement actions.

An untested plan may contain false assumptions about data formats, transition duration, staffing capacity, or vendor support. Test results must be used to update the plan and reassess residual risk.

## 14. Monitoring and Alerting on Concentration Risk

Concentration shifts as organizations add services, consolidate systems, change vendors, or expand data. Establish metrics and triggers to spot trends.

### 14.1. Reference Metrics

| Metric | Meaning | How to use |
|---|---|---|
| Spend share by vendor | Commercial dependency | Track trends and bargaining power |
| Portfolio vendor HHI | Concentration under chosen allocation | Compare portfolio across periods using same method |
| Critical services sharing one platform | Technical concentration | Identify points needing redundancy or segregation |
| % of critical services with tested alternatives | Real switching capability | Assess exit plan readiness |
| Estimated vs. actual transition time | Lock-in severity and recoverability | Compare against business tolerable downtime |
| Subprocessors shared across multiple vendors | Indirect concentration | Track deep supply chain dependencies |
| % of backups in independent admin planes | Resilience during shared incidents | Verify both accessibility and recoverability |
| Unaddressed single points of failure | Scale of unbacked dependencies | Escalate by criticality |
| Services concurrently affected in exercises | Cascading impact | Refine recovery order and fallback plans |

### 14.2. Reassessment Trigger Events

- Vendor merges, is acquired, or changes control.
- Vendor alters infrastructure, locations, or subprocessors.
- A new service integrates onto an already highly concentrated platform.
- Spend share or dependent service count breaches thresholds.
- Vendor degrades service levels, raises prices, or announces market exit.
- Widespread outage occurs or supply chain impact indicators emerge.
- Exit plan fails exercise testing.
- New legal, contractual, or strategic requirements emerge.

### 14.3. Thresholds and Escalation

Thresholds must align with organizational appetite and tolerance. For example, an organization may mandate that every critical service have a tested alternative, or that any shared dependency impacting multiple services have an owner and treatment plan. When thresholds are breached, report to proper authority detailing impact scope, options, and decision deadlines.

Do not set thresholds solely by spend percentage. A single low-cost service can create high concentration risk. Combine financial, technical, data, and substitutability criteria.

## 15. Contract Management to Reduce Concentration Risk

Contracts help preserve visibility and switching capability, especially for critical services. During negotiation or renewal, review:

- Data access and export rights in a usable format.
- Transition duration and assistance upon termination.
- Notification of material changes to infrastructure, locations, and subprocessors.
- Rights to audit or receive suitable assurance reports.
- Obligations to maintain continuity plans and recovery testing.
- Notification timelines when services degrade or risk discontinuation.
- Access rights to logs and evidence needed for investigations.
- Data deletion obligations and confirmation post-termination.
- Transition-period support and caps on switching fees.
- Remedies if the vendor becomes insolvent or withdraws the service.

Clauses must suit the service and applicable law. A contractual export right is inadequate if formats are incomplete, export times are excessive, or data depends on proprietary unportable services.

## 16. Roles and Responsibilities

Managing concentration risk requires coordination across service owners, procurement, IT, information security, risk management, and leadership.

| Role | Responsibility |
|---|---|
| Executive leadership / risk committee | Review enterprise concentration, appetite, investment decisions, and accept risk per authority |
| Service owner | Identify criticality, dependencies, impact, and service continuity plans |
| Vendor relationship owner | Maintain records, track changes, contracts, and performance |
| Procurement | Track spend, portfolio, selection, and diversification strategy |
| IT / architecture | Map infrastructure, integrations, failure domains, and portability |
| Information security | Assess access, data, technical controls, and supply chain risks |
| Business continuity management | Determine tolerable downtime, RTO/RPO, and continuity options |
| Legal / contract management | Evaluate data rights, transition support, notice, and termination terms |
| Risk management | Standardize methodology, aggregate data, track thresholds, and report residual risk |
| Internal audit | Independently evaluate completeness of dependency maps, controls, and evidence |

One vendor can impact multiple business units. Therefore, assign an overall risk owner or coordinator when concentration spans beyond a single unit. Individual service owners remain accountable for data and dependencies within their managed scope.

## 17. Evidence to Retain

To prove concentration risk is identified and managed, retain:

- Vendor and service inventories with stable identifiers.
- Maps of legal entities, corporate groups, and subprocessors.
- Architecture diagrams, data flows, and dependency maps.
- Critical service lists and business impact analyses.
- Spend data, shares, and concentration metric methodologies.
- Common-cause incident scenarios and impact analysis results.
- Substitutability assessments, transition times, and cost estimates.
- Contracts, SLAs, DPAs, data export, and termination clauses.
- Continuity plans, exit plans, and exercise results.
- Risk acceptance decisions, conditions, deadlines, and approvers.
- Action plans, owners, progress, and closure evidence.
- History of changes, incidents, and periodic review outcomes.

Records must cite sources, update dates, verifiers, and information limitations. For vendor-disclosed dependencies not independently verified, clearly mark confidence levels.

## 18. Common Pitfalls

- **Measuring only by spend:** overlooking low-cost services with no alternative.
- **Counting direct vendors:** missing shared platforms and subprocessors.
- **Treating multiple brands as independent sources:** overlooking parent companies and shared infrastructure.
- **Assuming independent redundancy:** placing primary and backup in the same failure or administrative domain.
- **Assessing vendors in isolation:** failing to analyze simultaneous impact across multiple services.
- **Confusing diversification with resilience:** holding multiple contracts without being able to transition within required timeframes.
- **Ignoring data and access privileges:** overlooking where data, backups, and admin rights reside.
- **Failing to test exit plans:** relying on commitments or paperwork without proving migration capability.
- **Short-term cost optimization:** concentrating services for discounts without factoring outage and lock-in costs.
- **Lacking cross-unit ownership:** multiple units share a dependency while no one manages enterprise-wide risk.
- **Using an ungrounded composite score:** adding metrics with different units into an uninterpretable figure.
- **Not updating after changes:** missing vendor changes to infrastructure, subprocessors, or strategy.
- **Open-ended risk acceptance:** allowing concentrated dependencies to persist without conditions, thresholds, or review dates.

## 19. Self-Check Exercise

**Scenario:** A financial institution uses four direct vendors for digital banking, CRM, notifications, and data analytics. Upon architectural review, IT discovers three services run on the same cloud provider; all four share the same identity service; and two direct vendors use the same subprocessor for log storage. The institution holds backups, but has never tested restoration when the identity service is unavailable. Vendor contracts lack consistent transition assistance windows.

Complete the following:

1. Identify the concentration dimensions in the scenario and distinguish direct from indirect dependencies.
2. Draw or describe a dependency map and identify single points of failure.
3. Develop at least two common-cause incident scenarios and analyze affected services, data, and processes.
4. Propose metrics to track concentration levels and substitutability.
5. Propose short-term and long-term measures covering access control, redundancy, and diversification.
6. Specify clauses to add upon contract renewal.
7. Identify evidence needed to prove fallback options and exit plans are effective.

An appropriate response identifies infrastructure, identity, and subprocessor concentration; it does not conclude that four direct vendors equal four independent failure domains. Scenarios should include an identity service outage and a cloud platform incident. Measures must test emergency access, verify backup administrative planes, evaluate alternate identity options, and build a transition plan with timelines and owners. Contracts must clarify transition assistance, data export, change notification, and rights to receive evidence. Exercise results must be retained to evaluate actual resilience.

## Conclusion

Vendor concentration is the risk arising when an organization relies heavily on one vendor or a shared dependency in the supply chain. Concentration can occur across legal entities, services, technology, geography, data, personnel, or subprocessors, potentially impacting multiple operations at once. Effective management requires mapping dependencies, analyzing combined impact, measuring across multiple dimensions, comparing against appetite and tolerance, and building testable alternatives and exit plans. Diversification adds value only when options are genuinely independent and the organization can transition within required timeframes.
