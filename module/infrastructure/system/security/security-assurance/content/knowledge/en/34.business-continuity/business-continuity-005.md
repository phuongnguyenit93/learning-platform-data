# Continuity Plan: Building Verifiable Business Continuity Plans

An enterprise can lose access to its identity system, data center, payment service, or SaaS provider in the middle of a workday. During the opening hours of a disruption, the critical question is not only "when will servers come back online?" but also **which business operations must continue, at what minimum capacity, who makes decisions, and what evidence demonstrates the fallback plan actually works**.

A **Continuity plan** (often part of a Business Continuity Management – BCM program) is the documented and coordinated mechanism enabling an organization to sustain or restore priority products, services, and processes to an acceptable level during disruption. It covers people, sites, processes, data, technology, suppliers, communications, and return-to-normal criteria. It requires assigned owners, activation criteria, executable action steps, and decision logging.

Within the **Business continuity** chapter of the **SECURITY_SECURITY_ASSURANCE** module, we evaluate plans using **verifiable evidence**: substantiated business targets, identified dependencies, tested procedures, clear accountability, measured response timings/scope, and remediated findings. An approved document that has never been tested is insufficient to prove business continuity capability.

After this lesson, learners can use business impact analysis (BIA) to build a continuity plan; select continuity strategies; write activation and alternate-operation playbooks; validate through scenario-based exercises; assess plans by risk level; and track continuous improvement.

## 1. What Must a Business Continuity Plan Address?

Disruptions do not stem solely from hardware failures. Representative scenarios include:

- **Ransomware or admin account compromise:** systems may still run yet lack trustworthiness to keep processing data.
- **Loss of internet, power, internal network, or work facilities:** staff cannot access tools; alternate devices and workplaces may not be ready.
- **Outage of cloud services, DNS, IdP, payments, or SaaS:** internal app infrastructure may be healthy while external dependencies fail.
- **Data incidents:** inconsistent databases or unverified clean backups require halting writes even while APIs respond.
- **Loss of key personnel:** operators or approvers are unavailable when mode switchovers are required.
- **Supply chain and partner disruptions:** orders can still be accepted yet cannot be shipped, invoiced, or settled.

A continuity plan answers **how operations continue when normal conditions vanish**. Often the answer involves operating under constraints, using manual workflows, or switching to pre-arranged suppliers—not necessarily restoring the entire system immediately.

### 1.1. Distinguishing Related Plans

| Component | Focus | Typical Outputs |
|---|---|---|
| **Business Continuity Plan (BCP)** | Maintain priority operations/product & service delivery at acceptable levels during disruption. | Process priorities, activation scenarios, alternate workflows, assignments, and communications. |
| **Disaster Recovery Plan (DRP)** | Restore IT systems, data, and technical infrastructure after disaster/disruption. | Restores, failovers, RTO/RPO checks, technical runbooks, and return paths. |
| **Incident Response Plan (IRP)** | Detect, analyze, contain, remediate, and investigate security incidents. | Containment decisions, evidence preservation, eradication, safe recovery, and reporting. |
| **Crisis management plan** | Direct severe events affecting multiple departments and stakeholders. | Command organization, executive priorities, crisis communications, and strategic decisions. |
| **Emergency response / life safety** | Protect human life, health, and on-site safety. | Evacuation, emergency aid, emergency contacts, direct hazard control. |

Plans **must coordinate**, not replace one another. For instance, during a ransomware event, the IRP may require isolating databases, the DRP provisions a clean environment, while the BCP lets teams accept requests through another channel and log transactions for reconciliation. If the BCP demands "reopen immediately" while the IRP identifies reinfection risk, teams must use established risk-decision and acceptance governance rather than bypassing safety conditions.

### 1.2. A Plan Is an Operational Capability

A BCP has value when staff can actually locate it while primary systems are down, know who holds activation authority, have viable fallbacks, and can record events. Plans should be exercised with real people, devices, vendors, data, and access permissions; maintain offline copies or independent channels proportionate to risk.

## 2. Business Impact Analysis as Input to the Continuity Plan

**Business Impact Analysis (BIA)** identifies which activities are essential, how outage consequences evolve over time, and minimum resources required to continue service delivery. BIA focuses on business impact, whereas risk assessment typically evaluates threat sources and likelihoods as well. Plans need both.

A BIA cycle typically covers:

1. Listing products/services, processes, and business owners.
2. Identifying customers, contractual obligations, security requirements, safety, and financial/legal/reputational impacts.
3. Assessing impact over time across appropriate outage intervals.
4. Defining minimum operating levels, recovery deadlines, and data-loss limits.
5. Mapping dependencies: staff, technology, information, locations, partners, equipment, and alternate resources.
6. Approving priorities and updating when workflows or risk conditions change.

