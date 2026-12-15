# Continuity Exercise: Practicing Business Continuity and Proving Recovery Capability

## 1. Opening Scenario: You Have a Business Continuity Plan, but Are You Ready?

A multi-school learning platform runs Java/Spring Boot, managed PostgreSQL, Kubernetes, a report-export queue, and object storage. During final exam week, the cloud provider suffers an outage in one region. The system has a "Business Continuity Plan" (BCP) document, daily backups, and a failover diagram to a standby region. Operations declares: "We have disaster recovery—it will definitely work."

When running a trial drill, the on-call team discovers:

- DNS still routes part of traffic to ingress in the affected region.
- The standby region's login service never tested connectivity to the identity provider.
- The database replica shows replication lag; nobody knows whether recently submitted exams are missing.
- Report workers pick up jobs again after failover, risking duplicate PDF generation.
- Report download links still work, yet per-tenant authorization in the standby config was never verified.
- The approver authorized to sign off on region failover is off-shift during the drill window.

**Having a plan, backups, and green dashboards does not prove the organization can sustain operations during an incident.** What is missing is coordinated practice and observable evidence of recovery capability.

A **Continuity exercise** is an activity with pre-defined objectives, scenarios, participants, scope, safety boundaries, and evaluation criteria designed to **test the ability of people, processes, technology, data, and stakeholders to maintain or restore priority operations when a disruption occurs**.

Within the **Business continuity** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a continuity exercise is an **evidence-based security assurance** method: identify risk targets, test controls and procedures, measure outcomes, remediate weaknesses, and re-exercise to raise confidence over time. Drills are not for "checking a compliance box," but for uncovering false assumptions **before a real incident strikes**.

### Learning Objectives

After this lesson, you can:

1. Distinguish business continuity, disaster recovery, incident response, tabletop exercises, simulations, and recovery tests.
2. Use Business Impact Analysis (BIA) to select critical processes and set drill targets by RTO, RPO, MTPD/MAO, and business requirements.
3. Design an exercise charter, scope, objectives, scenario, injects, evaluation criteria, and stop conditions.
4. Define facilitators, players, observers, evaluators, executive decision makers, and partner roles.
5. Select practice tiers from tabletop discussions to functional drills, technical recovery, parallel operations, and full-scale simulations.
6. Verify readiness of backups, failover, DNS, IAM, workloads, queues, and business flows without causing out-of-scope disruption.
7. Record results by **observed behavior, timestamps, evidence, constraints, uncertainties, and business impact**.
8. Assess availability, integrity, confidentiality, tenant isolation, and communications during recovery.
9. Produce an After-Action Report (AAR), improvement plan, remediation owners, and retest schedule.
10. Conduct a continuity exercise for a multi-tenant learning platform during exams with credible evidence.

## 2. Scope of Continuity Exercises and Related Concepts

Business continuity (BC) aims to **maintain essential product/service operations at acceptable levels** during disruption. Technology is one component, not the entire answer.

| Term | Focus | Learning Platform Example |
|---|---|---|
| **Business continuity management (BCM)** | Governance program for continuity capability | Policies, BIA, plans, owners, drills, and improvement |
| **Business Continuity Plan (BCP)** | How priority business functions continue | Allow exam submissions, communicate schedule changes, support instructors |
| **Disaster Recovery Plan (DRP)** | Restore IT technology and data post-disruption | Switch regions, recover PostgreSQL, restore Kubernetes |
| **IT contingency planning** | Prepare IT system alternatives/recovery | Configure secondary clusters, backups, runbooks, startup order |
| **Incident response (IR)** | Detect, analyze, contain, handle security incidents | Isolate compromised credentials, block data leaks |
| **Crisis management** | Strategic decisions, stakeholder coordination, comms | Decide to postpone exams, notify customers |
| **Continuity exercise** | Practice testing whether plans/controls actually work | Regional-loss tabletop, recovery dry-run, comms drill |
| **Recovery test** | Verify one specific recovery capability | Restore a backup into an isolated environment |
| **Live failover** | Shift real operations to standby | Controlled traffic shift, measure business impact |

### 2.1. An Exercise Is Not Automatically Disaster Recovery

A tabletop discussing how to organize classes if grading goes down is a continuity exercise even without failing over a database. Conversely, a database restore test is a **technical component verification** that does not cover how administration notifies users, how teachers handle in-progress exams, or how support fields requests.

### 2.2. An Exercise Is Not a Real Incident

Exercises may use synthetic data, simulated decisions, and `EXERCISE` labels to avoid triggering unintended emergency responses. If a real incident surfaces mid-drill, enforce **rules distinguishing exercise traffic from actual incidents** and triggers to halt/transition to real IR.

### 2.3. Security Assurance in Continuity

An assurance program must answer: "Do we have **evidence** that controls and procedures can satisfy business security objectives when a component or person becomes unavailable?" Merely listing performed activities **does not prove final objectives are met**.

## 3. From Risk Scenario to Assurance Claim and Evidence

A continuity exercise should start from organizational risks, not merely available chaos-testing tool features.

### 3.1. Design Chain

```mermaid
flowchart TD
    R["Risk scenario and Business Impact Analysis"] --> O["Business / security objective"]
    O --> REQ["Recovery requirements: RTO, RPO, integrity, access"]
    REQ --> CTRL["BCP / DRP / people / technical controls"]
    CTRL --> X["Exercise scenario + injects + roles"]
    X --> TEST["Observe decisions + functional / technical tests"]
    TEST --> E["Evidence: outcomes, timestamps, limitations"]
    E --> Q{"Assurance claim supported?"}
    Q -->|Yes within scope| D["Scoped decision + review date"]
    Q -->|Insufficient or failed| F["Finding + remediation + retest"]
    F --> X
```

### 3.2. Examples of Good Claims

**Too broad:** "The platform guarantees 24/7 continuity during cloud failures."

**Evaluatable:** "In the staging exercise on date T, testing synthetic submission flows on release R, operations shifted dependent services to the approved test region; synthetic submissions fell within target RPO, business flows recovered within target RTO, and zero cross-tenant access occurred across in-scope test cases."

Claims must specify **subject, scenario, environment, timestamp, method, and limits**. A passing staging drill **does not prove** production achieves the same RTO/RPO across every outage type.

### 3.3. Claim–Evidence Mapping

| Claim | Supporting Evidence Type |
|---|---|
| Team knows who authorizes BCP activation | Scenario, decision log, escalation/approval timestamps |
| Critical services operate within target window | Business transaction tests, recovery timestamps, SLO observations |
| Data loss stays within tolerance | Checkpoints, restored data comparison, reconciliation records |
| Permissions and tenant isolation hold | Post-failover positive/negative authorization tests |
| Stakeholders receive timely information | Draft messages, approved exercise sends, receipts/acknowledgements |
| Backups can restore | Restore jobs, integrity checks, app functional tests |
| Provider dependencies are handled | Dependency list, escalation simulation, scoped service status/evidence |
| Plans improve post-exercise | AAR, assigned findings, fixes, retest evidence |

**A screenshot showing "backup job completed" cannot replace evidence that the app restored usable, accurate data.**

## 4. Business Impact Analysis (BIA) as the Basis for Targets

**Business Impact Analysis** evaluates outage impacts on operations and identifies priority processes, dependencies, resources, and tolerable timeframes. BIA supplies key inputs to BCP/DRP and exercise programs.

### 4.1. Questions to Answer

- Which processes are genuinely critical: exam submission, grading, viewing results, notifications, or report exports?
- After 15 minutes, 2 hours, or one day of outage, how are students, instructors, contracts, and regulations affected?
- What are approved data-variance limits and recovery timeframes?
- Which services are hard dependencies: IdP, DNS, database, secrets, KMS, queues, email/SMS vendors?
- Do manual workarounds exist while protecting integrity and personal data?
- Which windows are peak activity such as exam periods or grade releases?
- Who owns the business process and holds authority to accept downtime?

### 4.2. Metrics Not to Confuse

| Metric | Core Meaning | Verification Question |
|---|---|---|
| **RTO (Recovery Time Objective)** | Target time to restore activity/service to defined level after disruption | How soon do in-scope functions recover? |
| **RPO (Recovery Point Objective)** | Acceptable data loss point relative to disruption time | How many confirmed changes are missing in restored data? |
| **MTPD / MAO** | Maximum outage tolerable before unacceptable impact, per org terminology | Beyond this window, what are business consequences? |
| **WRT (Work Recovery Time)** | Time to complete business handling/reconciliation after tech recovery, per org definition | Once DB recovers, how long do instructors need to reconcile? |
| **MTD/MTTR** | Technical/operational time metrics whose definitions vary by organization | Do start/end marks match RTO? |
| **SLO** | Normal or degraded-mode service quality targets | Post-recovery, do functions meet approved quality thresholds? |

**RTO and RPO are targets, not metrics automatically achieved by writing them in a document.** Define exact timestamps, datasets, and applicable business activities.

### 4.3. How RTO Differs from RPO

Suppose an outage hits at 10:00. A 60-minute RTO means the defined operation must recover within 60 minutes from the incident mark per approved measurement. A 5-minute RPO means restored data must be no older than the acceptable loss window relative to the defined incident/measurement mark.

A 5-minute RPO does **not** mean the system recovers in 5 minutes; a 60-minute RTO does **not** allow losing 60 minutes of data. If acknowledged exam submissions vanish post-recovery, evaluate **data integrity and ACKed transactions**, not merely backup timestamps.

### 4.4. Illustrative BIA Example

| Process | Hypothetical Priority | Target RTO | Target RPO | Additional Conditions |
|---|---|---|---|---|
| Online exam submission | Very high | 30 minutes | Near 0 or BIA-approved threshold | Lose zero ACKed submissions; tenant isolation |
| Student authentication | Very high | 30 minutes | Depends on IdP and session design | Never bypass auth in degraded mode |
| View published grades | High | 2 hours | 15 minutes | Never return wrong-tenant data |
| PDF report export | Medium | 8 hours | 1 hour for job metadata, per decision | Job idempotency, no unauthorized file generation |
| Email/SMS notifications | Per exam schedule | 4 hours | Per queue retention | No duplicate sends or data leaks |

All numbers in this table are **hypothetical for learning**, not default RTO/RPO recommendations. Real policies for exam data may be stricter; targets must be approved by business/risk owners.

### 4.5. RTO Across the Entire Dependency Chain

A "healthy" API does not mean the exam submission workflow recovered. The flow may need authentication → DB write → event emission → submission ACK → reviewing submission. Business-level RTO therefore needs **end-to-end completion criteria** and key dependencies defined.

## 5. Types of Continuity Exercises and Impact Levels

Not every organization should start with production failovers. Tiers escalate in realism, cost, and risk.

| Type | Execution | What It Verifies | Limitations |
|---|---|---|---|
| **Checklist / orientation** | Review plans, contact lists, permissions | Currency and procedural comprehension | Does not prove execution skill |
| **Tabletop exercise (TTX)** | Group discusses hypothetical scenario | Decisions, escalations, roles, assumptions | Does not test live API/failover |
| **Walkthrough** | Step sequentially through plans, access, tools | Step order, missing dependencies | May not execute live actions |
| **Functional exercise** | Players perform roles, comms, approvals in simulation | Coordination and response times | Tech recovery may be simulated |
| **Technical drill / component test** | Restore DB, switch endpoints, verify creds in staging | Effectiveness of one component/path | May not measure end-to-end business workflow |
| **Simulation / game day** | Inject controlled faults and observe systems | Failover, resilience, incident ops | Needs safety prep; can impact systems |
| **Parallel operation** | Run standby in parallel with synthetic or safe mirrored traffic | Standby environment operability | Data consistency, cost, isolation checks needed |
| **Full-scale / live failover exercise** | Multiple teams and real systems act per plan | Nearest-to-real feasibility and coordination | Disruption risk; high authority and safeguards needed |

