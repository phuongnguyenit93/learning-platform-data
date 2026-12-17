# Risk by System

An organization may log hundreds of risk scenarios in its risk register: unauthorized access, misconfiguration, data loss, service disruption, uncontrolled changes, or vendor incidents. When leadership wants to know what risks a specific system faces, individual records must be connected into a unified picture. An application may carry risks related to identity, data, infrastructure, integration, and operations; each risk belongs to a different category yet jointly affects the system's ability to support business objectives.

**Risk by system** (system-based risk view) is the approach of grouping, linking, and analyzing risk scenarios by the affected system or platform to understand the system's overall risk profile, dependencies, and risk concentration. This view helps system owners and risk owners set priorities, identify shared control gaps, assess cascading impacts, and report risks by technology asset.

Within the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and response selection through to residual risk monitoring. System-based risk aggregation connects scenario-level identification and assessment outputs with architectural context, services, and dependencies. The result helps organizations see where risks concentrate, distinguish component-specific risks from propagated risks, and make treatment decisions based on actual system scope.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose of aggregating risks by system in information security risk governance.
- Define system boundaries and related components, data, interfaces, environments, and dependencies.
- Link each risk record to its primary system, affected systems, and supporting components.
- Build a system risk profile from individual scenarios without double-counting or losing context.
- Analyze concentration risk, dependencies, correlation, and cascading impacts across systems.
- Aggregate inherent and residual risks using consistent rating scales.
- Identify the roles of system owners, risk owners, asset owners, and control owners in maintaining profiles.
- Present system-level risk reports and metrics to support prioritization, investment, and monitoring.

## 1. What Is Risk by System?

A **system** in this context is a defined-boundary collection of applications, infrastructure, data, identities, interfaces, configurations, people, and operational procedures working together to deliver one or more functions. A system may be a business application, a shared platform, an industrial system, a cloud service, or a multi-component solution managed by different units and vendors.

**Risk by system** is the practice of reviewing all risk scenarios relevant to a system, including:

- Risks originating directly from components of the system.
- Risks at interfaces or integrations with other systems.
- Risks from identity, data, infrastructure, vendors, and supporting operational processes.
- Shared risks arising because multiple systems depend on a single component or control.
- Cascading risks where an incident in one system degrades other services or systems.

For example, an order management system may face risks of admin account takeover, database tampering, duplicate API transactions, identity service outage, and cloud provider failure. Viewing each risk record separately helps treat individual scenarios; aggregating by system helps the system owner understand total exposure and points capable of causing simultaneous impact.

### System Aggregation Is More Than Filtering a List

Filtering the risk register by application name is a starting point, but insufficient. A system profile must explain relationships among risks, assets, controls, dependencies, and service objectives. It must answer:

- What critical risk scenarios does the system currently face?
- Which risks originate within the system itself and which come from external dependencies?
- Do multiple risks rely on the same control or component?
- If a common cause occurs, which scenarios could materialize together?
- Which controls cover multiple risks and which controls are missing?
- Does residual risk align with the system's criticality and organizational risk appetite?

### The Unit of Aggregation Is the System, Not a Single Score

A system may carry very high risk on one dimension and low risk on another. For example, availability may be well protected through redundancy while privileged access remains inadequately controlled. An aggregated profile must preserve impact dimensions, severity levels, and individual scenarios; a composite score should only be used when the methodology is clearly defined and does not mask critical risks.

## 2. Distinguishing System, Asset, Service, and Process

To aggregate accurately, agree on the unit used as the grouping key. These related concepts are not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| System | Collection of components working together to deliver functionality | Order management system |
| Asset | Valuable component or resource requiring protection | Order database, server, API key |
| Service | Outcome or capability delivered to users or operations | Order intake and tracking service |
| Process | Sequence of activities and decisions to achieve an objective | Order intake, confirmation, and fulfillment process |
| Application | Software performing one or more functions | E-commerce web application |
| Platform | Environment or capability shared across multiple applications | Identity platform or cloud platform |

One service may depend on multiple systems; one system may support multiple services; one asset may belong to multiple systems. Therefore, do not assume every risk record can link to only a single system name.

