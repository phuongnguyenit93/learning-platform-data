# Distinguishing Incident Response, Business Continuity, and Disaster Recovery

One Monday morning, an ordering service stops processing transactions in the primary data center. On-call engineers inspect alerts and try to recover the application cluster. Sales must decide whether to take manual orders or pause selling. Infrastructure prepares to shift traffic to a backup region, though unsure whether data is fully synced. All three groups are handling **the same disruption** with three different goals:

- **Incident response / incident management:** detect, organize command, reduce impact, and verify the service returns to an acceptable level.
- **Business continuity:** maintain or resume essential business operations at an agreed minimum level, even while regular systems are unavailable.
- **Disaster recovery (DR):** restore technology capacity, systems, and data after a severe disruption using backup environments, replicas, backups, or fallback methods.

These three activities are **related yet do not replace one another**. An incident can be resolved via rollback without invoking DR. Business operations can continue via a temporary process while the application remains down. Conversely, a backup cluster can be running while users still cannot work normally because data is incomplete, business flows are unverified, or support teams are unready.

This lesson belongs to the **Overview** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It focuses on distinguishing the scope, activation triggers, responsibilities, time objectives, and success criteria of these three capabilities, while connecting them to detection, impact classification, Incident Command, investigation, mitigation, recovery validation, communication, blameless postmortems, runbook improvements, and drills.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **incident management**, **business continuity management (BCM)/business continuity plan (BCP)**, and **disaster recovery plan (DRP)** by goals, outputs, and governance scope.
2. Recognize when a normal incident requires activating a business continuity plan or disaster recovery plan as well.
3. Use **business impact analysis (BIA)** along with **RTO, RPO, MTPD, and minimum service levels** to explain recovery priorities.
4. Define coordination responsibilities among the Incident Commander, business continuity owner, DR lead, service owner, data owner, support, and communications lead.
5. Assess risks of failover, restore, replay, failback, manual operations, and shared dependencies.
6. Design verification criteria confirming both **technical capability restored** and **business operations running safely**.
7. Build checklists, runbooks, and verifiable drill scenarios.

## 2. Three Concepts and Core Questions

| Criterion | Incident Response | Business Continuity | Disaster Recovery |
|---|---|---|---|
| **Core question** | How is the service failing and how do we limit impact and restore quickly and safely? | How will critical business operations continue when normal resources are disrupted? | How will infrastructure, apps, data, and dependencies be restored when the primary environment is unavailable? |
| **What is protected** | Users, service quality, and operational integrity | Ability to execute business processes, people, partners, and essential commitments | Compute, storage, networking, configs, and data serving business processes |
| **Scope** | From a minor service glitch to broad outages | Technology, people, facilities, manual workflows, suppliers, and communications | Primarily technology capacity and data, including dependent systems |
| **Activation trigger** | Service impact/risk sufficient for coordinated response | Risk of failing to sustain essential operations within acceptable level or timeframe | Severe loss/degradation of tech capacity requiring failover or environment rebuild |
| **Cadence** | Minutes/hours depending on SEV and impact | Driven by business process tolerance windows | Driven by RTO, RPO, and designed recovery strategy |
| **Typical coordinator** | Incident Commander (IC) | Business continuity/crisis lead with business process owners | DR lead, infrastructure, application, security, and data owners |
| **Outputs** | Impact reduced, service verified restored, complete comms and timeline | Essential operations sustained at acceptable level or shifted to alternate path | Systems/data recovered, tested, and handed back to operations |
| **Key artifacts** | Incident record, escalation matrix, runbooks, timeline, postmortem | BIA, BCP, priority list, alternate operating procedures, comms plan | DRP, dependency maps, backup/restore, failover/failback runbooks, DR drill results |

This is a common mapping, not a rigid rule on job titles. A small organization may assign several duties to one group, yet **the goals and decision authority of each activity must remain distinct**.

### 2.1. Business Continuity Is Broader Than Disaster Recovery

**BCM** is the ongoing management discipline to understand, prepare, practice, and improve the ability to sustain business operations through disruptions. A **BCP** is the concrete plan detailing how to continue essential functions. **DR** is typically a technical component supporting the BCP, focused on restoring technology and data; a **DRP** is the corresponding recovery execution plan.

Example of losing an order-intake system:

- BCP might direct staff to take orders by phone, issue tickets with unique IDs, cap order volume, and schedule reconciliation once systems return.
- DRP might require rebuilding the database from backups, failing over app regions, re-issuing access keys, verifying provider connectivity, and restoring traffic.
- Incident management logs progression, assigns roles, tracks decisions and impact levels, and coordinates selecting, verifying, and communicating those options.

**Paper workflows operating** does not mean electronic transactions are restored. **Database restored** does not mean sales operations work end-to-end. Both outcomes must be evaluated separately.

### 2.2. Not Every Incident Is a Disaster

A software release makes APIs return errors for a few minutes; safe rollback runs and SLIs normalize: this is an incident worth declaring, without needing DR. A prolonged outage across an entire region where the primary site cannot recover within business tolerance may require activating Incident Command, BCP, and DR simultaneously.

On the other hand, business continuity can be triggered by events **unrelated to software bugs**, such as an unusable office facility, loss of key personnel, or a logistics provider halting operations. Business continuity plans must cover non-technical dependencies rather than assuming every disruption originates in IT.

## 3. Relationship Among the Three Workstreams

