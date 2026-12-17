# Tolerance for disruption

## Learning objectives

After this lesson, learners can:

- Explain disruption tolerance and its role in organizational resilience governance.
- Distinguish disruption tolerance from RTO, RPO, MTPD, and minimum operating levels.
- Define disruption limits across time, data, service capacity, customer scope, and obligations.
- Use business impact analysis to establish justified tolerance thresholds.
- Analyze dependencies and disruption scenarios to identify breach points.
- Translate tolerance thresholds into recovery targets, alerts, continuity plans, and escalation criteria.
- Test the ability to sustain operations within defined limits and manage residual risk.

## 1. What is tolerance for disruption?

**Tolerance for disruption** (disruption tolerance) is the maximum level of disruption an organization can accept for a service, process, activity, or objective under defined conditions before the consequences become intolerable. This threshold helps the organization determine what operating level must be sustained, for how long, with what level of data loss or service degradation, and when recovery measures or escalation must be triggered.

Disruptions can arise from power outages, infrastructure failures, cyberattacks, supplier incidents, software bugs, natural disasters, staffing shortages, facility incidents, or failed changes. Organizations must define not only system downtime duration, but also the ability to serve customers, process transactions, access data, maintain security, and meet obligations during degraded periods.

For instance, an online order-intake service may tolerate slower processing briefly if customers can still submit requests and data is stored safely. However, if orders are lost, payment transactions cannot be reconciled, or customers cannot receive confirmation over an extended period, the impact may cross acceptable limits. Thus, disruption tolerance must address time, data, and service levels together.

Tolerance is a governance decision grounded in impact and realistic capability. It is not merely a technical number set independently by an IT team. Service owners, business, technology, risk, and leadership must collaborate to determine what the organization can withstand and what resources are needed to sustain that level.

## 2. Why define disruption tolerance thresholds?

No service can guarantee continuous operation under every conceivable circumstance. Organizations must choose recovery and redundancy levels suited to the impact of a service disruption. Without defined thresholds, teams may set arbitrary recovery targets, under- or over-invest, and fail to recognize when a disruption has turned severe.

Disruption tolerance helps:

- **Prioritize services:** identify which activities must recover first and which can temporarily degrade.
- **Set recovery objectives:** establish a basis for RTO, RPO, and minimum operating levels.
- **Allocate resources:** guide investments in redundancy, staffing, processing capacity, and support contracts.
- **Coordinate response:** determine when to activate continuity plans, workarounds, or escalations.
- **Manage suppliers:** translate continuity requirements into service terms, evidence, and testing.
- **Protect customers and data:** cap acceptable disruption duration, data loss, and quality degradation.
- **Assess risk:** compare disruption scenarios against approved limits.
- **Test resilience:** measure whether the organization can sustain operations under stress.
- **Support executive decisions:** make trade-offs between cost, recovery capability, and residual risk transparent.

If thresholds exist only on paper without linking to technical capabilities, staffing, suppliers, and operational procedures, an organization may believe it recovers within limits without ever proving it.

## 3. Related concepts

Disruption tolerance is typically defined alongside business continuity and technology recovery objectives. Related concepts are connected but not interchangeable.

| Concept | Meaning | Key question |
|---|---|---|
| Disruption tolerance | Acceptable disruption limits across defined dimensions | What level of degradation can the organization bear before consequences become intolerable? |
| MTPD / MAO | Maximum tolerable period of disruption or maximum acceptable outage before impact becomes intolerable | How long at most can the activity stop? |
| RTO | Recovery Time Objective to restore a service or process to a defined operating level | Within what timeframe must it be recovered? |
| RPO | Recovery Point Objective expressed as the timeframe of acceptable data loss | What timeframe of data loss can be tolerated? |
| MBCO | Minimum Business Continuity Objective to maintain or restore during disruption | What minimum functions must be delivered? |
| SLA | Service Level Agreement between parties | What service level does the provider commit to deliver? |
| BIA | Business Impact Analysis examining disruption consequences over time | How do consequences escalate as disruption continues? |
| Business continuity | Capability to maintain operations at a defined level during disruption | How do we continue delivering products or services? |
| Resilience | Ability to anticipate, withstand, adapt, recover, and learn from disruption | Can the organization continue and adapt when conditions change? |

### 3.1. Disruption tolerance and MTPD/MAO

