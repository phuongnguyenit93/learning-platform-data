# Impact on Availability

Availability is the ability of information, systems, and services to be accessed and used by authorized entities at the required time. When assessing impact on availability, an organization examines the consequences if an asset or service becomes unusable, operates only partially, responds too slowly, or fails to meet business demand over a period of time.

In the **SECURITY_GOVERNANCE_RISK** module, availability impact assessment helps the organization identify affected processes, acceptable levels of disruption, required recovery times, resources to prioritize, and residual risk after protective measures. The assessment must start from the organization's operations and objectives, then link to systems, data, people, vendors, and technical dependencies.

Availability is not simply whether a server is powered on. A system may still respond yet be too slow to process transactions; an application may run yet fail to reach the database or identity service; data may exist yet fail to restore to a usable state. All of these conditions can create availability impact.

## 1. Understanding Availability Impact Properly

Availability impact is the consequence to the organization when legitimate users cannot access or use an asset, information, or service according to defined needs.

Loss of availability can manifest in several ways:

- **Complete outage:** the service stops functioning, becomes unreachable, or cannot process requests.
- **Partial degradation:** only one function, region, user group, or portion of data is unusable.
- **Unresponsive performance:** the system responds slowly, is overloaded, or fails to keep up with business demand.
- **Unstable access:** the service drops intermittently, throws errors, or forces users to retry transactions.
- **Unsafe to use:** the system remains operational but must be isolated to contain an incident, rendering the service temporarily unavailable.
- **Inability to recover on time:** backups, standby infrastructure, or recovery procedures fail to meet required timeframes.

Impact is not measured solely by downtime duration. A brief outage during peak hours can be more severe than a long outage off-hours; an auxiliary function going down may have less impact than an identity service relied upon by many systems.

The central question is: **If the asset or service is unavailable, which operations are affected, for how long, at what scope, and how will consequences escalate over time?**

## 2. Distinguishing Availability from Confidentiality and Integrity

Availability is one property of the CIA triad alongside confidentiality and integrity.

| Property | Protective Question | Incident Example |
|---|---|---|
| Confidentiality | Who can view the information? | Customer data is disclosed to unauthorized parties |
| Integrity | Is information accurate and protected from unauthorized alteration? | Transaction results are modified |
| Availability | Can authorized users use information and services when needed? | Payment system stops processing transactions |

A single event can affect multiple properties simultaneously. Ransomware can encrypt data making services unavailable; if data is altered or destroyed, integrity is also affected. A denial-of-service attack can render an application unreachable even while data remains confidential and intact.

When documenting risk, consequences must be separated by property to avoid omissions or double-counting. This lesson focuses on consequences from loss or degradation of usability. Organizations must still record confidentiality and integrity impacts separately within the same scenario if they actually occur.

## 3. Identifying Dependent Services and Business Operations

Availability impact cannot be assessed solely by server or application names. First, determine which operations the asset supports and how heavily operations depend on it.

Start with questions such as:

- Which processes rely on the service?
- Who uses it: employees, customers, partners, or external agencies?
- During which periods does the service most need to be available?
- Can work continue manually or via alternative means?
- Do other processes depend on this service?
- Does disruption create backlogs, missed transactions, or rework?
- Once the service resumes, can the backlog be cleared within a reasonable timeframe?

For example, an order management system may depend on an identity service, database, payment gateway, DNS, network, and cloud platform. Assessing only the order management application while overlooking dependent components may cause the organization to underestimate the impact of an outage in a foundational service.

A process–service–asset–dependency map should be established. The map must indicate both technical dependencies and business dependencies, including vendors, key personnel, locations, and communication channels.

## 4. Types of Consequences When Services Are Unavailable

Availability impact can appear across many dimensions. Organizations need to identify relevant dimensions rather than using a single direct loss figure.