### 2.1. Time Targets and Service Levels

| Term | Meaning | Use in the Plan |
|---|---|---|
| **MTPD** (*Maximum Tolerable Period of Disruption*; some organizations use MAO – Maximum Acceptable Outage internally) | Maximum outage duration beyond which impacts become unacceptable per defined criteria. | Defines business limits with service owner involvement. |
| **RTO** (*Recovery Time Objective*) | Target time to restore a function or resource to required levels after disruption. | Guides strategy design and response-time testing. |
| **RPO** (*Recovery Point Objective*) | Acceptable time-based data loss upon data restoration. | Drives backup/replication design, protection cadence, and reconciliation. |
| **MBCO** (*Minimum Business Continuity Objective*) | Minimum acceptable product/service level during disruption. | Defines throughput, served segments, and quality conditions. |
| **Alternate mode sustainable duration** | How long fallback procedures can run safely with available resources. | Tests staffing, cost, data accumulation, licenses, equipment, and cumulative risk. |

Illustrative example for order processing: BIA sets MTPD 8 hours, RTO 2 hours, RPO 15 minutes, and MBCO of sustaining at least 40% of normal order volume during the first 4 hours with delayed confirmation. These figures are **hypothetical for design learning**; replace with approved organizational analysis.

**RTO should be set sufficiently inside the business limit**, factoring in detection, activation, mode switching, verification, and lag. MTPD does not automatically equal RTO, and RPO does not measure recovery duration. A service can recover within RTO yet miss MBCO by serving only 5% of orders; or meet RTO yet fail RPO by losing excessive data.

### 2.2. Business-Process BIA Template

| Process | Impact if Stopped | Critical Dependencies | Illustrative Minimum Level | Validator |
|---|---|---|---|---|
| Order intake | Lost revenue, customers unable to buy. | Website/API, identity, product data, comms channels. | Restricted intake, assign unique order ID, notify of possible shipping delay. | Sales product owner. |
| Payment | Incomplete orders, risk of duplicate charges. | Payment provider, API, ledger, bank links. | Never mark "paid" without verification; hold orders in pending state. | Finance process owner. |
| Fulfillment | Order backlog, missed delivery commitments. | Warehouse, shipping partners, addresses, label printing. | Process approved priority batches with data controls. | Logistics operations owner. |
| Customer support | Unable to answer order status or complaints. | CRM, call center, email, order data. | Alternate channel supplies verified status and logs requests. | Support lead. |

A BIA lacking owners or listing only application names is insufficient for a continuity plan. Define **business processes** and customer service conditions before deriving systems to recover.

## 3. Mapping Dependencies and Common Failure Points

A process can depend on visible assets and easily forgotten ones: identity providers, certificates, DNS, licensing servers, approvers, partner APIs, MPLS/VPN links, message brokers, or backup decryption keys.

~~~mermaid
flowchart TD
    A["Maintain order intake"] --> B["Staff and support channels"]
    A --> C["Applications / API"]
    A --> D["Payment and reconciliation"]
    A --> E["Data and governance"]
    C --> F["DNS / IdP / network / secrets"]
    C --> G["Cloud / containers / CI-CD"]
    D --> H["Payment service provider"]
    D --> I["Ledger / message queue"]
    E --> J["Backup / logging / audit"]
    E --> K["Process owner / approvals"]
~~~

From this map, ask:

- Does the standby system **share an IdP, admin tenant, DNS, region, encryption keys, or internet links** with the primary system?
- Do backup vendors depend on the same underlying third-party infrastructure? Separate contracts do not guarantee avoiding a single failure point.
- Do alternate staff have permissions, devices, instructions, and communication channels when the primary system is isolated?
- What data does the manual process need to start, and when does that data become too stale?
- Which resources face bottlenecks: licenses, storage, quotas, on-call staff, call-center seats, or connection limits?
- Do any fallback actions heighten data-leak risk, duplicate transactions, integrity loss, or approval bypasses?

### 3.1. Dependency Register

Record each dependency with owner, failure points, alternate options, switchover duration, and test evidence. For example, switching payment processing to Partner B is viable only if legal terms, token setup, transaction-status mapping, webhook paths, reconciliation, and minimum load have been tested; never treat "having a standby contract" as proof of successful switchover.

Inventory scope should cover **upstream** (inputs required for the process) and **downstream** (affected customers/processes), including SaaS integrations and non-IT functions.

## 4. Risk Analysis and Selecting Continuity Strategies

A continuity strategy should be evaluated on meeting MBCO, RTO/RPO, security risk, dependency independence, cost, and sustainability over the expected outage window.

