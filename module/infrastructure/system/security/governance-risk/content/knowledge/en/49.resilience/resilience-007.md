# Resilience investment

An organization's resilience relies on people, processes, technology, data, sites, and suppliers. To sustain services during incidents, the organization may need to invest in redundant architecture, independent backups, recovery capabilities, deputy staffing, exercises, monitoring, support contracts, or degraded operating plans. These investments incur present costs to reduce losses and improve future continuity of operations.

**Resilience investment** is the process of identifying, evaluating, selecting, funding, and tracking investments in capabilities that enable the organization to absorb disruptions, adapt, maintain priority operations, and recover within defined limits. Investments may target technology, processes, people, suppliers, organizational capabilities, or a combination thereof.

Within information security risk governance, resilience investment must link to BIA, risk assessment, risk appetite, RTO/RPO targets, business continuity strategies, and recovery plans. Investment decisions must clearly state the risk or impact being reduced, the capability being built, lifecycle cost, accountable owners, and how effectiveness will be verified.

## 1. What is resilience investment?

Resilience investment is expenditure or resource allocation aimed at improving the ability to prepare for, withstand, respond to, maintain, and recover from disruptions that could affect organizational objectives.

Investments may focus on:

- **Technology:** infrastructure redundancy, multi-zone, immutable backups, recovery systems, backup networks, and backup power.
- **Data:** backups, restores, integrity verification, key protection, and data portability.
- **People:** cross-training, deputy staffing, response teams, recovery skills, and exercises.
- **Processes:** BCP, DRP, emergency procedures, degraded operations, switchover runbooks, and reconciliation.
- **Suppliers:** standby capacity, recovery SLAs, emergency support rights, alternative providers, and joint drills.
- **Information and monitoring:** telemetry, alerting, configuration management, inventories, communications, and coordination tooling.
- **Governance:** impact analysis, risk assessment, independent testing, audits, and continuous improvement.

An investment adds value only when it closes a specific capability gap or addresses a concrete risk. Buying extra infrastructure without defining dependencies, operating access, and testing methods does not guarantee stronger resilience.

## 2. Why invest in resilience?

Organizations cannot eliminate disruptions entirely. Incidents stem from technical failures, cyberattacks, natural disasters, power outages, human errors, failed changes, or supplier outages. Without adequate capabilities, impacts escalate over time and cascade to customers, partners, legal obligations, and dependent services.

Resilience investment helps:

1. Reduce the likelihood of certain disruptions or limit their blast radius.
2. Cap downtime duration and potential data loss.
3. Sustain minimum services when full recovery is not yet possible.
4. Reduce financial, operational, contractual, legal, and reputational losses.
5. Reduce reliance on a single site, supplier, account, or individual.
6. Strengthen detection, coordination, and crisis decision-making.
7. Improve attainment of RTO, RPO, and MBCO targets.
8. Generate assurance evidence for customers, regulators, and governing bodies.
9. Enable the organization to adapt to evolving technology, markets, and threats.

Resilience investment is not merely about cutting post-incident damage. Strong recovery capability also enables organizations to deploy changes, scale services, and take informed risks confidently.

## 3. Distinguishing resilience, business continuity, and disaster recovery

These concepts are related but not synonymous.

| Concept | Focus | Example capabilities / activities |
|---|---|---|
| Resilience | Ability to absorb, adapt, maintain, and recover from disruption | Redundancy, diversification, degraded mode, alternative capacity |
| Business continuity | Sustaining priority operations during disruption | BCP, manual procedures, alternate work sites |
| Disaster recovery | Restoring technology, data, and infrastructure after a major incident | Backup/restore, failover, system recovery |
| Cyber resilience | Continuing and recovering operations before, during, and after cybersecurity incidents | Backup protection, isolation, clean-room recovery, integrity checks |
| Operational resilience | Delivering critical services within tolerable disruption limits | Service mapping, impact tolerance, scenario and dependency testing |

Resilience takes a broad view encompassing business continuity and technology recovery capabilities while emphasizing adaptability and service delivery under imperfect conditions.

## 4. Investments must originate from BIA and risk assessment

Do not start by picking products or technologies. First understand which activities are critical, what disruptions cost, and where current capabilities fall short.

### 4.1. Using Business Impact Analysis

BIA defines priority activities/services, time-based impact, dependencies, and recovery targets. BIA outputs help answer:

- Which services must be maintained first?
- What minimum service level must be guaranteed?
- What are MTPD/MAO, RTO, RPO, and MBCO?
- Which processes, data, staff, sites, and suppliers are essential?
- How do consequences escalate if disruption persists?

### 4.2. Disruption risk assessment

Risk assessment examines scenarios such as cloud region loss, ransomware, data corruption, supplier outage, key personnel shortage, network failure, or site loss. Assess likelihood, impact, existing controls, and residual risk.

### 4.3. Capability gap analysis

Compare current capabilities against approved targets. For instance, BIA sets a 15-minute RPO yet backups run daily; DRP sets a 2-hour RTO yet the latest test took 9 hours; or a service has standby plans yet lacks emergency access when the primary identity system fails.

Gaps must be described with evidence, scope, and impact. Never treat an unchecked checklist item as a high-priority investment without understanding the underlying risk.

## 5. Defining investment objectives and selection criteria

Every investment proposal should begin with testable capability objectives. Objectives must be specific and tied to services, scenarios, and tolerances.

Example objectives:

- Recover the payment service within the approved RTO.
- Reduce potential transaction data loss to the agreed RPO.
- Ensure backups cannot be deleted by the same production admin accounts.
- Maintain customer support at minimum operating level when CRM is unavailable.
- Establish designated deputies for critical response roles.
- Test failover to a backup supplier or standby region.
- Reduce time to detect and activate continuity workflows.

Selection criteria may include:

| Criterion | Question |
|---|---|
| Impact reduction | Which scenario's impact does the proposal reduce and by how much? |
| BIA alignment | Does it support priority services and recovery targets? |
| Risk appetite | Will post-investment residual risk sit within acceptable limits? |
| Feasibility | Can it be implemented given current architecture, staffing, and skills? |
| Dependencies | Does it introduce new dependencies or single points of failure? |
| Lifecycle cost | Are implementation, operations, testing, upgrades, and exit covered? |
| Verifiability | Are there metrics, tests, and evidence confirming effectiveness? |
| Time to capability | When does the benefit take effect? |
| Flexibility | Can it scale, substitute, or adapt as context changes? |
| Implementation risk | Could the project itself cause disruptions or vulnerabilities? |

## 6. Categories of resilience investment

Proposals can be grouped by the capabilities they build.

### 6.1. Infrastructure and architectural redundancy

Examples: multiple availability zones, standby sites, independent network paths, backup power, standby clusters, spare gear, and buffer capacity.

Appropriate when BIA indicates rapid failover requirements or concentration risk in one component. Inspect shared failure domains: two zones may still rely on the same identity, control plane, carrier, keys, or staff.

### 6.2. Backups and data recovery

Examples: immutable backups, offline or isolated copies, restore testing, integrity verification tools, and recovery key management.

Design backups around RPO, retention requirements, data classification, and attack scenarios. Adding backup storage without testing restores does not prove capability increased.

### 6.3. Cybersecurity and clean recovery capabilities

Examples: endpoint detection, monitoring, segmentation, forensic tools, clean recovery environments, emergency identity management, and key rotation workflows.

The goal is detecting, isolating, and recovering safely after incidents. Define who holds isolation authority, who approves recovery, and criteria certifying a clean environment.

### 6.4. People and organizational capabilities

Examples: cross-training, deputies, response teams, tabletop exercises, manual operation training, and recovery skills.

Human capabilities carry ongoing maintenance costs. Budget time for practice, succession planning, and ensuring skills do not concentrate in a single individual.

### 6.5. Processes and coordination tools

Examples: BCP/DRP, crisis management, emergency directories, out-of-band comms, runbooks, decision-tracking tools, and action trackers.

Docs and tools must remain accessible when primary systems fail while staying protected from unauthorized access.

### 6.6. Suppliers and supply chains

Examples: alternative suppliers, recovery commitments, emergency support rights, multi-region capability, joint exercises, and service exit plans.

Evaluate supplier ability to deliver when multiple customers suffer concurrent outages, rather than relying solely on normal-conditions SLAs.

### 6.7. Governance, monitoring, and assurance

Examples: updated BIAs, independent testing, architecture reviews, resilience metrics, dependency management, and post-exercise improvement programs.

These investments sustain decision quality and verify capabilities even without adding a new server or data replica.

## 7. Investment options and trade-offs