| Impact Category | Potential Consequences | Assessment Questions |
|---|---|---|
| Business operations | Processing halts, backlogs, reduced productivity, process deviation | Which processes cannot continue and what volume of work is affected? |
| Customers and users | Inability to access services, abandoned transactions, rising complaints | Who is affected, how many, and for how long? |
| Financial | Lost revenue, recovery expenses, overtime, hiring alternative services | Which losses arise and how are they estimated? |
| Contracts and service | Missed SLAs, breach of uptime commitments | Which commitments are impacted and what remedies apply? |
| Legal and regulatory | Inability to fulfill activities or obligations on time | Which obligations depend on the service and have mandatory deadlines? |
| Human safety | Inability to access essential information or services | Could health, safety, or emergency response be affected? |
| Reputation | Loss of trust, customer churn, negative publicity | How might the incident be perceived and for how long? |
| Data and recovery | Loss of recent changes, data inconsistency, need for re-entry | Which data may be lost or require reconstruction? |
| Strategic | Inability to deliver products or achieve key goals | Which long-term goals are delayed or opportunities lost? |

Not every category needs monetary conversion. Impacts such as human safety, legal obligations, or inability to perform essential functions may require dedicated thresholds even before direct costs are determined.

## 5. Assessing Impact by Disruption Duration

Availability impact typically escalates over time. Initially, the organization may rely on fallback options; afterward, backlogs accumulate, customers are affected, commitments are breached, and operational recovery capability degrades.

An impact curve can be plotted across time milestones:

- Immediately upon disruption: users lose access; new transactions halt.
- After a short period: backlogs begin growing; staff shift to manual workarounds.
- After a longer period: alternative methods reach capacity; customers are more broadly affected.
- Upon crossing tolerance thresholds: the organization may breach commitments, lose data, or fail to sustain operations.
- After restoration: time is required for reconciliation, backlog clearance, and returning operations to normal.

Do not assume impact increases linearly. A service might tolerate 30 minutes of outage, yet consequences spike sharply once a transaction cut-off time or processing deadline is missed. Organizations must identify critical milestones based on actual processes.

For example, a medical appointment registration system may experience low impact during off-peak hours but high impact in the early morning when patient arrivals peak. Assessments must state time of day, seasonality, and operating conditions.

## 6. Using BIA to Understand Service Criticality

Business Impact Analysis (BIA) is the activity of determining the consequences of disruption to organizational processes, services, and objectives. BIA clarifies which services must be recovered first, tolerable disruption levels, and required resources.

BIA typically examines:

- Critical processes and services.
- Process owners and consuming parties.
- Impact over disruption duration.
- Dependencies on systems, data, personnel, facilities, and vendors.
- Minimum capacity required to sustain operations.
- Recovery time objectives and acceptable data loss levels.
- Alternative procedures and recovery resources.

BIA and risk assessment are closely related but not identical. BIA focuses on the consequences of disruption, whereas risk assessment examines scenarios, causes, likelihood, and controls. BIA findings serve as a vital input for assessing availability impact.

## 7. Key Time Milestones: MTPD, RTO, and RPO

Three concepts are commonly used when defining recovery requirements:

- **MTPD (Maximum Tolerable Period of Disruption):** the maximum outage duration an organization can tolerate before consequences become unacceptable to operations or objectives.
- **RTO (Recovery Time Objective):** the target time to restore a product, service, or operation after disruption.
- **RPO (Recovery Point Objective):** the recovery point target representing the maximum timeframe of data that may be lost upon recovery.

For example, if a process has an MTPD of 12 hours, the organization might set an RTO of 6 hours to allow buffer time for validation and backlog processing. If the RPO is 1 hour, backup and recovery strategies must support the corresponding data-loss limit.

RTO must be short enough for operations to recover before exceeding MTPD, accounting for testing, synchronization, and returning the service to usable condition. RPO is not a recovery duration; it describes the tolerable data loss measured backward to the recovery point.

These objectives must reflect business needs and realistic capabilities. Do not assign the same RTO or RPO to every system merely for administrative convenience.

## 8. Defining MBCO and Minimum Operating Levels

MBCO (Minimum Business Continuity Objective) describes the minimum level of products or services an organization must maintain during a disruption.

For instance, when an online payment system fails, a business might sustain partial transactions through a backup channel with defined transaction limits and customer scope. MBCO helps organizations define the service level needed during an emergency rather than assuming full functionality must be restored immediately.

When defining MBCO, clarify:

- Which functions must be sustained first.
- Which user or customer segments receive priority.
- Minimum capacity required.
- Which data is needed for safe operation.
- Resources, personnel, and alternative procedures.
- Conditions and timing for returning to normal operations.

MBCO must align with MTPD, RTO, and service commitments. If the minimum operating level fails to meet essential demand or introduces new risks, contingency procedures must be redesigned.

## 9. Assessing Affected Scope

The same disruption duration can yield different consequences depending on scope. Assessors should identify:

- Number of users, customers, or units affected.
- Geographic areas, branches, or markets impacted.
- Number of dependent systems and processes disrupted.
- Percentage of functions remaining operational.
- Ability to fail over to alternative channels or systems.
- Degree of impact on partners and vendors.
- Potential for propagation from one component to the entire service.

Disruptions may be categorized as localized, partial, widespread, or organization-wide. However, wide scope does not always equal the highest impact; a small service vital to human safety or mandatory operations can still carry severe impact.

Define scope by actual business outcomes required of the process, not merely by the number of affected servers or devices.

## 10. Identifying Causes of Availability Loss

To assess impact, understand events that can render an asset unavailable. Causes may be intentional, accidental, technical failures, or external to the organization.

| Cause Category | Examples |
|---|---|
| Intentional attacks | DDoS, ransomware, sabotage, administrative account takeover |
| Human error | Accidental data deletion, misconfiguration, improper change execution |
| Hardware failure | Disk, server, network device, or power supply failure |
| Software failure | Application bugs, faulty patches, database failures |
| Overload | Traffic exceeding capacity, resource exhaustion, or slow scaling |
| Network and connectivity | Circuit loss, DNS failure, routing issues, or inter-zone link failure |
| Vendors | Cloud, SaaS, data center, or external service outage |
| Physical environment | Fire, flood, power outage, temperature excursion, or site incident |
| People and processes | Lack of skilled staff, missing on-call coverage, or unclear recovery procedures |
| Shared dependencies | Failure in shared identity, storage, monitoring, or power services |

Do not evaluate only causes that have occurred previously. Examine plausible scenarios within the current context and organizational dependencies.

## 11. Writing Availability Risk Scenarios

A clear scenario links cause to consequence. A helpful structure is:

**Threat source or event → vulnerability/condition → asset or service → unavailability state → business impact.**

Example:

> A configuration error during a network update breaks connectivity between the ordering application and the database. Because no tested backup link exists, customers cannot submit orders during peak hours. Orders back up, revenue is delayed, and customer support handles a surge in complaints.

This scenario specifies:

- Event: network configuration change causing connectivity loss.
- Vulnerability: lack of a tested backup link.
- Assets: ordering application and database.
- Availability consequence: service cannot process transactions.
- Impact: order backlog, delayed revenue, and increased support costs.

Avoid writing scenarios merely as "system downtime" or "service may be lost." Specify affected operations, timing, and consequences.

## 12. Evaluating Viability of Alternative Workarounds

Workarounds can reduce impact when primary systems are unavailable, but only if those workarounds are genuinely usable under required conditions.

Workarounds may include:

- Manual processing via paper forms or offline lists.
- Relocating to an alternate site or backup operations center.
- Using redundant infrastructure or another deployment region.
- Switching to an alternate vendor or service channel.
- Degrading non-essential features to preserve MBCO.
- Prioritizing essential customer groups or transactions.

Verify:

- Is the workaround documented and do users know how to activate it?
- Are adequate staff, equipment, data, and access rights available?
- Is capacity sufficient for minimum volume?
- Does the workaround depend on the same failing system or vendor?
- Are there security or error risks during manual processing?
- Has it been exercised and updated after exercises?

A contingency plan existing only on paper does not reduce impact. If manual procedures cannot handle transaction volumes or lack reconciliation mechanisms, actual impact may remain high.

## 13. Examining Dependencies and Cascading Effects

Services are typically built from many components, and a single component may support multiple services. A failure in a shared component can generate widespread impact.

For example, a centralized identity service may serve email, VPN, HR systems, and business applications. If the identity service becomes unavailable, many systems remain technically running yet users cannot sign in.

When assessing, map dependencies and identify:

- Essential technical components.
- External services and vendors.
- Personnel or specialist groups who cannot be immediately replaced.
- Data, keys, certificates, and configuration details required for recovery.
- Circuits, power, facilities, and environmental controls.
- Single points of failure.
- Shared dependencies capable of causing simultaneous disruption.

Avoid assuming two redundant systems are independent if they share power, administrative accounts, networks, or vendors. Concentration risk can defeat multiple redundancy measures.

## 14. Assessing Financial Impact of Disruption

Financial loss can include direct and indirect costs. Choose calculation methods appropriate to operations and avoid double-counting.

| Loss Item | Examples |
|---|---|
| Lost revenue or margin | Transactions unable to execute during disruption |
| Recovery expenses | Staff, specialists, hardware, software, and restoration services |
| Manual processing costs | Overtime, data re-entry, reconciliation, and backlog clearance |
| Customer costs | Support, rebates, refunds, or service credits |
| Contractual costs | Penalties or damages justified under contract terms |
| Third-party costs | Hiring alternative services or emergency support |
| Prolonged costs | Customer churn, delayed deliveries, or post-recovery productivity loss |

Loss can be estimated by disruption duration:

\[
\text{Disruption Loss} \approx
\text{Lost Cost or Contribution Margin Over Time}
+ \text{Response and Recovery Costs}
\]

This is a simplified model. In reality, fixed costs, time-escalating costs, penalty thresholds, or sharp spikes after a deadline may apply. Do not multiply average hourly revenue by total outage hours if orders can be fulfilled later; distinguish delayed revenue from genuinely lost revenue.

## 15. Assessing Impact on Customers, Employees, and Stakeholders

Availability directly affects the ability to fulfill user commitments. Determine who is affected and how critical the service is to them.

Questions to consider:

- Can customers continue using the service via another channel?
- Are transactions, requests, or records lost or requiring re-entry?
- Are some customer groups more vulnerable due to lacking alternatives?
- Can employees continue working using fallback procedures?
- Do partners experience supply chain or transaction-processing disruptions?
- Does the service relate to healthcare, safety, or emergency response?
- Are there response-time or service-delivery commitments to meet?

A scheduling system may not generate huge financial losses during a brief outage, yet if users cannot book medical appointments or access needed health data, impact on them can be severe. Therefore, cost alone must not determine impact levels.

## 16. Building an Availability Impact Rating Scale

Organizations need a consistent rating scale. Each level should include descriptions covering disruption duration, scope, substitutability, business consequences, and obligations.

Illustrative example:

| Level | Impact Description | Reference Indicators |
|---|---|---|
| 1 – Negligible | Very brief outage, few users affected, self-recovering or easy workaround | No significant backlog, no impact on primary objectives |
| 2 – Low | One function or small group affected briefly | Catch-up processing possible, limited costs and complaints |
| 3 – Moderate | A process or unit significantly disrupted | Backlog grows, requiring resource coordination and user notice |
| 4 – High | Critical service or multiple units affected beyond normal operational thresholds | Risk of breaching commitments, lost revenue, or affecting key goals |
| 5 – Critical | Essential service or multiple critical processes inoperable; severe or prolonged consequences | May affect human safety, critical obligations, or organizational viability |

Specific time tiers must be set by the organization based on BIA, MTPD, RTO, SLAs, and applicable requirements. Do not copy another industry's example verbatim across every system.

If using a likelihood × impact matrix, ensure the availability impact scale is defined independently and consistently. An impact level may be governed by the worst consequence among defined criteria rather than averaging, which could obscure severe impacts.

## 17. Distinguishing Disruption Duration from Impact Level

Duration is important but insufficient to determine impact. Context and criticality must be examined.

| Situation | Duration | Potential Impact |
|---|---:|---|
| Internal portal down off-hours | 2 hours | Low if no urgent process depends on it |
| Payment system down during peak hours | 30 minutes | High if transactions have no alternate channel |
| Centralized identity service down | 45 minutes | High if multiple systems prevent login |
| Reporting data warehouse down over weekend | 8 hours | May be low or moderate if no reporting deadline is due |
| Emergency dispatch system unavailable | 10 minutes | May be critical due to human safety impact |