| Strategy | When Appropriate | Factors Requiring Verification |
|---|---|---|
| **Controlled manual operation** | Function can continue temporarily at bounded volume. | Recording forms, authorization, headcount, data quality, security, and post-recovery reconciliation. |
| **Alternate site/staff** | Loss of building, power, devices, or primary operations team. | Personnel safety, access rights, devices, network, shifts, reachability. |
| **Standby infra / failover** | IT services require fast restoration. | Independence, synced data, access checks, capacity, standby environment security. |
| **Restore from backup** | Recovery time fits restore duration. | Clean backups, decryptability, consistent data, restore tests, and actual RTO/RPO. |
| **Alternate supplier** | Primary dependency suffers prolonged outage. | Contracts, actual availability, data compatibility, access rights, data protection, and switchover tests. |
| **Service reduction / customer prioritization** | Temporary capacity cannot handle all transactions. | Transparent priority policy, MBCO, user protections, and return-to-normal mechanism. |
| **Pause high-risk actions** | Data/identity or security controls are untrusted. | Pause approval, communications, verification workflow before reopening. |

**Strategies must reduce overall risk.** Failing over to a standby sharing compromised credentials can spread an incident. Recording customer data in personal spreadsheets during manual intake increases leak risk and breaks auditability. Fallback methods must preserve data protection, authentication, approvals, and post-outage access revocation.

### 4.1. Multiple Continuity Modes Rather Than "On/Off"

A service can operate across graded modes:

1. **Normal:** operations and controls run at baseline levels.
2. **Degraded:** retain safe core functions, throttle traffic, or pause non-essential tasks.
3. **Manual/alternate:** operate under alternate procedures at measured capacity.
4. **Suspended for safety:** pause functionality when data safety or accuracy cannot be ensured.
5. **Restoring:** test and gradually shift back to the primary system.
6. **Normal resumed:** acceptance and reconciliation completed, accountability handed back.

Modes can be activated selectively per process. For example, viewing orders stays available while payment creation pauses to prevent erroneous charges.

## 5. Plans Need an Executable Structure

A practical continuity plan must give assigned personnel enough detail to execute under pressure without guessing. Minimum sections:

| Plan Section | Mandatory Content | Usability Evidence |
|---|---|---|
| **Scope/version/owner** | Covered services, processes, assets, geographies; version, approver, review date. | Control register, approval history, distribution list. |
| **Assumptions and limits** | Covered scenarios, potentially missing dependencies, strategic constraints. | BIA, risk assessment, exercise results, exceptions. |
| **Activation criteria** | Triggers, disruption severity tiers, decision criteria, activation authority. | Decision logs, scenario activation drills. |
| **Roles and contact tree** | Commander, execution teams, alternates, out-of-band channels. | Call-tree drills and contact confirmations. |
| **Recovery priorities** | MBCO, RTO/RPO, recovery order, dependency checkpoints. | Approved BIA, service maps. |
| **Continuity procedures** | Concrete actions, pre/post conditions, checkpoints, forms, and rollback. | Runbooks, walkthrough/drill results. |
| **Security/data controls** | IAM, auth, sensitive data, logging, approvals, anti-duplication. | Config evidence and control tests. |
| **Communications** | Audiences, channels, cadence, message approvers. | Message templates, alternate-channel test results. |
| **Return to normal** | Recovery criteria, backlog reconciliation, revoking temp access, handover. | Sign-off checklists, reconciliation results, recovery records. |
| **Testing and maintenance** | Exercise calendar, success criteria, finding owners, drift triggers. | Exercise reports, action trackers, update history. |

Maintain plan copies accessible **when primary plan repositories are down**, such as access-controlled offline copies or an independent vault. Offline copies must not expose login secrets, recovery codes, or unnecessary sensitive data.

### 5.1. Writing Specific Actions

Writing "contact infrastructure team to switch to standby" is inadequate. An actionable step includes:

- Trigger and preconditions.
- Primary executor and alternate.
- Systems/tools/docs to use and where to access them.
- Ordered actions with hard boundaries not to exceed.
- Expected outcome and verification method.
- Error branch, escalation contact, and stop conditions.
- Evidence to retain, timestamps, and validator.

Example: "When the payment API fails beyond the approved threshold, the Operations Lead confirms status via health checks and the provider channel, the Finance Owner confirms pending-order policy, and the Product Owner authorizes switching payments to pending mode. Expected outcome: never mark a payment successful without confirmation; assign every request a unique idempotency key. Once systems return, the Finance Owner reconciles pending transactions before re-enabling new payment creation."

## 6. Activation, Escalation, and Command During Disruption

BCP activation should not wait until root cause is 100% determined. Activate based on **current and projected impact**: critical workflows halted beyond thresholds, untrusted systems, imminent RTO breach, or inability to achieve MBCO.

