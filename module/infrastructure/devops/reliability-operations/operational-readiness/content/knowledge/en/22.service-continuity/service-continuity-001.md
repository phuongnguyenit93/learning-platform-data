# Selecting Major Disruption Scenarios Requiring Service Continuity Plans

It is impossible to prepare a service continuity plan for every imaginable incident. A service may encounter application bugs, database loss, cloud region outages, network disconnections, misconfigurations, loss of key personnel, or provider incidents. Each scenario has a different probability, blast radius, duration, and recovery approach. If an organization selects the wrong scenarios to prepare for, it may invest heavily in a low-impact situation while overlooking a single point of failure that can halt core business flows.

**Business Continuity (BC)** is the ability to continue delivering products or services at a defined level when a disruption occurs. **Disaster Recovery (DR)** focuses on restoring systems, data, and infrastructure after a disaster or severe incident. A service continuity plan must combine a business perspective with technical dependencies: defining which services must continue, under what conditions, for how long, and with what resources.

Scenario selection should be based on Business Impact Analysis (BIA), risk assessments, dependency maps, RTO/RPO targets, contractual obligations, and the practical capabilities of the operations team. The output must be a prioritized list of scenarios with rationale, owners, continuity strategies, activation triggers, and exercise evidence. In an Operational Readiness Review (ORR), the team needs to demonstrate that the highest-impact disruptions have been identified and have feasible plans.

## 1. Distinguishing Routine Incidents from Major Disruptions

Not every alert or incident requires activating a business continuity plan. A single isolated failure can be handled through standard operational runbooks. A major disruption typically exhibits one or more of the following characteristics:

- A critical service or business flow cannot meet minimum objectives.
- Expected recovery time exceeds the threshold the organization can tolerate.
- Multiple components or regions are affected simultaneously.
- Normal operational resources are insufficient to handle the situation.
- Standard recovery procedures are unavailable.
- There is a risk of data loss, obligation breaches, or safety impacts.
- It is necessary to switch to an alternative site, provider, platform, or process.

For example, a pod restarting and self-healing within a few minutes is usually a routine operational incident. Losing an entire region, leaving APIs, databases, and message brokers unavailable for hours, may be a DR scenario. Losing access to a cloud account due to an identity outage may require a dedicated continuity plan even while the underlying infrastructure is still running.

Classification thresholds must be defined by impact and service objectives, not merely by severity labels. A P1 may activate incident command without necessarily requiring a DR failover. Conversely, an incident being handled at P2 may require activating continuity if the projected recovery time exceeds the RTO.

## 2. Starting from Critical Services and Business Activities

Select scenarios by starting from what the organization needs to sustain, then tracing back to supporting systems. Do not start from a list of technologies and merely ask, “what if the database fails?”.

For each service or business activity, identify:

- Dependent users, customers, or internal units.
- The most critical functions and transactions.
- Tolerable downtime when a function is unavailable.
- Acceptable data loss or data that must be re-entered.
- Minimum workload volume that must be maintained.
- Peak load periods, batch windows, settlement, or book-closing periods.
- Manual procedures or alternative channels that can be used.
- Consequences if the service stops for an hour, a day, or longer.

A single service has multiple functions with different criticality levels. For example, an e-commerce platform may need to maintain login, product browsing, and order placement; analytics reporting or recommendations can be temporarily paused. The continuity plan should specify the minimum service level rather than assuming every function must operate at full capacity.

## 3. Using Business Impact Analysis

A BIA evaluates the consequences of an operational disruption over time and helps determine recovery priorities. The BIA should be conducted together with the business owner, service owner, operations, security, data owner, and relevant teams.

A basic BIA examines:

1. Which activity or service is disrupted.
2. Which customer segments and business processes are affected.
3. Financial, legal, contractual, reputational, and safety impacts.
4. When the impact begins to become severe.
5. Maximum tolerable disruption duration.
6. Data or transactions that may be lost and their recoverability.
7. Dependencies that must recover before or at the same time.
8. Required resources and workarounds.