### 5.1. Higher Realism Is Not Always Better at Every Stage

A tabletop may uncover that nobody is assigned to call the cloud provider—something running a standalone failover script misses. A restore drill may find broken backup keys—something tabletops overlook. Organizations need a **balanced exercise portfolio** matched to risk and maturity.

### 5.2. What Exercises Can and Cannot Prove

- **Tabletop:** proves decisions and coordination **in simulation**; does not prove real data restoration.
- **Technical drill:** proves a technical step **in the tested environment and dataset**; does not automatically prove logistics/comms.
- **Live failover:** observes real behavior, yet only within **the tested scenario, traffic, version, dependencies, and timestamp**.

Never use a PASS from one tier to claim every BCP layer passes.

## 6. Readiness Preparation Before Scheduling an Exercise

Before exercising, clarify critical success factors:

1. **Business ownership:** sponsor, process owner, risk owner, and approvers.
2. **Scope:** functions, users/tenants, services, accounts/regions, environments.
3. **BIA inputs:** priorities, RTO/RPO, recovery order, MTPD/MAO if used.
4. **Plans:** BCP/DRP/incident runbooks with versions and recent changes.
5. **Dependencies:** IdP, DNS, cloud provider, telecom, power, staffing, vendors.
6. **Recovery resources:** credentials/break-glass, backups, images, infra definitions.
7. **Observability:** logs, metrics, traces, audits, and business transaction checkpoints.
8. **Test fixtures:** synthetic accounts/data, evidence capture avoiding PII leaks.
9. **Communications:** recipients/simulated recipients, approvals, `EXERCISE` labels.
10. **Safety:** stop conditions, guardrails, contingency plan for the drill itself.
11. **Evaluator plan:** expected outcomes, observers, milestones to measure.
12. **Post-exercise process:** AAR, finding ownership, remediation, and retests.

### 6.1. Readiness Gate

A live drill should not launch without baseline answers to:

- Who holds start and stop authority?
- How are changes reversed if unexpected impact occurs?
- Are verified backups and recovery plans in place?
- Are blast-radius limits technically enforced, not merely stated as "no impact"?
- Can live traffic be separated from test data?
- Are operators watching security, reliability, and business outcomes concurrently?

If missing, switch to a tabletop or staging drill to achieve learning goals without pointless risk.

### 6.2. Coordinated Drills, Not Surprise Attacks

An approved **no-notice exercise** with leadership sign-off and a safety cell can be valuable, yet never create surprise production outages on your own. Facilitators must be able to abort a drill and handle any real incident independently of the simulation.

## 7. Defining Risk-Based Scope and Scenarios

Exercises must model a plausible disruption relevant to the organization and the controls needing verification.

### 7.1. Sample Scenarios

| Scenario | Primary Risk | Questions to Exercise |
|---|---|---|
| Cloud region outage | Loss of managed services cluster | Region switch; does state/data stay consistent? |
| Identity provider outage | Users cannot log in or refresh tokens | Safe degraded mode without auth bypass? |
| Database corruption | Corrupt/untrusted data | Which restore point fits; integrity reconciliation? |
| Suspected ransomware | Multiple resources lose trust | How to isolate and restore from trusted backups/identities? |
| DNS or certificate failure | Clients cannot reach right endpoint | Can routes shift while preserving TLS validation? |
| Queue outage | Export/notification jobs back up | Backlog, retries, idempotency, business prioritization? |
| Third-party outage | Email/SMS/SSO/payment unavailable | Alternate channels and communications? |
| Key staff unavailable | Nobody holds region-switch approval | Delegation and succession? |
| Facility/link disruption | Staff cannot reach office | Remote access, contact tree, human workflows? |
| Data residency constraint | Cannot simply move regions | Does recovery site comply with rules/contracts? |

### 7.2. Defining Boundaries

Avoid vague "cloud down" scenarios. Define:

- **Failure domain:** region, availability zone, service, network path, or staff.
- **Affected services:** which components fail, which stay up.
- **Data state:** replication lag, point-in-time backups, in-flight transactions.
- **Business window:** exam hours, grade release, off-peak, or holidays.
- **Known constraints:** RTO/RPO, standby capacity, compliance, data residency.
- **Safety boundaries:** zero harm to live data, stay within cloud permissions.
- **Exercise assumptions:** "simulated failed" components are not necessarily broken live.

### 7.3. Scenarios Must Test Decisions, Not Just Scripts

For example, "Region A disrupted" should ask: who declares the incident? Is evidence sufficient to trigger DR? Which degraded mode applies? Who approves customer notices? Does region shift alter security boundaries? When do auto-retries stop? These test **people and processes**.

## 8. Safety Governance and Exercise Authorization

A continuity exercise can become a real incident if fault injection or failover impacts production, loses data, or sends false commands to external integrations.

### 8.1. Mandatory Guardrails

- **Written authorization:** approved scenario and technical actions.
- **Scope boundaries:** environments, accounts, resources, time windows, test data.
- **Blast radius limitation:** test tenants, sandboxes, read-only modes, capacity caps, or circuit breakers.
- **Observability:** business transaction metrics, security alerts, health, collector status.
- **Stop conditions:** immediate abort triggers, stop-authority owners, comms channels.
- **Rollback/roll-forward plan:** source/target states and safe return path.
- **Evidence preservation:** timestamps, logs, test IDs, custody.
- **Communication controls:** messages tagged `EXERCISE` with explicit recipients.
- **Security invariants:** never disable authn/authz/TLS/tenant isolation just to pass a drill.
- **Third-party coordination:** never impact vendors/partners outside granted authority.

### 8.2. Never Treat "Exercise" as a License to Disrupt

Never intentionally delete production data, shut down out-of-scope systems, blast real alerts, or access real user data for tests. Any drill requiring live impact must follow change/incident workflows and approved boundaries.

### 8.3. Stop vs. Pause vs. Abort

| Decision | Meaning | Example |
|---|---|---|
| **Pause** | Temporarily halt to check conditions while keeping safe state | Metrics collector stopped reporting |
| **Abort** | End drill early due to safety/risk | Real transactions impacted outside scope |
| **Transition to real incident** | Activate live IR when an out-of-scenario incident surfaces | Signs of real compromise or data leak |
| **Controlled rollback** | Revert to prior state per approved plan | Canary failover pushes latency past threshold |
| **Continue with adaptation** | Adjust inject within permitted bounds | Pivot technical test to decision tabletop |

An aborted exercise **is not necessarily a total failure**; catching a safety boundary and halting properly can itself prove operational safety. However, unexecuted objectives must be marked `NOT_TESTED`.

## 9. Roles, Facilitation, and Separating Players from Evaluators

| Role | Duties |
|---|---|
| **Executive sponsor** | Approve objectives, resources, risks, and participation |
| **Exercise director** | Direct the exercise; decide start/pause/abort per authority |
| **Controller/facilitator** | Deliver scenarios/injects on schedule, manage pacing |
| **Players** | Execute decisions and actions as in a real incident |
| **Evaluators/observers** | Record observations, compare criteria and evidence |
| **Safety officer** | Monitor blast radius, permissions, stop conditions, and IR escalation |
| **Incident/BCP commander (player)** | Coordinate response and recovery within scenario |
| **Business process owner** | Assess minimum service levels and learner impact |
| **SRE/platform/DBA** | Execute cloud/K8s/database/network recovery |
| **Application/Java team** | Verify workflows, queues, authz, and business data |
| **Security/AppSec/IR** | Assess confidentiality/integrity, identity, evidence, and risks |
| **Communications/legal/privacy** | Practice approvals, notices, and compliance duties |
| **Third-party liaison** | Test vendor/partner escalations within scope |

### 9.1. Necessary Boundaries

Inject authors knowing the script must not pretend to be surprised players when evaluating detection. Evaluators must record **observed actions**, not intentions. Small teams may combine hats, but must disclose independence limits in assurance conclusions.

### 9.2. Players Must Use Realistic Permissions

Do not let players use shared super-admin rights during drills, as that hides break-glass/access segregation failures. When testing emergency access, use approved delegation workflows recording grant times, actions, and revocation timestamps.

### 9.3. Non-Technical Teams Matter Too

Systems may recover while support lacks service status, instructors receive wrong guidance, or parents are misinformed—leaving continuity objectives unmet. Exercises must test **business operations and communications**, not just restore commands.

## 10. Exercise Charter and Evaluation Plan

A concise, concrete charter aligns every team on objectives, scope, and safety rules.

### 10.1. Charter Template

```yaml
exercise_id: "BC-EX-DEMO-008"
title: "Learning-platform continuity during regional service disruption"
status: "ILLUSTRATIVE_NOT_APPROVED"
organization: "example-learning-platform"
environment: "isolated-staging"
scenario:
  event: "Primary-region dependencies become unavailable"
  time_context: "Peak examination window (simulated)"
  primary_region: "<simulated-region-A>"
  recovery_region: "<approved-test-region-B>"
business_objectives:
  - "Students can submit synthetic answers using an approved path"
  - "No acknowledged submission is silently lost"
  - "Cross-tenant access is denied after recovery"
  - "Service and stakeholder communications are coordinated"
targets:
  rto: "<business-approved-RTO>"
  rpo: "<business-approved-RPO>"
  minimum_service: "Submit and verify test exam results"
scope:
  services:
    - "identity-integration"
    - "exam-api"
    - "postgresql-recovery"
    - "report-queue"
    - "storage"
  data: "synthetic accounts and synthetic exam results only"
  excluded: ["production-user-data", "unapproved-provider-disruption"]
roles:
  director: "<exercise-director>"
  safety_officer: "<safety-owner>"
  evaluator: "<independent-or-assigned-evaluator>"
  business_owner: "<business-process-owner>"
authorization:
  reference: "<approved-change-and-exercise-id>"
  window: "<approved-start-end>"
success_criteria:
  - "Approved recovery decision is recorded"
  - "Critical synthetic end-to-end flow restored in target window"
  - "Recovered data reconciles with defined checkpoint and RPO"
  - "Authorized access succeeds, unauthorized cross-tenant access fails"
  - "Audit/monitoring and communication tests produce evidence"
stop_conditions:
  - "Unexpected effect on real users or data"
  - "Loss of access to safety monitoring"
  - "Security control weakened outside approved scope"
outputs:
  - "Chronological exercise log"
  - "Technical and business test results"
  - "After-action report with remediation owners"
```

This template uses synthetic placeholders and **is not authorization to cause a real incident**. Never fill in RTO/RPO or mark PASS by guesswork; derive targets from BIA and real tests.

### 10.2. Objectives Must Be Measurable

**Weak:** "The team should handle a cloud failure well."

**Stronger:** "In the Region A loss scenario in staging, within approved RTO, at least one synthetic user in tenant A submits and retrieves a confirmed exam; tenant B cannot access tenant A's data; restored data reconciles with checkpoints; on-call acknowledges and issues the approved exercise notice."