~~~mermaid
flowchart TD
    A["Log disruption and assess impact"] --> B{"Risk of breaching BIA thresholds?"}
    B -->|Not yet| C["Monitor, handle normally"]
    B -->|Yes| D["Escalate to Incident / Continuity Lead"]
    D --> E["Assess safety and resources"]
    E --> F{"Alternate option suitable?"}
    F -->|No| G["Degrade service / pause risky functions"]
    F -->|Yes| H["Approve BCP activation"]
    H --> I["Assign tasks, notify, execute runbook"]
    G --> J["Re-evaluate periodically"]
    I --> J
    J --> K{"Ready to return to normal?"}
    K -->|Not yet| E
    K -->|Yes| L["Reconcile, accept, hand over, improve"]
~~~

### 6.1. Incident/Continuity Command

Designate a coordinator, business decision maker, security lead, technical executors, communications lead, and scribe. Roles may be combined depending on company size, yet **decision authority** must be unambiguous. If the primary lead is unreachable, the plan must specify alternates and escalation timeouts.

During security incidents, IR has authority to warn about untrusted system states; business owners decide minimum service levels and acceptable risk within their authority. Conflicts affecting safety or compliance must escalate to executive decision structures defined in the plan.

### 6.2. Decision Log Template

~~~text
Timestamp (UTC):
Incident ID:
Current status / scope:
Affected services and users:
Assessment of RTO/MBCO breach risk:
Options considered:
Safety and data conditions:
Decision (activate / restrict / suspend):
Approver and rationale:
Executor and deadline:
Next review checkpoint:
Evidence links:
~~~

Log timestamps, information sources, and evolving decisions across review cycles. During real incidents, certainty grows over time; clearly separate confirmed facts, assumptions, and unknowns.

## 7. Data Protection and Security in Fallback Mode

Business continuity directly involves **confidentiality, integrity, and availability**. Picking fallback options solely for availability can compromise security or corrupt data.

| Situation | Specific Risk | Controls to Verify |
|---|---|---|
| Staff working from alternate sites | Unmanaged devices, untrusted Wi-Fi, unauthorized data sharing. | Identity/MFA, authorized devices, comms channels, RBAC, and logging. |
| Manual transaction recording | Data entry errors, duplicate transactions, unauthorized operators. | Sequentially numbered forms, two-person checks per policy, secure storage, reconciliation, and purging temp copies. |
| Using standby suppliers | Data transfers outside contract scope, overly broad API keys/permissions. | Data terms, least privilege, secret governance, operation logs, and revocation plan. |
| Cloud/DR region switchover | Shared backups or permissions with compromised region; residency issues. | Verify trust boundaries, permissions, keys, data processing locations, and monitoring. |
| Temporarily skipping an auth step to keep service up | Higher fraud/takeover risk. | Never relax critical controls arbitrarily; restrict features or require time-bound risk approval. |
| Data restoration after ransomware | Reinfection, failed backups, inconsistent data. | Clean rebuilds, tested restores, token/permission review, integrity checks, and heightened monitoring. |

### 7.1. Temporary Data Classification

When using paper forms, spreadsheets, shared files, or alternate channels, define which fields may be recorded, storage location, access controls, retention limit, and re-entry workflow. Avoid capturing payment card numbers, passwords, tokens, or unnecessary personal data. Prepare **pre-approved templates** ahead of time rather than inventing ad-hoc sheets mid-outage.

### 7.2. Preventing Duplicate Transactions and Integrity Loss

In distributed systems, disruptions leave clients unsure whether a transaction completed. In fallback mode, enforce unique transaction IDs, idempotency keys where supported, *pending* states rather than guessing success, and reconciliation upon primary restoration. Even manual-channel records need unique IDs and verification sources.

### 7.3. Preserving Security Evidence

If an outage stems from suspected intrusion, never invoke BCP to wipe logs, overwrite evidence, or re-enable isolated accounts without consulting IR. Any step risking evidence destruction must follow investigative authority and protocols. Alternate workflows may activate in an independent zone while the suspected zone remains preserved.

## 8. Phased BCP Operational Workflow

A usable plan outlines phases from pre-incident readiness to post-acceptance review:

### Phase A — Preparedness (Pre-Disruption)

- Approved BIA and risk assessment with assigned process owners.
- Defined MBCO, RTO/RPO, dependency map, and alternate modes.
- Standby staff, contact rosters, devices, licenses, and independent comms ready.
- Versioned scenarios and runbooks accessible when primary systems are unavailable.
- Prior test results, limitations, and finding closure plans tracked.

### Phase B — Detection, Assessment, and Activation