Impact can vary over time. A reporting system may tolerate a few hours of disruption but cannot miss month-end reporting. A payment system may tolerate low traffic at night but cannot stop during peak business hours. Therefore, a BIA must specify time windows and business conditions, not just a single Critical/High label.

### Example Time-Based Impact Matrix

| Disruption Duration | Impacts to Consider |
|---|---|
| 0–30 minutes | Transactions slow down, queues grow, users may retry |
| 30 minutes–2 hours | Customers begin switching to other channels; SLAs or SLOs may be threatened |
| 2–8 hours | Manual operational processes become overloaded; transaction backlog and costs increase |
| 8–24 hours | Business cycles, settlement, or reporting obligations may be missed |
| Over 24 hours | Contractual, legal, financial consequences, or customer churn may occur |

The durations in this table are illustrative only. The business owner must determine thresholds based on actual operations and committed requirements.

## 4. Defining RTO, RPO, and Minimum Service Levels

Recovery objectives are critical inputs for evaluating scenarios:

- **RTO (Recovery Time Objective):** the target duration for recovering an activity or service after a disruption.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a time interval of data.
- **MBCO (Minimum Business Continuity Objective):** the minimum operational level that must be maintained during a disruption.
- **MTPD/MAO (Maximum Tolerable Period of Disruption / Maximum Acceptable Outage):** the maximum disruption period an organization can endure before consequences become unacceptable.

RTO should not exceed MTPD. If RTO equals or approaches MTPD, the plan leaves very little margin for detection, activation, and recovery. Time must be reserved for decision-making, switching over, verification, and backlog processing.

RPO must align with data protection capabilities. If the business cannot accept losing confirmed transactions, daily backups may be insufficient; replication, transaction log shipping, or another recording mechanism is required.

| Objective | Question to Answer | Evidence |
|---|---|---|
| RTO | How quickly must it be recovered? | BIA, contracts, DR test results |
| RPO | How much data can be lost at most? | Backup/replication design and restore tests |
| MBCO | Which minimum functions must continue? | Business process map and degraded-mode tests |
| MTPD/MAO | How long a disruption becomes unacceptable? | Business impact assessment |

Do not assign a single generic RTO/RPO to all components. Service objectives need to be decomposed down to databases, identity, network, queues, storage, DNS, and essential dependencies. If a dependency has a longer RTO than the service, that may represent a continuity gap.

## 5. Building a Catalog of Disruptions and Failure Scenarios

After the BIA, compile a list of situations that could cause the service to miss its MBCO or exceed its RTO/RPO. Scenarios should be described as cause-and-effect chains rather than a generic label like “cloud outage”.

A good scenario states:

- Triggering factor or initiating event.
- Affected components and blast radius.
- Failure mode and how the failure propagates.
- Degraded business functions.
- Duration or prolonging conditions.
- Existing preventive controls.
- Detection capability and detection time.
- Continuity strategy or workaround.
- Activation conditions and exit criteria.

A more concrete example:

> The primary region loses connectivity to the control plane and database writer for a duration projected to exceed RTO. The ordering API cannot write new transactions; the read replica in the recovery region has a 30-second lag. The team must verify consistency, fence the old writer, and verify recovery region capacity before shifting traffic.

This description highlights the actual problems to solve: not merely “region outage”, but also data state, write authority, and capacity to absorb load.

## 6. Common Categories of Major Disruption Scenarios

Not every organization needs to prepare for all the scenarios below. This list serves as a completeness check; select situations with appropriate impact and risk levels.

### 6.1. Region or Zone Loss

Causes may include a cloud region outage, wide-area network failure, power outage, control plane failure, or facility incident.

Consider:

- Are workloads, databases, and storage replicated in another zone/region?
- Do DNS, routing, identity, and secrets work in the standby zone/region?
- Are quotas and capacity sufficient to absorb the load?
- What are the replication lag and consistency guarantees?
- Who has authority to promote the writer and fence the old zone/region?
- When and how will failback be executed?

### 6.2. Database Loss or Data Corruption