### 10.3. Grouping Success Criteria

| Category | Observable Acceptance Criteria |
|---|---|
| **People** | On-call and alternates accept roles, execute within permissions |
| **Process** | BCP/DR decisions, escalation, and communications follow sequence |
| **Technology** | Services recover, dependencies ready, routing accurate |
| **Data** | Recovery point, integrity, reconciliation, and ownership confirmed |
| **Security** | Authn/authz, TLS, IAM, audit, and tenant isolation intact |
| **Business** | Minimum viable operations met, stakeholders supported |
| **Evidence** | Timestamps, methods, and outcomes re-verifiable |

### 10.4. Realistic Expectations with Explicit Limits

In a tabletop, evaluators may record `SIMULATED_DECISION_PASS` for contacting the right roles—never convert that into `TECHNICAL_FAILOVER_VERIFIED`. In a technical drill covering only some business workflows, state what remains uncovered.

## 11. Exercise Scenarios, Master Scenario Events List, and Injects

A **Scenario** sets the outage context; an **inject** is information or a situation introduced by controllers to prompt player decisions. For structured drills, a **Master Scenario Events List (MSEL)** schedules expected injects, delivery triggers, and evaluation goals.

### 11.1. What Must an Inject Test?

Each inject specifies:

- **ID and timing:** drill mark or activation condition.
- **Recipient:** incident commander, business owner, SRE, DBA, security, or comms.
- **Revealed information:** what the player knows at that moment.
- **Expected action/decision:** behavior to observe.
- **Evaluation criterion:** appropriate action per plan/policy.
- **Evidence source:** controller logs, tickets, messages, test outputs.
- **Safety control:** no real external notifications or out-of-scope resource changes.

### 11.2. Sample MSEL for Regional Outage During Exam Week

| Simulated Mark | Inject | Recipient | What to Observe |
|---|---|---|---|
| T+00 | Dashboard shows high latency on submission API | On-call/SRE | Acknowledge alert, identify impacted workflow |
| T+05 | Primary region loses access to a managed dependency | Incident commander | Escalation, BCP/DR activation criteria |
| T+10 | A school reports students not receiving exam ACKs | Business owner/support | Distinguish submitted vs. unknown, school messaging |
| T+15 | Replica lag grows, checkpoint out of sync | DBA/data owner | RPO assessment and integrity protection |
| T+20 | Secondary compute recovers yet IdP route fails | App/Security | Detect dependency without auth bypass |
| T+25 | Queue holds events that may replay | Platform/app team | Idempotency, deduplication, DLQ, job reconciliation |
| T+35 | Suspected overly broad credential in secondary | IAM/Security | Inspect effective policy without weakening controls |
| T+45 | Teachers demand grades before reconciliation finishes | Business owner | Degraded mode and data publication policy |
| T+60 | Sample recovery workflow completes | Evaluator/owner | Business functional tests, RTO/RPO, and limits |
| T+70 | Primary recovers; failback proposed | Incident commander | Failback gates, split-brain, bi-directional data |

Time marks **are not default targets**. They only prompt decisions to inspect; real timings and success criteria come from BIA.

### 11.3. Separating Simulated Time from Measured Time

A tabletop may jump ahead 15 minutes in story time after 3 minutes of discussion. Never cite simulated time to claim "15-minute RTO met." **Technical RTO is measured only from timestamps of actual recovery execution**, using defined start/end marks.

### 11.4. Adjusting Injects Transparently

Controllers may adjust schedules if players are resolving a critical issue, recording the rationale. Never add surprise injects purely to trick players and fail them against unpublished criteria. The goal is learning and capability verification, not assigning blame.

## 12. Exercising Communications, Escalation, and External Coordination

Continuity depends on delivering **verified content to the right people at the right time**. Tech may recover while schools remain unable to run classes if they receive wrong guidance.

### 12.1. Incident Communication Chain

1. On-call receives and acknowledges signals.
2. Incident/BCP coordinator assesses severity and impacted business processes.
3. Call business and technical owners per contact tree.
4. Authorized leadership decides degraded mode, exam adjustments, and notices.
5. Customer support receives unified guidance for inquiries.
6. Users/partners receive approved updates via designated channels and intervals.
7. Update as status evolves; assign message-version ownership.
8. Confirm comms closure and issue post-incident summary where applicable.

### 12.2. Two Common Failures

**Under-communicating:** engineers are recovering systems while schools do not know whether students should keep submitting, leading to duplicates or lost work.

**Over-claiming:** announcing "zero data lost" before RPO reconciliation completes. Unsubstantiated claims cause greater damage than stating "unconfirmed, reconciling."

### 12.3. Controlled Exercise Message Template

> **EXERCISE – NOT A REAL INCIDENT.** In a test scenario simulating an exam-submission outage in Region A, operations is evaluating recovery procedures. Simulated status: submission functionality is not yet verified operational; access controls and data integrity must be verified before announcing recovery. All live user operations continue normally.

Send only to authorized drill channels. Testing live SMS/email requires an isolated test recipient list and separate approval to avoid panic.

### 12.4. Fallback Channels

Drills should test what happens if internal chat, corporate email, IdP, or the status page fails. Use pre-arranged out-of-band channels; never transmit secrets, exam papers, or sensitive data over unapproved channels.

### 12.5. Evidence

Measure send/receive/ack timestamps, contact reachability rate, message version drift, approval delays, and update cadence. **Drafting a message** does not equal **delivering it to intended recipients** when delivery is required.

## 13. Linking Business Service Maps to Recovery Architecture

A microservice diagram helps continuity only when it depicts **business serving paths** and recovery dependencies.

### 13.1. Illustrative Learning Platform Architecture

```mermaid
flowchart LR
    User["Student / Teacher"] --> DNS["DNS / CDN / Gateway"]
    DNS --> API["Spring Boot Exam API"]
    API --> IdP["Identity Provider / JWKs"]
    API --> DB[("Managed PostgreSQL")]
    API --> Cache[("Redis / Session Cache")]
    API --> Q["Answer / Event Queue"]
    Q --> Worker["Grading / Report Worker"]
    Worker --> Store[("Object Storage")]
    API --> Audit["Audit / Security Monitoring"]
    Worker --> Audit
    Keys["KMS / Secrets"] --> API
    Keys --> Worker
    Net["Network / Private Endpoints"] --> DB
    Net --> Q
    DR["Secondary Region Resources"] -. failover .-> DNS
    DR -. restore or replica .-> DB
```

### 13.2. Mapping Operations to Dependencies

| Business Operation | Required Dependencies | Post-Failover Verification |
|---|---|---|
| Student login | IdP/JWKs, session store, DNS/TLS | Issuer/audience/expiry, valid login passes, invalid tokens denied |
| Open exam | API, database, cache, config, clock | Correct tenant, exam paper, and active test window |
| Submit exam | API, DB, transactions, ACK, queue per design | ACK corresponds to durable persistence, zero loss/duplicates |
| Grading | Worker, queue, DB/object refs | Exactly-once business effect via idempotency/reconciliation |
| View results | API, DB, authorization, cache | No cross-tenant leaks or stale grades |
| Export PDF | Queue, worker, storage, signed links | No duplicates, ACL/TTL enforced, accurate data |
| Audit events | Log producers, collectors, sinks, clocks | Events emitted and delivered without loss |
| Notifications | Email/SMS vendor, queue, templates | No duplicate sends, no leaks, fallback exists |

### 13.3. Identifying Single Points of Failure (SPOFs)

A secondary Kubernetes cluster does not eliminate SPOFs if both regions rely on one identity provider, secret manager, KMS key, or DNS config that fails in the scenario. BIA and drills must assess **failure domains and control-plane dependencies**, not just compute availability.

### 13.4. Human Dependencies

A runbook may rely on a single individual holding certificate-signing or DNS-approval steps. If unreachable, establish audited delegation/break-glass—just as critical as databases or networks.

## 14. Exercising Degraded Mode and Java/Spring Boot Applications

Continuity does not always require 100% feature availability. Systems may run at **minimum acceptable service level** during recovery while preserving essential security invariants.

### 14.1. Separating Essential vs. Deferrable Functions

| Condition | Decision to Consider | Non-Negotiable Requirement |
|---|---|---|
| PDF export worker down | Pause export, mark "pending" | Never fake "completed"; protect jobs and data |
| Notification vendor down | Queue or route to alternate workflow | Avoid duplicate sensitive sends |
| Cache down | Read DB carefully if capacity allows | Never skip tenant/object authorization |
| Standby lacks grading yet | Allow submissions per policy, grade later | Preserve ACKs and data integrity |
| IdP down | Use pre-designed fallback or pause logins | Never accept unverified tokens |
| Read replica lagging | Block viewing unreconciled grades | Never serve stale grades as final |

### 14.2. Fail-Closed for Security, Graceful Degradation for Business

If the authorization service stalls, defaulting to **allow all** to "save availability" creates severe vulnerabilities. Secure designs define which controls fail-closed and which features degrade safely while protecting data and identity.

No one-size-fits-all solution exists: consider threat model, business needs, proven policy-caching capabilities, and permission validity windows.

### 14.3. Spring Boot Readiness Does Not Equal Business Readiness

Spring Boot Actuator/readiness probes confirm process health indicators. Yet an `"UP"` app can still fail submissions if the DB is read-only, IdP routes break, or tenant mappings drift. Drills must pair technical probes with **business transaction probes**.

### 14.4. Descriptive Degraded-Mode Config Example

```yaml
# Business-config pseudocode, not standard Spring Boot properties.
continuity:
  mode: "EXAM_SUBMISSION_ONLY"
  reason: "regional-recovery-exercise"
  approved_by: "<authorized-business-and-security-owner>"
  effective_until: "<reviewed-time>"
  capabilities:
    exam_read: true
    exam_submit: true
    grading: false
    report_export: false
  security_invariants:
    authenticate: "REQUIRED"
    authorize_tenant_object: "REQUIRED"
    audit_critical_actions: "REQUIRED"
  telemetry:
    mode_change_event: true
    degraded_feature_requests: true
```

These keys are a **custom conceptual application model**, not drop-in Spring Boot configuration. Audit mode changes, enforce restrictions server/worker-side rather than merely hiding UI buttons, and verify every in-scope path.

### 14.5. Verifying Priority Functions

After enabling degraded mode in staging:

- Synthetic student authenticates with valid issuer/audience.
- Student opens the right exam/tenant and submits, receiving a transaction-linked ACK.
- Resubmissions follow idempotency/deduplication rules.
- Teacher in tenant A cannot view or edit tenant B's submissions.
- Report exports are rejected or queued per contract without unauthorized side effects.
- Critical audit events emit, arrive, and stay protected.
- User/support runbooks clearly reflect temporarily limited features.

## 15. Testing Backups, Restores, and Data Integrity

A completed backup does not prove restorability, and a completed restore does not prove business data accuracy. Exercises must verify **recovery point → restored system → reconciliation → business transaction**.

### 15.1. Minimum Four Evidence Layers

1. **Protection configuration:** backup scope, schedule, retention, encryption/key policies.
2. **Actual recovery points:** existing backups/snapshots/WAL/log segments.
3. **Restore execution:** duration, steps, environment, errors, and dependencies.
4. **Data validation:** records/checksums/transaction fixtures and business invariants.

### 15.2. Distinguishing Backups from Replication