A gap can be addressed via multiple solutions. Compare options by effectiveness, cost, complexity, and residual risk.

Example for reducing application downtime:

| Option | Benefits | Costs / limitations to consider |
|---|---|---|
| Backup and restore | Recovers from data loss or major faults | RTO may be long; requires restore testing and backup management |
| Warm standby | Partially ready standby environment | Ongoing maintenance and sync cost; requires switchover testing |
| Active-active | Sustains service when one component fails | Complex architecture, high cost, requires data consistency handling |
| Degraded processes | Sustains partial service at lower tech cost | Lower throughput, requires staffing and manual reconciliation |
| Alternative supplier | Reduces reliance on one provider | Integration, data conversion, and contract costs |
| Dependency reduction / simplification | Eliminates failure points and cuts complexity | May require architectural or business process redesign |

No single option fits every service. Choices must align with BIA, RTO/RPO, dependency depth, operational maturity, and funding capacity.

## 8. Lifecycle cost analysis

Resilience investments involve more than upfront purchase prices. Calculate Total Cost of Ownership (TCO) over the expected service life.

Common cost categories:

- **CAPEX:** hardware, infrastructure, perpetual licenses, site or platform buildout.
- **OPEX:** cloud fees, subscription licenses, storage, circuits, support, and operations.
- **Implementation:** design, integration, migration, testing, and consulting.
- **People:** operating staff, on-call coverage, training, drills, and specialist skills.
- **Testing:** test environments, planned downtime, tooling, and partner participation.
- **Maintenance:** upgrades, patching, renewals, hardware refresh, and periodic checks.
- **Exit / decommission:** data export, vendor transition, equipment disposal, and service closure.
- **Opportunity cost:** resources committed to the project cannot fund other priorities.

### 8.1. Simple TCO formula

Over an evaluation horizon \(T\), estimate:

\[
TCO = C_{initial} + \sum_{t=1}^{T}(C_{operation,t}+C_{maintenance,t}+C_{testing,t}) + C_{exit}
\]

Costs must capture expenditures across the entire lifecycle. Where residual value exists or costs are shared across services, document allocation rules explicitly.

### 8.2. Hidden costs

A redundancy design can increase network egress, logging, licensing, on-call staffing, or operational complexity. An alternative supplier may require integration and compatibility testing. Include these costs in the business case to avoid underestimating total cost.

## 9. Estimating disruption losses

To compare investments, estimate losses should a scenario occur. Models must make assumptions and data limits transparent.

Loss components may include:

- Lost revenue or contribution margin during downtime.
- Overtime staffing, recovery, and emergency support costs.
- Substitution, outsourcing, or service switchover expenses.
- Compensation, SLA credits, or contractual penalties.
- Data loss, data reconstruction, and transaction reconciliation costs.
- Investigation, legal, notification, and customer care costs.
- Long-term impacts on customer retention, reputation, and business opportunities.

Not every component converts cleanly into monetary figures. Use qualitative impact ratings or range estimates where data is scarce.

### 9.1. Expected Annual Loss (EAL)

In a simplified model, expected annual loss can be estimated as event frequency multiplied by average loss per event:

\[
EAL = Frequency \times Average\ Loss\ per\ Event
\]

Illustrative example: if a scenario is estimated at 0.2 occurrences per year with an average loss of 5 billion VND, simple EAL is 1 billion VND/year. This is an assumed expected value—it does not mean the organization loses 1 billion VND every year with certainty.

Models must account for data quality, scenario scope, loss distributions, rare catastrophic events, and risk correlation. Do not let a single average obscure extreme tail scenarios.

### 9.2. Time-based disruption analysis

Losses can grow nonlinearly over time. The first hour may be absorbed via backlogs; subsequently, SLA limits break, deadlines are missed, customers churn, or cascading effects trigger. Estimates should use time intervals matching BIA and critical business cutoffs.

## 10. Business case for resilience investment

A business case explains the problem, options, costs, benefits, risks, assumptions, and recommended decision. Documents must be clear enough for leadership to compare choices and grasp the consequences of non-investment.

A business case typically contains:

1. **Context:** service, objectives, scope, and rationale for investing.
2. **Problem / risk:** disruption scenarios, gaps, and current impact.
3. **Target capability:** service levels, RTO/RPO, MBCO, or recovery criteria to meet.
4. **Options:** viable alternatives, including status quo and non-technical approaches.
5. **Costs:** TCO, annual budget, staffing effort, and rollout costs.
6. **Benefits:** impact reduction, residual risk reduction, improved recovery times, or obligation compliance.
7. **Implementation risks:** dependencies, changes, migration, skills, and newly introduced risks.
8. **Assumptions and uncertainty:** data sources, scenarios, model limits.
9. **Execution plan:** milestones, owners, resources, acceptance criteria.
10. **Post-investment measurement:** KPIs/KRIs, tests, and validation evidence.
11. **Decision requested:** selected option, budget, residual risk, and accountable owners.

A business case should explicitly state the consequences of not investing or delaying. That makes trade-offs transparent rather than presenting only the merits of the preferred proposal.

## 11. Evaluating investment benefits and effectiveness

Resilience benefits are largely preventive: when no incident strikes, avoided losses are not directly observed. Therefore, combine financial metrics with capability indicators and risk reduction measures.

### 11.1. Avoided loss

Avoided loss is expected loss reduced by a measure. Estimate it as the difference between pre-control and post-control risk using identical scope and assumptions:

\[
Expected\ Loss\ Reduction = EAL_{before} - EAL_{after}
\]

If pre-investment EAL is 1.0 billion VND/year and post-investment EAL is estimated at 0.4 billion VND/year, expected loss reduction is 0.6 billion VND/year. This remains a model-based estimate requiring validation through testing and operational data.

### 11.2. Simple ROI

In some business cases, ROI compares net benefit against cost:

\[
ROI = \frac{Benefit - Cost}{Cost} \times 100\%
\]

For resilience investments, "benefit" is inherently uncertain and may encompass reduced expected loss, reduced downtime, contractual compliance, or avoided remediation costs. Document conversion methods clearly and avoid presenting projected ROI as guaranteed gain.

### 11.3. Net Present Value (NPV)

For multi-year investments, discount cash flows to compare present value:

\[
NPV = \sum_{t=0}^{T}\frac{Net\ Cash\ Flow_t}{(1+r)^t}
\]

Where \(r\) is the organization's chosen discount rate. Models must factor in ongoing maintenance, replacements, upgrades, and projected benefits over time. Positive NPV alone does not validate an option if it fails mandatory requirements or leaves residual risk above threshold.

### 11.4. Non-financial benefits

Critical benefits—such as protecting human safety, sustaining essential services, meeting obligations, strengthening customer trust, or reducing strategic dependencies—resist monetary conversion. Record them explicitly rather than omitting them because they cannot be priced.

## 12. Comparing options across scenarios

Resilience investments must be evaluated across multiple scenarios rather than one favorable failure mode. A solution may handle hardware failure yet offer zero protection when admin accounts are compromised or a supplier suffers a wide-area outage.

Scenarios to consider:

- Loss of a server, node, or appliance.
- Loss of a zone or site.
- Loss of a cloud region or critical cloud service.
- Ransomware or intrusion compromising trust in primary systems.
- Data loss, backup corruption, or inability to decrypt backups.
- Outage of identity, DNS, networking, or key management.
- Critical supplier outage.
- Inaccessible facilities or key personnel.
- Concurrent events or disruptions lasting longer than assumed.

For each scenario, document scope, duration, impact, current capability, investment option, expected outcome, and residual risk.

## 13. Prioritizing the investment portfolio

Organizations typically face more capability gaps than budgets allow. Manage investments as a portfolio balancing criticality, risk, cost, timing, and dependencies.

### 13.1. Prioritization criteria

Factors may include:

- Service criticality and customer impact.
- Gap between current capability and RTO/RPO/MBCO.
- Residual risk relative to appetite.
- Level of supplier dependency or concentration.
- Scenario likelihood and impact.
- Legal, contractual, or mandatory requirements.
- Time required to build capability and urgency.
- Lifecycle cost and rollout resources.
- Reusability across multiple services.
- Data confidence and benefit certainty.

### 13.2. Illustrative scoring model

An organization may apply a 1–5 scale with approved weights to aid comparison.

| Criterion | Illustrative weight |
|---|---:|
| Impact reduction on critical services | 25% |
| Residual risk reduction vs. appetite | 20% |
| Legal/contractual obligations and urgency | 15% |
| Dependency/single-point reduction | 15% |
| Feasibility and time to implement | 10% |
| Lifecycle cost effectiveness | 10% |
| Reusability | 5% |