### Choosing the Right System Granularity

Organizations can analyze at various levels:

- **Component:** server, database, API, appliance cluster, or identity service.
- **Application or system:** CRM, ERP, order management, payment system.
- **Platform:** IAM, cloud infrastructure, network, data platform, or monitoring.
- **Business service:** payments, customer care, order processing, or manufacturing operations.

Granularity must be specific enough to assign owners and controls, yet broad enough to reflect dependencies. A scope as broad as "all of IT" makes actionable reporting difficult. Narrowing to individual virtual machines without service links causes organizations to miss business impact.

### Defining Boundaries and Perimeters

Each system must document in-scope components, shared components, external interfaces, and vendor responsibilities. Boundaries do not rest solely on network diagrams; consider data flows, identity, administration, remote support, backups, and operations.

## 3. Foundational Data Needed for a System Risk Profile

A system risk profile must link the risk register with system catalogs, assets, architecture, services, and controls. The fields below are suggestions; organizations may reference data from CMDB, application catalogs, or GRC platforms.

| Information Group | Recommended Attributes | Purpose |
|---|---|---|
| Identification | System ID, name, description, version, lifecycle status | Unique identification and distinguishing environments |
| Objectives | Supported functions, services, and processes | Linking risks to business impact |
| Ownership | System owner, service owner, asset owner, operating unit | Defining accountability and reporting lines |
| Scope | Components, environments, locations, legal entities, users | Defining assessment boundaries |
| Data | Data types, classification, storage location, flows, retention | Assessing confidentiality, integrity, privacy, and obligations |
| Architecture | Applications, infrastructure, network, APIs, identity, configs | Identifying attack surface and dependency points |
| Dependencies | Shared systems, vendors, connections, external services | Analyzing cascading impacts and concentration |
| Criticality | Importance tier, RTO, RPO, maximum tolerable downtime | Supporting prioritization and impact assessment |
| Controls | Key controls, control owner, frequency, evidence | Reviewing coverage and effectiveness |
| Risks | Risk ID, scenario, inherent level, residual level, status | Building the system risk profile |
| Lifecycle | Deployment date, major changes, upgrade or retirement plans | Triggering change-based reviews |

### Using Stable Identifiers

System names can change upon product rebranding, restructuring, or vendor switches. A stable System ID preserves links across the risk register, CMDB, tickets, audits, and reports over time. Avoid linking solely by display names if names can duplicate or change.

### Distinguishing Environments

Production, test, development, and disaster recovery environments may have different configurations, data, and exposures. Specify which environment a risk record applies to. Never assume controls in production automatically exist in test environments.

## 4. Linking Risk Records to Systems

Each risk record needs clear relationships to one or more systems. Linking should indicate which system originates the scenario, which systems are impacted, and which components serve as dependencies.

### Relationship Types

| Relationship | Meaning | Example |
|---|---|---|
| Primary system | Main system where the scenario is managed or originates | CRM has misconfigured permissions |
| Affected system | System bearing impact from the scenario | ERP fails to receive accurate customer data |
| Supporting system | System providing support or capabilities | IAM issues identities for CRM |
| Shared dependency | Component shared across multiple systems | DNS service or identity platform |
| External dependency | Service outside direct control perimeter | Payment gateway or cloud provider |
| Interface / integration | Channel exchanging data or commands between systems | Order synchronization API |

### Many-to-Many Model

One system can have many risk records; one risk record can affect multiple systems. The data model should support many-to-many relationships capturing relationship type, role, scope, and impact severity.

Example:

```text
Risk R-021: Privileged account compromise
  ├── Primary system: IAM
  ├── Affected system: CRM
  ├── Affected system: ERP
  └── Affected system: Cloud Console

Risk R-034: Order sync API submits duplicate transactions
  ├── Primary system: Order Management
  ├── Affected system: Warehouse Management
  └── Affected system: Payment Integration
```

### Avoid Assigning Risks to Every System Identically

If an IAM incident affects five applications, do not create five completely independent risk records when they share one cause and treatment approach. Maintain one root scenario under IAM and link the affected applications. If each application differs significantly in conditions, consequences, or controls, create separate scenarios linked via a common-cause code.