~~~mermaid
flowchart TD
    A["Disruption or severe risk"] --> B["Detect, verify, declare incident"]
    B --> C["Incident Command: assess impact, SEV, coordinate"]
    C --> D{"Essential operations risk exceeding tolerance?"}
    D -- "Yes" --> E["Activate BCP: sustain business processes"]
    D -- "No" --> F["Mitigate via normal operations"]
    C --> G{"Can primary system recover safely within deadline?"}
    G -- "No or high risk" --> H["Activate DRP: restore tech/data"]
    G -- "Yes" --> F
    E --> I["Verify business capability and data"]
    H --> I
    F --> I
    I --> J{"User journeys and safety controls met?"}
    J -- "No" --> C
    J -- "Yes" --> K["Confirm restored, hand off remaining fallout"]
    K --> L["Postmortem, improve BCP/DRP/runbooks, drill"]
~~~

The diagram illustrates **decisions that can run in parallel**, rather than waiting for one branch to finish before starting another. For instance, while the DR lead prepares the backup region, the continuity lead can trigger manual order intake and the communications lead updates customers.

Decisions to activate BCP/DRP can be made **before root cause is certain**. The team needs enough evidence to judge the cost of waiting, feasibility of normal recovery, transition risks, and authorized decision rights per policy.

## 4. Distinguishing Incident Response from Routine Technical Recovery

An on-call responder can fix an error, restart a process, or roll back within normal operations. **Incident response** adds organizational coordination when impact, uncertainty, team count, or risk rises.

Typical response flow:

1. **Detect:** spot via SLIs/SLOs, alerts, synthetic checks, users, support, or providers.
2. **Triage:** verify services, impact, user scope, data, and trends; log timestamps.
3. **Declare:** classify SEV and designate IC, technical lead, communications lead, and scribe when needed.
4. **Mitigate:** cut impact quickly using controlled measures, even before knowing root cause.
5. **Restore & validate:** verify user journeys, SLIs, data, backlog, and stability.
6. **Close & learn:** notify, hand off remaining work, run blameless postmortem, update runbooks.

If normal mitigations fail because **the primary environment lost capability**, evaluate DR. If customers or staff **cannot sustain essential functions within tolerance**, evaluate BCP. **A high SEV alone does not prove DR is required**, since a config-driven SEV1 can often be rolled back rapidly.

### 4.1. Incident, Crisis, and Disaster Are Different Organizational Levels

Terms like *major incident*, *crisis*, and *disaster* vary across organizations:

- **Major incident:** incident with significant impact requiring heightened command, resource prioritization, and communication.
- **Crisis:** situation exceeding routine handling, potentially needing executive-level decisions on people, partners, business continuity, or reputation.
- **Disaster:** severe disruption demanding strategic recovery of critical capabilities, usually beyond normal remediation in the primary environment.

Never equate "SEV1 = disaster." Activation criteria for each plan must be pre-approved by the organization, with delegated authority and backups when primary contacts are unreachable.

## 5. BIA: Basis for Deciding What to Protect First

**Business Impact Analysis (BIA)** analyzes how disrupting a business activity worsens impact over time. BIA prioritizes which processes, services, data, and dependencies must continue or recover first.

For example, on a multi-feature retail platform, a payment outage stops revenue immediately; weekly summary reporting can tolerate longer delay unless a mandatory reporting deadline is imminent.

A useful BIA typically captures:

| Item | Questions to Answer |
|---|---|
| **Business processes** | Which essential workflows are disrupted? Which users or departments depend on them? |
| **Impact over time** | How do financial, operational, legal, or reputational consequences shift at 15 min, 2 hours, 1 day, 3 days? |
| **Minimum service level** | Which core functions must run, and at what minimum throughput? |
| **Data** | How much data loss or inconsistency is unacceptable? Is reconciliation/reconstruction possible? |
| **Resources & dependencies** | Which staff, facilities, power/network, identity/IAM, DNS, certs, databases, and vendors must be ready? |
| **Workarounds** | Are manual intake channels, backup regions, or alternate vendors available? What are their safety limits? |
| **Priorities** | What must recover first to prevent worst harm? Who approves that order? |

BIAs must be conducted **before a disaster**, and reviewed when products, obligations, users, or architecture change. Relying solely on microservices diagrams without asking business owners often yields the wrong recovery order.

### 5.1. Example Priority Order Based on BIA

Suppose there are three processes:

| Process | Disruption Consequence | Temporary Continuity Option | Example Recovery Priority |
|---|---|---|---|
| Payment confirmation | Unknown transaction states, duplicate charge and revenue loss risks | Stop unsafe retries, query provider statuses | Very high |
| Order status lookup | Customers lack visibility, support overloaded | Status page or limited support channel | High |
| Weekly internal analytics dashboard | Internal decisions delayed, low immediate impact unless deadline due | Use latest timestamped snapshot | Potentially lower |

This is an **illustrative example**, not a universal company order. If a dashboard serves a regulatory filing due today, it can become high priority.

## 6. RTO, RPO, MTPD, and Minimum Business Continuity Objectives

These concepts connect business requirements to technical solutions; all require **defined scope and verification methods**.

| Term | Meaning | Usage Question |
|---|---|---|
| **RTO – Recovery Time Objective** | Target time to restore a function or service after disruption, per org-defined milestones | By when must the function return? |
| **RPO – Recovery Point Objective** | Maximum acceptable time-based data loss for restoring from a prior data checkpoint | How old can the restored data checkpoint be at most? |
| **MTPD – Maximum Tolerable Period of Disruption** | Maximum outage duration tolerable before consequences become unacceptable | How long until the business crosses tolerable harm? |
| **MBCO – Minimum Business Continuity Objective** | Minimum capacity or service level to sustain during disruption | How much work must continue, under what controls? |
| **SLI/SLO** | Quality indicators and quality targets over a measurement window | How well is the service meeting user expectations? |
| **SLA** | Committed service level agreed with service consumers | What are the specific service, support, or notice obligations? |