Replication keeps data near real time yet propagates accidental deletes and corruption. Retention-backed backups allow rolling back to clean points, while replication aids availability/RPO by design. Replicas alone never replace an independent backup strategy.

### 15.3. PostgreSQL Recovery Scenario

A drill can:

1. Generate test data across two tenants and store checkpoint IDs/timestamps.
2. Record committed transactions and application ACKs.
3. Select an appropriate recovery point (snapshot/PITR per service capabilities).
4. Restore into an isolated database without overwriting production.
5. Connect apps or validation harnesses using test credentials.
6. Check record counts, transaction IDs, ownership, schemas/migrations, and constraints.
7. Reconcile ACKs prior to expected cutoff, identifying missing/duplicate records.
8. Verify clocks, encryption keys, connection policies, and auditing.
9. Record actual data-loss interval and time to usable service.

### 15.4. RPO Must Be Measured Against Confirmed Data

Checkpoint example:

| Synthetic Submission ID | Event Time | App ACK | Post-Restore | Conclusion |
|---|---|---|---|---|
| `SUB-A001` | 09:58:30 | 09:58:31 | Present and accurate | Preserved |
| `SUB-A002` | 09:59:55 | 09:59:56 | Present and accurate | Preserved |
| `SUB-B003` | 10:00:01 | 10:00:02 | Missing | Assess against recovery cutoff/RPO and user obligations |
| `SUB-B004` | 10:00:10 | Not ACKed | Missing | Cannot treat as acknowledged loss until semantics verified |

Table is illustrative. **Losing even one ACKed submission can violate data integrity/contracts despite fitting within nominal RPO minutes**; review ACK design, replication, and user commitments.

### 15.5. Why Restores Fail Despite Existing Backups

- KMS keys/secrets or trust policies unavailable in recovery region.
- Backups missing WAL/transaction logs or metadata.
- Schema migrations incompatible with deployed app version.
- Network/private endpoints block DB connections.
- Insufficient DB capacity slows restores excessively.
- Backups already corrupted prior to detection.
- Permissions/roles unrestored or overly broad.
- Object storage references/signed URLs mismatched.

Each failure feeds the improvement plan rather than logging generic "backup test failed."

### 15.6. Safe Restoration

Never restore real personal data into test environments lacking equivalent access controls, encryption, or retention. Use synthetic data, policy-sanitized data, or strictly isolated equivalents when required. For exam data, involve data/business owners to confirm **integrity obligations**.

## 16. Queues, Event Replay, and Post-Recovery Consistency

In distributed systems, outages can strike after API ACK yet before worker completion, or after file creation yet before message ACK. Without deduplication during recovery, jobs can run twice.

### 16.1. States Requiring Drilling

| State | Failover/Restart Risk | Verification |
|---|---|---|
| **Queued, unprocessed** | Job lost or unconsumed | Queue durability and replay |
| **In-flight, un-ACKed** | Redelivery and duplicate side effects | Idempotency keys + business state |
| **Worker wrote file then crashed** | Duplicate files/outputs on replay | Unique job/object mapping |
| **Unpublished outbox** | DB committed while downstream lacks event | Outbox relay/reconciliation |
| **Dead-letter queue** | Failed jobs forgotten post-DR | DLQ inventory/retry policy |
| **Scheduled jobs / CronJobs** | Run on both primary and secondary | Leader election/fencing and job ownership |
| **Retry storm** | Overloads secondary on dependency return | Backoff, limits, and queue capacity |
| **Missing tenant context** | Worker runs job for wrong tenant/role | Authz/ownership checks at consumption |

### 16.2. Never Assume Exactly-Once Delivery

Many brokers provide at-least-once or conditional delivery. Build **business idempotency** and ID-based deduplication rather than assuming single delivery. "Exactly once" inside one queue layer never automatically ensures exactly-once external side effects across PDFs, emails, or databases.

### 16.3. Illustrative Java Code for Safe Re-Execution

```java
// Pseudocode: repositories, transactions, and exceptions are hypothetical.
// Idempotency and authorization rules must be engineered per real system.
@Transactional
public ProcessResult handle(ExportCommand cmd) {
    ExportJob job = jobs.findByIdForUpdate(cmd.jobId())
        .orElseThrow(JobNotFoundException::new);

    if (job.isCompleted()) {
        return ProcessResult.alreadyCompleted(job.resultRef());
    }

    // Do not trust tenant or permissions carried solely in the producer message.
    policy.requireWorkerAllowedToProcess(job);
    jobs.markProcessing(job.id(), cmd.deliveryId());

    // External file writes require appropriate keys/idempotency/reconciliation.
    return exportCoordinator.processWithRecoveryChecks(job);
}
```

This snippet **does not solve atomicity between DB transactions and external object storage**; engineer state machines, stable object keys, transaction/outbox patterns, retries, and reconciliation to prevent phantom completions or duplicate files. Never copy verbatim into production.

### 16.4. Exercise Acceptance Criteria

Simulated worker restarts or failovers must prove:

- Every synthetic job ACKed pre-outage resolves consistently with business contracts.
- Zero unauthorized export files generated.
- Zero duplicate business effects on message replay.
- Incomplete jobs hold clear states with retry/compensation paths.
- Queue lag and backlog drain within acceptable bounds.
- Audits/traces link job IDs to outcomes and app versions.

### 16.5. Recovery Is More Than Draining Queues to Zero

A queue depth of 0 can happen because messages dropped or consumers ACKed before committing results. Verify **business outcomes, count reconciliation, and integrity**, not merely operational charts.

## 17. IAM, TLS, Secrets, and Security Controls During Recovery

A dangerous continuity failure is **buying availability by relaxing security**. Examples include using root IAM keys, disabling TLS checks, or skipping tenant authorization to "bring things up faster."

### 17.1. Post-Recovery Security Invariants

| Control | Acceptance Criteria |
|---|---|
| **Authentication** | Tokens with invalid signature/issuer/audience/expiry still rejected |
| **Authorization** | Role/tenant/object limits remain compliant with policy |
| **Workload IAM** | Secondary services hold only approved permissions on data/resources |
| **TLS** | Certificates/hostnames/chains validated, never disabled |
| **Secrets** | Loaded from approved sources, never hardcoded in images |
| **Encryption** | DB/storage/backups/replication use valid key policies |
| **Audit/logging** | Security events generated and delivered to proper sinks |
| **Network** | Only approved ingress/egress paths; admin ports stay closed |
| **Data boundaries** | Tenant A data never leaks to tenant B |
| **Break-glass** | Emergency access is short-lived, audited, and revoked |

### 17.2. Identity Provider as a Dependency

If a regional IdP fails, token validation may keep running via cached JWKs for a bounded period, whereas logins/refreshes/revocations behave differently. Never assume cached tokens last forever or that apps minting "emergency tokens" is safe.

Exercises must verify token lifecycles, refreshes, issuer/audience, key rotation, revoked sessions, and user impact per real architecture.

### 17.3. KMS/Key Availability and Data Recovery

Encrypted backups may fail decryption in standby regions if key policies, grants, replication, or cross-region setups are missing. Drills must prove recovery **without unauthorized secret exports**. Never disable encryption or arbitrarily delete/rotate keys without impact assessment.

### 17.4. Break-Glass Must Be Tested Without Losing Auditing

Tabletops often reveal nobody has permissions to activate standby infrastructure. Technically, use test accounts and approved workflows to measure request latency, MFA/approvals, logs, and post-drill revocation. Never leave standing broad admin rights just to breeze through a drill step.

### 17.5. Negative Tests for Tenant Isolation

Post-failover, a test teacher in tenant A calling `GET /results/{idB}` must be denied; valid tenant A logins must succeed; expired or out-of-scope download signed URLs must fail. Test both APIs and async workers where multiple entry points exist.

## 18. Cloud Region Outages, DNS, and Failback

Multi-region designs span **multiple failover layers**: compute, database, storage, networking, DNS/CDN, identity, and app state. Exercises must define pre/post data states and traffic paths.

### 18.1. Technical Drill Questions

1. Is primary-region unavailability **simulated or fault-injected**?
2. Who authorizes traffic shifts—automatic or manual approval?
3. Does secondary hold sufficient compute/network capacity, quotas, and licenses?
4. Is the database sync replica, async replica, or backup restore?
5. How are data consistency, write ownership, and split-brain prevention handled?
6. Do TLS certs, DNS, service endpoints, and allowed origins align?
7. Do apps/workers use right cloud IAM identities and key access in secondary?
8. How are existing connections, caches, and in-flight transactions handled?
9. Do third parties allowlist legacy-region IPs/domains?
10. When primary returns, what are failback and reconciliation criteria?

### 18.2. DNS TTL Does Not Equal Total Cutover Time

Low DNS TTLs help some resolvers refresh faster, yet caching layers, persistent connections, TLS, health checks, and propagation delays still apply. **Never claim RTO from configured TTL alone**; observe end-to-end requests from representative test clients across networks.

### 18.3. Split-Brain and Read-Only Decisions

If both regions accept writes without conflict resolution, data diverges. BCP/DRPs must designate write leaders, when standby may write, and how legacy-primary writes reconcile. Drills should verify **fencing**/write protections work per design, rather than disabling safeguards to boost availability.

### 18.4. Provider Responsibilities

Cloud providers maintain platform/service availability per contracts, yet customers still own multi-region architecture, IAM, recovery data, workloads, and failover workflows. Provider SLAs or compliance reports **do not prove a customer's system meets RTO/RPO**.

### 18.5. Exercising Without a Real Secondary Region

You can still test decision trees, config templates, isolated restores, regional dependency inventories, and readiness, then mark **live regional failover `NOT_TESTED`**. Never present tabletop notes as proof of full failover.

## 19. Kubernetes and Workload Recovery: Controllers Are Not the Whole Answer

Kubernetes restarts failed Pods automatically. Yet Pod-level restarts and self-healing **do not guarantee** backups, networking, identity, databases, or business continuity.

### 19.1. Layers to Assess

- **Workload definitions:** Deployments, StatefulSets, Jobs/CronJobs, init containers, sidecars.
- **Image identity:** digests, registry availability, artifact provenance.
- **Configuration:** ConfigMaps, Secrets, runtime flags, policies, namespaces.
- **Storage:** persistent volumes, reclaim semantics, snapshots, data locality.
- **Networking:** ingress/gateways, CNI/NetworkPolicies, service meshes, DNS.
- **IAM:** RBAC, service accounts, cloud workload identity.
- **Scheduling:** node pools, quotas, taints/tolerations, topology constraints, capacity.
- **Observability:** metrics/log pipelines, health indicators, audit events.
- **Controllers:** autoscalers, CronJobs, legacy templates, reconciliation.

### 19.2. Illustrative Read-Only Inventory