- Record disruption start time, scope, and information quality.
- Project impact against BIA milestones and trigger escalation.
- Assess risks to people, data, customers, and system trustworthiness.
- Decide strategy and service level; assign owners.
- Communicate via approved channels; open decision log and update cadence.

### Phase C — Operate Alternate Mode

- Execute runbooks at approved scale.
- Measure switchover duration, throughput, latency, error rates, backlog, and customer impact.
- Maintain access controls, transaction logging, auditing, and incident detection.
- Monitor remaining dependencies and sustainability of the alternate mode.
- Escalate if capacity drops below MBCO or risk exceeds approved thresholds.

### Phase D — Restore, Reconcile, Return

- Verify primary system trustworthiness, data consistency, and tested cutback paths.
- Sync data from temporary channels, catching duplicates or missing transactions.
- Shift traffic and features in stages with safe rollback.
- Revoke temporary permissions; decommission standby gear/vendors per policy.
- Obtain sign-off from business owners and security leads where applicable.

### Phase E — Learning and Maintenance

- Compare targets against actual outcomes; analyze root causes and BCP effectiveness.
- Update BIA, runbooks, contact lists, contracts, and training.
- Close findings with evidenced retests; schedule re-drills upon major changes.
- Track residual risks until resolved or time-bound accepted.

## 9. Communications and Managing Expectations

Operators, executives, employees, customers, partners, and reporting entities need tailored information. Plans must designate **authorized spokespeople**, verified facts, available channels, and update cadences.

| Audience | Core Content | Typical Owner |
|---|---|---|
| Continuity/Incident command | Impact, service level, risks, decisions, deadlines, and fallback options. | Continuity Lead, Incident Lead. |
| Business staff | Temporary workflows, permitted/prohibited actions, forms, and support contacts. | Business Process Owner. |
| Customers | Restricted features, usage guidance, next update time, and alternate channels. | Communications / Customer Operations. |
| Suppliers and partners | Affected dependencies, switchover plans, responsibilities, minimum coordination info. | Vendor Owner / Operations. |
| Legal, privacy, compliance | Contractual/regulatory obligations and relevant evidence where applicable. | Legal / Privacy / Compliance. |

Never present recovery ETAs as guarantees without evidence. Distinguish **confirmed facts**, **under investigation**, **conditional estimates**, and **next actions**. When corporate email/chat goes down, pre-test alternate channels: phone, independent hotline, or controlled backup messaging.

### Short Notification Template

~~~text
Incident ID:
Updated at:
Affected services:
Current operating mode (normal / degraded / alternate / suspended):
Confirmed impact:
Safe action guidance:
Unknowns / under investigation:
Next update condition/time:
Contact point:
Message approver:
~~~

Communications drills must test scenarios where admin accounts are locked, contact lists reside inside a downed SaaS, or the primary comms officer is absent.

## 10. Assurance Evidence for a Continuity Plan

BCP-related security controls should be specified as **objective → pass criteria → measurement method → evidence → owner**.

| Illustrative Control ID | Control Objective | Verification Criteria and Evidence |
|---|---|---|
| **BCP-BIA-01** | Critical processes have current, approved BIAs. | Process catalog, time-based impacts, MTPD/RTO/RPO/MBCO, owner sign-off, review history. |
| **BCP-DEP-01** | Key dependencies and single failure points are identified. | Dependency map, vendor inventory, shared identity/network/region analysis, and tests. |
| **BCP-STR-01** | Alternate strategies can achieve minimum service levels. | Measured capacity, drill results, resource availability, and fallback plans. |
| **BCP-ACT-01** | Plans activate under proper authority during disruption. | Call-tree tests, activation logs, decision logs, and drill minutes. |
| **BCP-SEC-01** | Alternate mode maintains appropriate security controls. | IAM checks, logs, data protection, transaction authorization, and compensating controls. |
| **BCP-COM-01** | Stakeholders receive timely guidance via working channels. | Delivery/receipt logs, out-of-band channel tests, content approvals. |
| **BCP-EXE-01** | Plans are exercised against targets and key scenarios. | Test scenarios, criteria, measured timings, PASS/FAIL/INCONCLUSIVE results, findings, and retests. |
| **BCP-RET-01** | Return to normal preserves data and permissions. | Reconciliation results, temp access revocation, sign-off, and post-incident review. |
| **BCP-MNT-01** | Plans stay current when tech, vendors, or processes change. | Version history, change triggers, owner reviews, and distribution of updates. |

These IDs and criteria are instructional examples. Assessment cadence, thresholds, and scope must derive from organizational risk and approvals rather than arbitrary default standards.

### Evaluation Conclusions