MTPD (Maximum Tolerable Period of Disruption) is commonly used to describe the maximum duration an activity can be disrupted before consequences become intolerable. MAO (Maximum Acceptable Outage) is used in some methodologies with a similar meaning. Terminology usage can vary across organizations and standards; internal policy must define terms clearly.

Disruption tolerance can be broader than a time limit. It may encompass outage duration, capacity degradation, volume of lost data, count of affected customers, backlog size, geographic reach, and safety or compliance conditions. MTPD is a critical time component within that broader picture.

### 3.2. Disruption tolerance and RTO

RTO is the recovery target set by the organization to restore operations within a defined timeframe. RTO must be shorter than the time tolerance limit, leaving a buffer for verification, stabilization, and backlog clearance. If RTO equals or exceeds MTPD, plans may not recover in time before impact breaches the limit.

For example, if a service can tolerate at most 8 hours of disruption, the organization might set a 4-hour RTO to preserve time for integrity checks and process restoration. Specific figures must derive from BIA and actual capability, rather than treating examples as universal standards.

### 3.3. Disruption tolerance and RPO

RPO defines how much data loss is acceptable during recovery. A service might restart within 2 hours, yet if it can only restore yesterday's data, the organization may still breach tolerance due to lost transactions or records. Therefore, recovery time and data recoverability must be evaluated together.

### 3.4. Disruption tolerance and MBCO

MBCO (Minimum Business Continuity Objective) describes the minimum operating level that must be maintained or restored during a disruption. For example, a call center might not handle every inquiry type yet still must take urgent requests and provide essential information. MBCO defines what "minimum service" means in practice.

### 3.5. Disruption tolerance and SLA

An SLA is an agreement between customer and provider that may specify availability, response times, or support. An SLA does not automatically equal the organization's internal tolerance. An SLA permitting longer outages than the business can tolerate creates a risk gap; conversely, an SLA far stricter than needed can drive up costs without commensurate benefit.

## 4. Tolerance has multiple dimensions

An organization should not express tolerance solely as "the service can stop for at most X hours." Some services can continue operating in degraded mode yet cannot tolerate data loss or safety limit breaches.

### 4.1. Disruption duration

Define how long a service may stop completely or fail to perform essential functions. Clarify the clock start point: when the incident occurs, when detected, when the service stops responding, or when the plan activates. Establish consistent measurement rules.

### 4.2. Service capacity level

Define the minimum percentage of capacity to sustain—such as transaction share, requests per hour, concurrent users, or operational sites. Minimum capacity must reflect real demand during disruption.

### 4.3. Customer or user scope

Specify which customer groups, employees, partners, or locations may be affected. A localized disruption may be tolerable, whereas simultaneous disruption across all customers or an entire operating region may breach tolerance.

### 4.4. Data loss level

Define how much data or what time window of data can be lost, which data must be preserved absolutely, and how in-flight transactions are handled. Distinguish permanent data loss from data that is temporarily inaccessible.

### 4.5. Integrity and accuracy

A service may keep running yet generate wrong data, process duplicate transactions, or apply inconsistent updates. Thresholds should define acceptable error rates, reconciliation discrepancies, or corrupted record counts before processing must stop.

### 4.6. Backlog and clearance time

When systems are disrupted, requests accumulate. Organizations must define maximum backlog, post-recovery processing speed, and time to return to normal state. Restoring a system without clearing the backlog can prolong impact.

### 4.7. Safety, legal, and obligations

Some activities must not continue in degraded mode if safety, control, or mandatory obligations can no longer be met. For instance, if identity or transaction integrity cannot be verified, the organization may have to suspend a function even while customers need the service.

### 4.8. Cumulative impact

Repeated short disruptions can cause greater harm than a single outage. Consider total outage duration in a period, incident count, recovery intervals between incidents, and cumulative impact on customers, staff, or obligations.

### 4.9. Example multi-dimensional tolerance table

| Dimension | Question | Example threshold expression |
|---|---|---|
| Time | How long at most can the service stop? | Not exceeding the approved time limit |
| Capacity | How much capacity must be sustained? | Maintain at least the minimum process throughput |
| Data | What window of data can be lost? | Not exceeding the approved RPO |
| Integrity | What discrepancies are intolerable? | Do not continue transactions if reconciliation is impossible |
| Customers | What is the maximum impact scope? | Prioritize maintaining essential customer/service segments |
| Backlog | How much backlog can accumulate? | Backlog must clear within the defined deadline |
| Compliance | What mandatory conditions must hold? | Do not operate if mandatory controls are unmet |
| Safety | What risks require stopping operations? | Halt functions when safety conditions cannot be assured |