### 6.1. Example of Reading These Objectives Together

Suppose a BIA for order intake specifies:

- MTPD is defined as **4 hours** under a primary-environment outage scenario.
- Target RTO for the **minimum order-intake journey** is **1 hour**.
- MBCO requires maintaining at least **30% order-intake capacity** during the emergency, with valid capture and reconciliation.
- Target RPO for the orders database is **5 minutes** in the approved scenario.

These numbers are **hypothetical learning values**, not universal payment standards. They imply:

1. Teams must prepare ways to bring minimum order intake back within the 1-hour target, ideally well before the 4-hour tolerance limit.
2. BCP must detail how to safely capture the subset of orders handleable while the main platform is down.
3. DRP must have architecture, backup/replication, and drills aiming for no more than 5 minutes of data loss as defined.
4. IC must track actual progress and data fallout during the incident; **RTO/RPO are design objectives, not automatic proof or guaranteed delivery**.

### 6.2. Dangerous Misconceptions

**RTO is not actual recovery time.** A 1-hour RTO does not mean an incident will magically end in 1 hour; measure actual impact start and when criteria are truly met.

**RPO does not mean any data may be discarded.** RPO measures the time gap in a recovery scenario; financial records, statutory records, or ambiguous transactions may still require full reconciliation and reconstruction.

**Zero RPO requires architectural proof and testing.** Async replication, hourly backups, or periodic snapshots cannot guarantee zero RPO during sudden primary-region loss. Sync replication also carries trade-offs in latency, availability, and shared failure domains.

**MBCO does not permit bypassing controls manually.** Paper or spreadsheet intake must enforce identity, access control, deduplication, sensitive-data protection, and reconciliation upon system return.

### 6.3. Pre- and Post-Recovery Objectives Conceptualized

Using a simplified timeline:

~~~text
T0                  T1                         T2
|-------------------|--------------------------|
Disruption starts   Activate BCP/DRP           Service meets restored criteria

RTO: target duration from a defined disruption milestone until
     the function reaches a defined recovery level.
MTPD: maximum tolerance limit of the business activity in the scenario.
RPO: time lookback of the recovered data point relative to data loss point,
     not system downtime duration.
~~~

Depending on policy, RTO measurement starts at incident onset or at declaration/activation; **always state the exact definition**. Never count only restore command runtime as total recovery time when validation, traffic cutover, and business checks still remain.

## 7. When to Activate BCP vs. DRP?

Activation is an **authorized operational decision**, not a knee-jerk reaction to high CPU or a red alert. Policy must define decision-makers, backups, auto-activation authority, and thresholds expressed in real impact.

### 7.1. Reference Decision Table

| Scenario | Incident Management | BCP | DRP | Rationale |
|---|---|---|---|---|
| Faulty rollout with safe rollback in minutes | Yes if impact warrants declaration | Usually not needed | Usually not needed | Primary environment works and fast mitigation exists |
| Primary region lost, unknown recovery ETA, order intake halted | Yes | Likely needed immediately | Evaluate activation | Must both keep essential business moving and restore tech |
| Office building unusable while IT systems remain healthy | Possible business ops incident | Likely needed | Usually not needed if IT is safe | Staff/facility disruption belongs to continuity |
| Database shows data corruption while servers stay up | Yes, prioritize data preservation | May need restricted business mode | May need restore from replica/backup | Data correctness outweighs up/down status |
| Payment provider down broadly | Yes | May need order hold/alternate intake | Only if technical strategy shifts providers | Internal infra DR won't fix external vendor outage |
| Ransomware attack, primary environment untrusted | Yes; trigger security response | Usually needed to protect core ops | May need clean recovery environment | Tech recovery must coordinate forensics/evidence preservation |
| Scheduled backup region drill, no user impact | Not automatically an incident | Planned exercise | DR drill | Planned test with stop criteria and rollback |

Do not apply this table mechanically. For a payment vendor outage, a technical failover to another provider might exist; then DR or vendor-contingency plans activate per design. What decides is **whether a valid, safe, authorized option exists**.

### 7.2. When Decisions Must Be Made

Response teams should predefine **decision checkpoints**, such as:

- After initial assessment, is there evidence of recovery via rollback or self-healing within tolerance?
- If the primary site is truly lost, is backup ready and does data meet required RPO?
- Would waiting another 15 minutes blow past RTO or MTPD?
- If switching to manual workflows, do MBCO capacity and deduplication controls hold up?
- If recovering IT and shifting to manual workflows concurrently, could split-brain writes or lost transactions result?

Time milestones depend on BIA and service type; there is no universal "15-minute" rule. **Waiting also carries risk**: a 45-minute regional failover cannot wait until minute 55 to start if RTO is 60 minutes.

## 8. Command Structure and Cross-Team Coordination

Incident Command gives technical and business teams a **common operating picture**, avoiding conflicting decisions. When BCP or DRP activates, clarify extra owners and authorities:

| Role | Typical Responsibilities |
|---|---|
| **Incident Commander (IC)** | Overall incident coordination within delegated scope, classify SEV, prioritize harm reduction, track decisions and update cadence |
| **Technical/Operations Lead** | Diagnose, propose mitigations, verify SLIs/journeys post-action |
| **DR Lead** | Coordinate infrastructure, data recovery, regional failover, technical validation, and failback per DRP |
| **Business Continuity Lead / Process Owner** | Identify essential activities, activate alternate procedures, verify MBCO and temporary rules |
| **Data Owner** | Set data-loss bounds, approve reconciliation plans, verify integrity per policy |
| **Security Lead** | Assess, contain, and handle security issues when indicators appear; preserve evidence per process |
| **Communications Lead / Support Liaison** | Publish verified facts, safe user guidance, intake reports, track fallout |
| **Scribe / Timeline Keeper** | Record timestamps, hypotheses, decisions, executors, outcomes, and tracked commitments |