- **PASS:** scoped, sufficiently fresh evidence proves mandatory criteria were satisfied in testing.
- **FAIL:** tests or incidents show requirements were missed—e.g., switching to alternate mode took 3 hours vs. 2-hour RTO, or data controls failed.
- **INCONCLUSIVE:** insufficient evidence, untested scenarios, unverified dependencies, or untrusted telemetry.
- **NOT_APPLICABLE:** criterion genuinely does not apply, with confirmed rationale.

A **risk acceptance** decision may permit conditional operations, yet does not turn a FAIL into a PASS. Restrictions must specify owner, expiration, compensating controls, and re-evaluation schedule.

## 11. Exercising the Continuity Plan and Measuring Results

**Exercises are the primary way to prove executability.** Reading documents catches logic flaws, yet never proves people, devices, data, and partners can execute under real pressure.

| Test Type | Execution | Value and Limitations |
|---|---|---|
| **Checklist review / walkthrough** | Owners step through instructions, verify contacts and docs. | Catches missing steps; does not prove execution under load. |
| **Tabletop exercise** | Roles discuss scenarios, decisions, and escalation flows. | Tests decision authority, assumptions, and coordination; barely tests live system speed. |
| **Functional drill** | Execute one concrete task such as call tree, hotline routing, sample reconciliation. | Measures real execution of part of the plan. |
| **Technical recovery/failover test** | Controlled restore, region shift, or infra change. | Measures technical capacity; insufficient to prove end-to-end business workflow. |
| **End-to-end continuity exercise** | Combines people, business, partners, tech, and data within clear bounds. | Closest to real conditions, higher cost/risk; needs monitoring and abort triggers. |

### 11.1. Test Scenarios Need Assumptions and Injects

Effective drills include: primary service loss, missing key personnel, corporate chat unavailable, a standby dependency misbehaving, or a security event requiring extra backup vetting. Scenarios need **objectives**, **initial state**, **start time**, **injects**, **expected actions**, **safety limits**, and **output evidence**.

For instance, a call-tree drill measures activation latency, reach rate, whether alternates accept roles, and accuracy of instructions. A tabletop rated PASS for role clarity does not prove system RTO because no data shifted or service resumed.

### 11.2. Safety Conditions During Exercises

Do not deliberately shut down full production services or delete data just to "test realistically" without formal approvals, rollback plans, and blast-radius limits. Use representative test environments, simulated dependency failures, or alternate workflows with safe test data. Document differences from production so conclusions never exceed evidence.

### 11.3. Metrics and Findings Table

| Metric | Illustrative Expectation | Evidence |
|---|---|---|
| Activation latency | Below plan threshold. | Activation events, timestamped decision logs. |
| Contact success | Required roles and alternates acknowledge. | Acknowledgements / call logs per policy. |
| Time to MBCO | Process reaches minimum capacity before RTO. | Processed order rate, activity logs, transaction count reconciliation. |
| Data integrity | Zero unmanaged missing/duplicate transactions per criteria. | Transaction IDs, reconciliation reports, check outputs. |
| Security control continuity | Alternate-mode permissions and auditing satisfy criteria. | IAM checks, synthetic audit events, effective permission audits. |
| Customer communication | Notifications sent/received by right audiences at set marks. | Approved copy, channels, send logs, and confirmations. |
| Return-to-normal readiness | Backlog reconciled and temporary permissions revoked. | Business sign-off, change/tickets, post-incident report. |

### 11.4. Risk of False Conclusions

A test confirming only that a hotline rings does not prove staff can handle full call volume. A pre-announced scripted drill may run faster than an unexpected outage. Reports must therefore state **volume, dataset, participants, timing, simulated delays, and untested portions**.

## 12. Structured Continuity Plan Example

The YAML example below depicts a continuity plan for an order-processing service to illustrate required fields. This **is not a standard schema or software deployment manifest**.

~~~yaml
plan:
  id: "BCP-ORDERS-EXAMPLE-005"
  version: "1.0"
  status: "APPROVED_FOR_EXERCISE"
  business_service: "Order processing"
  environment: "production"
  owner: "Head of Commerce Operations"
  approved_at_utc: "2026-11-28T04:00:00Z"
  next_review: "after-major-change-or-scheduled-review"

bia:
  mtpd_minutes: 480
  rto_minutes: 120
  rpo_minutes: 15
  mbco:
    minimum_capacity_percent: 40
    allowed_functions:
      - "Accept orders with unique identifiers"
      - "Lookup confirmed status"
    suspended_functions:
      - "Confirm unreconciled payments"
  priority: "HIGH"

dependencies:
  required:
    - "Identity provider"
    - "Order ledger / data store"
    - "Messaging and customer communications"
  external:
    - "Payment service provider"
  shared_failure_checks:
    - "Verify IdP independence of the fallback option"
    - "Verify network paths and DNS providers"