Thresholds in this table must be tailored per service. Never apply a single uniform figure across all activities.

## 5. Basis for determining tolerance thresholds

Thresholds must reflect actual consequences and the limits the organization is willing to accept. Combine BIA, risk appetite, obligations, customer expectations, and operational capabilities.

### 5.1. Business Impact Analysis (BIA)

BIA examines consequences when an activity or service is disrupted over time. Impact can escalate gradually: initially mere inconvenience, then backlog accumulation, revenue loss, breached commitments, customer harm, or legal consequences.

BIA must identify:

- Services and activities analyzed.
- Owners and dependent teams.
- Affected customers, partners, and stakeholders.
- Financial, operational, legal, compliance, and reputational impacts.
- The point when impact becomes significant.
- The point when impact becomes intolerable.
- Resources, data, and suppliers needed for recovery.
- Minimum sustainable operating level.

### 5.2. Risk appetite and risk capacity

Risk appetite expresses the type and amount of risk an organization is willing to accept in pursuit of objectives. Disruption tolerance must align within overall risk appetite and capacity. An individual unit should not set a disruption threshold allowing more downtime than leadership has accepted for critical services.

### 5.3. Legal and contractual obligations

Laws, industry regulations, contracts, and customer commitments can impose hard limits. For instance, certain data or transactions must be processed, retained, or reported under specific conditions. Owners must identify applicable obligations alongside legal and compliance; do not assume a generic threshold across organizations.

### 5.4. Customer and market expectations

Customers may accept some disruption for non-essential services while rejecting the same disruption for services affecting payments, health, safety, or livelihoods. Consider published commitments, contract terms, and reasonable user expectations.

### 5.5. Realistic capability

Tolerance thresholds must be feasible across technology, staffing, processes, and finance. If BIA shows the organization can tolerate at most 2 hours of disruption while current architecture requires 12 hours to recover, that is a gap to remediate or escalate—not a reason to automatically raise the threshold to 12 hours.

### 5.6. Stress scenarios

Do not evaluate only simple failures like a single server outage. Examine complex situations such as loss of an entire infrastructure region, ransomware, supplier outages, wide-area connectivity loss, key personnel shortages, or concurrent incidents. Scenarios test whether thresholds hold up under adverse conditions.

## 6. Process for setting disruption tolerance

### Step 1: Identify service and scope

Define the service or activity requiring thresholds, its owner, customers, locations, data, and participating units. Analyze at the end-to-end service level wherever possible rather than looking at a single technology system.

### Step 2: Describe normal operations

Record operating hours, volumes, service levels, transaction counts, user segments, peak periods, quality metrics, and key dependencies. This forms the baseline for understanding degradation during an incident.

### Step 3: Determine impact over time

Describe impact after appropriate disruption intervals—for example, 30 minutes, 2 hours, 8 hours, 1 day, or by business cycle. Intervals should reflect service characteristics; avoid using one fixed timeline for everything.

### Step 4: Identify the intolerable level

Business owners and stakeholders determine when impact crosses limits. Consider time, data, capacity, customers, backlog, safety, and obligations.

### Step 5: Set MTPD/MAO and other thresholds

Record maximum outage duration, data loss limits, minimum operating levels, backlog caps, and mandatory stop conditions. Each threshold requires a definition and measurement method.

### Step 6: Define RTO, RPO, and MBCO

Set recovery targets early enough to provide a buffer before hitting tolerance limits. Define minimum operating capacity to sustain and matching data recoverability.

### Step 7: Analyze dependencies

Identify required applications, infrastructure, suppliers, data, staffing, facilities, and supporting services. Account for indirect dependencies and single points of failure.

### Step 8: Assess current capability

Compare thresholds against current architecture, redundancy, recovery times, staffing, and manual workarounds. Identify gaps.

### Step 9: Approve and translate into requirements

Submit to owners and approval authorities. Translate thresholds into requirements for continuity plans, DR, supplier contracts, monitoring, alerts, and testing.

### Step 10: Test and review

Conduct exercises or recovery tests to demonstrate target attainment. Review when services, technologies, data, suppliers, obligations, or criticality change.