In small firms, one person wears multiple hats; in large enterprises, crisis managers or service owners may hold final authority for BCP/DRP. **The IC does not automatically hold authority to approve every data operation or business decision.** Pre-agreed authority matrices enable fast action without overstepping bounds.

### 8.1. Shared Status Source and Communication Paths

A shared incident record or channel should minimally hold:

- Incident ID, SEV, affected features/users, timestamps, and information confidence.
- Role holders and backups; fallback contact methods if primary chat fails.
- BCP and DRP status: **not activated**, **preparing**, **activated**, **failing over**, **validating**, or **completed**, with clear internal definitions.
- Relevant RTO/RPO/MTPD targets versus actual progress; separate targets from estimated ETAs.
- Change decisions, stop conditions, data at risk, and rollback paths.
- Customer/partner notices, next update time, linked tickets, and items awaiting reconciliation.

If the incident tool runs inside the affected infrastructure, keep **fallback comms and plan copies outside the primary failure domain**, under proper access control. A DRP unreachable when the primary region goes dark cannot be executed.

## 9. DRP Must Address Applications, Data, and Shared Dependencies

Disaster recovery is not simply "spin up servers in Region B." Components to verify include:

1. **Compute/runtime:** VMs, container orchestration, images, registries, backup region quotas.
2. **Network/routing:** DNS, load balancers, ingress, VPN, firewalls, endpoints, and customer connectivity.
3. **Data:** databases, object storage, queues, search indices, backups, replication lag, integrity checks.
4. **Identity and secrets:** IAM, KMS/encryption keys, secret managers, certificates; must be accessible with proper permissions.
5. **External dependencies:** payment, email/SMS, inventory, identity providers, partner systems.
6. **Observability:** metrics, logs, traces, synthetic probes, and access inside the new region.
7. **Operability:** on-call, break-glass accounts per policy, runbooks, and change execution permissions.
8. **Business data:** end-to-end checks, order consistency, transaction uniqueness, async jobs.

A backup region with compute and database yet missing KMS keys, DNS config, or SMS auth delivery **cannot serve critical journeys**. Therefore, dependency lists must start from the BIA and user service maps, not just primary infrastructure tiers.

### 9.1. Common Recovery Strategies

| Option | Characteristics | Trade-Offs to Evaluate |
|---|---|---|
| **Backup & restore** | Restore from saved copies, rebuild environment | Lower ongoing cost than always-on options; restore time and data loss gap can be large |
| **Pilot light** | Keep minimal core running, scale up into serving system when activated | Needs time to scale capacity, wire dependencies, and validate |
| **Warm standby** | Keep partial or full standby environment, not yet serving full traffic | Standby cost; must verify data freshness and load scaling |
| **Hot standby / active-passive** | Standby always ready for conditional cutover | Higher cost; challenges in replication, routing, and split-brain prevention |
| **Active-active** | Multiple environments serve normal traffic simultaneously | Demands strict consistency design, data partitioning, network-partition handling, and independent shared deps |

Labels, recovery times, and data-loss bounds **have no single fixed standard across architectures**. Expected RTO/RPO must be proven through design and drills under realistic data sizes, traffic, and conditions.

### 9.2. Backups and Replication Solve Different Risks

- **Replication** keeps standby data fresher, yet logic bugs, accidental deletes, or ransomware encryption replicate right along with valid writes.
- **Versioned/independent backups** allow rolling back prior to logic errors or corruption, provided backups are proven readable, complete, and restorable fast enough.
- **Having a copy does not replace restore testing.** A snapshot existing does not guarantee decryption keys, schemas, dependencies, and rebuild steps work when needed.

For critical systems, verify independent failure domains, backup modification/deletion protections, copy freshness, restore tests, and plans for transactions created after the restore point.

### 9.3. Split-Brain and Data Correctness During Failover

*Split-brain* happens when both sides believe they are the primary writer, especially during cross-region network partitions. This causes duplicate orders, conflicts, or lost data on merge.

Before opening writes in the new environment, verify:

- Has the old environment's write authority been **fenced** or isolated as designed?
- Are the **authoritative data source** and latest persisted record position identified?
- What are actual replication lag and RPO? How will unknown-status transactions be reconciled?
- Do retry/replay actions carry idempotency keys and deduplication safeguards?
- If the old environment returns, who is authorized to reopen writes and in what order?

A failover where APIs return 200 yet create duplicate transactions **is not a successful recovery**.

## 10. BCP While Technology Has Not Yet Recovered

BCP lets business operations continue **safely at a minimum level**, even when DR takes longer.

Options can include:

- Routing requests through controlled alternate channels: phone, branch desk, backup forms, or alternate partners.
- Prioritizing essential user segments/functions, degrading or pausing secondary features.
- Keeping verified information read-only while pausing high-risk writes.
- Shifting work shifts, relocating staff/facilities, or engaging backup vendors.
- Logging deferred work for tracked post-recovery processing rather than pretending nothing happened.

### 10.1. Example of Controlled Manual Order Intake

While electronic checkout is down, operations might accept requests via a backup channel under these controls:

| Control | Rationale |
|---|---|
| Every request gets a **unique ID** and timestamp | Prevents duplicate entry when syncing back to primary |
| Collect only strictly necessary fields | Cuts security exposure and entry mistakes |
| Separate **"request received"** from **"payment confirmed"** | Never report success without payment proof |
| Cap order count/value and customer eligibility | Protects safe minimum capacity, prevents overload |
| Require approver for exceptions | Stops temporary paths from bypassing governance |
| Enforce reconciliation prior to re-entry | Prevents duplicate orders, double charges, inventory drift |
| Provide clear customer guidance | Users know which requests are logged vs. pending |