Composite scores can be computed as:

\[
Priority\ Score = \sum_{i=1}^{n}(Score_i \times Weight_i)
\]

This is an illustrative model, not a universal standard. Define scoring anchors, data sources, and rules for mandatory overrides. Legal mandates or risks exceeding appetite may require dedicated thresholds rather than relying solely on composite scores.

### 13.3. Portfolio categorization

Investments can be grouped into:

- **Mandatory:** fulfilling legal, contractual, or governance mandates.
- **Critical risk reduction:** addressing residual risk above appetite or severe gaps.
- **Efficiency improvement:** cutting recovery times, automating, or reducing operating costs.
- **Long-term capability:** diversifying dependencies, upgrading architecture, training, and improving adaptability.

## 14. Analyzing dependencies and concentration risk

An investment can introduce new dependencies. For example, two standby zones might share an identity provider; two backup systems might sit in one tenant under shared admin rights; two suppliers might rely on one carrier.

Before approval, build a dependency map and inspect:

- Components shared between primary and standby environments.
- Shared accounts, keys, identities, and control planes.
- Shared network links, power, sites, and infrastructure providers.
- Support and staffing capacity that could saturate during multi-customer outages.
- Data and tools needed for recovery.
- Ability to migrate or exit the solution.

Diversification creates resilience only when options are genuinely independent across critical failure domains. Do not judge redundancy purely by zone count or supplier count.

## 15. Resilience investments for cloud and digital platforms

Cloud offers options such as multi-zone, multi-region, backups, replication, autoscaling, immutable storage, and managed services. Evaluate each against business objectives, responsibility boundaries, and cost.

Investment items may include:

| Item | Capability built | Verification questions |
|---|---|---|
| Multi-zone | Tolerate failure of one availability zone | Which shared dependencies can still fail? |
| Multi-region | Shift service to another geographic region | Are data, quotas, licenses, networks, and identity ready? |
| Immutable backups | Reduce unauthorized modification/deletion | Are admin permissions, retention locks, and restores tested? |
| Clean recovery environment | Recover after cybersecurity incidents | Can clean images, configs, keys, and data be verified? |
| Infrastructure as Code | Rebuild infrastructure consistently | Are state, secrets, modules, and pipeline rights protected? |
| Observability | Detect and diagnose rapidly | Does telemetry suffice to determine scope and root cause? |
| Identity resilience | Sustain secure admin access | Are controlled, monitored break-glass options tested? |
| Egress / portability | Move data and services | What are timing, cost, format, and contract limits? |

Cloud costs can escalate substantially when sustaining standby environments, data replicas, and logs. Involve FinOps from design onwards to measure per-service cost, track utilization, and optimize without weakening recovery targets.

## 16. Investing in suppliers and supply chains

Many critical services rely on cloud providers, telecoms, payments, SaaS, data centers, or outsourced operators. Treat supplier resilience as part of the investment portfolio.

Options may include:

- Purchasing higher support tiers or matching recovery commitments.
- Establishing standby connectivity, regions, or backup suppliers.
- Investing in data export and service migration capabilities.
- Building manual operating procedures or alternative vendors.
- Conducting cross-organization exercises.
- Strengthening dependency monitoring and alerting.
- Embedding RTO/RPO, incident notification, and emergency support into contracts.

Before investing, examine contractual enforceability, prioritization during supplier-wide outages, capacity caps, subprocessor dependencies, and verifiability of assurance reports. High-SLA contracts do not automatically prove end-to-end organizational recoverability.

## 17. Funding sources and financing mechanisms

Resilience investments may be funded through technology, information security, risk management, operations, transformation programs, or business unit budgets. Funding models should reflect who benefits and who owns ongoing capability maintenance.

Approaches:

- **Centralized budget:** suited for shared platforms, enterprise recovery capabilities, or governance mandates.
- **Per-service budget:** service owners fund the resilience tier required by their service.
- **Co-funding:** splitting costs between platform teams and consuming services.
- **Phased programs:** allocating funding across roadmap milestones.
- **Contingency reserve:** set aside for urgent needs or sudden risk shifts via approval rules.

When using shared budgets, establish transparent allocation rules. If a standby platform serves multiple services, define showback/chargeback rules and long-term operational ownership.