Scenarios may include database unavailability, corruption, accidental deletion, schema errors, or faulty replication.

Consider independent backups, point-in-time recovery, transaction logs, integrity checks, restoration order, and replay capability. If backups reside in the same compromised account or region, those backups may no longer be trustworthy.

### 6.3. Network, DNS, or Identity Disruptions

Losing DNS, certificates, the identity provider, routing, or private network connectivity can render many services unreachable even while compute continues running.

Consider emergency administrative access paths, DNS TTLs, certificate renewal, break-glass identities, dependency caching, and methods to verify access permissions.

### 6.4. Cyber Incidents or Credential Compromise

Ransomware, exposed tokens, compromised administrative privileges, or malware may force the organization to isolate systems, revoke credentials, and recover from clean copies.

Consider evidence preservation, incident command, clean recovery environments, key rotation, access revocation, and trust conditions before reconnecting.

### 6.5. Critical Provider or Dependency Outages

Examples include a payment gateway, SaaS identity, cloud storage, CDN, email provider, or external data service.

Consider provider SLAs/support hours, workarounds, fallbacks, queueing, data reconciliation, and single-provider dependency risk.

### 6.6. Loss of Personnel or Operating Locations

An office incident, on-call team connectivity loss, lack of authorized personnel, or unavailable specialists can delay recovery even when infrastructure is still running.

Consider backup rosters, remote access, runbook documentation, alternate authorization delegation, vendor support, and cross-region handovers.

### 6.7. Faulty Releases or Widespread Configuration Changes

A bad release or misconfiguration can affect multiple regions, tenants, or schemas. Canary deployments, rollout halts, rollback/roll-forward plans, compatibility plans, and change-freeze capabilities are needed.

### 6.8. Power, Facility, or Physical Infrastructure Loss

For self-managed or hybrid systems, consider UPS, generators, cooling, connectivity, hardware replacement, spare capacity, and physical site access.

### 6.9. Capacity or Storage Exhaustion

Traffic spikes, backlogs, exhausted quotas, full disks, or cost limits can halt a service. Load shedding, admission control, capacity reserves, retention policies, and quota increase plans are needed.

## 7. Analyzing Causes, Failure Modes, and Dependencies

A single event can trigger multiple failure modes. For example, losing a region can cascade into:

- APIs unable to connect to the database.
- Identity endpoints in that region unable to issue tokens.
- Queues unable to accept new messages.
- DNS records still pointing to old endpoints.
- Monitoring deployed in the same region unable to send alerts.
- DR automation lacking permissions to access the standby account.

Therefore, dependency maps and failure mode analysis must be used to examine both direct causes and cascading effects.

For each component, ask:

- What function does it provide to the service?
- If it is lost, which functions are affected?
- Is there true redundancy, or merely multiple instances within the same failure domain?
- Is failover automatic, or does it require a manual decision?
- Does the standby component depend on the same identity, network, or control plane?
- Can it be recovered independently if the primary account is compromised?

Do not treat two replicas in the same availability zone as protection against a zone outage. Do not treat backups in the same account as protection against account takeover if an actor can also delete the backups.

## 8. Selecting Scenarios by Probability and Impact

It is impossible to eliminate all risk. Prioritize by likelihood and consequence while paying attention to low-probability, high-impact scenarios.

A reference matrix:

| Likelihood | Low Impact | Medium Impact | High Impact | Severe Impact |
|---|---|---|---|---|
| Rare | Monitor | Monitor | Prepare plan | Deep analysis and exercise |
| Possible | Monitor | Mitigate | Prepare and test | High priority |
| Likely | Operational control | Prioritize remediation | High priority | Mandatory plan |
| Very Likely | Automate | High priority | Mandatory plan | Plan and continuous monitoring |

A matrix does not replace expert judgment. If an impact could cause injury, unrecoverable data loss, legal violations, or core operational shutdown, the organization may require a plan even when probability is low.

Also evaluate:

- How fast an incident can spread.
- Ability to detect before impact becomes severe.
- Level of uncertainty in recovery time.
- Shared dependency on the same failure domain.
- Likelihood of multiple simultaneous incidents.
- Effectiveness of current controls.

## 9. Avoiding Missed Risks from False Assumptions

Continuity plans often fail because they assume an unproven capability:

- “The standby region is always ready” without checking quotas or credentials.
- “Backups can be restored” without ever testing a restore on real data.
- “DNS will switch quickly” without checking TTLs, resolver caches, or certificates.
- “The provider will respond immediately” when the contract only covers business hours.
- “Someone knows how to run the commands” when that person is not in the on-call rotation.
- “Failover is automatic” when both zones/regions could become writers simultaneously.
- “The queue can be replayed” when event retention is not long enough.

Every critical assumption needs an owner and a verification method. If there is no evidence yet, record it as an assumption or gap—not as a ready capability.

## 10. Evaluating Minimum Service Continuity Capability

After identifying scenarios, decide which functions continue and which can be paused.

Example for an e-commerce platform:

| Function | Priority During Disruption | Options to Consider |
|---|---|---|
| Login and authentication | High | Standby identity or controlled session policy |
| Product browsing | Medium/High | Read-only cache with freshness limits |
| Order creation | High | Keep write flow if database is consistent; otherwise show clear temporary pause notice |
| Payment | Very High | Continue only if transaction state can be verified and idempotency is guaranteed |
| Product recommendations | Low | Disable feature or use cached results |
| Internal reporting | Low/Medium | Defer batch jobs and catch up after recovery |

The MBCO must be confirmed by the business owner. Engineering should not unilaterally decide to drop a function that customers or contracts consider essential.

## 11. Building Continuity Strategies for Each Scenario

After prioritization, define an appropriate strategy:

- **Redundancy:** maintain standby components in a different failure domain.
- **Failover:** shift workloads or traffic to an alternate component.
- **Backup and restore:** recover data/systems from copies.
- **Degraded operation:** continue a minimal set of functions.
- **Manual workaround:** shift part of the process to controlled manual operations.
- **Alternative provider/site:** use another provider or physical location.
- **Queue and replay:** hold work for reprocessing after dependencies recover.
- **Isolation:** isolate a compromised or malfunctioning component.

Each strategy has costs and limits. Active-active can reduce failover time but increases consistency and operational complexity. Backup/restore may be cheaper but requires longer recovery time and data verification. Manual workarounds can sustain partial operations but are unsuitable for high volumes or sensitive data.

Do not select a strategy solely based on available technology. Compare implementation costs, operational costs, staffing capabilities, RTO/RPO, risks, and exercise results.

## 12. Verifying Strategy Feasibility Against RTO/RPO

Actual RTO is not just the time to run a failover command. Include:

1. Time to detect and confirm the incident.
2. Time to decide to activate continuity/DR.
3. Time to prepare infrastructure or a clean environment.
4. Time to restore data and configuration.
5. Time to shift traffic or users.
6. Time to verify integrity and business flows.
7. Time to drain backlogs and pending transactions.

Actual RPO must account for replication lag, backup timing, the last transaction log, commit determination capability, and data stored outside the primary database.

For example, a database may restore in 45 minutes, but DNS, certificates, secrets, and application warm-up require another 40 minutes. If the RTO is 60 minutes, the current design does not meet the target even though database restore time looks good.

Exercise results must record actual measured times, not just estimated times in documentation. If targets are not met, adjust the architecture, processes, or commitments.

## 13. Scenarios Requiring Concurrent or Cascading Handling

Some disruptions can occur simultaneously or trigger one another:

- Region outage combined with identity/control plane loss.
- Ransomware damaging both production and online backups.
- Provider outage increasing retries, overloading internal queues and databases.
- Network loss causing workers to miss heartbeats while continuing to write.
- Bad release occurring while a region is operating in failover mode.

Do not exercise only individual components in isolation if real-world failure modes interact. Select several combined high-impact scenarios to test dependencies and control authority.