### Recording Role and Relevance

Relationships must clarify whether a system is the source, an impacted party, or a supporting dependency. Using a single "System" field without role distinction leads to double-counting or misassigned ownership. A relationship field or dedicated mapping table can be used.

## 5. Classifying Risk Scenarios Within a System

To avoid focusing solely on technical vulnerabilities, examine distinct risk categories aligned with system function and context.

| Risk Category | Analytical Question | Example |
|---|---|---|
| Identity and access | Who can access, are rights need-based, and are they revoked? | Shared privileged accounts or active access post-offboarding |
| Configuration and vulnerabilities | Are components properly configured, patched, and supported? | Over-exposed admin service or end-of-life software |
| Data | Can data be leaked, altered, deleted, or stored improperly? | Unprotected customer data exports |
| Application and logic | Can functions be abused or misprocessed? | API lacking idempotency or object-level authorization |
| Integration | Are inter-system data and commands authenticated, validated, and reconciled? | Messages altered or processed twice |
| Availability and recovery | Can the system fail or fail to recover within targets? | Unrestorable backups or lack of redundancy |
| Change and release | Are configs, code, and changes approved and tested? | Direct edits in production |
| Operations and people | Do processes, skills, or staffing create errors or abuse? | Incomplete shift handovers or single-expert dependency |
| Vendors | Do external services meet security and continuity needs? | Data processor failing to report incidents on time |
| Compliance and privacy | Does the system meet obligations and processing purposes? | Retaining data past retention limits or misuse |
| Physical safety | Could system failures affect human safety or equipment? | Lost alerts in industrial monitoring systems |

Risk categories should match organizational taxonomy. One scenario may span multiple categories, though it should hold one primary classification for consistent reporting and secondary tags for analysis.

## 6. Building a System Risk Profile

A **system risk profile** is an aggregated picture of risk scenarios, controls, dependencies, residual risk levels, and actions associated with a system within a defined scope.

A profile should contain:

- System identifier, objectives, scope, and criticality tier.
- System owner, service owner, and operating units.
- Inventory of components, data, interfaces, and dependencies.
- Linked risk records along with their system relationships.
- Inherent and residual risk levels under the same methodology.
- Shared controls, control owners, and verification results.
- Treatment actions, action owners, deadlines, and statuses.
- Incidents, findings, exceptions, and major changes.
- Concentration risks, shared dependencies, and cascading scenarios.
- Decisions, acceptance status, review dates, and update triggers.

### System Profiles and Linked Risk Registers

The risk register remains the system of record for managing risk scenarios by ID and ownership. The system risk profile is a view derived from risk records plus system metadata. Do not maintain two separate datasets for the same risk without synchronization; otherwise, risk ratings and action statuses will diverge.

### Choosing a Data Cut-Off Point

Reports must record extraction timestamps and scope. Risk records change after assessments, treatments, or incidents. When comparing periods, use consistent definitions and scopes, and note newly added systems, retired systems, or boundary changes.

## 7. Methods for Aggregating Risks by System

No single aggregation method fits every decision. Combine multiple views instead of forcing all risks into one score.

### Grouping and Analyzing by Scenario

Group risk records by system, event type, asset, objective, and status. Then analyze scenarios sharing causes, similar consequences, or mutual dependencies. This preserves context and works well when risk counts are manageable.

### Profile by Severity Tier

Present risk counts across low, medium, high, and very high tiers, separating inherent and residual risk. Accompany counts with a list of critical scenarios so volume does not hide severe individual cases.

### System Heatmaps

Heatmaps can be built by impact and likelihood tiers, or by risk category and component. Heatmaps reveal risk clusters, provided scales, thresholds, and assignment rules are defined. Do not treat colors as conclusions if viewers lack the methodology.

### Dependency and Common-Cause Analysis

Group systems sharing reliance on a platform, vendor, identity, network, or data source. Modeling or analyzing common-cause scenarios shows what happens if that component fails or is compromised.

### Quantitative Aggregation When Suitable Data Exists