activation:
  trigger: "Risk of breaching MBCO/RTO or primary source untrusted"
  decision_owner: "Continuity Lead"
  security_consulted: "Incident Response Lead"
  alternate_mode: "restricted-order-intake"
  communication_channel: "approved-out-of-band-channel"

operation:
  accountable: "Commerce Service Owner"
  responsible_team: "Business Operations"
  data_recording: "approved-restricted-form"
  unique_transaction_id_required: true
  do_not_mark_payment_success_without_confirmation: true
  escalation_on_capacity_drop: true

return_to_normal:
  prerequisites:
    - "Primary system accepted for functionality and security"
    - "Temporary orders reconciled"
    - "Primary logs and alerts operational"
  revoke_temporary_access: true
  business_signoff_required: true

exercise:
  scenario: "Payment provider outage plus identity outage"
  last_result: "NOT_TESTED"
  evidence_location: "restricted-evidence-store/BCP-ORDERS-EXAMPLE-005"
  finding_owner: "Business Continuity Coordinator"
~~~

All timeframes, the 40% figure, IDs, owners, and chosen fields are **hypothetical**. `APPROVED_FOR_EXERCISE` only states this template is approved for drilling; `NOT_TESTED` shows operational capability remains unproven. Never treat a populated plan as production-ready solely because fields are filled in.

### 12.1. Adding Sub-Runbooks per Process

The master plan should not embed an unmaintainable list of commands. Each alternate procedure can link to a **versioned runbook** containing start triggers, approved commands/steps, forms, data checkpoints, contacts, and rollback. Ensure every linked document remains reachable during the stated outage scenarios.

When using document management tools, retain approved versions and change history. When updating emergency contacts or URLs, verify operators actually hold updated copies; a plan "accurate in the repository" while responders hold stale printouts remains a risk.

## 13. Continuous Monitoring, Metrics, and Plan Maintenance

A BCP becomes outdated after architectural changes, vendor migrations, market expansions, staff turnover, or data reclassification. Review on schedule and upon trigger events.

Metrics to track:

- **BIA coverage:** share of critical processes with valid, approved BIAs.
- **Plan coverage:** share of processes with plans and runbooks meeting minimum criteria and assigned owners.
- **Dependency coverage:** share of critical dependencies with fallback plans and verified confidence levels.
- **Exercise completion:** share of planned drills executed in the period, specifying tier and scope.
- **Objective achievement:** count of exercises meeting RTO, RPO, and MBCO within measured scope.
- **Communication readiness:** share of contact roles/alternates confirmed in the period.
- **Action closure:** share of drill findings remediated and retested, plus overdue items by risk severity.
- **Evidence freshness:** age of latest validation compared against approved risk cycle.

For example, out of 20 critical processes, 18 have approved plans, yet only 12 were exercised end-to-end for actions and service levels in the period. Report **plan coverage = 18/20 = 90%** and **tested coverage = 12/20 = 60%** by definition. Never conclude "90% of processes are ready" when 18 plans have not been proven executable.

### When Are Out-of-Cycle Updates Required?

- Changes in RTO/RPO/MBCO or business priorities.
- New systems, cloud accounts, regions, identity providers, or SaaS services deployed.
- Changes in payment, shipping, infrastructure vendors, or communication tooling.
- Changes in permissions, on-call rosters, process owners, org charts, or work sites.
- New findings from incidents, tabletops, restore tests, penetration tests, or audits.
- Changes in data protection policies, contracts, or relevant operational requirements.

Plan updates must trigger **training or notifications** to relevant personnel and retesting of affected steps, rather than merely updating a "last reviewed" date in the header.

## 14. Practical Scenario: Payment and Identity System Outage

An e-commerce company uses cloud infrastructure for order processing, a centralized identity service for admin logins, and an external payment provider. During a major sale, the payment gateway suffers a prolonged outage, while the IdP simultaneously fails, locking operators out of consoles. Some customers see "processing" without payment confirmation. Business leadership asks to keep taking orders due to high traffic.

Hypothetical BIA specifies:

- **MTPD:** 8 hours for order intake.
- **RTO:** 2 hours to provide minimum service level.
- **MBCO:** at least 40% order intake capacity with clear order-status messaging.
- **RPO:** 15 minutes for confirmed order data.
- An independent fallback intake system exists but has never been fully tested.
- Emergency contacts sit inside a SaaS app authenticated via the very IdP currently down.

### 14.1. Questions

1. Should customers continue receiving "payment successful" messages without verification from the payment provider?
2. Who holds authority to activate restricted intake, and what information is needed?
3. How do we verify the standby option is truly independent of the disrupted IdP?
4. What evidence proves MBCO, RTO, and RPO are met or missed?
5. What steps are needed when the payment provider recovers to prevent duplicate charges or orders?