~~~mermaid
flowchart TD
    A[Identify service and owner] --> B[Describe normal operations]
    B --> C[Analyze impact over time]
    C --> D[Identify breach point]
    D --> E[Set MTPD and multi-dimensional thresholds]
    E --> F[Define RTO, RPO, and MBCO]
    F --> G[Analyze dependencies and capabilities]
    G --> H[Assess gaps]
    H --> I[Approve and translate into requirements]
    I --> J[Test, measure, and review]
    J --> C
~~~

## 7. Time-based impact analysis

Impact typically increases as disruption persists. Interval analysis helps determine when the organization must transition from normal handling to continuity or crisis plans.

### 7.1. Describing the impact curve

For each service, build an impact table across time intervals:

| Disruption duration | Potential impacts | Governance question |
|---|---|---|
| Initial phase | Slow processing, rising queues, staff adopting temporary workarounds | Can minimum operations be maintained? |
| Prolonged disruption | Growing backlog, unacknowledged customers, rising support costs | Which alternative workarounds must activate? |
| Approaching tolerance | Risk of SLA breach, large transaction backlog, rising financial impact | Who must decide priorities or allocate resources? |
| Breaching tolerance | Intolerable impact, potential impact on obligations, safety, or core operations | How to escalate, notify, or alter the operating model? |

### 7.2. Impact does not grow linearly

Some services see impact grow slowly at first, then spike sharply near critical cutoffs. For instance, a payment system may withstand a short outage, but if disruption crosses a reconciliation cutoff or settlement window, consequences can escalate dramatically.

Some activities have hard thresholds. Security monitoring services may require continuous operation because even a brief monitoring gap creates openings for another incident. Other activities may be delayed for days without severe consequences.

### 7.3. Distinguishing detection time from recovery time

Total impact duration does not consist solely of fix time. Include detection, verification, decision-making, plan activation, recovery, verification, and backlog clearance. Measuring only from recovery start to system restart can underestimate actual disruption duration.

### 7.4. Illustrative impact curve

~~~text
Impact level
  ^
  |                               ______ Threshold breached
  |                         _____/
  |                   _____/
  |             _____/
  |___________/
  +------------------------------------> Disruption duration
        T1       T2       T3

T1: impact becomes significant
T2: transition to continuity plan required
T3: tolerance limit reached
~~~

This is a conceptual illustration, not a quantitative model. Actual curves must be constructed from operational data, BIA, and owner input.

## 8. Linking thresholds to RTO, RPO, and MBCO

Objectives must be designed coherently. If RTO, RPO, and MBCO do not satisfy disruption tolerance, continuity plans may fail to protect operations.

### 8.1. RTO must include a buffer

If MTPD is the maximum time before impact becomes intolerable, RTO must be shorter than MTPD. The buffer covers integrity verification, service stabilization, backlog processing, and workflow adjustment. Do not set RTO right against the limit without accounting for post-startup steps.

### 8.2. RPO must match acceptable data loss

RPO must reflect consequences of data loss and reconstructability. For critical transaction data, RPO may be very low; for reconstructable reference data, acceptance may differ. Define which data is in scope and how recoverability is verified.

### 8.3. MBCO must describe minimum functions

MBCO must not simply state "maintain minimum service." Specify which functions must stay operational, which customer groups are prioritized, minimum throughput, alternative workflows, and how long that mode can be sustained.

### 8.4. Example of linked objectives

Suppose a support request intake service has a maximum disruption tolerance of 10 hours. BIA indicates that after 6 hours, request backlogs and customer impact climb sharply. The organization might set an RTO of 4 hours, an RPO of 30 minutes, and an MBCO of taking urgent requests through an alternative channel while the primary system is down. These figures only illustrate linking logic; real values require owner approval and testing.

### 8.5. Consistency checks

During reviews, ask:

- Is RTO shorter than the time tolerance limit with an adequate buffer?
- Does RPO meet acceptable data loss levels?
- Does MBCO genuinely sustain essential objectives?
- Does standby capacity meet RTO and MBCO under realistic conditions?
- Do objectives account for supplier and staffing dependencies?
- Do test results prove the objectives, or are they merely estimates?

## 9. Tolerance at the end-to-end service level

A business service typically relies on multiple components: applications, networks, identity, data, suppliers, staff, and facilities. Setting separate thresholds per server is insufficient to prove the end-to-end service can continue.

### 9.1. Defining the end-to-end service