However, do not design scenarios so complex that learning objectives become impossible to determine. Each exercise should have clear assumptions, scope, stop conditions, and success criteria.

## 14. Defining Plan Activation Triggers

Scenarios must have triggers or conditions so operators know when to escalate from normal incident handling to continuity/DR.

Triggers may be based on:

- Projected recovery time exceeding RTO.
- A failure domain unable to recover within the allowed window.
- Risk of ongoing destruction of data or backups.
- Multiple critical services losing availability simultaneously.
- Provider confirming a wide-area outage with an ETA exceeding the threshold.
- Loss of access or control plane preventing normal operations from continuing.
- Need to switch to an alternate site, region, or process.

Do not rely solely on a single automated alert to trigger destructive failover or writer promotion without a state-verification mechanism. Automated triggers may open workflows, notify decision-makers, or run pre-approved safe actions; operations carrying split-brain risk require dedicated guardrails.

The plan must specify who has authority to activate, who can halt or abort, how to communicate, and how to record decisions.

## 15. Determining Dependencies and Recovery Order

Recovery order must be based on the dependency graph. A service may fail to operate even after the application starts if identity, DNS, secrets, databases, or message brokers are not ready.

An illustrative reference order:

1. Administrative capabilities and emergency access.
2. Network, DNS, routing, and certificates.
3. Identity, secret management, and key services.
4. Storage, databases, and message brokers.
5. Platform/runtime and service discovery.
6. Foundational applications and core APIs.
7. Workers, integrations, and batch jobs.
8. Customer-facing workflows and traffic.
9. Reconciliation, backlog processing, and reporting.

Actual order depends on the architecture. Some systems require identity before network policies; some platforms have circular dependencies. Explicitly document the dependency graph and test recovery from a total-loss state, not merely restarting individual services.

## 16. Reviewing Required Capabilities and Resources

A plan is only feasible if sufficient resources exist:

- Decision-makers and executors.
- Database, network, security, cloud, and application skills.
- Break-glass accounts and access devices.
- Standby infrastructure, quotas, licenses, and capacity.
- Backups, keys, certificates, and configurations.
- Vendor contracts and escalation channels.
- Alternate working locations or facilities.
- Runbooks, contact trees, and out-of-band contact information.

If an incident disrupts SSO or internal email, the team still needs emergency communication and access methods. If the DR region uses the same identity provider or same account as production, an identity outage can render both unmanageable.

Resources must be checked periodically. Untested break-glass accounts, expired certificates, or outdated vendor contacts all degrade the ability to execute the plan.

## 17. Separating Scenarios by Scope and Level of Detail

Do not create a single massive document covering every failure mode. Organize into three tiers:

- **Scenario family:** a group of situations such as region outage, data corruption, cyber incident, or provider outage.
- **Specific scenario:** a situation with specific scope, triggers, and objectives.
- **Runbook/playbook:** concrete steps for execution, verification, decisions, and recovery.

Example:

| Scenario Family | Specific Scenario | Playbook |
|---|---|---|
| Infrastructure | Loss of primary region | Regional failover |
| Data | Database corruption | Point-in-time restore and reconciliation |
| Cyber | Cloud credential compromise | Break-glass, revoke, clean recovery |
| Provider | Payment gateway outage | Queue pending transactions and provider escalation |
| Workforce | Primary on-call unavailable | Backup rotation and incident handover |

Each scenario must link to relevant runbooks and owners. When a playbook changes, the scenario register must be updated so it does not point to outdated instructions.

## 18. Scoring and Prioritizing Scenarios

A scoring model can be used to compare scenarios. A reference model:

| Criterion | Question |
|---|---|
| Business impact | How severe are the financial, customer, legal, and operational impacts? |
| Likelihood | How frequently could the scenario occur? |
| Recovery gap | Do current capabilities meet RTO/RPO/MBCO? |
| Blast radius | How many services, regions, tenants, or dependencies are affected? |
| Detectability | Is it easy to detect early? |
| Dependency concentration | Does it depend on a single account, provider, region, or team? |
| Control effectiveness | Have existing controls been tested and proven? |
| Uncertainty | How much uncertainty exists regarding state and recovery time? |