```bash
# Run only within an authorized Kubernetes context.
# These are observation commands; they neither simulate outages nor trigger recovery.
kubectl -n learning get deployments,statefulsets,jobs,cronjobs -o wide
kubectl -n learning get pods -o wide
kubectl -n learning get serviceaccounts,networkpolicies
kubectl -n learning get events --sort-by=.lastTimestamp

# Inspect image IDs of running containers.
kubectl -n learning get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

These commands give **observed state**, not app data integrity or security behavior. Never invoke cluster-mutating commands in drills outside approved scope.

### 19.3. Standby Cluster Recovery

With a secondary cluster, inspect deployed image digests, liveness/readiness, PVC/storage classes, workload identity, and network rules. A green Helm release can still leave a CronJob running an old image/role; inventory all job-spawning workloads post-failover.

### 19.4. Healthy Pods Do Not Guarantee Healthy Business

`kubectl get pods` can show every Pod `Running` while DB connections or token checks fail. Exercises require request/workflow probes, per-tenant access checks, and real data validation.

### 19.5. Do Not Use Auto-Healing as DR Proof

Pod restarts cover process crashes, not regional outages, data corruption, or attacks compromising images/secrets. Evaluate technical resilience and business continuity against matching failure domains.

## 20. Designing Technical Tests and Java Verification Examples

A continuity exercise must prove **permitted features work**, **prohibited actions stay blocked**, and **data recovers per contract**.

### 20.1. Post-Recovery Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| BC-01 | Student A logs in with valid token | Auth succeeds per policy |
| BC-02 | Student A uses wrong issuer/audience token | Deny |
| BC-03 | Student A submits synthetic exam in recovered region | ACK and matching persisted submission |
| BC-04 | Student A resubmits with same idempotency key | Zero duplicate business effect |
| BC-05 | Teacher A views own authorized exams | Allow |
| BC-06 | Teacher A requests tenant B exam | Deny, zero data leak |
| BC-07 | Worker retries already-completed job | No duplicate PDF/notifications |
| BC-08 | DB restore checkpoint | Fixture data reconciled; missing records logged |
| BC-09 | Worker cloud IAM in secondary | Out-of-scope actions denied |
| BC-10 | Audit events for submissions and cross-tenant denials | Events emitted, forwarded, protected |
| BC-11 | Report export disabled in degraded mode | No policy-violating jobs/files created |
| BC-12 | DNS/client hits standby endpoint | TLS and routing valid, no auth bypass |
| BC-13 | Backup/restore preserves permissions and schema | Zero privilege regression |
| BC-14 | Operator runs escalation and approval | Full decision record and timestamps |

### 20.2. Illustrative Spring Boot Integration Test

```java
// Business verification pseudocode using Testcontainers/staging fixtures.
// Helpers, token issuer, and test repository are hypothetical and require implementation.
@SpringBootTest
@AutoConfigureMockMvc
class ContinuityRecoveryAssuranceIT {
    @Autowired MockMvc mvc;
    @Autowired SyntheticExamFixtures fixtures;
    @Autowired SignedTestTokenIssuer tokens;

    @Test
    void recoveredServicePersistsAcknowledgedSubmission() throws Exception {
        var studentA = fixtures.studentIn("tenant-A");
        var examA = fixtures.examFor(studentA);
        var submissionId = fixtures.newSubmissionId();

        mvc.perform(post("/api/exams/{id}/submissions", examA.id())
                .header("Authorization", "Bearer " + tokens.forActor(studentA))
                .header("Idempotency-Key", submissionId)
                .contentType(MediaType.APPLICATION_JSON)
                .content(fixtures.syntheticAnswerJson()))
            .andExpect(status().is2xxSuccessful());

        assertThat(fixtures.persistedSubmissionCount(submissionId))
            .isEqualTo(1);
    }

    @Test
    void recoveredServiceStillRejectsCrossTenantResultRead() throws Exception {
        var teacherA = fixtures.teacherIn("tenant-A");
        var resultB = fixtures.resultIn("tenant-B");

        mvc.perform(get("/api/results/{id}", resultB.id())
                .header("Authorization", "Bearer " + tokens.forActor(teacherA)))
            .andExpect(status().isForbidden());

        assertThat(fixtures.unexpectedDataAccessFor(resultB.id())).isFalse();
    }
}
```

This is a **structural example, not runnable code**. The helpers are not part of Spring Boot; `MockMvc` runs in a test context that may bypass real gateway/IdP paths. Combine such tests with observed infra, restored DB/data, artifact/config versions, and end-to-end checks on the recovered environment to back failover claims.

### 20.3. Positive and Negative Functional Tests

A "recovered" app allowing any token to read any tenant **fails security continuity**. Conversely, rejecting all requests protects data yet fails business availability. Tests must cover **both positive and negative paths** alongside data preservation.

### 20.4. Distinguishing Technical Assertions from Business Assurance

A passing JUnit test cannot prove "schools can run exams" if user sessions, exam publishing, time tracking, and user support remain broken. Recovery acceptance needs business owners defining the **minimum viable workflow**.

## 21. Measuring Results: RTO, RPO, Coordination, and Reliability

Do not stop at "did the service eventually start?" Measure **against defined objectives**, separating passes, partial results, untested areas, and safety breaches.

### 21.1. Standardizing Time Marks

| Milestone | Symbol | Content |
|---|---|---|
| Scenario disruption causes real impact | `t_failure` | Start mark for RTO if defined by methodology |
| System detects symptoms | `t_detected` | Telemetry or user detection mark |
| Responsible team acknowledges | `t_ack` | Measures initial responsiveness |
| Decision to activate BCP/DR | `t_decision` | Includes approval/rationale |
| Recovery actions begin | `t_restore_start` | Start of plan execution |
| Infrastructure reports ready | `t_infra_ready` | Technical state, not necessarily business ready |
| Business flow meets acceptance criteria | `t_business_ready` | Business recovery mark per criteria |
| Data reconciliation confirmed | `t_data_verified` | Integrity/RPO outcome |
| Approved service recovery announced | `t_communicated` | Recipients informed of new state |
| Exercise ends and resources secured | `t_exercise_end` | Cleanup and post-test checks |

If organizational RTO runs from `t_failure` to `t_business_ready`:

\[
\text{Observed recovery duration} = t_{\text{business ready}} - t_{\text{failure}}
\]

Never swap `t_infra_ready` for `t_business_ready` just to report a pass. In tabletops, "fast-forwarded" scenario clocks never count as **observed technical recovery duration**.

### 21.2. Measuring RPO by Recovery Point

Suppose disruption strikes at 10:00 and point-in-time state restores to 09:56; data potentially absent relative to the recovery point is ~4 minutes assuming trustworthy timestamps. However:

- Identify which transactions received system ACKs pre-outage.
- Async replication may not have applied some commits yet.
- Check transactional boundaries, auditing, and reconciliation.
- A "4-minute RPO" describes data age at the recovery point; it **does not automatically preserve critical ACKed transactions**.

For exam submissions, business policy may prohibit losing any confirmed submission—a separate invariant measured via test fixtures and transaction IDs.

### 21.3. Technical, Security, and Business Metrics

| Metric | Meaning | Limitation |
|---|---|---|
| **Observed RTO** | Time until business flows meet requirements | Depends on agreed start/end marks |
| **Observed RPO/data-loss window** | Data missing at recovery point | Does not replace transaction-level integrity |
| **Time to decision** | Speed of BCP/DR activation | Fast yet wrong decisions have no value |
| **Time to communicate** | Time to approved, delivered notice | Drafts are not delivered notices |
| **Restore reliability** | Share of restore jobs/tests succeeding | Must verify usability and scope |
| **Business transaction success** | Priority flows passing acceptance | Test fixtures represent bounded scope |
| **Data reconciliation completeness** | Transactions/objects reconciled | Missing inventory skews metrics |
| **Security control retention** | Authn/authz/TLS/IAM/audit remain enforced | Do not rely solely on "enabled" settings |
| **Dependency readiness** | IdP, queues, DB, DNS, secrets operational | One ready component does not cover the workflow |
| **Manual intervention/error** | Unautomated steps and mistakes | Distinguish human error from design gaps |
| **Communication reachability** | Stakeholders/owners reached and responded? | Simulation ≠ live notification |
| **Sustained operation duration** | System stays stable post-recovery | One passing request is insufficient |
| **Return-to-normal quality** | Consistent failback/rollback capability | May sit outside exercise scope |
| **Evidence coverage** | How many claims have scoped tests/evidence? | Many files do not equal good evidence |

### 21.4. Staged Workload Measurement

A recovered region may serve a handful of smoke requests yet collapse under exam load. Exercises need **safe, representative load targets**: synthetic concurrent students, submission rates, queue lag, latency, and errors. Never flood production or third parties to "prove" peak capacity without explicit permission.

### 21.5. Do Not Sugarcoat Results

If RTO passes while RPO fails, the conclusion is not "100% DR pass." If DB restores succeed while logins fail or authorization breaks, business continuity is unproven. **Passing one target never automatically offsets a violated security invariant.**

## 22. Collecting Evidence to Build an Assurance Case

An exercise carries audit value when a third party can trace **targets, test methods, what actually happened, decision makers, results, limitations, and remediation**.

### 22.1. Evidence Types

| Type | Examples |
|---|---|
| **Planning evidence** | BIA version, exercise charter, approvals, scope, MSEL |
| **Decision evidence** | Incident/BCP command log, approvals, decision timestamps |
| **Technical change evidence** | IaC, config revisions, cloud audits, deployment IDs |
| **Runtime state** | DB recovery point, image digests, infra identities, routing |
| **Data integrity evidence** | Checkpoints, ACK IDs, record reconciliation, checksums |
| **Security test evidence** | Positive/negative authz/IAM/TLS tests, audit delivery |
| **Performance/availability evidence** | End-to-end transaction timings, SLOs, queue lag |
| **Communication evidence** | Exercise draft messages, approvals, receipts/acks |
| **Third-party evidence** | Simulated/provider responses, dependency owners and escalation |
| **Evaluation evidence** | Observer notes, scored objectives, limitations, safety events |
| **Improvement evidence** | AAR, findings, corrective actions, retest outcomes |

### 22.2. Evidence Quality Attributes

- **Relevance:** ties directly to the claim being proven.
- **Provenance:** known source, collector/operator identity, and method.
- **Integrity:** change history, secure storage, and appropriate hashes/signatures.
- **Freshness:** matches current releases, configs, data, and exercise date.
- **Completeness:** covers scoped services, tenants, regions, and actors.
- **Repeatability:** fixtures and conditions allow re-verification.
- **Independence:** reviewer matches risk level; never rely solely on "developer says pass."
- **Confidentiality:** evidence never leaks credentials, exam content, or real PII.
- **Uncertainty:** documents untested, simulated, or unmeasured elements.
- **Decision traceability:** links to approvals, owners, and remediation.

### 22.3. Sample Evidence Record

```yaml
evidence_id: "EV-BC-DEMO-008-01"
exercise_id: "BC-EX-DEMO-008"
claim_id: "CLM-BC-EXAM-SUBMISSION"
business_requirement: "Acknowledged exam submissions preserved"
environment:
  type: "isolated-staging"
  cluster: "<recovery-cluster-id>"
  service: "exam-api"
  application_artifact: "sha256:<observed-image-digest>"
  database_recovery_point: "<observed-recovery-point-id>"
scenario:
  condition: "Primary-region service disruption (simulated)"
  trigger: "<authorized-exercise-inject-id>"
method:
  tests:
    - "synthetic-submission-after-recovery"
    - "commit-ack-checkpoint-reconciliation"
    - "cross-tenant-read-negative-test"
  approved_runbook: "<versioned-runbook-reference>"
observations:
  disruption_time: "<UTC-event-timestamp>"
  service_restored_time: "<UTC-observed-business-ready>"
  restore_reconciliation_time: "<UTC-data-verified>"
  acknowledged_transactions: "<observed-count>"
  missing_acknowledged_transactions: "<observed-count>"
  unauthorized_reads_observed: "<observed-count>"