These examples are illustrative. Impact levels must be based on organizational operations, users, timing, and workarounds.

## 18. Linking Impact to RTO, RPO, and Recovery Capability

Impact assessment results help establish recovery requirements. When impact escalates rapidly over time, the organization needs a shorter RTO and higher recovery priority.

Verify objective feasibility:

- Is RTO sufficiently shorter than MTPD to allow time for testing and operational restoration?
- Does RPO match the data loss tolerance of the process?
- Can data and services be restored if primary systems are lost?
- Do staff have sufficient skills and access rights to execute recovery?
- Do vendors have commitments and evidence of capability?
- Do dependencies meet the same recovery timeframe?
- Can MBCO be sustained during full recovery?

Do not set an application RTO without accounting for recovery times of databases, networks, identity, encryption keys, and dependent services. End-to-end recovery time is governed by the slowest component or unready dependency.

## 19. Assessing Controls That Reduce Availability Impact

Some controls primarily reduce likelihood; others reduce impact or outage duration. When assessing impact, identify which aspect a control affects.

| Control | How It Can Reduce Availability Impact | Verification Required |
|---|---|---|
| Infrastructure redundancy | Fails over service to alternate components on failure | Independence, failover capability, and test results |
| Backup and recovery | Restores data after loss or encryption | Scope, integrity, restore time, and testing |
| Monitoring and alerting | Enables early detection and shortens handling time | Coverage, on-call staffing, and response times |
| Business continuity plan | Maintains minimum operations when primary systems halt | Capacity, staffing, data, and exercises |
| Network segmentation | Limits incident spread to other services | Boundaries, rules, and testing |
| Change management | Reduces errors from uncontrolled changes | Approvals, testing, deployment, and rollback |
| Vendor contracts | Establishes support and recovery mechanisms | SLAs, accountability, reporting, and enforceability |
| Incident exercises | Improves coordination and shortens recovery time | Exercise results and corrective actions |

Do not automatically lower impact solely because a control exists. Verify the control is deployed, operates across the full scope, and achieves results under realistic conditions. If a control only lowers probability without changing consequences when the event occurs, impact may remain unchanged even as overall risk drops.

## 20. Assessing Concentration Risk and Simultaneous Incidents

Availability can be affected by shared dependencies. Many seemingly independent services may rely on the same cloud provider, geographic region, DNS system, identity service, or network circuit.

When assessing, examine:

- How many services share a single component?
- Do shared components have genuinely independent redundancy zones?
- Would an outage at one vendor affect multiple processes simultaneously?
- Are power, network, and backup sites separated?
- Could a wide-area incident exceed internal recovery capacity?
- Do workarounds depend on the same vendor?

For example, an organization deploys an application across two regions, yet both rely on a central identity service and network configuration. When the identity service fails, both regions may stop serving users. Multi-region architecture therefore does not automatically equal high end-to-end availability.

Correlated risks and simultaneous multi-incident scenarios must be evaluated, especially when essential services share a common dependency.

## 21. Practical Example: Availability Impact of a Payment System

A retail business uses an online payment system to process website and mobile app transactions. The system depends on a cloud platform, transaction database, identity service, DNS, and a partner payment gateway.

**Step 1 – Identify operations:** customers need to pay to complete orders; operations needs to look up transactions and reconcile.

**Step 2 – Define scenario:** a network outage in the deployment region prevents the application from connecting to the database during peak hours.

**Step 3 – Define scope:** both website and app are affected; support staff cannot view certain transactions; in-store channels may still function.

**Step 4 – Time-based analysis:** initially, orders stall; subsequently, abandoned checkouts and complaints climb; if disruption exceeds tolerance time, the business may lose revenue and breach service commitments.

**Step 5 – Review workarounds:** fail over to a backup region, process via alternate channels, or queue requests temporarily. Verify these options do not share the failing component.

**Step 6 – Define objectives:** BIA establishes MTPD, RTO, RPO, and MBCO suited to peak hours and reconciliation capability.

**Step 7 – Rate impact:** apply internal criteria across duration, scope, customers, financials, and contractual commitments. Escalate to governance leadership if thresholds are exceeded.