Each criterion can be scored on a scale with weights agreed upon by the organization. Do not treat the total score as an automated decision. Scenarios with severe legal or safety impacts may require priority even with a low likelihood score.

Outputs should be grouped into:

- **Must plan:** requires a plan and exercise before production or before critical business milestones.
- **Plan next:** has an owner, deadline, and temporary mitigations.
- **Monitor/accept:** risk accepted with an expiration date and approver.
- **Out of scope with rationale:** excluded from scope with justification and re-review conditions.

Do not let low-scoring scenarios automatically drop off the risk register if their potential impact is very high.

## 19. Example Scenario Register

A scenario catalog can be managed using a table:

| ID | Scenario | Primary Impact | Objective | Priority |
|---|---|---|---|---|
| SC-01 | Loss of primary region | Transactional API stops writing | RTO 60 min, RPO 5 min | Must plan |
| SC-02 | Database corruption | Order data untrusted | RTO 4 hours, RPO 15 min | Must plan |
| SC-03 | Payment provider outage | Pending transactions rise | Maintain safe state and reconcile | Must plan |
| SC-04 | Cloud identity compromise | Loss of admin access and unauthorized access risk | Isolate, restore trusted permissions | Must plan |
| SC-05 | Reporting warehouse outage | Internal reporting delayed | Recover by next business day | Plan next |

The targets in this example are illustrative assumptions, not general recommendations. The Service Owner and Business Owner must confirm targets based on the BIA, contracts, and technical capabilities.

## 20. Exercising to Verify Scenario Feasibility

A scenario existing only on paper does not prove the organization can sustain the service. Testing should match the level of risk and control capability:

- **Tabletop exercise:** discuss roles, decisions, communications, and sequence.
- **Walkthrough:** step through the runbook, verifying preconditions and evidence.
- **Technical simulation:** simulate failures in a test or staging environment.
- **Game day:** inject bounded failures to test response and recovery capability.
- **Failover/restore test:** execute actual region switching or data restoration within a controlled scope.

Each exercise needs objectives, scope, a facilitator, stop conditions, success criteria, and a remediation plan if the test exceeds boundaries.

Do not perform destructive testing in production just to prove DR without approvals, guardrails, and a rollback plan. Use representative environments, shadow traffic, or bounded chaos experiments.

## 21. Measuring Exercise Results and Updating Plans

After an exercise, record:

- Detection and confirmation time.
- Time to decide activation.
- Switchover or recovery duration.
- Actual RPO and missing data.
- Minimum service level achieved.
- Unavailable dependencies.
- Commands, permissions, or accounts that failed to work.
- Ambiguities in the runbook.
- Handover and communication times.
- Results compared against RTO/RPO/MBCO.

Each finding needs an owner, severity, deadline, and closure evidence. If a test misses RTO, decide whether to reduce recovery time, change the architecture, adjust targets upon approval, or accept the risk.

Do not alter exercise metrics to make the plan appear compliant. Actual results are inputs for improvement.

## 22. Managing Changes That Invalidate Scenarios

Continuity scenarios can become outdated when:

- Switching cloud providers or regions.
- Adding new databases, queues, or dependencies.
- Changing identity, network, or secret management.
- Changing RTO/RPO or SLAs.
- Expanding to new tenants, countries, or workloads.
- Changing providers or support contracts.
- Reorganizing teams, on-call rotations, or access permissions.
- Changing business processes and minimum service levels.

Every significant change should trigger a review of the scenario register and runbooks. Do not wait for an annual review if a critical dependency has just changed.

Assign an owner and a next review date to each scenario. Scenarios without owners typically go un-updated as the system evolves.

## 23. Common Mistakes When Selecting Scenarios