Describe the service from the user or customer viewpoint: what they need to do, through which channels, within what timeframe, and what outcome must be guaranteed. Then map the service to supporting technical components and processes.

### 9.2. Analyzing dependencies

Examine:

- Applications and technology platforms.
- Networks, DNS, identity, and authentication.
- Primary data, backups, and keys.
- Direct suppliers and subprocessors.
- Key personnel and required skills.
- Facilities, power, connectivity, and equipment.
- Supporting processes, approvals, and reconciliations.
- Other services required to run concurrently.

### 9.3. Shared dependencies and correlated failures

Two supposedly redundant components may share a single failure domain, admin account, network carrier, or geographic area. Evaluate common causes that could knock out both primary and standby components. Do not combine availability figures assuming independence if components are not independent.

### 9.4. Thresholds must reflect the full chain

If an application recovers in 2 hours while the identity service requires 5 hours, the end-to-end service cannot recover in 2 hours. Thresholds and targets must account for the slowest component or provide an alternative for that dependency.

## 10. Operating in degraded mode

An organization can maintain partial operations when primary systems are unavailable. This reduces impact while awaiting recovery, provided it is designed and controlled in advance.

### 10.1. Defining minimum operations

For each service, define:

- Which functions must continue.
- Which functions may be paused.
- Which customer segments or transactions take priority.
- Minimum capacity and load limits.
- Data required to perform the work.
- Who has authority to activate and end degraded mode.
- Maximum duration this mode can be sustained.

### 10.2. Manual procedures

Manual options may use forms, telephone, offline lists, or backup channels. Define how identity is checked, approvals granted, transactions logged, reconciled, and re-entered after system recovery.

If manual processes lack controls, the organization may trade a technology risk for fraud, error, or data loss risk. Maintain controlled forms, access rights, transaction numbering, checkers, and reconciliation procedures.

### 10.3. Limits on degraded mode

Degraded mode must not continue indefinitely. Set thresholds for duration, transaction counts, backlog, staffing capacity, and safety conditions. When approaching limits, the IC or continuity lead must escalate to decide on load shedding, suspension, or priority changes.

### 10.4. Returning to normal operations

Once primary systems recover, reconcile manually processed data, remove duplicates, verify integrity, and notify users. Do not terminate workarounds simply because the system comes back online.

## 11. Setting alerts and escalation points

Tolerance thresholds must be translated into operational signals so the organization acts before hitting limits.

### 11.1. Alert zones

Three zones can be designed:

- **Normal:** service operates within limits with sufficient buffer.
- **Warning:** one or more metrics approach threshold; activate standby measures, heighten monitoring, or prepare mode transition.
- **Breach:** limit has been reached or is certain to be exceeded; escalate and execute decisions per authority.

Zone names and counts depend on policy. Crucially, each zone must map to metrics, owners, actions, and deadlines.

### 11.2. Triggering metrics

- Duration the service fails to meet essential functions.
- Transaction success rate or processing capacity.
- Backlog volume and age.
- Amount of unbacked-up or unsynchronized data.
- Error rates and reconciliation discrepancies.
- Count of affected customers or locations.
- Supplier response or recovery times.
- Availability of staffing, sites, and standby resources.

### 11.3. Escalating by remaining time

Do not wait until a threshold is breached to report. Escalation milestones can be set based on remaining time before MTPD. For example, when outage duration reaches a defined percentage of the threshold, notify the owner and trigger the next plan tier. Specific percentages should reflect recovery speed and decision lead time.

### 11.4. Trend-based alerts

A metric still within limits yet deteriorating rapidly signals an imminent breach. Monitor trends, backlog growth rate, error rates, and supplier response times rather than checking instantaneous values alone.

## 12. Practical example: disruption tolerance for an order-processing service

A retail enterprise operates an online ordering service. The service depends on an application, order database, payment gateway, identity service, and notification platform. The business owner specifies that customers must be able to place orders, receive confirmation, and check status.

### 12.1. Impact over time

| Disruption duration | Illustrative impact |
|---|---|
| Initial phase | Customers cannot place orders; staff handle increased inquiries |
| After a short period | Cart abandonment rises, customers contact support, backlog builds |
| Prolonged disruption | Risk of lost revenue, call center overload, and missed delivery commitments |
| Near limit | Orders, payments, and inventory become difficult to reconcile; customer harm spikes |

### 12.2. Defining multi-dimensional tolerances

Illustrative criteria might include:

- Duration unable to accept new orders must not exceed the approved limit.
- Payments with indeterminate status must be held for reconciliation rather than creating duplicate orders.
- Order data loss must not exceed RPO.
- In degraded mode, orders can still be accepted via an alternative channel with bounded scope.
- Backlog must be cleared within the deadline after service recovery.
- If transaction integrity cannot be verified, payment functionality must pause.

### 12.3. Recovery objectives

Following BIA, the organization sets MTPD, RTO, RPO, and MBCO for the service. RTO must be shorter than MTPD; RPO must satisfy order preservation needs; MBCO describes minimum capabilities such as taking orders or looking up essential info. Objectives must be tested jointly with the payment gateway and identity service because they are end-to-end dependencies.

### 12.4. Continuity measures

- Switch to an announcement page and controlled order-intake form.
- Pause payment step if transaction status cannot be verified.
- Record unique reference IDs to prevent duplicate orders.
- Surge support staffing and prioritize urgent requests.
- Reconcile transactions and orders before re-enabling automated functions.

### 12.5. Recovery verification criteria

Do not simply check that the website loads. Verify orders save properly, payments match, inventory is consistent, notifications send, access rights work, and backlogs clear per target. The business owner confirms the service has returned to acceptable operating levels.

## 13. Managing tolerances for suppliers and outsourced services

If a critical service depends on suppliers, organizational tolerances must be translated into requirements and verified in contractual relationships.

### 13.1. Identifying dependencies

Document direct suppliers, subprocessors, infrastructure, processing locations, support, data, and components needed to sustain the service. Check shared dependencies across multiple services.

### 13.2. Translating tolerances into contract requirements

Terms may address:

- Service levels and measurement methods.
- Incident notification and response times.
- Recovery objectives and test evidence.
- Data access, export rights, and transition assistance.
- Obligations to notify infrastructure or subprocessor changes.
- Business continuity and disaster recovery plans.
- Coordination mechanisms, contacts, and exercises.
- Obligations to preserve evidence and support investigations.

### 13.3. Comparing SLAs against tolerances

Compare SLAs against the organization's MTPD, RTO, RPO, and MBCO. If an SLA allows longer outages than internal limits tolerate, implement backup measures or obtain properly authorized risk acceptance. Do not assume an SLA guarantees the supplier will meet targets during a widespread crisis.

### 13.4. Testing external dependencies

Exercises should include scenarios where suppliers cannot support on time, connectivity drops, an infrastructure region fails, or a subprocessor experiences an incident. Test failover to alternative options and data access when the primary supplier is unavailable.

## 14. Assessing capability to meet tolerances and gaps

After setting thresholds, evaluate current capability to determine whether operations can be sustained within those limits.

### 14.1. Technology capabilities

- Application, data, and network redundancy.
- Region or platform failover capability.
- Backup frequency and restore capability.
- Capacity, performance, and scalability.
- Monitoring and fault detection.
- Ability to operate independently when a shared component is lost.

### 14.2. People and process capabilities

- Skilled personnel and designated deputies.
- Manual operating procedures.
- Emergency access rights and approvers.
- Operating documentation and contact lists.
- After-hours support capacity.
- Coordination and communication capabilities.

### 14.3. Supplier capabilities

- Service levels and support capacity.
- Geographic locations and supply-chain dependencies.
- Continuity testing results.
- Data export and migration capabilities.
- Transparency and incident notification speed.

### 14.4. Gap analysis

| Threshold / target | Current capability | Gap | Action |
|---|---|---|---|
| Service RTO | Tested recovery time | Recovery time exceeds target | Increase automation, redundancy, or redesign architecture |
| Data RPO | Backup and sync frequency | Potential data loss exceeds limit | Increase frequency, add replication or journaling |
| MBCO | Existing manual process | Insufficient staffing or data | Build playbooks, train, and exercise |
| Supplier substitutability | Data export plan | Migration not yet tested | Test exit plan and add contract terms |
| Backlog | Post-recovery processing capacity | Cannot clear within deadline | Increase capacity or prioritize transactions |

### 14.5. Addressing capability shortfalls

Organizations can close gaps via investment, process redesign, supplier diversification, expanding internal capacity, or service redesign. Where shortfalls cannot yet be resolved, log the risk, operating conditions, compensating controls, deadline, and authorized risk acceptor.

## 15. Testing disruption tolerance