## 18. Governance and approval of investment decisions

Resilience investments require approval gates aligned with risk severity, cost, and blast radius.

A workflow may follow:

1. Service owner logs a gap or risk.
2. BCM/Risk validates BIA, scenarios, and priority tier.
3. Architecture, information security, and operations propose options.
4. FinOps/Finance estimates TCO, budgets, and financial impact.
5. Legal/compliance reviews applicable obligations where needed.
6. Assess residual risk, dependencies, and rollout risks.
7. Submit preferred option, budget, and residual risk to authorized approvers.
8. Assign owners, milestones, acceptance criteria, and KPIs.
9. Track implementation, test, and verify capability.
10. Feed outcomes into the risk register, BIA, BCP/DRP, and future investment plans.

### 18.1. Decisions to record

Approval records must capture the selected option, rejected options with rationale, costs, assumptions, residual risk, accountable owner, acceptance criteria, limits, and review date. When declining to invest, record the rationale and how residual risk will be managed.

### 18.2. Accepting risk when not investing

If the organization defers or declines an investment, residual risk persists. Risk acceptance requires proper authority, alignment within appetite, an expiration date, and review triggers. Never use "no budget" as an automatic excuse to treat a risk as resolved.

## 19. Roadmapping and phased implementation

Not all resilience capabilities need simultaneous deployment. Roadmaps sequence investments by priority and dependencies.

An example roadmap:

- **Phase 1 – Urgent risk reduction:** protect backups, assign owners, fix single points of failure, update contact lists and communication plans.
- **Phase 2 – Foundational capabilities:** standardize BIA, inventories, monitoring, runbooks, emergency access, and restore tests.
- **Phase 3 – Enhanced recovery:** deploy failover, clean environments, automation, and standby capabilities for critical services.
- **Phase 4 – Optimization and adaptation:** diversify dependencies, run cross-organization exercises, measure continuously, and refine architecture.

Actual sequencing must follow risk and dependencies. For instance, deploying multi-region before resolving data consistency, quotas, and cutover workflows can incur high cost without hitting RTO.

## 20. Managing project risk of resilience investments

Resilience programs themselves can create risks during rollout.

Examples:

- Migrations causing outages or data corruption.
- Standby configurations drifting out of sync with production.
- New admin permissions expanding the attack surface.
- Bugs in scripts or IaC deploying flaws across multiple environments.
- Staff lacking skills to operate the new solution.
- Reliance on consulting vendors or unfamiliar technologies.
- Cost overruns or delays missing capability deadlines.
- Unrealistic testing or missing rollback plans.

Every project needs its own risk register, change management, testing, deployment approvals, and acceptance criteria. Never treat procurement completion or software installation as proof that resilience capability exists.

## 21. Measuring post-investment effectiveness

Post-deployment, verify actual capability rather than merely confirming asset handover.

Metrics may include:

| Metric | Meaning | Verification method |
|---|---|---|
| Achieved RTO | Actual recovery time vs. target | DR test or evaluated real incident |
| Achieved RPO | Actual data loss vs. target | Restore tests, reconciliation, timestamp checks |
| Backup restore success | Data recoverability | Tests across data types and scopes |
| Failover success rate | Ability to shift to standby environment | Drills measuring outcomes and dependencies |
| Service availability under scenario | Ability to sustain service during scenarios | Resilience tests or game days |
| Dependency coverage | Critical dependencies identified with plans | Dependency maps and vendor assessments |
| Recovery readiness | Readiness of permissions, docs, staff, and tools | Checklists, emergency access checks, drills |
| Action closure | % of findings resolved on schedule | Action tracking and effectiveness verification |
| Residual risk trend | Post-investment residual risk trajectory | Risk register and reassessments |
| Cost per resilience capability | Cost to sustain capability | Per-service/capability TCO and budgets |

Metrics require definitions, scope, data sources, cadence, owners, and alert thresholds. Passing one test does not prove every scenario is covered; combine scenarios and inspect untested assumptions.

## 22. Investing per risk appetite and disruption tolerance

Risk appetite expresses how much risk the organization accepts in pursuit of goals. Disruption tolerance (impact tolerance) specifies operational limits during disruptions.

Investment decisions must answer:

- Does post-investment residual risk stay within appetite?
- Under which scenarios could the service breach impact tolerance?
- If RTO/RPO cannot be met, who has authority to accept and for how long?
- Do legal or contractual obligations forbid accepting that disruption level?
- What compensating measures can reduce risk temporarily?

If risk exceeds appetite or a service risks breaching tolerance limits, escalate to decide on investing, altering the operating model, reducing scope, or accepting risk under authority. Never rely on financial ROI alone to bypass mandatory thresholds.

## 23. Practical example: recovery investment for a payment service

An enterprise operates an online payment platform. The service depends on an API gateway, identity system, transaction database, primary cloud region, key service, and network carrier. BIA sets a 2-hour service recovery target and 15-minute data loss limit. Current testing shows database recovery takes 6 hours; backups sit in the same admin tenant as production; region switchover has never been exercised.

### 23.1. Identifying gaps

- Actual RTO misses target.
- RPO is unverified through restore tests.
- Backups face exposure from shared admin accounts.
- No evidence of region switchover capability.
- Unclear who holds recovery authority when primary identity fails.

### 23.2. Options

| Option | Description | Pros | Cons |
|---|---|---|---|
| A | Improve backups, segregate permissions, test restores | Cuts data loss risk, builds recovery foundation | May not achieve 2-hour RTO |
| B | Build warm standby for database and apps | Shortens switchover duration | Higher ongoing sync and maintenance cost |
| C | Multi-region with automated failover | Sustains service during region loss | Complex data, identity, networking, and testing |
| D | Phased combination of A and B | Builds safe foundation first, then speeds recovery | Requires multi-phase roadmap and cost management |

### 23.3. Illustrative decision

Given backup concentration risk, the organization prioritizes Option A first to establish isolated copies, privilege separation, and restore tests. It then implements Option B for critical databases and workloads with measured RTO/RPO targets. Multi-region is deferred to a later phase once consistency, quotas, and dependencies are verified.

This decision illustrates methodology. Actual choices must reflect the organization's architecture, risk level, budget, obligations, and operational maturity.

### 23.4. Verification plan

- Verify backups reside in a separate admin privilege domain.
- Restore sample data and verify integrity.
- Measure database and end-to-end service recovery times.
- Exercise region switchover and verify dependencies.
- Test break-glass permissions and logging.
- Compare outcomes against RTO/RPO; log gaps and actions.

## 24. Investment records and evidence

To keep investment decisions traceable, maintain records from proposal through operations.

A resilience investment register may contain:

| Field | Content |
|---|---|
| Investment ID | Proposal/investment identifier |
| Service / asset | Protected service or asset |
| Risk / scenario | Disruption risk or scenario addressed |
| BIA reference | Related impact and targets |
| Capability gap | Current capability shortfall |
| Options | Options evaluated |
| Selected option | Chosen option and rationale |
| TCO / budget | Lifecycle cost and funding source |
| Expected benefit | Benefits and assumptions |
| Residual risk | Post-investment residual risk |
| Owner / sponsor | Accountable owner and sponsor |
| Approval | Approving authority, date, conditions |
| Milestones | Rollout milestones and dependencies |
| Acceptance criteria | Capability acceptance criteria |
| Test evidence | Test, exercise, and verification results |
| KPI / KRI | Post-investment tracking metrics |
| Review date | Re-evaluation date |

Supporting records include BIA, risk assessments, dependency maps, business cases, TCO analyses, approval decisions, contracts, designs, change records, test outcomes, sign-offs, and operational reports.

## 25. Roles and responsibilities

| Role | Typical responsibilities |
|---|---|
| Board / risk committee | Oversee resilience posture, major investments, and residual risks above threshold |
| Executive leadership | Set direction, prioritize, approve funding, and accept risks within authority |
| Business / Service Owner | Define impacts, service targets, needs, and investment benefits |
| BCM / Resilience Manager | Coordinate BIA, capability gaps, roadmaps, testing, and reporting |
| CISO / Security | Assess cybersecurity risks, backups, clean recovery, and security controls |
| CIO / CTO / Platform Owner | Design architecture, technical capability, and solution operations |
| Risk Management | Assess residual risk, appetite, and escalation mechanisms |
| Finance / FinOps | Analyze TCO, budgets, cloud spend, and financial effectiveness |
| Procurement / Vendor Risk | Evaluate suppliers, contracts, capabilities, and alternatives |
| Legal / Compliance | Review legal, contractual, and reporting obligations |
| Project / Program Manager | Manage scope, schedule, cost, dependencies, and rollout risks |
| Internal Audit | Independently assess governance, investment processes, and effectiveness evidence |