- **Planning only for server loss:** ignoring identity, DNS, providers, data, and personnel.
- **Selecting by technology instead of business:** having DR for a database without knowing which flows need to recover first.
- **Lumping everything into a single “disaster” scenario:** lacking specific triggers, scope, and concrete actions.
- **Evaluating likelihood while ignoring impact:** leaving rare but severe scenarios unprepared.
- **Ignoring shared dependencies:** two standby regions still depending on the same identity or control plane.
- **Setting RTO/RPO without evidence:** targets that do not match actual restore capabilities.
- **Failing to define MBCO:** the engineering team does not know which functions must continue.
- **Testing backups only, not restores:** failing to prove that data and applications can actually operate.
- **Not checking standby region capacity:** failover overloads the receiving region.
- **Ignoring vendors and personnel:** lacking people or provider support when needed.
- **Missing activation triggers:** delaying the switch to continuity even as RTO is about to be breached.
- **Not reviewing after architectural changes:** runbooks pointing to outdated resources or permissions.

## 24. Bringing Scenario Selection into Operational Readiness Review

The ORR must verify that the scenario catalog reflects the actual risks of the service, is prioritized, and has validated plans.

| Review Domain | Questions to Answer | Appropriate Evidence |
|---|---|---|
| Business impact | Which activities are critical and how does impact grow over time? | BIA, process map, and impact matrix |
| Objectives | Have RTO, RPO, MBCO, and MTPD been agreed upon? | Business approval and service objectives |
| Scenario coverage | Have major failure domains been considered? | Scenario register and risk assessment |
| Dependencies | Are there common points of failure between primary and recovery environments? | Dependency map, account/region topology |
| Strategy | Does each scenario have a feasible continuity strategy? | BCP/DR strategy and cost/capacity analysis |
| Triggers | Who activates and under what conditions? | Activation criteria, authority matrix, and contact tree |
| Recovery order | Is the dependency recovery order clear? | Recovery sequence and architecture diagram |
| Resources | Are personnel, permissions, vendors, and capacity available? | On-call roster, break-glass test, and provider contracts |
| Evidence | Have backup, restore, failover, and data integrity been tested? | Exercise reports and measured RTO/RPO |
| Minimum service | Which functions continue in degraded mode? | MBCO, feature policy, and business sign-off |
| Governance | Do scenarios have owners, review dates, and change triggers? | Scenario register and review history |

Before the review session, the Service Owner should prepare the BIA, dependency map, prioritized scenario list, RTO/RPO/MBCO, recovery strategy, triggers, contact tree, and latest exercise results. For Must-plan scenarios, appropriate technical evidence or exercise records are required—not just a description in a document.

If high-impact scenarios remain untested, the ORR must record the residual risk, temporary mitigations, owner, deadline, and authorized risk acceptor. Do not conclude a service is continuity-ready merely because a DR document exists.

## 25. Checklist for Selecting Major Disruption Scenarios

1. Services and business activities requiring continuity have been identified.
2. BIA describes impact over time, customers, and obligations.
3. RTO, RPO, MBCO, and MTPD/MAO have been confirmed by the business owner.
4. Scenario register covers critical failure domains.
5. Each scenario has a specific cause, scope, failure mode, and consequence.
6. Dependency map includes identity, DNS, network, data, queues, providers, and control plane.
7. Concurrent incidents and shared dependencies have been considered.
8. Scenarios are prioritized by impact, likelihood, recovery gap, and uncertainty.
9. Each Must-plan scenario has a continuity strategy and runbook.
10. Triggers, activation authority, escalation, and communication are clear.
11. Recovery order and minimum service levels are defined.
12. Resources, capacity, emergency credentials, and vendor support have been checked.
13. RTO/RPO are measured through appropriate restore/failover tests.
14. Exercises and safe stop criteria are in place.
15. Findings have owners, deadlines, and closure evidence.
16. Architectural, SLA, or organizational changes trigger scenario reviews.
17. Residual risks have an acceptor and a re-review date.

Selecting the right major disruption scenarios helps the organization focus resources on situations that could push a service beyond its tolerance limit. When selection starts from business impact, is checked against dependencies and RTO/RPO, and is verified through exercises, the service continuity plan becomes an executable and measurable capability before production faces an incident.