Never assume "manual" automatically equals "safe." Public spreadsheets, pasting PII in chat, or unversioned files can spark a secondary security and data incident.

### 10.2. End Point of BCP

BCP should not shut off the instant IT servers reboot. Business process owners must confirm:

- Normal processing capacity can absorb full or majority volume per criteria.
- Requests captured in temporary mode have been reconciled and ingested per rules.
- No dual sources of conflicting state remain.
- Customers, suppliers, and staff received instructions for returning to standard workflows.
- Lingering risks and tasks have owners, checkpoints, and remediation plans.

## 11. Failover Differs from Failback—and Why Not Rush Back

**Failover** shifts serving capability from a failing environment to a backup environment. **Failback** shifts back to the original primary environment—or a designated new primary—once stability returns.

Both carry distinct risks:

| Activity | Goal | Key Checks |
|---|---|---|
| **Failover** | Restore service in a safely operable environment | New region readiness, data freshness/correctness, old-region write fencing, routing, load capacity |
| **Operating in DR** | Keep service stable post-cutover | SLIs/SLOs, capacity limits, background jobs, ongoing backups, support, and monitoring |
| **Failback** | Return to long-term target environment per plan | Data sync direction, zero loss of DR-created transactions, reversibility, cutover window, end-to-end checks |

Never auto-failback the moment the old region looks healthy. If DR served thousands of new transactions, the old region holds **stale** data; rushing back can lose or overwrite recent records. Failback should be a planned change with consistency checks, an owner, rollback plan, and proportionate approval.

### 11.1. A Safe Decision Sequence

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant DR as DR Lead
    participant DATA as Data Owner
    participant BC as Continuity Lead
    participant COM as Communications
    IC->>DR: Assess primary environment recovery feasibility
    DR-->>IC: ETA, failover plan, infrastructure limits
    IC->>DATA: Check data state and split-brain risk
    DATA-->>IC: Freshness, write source, conditions to permit cutover
    IC->>BC: Assess business impact and MBCO
    BC-->>IC: Activate temporary business workflow if needed
    IC->>COM: Publish confirmed status and update cadence
    DR->>DR: Execute controlled cutover per authority
    DR-->>IC: New region capacity and technical signals
    DATA-->>IC: Integrity verification results
    BC-->>IC: Business flows operating safely
    IC->>COM: Update recovery status and remaining tracked fallout
~~~

The diagram shows how **information flows across roles**; actual failover/failback authorization depends on enterprise policy and may sit outside the IC.

## 12. End-to-End Scenario: Full-Region Outage of a Sales System

**Hypothetical context:** An e-commerce platform runs in Region A; Region B is a warm standby environment. The database replicates asynchronously; BCP permits taking selected requests via support if data accuracy is protected. This is a learning scenario, not a real incident.

### 12.1. Targets Agreed in BIA

| Activity | Illustrative Target | Verification Condition |
|---|---|---|
| Minimum purchase intake | MBCO: 30% normal capacity with valid workflow | Staff capture requests with unique IDs and clear status |
| Electronic order flow recovery | RTO: 60 minutes from defined disruption start | Users create orders accurately and see status; SLIs hit recovery threshold |
| Order data recovery | RPO: 5 minutes for designed DR strategy | Verify sync point, last persisted transaction, reconciliation scope |
| Business outage limit | MTPD: 4 hours for core order intake | Operations stay within defined tolerance limit |

Numbers teach decision-making; real targets must be validated by process owners and technical specialists via BIA, architecture, and drills.

### 12.2. Example Timeline

| Time (UTC+7) | Facts and Decisions | Participants | Meaning |
|---|---|---|---|
| **09:00** | Region A loses serving capability; transactions start failing | Monitoring/on-call | Start measuring real impact |
| **09:04** | Alerts, synthetic checks, and support confirm multi-flow failures | On-call/support | Correlate technical signals with user reports |
| **09:07** | Open SEV1 per hypothetical criteria, assign IC | IC, technical lead | Single coordination focal point |
| **09:12** | Analysis shows primary site lacks reliable recovery ETA | Technical/DR lead | Evaluate meeting RTO via normal recovery |
| **09:15** | Continuity lead triggers temporary request intake under MBCO controls | Business owner/support | Curb business disruption during DR |
| **09:18** | DR lead proposes Region B cutover; Data Owner checks sync point and Region A fencing | DR lead/Data Owner | Prevent dual writes and reduce data loss risk |
| **09:22** | Failover approved per authority, cutover begins | Authorizer/DR lead | Execute verified plan |
| **09:35** | Region B up; writes still blocked pending data checks | DR lead/Technical lead | Separate infra readiness from service restoration |
| **09:43** | Data, vendor connectivity, and order flow tested | Data/Technical/Business | Validate correctness and real capacity |
| **09:50** | Open controlled traffic; SLIs recover, watch load headroom | IC/DR lead | Approaching restored criteria |
| **09:56** | IC confirms electronic ordering restored with published caveats | IC/Communications | Announce evidence-based outcome |
| **10:20** | Reconcile manual requests and Region A unknown-status transactions | Continuity/Data/Support | Resolve remaining fallout |
| **Next day** | Plan separate failback; audit newly created Region B data | DR lead/Data Owner | Avoid causing a second outage |
| **Post-incident** | Postmortem, update DRP/BCP, re-drill | Owners | Build lasting response capability |