Roles can adapt to organizational structure, yet who proposes, who validates, who approves, who executes, and who verifies outcomes must remain explicit. Internal audit should not own investment decisions or operate capabilities it will later audit.

## 26. Common mistakes

- **Starting with products:** picking technologies before defining scenarios, BIA, and gaps.
- **Counting purchase price only:** omitting operations, testing, upgrades, staffing, and exit costs.
- **Using ROI as sole criterion:** ignoring mandatory obligations, human safety, and residual risk exceeding appetite.
- **Failing to compare options:** overlooking manual procedures, architectural changes, or dependency reduction.
- **Underestimating concentration risk:** two zones or two suppliers can still share a failure domain.
- **Equating backups with recovery capability:** skipping restore, key, permission, and data verification.
- **Omitting staffing costs:** solutions may demand ongoing on-call and operational skills.
- **Ignoring project risks:** migrations or changes can induce new outages.
- **Signing off on installation:** failing to measure RTO/RPO or service continuity outcomes.
- **Lacking ongoing owners:** nobody remains accountable for maintaining capability post-project.
- **Omitting assumptions:** business cases imply false precision despite unreliable loss data.
- **Ignoring opportunity costs:** investments consume resources needed by other priorities.
- **Not updating after changes:** services, suppliers, or threats shift while business cases and targets stay stale.

## 27. Self-check exercise

An e-commerce enterprise operates online ordering and payment services. BIA ranks ordering as high priority; target RTO is 3 hours and RPO is 30 minutes. Current tests show full service recovery takes 7 hours; backups reside in the same cloud account as production; manual operating procedures have not been trained. Next year's budget covers only a subset of items.

Build a resilience investment proposal:

1. Identify key capability gaps and risks.
2. Propose at least three distinct investment options.
3. Identify lifecycle costs and benefits to estimate.
4. Propose prioritization criteria under budget constraints.
5. Identify residual risks if only partial rollout occurs.
6. State post-investment acceptance criteria and KPIs.
7. Identify participating roles and approval authority.

**Sample response guidance:**

- Gaps include actual RTO exceeding target, backups sharing production admin domain, unverified RPO, and missing manual operating capability.
- Options can include isolating backups and admin rights; building warm standby; improving architecture/replication; training and exercising manual workflows; or a phased combination.
- TCO covers rollout, cloud/storage, licensing, staffing, testing, support, upgrades, and exit. Benefits include reduced expected loss, improved RTO/RPO, reduced dependencies, and compliance with obligations.
- Prioritization reflects service impact, residual risk, urgency, dependencies, cost, and time to capability. Isolated backups may come first if current concentration risk is high.
- Without warm standby yet, recovery-time residual risk remains; log it, evaluate against appetite, approve expiration dates, and apply compensating controls.
- Acceptance uses restore tests, RTO/RPO measurement, manual workflow drills, permission verification, and end-to-end recovery checks.
- Service Owner, BCM, Security, Platform/IT, Risk, Finance/FinOps, Procurement, and Legal participate within scope; approving authorities decide budgets and residual risk per mandate.

There is no single investment answer. Strong proposals clearly connect gaps, scenarios, built capabilities, costs, residual risk, and verification evidence.

## 28. Connecting resilience investment to the risk management cycle

Resilience investment turns BIA and risk assessment outcomes into resource allocation decisions. The organization identifies priority services, spots capability gaps, compares solutions, approves budgets and residual risk, implements, tests, and measures real capability. Test and incident results then feed back into updating BIA, the risk register, and subsequent investment portfolios.

```text
BIA and disruption risk assessment
                ↓
        Identify capability gaps
                ↓
       Propose and compare options
                ↓
    Analyze TCO, benefits, and residual risk
                ↓
       Prioritize portfolio and approve
                ↓
      Implement and manage changes
                ↓
       Test, exercise, and accept
                ↓
       Measure and review effectiveness
                ↓
        Update risks and roadmap
```

A quality resilience investment decision must specify which operations are protected, against which scenarios, what capability is built, total lifecycle cost, what residual risk remains, and what evidence confirms effectiveness. When these elements connect, organizations allocate resources with justification and strengthen resilience proportional to criticality.