### 14.2. Solution Approach

**Step 1 — Activate coordination:** log detection time, assess impact, and forecast RTO/MBCO breach risk. Use approved out-of-band channels to notify primary roles and alternates. Having the contact list trapped behind the downed SaaS is a contact-readiness finding.

**Step 2 — Scope sustainable functions:** let customers submit orders or receive "received, payment unconfirmed" notices if systems and data can run safely. Never message "payment succeeded" without provider confirmation. Pause new payment collection if duplicate transactions cannot be prevented.

**Step 3 — Verify independent resources:** check alternate operating zones, admin accounts, auth paths, access rights, DNS, network, message queues, and shared keys. If standby still depends on the downed IdP, invoke pre-governed emergency access with identity verification, scoped privileges, auditing, and post-incident revocation.

**Step 4 — Deploy with controls:** apply rate limits, enforce order IDs/idempotency, record pending states, protect data, and enable telemetry. Operations Lead measures intake capacity, Product Owner validates customer UX, and Security/IR verifies permissions and monitoring.

**Step 5 — Track objectives:** measure time from defined incident start until minimum service runs; measure successfully processed orders vs. demand; verify data state and actual data loss. Do not conflate API uptime with order throughput. Reaching 2 hours at only 20% order volume **fails the 40% MBCO**.

**Step 6 — Reconcile upon recovery:** pull transaction logs from the provider, match against the ledger, classify success/failed/unknown, handle retries via idempotency and finance approval. Ingest temporary records into the primary system using deduplication/error checks. Revoke emergency permissions and stop off-platform collection once unnecessary.

**Step 7 — Log findings:** e.g., contact list trapped behind failed IdP, standby untested at 40% MBCO, or missing reconciliation playbook. Assign owners, due dates, and retests. Do not mark done merely because the payment provider reports recovery.

### 14.3. Illustrative Decision Table

| Condition | Hypothetical Observed Outcome | Conclusion |
|---|---|---|
| Activation & comms | Alternates lacked out-of-band contact list | FAIL on emergency communication criteria. |
| MBCO 40% | Measured intake capacity only 30% | FAIL on minimum service level. |
| RTO 2 hours | Mode switchover finished in 90 minutes | PASS on timing if defined functional criteria met; does not imply MBCO met. |
| RPO 15 minutes | Orders during outage not yet reconciled | INCONCLUSIVE on actual data loss. |
| Payment confirmation | Never recorded success without provider response | Safety control preserved within tested scope. |
| Return to normal | Duplicate-check and temp-access revocation incomplete | Not yet eligible for full acceptance sign-off. |

This scenario shows **BCPs must be evaluated across independent criteria**. Meeting one metric does not offset inaccurate data, unresolved IAM risks, or missed minimum capacity.

## 15. Checklist for Reviewing a Continuity Plan

Before accepting a plan as fit for use, security assurance reviewers should verify:

1. **Objectives:** which processes/products must continue, why, and with which business-approved MTPD/RTO/RPO/MBCO?
2. **Scope:** is the inventory of assets, locations, staff, data, vendors, and downstream dependencies complete?
3. **Common failure points:** do fallback options share the same IdP, cloud account, network, DNS, keys, or on-call team as primary?
4. **Strategy:** do alternate service modes have real capacity, data, and resources to meet BIA within expected windows?
5. **Activation:** are triggers, activation authority, escalation, alternates, and decision logs defined and tested?
6. **Runbooks:** are actions, checkpoints, failure conditions, limits, and owners clear enough to execute under stress?
7. **Security:** do IAM, MFA, logging, data protection, business authorization, and compensating controls remain active in fallback mode?
8. **Communications:** are contact lists and channels reachable when primary systems fail? Is messaging pre-approved?
9. **Data and transactions:** are recording, unique IDs, reconciliation, and anti-duplication procedures defined for return to normal?
10. **Testing:** are there scenario drills with criteria, measured results, limitations, participants, and sufficiently fresh evidence?
11. **Conclusions:** are PASS/FAIL/INCONCLUSIVE/NOT_APPLICABLE tied to control IDs, scope, evidence, and owners?
12. **Remediation:** do findings have due dates, assignees, and retest plans; do risk exceptions have proper authority and expiry dates?
13. **Maintenance:** does the plan have versioning, an owner, change-triggered updates, and copies accessible when main tools are down?
14. **Handover:** are return-to-normal gates, business sign-off, temp-access closure, data checks, and post-incident reviews included?

**A Continuity plan carries security assurance value when an organization proves critical activities can continue at agreed levels, through secure options, with clear accountability, exercise evidence, and remediation mechanisms whenever reality falls short of objectives.**