With reliable data and models, organizations can aggregate frequencies, losses, or outcome distributions by system. Account for correlation, double-counting, scope, and uncertainty. Do not simply sum estimates if scenarios share a cause or loss item.

### Trend Analysis

Compare risk levels, incidents, findings, exceptions, and actions across periods. Trends may show rising risk from scope expansion, vendor changes, user growth, or control degradation. Separate real risk shifts from improved detection or changed logging practices.

## 8. Score Aggregation: Principles and Limitations

Score aggregation requires caution because risk scores are typically ordinal scales or converted qualitative ratings. Summing or averaging scores does not automatically yield a meaningful quantity.

### Do Not Directly Sum Ordinal Scores

If a 1–5 scale merely represents low to very high, summing four risks scored 5 does not mean system risk equals 20. Intervals may not be equal, nor do scores represent monetary loss.

### Averages Can Mask Severe Risks

Suppose a system has nine low risks and one very high risk. The average score may look low, causing readers to miss a severe scenario. If weighted averages are used, explain weights, rationale, and how threshold-breaching risks stay visibly highlighted.

### Using Multiple Parallel Metrics

Instead of one score, reports can present:

- Risk counts per severity tier.
- Number of scenarios exceeding appetite or thresholds.
- Peak severity level and critical risks.
- Percentage of risks with treatment plans and overdue action rate.
- Control coverage and verification outcomes.
- Count of critical dependencies and active exceptions.
- Potential impacts across financial, operational, data, and safety dimensions.

### Keep Inherent and Residual Risk Separate

Do not mix inherent risk from one scenario with residual risk from another in the same metric without clear labeling. System profiles must show pre-control and post-control risk while distinguishing verified controls from proposed ones.

### When Can Composite Indices Be Used?

Composite indices can help if the organization has an approved methodology, consistent data, dependency handling rules, and interpretation guidance. Maintain traceability from the index back to source risk records and scenarios. Composite scores never replace mandatory limits or authorized leadership decisions.

## 9. Dependencies, Correlation, and Cascading Impacts

System-level risk must examine inter-component relationships. One incident can generate multiple concurrent impacts and cross technical or organizational boundaries.

### Technical Dependencies

Applications may depend on DNS, networks, databases, identity services, cloud platforms, cryptographic keys, monitoring, and backups. A shared component failure can disable multiple systems or strip control visibility.

### Business Dependencies

One system may supply data or outputs to another process. For example, order management feeds warehouse, payment, shipping, and customer care. Corrupted source data can propagate to multiple processes even while receiving systems keep running normally.

### Organizational and Vendor Dependencies

Multiple systems may be operated by the same admin team, vendor, or data center. Staffing shortages, lost admin access, or vendor outages can impact multiple services at once.

### Common Causes and Correlation

Two risks may be linked via a shared cause such as central privileged accounts, one cloud region, or a change workflow. Assuming independence underestimates the probability of simultaneous system impacts.

### Dependency Map

Example of an online sales service:

```text
Sales service
  ├── Order Management
  │    ├── Order Database
  │    └── Order API
  ├── Identity and Access Management
  ├── Cloud Infrastructure
  ├── Payment Gateway (external)
  ├── Warehouse Management
  ├── Customer CRM
  └── Monitoring / Backup
```

This diagram helps trace propagation paths. If IAM goes down, staff lose access across systems; if the order database corrupts, warehouse and payments receive bad data; if a cloud region fails, both apps and parts of monitoring can go down.

### Assessing Redundancy Independence

Do not conclude a system is redundant just because it has two servers or two replicas. Check whether they share power, networking, identity, cloud regions, keys, vendors, or configurations. One common cause can take down both primary and backup simultaneously.

## 10. Avoiding Double-Counting and Allocating Impact

When a risk record involves multiple systems, aggregation can count one scenario multiple times. Define recording and allocation rules so system, service, and enterprise reports do not conflict.

### One Scenario, Multiple Affected Systems

If a compromised IAM account impacts three apps, maintain one root risk record linked to all three systems. In system views, each system shows the impact link, while enterprise reporting must not add the same loss three times.

### Multiple Scenarios, One Root Cause