In this example, electronic service met restored criteria at **09:56**—**56 minutes** after the 09:00 onset, inside the 60-minute RTO target. That **does not automatically prove the 5-minute RPO was met**: recovered data points and transactions needing reconciliation must be measured separately.

### 12.3. Three Easy-to-Make Mistakes

**Mistake 1 — Looking only at uptime:** Region B had Ready pods at 09:35, yet payments, data, and dependencies were unverified. Declaring restored there lacks evidence.

**Mistake 2 — Assuming replication means zero data loss:** if async replication lagged, some Region A writes never reached Region B. Classify unknown-status transactions and reconcile; never replay all records blindly.

**Mistake 3 — Forgetting manual operations:** 30% MBCO intake kept business moving, yet temporary requests require controlled re-entry and reconciliation. Without unique IDs, users risk duplicate orders or lost orders.

### 12.4. Example Communications Messages

During cutover:

> **09:25 (UTC+7) — Recovering.** We are experiencing a disruption affecting order creation in one infrastructure region. Engineering has activated recovery procedures and is verifying transaction data before reopening functionality. Previously submitted requests with unclear status require checking via support; please do not resubmit transactions until outcomes are confirmed. We will update again at **09:40 (UTC+7)**.

Once criteria are met:

> **09:56 (UTC+7) — Order creation restored.** We have verified new order journeys and are monitoring service quality in the backup environment. A subset of requests submitted during the disruption is undergoing reconciliation and will be communicated individually once verified. We continue monitoring service stability.

Messages are only appropriate once matching facts are verified. Communications leads must avoid promising RTO as a **guaranteed finish time** before evidence supports it, or claiming "all data is safe" before checking sync points.

## 13. Another Scenario: Data Corrupted While Systems Return HTTP 200

Suppose a release introduces a logic bug that corrupts inventory counts for two hours. Infrastructure runs smoothly; health checks are green. This shows **data disasters do not require servers to go down**.

Sequence of considerations:

1. Declare incident immediately upon evidence of serious data discrepancy; classify severity by data impact.
2. Pause or isolate the corrupting write path while preserving forensic evidence.
3. Identify corruption start time, affected record set, and authoritative data sources.
4. Weigh restoring from a pre-bug snapshot, patching in place, or reconstructing transactions; **never auto-restore an entire database** if doing so wipes valid transactions written after the restore point.
5. If ordering cannot guarantee accurate stock, BCP may switch to conditional order intake or pause final confirmation.
6. Verify business state post-fix: inventory, orders, payments, reports, and edge cases.

If intrusion or tampering is suspected, security response must coordinate with Incident Command; evidence preservation and "trusted environment for recovery" criteria differ from routine config outages.

## 14. Evaluating Success: Three Distinct Criteria Sets

An organization can satisfy one objective while still missing the other two:

| Criteria Set | Verification Questions | Example Evidence |
|---|---|---|
| **Incident response** | Has user impact ended or dropped substantially? Does service meet restored criteria? | Segmented SLIs, end-to-end checks, timeline, transaction states, stability window |
| **Business continuity** | Did essential ops sustain MBCO without breaching tolerance? | Safely captured/processed volume, staffing capacity, fallback duration, exception list |
| **Disaster recovery** | Are systems, data, and dependencies restored with acceptable reliability? | Restore/failover logs, data state comparisons, replication lag, access permissions, actual RTO/RPO report |

### 14.1. "Restored" Differs from "Fully Recovered"

New order flows may run again while 200 manual orders await reconciliation; DR region may be stable before failback is safe; BCP staff may still run temporary workflows. You can **declare restored for verified functions** while continuing recovery work on the rest.

Whether to close the incident or hold it open depends on remaining fallout severity and policy. Either way, remaining work requires **scope, owner, update checkpoints, and closure criteria**. Never let closing an incident erase reconciliation ownership.

### 14.2. Metrics to Track

| Metric | Best Aligned With | Caveats |
|---|---|---|
| Time to detect, mitigate, restore; affected user scale | Incident response | Define start/end timestamps; never use standalone to judge individuals |
| Essential activity completion rate, minimum capacity achieved, time to switch to fallback | Business continuity | Account for quality and risk of manual handling |
| Failover/restore duration **including verification**, recovery data point, replication lag, DR test results | Disaster recovery | Distinguish target RTO/RPO from actual measurements |
| Backlog, unreconciled transactions, rate of corrupted/duplicate data | All three | Measures lingering harm that stays even after systems turn green |
| Share of verified action items, drill outcomes | All three | Measures real improvement quality instead of document count |

**Never use RPO as a measure of "system downtime"** and avoid "MTTR" without stating whether it means *restore*, *repair*, or *recover*. Likewise, never use a 30-day rolling SLO to replace verifying live user states right after failover.

## 15. Integrated Runbook for Primary-Environment Loss

The runbook below is a **learning framework** without direct production commands. Every link, permission, and threshold must be populated, tested, and approved for real architectures.

~~~text
RUNBOOK: Primary-region unavailable / business continuity and DR decision

Goals:
- Reduce user impact; sustain essential operations safely.
- Restore services and data within appropriate risk bounds.
- Prevent dual writes or replaying unverified transactions.

1. DETECT & DECLARE
   - Check SLIs, synthetic checks, support, cloud/provider status.
   - Confirm region, journey, impact start time, data at risk.
   - Open incident, assign SEV, designate IC, technical lead, comms, scribe.

2. CONTINUITY CHECK
   - Consult BIA: essential processes, MTPD, MBCO, owners.
   - Assess whether operations can safely continue in current environment.
   - Activate BCP per proper authority if needed.
   - Specify temporary intake method, unique IDs, limits, and reconciliation.