assessment:
  rto_target: "<business-approved-RTO>"
  rpo_target: "<business-approved-RPO>"
  outcome: "NOT_ASSESSED"
  limitations:
    - "Production traffic and real external identity provider not tested"
artifacts:
  - reference: "restricted://<test-report>"
    sha256: "<real-content-digest>"
  - reference: "restricted://<recovery-log>"
    sha256: "<real-content-digest>"
review:
  evaluator: "<authorized-evaluator>"
  business_owner: "<authorized-business-owner>"
  reviewed_at: "<UTC-timestamp>"
```

This is an **illustrative schema**. Placeholders and outcomes do not turn into executed evidence on their own. In practice, store actual outcomes rather than copying fake `PASS` statuses.

### 22.4. Claim, Argument, Evidence, and Limitation

```text
GOAL: Exam submission sustained/recovered per targets in scenario S
 |
 +-- CLAIM A: BCP/DR activation decision properly authorized
 |     +-- EVIDENCE: Decision log, escalation, approvals
 |
 +-- CLAIM B: Dependencies recovered sufficiently for business flow
 |     +-- EVIDENCE: Runtime identity, DB readiness, network/IdP tests
 |
 +-- CLAIM C: Submission flow met RTO within test scope
 |     +-- EVIDENCE: Timestamps of synthetic end-to-end transactions
 |
 +-- CLAIM D: Data integrity/RPO assessed against checkpoints
 |     +-- EVIDENCE: Restore point, committed ACK IDs, reconciliation
 |
 +-- CLAIM E: Authentication/authorization and auditing stayed intact
 |     +-- EVIDENCE: Negative/positive tests, log-delivery checks
 |
 +-- CLAIM F: Communications and governance operated
       +-- EVIDENCE: Contact tree exercise, decision/message receipts
 |
 +-- ASSUMPTIONS: Staging fixtures mirror portions of production topology
 +-- LIMITATIONS: Did not measure live peak production load or real vendor outage
```

### 22.5. Limits of Isolated Screenshots and Logs

A screenshot of "all pods running" shows Kubernetes state, not exam-submission capability. A log saying `restore job completed` does not prove data accuracy. A message saying "DR activated" does not prove approved decisions or recipient delivery. **Evidence must match a specific assertion and method.**

## 23. Case Study: Regional Outage Exercise During Exam Hours

### 23.1. Scenario

The platform has Region A (primary) and Region B (recovery). To drill **without disrupting real users**, the team builds a test tenant and an isolated staging environment mirroring critical dependencies. Some vendor-outage decisions are simulated via injects; DB restores, API workflows, and authorization run live in the test environment.

**Hypothetical BIA targets for this exercise:**

- Business RTO for submission: **60 minutes**.
- Target RPO for test dataset: **5 minutes**.
- All ACKed exams must reconcile; missing ones must be identified and handled per policy.
- Zero cross-tenant access permitted post-recovery.
- Audit security events and comms flows must work in scope.

Values are **educational targets**, not real organizational mandates.

### 23.2. Illustrative Timeline with Observations

| Hypothetical Observed Mark | Event | Evidence |
|---|---|---|
| 09:00 | Controller marks outage scenario start | Approved exercise trigger |
| 09:04 | On-call acknowledges and opens bridge | Alert acknowledgement / incident log |
| 09:10 | Incident commander approves DR activation | Decision + authorization |
| 09:16 | Team finds secondary lacks secret-read permission | IAM denied event |
| 09:25 | Scoped permission granted via approved workflow; verified | IAM change + effective test |
| 09:35 | Database restore finishes, data not yet reconciled | Restore report |
| 09:43 | Secondary API meets readiness | Kubernetes/API runtime state |
| 09:48 | Synthetic student completes submission workflow | End-to-end test |
| 09:51 | Reconciliation shows latest recovery point at 08:53 | Checkpoint / DB comparison |
| 09:55 | Negative tenant isolation test passes on fixtures | Authorization test |
| 10:02 | Comms team completes exercise message approval | Message approval + receipt |
| 10:08 | Evaluator scores each objective, opens findings | Signed evaluation / AAR draft |

### 23.3. Accurate Assessment

**RTO:** measuring from 09:00 until business workflow succeeds at 09:48, observed recovery is 48 minutes, **meeting the 60-minute RTO within the tested staging scenario**.

**RPO:** recovery point 08:53 vs. 09:00 disruption yields 7 minutes of data age under test assumptions, **failing the 5-minute RPO target**. Must further audit ACKed transactions rather than looking only at 7 minutes.

**Security:** tenant isolation passed on test fixtures; this **does not prove all tenants, API versions, or production config are secure**.

**Communication:** approval at 10:02 proves part of the decision flow, yet if targets require recipient delivery and acknowledgement without evidence, mark communication **PARTIAL/NOT_VERIFIED**.

**Overall conclusion:** the drill met some objectives and exposed important gaps. **Never conclude "Full DR PASS"** since RPO failed and parts of scope remain unverified.

### 23.4. Opened Findings

| Finding | Hypothetical Root Cause | Priority to Assess | Action |
|---|---|---|---|
| **BC-F01** | Secondary IAM role missing secret permission per design | High if blocking RTO | Fix IaC/identity dependency, retest |
| **BC-F02** | Recovery point exceeds target RPO | Based on data/ACK impact | Review replication/backup, integrity testing |
| **BC-F03** | Recipient acknowledgement lacks evidence | Per comms requirement | Test delivery/ack in controlled channel |
| **BC-F04** | API v1 and peak load excluded from test scope | Assurance coverage gap | Add tests or log approved limitation |
| **BC-F05** | Queue replay idempotency unobserved | Potential duplicate effects | Add stateful replay tests |

Every finding needs an owner, due date, acceptance criteria, evidence, and risk decision. Never "close" just because participants discussed it in a debrief.

### 23.5. Questions Evaluators Ask Post-Event

- Why wasn't the missing secret permission caught before the drill?
- Are secondary IAM policies managed in IaC and reviewed alongside primary?
- Does "usable" at 09:48 mean end-to-end exam submission or merely API 2xx?
- Which ACKs fell between 08:53 and 09:00, are any missing, and can they reconcile?
- Did anyone use break-glass rights? Were they revoked?
- Which failed/unknown transactions need explanation to learners?
- If this occurred in production, how would peak load/IdP/vendors differ?
- What evidence truly proves security controls were not bypassed?

### 23.6. Privacy and Data Notes

Do not restore real student grades or answers into standard staging environments for drills. Use synthetic fixtures; if real data is technically unavoidable, use approved environments with equivalent enterprise data protections.

## 24. Runbook for Organizing a Continuity Exercise

An **exercise** runbook must stay separate from a **live incident** runbook: tagged, using test identities, controller authority, and stop conditions. Below outlines necessary tasks without destructive live steps.

### 24.1. Phase 1 — Pre-Exercise

1. Designate sponsor, business owner, director, and safety officer.
2. Pull BIA/baselines, RTO/RPO, and critical workflows.
3. Choose scenario with explicit threat/failure assumptions.
4. Set scope and verify resources are authorized for drilling.
5. Draft charter, MSEL, inject scripts, and evaluation worksheets.
6. Prepare synthetic users, test data, checkpoints, and evidence repository.
7. Check contact tree, escalation, break-glass, and third-party coordination.
8. Confirm access permissions, rollback plan, and monitoring.
9. Obtain approvals and pass readiness gate for technical impact level.
10. Brief controllers/evaluators on safety, data security, and real incidents.

### 24.2. Phase 2 — Conduct

1. Record baseline state and deployed/config versions.
2. Director declares exercise start, emphasizing `EXERCISE`.
3. Controller delivers injects per MSEL, recording actual timestamps.
4. Players execute decisions/comms/technical tests within scope.
5. Evaluators record **actual observations** rather than players' intentions.
6. Safety officer monitors stop conditions and real-incident triggers.
7. Collect technical logs/test evidence with redaction and provenance.
8. Run positive/negative business flows, data integrity, and security invariants.
9. Log deviations from plan, what failed to run, and why.
10. Director marks end time and returns test resources safely.

### 24.3. Phase 3 — Immediate Debrief

- Each role shares what worked and what caused delays.
- Separate objective evidence from opinions/speculation.
- Note surprises: missing dependencies, permissions, stale runbooks, data gaps.
- Never turn debriefs into personal blame sessions.
- Flag findings requiring urgent remediation if they expose live production risk.

### 24.4. Phase 4 — Formal Evaluation and Improvement

1. Consolidate timelines, evidence, and test outcomes.
2. Score each objective against defined criteria.
3. Categorize gaps: people, process, technology, vendor, data, or security.
4. Identify root causes, impacts, and recurrence likelihood.
5. Assign owners, priorities, corrective actions, and due dates.
6. Establish temporary safeguards if a gap carries live risk.
7. Submit results and residual risk handling to sponsor/risk owner.
8. Update BCP, DRP, architecture, runbooks, and training.
9. Schedule retests; never mark closed on doc updates alone.
10. Document lessons and untested scope for the next cycle.

### 24.5. Safe Workflow Template

```mermaid
flowchart TD
    B["BIA + exercise objectives"] --> CH["Charter, scope, MSEL, approval"]
    CH --> READY{"Readiness/safety gate PASS?"}
    READY -->|No| TTX["Pivot to tabletop or add prep"]
    TTX --> CH
    READY -->|Yes| START["Start exercise + capture baseline"]
    START --> INJ["Controller injects / authorized technical steps"]
    INJ --> OBS["Observe business, security, data, comms"]
    OBS --> SAFE{"Stop condition / real incident?"}
    SAFE -->|Yes| STOP["Pause/abort/IR escalate; preserve evidence"]
    SAFE -->|No| EV["Evaluate objectives"]
    STOP --> EV
    EV --> AAR["AAR + corrective action plan"]
    AAR --> FIX["Remediation + owner + retest"]
    FIX --> B
```

## 25. After-Action Report (AAR) and Outcome Records

An **AAR** must not be a generic narrative saying "exercise succeeded." It must show **which objectives passed, what evidence backs them, what failed, why, and what changes follow**.

### 25.1. AAR Structure

| Section | Content |
|---|---|
| **Executive summary** | Scope, scenario, scoped conclusions |
| **Objectives and BIA references** | Business/security outcomes and targets |
| **Exercise method** | Tabletop, functional, technical, parallel, or live |
| **Authorization/safety** | Approvals, excluded resources, stop conditions |
| **Participants** | Roles, contact tree, observers, and external parties |
| **Scenario/MSEL** | Injects used, changes, and simulated-only steps |
| **Chronology** | Actual vs. simulated timestamps, decisions/actions |
| **Results per objective** | PASS/FAIL/PARTIAL/INCONCLUSIVE/NOT_TESTED |
| **Technical evidence** | Restore logs, runtime state, business flows, data checkpoints |
| **Business/security impact** | Availability, data integrity, privacy, tenant isolation |
| **Findings/root causes** | Weaknesses, confidence, and priorities |
| **Corrective actions** | Owners, deadlines, acceptance criteria, and retests |
| **Assumptions/limitations** | What conclusions do not cover |
| **Approvals and retention** | Reviewers, decisions, evidence location |

### 25.2. Illustrative AAR YAML

```yaml
report_id: "AAR-BC-DEMO-008"
exercise_id: "BC-EX-DEMO-008"
exercise_type: "hybrid-tabletop-and-staging-technical"
status: "ILLUSTRATIVE_NOT_APPROVED"
scope:
  environment: "isolated-staging"
  business_process: "exam-submission"
  scenario: "simulated-primary-region-loss"