A vulnerability in a shared library may produce distinct scenarios across apps if exposure, consequences, or treatments differ. Link them via a common-cause ID for concentration analysis and tracking root remediation.

### Distinguishing Originating and Affected Systems

Include a primary system or source system field identifying where the scenario is managed, alongside a list of affected systems. If reports surface the same risk record in multiple system profiles, distinguish "linked" risk counts from "unique" risk counts.

### Allocating Losses When Needed

If the organization must allocate losses by system or unit, define clear rules: system incurring direct cost, originating system, disrupted service, or impacted unit. Never split losses evenly just to make report totals reconcile. Losses can be logged at the shared-event level and referenced across related system profiles.

### Example Counting Rules

| View | Appropriate Counting Rule |
|---|---|
| System profile | Display risk record if system is primary, affected, or supporting per filters |
| Enterprise risk register | Count once per unique Risk ID |
| Incident reporting | Count per unique incident ID and link related risk records |
| Financial loss | Record per event and agreed allocation rules, avoiding double addition |
| Shared remediation action | Count one unique action ID, linked to multiple systems if covering multiple areas |

## 11. Aggregating Controls by System

A system risk profile must show which controls protect the system, which are shared, and whether controls cover critical scenarios.

### Control-to-Risk Mapping

Link risk records to preventive, detective, and corrective controls. Record control owner, scope, frequency, criteria, evidence, and test results. One control may support multiple scenarios, but never assume it mitigates every risk in the system.

### Shared Controls

For example, IAM, key management, centralized monitoring, and backups can protect many systems. If a shared control is ineffective, risk across multiple systems can rise at once. System profiles must reflect this dependency and name the shared control owner.

### Coverage Does Not Equal Effectiveness

A system may fall under MFA policy scope yet still retain uncovered service accounts, emergency accounts, or legacy apps. Verify evidence of actual scope, exceptions, non-interactive accounts, and alternate access paths.

### Distinguishing Implemented vs. Planned Controls

In reporting, distinguish operating controls, controls under deployment, approved-but-unstarted controls, and proposed controls. Only deployed and verified controls may be used to determine current residual risk.

## 12. Prioritizing Systems by Risk Profile

Do not prioritize solely by risk record count. A system with few risks where one scenario carries severe consequences may require higher priority than a system with many minor risks.

### Prioritization Factors

- Criticality of supported services and processes.
- Number and severity of residual risk scenarios.
- Sensitivity and volume of processed data.
- Privileged access and external exposure.
- Number of dependent systems and propagation scope.
- Concentration in one vendor, platform, or operations team.
- Support status, vulnerabilities, changes, and exceptions.
- Recoverability, RTO/RPO, and test results.
- Legal, contractual obligations, and impact on people.
- Overdue actions and effectiveness of shared controls.

### Illustrative Prioritization Table

| Priority Tier | Indicators | Management Direction |
|---|---|---|
| Very High | Residual risk exceeds thresholds, severe impact, or shared dependency could take down multiple services | Escalate, define urgent actions, and apply executive oversight |
| High | Multiple critical scenarios, unverified critical controls, or critical system has single point of failure | Build treatment plan with owner, resources, and priority deadline |
| Medium | Risks within limits yet gaps or dependencies require monitoring | Treat per schedule and review periodically |
| Low | Low residual risk, low system criticality, and adequate controls | Maintain controls, monitor changes, and reassess upon triggers |

This grouping is illustrative. Organizations must use approved criteria, thresholds, and authorities. A mandatory obligation or risk to human safety can require high priority even if composite scores are low.

## 13. Process for Aggregating Risk by System

The following process can be used to build or update a system risk profile.

### Step 1: Identify the System and Objectives

Select the system, System ID, functions, and supported services/processes. Record system owner, scope, environments, lifecycle status, and data cut-off timestamp.

### Step 2: Confirm Boundaries and Components

Review applications, data, infrastructure, identities, interfaces, devices, vendors, and operations. Distinguish in-scope components from out-of-scope dependencies.

### Step 3: Gather Related Risk Records