**Step 8 – Preserve evidence:** BIA records, dependency diagrams, monitoring reports, failover exercise results, restore test results, and affected transaction data.

This example demonstrates how the same technical failure can create varying impact levels depending on timing, scope, and substitutability.

## 22. Practical Example: Availability Impact of a Clinical Care System

A healthcare facility uses electronic health record (EHR), scheduling, laboratory, and e-prescribing systems. These systems help clinicians and medical staff access information for patient care.

If the EHR system becomes unavailable, impacts may include:

- Staff cannot view medical history, allergies, or lab results.
- Intake and treatment workflows slow down.
- Transition to paper records or downtime procedures becomes necessary.
- Higher risk of transcription errors during data re-entry.
- Difficulty coordinating across departments and facilities.
- Potential patient safety impact if critical information is unavailable when needed.

The assessment must identify which functional groups recover first, which information must remain available offline, which emergency protocols activate, and who holds authority to switch to downtime procedures. Impact on patient safety must be assessed separately rather than merely converted to cost or downtime hours.

Downtime procedures must be exercised with actual staff. If paper forms are outdated or lack post-recovery catch-up entry and reconciliation workflows, the workaround itself may introduce data integrity risks.

## 23. Evidence to Collect When Assessing Availability Impact

For conclusions to be well-founded, assessors need to collect evidence on operations, dependencies, consequences, and recovery capability.

| Evidence Category | Examples | Purpose |
|---|---|---|
| BIA and service classification | BIA records, critical service catalog | Identify operations and criticality |
| Dependency diagrams | Architecture, data flows, vendor lists | Identify failure points and dependencies |
| Operational data | Monitoring logs, incidents, downtime records | Determine disruption frequency and duration |
| Business data | Affected transactions, backlogs, revenue, or requests | Estimate actual consequences |
| SLAs and contracts | Availability, support, and recovery commitments | Identify obligations and service thresholds |
| Continuity plans | BCP, DR plan, runbooks, and workarounds | Identify sustainment and recovery methods |
| Exercise results | Minutes, actual timings, issues found | Verify execution feasibility |
| Backup records | Job reports, restore tests, actual RPO | Assess data recovery capability |
| Change records | Approvals, testing, rollbacks, post-change incidents | Identify change-driven risks |
| Vendor reports | Service incidents, RCAs, SLA reports | Assess external dependencies |

Evidence must record source, timestamp, scope, and responsible party. An aggregate uptime report may fail to reflect user experience or business functionality. Cross-check against failed transactions, support tickets, and feedback from consuming business units.

## 24. Metrics for Monitoring Availability

Metrics help organizations spot trends and verify readiness. Select metrics suited to the service and business objectives.

| Metric | Meaning | Notes |
|---|---|---|
| Uptime/downtime | Duration the service operates or is down | Calculation rules and measurement scope must be clearly defined |
| Availability percentage | Percentage of time the service is available in a period | Does not fully reflect performance or transaction quality |
| MTTR (Mean Time to Restore/Repair) | Average time to restore or repair per organizational definition | Distinguish detection, handling, and restoration time |
| MTTD (Mean Time to Detect) | Average time to detect an incident | Slow detection prolongs impact |
| Incident count and duration | Frequency and length of disruptions | Categorize by severity and root cause |
| Transaction success rate | Reflects ability to complete business functions | Detects degradation even while systems appear "up" |
| Actual RTO/RPO | Actual performance compared to recovery targets | Must be tested and conditions recorded |
| Backlog recovery time | Time to clear accumulated work post-restoration | Assesses when operations truly return to normal |

Availability percentage is typically calculated as:

\[
\text{Availability (\%)} =
\frac{\text{Service Available Time}}
{\text{Total Measurement Time}}
\times 100
\]

Organizations must define planned maintenance windows, exclusions, measurement points, and handling of partial degradation. A service with high uptime percentage can still cause severe impact if failures occur at critical moments or transactions fail to complete.

Do not optimize technical metrics while neglecting user experience and business outcomes. Transaction success rate, response latency, and backlog size can reflect user-perceived availability far better than a single server measurement.

## 25. Availability Impact Assessment Process