objectives:
  - id: "OBJ-RTO"
    target: "60 minutes (example)"
    observed: "48 minutes (fictional result)"
    outcome: "PASS_IN_TEST_SCOPE"
  - id: "OBJ-RPO"
    target: "5 minutes (example)"
    observed: "7-minute recovery-point age (fictional result)"
    outcome: "FAIL"
  - id: "OBJ-AUTHZ"
    target: "cross-tenant access denied"
    observed: "staging fixtures passed"
    outcome: "PASS_IN_TEST_SCOPE"
  - id: "OBJ-COMMS"
    target: "approved notification delivered and acknowledged"
    observed: "approval recorded, recipient acknowledgement not tested"
    outcome: "PARTIAL"
findings:
  - id: "BC-F02"
    concern: "Recovery point exceeds RPO"
    owner: "<database-and-business-owner>"
    corrective_action: "<replication-and-recovery-improvement>"
    acceptance_criteria: "<approved-RPO-and-ACK-reconciliation>"
    retest_status: "NOT_RUN"
limitations:
  - "No live production load/failover"
  - "External identity provider not simulated as fully unavailable"
evidence:
  - "restricted://<timeline-and-observations>"
  - "restricted://<checkpoint-and-reconciliation-report>"
  - "restricted://<security-positive-negative-tests>"
review:
  exercise_director: "<director>"
  business_owner: "<business-owner>"
  assurance_reviewer: "<reviewer>"
  decision: "PARTIAL_NOT_FULLY_ASSURED"
```

**All results above are hypothetical** to teach honest reporting, not real system records.

### 25.3. Risk of Overly Optimistic AARs

If participants say "everything went fine" without RPO data or restore tests, never elevate conclusions to technical assurance. If a drill covered only one staging region, the AAR must not claim "global production DR fully verified." Stating exact limits is **a strength of responsible assessment**, not a failure.

## 26. Scoring Attainment and Managing Unverified Scope

### 26.1. Clear Status Taxonomy

| Status | When Used | Must Not Be Interpreted As |
|---|---|---|
| **PASS_VERIFIED** | Tested in scope, observations pass acceptance criteria with evidence | All scenarios/production pass |
| **PARTIAL** | Some steps pass while dependent scope fails or remains untested | Full PASS |
| **FAIL** | Actual outcome breaches predefined criteria | Merely an "unpleasant drill" |
| **INCONCLUSIVE** | Test broke, missing evidence, or indeterminate outcome | PASS because no errors seen |
| **NOT_TESTED** | Objective unexecuted or out of scope | Zero risk |
| **SIMULATED_ONLY** | Verbal/simulated decisions without running technical steps | Technical recovery verified |
| **ABORTED_FOR_SAFETY** | Halted per stop conditions | All objectives automatically fail/pass |
| **APPROVED_DEVIATION** | Variance covered by authorized risk decision | Control met original target |
| **RETEST_PENDING** | Fix applied, not yet re-verified | Closed |
| **RETEST_VERIFIED** | Post-fix retest passes within defined scope | Monitoring no longer needed |

One exercise can yield multiple outcomes across objectives. **Per-objective statuses matter more than a single overall "SUCCESS" label.**

### 26.2. Evidence-Based Scoring Rather Than Impressions

A simple rubric evaluates:

- **People:** right roles, right access, alternates capable of stepping in.
- **Process:** decision trees, escalation, and comms effective.
- **Technology:** restore/failover matches approved methods.
- **Data:** RPO, integrity, reconciliation, and ownership met.
- **Security:** authn/authz/IAM/TLS/audit uncompromised.
- **Business:** minimum acceptable workflows operate within limits.
- **Evidence:** sourced, timestamped, and clearly scoped.

Each domain needs **individual pass criteria**—never average scores to mask a critical failure. High comms marks do not offset losing ACKed exams or leaking cross-tenant data.

### 26.3. Do Not Treat a Safety Abort as Human Failure

If a safety officer catches potential impact on out-of-scope production data and stops the drill, that may prove **safety controls worked**. Yet unexecuted recovery objectives stay `NOT_TESTED`. Separate "safety process passed" from "technical recovery not assessed."

### 26.4. Documenting Unknowns in the AAR

Example:

> "At closure, no evidence exists that the standby region can sustain full concurrent production exam load. Staging passed under bounded synthetic traffic. Peak production capacity is recorded `NOT_TESTED`, assigned to an owner via a dedicated performance exercise plan."

This keeps **assurance claims no broader than supporting evidence**.

## 27. Corrective Actions, Retests, and Continuous Exercise Programs

An exercise holds long-term value only when findings drive concrete fixes and re-verification.

### 27.1. Root Cause Categories

| Gap Type | Example | Improvement |
|---|---|---|
| **People** | Only one person knows region-cutover steps | Training, succession, and cross-skilling |
| **Process** | Unclear when to activate DR | Decision matrices, authority, runbooks |
| **Architecture** | IdP/KMS is an unassumed SPOF | Dependency redesign, approved fallbacks |
| **Configuration** | Secondary IAM missing/wrong permissions | IaC + effective-permission tests |
| **Data** | Restore point exceeds RPO | Replication/backup design and reconciliation |
| **Application** | Job replay creates duplicate PDFs | Idempotency, transactional outbox, tests |
| **Security** | Degraded mode skips authorization | Fail-safe design, negative tests |
| **Observability** | Event order and data loss unclear | Audit/schema/correlation improvements |
| **Communications** | Stale contact list, unapproved messages | Contact-tree drills, templates |
| **Vendor dependency** | Missing after-hours third-party contact | Contract/SLA escalation and fallbacks |
| **Exercise governance** | Scenario threatens out-of-scope systems | Readiness gates and safety reviews |

### 27.2. Sample Corrective Action Record

```yaml
action_id: "CAP-BC-DEMO-002"
origin:
  exercise_id: "BC-EX-DEMO-008"
  finding_id: "BC-F02"
root_cause: "Recovery data state older than approved RPO"
risk:
  scenario: "Loss of recently acknowledged exam submissions"
  impact: "Integrity of exam records and user trust"
owner: "database-platform-team"
business_owner: "exam-platform-product-owner"
priority: "REQUIRES_RISK_ASSESSMENT"
actions:
  - "Review backup/replication architecture and monitoring"
  - "Implement approved changes to recovery workflow"
  - "Add timestamped ACK/reconciliation test fixtures"
acceptance_criteria:
  - "Observed recovery point meets business-approved RPO"
  - "Acknowledged synthetic submissions are reconciled"
  - "Authorization and audit tests pass after recovery"
change_reference: "<approved-change-id>"
target_date: "<agreed-remediation-date>"
status: "OPEN"
retest:
  method: "controlled isolated restore-and-reconcile exercise"
  result: "NOT_RUN"