Filter by System ID, asset ID, service ID, process ID, and dependency relationships. Include scenarios where the system is primary, affected, or supporting—do not rely only on the system name field.

### Step 4: Check Data Quality and Uniqueness

Verify Risk IDs, statuses, owners, assessment dates, scopes, evidence, and duplicate records. Determine whether a scenario appears across multiple records due to a common cause or represents genuinely distinct scenarios.

### Step 5: Classify and Link Relationships

Attach risk categories, assets, components, controls, primary system, affected systems, and dependencies. Note common causes or related incidents where present.

### Step 6: Aggregate Risk Levels

Group by inherent level, residual level, impact, likelihood, treatment status, and scenario type. Use consistent scales, periods, and definitions. Highlight threshold-breaching risks separately.

### Step 7: Analyze Dependencies and Concentration Risk

Examine shared components, vendors, identities, networks, data, and controls. Build shared scenarios and assess the likelihood of multiple systems being affected simultaneously.

### Step 8: Assess Control Coverage

Link controls to each scenario; identify owners, scope, evidence, effectiveness, and gaps. Clarify which controls are shared and the consequences if those controls fail.

### Step 9: Determine Priorities and Actions

Prioritize by impact, residual risk, service criticality, dependencies, and appetite. Assign risk owners, action owners, resources, deadlines, and completion criteria.

### Step 10: Validate, Report, and Update

System owners and risk owners confirm the profile; escalate if thresholds are breached; archive versions, evidence, and review dates. Update upon changes, incidents, findings, or completed actions.

## 14. Practical Case: Aggregating Risks for an Online Sales System

An enterprise operates an online sales service comprising a website, order management system, database, payment gateway integration, warehouse system, CRM, and identity platform. Several components run in the cloud; payments and shipping are handled by external vendors.

### Defining System Scope

A system profile is created for the Order Management System (OMS), system ID OMS-01. OMS receives orders, confirms statuses, sends details to the warehouse, and receives payment outcomes. It depends on IAM, a database, the cloud platform, the payment gateway, and the warehouse system.

### Related Risk Records

| Risk ID | Scenario | Relationship to OMS | Illustrative Residual Risk |
|---|---|---|---|
| R-OMS-01 | Admin account compromised and order statuses modified | Primary system | High |
| R-OMS-02 | API sends duplicate order creation or charge requests | Primary system / integration | Medium |
| R-IAM-04 | Shared identity service disrupted or abused | Supporting dependency | High |
| R-DB-03 | Overly broad database permissions expose or alter data | Supporting component | High |
| R-CLD-02 | Cloud region outage makes OMS unavailable | External / infrastructure dependency | Medium |
| R-PAY-05 | Payment gateway responses not properly verified | External integration | High |

Levels in this table illustrate presentation only. In practice, use organizational assessment results and approved rating scales.

### Identifying Concentration Risk

R-OMS-01 and R-DB-03 both involve privileged access and data tampering capability. R-IAM-04 can affect OMS, CRM, and the warehouse system alike. R-CLD-02 can impact multiple components in the same deployment region. These relationships show that certain shared actions can reduce risk across multiple systems.

### Control and Action Map

| Gap | Control or Action | Expected Owner | Evidence |
|---|---|---|---|
| Overly broad admin rights | Privileged access management, on-demand approval, periodic reviews | IAM control owner / implementation action owner | Account lists, session logs, review minutes |
| API can double-process | Idempotency keys, status reconciliation, integration failure tests | OMS system owner / API team | Test results, transaction logs, reconciliation reports |
| Broad database privileges | Role-based access, separating app and admin accounts | Data owner / DBA lead | Permission matrix, configs, inspection results |
| Single cloud region reliance | Recovery testing and cross-region failover verification | Cloud service owner | Drill minutes, recovery times, remaining issues |
| Unverified payment responses | Message authentication, signature checks, independent reconciliation | Payment integration owner | Test results, configs, logs |

### Evaluating the System Profile

The OMS system owner notes high residual risk in privileged access, data, and payment integration. IAM and cloud platform risks require review at the shared-platform level because they affect multiple systems. Risk owners coordinate across units to sequence actions, prioritizing shared controls that reduce exposure across multiple services.