A practical process can be implemented as follows:

1. Identify the service, assets, and objectives to assess.
2. Identify dependent business processes and users.
3. Map components, vendors, and dependencies.
4. Build scenarios for loss or degradation of availability.
5. Determine potentially affected scope and timing.
6. Analyze consequences by disruption duration.
7. Examine financial, customer, contractual, legal, safety, and reputational dimensions.
8. Establish MTPD, RTO, RPO, and MBCO based on BIA.
9. Evaluate workarounds and recovery capability.
10. Apply the approved impact rating scale.
11. Verify evidence, assumptions, and limitations.
12. Document results, owners, actions, and review schedule.

~~~mermaid
flowchart TD
    A[Identify service and objectives] --> B[Map processes and dependencies]
    B --> C[Write availability loss scenarios]
    C --> D[Assess scope and timing]
    D --> E[Analyze consequences across dimensions]
    E --> F[Define MTPD, RTO, RPO, and MBCO]
    F --> G[Evaluate workarounds and recovery]
    G --> H[Apply impact scale]
    H --> I[Verify evidence and assumptions]
    I --> J[Record, report, and review]
~~~

The process requires participation from business owners, system owners, operations, information security, business continuity management, and vendors where relevant. Technical assessors must not decide business impact ratings unilaterally without process owner confirmation.

## 26. Common Mistakes

- Assessing availability solely via server uptime.
- Treating all disruptions of equal duration as having equal impact.
- Failing to identify dependent business processes and users.
- Overlooking peak periods, seasonality, and critical deadlines.
- Failing to map foundational services and vendors.
- Assuming standby systems are independent despite shared components.
- Treating a written DR plan as sufficient proof of recoverability.
- Setting RTO/RPO without grounding in BIA and realistic capability.
- Calculating only lost revenue while ignoring human safety, contracts, and obligations.
- Neglecting backlogs and the time needed to return operations to normal.
- Lowering impact purely on the basis of untested documented controls.
- Substituting technical metrics for business outcomes.
- Failing to update assessments after architectural, vendor, or process changes.

## 27. Self-Review Checklist for Availability Impact Assessment

| Question | Suggested Evidence or Action |
|---|---|
| Have the service and business processes been identified? | Service catalog and BIA records |
| Are users and affected scope clear? | User groups, units, regions, and transaction volumes |
| Are availability loss scenarios specific? | Event, vulnerability, asset, and consequences |
| Have partial degradation and performance been considered? | SLIs, transaction success rate, and response times |
| Has time-based impact been analyzed? | Impact curve and business milestones |
| Have dependencies and single points of failure been identified? | Architecture diagrams, vendors, and shared services |
| Are MTPD, RTO, RPO, and MBCO grounded? | BIA, business requirements, and test results |
| Are workarounds practically usable? | Exercises, capacity, and operational evidence |
| Have financial and non-financial impacts been examined? | Loss data, customer, contractual, and safety records |
| Is the impact scale applied consistently? | Approved criteria and matrix |
| Have controls been verified? | Failover, recovery, and monitoring results |
| Is evidence sufficient and traceable? | Logs, tickets, reports, BIA records, and reviewers |
| Are reassessment triggers defined? | Changes, incidents, exercises, or obligation updates |

## 28. Learning Outcomes Self-Check

Upon completing this lesson, learners should be able to:

1. Explain availability and distinguish availability impact from confidentiality and integrity.
2. Identify dependent processes, services, assets, and users.
3. Recognize forms of availability loss or degradation.
4. Analyze consequences across time, scope, and business dimensions.
5. Use BIA to determine criticality and recovery requirements.
6. Distinguish MTPD, RTO, RPO, and MBCO.
7. Assess workarounds, dependencies, and concentration risks.
8. Build an availability impact scale with clear criteria.
9. Use operational data and evidence to support assessments.
10. Link impact findings to risk treatment priorities and business continuity plans.

Availability impact assessment helps organizations understand the real consequences when information or services cannot be used on time. When results are tied to business processes, tolerance times, dependencies, and recovery capabilities, the organization can prioritize services, set realistic recovery targets, and allocate resources according to verified impact levels.