3. DR DECISION
   - Assess normal recovery ETA, RTO/RPO, backup region capacity.
   - Verify replication lag, backup/restore points, authoritative data source.
   - Assess split-brain, IAM/KMS, DNS, network, secrets, providers, observability.
   - Decide DR activation per delegated authority; log timestamp.

4. EXECUTE CONTROLLED RECOVERY
   - Stop or fence unsafe write paths as designed.
   - Execute restore/failover per verified DRP.
   - Record executor, every change, before/after checks, stop conditions.
   - Do not replay unknown-status transactions without a safe plan.

5. VALIDATE
   - Verify infrastructure, connectivity, identity, and providers.
   - Verify data, transactions, queues, replication, and write authority.
   - Verify user journeys and SLIs across all affected scope.
   - Business owner confirms essential operations meet acceptable level.

6. COMMUNICATE & HAND OVER
   - Announce evidence-based status and remaining limitations.
   - Record actual RTO/RPO per definition; list remaining fallout.
   - Assign owners for manual reconciliation, tickets, and failback plan.
   - Update BCP/DRP/runbooks, postmortem, improvement drill schedule.

Emergency contacts and resources stored outside primary failure domain:
- on-call roster / IC backup / continuity lead / DR lead / data owner
- BIA + BCP + DRP + change authority
- dashboards / deployment history / backup inventory / recovery credentials
- provider contacts / support communications template
~~~

Critical point: **technical runbooks and BCP must stay accessible even when the primary system is down**, emergency break-glass access must be governed, and every data recovery step needs a reconciliation plan.

## 16. Drills: Testing Real Capability, Not Just Documents

Drills prove RTO/RPO and business continuity feasibility. Combine formats:

| Format | Purpose | Evidence Collected |
|---|---|---|
| **Tabletop exercise** | Roles discuss decisions in a hypothetical scenario | Escalation timings, clarity of decision authority and communications |
| **Walkthrough / runbook review** | Step through docs and prerequisite dependencies | Links/accounts, missing permissions, ambiguous steps, checklists |
| **Backup restore test** | Prove data genuinely restores and stays consistent | Restore time, data point, completeness/accuracy, decryption keys |
| **Controlled failover drill** | Test regional cutover, routing, capacity, service recovery | Measured RTO/RPO, SLIs, dependency gaps, fencing procedures |
| **Full-scale continuity exercise** | Test staff, temporary workflows, comms, reconciliation, and tech recovery together | Achieved MBCO, errors during manual handling, return-to-normal readiness |

Production drills carry high risk; they require planning, bounded scope, timing, approvals, stop triggers, and safety controls. Start with tabletops or isolated environments, gradually raising realism per policy.

### 16.1. A Complete Drill Scenario

**Scenario:** Region A loses connectivity; Region B holds data with unknown replication lag; internal chat hosted in Region A is also unreachable.

The drill facilitator asks the team to:

1. On-call verifies impact via SLIs and independent check channels.
2. IC assigns roles and announces status via fallback communication paths.
3. Continuity lead evaluates MBCO and activates temporary workflow if outage threatens thresholds.
4. DR lead and Data Owner evaluate write authority, data freshness, and failover plan.
5. Communications lead drafts accurate customer messaging without unverified ETAs.
6. Team validates user journeys and reconciles data before declaring restored.
7. Participants log gaps in BIA, DRP, access permissions, or runbooks.

Drill outcomes are judged by **gaps discovered, owners assigned, and fixes re-verified**, not simply counting exercises held.

## 17. Blameless Postmortems and Improving Across All Three Plans

One major disruption should not produce three contradictory reports. Organizations can maintain **one shared timeline and fact set**, then track separate action streams:

| Perspective | Postmortem Questions | Example Verifiable Action Item |
|---|---|---|
| **Incident response** | Why did detection/activation/escalation take time? Who coordinated and communicated? | Tune journey SLIs, drill on-call handoffs and fallback channels |
| **Business continuity** | Did essential operations meet MBCO? Were temporary workflows safe? | Add unique request IDs, drill manual order reconciliation |
| **Disaster recovery** | Did failover meet RTO/RPO without lost/duplicate data? Which dependencies failed? | Automate replication monitoring, verify restore and DNS/KMS in DR drills |

**Blameless** examines system conditions, available information, and constraints at decision time—never pinning all blame on an individual. For instance, "DR procedure relied on an account authenticated only through Region A SSO" pinpoints a fixable single point of failure; "on-call forgot the password" solves no systemic cause.

Each action item needs:

- Specific owner by role or team.
- Due date and risk-based priority.
- Clear verification condition, e.g., restore finishes within target window on representative data.
- Links to incident/problem/change request and updated BCP/DRP/runbook docs.

A good investigation lowers recurrence likelihood and shrinks future disruption impact, even though disaster probability can never be zero.

## 18. Common Misconceptions and Pitfalls

| Misconception | Consequence | Better Handling |
|---|---|---|
| "SEV1 means failover immediately" | Can heighten data risk when cause is just a config bug | Weigh fast, safe mitigations; activate DR when conditions fit |
| "We have a DRP so we don't need BCP" | No way to keep business running while tech recovers | Maintain BIA, MBCO, and alternate procedures for essential ops |
| "Backups exist so RPO is met" | Freshness, integrity, and restore speed remain unknown | Measure recovery points, drill restores, and reconcile data |
| "Region B is up so service is restored" | DNS, IAM, providers, or business outcomes may still fail | Test user flows and data before announcing recovery |
| "Failing over doesn't require fencing old region" | Split-brain and data conflict risks | Fence, establish write authority, and follow failover/failback procedures |
| "RTO is a guaranteed ETA to promise customers" | Lost trust if plan slips | Separate targets, observed progress, and next update times |
| "Restore from backup without checking newer transactions" | Loses valid data, duplicates, or corrupts states | Check restore points and reconciliation plans prior to action |
| "Manual workflows need no data controls" | Errors, data leaks, or duplicate business records | Enforce unique IDs, access controls, caps, and reconciliation |
| "Failback immediately when old region recovers" | Overwrites new DR data, triggers second outage | Treat failback as a separate risky planned change |
| "Incident resolved means all fallout is over" | Tickets, backlogs, reconciliation left unowned | Hand off with explicit owners and closure conditions |