In enterprise reporting, each Risk ID is counted only once in the total unique risks. OMS's system profile can still display R-IAM-04 and R-CLD-02 as related dependencies, but losses for the same scenario must not be added repeatedly at the enterprise level.

## 15. System Risk Reports and Dashboards

Reports should serve diverse audiences. System owners need details to act; leadership needs visibility into exposure, trends, exceptions, and decisions required.

### Dashboard Contents

- List of systems by criticality tier and lifecycle status.
- Unique risk record counts by system and relationship role.
- Distribution of inherent and residual risks.
- Scenarios breaching appetite or thresholds.
- High risks lacking treatment plans or owners.
- Overdue, blocked, or pending-verification actions.
- Active, expiring, and overdue exceptions.
- Unverified critical controls or controls with findings.
- Shared dependencies, vendor concentration, and single points of failure.
- Incidents, near misses, and major changes since the prior reporting cycle.

### Reference Metrics

| Metric | Interpretation | Notes |
|---|---|---|
| High residual risks by system | Count of scenarios rated high or very high | Count per unique Risk ID in each view |
| Percentage of risks with owner | Risk records with confirmed risk owner / total in-scope records | Distinguish risk owner from system owner |
| On-time action rate | Actions closed on time / actions due in period | Does not prove effectiveness until outcomes verified |
| Control coverage | Scenarios with linked and evidenced controls / total in-scope scenarios | Verify actual effectiveness and scope |
| Active exceptions | Exceptions by system, risk severity, and expiration date | Track linked exceptions and cumulative risk |
| Dependency concentration | Number of critical systems sharing a component or vendor | Assess simultaneous impact potential |
| Recurring incidents | Number of incidents or recurring scenarios per system | Separate improved detection from true risk growth |
| Timely reviews | Percentage of system profiles confirmed by owners per cycle | Ensures data remains current |

### Avoiding Misleading Metrics

Do not compare systems solely by risk record counts, as larger or better-monitored systems may record more risks. Do not use low incident counts as sole proof of safety. Consider scale, complexity, detection level, data, criticality, and record quality.

### Presenting Trends with Context

When risk counts rise, determine whether this stems from scope expansion, new discoveries, reclassification, increased incidents, or genuinely higher risk. When counts drop, check whether risks were actually treated and verified rather than simply closed or shifted to another system.

## 16. Roles and Responsibilities

Aggregating risks by system requires coordination among system management, risk management, asset owners, and control teams.

| Role | Responsibility |
|---|---|
| System owner | Confirm boundaries, objectives, components, dependencies, and system risk profile |
| Service / Process owner | Confirm business impact, criticality, and dependent services |
| Risk owner | Manage individual scenarios, assessments, treatments, monitoring, and escalations |
| Asset / Data owner | Confirm value, classification, purpose, and asset protection requirements |
| Control owner | Maintain controls, scope, frequency, and operational evidence |
| Action owner | Execute specific actions, report progress, and provide evidence |
| IT / Security architecture | Provide architecture, data flows, dependencies, and technical design reviews |
| IT / OT operations | Provide configurations, logs, changes, recoverability, and operational status |
| Third-party / Vendor manager | Manage vendor dependencies, contracts, evidence, and vendor risks |
| Risk function / GRC | Maintain methodology, taxonomy, aggregation rules, and portfolio reporting |
| Assurance / Internal audit | Independently evaluate record quality, controls, and evidence per plan |
| Leadership / Risk committee | Review threshold breaches, prioritize resources, and decide per authority |

### Distinguishing System-Level vs. Risk-Level Ownership

The system owner is accountable for the system and operating environment; the risk owner is accountable for managing a specific risk scenario. One system owner may oversee multiple risk records without necessarily owning all of them. One risk owner may manage a risk spanning multiple systems. Profiles must retain both roles where they differ.

### Handling Shared Risks

For shared platforms, designate an owner for the shared component or control alongside risk owners in impacted services. If no single owner holds authority across the entire dependency chain, establish coordination and escalation lines at the architecture or enterprise governance level.

## 17. Reviewing and Updating System Risk Profiles