A threshold is meaningful only if it can be tested. Testing must demonstrate the organization sustains the service at required levels and recovers before hitting limits.

### 15.1. Testing formats

- **Tabletop:** discuss scenarios, roles, decisions, and escalation thresholds.
- **Functional exercise:** execute workarounds, mobilize staff, coordinate suppliers.
- **Failover test:** switch to standby systems or regions.
- **Restore test:** restore data and verify integrity.
- **Workaround test:** operate manual processes for a defined period.
- **Supplier exercise:** verify supplier coordination and support.
- **End-to-end recovery test:** test the entire service chain including external dependencies.
- **Stress/scenario test:** simulate simultaneous loss of multiple components or resources.

### 15.2. Metrics during testing

- Detection and activation time.
- Time to switch to workarounds.
- Actual recovery time.
- Amount of data lost or needing reconciliation.
- Service capacity achieved in degraded mode.
- Accumulated backlog and clearance time.
- Error or discrepancy transaction rate.
- Supplier response time.
- Number of manual steps and human errors.
- Completion rate against exit criteria.

### 15.3. Testing requires success criteria

Do not record "exercise succeeded" merely because teams participated. Criteria must be measurable and compared against approved thresholds. If RTO is missed, RPO is exceeded, or MBCO cannot be sustained, log a gap and create a remediation plan.

### 15.4. Safety during testing

Failover or recovery testing can impact production systems. Define scope, windows, approvers, test data, rollback plans, and abort criteria. Do not induce real outages to prove resilience without appropriate safeguards.

## 16. Change governance and threshold review

Tolerance thresholds are not permanent fixtures. They must be reviewed when business context, technology, or obligations change.

Review triggers:

- New services or new features enter production.
- Transaction volumes or customer numbers grow significantly.
- Architecture, infrastructure regions, or suppliers change.
- Systems are consolidated or split.
- Data, processing purposes, or obligations change.
- Operating hours or service delivery models change.
- Real incidents show impact exceeds assumptions.
- Tests miss RTO, RPO, or MBCO.
- Risk appetite or business strategy changes.
- New shared dependencies or single points of failure emerge.

Every threshold change requires rationale, impact analysis, approver, version, and effective date. Do not loosen thresholds just to accommodate weaker current capability; changes must rest on impact analysis and justified governance decisions.

## 17. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Executive leadership / risk committee | Approve appetite and tolerances for critical services; accept risks exceeding unit authority |
| Service owner | Define impacts, MBCO, limits, and prioritization |
| Process owner | Provide volumes, business timelines, customer details, and manual procedures |
| Business continuity manager | Coordinate BIA, continuity plans, and exercises |
| IT / architecture | Assess dependencies, recoverability, RTO/RPO, and technical capabilities |
| Information security | Assess security scenarios, data, controls, and clean recovery conditions |
| Vendor manager | Translate thresholds into contract terms and monitor commitments |
| Legal / compliance / privacy | Identify mandatory obligations and limits |
| Risk management | Standardize methodology, aggregate gaps, and track residual risk |
| Operations | Maintain monitoring, execute plans, and provide test evidence |
| Internal audit | Independently evaluate how thresholds are set, approved, and tested |

Thresholds may span multiple units. Appoint one end-to-end service owner responsible for consolidation; component teams remain responsible for capabilities and dependencies within their scope.

## 18. Records and evidence to retain

To demonstrate disruption tolerances are defined and managed, retain:

- Service inventory and owners.
- BIA and time-based impact curves.
- Time, data, capacity, backlog, and safety thresholds.
- Approved MTPD/MAO, RTO, RPO, and MBCO.
- Legal, contractual, and customer expectation bases.
- Dependency maps, suppliers, and failure domains.
- Current capability assessments and gap analyses.
- Continuity, DR, degraded-mode, and exit plans.
- SLAs and evidence of supplier compliance.
- Test scenarios, plans, and results.
- Risk acceptance decisions and compensating controls.
- Operational metrics, alerts, and threshold breach history.
- Review, change, and approval history.
- Action plans, owners, and closure evidence.

Records must capture data sources, timestamps, assumptions, reviewers, and versions. Figures require clear definitions so others can recalculate or verify them.

## 19. Metrics for tracking disruption tolerance

Metrics help detect trends approaching limits and evaluate real recovery capabilities.