## 19. Applied Exercises

### Exercise A — Rollback or DR?

After a deployment, 5xx error rates jump to 25%. Primary region infrastructure and data remain healthy; prior config is compatible and can roll back safely in minutes.

**Question:** Which workflow applies?

**Suggested answer:** Declare and classify incident by impact; prioritize mitigation via verified rollback. No grounds for DR while primary environment works and safe remediation exists. Activate BCP only if essential processes approach tolerance limits or need temporary intake.

### Exercise B — RTO and Activation Timing

A service has a 60-minute target RTO. Disruption starts at 08:00. The DRP takes ~40 minutes from activation until **service flows are verified**. At 08:25, primary recovery lacks a reliable ETA.

**Question:** What happens if you wait another 10 minutes before starting DRP?

**Suggested answer:** Activating at 08:35 plus 40 minutes puts completion around 09:15—**75 minutes after 08:00**, breaching the 60-minute RTO. Even activating at 08:25 projects 09:05, already **65 minutes**. This signals deciding earlier, running parallel prep, activating BCP, and updating comms—never assuming DR can be "sped up" unproven.

### Exercise C — RPO Under Async Replication

Primary region fails at 10:00. Latest confirmed checkpoint in the backup region is 09:53. Target RPO is 5 minutes.

**Question:** Can we claim RPO was met?

**Suggested answer:** The gap is **7 minutes**, exceeding the 5-minute hypothetical target. Inspect actual data freshness and whether 09:53–10:00 transactions can be recovered from other sources. Never claim RPO compliance merely because replication was enabled.

### Exercise D — DR Done, BCP Unfinished

Order API runs cleanly in Region B and new orders are valid. During downtime, staff captured 300 manual requests, with 200 reconciled so far.

**Question:** Can BCP turn off and all tickets close?

**Suggested answer:** Not yet. **100 requests** still need owned reconciliation. Define conditions to return to normal intake, prevent duplicate entries, and support affected customers. The incident may meet restored criteria for the new API if verified, while this fallout remains tracked.

### Exercise E — Non-IT Disaster

Support staff cannot reach the support center due to a local lockdown, while apps and cloud run normally. Users need help processing deadline-sensitive transactions.

**Question:** What should be activated?

**Suggested answer:** Evaluate business continuity because human resources and support capacity are disrupted. Shift to remote work, alternate locations, or backup vendor routing. Do not trigger DRP for healthy IT infrastructure.

### Exercise F — Failback with Unsynced Data

After failover, Region B processed new transactions for 12 hours. Region A comes back up holding only pre-failover data.

**Question:** Should traffic switch straight back to A?

**Suggested answer:** No. Plan data synchronization and verify authoritative data sources, block dual writes, assess risks, and obtain change approval. Fail back only when data and dependencies serve accurately, with backout plans and end-to-end validation.

## 20. End-of-Lesson Checklist: Picking the Right Plan and Confirming Outcomes

When a major disruption occurs, verify:

- [ ] **Incident:** Are impact/risk evidence, scope, timestamps, and appropriate SEV recorded?
- [ ] **Command:** Who serves as IC, DR lead, continuity lead, data owner, communications lead, and backups?
- [ ] **BIA:** Which operations are essential? How does business harm escalate over time?
- [ ] **BCP:** Must minimum service continue via alternate workflows? Do they prevent errors/duplicates and protect data?
- [ ] **DRP:** Can primary recover safely within limits? Is there a truly drilled restore/failover plan?
- [ ] **RTO/RPO/MTPD:** Are targets and measurement baselines clear? Have actual progress and data limits been evaluated?
- [ ] **Dependencies:** Are IAM, DNS, KMS, vendors, networking, monitoring, and runbook access ready in an alternate failure domain?
- [ ] **Data:** Are restore points, authoritative write source, split-brain risk, and unknown-status transactions identified?
- [ ] **Execution:** Do technical actions have executors, stop triggers, backout plans, and timeline logs?
- [ ] **Business:** Do critical journeys work properly? Are MBCO and temporary controls functioning?
- [ ] **Communication:** Were confirmed facts, uncertain scope, safe guidance, and next update time shared?
- [ ] **Recovery:** Were SLIs, end-to-end flows, data, backlog, and stability windows checked before declaring restored?
- [ ] **Fallout:** Do manual requests, tickets, pending transactions, and failback plans have owners?
- [ ] **Learning:** Do blameless postmortems and BCP/DRP/runbook updates plus re-drills have proof of completion?

Remember three complementary questions:

> **Incident response:** Who is affected and how do we cut impact and restore service safely right now?  
> **Business continuity:** Which essential operations must keep running and at what minimum level during disruption?  
> **Disaster recovery:** How must we rebuild technology and data capacity, within what time target and data-loss limit?

A reliable service does more than patch bugs fast. Organizations must **sustain essential operations, recover technology without corrupting data, protect users, and learn from disruptions**. When Incident Command, BCP, and DRP align around a shared impact picture and recovery criteria, DevOps teams handle everything from routine bugs to severe disasters responsibly.