A system risk profile changes when the system is upgraded, migrated, integrated, expanded, or retired. Do not wait for annual review cycles if material changes occur.

### Review Triggers

- Deployment of new applications, components, or environments.
- Changes in architecture, data flows, interfaces, or access privileges.
- Migration of cloud regions, data centers, or vendors.
- Changes in system owner, service owner, or operating unit.
- Severe incidents, near misses, new vulnerabilities, or audit findings.
- Changes in data classification, obligations, contracts, or criticality.
- Control changes, end of support, or failed recovery tests.
- Newly granted, renewed, revoked, or expired exceptions.

### Periodic Reviews

Frequency should reflect criticality, rate of change, and risk level. Critical systems or those with numerous exceptions require more frequent review. Reviews must confirm system data, risk records, owners, controls, dependencies, and actions.

### Version and History Management

Record cut-off dates, verifiers, architecture versions, data sources, and changes since the prior period. If system scope changes, explain why risk counts rose or fell to avoid invalid cross-period comparisons.

### Decommissioned Systems

When a system is retired, do not automatically delete its risk records. Verify remaining data, replicas, accounts, keys, connections, logs, and obligations. Decommissioning and replacement system risks must be managed until closure conditions are verified.

## 18. Common Pitfalls

**Filtering the risk register only by application name.** This misses risks from IAM, infrastructure, vendors, or supporting systems. Link via System ID, assets, services, and dependencies.

**Treating a system as a single asset.** Systems contain multiple components, data, and interfaces with distinct risks. Define boundaries and components with sufficient granularity.

**Assigning every related risk to one owner.** System owners and risk owners hold distinct responsibilities. Clarify who manages the system and who manages each scenario.

**Counting one risk multiple times when it affects multiple systems.** Use unique Risk IDs, distinguish primary vs. affected systems, and specify aggregation rules at system and enterprise levels.

**Mechanically summing or averaging risk scores.** Qualitative scores are not necessarily additive. Display distributions, threshold breaches, and critical scenarios.

**Ignoring shared dependencies.** Multiple systems may rely on IAM, DNS, vendors, or cloud regions. Analyze common causes and simultaneous impact potential.

**Assuming shared controls cover every system.** Actual coverage may exclude service accounts, test environments, or legacy integrations. Verify evidence per system.

**Mixing inherent and residual risk.** Inconsistent comparisons distort the aggregated view. State control status and assessment timestamps clearly.

**Ranking by risk count.** Larger or well-monitored systems may hold more records. Weigh severity, criticality, dependencies, and detection quality.

**Not updating when systems change.** Stale diagrams and former owners strip reports of value. Tie reviews to change management, incidents, and asset lifecycles.

**Maintaining system profiles separate from the risk register.** Two data sources easily conflict. Derive aggregated views from canonical records and keep traceable links.

## 19. Self-Check Questions

1. What is risk by system and how does it differ from filtering the risk register by application name?
2. Distinguish system, asset, service, and process using an example in a sales system.
3. Why can a single risk record relate to multiple systems?
4. What information fields are needed to build a system risk profile?
5. Distinguish primary system, affected system, and supporting system.
6. Why should qualitative risk scores not be directly summed or averaged?
7. How can an IAM incident create cascading risks across multiple applications?
8. How can double-counting be avoided when one scenario affects multiple systems?
9. Why must shared controls be evaluated for both scope and effectiveness?
10. Which changes should trigger an update to a system risk profile?
11. Propose suitable metrics for reporting risks of a shared platform.
12. Distinguish the responsibilities of a system owner and a risk owner within a system risk profile.

## Conclusion

Risk by system helps organizations see all risk scenarios tied to a system—from internal components to interfaces, shared platforms, and dependent vendors. A valuable profile defines boundaries, objectives, owners, assets, data, risk records, controls, and inter-system relationships. During aggregation, organizations must preserve scenario context, separate inherent from residual risk, analyze common causes, and avoid double-counting. System risk profiles linked to the risk register and updated upon change help system owners, risk owners, and leadership prioritize actions, manage concentration risk, and justify decisions with evidence.