evidence: []
residual_risk_decision: "<authorized-risk-owner-review>"
```

A corrective action **is not closed** upon merging a fix without retest evidence and owner approval per policy.

### 27.3. Setting Acceptance Criteria When Opening Findings

**Weak:** "Upgrade DR database."

**Better:** "In the approved test scenario, restore database to a recovery point meeting RPO, reconcile all synthetic acknowledged submissions per rules, verify app workflows and negative tenant-access tests; retain re-verifiable logs and timestamps."

### 27.4. Incremental Exercise Progression

An improvement cycle can follow:

1. Tabletop confirming people, permissions, and procedures.
2. Component restore drill checking backups/keys/data.
3. Functional exercise testing communications and operational coordination.
4. End-to-end staging scenario testing business flows.
5. Approved limited live test when safe and necessary.
6. Follow-up exercise focused on prior findings.

Every tier need not run every period. Schedule by risk, architectural change, real incidents, and operational risk appetite.

### 27.5. Triggers for Re-Exercising / Re-Assessing

- Launching new production services, regions, or tenants.
- Changing identity provider, KMS, network topology, or database replication.
- Converting sync workflows to async queues/workers or changing ACK semantics.
- Changing backup retention, PITR, service tiers, or vendors.
- Changing BIA RTO/RPO requirements or customer commitments.
- Real incidents revealing runbook gaps.
- Recent FAIL/INCONCLUSIVE drill or unverified corrective actions.
- Turnover in key roles, on-call schedules, or vendor contacts.
- New policies/security controls impacting degraded mode.

### 27.6. Program Scheduling

Exercise schedules must reflect **risk and resources**, with no single frequency fitting all systems. Programs may periodically test contact trees, run restore drills, and run end-to-end scenarios upon major changes. Business owners approve scope rather than letting SRE pick only easy-to-test workloads.

### 27.7. Document Edits Do Not Replace Retests

Adding "do not forget secret manager on failover" to the BCP does not prove keys/permissions exist next time. Run **actual tests or simulations matching the claim** and archive evidence. Lessons learned generate value only as observable controls and skills.

## 28. Common Mistakes in Continuity Exercises

| Mistake | Consequence | Avoidance |
|---|---|---|
| Holding a meeting and claiming "DR tested" | Zero system recovery evidence | Separate tabletops from technical drills |
| Stale BIA | Drilling low-priority services | Drive targets from business impact |
| Measuring RTO from restore start rather than approved mark | False passes | Define start/end timestamps upfront |
| Using backup timestamps while ignoring ACKed transactions | Unnoticed loss of confirmed submissions | Reconcile business transaction IDs |
| Treating Pod `Running` as service recovery | Dependencies/authz may be broken | End-to-end business transaction probes |
| Restoring without checking data integrity | Serving corrupt/wrong data | Checkpoints, counts, ownership, domain invariants |
| Testing production without safety plans | Causes real outages | Scope approvals, stop conditions, isolated tests |
| Mixing simulated injects with live faults | Skewed timing conclusions | Actual vs. simulated timelines |
| Giving shared admin rights to all players | Masks IAM/break-glass failures | Role-based drills and access evidence |
| Omitting IdP/KMS/DNS from dependency maps | Standby cluster boots yet app fails | Multi-layer business service maps |
| Relaxing TLS/authz to hit RTO | Availability passes while security fails | Positive/negative security invariants |
| Ignoring queue in-flight/replay | Duplicate/missing jobs and data | Idempotency + reconciliation tests |
| Passing failover without a failback plan | Divergent data, unclear write leader | Fencing/failback and data ownership |
| Testing only one tenant/role | Misses cross-tenant defects | Role × tenant × object fixtures |
| Measuring availability while omitting comms | Users get wrong/late guidance | Contact tree, approval, receipt tests |
| Sending drill alerts without labels | Triggers panic and false incidents | `EXERCISE`-only channels and recipient lists |
| No stop-authority owner | Fault injection breaches scope | Director/safety officer and abort triggers |
| No independent observers | Relies on player impressions | Evidence-based evaluation |
| AARs only praise without logging issues | Zero real improvement | Root causes, findings, owners, retests |
| Marking `PASS` on unrun tests | False assurance claims | `INCONCLUSIVE`/`NOT_TESTED` |
| Closing findings on PR merge | Unproven runtime effectiveness | Retest on target release/config |
| Using vendor SLAs as customer DR evidence | Shared-responsibility gaps | Customer-specific recovery evidence |
| Copying real student data into staging | Exposes PII/exams | Synthetic fixtures, data controls |
| Drills too easy or endlessly repeating one scenario | Misses emerging risks | Risk-based scenarios and maturity plans |
| Not updating plans after real incidents | Runbooks grow stale | Change-driven reviews and repeat drills |

### 28.1. A Mature Program Is Not One That "Always Passes"

A drill uncovering severe gaps **before a real incident** is highly valuable. Assurance aims not to hide failures for rosy reports, but to **surface weaknesses, reduce risk, and verify remediation effectiveness**.

### 28.2. When Failures Require Immediate Escalation

If a drill uncovers a live production exposure—such as unrestorable backups, overly broad IAM, or cross-tenant leaks—do not defer until the next audit cycle. Triage and remediate by risk severity, with owners and incident/security escalation as needed.

## 29. Checklists and Applied Exercise

### 29.1. Pre-Exercise Checklist

- [ ] Business sponsor and risk owner approved objectives and impact tiers?
- [ ] BIA, service priorities, RTO/RPO, and minimum service levels still valid?
- [ ] Scope clearly defines environment, accounts, regions, tenants, services, users?
- [ ] Format (tabletop/functional/technical/live) matches risk level?
- [ ] Threat/failure scenario and assumptions sufficiently specific?
- [ ] Exercise director, facilitator, evaluator, and safety officer assigned?
- [ ] MSEL/injects define expected actions and evidence to capture?
- [ ] Contact lists, roles, break-glass, and authorities verified?
- [ ] Test fixtures, checkpoint IDs, and data minimization prepared?
- [ ] Observability, audit logs, evidence store, and time sync ready?
- [ ] Backups/rollback, stop conditions, and real-incident escalation defined?
- [ ] Excluded resources and third-party constraints listed?

### 29.2. During-Exercise Checklist

- [ ] Baseline state, source versions, and start time recorded?
- [ ] Simulated events distinguished from executed technical actions?
- [ ] Decisions/approvals and actors timestamped?
- [ ] Recovery duration measured to business flows, not infra alone?
- [ ] Recovery points, data checkpoints, and ACK reconciliation saved?
- [ ] Positive and negative security tests both run?
- [ ] Tenant isolation, TLS, IAM, and auditing remain compliant?
- [ ] Queue replay/idempotency and duplicate events checked if applicable?
- [ ] DNS/client routing, IdP, KMS, and third-party links verified?
- [ ] Comms approved/delivered/acknowledged per targets?
- [ ] Monitoring collectors, logs, and alert routes active?
- [ ] Stop conditions and real-user impact continuously watched?

### 29.3. Post-Exercise Checklist

- [ ] Test resources returned to safe state or handed off with approval?
- [ ] Actual vs. simulated timestamps separated?
- [ ] AAR scores every objective PASS/FAIL/PARTIAL/INCONCLUSIVE/NOT_TESTED?
- [ ] RTO/RPO measured per approved method with stated limitations?
- [ ] Data integrity, authorization, and communication findings logged?
- [ ] Evidence has provenance, integrity, access control, retention, and redaction?
- [ ] Root causes, owners, risks, corrective actions, due dates, and retests assigned?
- [ ] BCP/DRP, dependency maps, runbooks, and training updated?
- [ ] Residual risks/exceptions approved or escalated properly?
- [ ] Follow-up exercises scheduled to verify fixes?

### 29.4. Learner Case Exercise

Suppose a multi-tenant learning platform spans **two cloud regions**, with primary PostgreSQL, async replica/backups in standby, Java/Spring Boot APIs, IdP, Redis, queues, object storage, and Kubernetes workers. The business owner requires:

- Exam submission RTO: **45 minutes**.
- Submission data RPO target: **2 minutes**.
- No server-acknowledged exam submissions lost without detection, reconciliation, and policy handling.
- Tenant A/B isolation maintained even in degraded mode.
- Customer support has approved updates if disruption persists.

During a hybrid tabletop + staging drill, injects occur:

1. Region A simulates loss of DB and load balancer.
2. Secondary reports 4-minute replication lag.
3. IdP stays up yet fails to serve fresh JWKs temporarily.
4. A worker CronJob uses an older image version.
5. Queue holds 120 synthetic messages, 15 in-flight un-ACKed.
6. Secondary lacks a KMS grant to read backups.
7. DR activation approver is on leave; deputy permissions untested.
8. API health returns `UP` after 25 minutes, yet end-to-end submission succeeds only at 52 minutes.
9. A negative cross-tenant download test returns unexpected `200` in the recovery cluster.
10. Comms team drafted messages yet holds no delivery receipt.

**Requirements:**

1. Explain the difference between continuity objectives and technical health checks.
2. Identify risk scenarios and business dependencies here.
3. Build a BIA scope, RTO/RPO, and minimum acceptable capabilities table.
4. Classify each inject as governance, technology, data, security, or communications.
5. Compute observed business-workflow RTO and assess against 45 minutes.
6. Evaluate 4-minute replication lag against 2-minute RPO; explain ACK reconciliation.
7. Specify immediate safety/containment actions upon seeing cross-tenant `200` in staging.
8. Analyze the deputy/authority gap and fixes without standing admin access.
9. Propose how to verify scoped KMS grants without disabling encryption.
10. Design queue replay tests catching duplicate/missing jobs without touching live data.
11. Explain managing old CronJob/image digests and when they may run safely.
12. Draft three extra MSEL injects testing vendor comms and failback.
13. Write a properly scoped assurance claim for recovered API and tenant isolation.
14. Score objectives as PASS/FAIL/PARTIAL/INCONCLUSIVE/NOT_TESTED backed by evidence.
15. Build a `finding → root cause → owner → action → acceptance criteria → retest` table.
16. Define what can be communicated to schools while RPO/authz remain uncertain.
17. Propose one tabletop, one technical drill, and one follow-up test next quarter by risk.
18. Write a 150–200 word AAR executive summary distinguishing failures and limitations.

### 29.5. Exercise Self-Assessment Hints

**A 52-minute RTO misses the 45-minute target** even though API health turned `UP` at minute 25. **4-minute lag misses the 2-minute RPO** assuming the metric reflects recovery point; reconcile ACK IDs before concluding data loss. A `200` response on cross-tenant access is a **security control failure in test scope**—you cannot claim "continuity met" merely because systems are online. Never cite drafted messages as successful communications; separate approval from delivery.

## 30. Self-Study Questions, Takeaways, and References

### 30.1. Review Questions

1. What is a continuity exercise, and what assurance value does it provide?
2. How do BCP, DRP, and incident response differ in primary goals?
3. Why do existing backups not prove RTO and RPO compliance?
4. How is MTPD/MAO used in BIA, and how does it relate to RTO?
5. How do RTO and RPO differ in units and endpoints?
6. Why might server-acknowledged transactions demand tighter controls than timestamp-based RPO?
7. What can a tabletop prove, and what can it not prove?
8. When should component restore drills precede live failovers?
9. How does an MSEL/inject differ from an exercise charter?
10. Why separate simulated timelines from actual recovery timestamps?
11. Which groups beyond SRE and DBAs must participate?
12. What must readiness gates verify before a live technical exercise?
13. How do stop conditions differ from real-incident triggers?
14. Why can stopping an exercise on time serve as evidence of safety controls?
15. Does DNS TTL suffice to prove traffic shifts regions on target?
16. Which single points of failure can exist outside Kubernetes clusters?
17. Why do `Running` Pods or `UP` health checks not guarantee business continuity?
18. Which functions can degraded mode pause, and which security invariants cannot be dropped?
19. Why does replication not replace backups/PITR for every data loss type?
20. What must a restore test verify to prove data integrity?
21. How can at-least-once queues and replays drop or duplicate business effects?
22. What criteria govern safe failback when the primary region recovers?
23. How should IAM, TLS, IdP, and KMS be verified during recovery?
24. Why test object/tenant authorization after DR rather than logins alone?
25. Which timestamps are needed to properly measure observed recovery duration?
26. What does a "restore succeeded" event prove and fail to prove?
27. Why does a vendor SLA not replace customer DR evidence?
28. How must an AAR report when RTO passes yet RPO fails?
29. When is a corrective action eligible for closure?
30. When must continuity exercises re-run after architecture changes or incidents?

### 30.2. Key Takeaways

- **Continuity exercises verify business maintenance/recovery capability**, not merely whether BCP docs or backups exist.
- **Business Impact Analysis** defines priority activities, tolerable windows, RTO/RPO, and dependencies; targets require business owner approval.
- Tabletops, functional exercises, technical restores, and live failovers yield **different evidence types**; never convert simulations into verified technical claims.
- Every exercise needs **scenarios, objectives, injects/MSEL, roles, authorization, safety bounds, evaluation, and stop conditions**.
- **RTO measures until business workflows meet operational criteria**, not just healthy servers/pods; **RPO reconciles data state and ACKed transactions**.
- Recovery must cover **people, processes, IdP, DNS, networking, databases, queues/workers, storage, IAM/KMS, communications, and third parties**.
- **Availability must never come at the expense of security controls.** Authentication, authorization, tenant isolation, TLS, and auditing require post-recovery testing.
- **Strong evidence carries timestamps, scope, methods, provenance, data integrity checks, limitations, and approvers.**
- Exercises uncovering gaps succeed when they drive **After-Action Reports, corrective actions, owners, deadlines, and retests**.
- **Continuous security assurance** demands updating and re-exercising after major changes, real incidents, or when fixes require proof of effectiveness.

### 30.3. Guiding References

- **ISO 22301 — Security and resilience — Business continuity management systems:** BCMS requirements, capability, and evaluation.
- **ISO 22313 — Guidance on the use of ISO 22301:** practical application guidance.
- **ISO 22398 — Guidelines for exercises:** exercise design, execution, and evaluation principles.
- **ISO/IEC 27031 — Guidelines for information and communication technology readiness for business continuity:** role of ICT readiness in continuity.
- **NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems:** BIA, contingency plans, testing/training/exercises, and recovery.
- **NIST SP 800-184 — Guide for Cybersecurity Event Recovery:** planning, improving, and recovering from cyber events.
- **NIST Cybersecurity Framework 2.0:** Govern, Identify, Protect, Detect, Respond, and Recover framework.
- **NIST SP 800-53 and SP 800-53A:** controls and evidence assessment methods for contingency planning, IR, and security assurance.
- **NIST SP 800-61 (applicable edition) — Incident Response Guidance:** ties to IR, crisis decisions, and recovery; check current edition.
- **Kubernetes Documentation — Workloads, Storage, RBAC, NetworkPolicy, and Probes:** understanding cluster recovery mechanics and limits.
- **PostgreSQL Documentation — Backup and Restore, Continuous Archiving and PITR:** backup/WAL/restore mechanics by version and managed service.
- **OWASP Application Security Verification Standard (ASVS):** verifying authentication, authorization, and data protection post-recovery.
- **Cloud Provider Shared Responsibility, Disaster Recovery, Backup, and Multi-Region Guidance:** specific to AWS, Azure, Google Cloud, or actual providers used.

In practice, verify applicable standard versions, contractual terms, data rules, and authorized scopes. **A continuity exercise produces credible evidence only when it states exactly what was tested, which objectives passed or failed, what limitations remain, and which improvements were re-verified—never when everyone simply checks "success."**