| Metric | Meaning | Notes |
|---|---|---|
| Actual disruption duration | Compare against MTPD and RTO | Measure from when service stops meeting essential functions |
| RTO attainment rate | Recovery timeliness against target | Break down by service and scenario type |
| RPO attainment rate | Data loss within limits | Verify data is restorable and reconcilable |
| MBCO attainment level | Ability to sustain minimum functions | Measure real capacity, not merely system status |
| Backlog clearance time | Ability to return to normal operations | Track after service returns online |
| Threshold touches or breaches | Frequency of approaching/breaching limits | Analyze causes and cumulative impact |
| % of critical dependencies with tested plans | Service-chain readiness | Include suppliers and shared failure domains |
| Continuity plan activation time | Speed of shifting to continuity mode | Measure from meeting activation criteria |
| % of tests meeting criteria | Plan and capability effectiveness | Do not count exercise volume alone |
| Overdue remediation actions | Remaining open gaps | Link to owners and risk severity |

Each metric needs a definition, data source, reporting cadence, owner, and alert threshold. Do not use RTO attainment as the sole metric, since a service can recover on time while missing MBCO or exceeding RPO.

## 20. Common mistakes

- **Setting only a time threshold:** ignoring data, capacity, customers, and safety conditions.
- **Equating RTO with MTPD:** leaving no buffer for post-recovery verification and stabilization.
- **Setting RPO to current backup capability:** failing to base it on data loss impact.
- **Overly vague MBCO:** failing to specify minimum functions, capacity, and customer segments.
- **Assessing systems only:** overlooking end-to-end services and business dependencies.
- **Ignoring suppliers:** internal targets omit external support or recovery times.
- **Assuming redundancy is independent:** primary and standby share the same failure domain.
- **Using SLAs as internal tolerances:** supplier terms do not fully reflect organizational impact.
- **Skipping testing:** targets exist only on paper and remain unproven.
- **Ignoring backlogs:** systems come online yet normal operations have not resumed.
- **Loosening thresholds to excuse weak capability:** undermines governance protection.
- **Failing to assign owners:** no one is accountable when thresholds are approached.
- **Lacking escalation points:** organization acts only after limits are breached.
- **Not reviewing on context changes:** old targets no longer fit the current service.
- **Testing only a single component:** fails to demonstrate end-to-end service recovery.

## 21. Self-check exercise

**Scenario:** An organization provides a customer support intake and handling service. The primary system runs on a cloud platform; authentication and notification services are provided by separate vendors. When the primary platform fails, staff can take requests by phone and log them in offline forms. However, offline data lacks unified reference IDs, after-hours staffing is limited, and re-entering data after system recovery has never been exercised. Current BIA records only an 8-hour RTO, without defining MTPD, RPO, or MBCO.

Complete the following tasks:

1. Identify disruption dimensions requiring thresholds beyond time.
2. Propose how to conduct time-based impact analysis to determine MTPD.
3. Distinguish RTO, RPO, and MBCO in this scenario; specify information to gather before setting figures.
4. Analyze supplier dependencies and shared failure points affecting the end-to-end service.
5. Design degraded-mode operations via phone and offline forms, including data controls and reconciliation.
6. Define alerts and escalation points before hitting thresholds.
7. Propose a test scenario proving ability to sustain and recover within limits.
8. List evidence to retain and who is accountable for approving thresholds.

An adequate solution must address duration, intake capacity, backlog, data, customer authentication capability, notifications, and backlog clearance time. An 8-hour RTO alone is insufficient to conclude resilience without knowing MTPD, RPO, and MBCO. Offline workflows require unique reference IDs, restricted access, controlled forms, checkers, and post-recovery re-entry/reconciliation procedures. Testing must cover loss of the primary platform, unavailability of authentication or notification services, after-hours staffing, and end-to-end data restoration. The service owner must collaborate with technology, business continuity, information security, and stakeholders to propose thresholds; appropriate governance authorities approve thresholds and residual risks.

## Conclusion

Tolerance for disruption defines the acceptable limits of disruption an organization can bear for services and operations across time, data, capacity, customers, backlogs, and mandatory conditions. Thresholds must derive from BIA, risk appetite, obligations, and realistic capability, then translate into MTPD, RTO, RPO, MBCO, alerts, and continuity plans. Assessments must encompass end-to-end services, supplier dependencies, and common-cause failures. Only when objectives are tested, measured, approved, and reviewed as context changes can an organization demonstrate its ability to sustain operations within committed limits.
