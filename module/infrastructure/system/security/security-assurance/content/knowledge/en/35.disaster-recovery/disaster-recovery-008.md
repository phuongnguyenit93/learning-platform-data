# DR Exercise: Designing, Executing, and Evaluating Evidence-Based Disaster Recovery Exercises

## 1. What Is a DR Exercise and Why Practice?

A **Disaster Recovery Exercise (DR Exercise)** is a planned, controlled activity designed to **practice, test, or simulate** how an organization restores technology systems, data, and dependent capabilities following a significant disruptive scenario. Exercises can range from *tabletop* discussions to backup restore tests, shifting traffic to a standby site, operating in degraded mode, or practicing recovery after a cyberattack.

In the **Disaster recovery** chapter of the **SECURITY_SECURITY_ASSURANCE** module, what needs proving is not merely that "a runbook exists" or "backups show succeeded." Exercises generate **empirical evidence** of whether security controls, standby architectures, people, and processes actually achieve the business and security objectives established via risk analysis, Business Impact Analysis (BIA), security requirements, testing, and auditing.

An organization might back up databases hourly yet never test decrypting backups, rebuilding networks, granting recovery identity permissions, or reconciling post-recovery transactions. When disaster hits, services may return far too late or restored data may lack consistency. **DR Exercises turn recoverability assumptions into verifiable outcomes**, exposing gaps before real incidents strike.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish DR Exercises from backup checks, tabletops, failover drills, cyber recovery exercises, and incident simulations.
2. Translate BIA, **RTO, RPO, MBCO** targets, and risk scenarios into measurable PASS/FAIL criteria.
3. Establish **Rules of Engagement (RoE)**, defining scope, approvals, safety, stop conditions, test data, and rollback plans.
4. Design controlled exercise scenarios measuring timelines, data recovery points, serving capacity, and security control states.
5. Verify dependencies including IAM, KMS, DNS, storage, queues, secrets, third-party providers, and failback capability.
6. Collect evidence, record deviations, classify gaps, and tie remediation to retests.
7. Run a continuous exercise program that elevates **security assurance**, rather than performing check-the-box compliance drills.

**Lesson boundaries:** all scenarios, resources, timestamps, accounts, and numerical targets below are educational examples. Never execute fault injection, network cuts, key revocations, data deletion, or traffic switching on production outside authorized scope and safety controls.

## 2. Distinguishing DR Plans, Strategies, and Exercises

| Activity | Question Answered | Output | Limitations |
|---|---|---|---|
| **BIA** | How much does disruption hurt business operations, and when does impact become unacceptable? | Business priorities, RTO/RPO/MBCO, dependencies | Does not prove how recovery works |
| **Recovery strategy** | Choose backup, cold/warm/hot standby, active-passive/active-active, or degraded mode? | Architectural options, costs, and risks | Design description does not prove effectiveness |
| **DR plan/runbook** | Who does what, under what conditions and sequence, once activated? | Procedures, dependency maps, decision gates, rollback | Commands/docs can grow stale |
| **DR Exercise** | When applying the plan to a specific scenario, what actually happens? | Test runs, timelines, logs, outcomes, gaps | One run does not prove all scenarios |
| **Incident Response (IR)** | How to detect, contain, investigate, and eradicate an attack? | Incident timeline, evidence, containment/eradication | Distinct from, yet tightly coordinated with DR |
| **Business Continuity Exercise** | Do business operations and staff continue at minimum acceptable levels? | Manual/degraded operation outcomes, communications | May not test technical restore details |

**Example:** an organization restores a database snapshot into an isolated environment and reads a few rows. That is a **component restore test**—very useful, yet **not proof** that the order-processing system recovers within RTO when API, IdP, DNS, queues, payments, and operators remain untested.

A DR exercise can succeed in its **learning objective** even when a control FAILS: catching early that a recovery account lacks KMS rights is a valuable outcome. Still, separate **exercise execution success** (the drill ran and yielded results) from **recovery objective success** (the service actually met RTO/RPO/MBCO).

## 3. Types of DR Exercises and Evidence Strength

You do not need to start with full-scale production failover. Exercises should progress from low-risk, narrow scope to integrated testing within organizationally approved bounds.

| Exercise Type | Content | Potential Evidence | What It Does Not Automatically Prove |
|---|---|---|---|
| **Document review / walkthrough** | Owners read and step through the DR plan, verifying contacts, permissions, and links | Review minutes, missing items, runbook version | Systems can actually recover |
| **Tabletop** | Team handles a simulated scenario and injects, making decisions at milestones | Decision logs, stakeholder routing, action items | Restores, DNS, or applications actually run |
| **Technical component test** | Restore databases, objects, volumes, secrets/KMS, or VMs from standby copies | Logs, checksums, integrity, component functionality | Full workflow and business RTO |
| **Functional recovery exercise** | Recover an application and key dependencies in a lab | App smoke/security tests, dependency validation | All real services/traffic shifted |
| **Partial failover** | Shift an authorized subset of traffic/sites/tenants | Routing, capacity, data consistency, failback evidence | Entire site can bear full load |
| **Full failover drill** | Shift defined capabilities to DR site; verify business-level acceptance | End-to-end recovery metrics, owner approval | Automatically covers cyber compromise or other provider outages |
| **Failback exercise** | Return traffic and write authority to old site under controlled procedures | Reconciliation, fencing, routing, rollback | Failover in other scenarios |
| **Cyber recovery exercise** | Assume backups/replicas or credentials are suspect; recover from trusted sources | Clean restore validation, rekeying, forensic/risk decisions | All persistence or contaminated data has been found |

An organization might **run monthly component restores, quarterly tabletops, and risk-driven end-to-end failovers**. This is only an illustrative cadence; real schedules depend on BIA, system change rates, contractual/regulatory duties, resources, prior findings, and acceptable risk.

### 3.1. Increasing Realism Safely

Tests typically trade off **representativeness** against **blast-radius risk**:

- **Synthetic injection:** simulate events via tabletop prompts without touching resources.
- **Isolated restore:** restore real backups or synthetic fixtures into a separate environment, timing restore steps.
- **Staging failover:** mirror primary and DR topologies in test environments using sanitized data.
- **Controlled production exercise:** tightly scoped, with approvals, monitoring, and rollback; favor lower-risk actions where possible.
- **Unplanned disaster:** not an exercise; real response has different priorities and obligations.

**Never treat staging numbers as production commitments** if data, load, quotas, networking, replication, and dependencies differ. Staging proves operational procedures work, yet limitations must be disclosed when concluding business service recoverability.

## 4. BIA and Verifiable Objectives Before Designing Scenarios

A DR Exercise must begin with: **which functions must recover, to what level, in how long, with how much intact data?** These requirements must be approved via the organization's BIA/risk process.

### 4.1. RTO, RPO, and MBCO

| Objective | Meaning in Exercise | Illustrative Measurement |
|---|---|---|
| **RTO — Recovery Time Objective** | Target time for function to recover to defined threshold after disruption | `t_business_recovered - t_disruption` |
| **RPO — Recovery Point Objective** | Acceptable data loss in time for the scenario | `t_disruption - t_latest_consistent_recovery_point` |
| **MBCO — Minimum Business Continuity Objective** | Minimum capacity or product/service level required in degraded state | E.g., successful/accurate transaction rate vs. target |
| **MTPD/MAO** | Maximum disruption window before impact becomes unacceptable | Reference for ultimate deadline protection |
| **Operational recovery prerequisites** | Minimum conditions to trust the service is both secure and usable | IAM, keys, transaction consistency, logging, functional checks |

Time symbols are **reference measurement definitions**; organizations must establish official milestones. **Starting the RTO clock when running the restore command** paints an overly optimistic picture if detection and activation decisions took significant time.

### 4.2. Acceptance Criteria Must Reflect Business Behavior

Suppose order-service RTO is 120 minutes. Three states are **not equivalent**:

1. Kubernetes Pods report `Running`.
2. The API health endpoint returns HTTP 200.
3. Authenticated users place valid orders, data persists durably, queues process accurately, and transactions do not duplicate at MBCO throughput.

If the BIA defines ordering per item 3, the exercise PASSES only with evidence for item 3. Items 1 and 2 are **prerequisites**, not the final outcome.

### 4.3. Testable Objectives Framework

An objective should specify:

```yaml
# Simulated template illustrating criteria structure, not a standard schema
objective_id: DR-ORDER-01
business_process: order_acceptance
scenario: primary_region_unavailable
scope:
  environment: authorized_recovery_lab
  service: order-api
targets:
  rto_minutes: 120
  rpo_minutes: 15
  mbco_successful_orders_per_minute: 120
recovery_is_accepted_when:
  - "Valid user can place order and receive confirmed ID"
  - "Order is durably persisted and visible through read path"
  - "No duplicate payment/order event in test fixture"
  - "Required authentication and audit logging controls pass"
evidence:
  - "disruption and business-ready timestamps"
  - "transaction markers, restore point, consistency checks"
  - "load report, authz checks, cloud audit and application logs"
```

The `120` orders/minute value here is a **hypothetical absolute figure**, distinct from an MBCO percentage; if the BIA uses a capacity percentage, establish the baseline (e.g., 200 orders/minute) and measurement method rather than substituting an arbitrary fixed number.

## 5. Designing Risk-Aligned Scenarios

A good DR scenario specifies **triggers, blast radius, boundaries, and independence assumptions**. Never use "shut down one VM" to represent losing an entire region when recovery requires verifying multi-layer dependencies.

| Illustrative Scenario ID | Situation | What Must Be Proven | Easily Forgotten Dependencies |
|---|---|---|---|
| `DR-AZ-01` | Loss of one availability zone | Remaining sites hold capacity and data to sustain MBCO? | Quorum, subnets, capacity/quotas, load balancers |
| `DR-REG-02` | Primary cloud region outage | Cross-region activation, IAM/KMS, network/DNS, RTO/RPO | Registries, identity tenants, DNS, and cloud control plane |
| `DR-DATA-03` | Critical data deleted or overwritten | PITR/backups/versions restore exact data | Transaction logs, restore rights, point-in-time consistency |
| `DR-RANSOM-04` | Suspected malware altered data and credentials | Recover from clean sources without reinfection | Clean recovery account, keys, artifacts, forensic timeline |
| `DR-IDP-05` | IdP or SSO unavailable | Controlled recovery/admin path exists? | Break-glass, MFA, secrets, federation |
| `DR-PSP-06` | Third-party payment gateway outage | Degraded business mode and reconciliation exist? | Pending orders, retries/idempotency, contracts |
| `DR-CI-07` | Registry/build system unavailable | Can approved release deploy at DR site? | Image digests, registry mirrors, provenance, IaC state |

### 5.1. Injection Differs from Real Infrastructure Cuts

In a tabletop, the facilitator can inject "primary region is unreachable" **without** shutting off resources. Technically, you can use bounded fault injection or switch only service fixtures. Different test levels support different conclusions:

- **Tabletop:** proves roles and decisions can coordinate.
- **Synthetic fault:** proves certain automation or routing logic works.
- **True controlled failover:** proves defined components actually recover under test conditions.

**Record injection points and limits** in the manifest. A test bypassing real connectivity loss does not automatically prove proper system response during an actual network partition.

### 5.2. Excluded Items Must Also Be Recorded

For instance, a regional failover test might assume:

- Global IdP, global DNS domain, and payment provider remain operational.
- Backup storage, recovery-region keys, and registries remain reachable.
- Primary site is marked unavailable without simulating attacker compromise.

These assumptions are valid within an **approved scenario**; however, record them as **untested dependencies**. Never conclude "ready for every disaster" from a scenario simulating only primary-region compute loss.

## 6. Dependency Analysis Before the Exercise

DR commonly fails because **a dependency was never restored or checked**, not because the backup corrupted.

```mermaid
flowchart TD
    C["Users / sales channels"] --> DNS["DNS, CDN, global routing"]
    DNS --> API["Order API"]
    API --> IDP["Identity / SSO / token verification"]
    API --> DB["Orders DB + transaction log"]
    API --> MQ["Queue / outbox / worker"]
    API --> OBJ["Object storage"]
    API --> PSP["Payment provider"]
    DB --> KMS["KMS, keys, recovery identities"]
    OBJ --> KMS
    API --> OBS["Audit logs, metrics, tracing"]
    DR["DR control plane, runbook, responders"] --> DNS
    DR --> DB
    DR --> API
    DR --> KMS
```

When mapping, ask:

1. **Identity:** who activates DR if SSO is down; can workloads fetch short-lived credentials in DR?
2. **Encryption:** do backup decryption keys survive and hold valid grants in the recovery location?
3. **Networking:** are subnets, endpoints, firewalls, certificates, routes, and DNS ready?
4. **Data:** do databases, objects, queues, and search indexes restore to a consistent business state together?
5. **Runtime:** do images, packages, configs, CI/CD artifacts, and secrets have trusted sources accessible when primary registry is down?
6. **Capacity:** does DR have quotas, autoscaling, storage throughput, and staff for MBCO?
7. **Observability:** do events/alerts from DR reach monitoring systems and on-call staff?
8. **Third parties:** do payments, email, DNS, and data partners still operate?
9. **People:** are approvers, database specialists, network operators, and business owners present with fallback communication channels?

### 6.1. Recovery Order Cannot Follow Server Boot Order Alone

An illustrative **dependency-aware recovery order**:

```text
0. Confirm scenario, coordinator, activation authority, and safety stops.
1. Validate recovery identities, KMS, networking, registries, DNS/control plane.
2. Identify consistent data points, valid backups, or replicas.
3. Fence old writers; start/promote data plane.
4. Restore apps/workers, queues, and resources needed for minimum functionality.
5. Switch routing; verify business functions and security controls.
6. Assess capacity against MBCO; record business-ready timestamp.
7. Maintain monitoring; decide failback when safe.
```

Some steps can run in parallel (e.g., provisioning networks and staging artifacts), yet **decision gates** must sit before enabling data writes or routing traffic to incomplete components.

## 7. Rules of Engagement: Scope, Authorization, and Safety

**Rules of Engagement (RoE)** are pre-exercise agreements on **what may be done, where, when, by whom, and under what stop conditions**. They are foundational to preventing well-intentioned tests from turning into real outages, data loss, or unauthorized access.

### 7.1. Minimum Contents of RoE

| Item | Must Decide in Advance | Illustrative Example |
|---|---|---|
| **Purpose** | Which controls/capabilities are tested vs. excluded | Measure DB and API recovery to MBCO |
| **Targets** | Accounts, clusters, regions, services, data, providers | Only `lab-dr-region` and test-tagged resources |
| **Timing** | Start/end windows, on-call staff, change-freeze hours | Execute within approved change window |
| **Permitted actions** | Restores, route switches, failovers, disabling test components | Inject faults only via reviewed test harness |
| **Prohibited actions** | Deleting real backups, cutting production without authorization, revoking production keys | Zero destructive actions on live data |
| **Data and privacy** | Fixtures/canaries, sanitization, copy limits | Transaction markers contain zero PII |
| **Authority** | Who activates, modifies, aborts, and approves recovery | Named roles for exercise lead and safety controller |
| **Safety stops** | Conditions requiring immediate halt, halt channels, and rollback | Test affects real customers, quorum lost, anomalous logs |
| **Rollback/failback** | Target restoration state and verification methods | Revert test routes, stop test writers, reconcile |
| **Evidence** | Run ID, timestamps, logs, storage location, access controls | Save manifests and timelines in access-controlled vault |
| **Communications** | Primary/fallback channels, update cadence, third parties | Dedicated internal channel, on-call hotline, no customer notice unless needed |

**Example stop condition:** "Immediately halt traffic-switching actions if production requests are observed routing unexpectedly to the lab region; preserve evidence, notify exercise lead, and roll back via verified steps." Every condition needs an **individual empowered to call halt**; writing "be careful" is not enough.

### 7.2. Independent Safety Controller

Impactful exercises should assign a **safety controller/observer** not directly executing fault injections. This role watches blast radius, telemetry, and out-of-scope impacts, holding authority to trigger stop/rollback per RoE. A facilitator may double in tabletops; partial/full failovers warrant clear separation if risk is sufficient.

### 7.3. Test Data and Credentials

- **Prefer synthetic data** with traceable IDs and timestamps.
- Never transfer real personal data to labs without proper legal basis, safeguards, and approvals.
- Never reuse production root/admin tokens in labs; recover using least-privilege **test identities**.
- If production data copies are used for restore drills, specify scope, storage, sanitization, keys, and retention rather than copying ad hoc.
- Never place secrets, session tokens, private keys, or live signed URLs in shared reports.

**Never run destructive commands to "test DR" without authorization**, even if systems support recovery. Controlled tests stem from approvals and design, not ad-hoc outage induction.

## 8. Team Assignments and Exercise Coordination

DR Exercises require both **executors** and **verifiers**. If one operator times themselves and writes their own conclusions, the risk of missing business impacts or unverified data is high.

| Role | Decision / Responsibility | Evidence or Deliverable |
|---|---|---|
| **Exercise sponsor / business owner** | Approve objectives, risks, and business acceptance criteria | BIA link, scope approval, functional sign-off |
| **Exercise lead / continuity coordinator** | Coordinate schedule, scenario injects, teams, timelines, and decisions | Exercise schedule, decision log, action list |
| **Incident/DR Commander** | Activation, failover, escalation, abort/continue decisions per authority | Decision gates, temporary risk acceptance |
| **Safety controller** | Monitor impact, hold stop and rollback authority | Stop condition checks, safety observations |
| **Platform/SRE/cloud operator** | Operate DR site, networking, compute, routing, and capacity | Change IDs, logs, infrastructure states |
| **DB/data recovery owner** | Select restore points, backup/PITR, integrity, transaction reconciliation | Data validation, restore logs, cutoff timestamp |
| **Security/IR representative** | IAM/KMS, clean recovery, evidence preservation, negative tests | Security controls report, IR findings |
| **Application owner/QA** | Verify functional paths, compatibility, and error cases | API/business transaction tests |
| **Independent observer/timekeeper** | Record observed timestamps and actions, verify milestones | Timeline, RTO measurements, missed events |
| **Communications coordinator** | Stakeholder comms and support if unintended impacts arise | Status updates, contact/escalation logs |
| **Assurance reviewer** | Review evidence, scope, outcomes, and remediation | PASS/FAIL/INCONCLUSIVE, gap report |

In small organizations, one person may hold multiple roles; however, **risk approvers, operators, and verifiers** should be separated proportionate to risk. Where separation is impossible, state evidence limits and arrange independent post-exercise review.

### 8.1. Communication Channels and Update Cadence

Exercises can uncover access errors or log drops. Prepare at least:

1. Primary and fallback coordination channels independent of components simulated as failed.
2. Call/acknowledgment mechanisms transitioning from planning to action.
3. Timestamped decision and authority logging with a dedicated scribe.
4. Responders designated for **real** incidents occurring mid-exercise, with safety precedence rules.
5. Notification criteria for out-of-scope parties if real impacts occur.

If a DR Exercise cannot distinguish test traffic from real traffic, **narrow the scope or change the test design** before starting.

## 9. Technical Preparation Before Exercise Day (Preflight)

Before injecting faults, verify the environment is **observable and recoverable**. Failing due to missing permissions or quotas is still a useful finding, yet shouldn't stem from avoidable oversights causing out-of-scope disruption.

### 9.1. Readiness Checklist

| Item | Verification Question | Evidence |
|---|---|---|
| **Asset inventory** | Are resource IDs, owners, regions, dependencies, and data classifications accurate? | Inventory snapshot, topology revision |
| **Source configuration** | Which versions run on primary and DR sites? | IaC commits, image digests, deployment versions |
| **Backup/PITR** | Are needed backups/transaction logs present, jobs healthy, and restore accessible? | Backup IDs, retention, restore points |
| **Replication** | Current lag, direction, consistency, and primary/writer roles? | Replication metrics, quorum/role snapshot |
| **KMS/secrets** | Do recovery identities hold scoped decryption and secret read rights? | Fixture key access tests, IAM records |
| **Network/DNS** | Are routes, firewalls, certificates, failover paths, and monitoring links ready? | Configs and connectivity checks |
| **Capacity/quotas** | Are quotas or reservations sufficient for MBCO load? | Capacity plan, quota snapshot, load-test baseline |
| **Artifact supply** | Are images/packages/IaC modules reachable from DR if primary fails? | Digests, registry mirror/readiness tests |
| **Telemetry** | Do logging, detection, and tracing in DR receive canary events? | Canary events, log destinations, alert routing |
| **Runbook/rollback** | Do operators understand steps, conditions, stops, and return paths? | Walkthrough approval, runbook revision |
| **Test fixtures** | Are transaction markers, distinct IDs, and non-sensitive data prepared? | Fixture manifest and expected outcomes |
| **External systems** | Are IdP/PSP/DNS/partners notified or mocked per scope? | Test agreements, dependency exclusions |

### 9.2. Baseline Snapshot and Same-Day Changes

At `preflight_at`, capture a **pre-test state snapshot**: primary/secondary roles, healthy instances, backups, replication lag, network routes, versions, workload identities, log pipeline health, and transaction success rates. This allows comparing post-test state against baseline.

Avoid running exercises concurrently with major deployments or live incidents without explicit coordination. If unexpected config changes appear, the exercise lead holds authority to **postpone or cancel the test**.

## 10. Designing Test Data to Measure RPO and Consistency

To prove RPO, you must **know exactly which data was created before/after the fault point and which data recovered**, rather than trusting a UI saying "replica lag 5 minutes."

### 10.1. Transaction Markers

In a lab, create a sequence of non-sensitive transactions:

```text
09:45:00Z  order TEST-1001 committed, outbox event E-1001
09:48:00Z  order TEST-1002 committed, outbox event E-1002
09:50:00Z  order TEST-1003 committed, outbox event E-1003
09:52:00Z  order TEST-1004 committed, outbox event E-1004
09:56:00Z  order TEST-1005 committed, outbox event E-1005
10:00:00Z  simulated disruption starts
```

Each marker should capture **server-side commit time**, transaction ID, event/outbox ID, normalized data hash/checksum if helpful, and application acknowledgment state. For payments, use a mock PSP or authorized test channel; never generate real financial transactions without proper approvals.

### 10.2. Verifying Consistency

A recovery outcome might show:

- Order `TEST-1004` present in the database without event `E-1004` for workers.
- An event present without the committed order in the new datastore.
- Replayed queues generating two fulfillment records for one order.
- A payment reference at an external system missing payment status in the restored DB.

Therefore define **business invariants**:

1. A valid order ID never spawns unintended duplicate payment transactions.
2. Orders and outbox/events hold reconcilable states.
3. API actions execute only under properly authorized principals.
4. Object storage attachments, database metadata, and event states align.
5. Missing data gaps are itemized with business-owner handling procedures.

### 10.3. Recording RPO Results

Suppose disruption begins at **10:00**, and data recovers **consistently up to 09:52**:

\[
\text{Observed loss window}=10{:}00-09{:}52=8\ \text{minutes}.
\]

If approved RPO is 15 minutes, **the time criterion passes** in this scenario. Still add consistency results and data outside the marker set: an 8-minute figure does not guarantee every queue, blob, or third-party store recovered accurately.

If server clocks drift across systems, document skew bounds and sync sources; never claim second-level data loss precision when timestamps are unreliable.

## 11. Executing a DR Exercise: Timelines, Gates, and Rollback

Execution must not be an unchecked script list. Enforce **phases, gate criteria, and accountable owners**.

```mermaid
flowchart TD
    A["Approved RoE, preflight, baseline"] --> B["Start clock + controlled scenario injection"]
    B --> C["Observe, declare, choose recovery path"]
    C --> D{"Security compromise suspected?"}
    D -->|Yes| E["Contain + evidence + choose clean recovery"]
    D -->|No| F["Promote standby or restore approved point"]
    E --> G["Provision trusted dependencies"]
    F --> G
    G --> H["Restore data, fence writers, start workload"]
    H --> I["Route traffic / business tests / authz / logging"]
    I --> J{"Business + safety acceptance?"}
    J -->|Not yet| K["Record gaps, continue within RoE or stop/rollback"]
    J -->|Pass| L["Record t_ready, sign-off, enhanced monitoring"]
    K --> L
    L --> M["Failback or planned teardown with validation"]
    M --> N["Evidence review, actions, retest"]
```

**Diagram note:** the `Not yet` branch does not imply sign-off is always permitted. In practice, unmet targets require **FAIL or INCONCLUSIVE**; teams may halt and safely roll back before conducting reviews. The diagram depicts bringing the test to a controlled conclusion.

### 11.1. Decision Gates

| Gate | Mandatory Condition Before Next Step | If Unmet |
|---|---|---|
| **G0 — Authorization** | RoE, owners, test window, safety stops, rollback approved | Do not start |
| **G1 — Scenario validity** | Disruption/test injection matches scenario; markers and t0 clear | Log, adjust, or abort test |
| **G2 — Recovery authority** | Activation rights confirmed, incident classified, recovery path chosen | Escalate; do not switch writers unilaterally |
| **G3 — Data readiness** | Restore point/replica trusted, KMS/permissions valid, fencing ready | Do not promote or enable writes |
| **G4 — Workload readiness** | Apps, dependencies, artifacts, and IAM verified in DR | Do not route business traffic |
| **G5 — Business readiness** | Empirical transactions, integrity, security, MBCO sufficient | Do not declare RTO pass |
| **G6 — Exit/failback** | Owners, data state, continue/rollback/failback decision documented | Monitor and resolve before closing |

### 11.2. Milestone Clarity

Distinguish:

```text
t0 = simulated disruption begins
t_detect = monitoring/observer identifies issue
t_declare = decision-maker activates DR
t_data = data plane restored and consistency checks passed
t_app = workload is reachable (technical readiness)
t_business = business process reaches MBCO and security gates
t_failback = primary site accepted again (if tested)
```

For an RTO defined from `t0` to `t_business`, **database restore time** or **app startup time** are only intermediate milestones. An API health endpoint returning HTTP 200 without authenticating users or persisting orders does not satisfy business recovery.

### 11.3. Rollback and Stop Criteria

Rollback is rarely as simple as "point DNS back to the old site": if the DR site accepted **write transactions**, new DR data must be handled. Before testing, design:

- Timing and mechanics of **fencing** preventing two primaries from co-writing.
- Methods to capture/reconcile requests arriving mid-transition.
- Conditions to return to primary before data divergence occurs.
- Handling when failover succeeds yet failback is unsafe.
- Lab teardown deadlines and evidence protection.

When a stop condition triggers, **prioritize safe recovery**, never pushing through extra steps just to collect more metrics. Document stop reasons and partial outcomes instead of defaulting to PASS.

## 12. Case Study: Order Service Cloud Region Loss Exercise

### 12.1. Context and Design

Suppose the simulated **Order Service** platform includes an API, database, queue/outbox, object storage, KMS, IdP, and payment provider. Current design is **warm standby in a second region**, asynchronous database replication, and independent PITR/backups. The test scenario is **loss of the primary region** in an authorized staging environment; IdP and test payment provider remain operational by agreement.

Example objectives approved by the business owner:

| Objective | Value | Acceptance Criteria |
|---|---:|---|
| `RTO-ORDER` | 120 minutes | Simulated outage to valid order acceptance at DR site meeting MBCO throughput |
| `RPO-ORDER` | 15 minutes | Verified consistent order/outbox dataset losing at most 15 minutes |
| `MBCO-ORDER` | 60% baseline capacity | At least 120 successful orders/minute against 200/minute baseline |
| `SEC-ORDER-01` | Zero unauthorized access | Negative test with cross-tenant test identity denied |
| `LOG-ORDER-02` | Audit events reach monitoring | Test API/identity events observable at log destination |

Values above are **simulated** and meaningful only when the 200 orders/minute baseline method, load-test window, transaction types, and consistency criteria are defined in the RoE.

### 12.2. Simulated Timeline

| UTC | Event / Observation | Milestone Type | Expected Evidence |
|---|---|---|---|
| **10:00** | Scenario injection confirms primary region unavailable | `t0` | Exercise markers, monitoring, facilitator log |
| 10:05 | Detection/observer confirms outage | `t_detect` | Alert ID, telemetry |
| 10:12 | DR Commander approves switching to warm standby | `t_declare` | Decision record |
| 10:20 | Verify fencing and consistent recovery point | Gate G3 | Replica/transaction marker report |
| 10:35 | Promote data plane and verify DB read/write | `t_data` (preliminary) | Database logs, consistency tests |
| 10:55 | DR API/workers reach replica count and pass health checks | `t_app` | Deployment IDs, capacity snapshots |
| 11:05 | Routing shifts test traffic to DR | Route switch | DNS/LB/config and request traces |
| 11:12 | Business and authorization tests pass | Business tests | Test case IDs, responses, event IDs |
| **11:20** | Load test hits 120 successful orders/min; audit canary arrives | `t_business` | Throughput, transaction, and logging reports |
| 11:30 | Exercise lead logs recovery state, continues observation | Decision | Sign-off note |

**Empirical RTO** in the scenario:

\[
\text{Observed RTO}=11{:}20-10{:}00=80\ \text{minutes}.
\]

80 minutes **satisfies the 120-minute threshold** if `t_business` genuinely marks achieving approved functionality and service levels. If the API only responded without persisting consistent data, keep counting RTO until business acceptance or FAIL upon timeout.

### 12.3. Measuring RPO via Transaction Markers

Suppose DR data is verified complete and consistent up to **09:52**, while subsequent transactions require reconciliation:

\[
\text{Observed loss window}=10{:}00-09{:}52=8\ \text{minutes}.
\]

8 minutes **meets the 15-minute RPO in time**. Minimum evidence should include:

- List of transaction markers prior to 09:52 fully restored; counts and checksums/invariants accurate.
- Associated events/outbox items neither dropped nor uncontrollably duplicated.
- Records after 09:52 within the recognized loss window have business reconciliation procedures.
- Zero public exposure or cross-permission leaks at the DR site.
- Source clocks and DB commit times sufficiently accurate to bound the loss window.

**Note:** an observed 8-minute replica lag is not standalone proof of an 8-minute RPO without testing actual data and consistency. A snapshot or audit event proves only the properties it actually captures.

### 12.4. Evaluating Each Objective Individually

| Control / Objective | Expected | Simulated Observed | Scoped Result |
|---|---|---|---|
| `RTO-ORDER` | ≤ 120 minutes | 80 minutes to MBCO | PASS |
| `RPO-ORDER` | ≤ 15 minutes | 8 minutes, consistent markers | PASS |
| `MBCO-ORDER` | ≥ 120 successful orders/min | 124 orders/min in approved test window | PASS |
| `SEC-ORDER-01` | Tenant B cannot read A's orders | Negative control denied | PASS |
| `LOG-ORDER-02` | Audit canary arrives at log sink | Event arrives after 35 seconds | PASS if allowed by approved SLO |
| `DR-FAILBACK-03` | Safe return to primary site | Not executed in this exercise | UNTESTED |
| `DR-CYBER-04` | Clean backup recovery under admin compromise | Excluded from scenario | OUT OF SCOPE, unverified |

An exercise can PASS cloud-region objectives yet leave failback or ransomware recovery **completely unproven**. Reports must preserve those two untested items rather than merging everything into "DR 100% complete."

### 12.5. Timings and Load Capacity Can Vary

The 80-minute figure may benefit from small lab data, pre-briefed operators, reserved quotas, and pre-provisioning compared to production. Assessments must record **representativeness**. In production, large datasets, replication lag, storage throughput, network egress, or regional approval delays can change numbers substantially.

## 13. DR Exercises Under Suspected Cyberattack: Cyber Recovery

Exercising recovery after **ransomware, credential compromise, or deliberate data tampering** differs from infrastructure failover because **the standby site and latest backups may also be affected**.

### 13.1. Simulated Scenario

In a lab, assume:

- An admin credential authorized to modify storage policies was compromised.
- Some records were illicitly altered prior to the latest backup.
- Synchronous replicas received those alterations.
- An isolated backup set with separate retention and restore permissions survives.

**Never run real malware or delete live data.** Facilitators can build fixtures labeled "data corrupted" in a sandbox or inject tabletop prompts. The goal is testing **clean-point selection, identity isolation, and trust restoration**, not simulating destruction with dangerous tools.

### 13.2. Questions for the Exercise Team

1. What evidence pins the earliest data alteration time? What are log confidence and limits?
2. Who decides a restore point is **clean enough** for investigation goals and risk?
3. Are backups, KMS keys, and recovery accounts privilege-separated from suspected compromised credentials?
4. Have CI, registries, images, IaC, and secrets been verified trustworthy?
5. If the attacker retains persistence or valid tokens, could DR be compromised upon opening traffic?
6. Which independent sources reconcile valid transactions occurring after the clean restore point?
7. Which security gates guide IR, DR Commander, and data owners in deciding traffic cutover?

### 13.3. Cyber Recovery Exercise Sequence

```text
1. Incident/IR lead declares simulated compromise and preserves source evidence.
2. Assess blast radius, credentials/tokens, privileges, backup trust boundaries.
3. Select one or more candidate restore points prior to infection indicators.
4. Provision isolated recovery environment using trusted identities and artifacts.
5. Restore data samples and verify integrity, event/transaction history.
6. Rotate/revoke in-scope credentials; run negative controls.
7. Execute security tests and malware/config checks per scenario.
8. Reconcile transactions, check business acceptance and audit logging.
9. Document limitations, approval decisions, and recovery times.
10. Convert findings into remediation, revalidation, and risk owner review.
```

A cyber recovery drill may exhibit **substantially longer RTO** due to investigation and clean-source verification. Never cite RTO from an ordinary regional failover drill as proof the organization can recover from ransomware in the same timeframe.

### 13.4. Security Gates and Negative Evidence

Example checks in an authorized environment:

| Test | Expected |
|---|---|
| Old suspected compromised admin credential | Can no longer execute in-scope administrative actions |
| Properly authorized recovery principal | Reads test copy and decrypts with valid key |
| Unauthorized recovery principal | Cannot delete backups or read out-of-scope data |
| Applications running from approved artifacts | Image digests/provenance and configs match verified versions |
| DR environment logs | Test events present at destination and protected |
| Post-restore data | Free of simulated malicious fixture changes; business-consistent |
| Outbound connections from DR | Only policy-permitted destinations allowed |

**You cannot prove "attacker eradicated" solely from a negative test on one identity.** Results must cite principal, action, resource, and time; untested paths are listed as limitations or residual risks.

## 14. Testing Failback and Split-Brain Prevention

Recovering the DR site solves only **the first half** of the lifecycle: later, the system may need to move back to a repaired, trusted primary site. Faulty **failback** can overwrite DR-generated data or create dual active order writers.

### 14.1. Core Verification Steps

1. Verify the primary outage root cause is resolved and primary is safe to return to.
2. Identify which site is currently the **authoritative data source**, and since when.
3. Enforce **fencing** and writer handoff, avoiding two active primaries without a multi-writer consistency model.
4. Sync or reconcile DR-generated data, including queues, objects, and external transactions.
5. Verify IAM/KMS/networking, application versions, DNS, monitoring, and capacity at primary.
6. Use test traffic or canaries to validate before shifting bulk load.
7. Watch for errors/duplicate transactions and roll back on defined triggers.
8. Capture sign-off evidence; never delete DR site or backups before recovery owners approve.

### 14.2. Split-Brain Problem Example

Suppose primary loses connectivity to the control plane while its database still accepts some writes. DR promotes to primary and also accepts writes. Once connectivity returns, **you cannot simply copy the new site's data onto the old site** without conflict resolution and event ordering.

Exercises must examine:

- How does the failover controller verify the old primary lost write authority?
- How are clients holding old connections handled?
- Which checks catch duplicate order IDs, conflicting updates, or lost events?
- Who holds authority to designate the canonical data and approve reconciliation?

A **failback test** can use dedicated fixtures and small traffic to simulate conflicts—never intentionally induce split-brain on production databases.

## 15. Security Controls in DR Exercises

Recovering fast while skipping IAM, encryption, sensitive data safeguards, or logging introduces severe new risks. DR exercises must verify **availability alongside confidentiality and integrity**, aligning with SECURITY_SECURITY_ASSURANCE.

| Control | Check in DR | Conditions to Observe |
|---|---|---|
| **Authentication** | Valid users/workers authenticate using approved identities | Login/service tokens work; no auth bypass |
| **Authorization** | Unauthorized principal tries reading/modifying canary resources | Denied; positive controls still succeed |
| **KMS/encryption** | Restore from encrypted backup and test fixture decryption | Proper key access, no over-broad privileges |
| **Networking** | Check public/private paths and firewalls after route changes | No unintended admin/public data exposure |
| **Artifact integrity** | Check builds/images/IaC at DR site | Approved digests, provenance, and versions |
| **Logging/monitoring** | Generate canary events and trace to SIEM/alerting | Events reach storage within SLO with required fields |
| **Data integrity** | Reconcile transaction markers, objects, and queues | No loss/duplicates beyond permitted bounds |
| **Backup continuity** | Post-failover, DR site still creates restorable backups | Jobs, retention, keys, and appropriate restore tests |
| **Privacy/data residency** | Confirm copies/recovery occur in permitted regions | Matches data classification and real constraints |
| **Change control** | Emergency actions log actor, rationale, and revision | Audit events, tickets, post-exercise reconciliation |

### 15.1. Positive and Negative Controls Must Go Together

**Positive control:** an app using a valid identity reads the canary object in the DR region.

**Negative control:** an unauthorized test identity is denied reading the same object—not because the object is missing or the service is down. Positive controls prove the fixture works; negative controls prove authorization enforcement works.

### 15.2. DR Logs Must Not Drop When Primary Fails

If SIEM, log shippers, or network links exist only in the primary region, failover can blind DR forensics. In tests, emit **an authorized canary event** and verify source → collector → destination → alert if required by controls.

Finding zero events **does not prove zero activity**. Distinguish source failures, missing data-event read rights, pipeline lag, parser schema mismatches, insufficient retention, and query errors.

### 15.3. Do Not Leave Privileges Broadened Indefinitely After Recovery

Some recovery steps need break-glass or temporary elevated privileges. Exercises must verify **expirations, approvals, audits, and post-task revocation**. If emergency exceptions are used, log exact scope, approver, expiration, and risk acceptance; never treat successful recovery as justification to leave over-broad permissions permanently.

## 16. Evidence Package for a DR Exercise

To support **Security Assurance and audits**, evidence must let an independent party answer: **which scenario was tested, on which assets, what targets were approved, what actions occurred, to what extent the system recovered, and where limitations lie**.

### 16.1. Evidence Map

| Evidence Group | Required Data | Why It Matters |
|---|---|---|
| **BIA and requirements** | Process owners, RTO, RPO, MBCO, control IDs, revisions | Establishes pre-exercise approved yardsticks |
| **Scenario/RoE** | Scenario, environment, injection point, permissions, time window, exclusions, stop conditions | Proves test scope and safety |
| **Asset/dependency snapshot** | Resource IDs, regions, networking, IAM, backup IDs, KMS, replica configs, artifact revisions | Anchors outcomes to exact system versions |
| **Timeline** | t0, detect, declare, data ready, app ready, business ready, failback | Separates detection, execution, and recovery durations |
| **Data recovery** | Restore points, transaction markers, PITR/replication evidence, integrity checks | Verifies RPO and consistency |
| **Business acceptance** | Successful transactions, throughput, application test assertions | Proves MBCO and business RTO |
| **Security validation** | Authn/authz positive-negative controls, logging canaries, key/registry checks | Avoids recovering an insecure system |
| **Operational actions** | Change IDs, runbook revision, actors/approvers, rollback/failback | Proves repeatability and decision authority |
| **Findings and limits** | FAIL/INCONCLUSIVE, risks, owners, missing coverage, exceptions | Avoids hiding unassured areas |
| **Retest and sign-off** | Fix revisions, verification runs, reviewers, closure criteria | Closes remediation loop with evidence |

**A screenshot saying "Restore completed" is insufficient.** It proves a job reported completion, not that apps generate transactions, data is consistent, or DR read permissions obey policy.

### 16.2. Example Evidence Manifest

```yaml
# Purely simulated data for lesson purposes
evidence_id: DR-EV-LAB-008
service: SECURITY_SECURITY_ASSURANCE
exercise_id: DR-LAB-RUN-008
exercise_type: controlled_cross_region_failover
scenario: primary_region_unavailable
environment: authorized_staging_lab
collected_at_utc: "2026-11-28T12:00:00Z"
scope:
  business_process: order_acceptance
  application: order-api
  resources:
    - lab-orders-db
    - lab-order-events
    - lab-order-api
  exclusions:
    - "Global identity provider outage not simulated"
    - "Payment provider unavailability not simulated"
revisions:
  bia: example-bia-r3
  runbook: example-dr-runbook-r7
  iac_commit: example-commit-abc123
  detection_policy: example-security-policy-r2
targets:
  rto_minutes: 120
  rpo_minutes: 15
  mbco_successful_orders_per_minute: 120
observations:
  disruption_at_utc: "2026-11-28T10:00:00Z"
  business_ready_at_utc: "2026-11-28T11:20:00Z"
  latest_consistent_point_at_utc: "2026-11-28T09:52:00Z"
  observed_rto_minutes: 80
  observed_data_loss_window_minutes: 8
  measured_successful_orders_per_minute: 124
test_results:
  application_transaction: pass
  transaction_consistency: pass
  authorization_negative: pass
  logging_canary: pass
  failback: untested
artifacts:
  - "approvals/roe-signed.pdf"
  - "timeline/exercise-decisions.json"
  - "data/transaction-markers.json"
  - "data/recovery-integrity-report.json"
  - "application/business-throughput-report.json"
  - "security/authz-and-log-test-report.json"
  - "operations/failover-actions-redacted.json"
assessment:
  result: pass_for_tested_scope
  reviewer: example-assurance-reviewer
  limitations:
    - "Staging capacity and data volume differ from production"
    - "Cyber recovery and failback were not exercised"
```

This is an **illustrative manifest**, not a record of real tests. PDF/JSON paths under `artifacts` are example references and **are not created by this lesson**. In practice, link existing documents with proper sign-offs and raw observations backing each calculation.

### 16.3. Minimum Data per Conclusion

**To claim RTO PASS:** approved RTO target, `t0`, `t_business`, business-ready definition, functional/MBCO test results, and scope.

**To claim RPO PASS:** RPO target, disruption timestamp, **latest consistent recovery point** corroborated by data, transaction markers, and limits of out-of-scope components.

**To claim safe recovery:** valid users/workers succeed, unauthorized principals blocked, KMS/secrets valid, trusted artifacts, logs and security monitoring active per requirements.

**To claim failback PASS:** post-DR source data, fencing, anti-duplicate/anti-overwrite checks, return execution, and sign-off. A good failover does not automatically prove failback.

### 16.4. Evidence Integrity and Access Control

Exercise artifacts can contain network details, account IDs, privileged identities, backup metadata, and transaction data. Require:

- Storing raw evidence in an access-controlled vault; creating **redacted** versions for reviews.
- Recording timezone-aware timestamps, sources, collectors, tool versions, and methods.
- Tying evidence to run IDs and revisions; avoid undated screenshots.
- Computing artifact checksums and keeping manifests in tamper-evident/versioned systems; **hashes alone do not prove provenance**.
- Where legal/forensic needs apply, coordinating with custodians to maintain proper chain of custody.
- Retaining artifacts per approved retention; never keeping tokens or secrets in open logs.

Evidence reliability also depends on **scope and collection method**, not merely file presence. A test on a 100 MB dataset does not prove restoring 20 TB takes comparable time.

## 17. Evaluating Outcomes and Handling Findings

An exercise can uncover diverse issues: missed recovery targets, missing evidence, failing security controls, overlooked dependencies, or process/staffing gaps. Never settle for a single generic "Success" column.

### 17.1. Assessment Statuses

| Status | Criteria | Example |
|---|---|---|
| **PASS** | Applicable criteria tested with passing evidence within scope | RTO 80/120 min, consistent data, MBCO met |
| **FAIL** | Evidence shows target unmet | DR site boots yet authentication fails |
| **INCONCLUSIVE** | Insufficient evidence or skewed test conditions prevent concluding | Missing proper transaction markers; cannot compute RPO |
| **UNTESTED** | Program-scoped requirement not yet executed | Failback unrun despite set objective |
| **NOT APPLICABLE** | Condition does not apply within an approved scope | Payment checks omitted on pure reporting service |
| **ACCEPTED RISK** | Residual risk from FAIL/gap conditionally approved | Insufficient recovery capacity during upgrade phase |
| **RETEST VERIFIED** | Fixed and retested passing on explicit revision/conditions | Recovery IAM fixed; restore + authz tests pass |

**Accepted risk is not PASS.** Retain the original technical status alongside a separate risk acceptance record: rationale, owner, compensating controls, expiration date, and review conditions.

### 17.2. Classifying Gaps

| Gap | Symptom | Remediation and Retest |
|---|---|---|
| **BIA gap** | Unclear milestones or service tiers for judgment | Business owner approves targets and acceptance tests |
| **Inventory/dependency gap** | DNS, IdP, KMS, or queues missing from plan | Update maps, add test cases |
| **Backup/integrity gap** | Backups exist yet cannot restore or data is wrong | Fix backup/PITR, rehearse restore and consistency |
| **Capacity gap** | DR runs yet misses MBCO | Add quotas/reservations, re-run load tests |
| **IAM/key gap** | Recovery identity cannot decrypt or holds excess privileges | Fix permissions, run positive/negative authorization tests |
| **Network/routing gap** | Wrong DNS routes, overly open firewalls, or clients miss DR | Fix routes, verify connectivity/security |
| **Execution gap** | Runbook missing steps, operators lack permissions, slow approvals | Automate, assign roles, re-time exercise |
| **Observability gap** | Missing logs to measure milestones or verify actions | Add canary events/tests and monitoring |
| **Scenario coverage gap** | Tested only VM faults, skipped region loss or cyberattacks | Build risk-prioritized scenario test program |
| **Failback gap** | No plan to return DR data to primary | Design fencing/reconciliation and test failback |

### 17.3. Actionable Finding

```yaml
finding_id: DR-GAP-LAB-017
exercise_id: DR-LAB-RUN-008
control_id: DR-SEC-LOG-02
classification: observability_gap
severity: high
scope:
  environment: authorized_staging_lab
  resource: lab-dr-audit-pipeline
expected: "DR audit canary reaches monitored destination"
observed: "Canary generated, no matching event in target index"
evidence_refs:
  - "security/log-canary-source.json"
  - "security/log-destination-query.json"
owner: platform-observability-team
remediation: "Restore configured log delivery path in DR region"
retest:
  precondition: "Collector and destination reachable"
  expected: "Canary event queryable with required fields"
status: open
```

This is a simulated finding. In reality, missing events in an index require investigating **parsers, permissions, ingestion latency, emitters, scope, and retention** rather than jumping to "broken log pipeline" before checking. Separate **observed facts** from root-cause hypotheses.

### 17.4. When Is the Loop Closed?

A finding is **verified fixed** only when backed by:

1. Concrete change (change ticket/IaC revision/runbook update).
2. Retest results in the right environment/version scope.
3. Post-fix evidence linking finding, conditions, and reviewer.
4. No security or business continuity regressions on related paths.

"PR merged" or "training email sent" may be necessary steps, yet do not prove a technical control works.

## 18. DR Exercise Program Metrics and Reporting

Metrics must reflect **verified capability**, not simply exercise counts or plan page counts.

| Metric | Interpretation | Misinterpretation Risk |
|---|---|---|
| **Scenario coverage** | (Business process, disaster scenario) pairs exercised / total required | Repeating one scenario while ignoring major risks |
| **Validated recovery coverage** | Pairs PASSING with current evidence / total applicable pairs | Treating INCONCLUSIVE or accepted risk as PASS |
| **RTO objective attainment** | Share of tests capturing all milestones and meeting business-ready time | Measuring only app startup or omitting detection |
| **RPO objective attainment** | Share of tests with consistency evidence and loss within threshold | Using replica lag alone as RPO |
| **MBCO attainment** | Actual measured DR business capacity / target | One successful transaction does not prove capacity |
| **Restore success by type** | DB/object/VM/key restore tests passing integrity by type | Counting backup job PASS as restore PASS |
| **Security controls retained** | Critical controls passing at DR site during test | Measuring availability while dropping authz/logging |
| **Failback validation** | Failback-needing scenarios tested with zero data loss | Assuming DNS switch suffices |
| **Finding closure with retest** | Gaps fixed and verified / total in-scope gaps | Closing tickets administratively without retests |
| **Exercise evidence freshness** | Time and changes since latest qualifying test | Assuming conclusions hold after data/architecture changes |

### 18.1. Coverage Formula with Explicit Denominator

Suppose quarterly the organization identifies **12 required (service, DR scenario) pairs**. 7 PASS, 2 FAIL, 1 is INCONCLUSIVE, and 2 are UNTESTED.

\[
\text{Validated DR coverage}=\frac{7}{12}\times100\%\approx58.33\%.
\]

Accurate conclusion: "Evidence exists for 7/12 pairs passing in period; 2 FAIL, 1 INCONCLUSIVE, and 2 UNTESTED." This is **not a 58.33% probability of surviving a disaster**, nor does it replace reporting critical gaps.

### 18.2. Never Commit Using Best-Case Times

Suppose three drills of the same scenario hit RTOs of 70, 85, and 118 minutes against a 120-minute target. All three pass, yet the 118-minute run left only a 2-minute margin. Investigate variance causes: restore speed, data growth, quotas, operator participation, detection, approvals, and routing.

Likewise, if a test aborts due to safety errors or invalid environments, **record its status and reason**. Never quietly exclude failed runs from stats to look better.

### 18.3. Reporting Exercise Learning Value

Exercises also yield insights that never fit in a single number:

- Who lacked permissions to execute the runbook?
- Which backups failed decryption when primary KMS was unavailable?
- Were failover decisions delayed by vague escalation paths?
- Which runbooks relied on a single engineer?
- Which business records could not reconcile across DB, queues, and providers?
- Which security settings loosened during recovery?
- Which assumptions were disproven empirically?

Turn these into **action items with owners, deadlines, risks, and retest criteria**, rather than writing "need better coordination."

## 19. After-Action Review: Turning Exercises into Verifiable Improvements

An **After-Action Review (AAR)** is a post-exercise session and record comparing plan to reality, identifying what worked, what fell short, evidenced causes, and improvement actions. Never send a report declaring "DR Exercise succeeded" if discovered weaknesses go unassigned.

### 19.1. AAR Structure

1. **Objectives and scope:** BIA revision, recovery strategy, scenario, RoE, limitations, and exclusions.
2. **Timeline summary:** UTC timeline, major decisions, test stages, and any safety stops.
3. **Results vs. objectives:** RTO, RPO, MBCO, security tests, failback, pass/fail/inconclusive.
4. **What worked well:** which automation ran properly, how on-call teams coordinated, which fallback resources were ready.
5. **Findings and hypotheses:** separate observed facts, unknowns, and contributing factors; avoid speculative individual blame.
6. **Residual risks:** common-mode dependencies, untested assets, test vs. production volume/capacity gaps, degraded controls.
7. **Remediation:** every action item has an owner, priority, target, due date, and retest method.
8. **Decision:** stay the course, invest/re-architect, or conditionally accept risk.
9. **Follow-up:** review date, next exercise, and triggers requiring earlier retesting.

### 19.2. Lessons Learned Do Not Equal Verified Root Cause

For example, the drill fails to access encrypted backups in DR. Causes might be:

- The key does not exist in the recovery region.
- The recovery identity lacks permission to use the key.
- Key policy permits it, yet network endpoints are blocked.
- Backups reference a different key version or account.
- Tooling returned generic errors, inconclusive.

An accurate AAR states **"restore blocked due to inability to use key; root cause under investigation,"** updating later with evidence. Never assert "KMS is broken" just because a restore API returned `AccessDenied`.

### 19.3. Linking AAR to Security Assurance

```mermaid
flowchart LR
    A["BIA, risk, security requirements"] --> B["DR strategy & exercise"]
    B --> C["Observed evidence / PASS-FAIL-INCOMPLETE"]
    C --> D["Findings & contributing factors"]
    D --> E["Remediation / risk acceptance"]
    E --> F["Retest & updated evidence"]
    F --> G["Assurance decision, audit, risk register"]
    G --> A
```

A DR finding on KMS permissions may require **editing IAM policies, updating IaC, adding recovery checks, and control-owner review**; an RTO latency finding may require automation, extra capacity, or approved business target updates. Both require **verification evidence**, not just planned tickets.

## 20. Hands-on Exercise: Designing an End-to-End DR Exercise

### 20.1. Lab Context

You belong to the Security Assurance team for a simulated order-management application. The system includes:

- Kubernetes workloads `order-api` and `order-worker`.
- Database with PITR and replica in the DR region.
- Queue/outbox, object storage, identity provider, KMS, and log collection.
- A payment sandbox and lab-created transaction markers.

The business owner sets **90-minute RTO**, **10-minute RPO**, and **50% normal throughput MBCO** for primary region loss. For safety, the lab permits **partial failover and restore** on synthetic data, prohibiting shutting off production or deleting live keys.

### 20.2. Requirement A — Plan and RoE

1. Translate RTO/RPO/MBCO into **acceptance criteria** with IDs, measurement methods, and approvers.
2. Draw the dependency graph of API → IdP → DB → queue → storage → KMS → payment sandbox.
3. Identify **backup/restore paths**, trusted data points, and replication strategy.
4. Approve accounts, regions, roles, window, synthetic data, injection point, and permitted actions.
5. Define **at least three safety stop conditions** and rollback/failback steps.
6. Assign exercise lead, safety observer, timekeeper, data owner, security reviewer, and business owner.
7. Explicitly list what is **not** tested: global IdP outage, full production traffic, and cyber compromise if outside RoE.

### 20.3. Requirement B — Test Design and Execution

1. **Preflight:** verify backup IDs, IaC/runbook versions, quotas, identity/KMS, telemetry.
2. **Create markers:** generate orders `LAB-001` through `LAB-010` over time with event/outbox IDs.
3. **Start clock:** record `t0` when scenario triggers per RoE.
4. **Restore data:** capture `latest_consistent_point`, reconcile markers and integrity.
5. **Start app:** deploy approved artifacts, adjust lab routing.
6. **Business validation:** test transactions succeed, persist durably, zero duplicate events.
7. **Security validation:** valid principal permitted, unauthorized principal denied; audit canary reaches SIEM.
8. **Capacity:** verify throughput hits at least 50% baseline within defined window.
9. **Finish:** record `t_business`, evaluate RTO/RPO/MBCO independently, return environment to approved state.
10. **Follow-up:** log FAIL/INCONCLUSIVE and propose retests; never assume every scenario PASSED.

### 20.4. Submission Worksheet

```markdown
# DR Exercise Assurance Worksheet

Exercise ID / date / owner:
Business process / BIA revision:
Scenario, scope and exclusions:
Authorized accounts, regions, resources:
Recovery strategy and DR runbook revision:
Safety controller, stop conditions, rollback:
Participants and approvals:

RTO target and start/end definition:
RPO target and data consistency criteria:
MBCO target and baseline throughput:
Security requirements / control IDs:
Critical dependencies and common-mode risks:
Preflight inventory / backup / replica / key / quota:
Fixture IDs and transaction markers:

Injection point, t0 and detection time:
Activation/declare time and approving role:
Data restore point, restore logs and validation:
Application-ready and business-ready timestamps:
Observed RTO / observed RPO / measured MBCO:
Positive and negative authorization checks:
KMS, artifact integrity and logging canary:
Failback/teardown verification:

Per-control PASS / FAIL / INCONCLUSIVE / UNTESTED:
Evidence references and collection timestamps:
Known unknowns, excluded scenarios, residual risk:
Findings, owner, priority, remediation and target date:
Retest criteria and review approval:
Business owner sign-off:
Security Assurance reviewer:
```

### 20.5. Evaluation Rubric

| Criterion | Pass | Needs Work |
|---|---|---|
| **Scope and safety** | Includes RoE, authorization, stop/rollback, and test data | Proposes cutting production or unauthorized destructive actions |
| **Timelines** | RTO measured from t0 to business-ready per definition | Measures only scripts or Pod startup |
| **Data** | RPO based on consistent recovery point and markers | Relies solely on replica lag without transaction tests |
| **Business** | Checks MBCO via successful transactions and throughput | Checks only HTTP health |
| **Security** | Covers IAM/KMS, positive/negative controls, logging | Broadens privileges and drops logging to "meet RTO" |
| **Evidence** | Includes IDs, times, versions, outputs, owners, limits | Pastes unsourced screenshots only |
| **Learning from failure** | FAILs and gaps have owners, fix plans, and retests | Flips FAIL to PASS or omits from report |

### 20.6. Reasoning Questions

**Question 1.** In a test, `order-api` is ready after 22 minutes, yet KMS permission errors add 85 minutes to database restore, then ordering hits MBCO 10 minutes later. If RTO is 90 minutes from disruption and steps do not overlap, what is the verdict?

**Hint:** total functional recovery time is `22 + 85 + 10 = 117 minutes`; **FAIL 90-minute RTO**. Also inspect the actual timeline and dependencies since steps may overlap in real execution; never add or subtract arbitrarily without empirical timestamps.

**Question 2.** Restore returns to 09:55 when outage started at 10:00 and RPO is 10 minutes, yet payment/outbox records mismatch the database. Can RPO PASS be reported?

**Hint:** **business RPO** cannot be marked PASS when data is inconsistent despite a 5-minute timestamp gap; reconcile and assign FAIL or INCONCLUSIVE per approved criteria.

**Question 3.** Failover meets RTO and RPO in staging, yet there is no evidence the DR site handles full production capacity. What should the conclusion state?

**Hint:** state PASS **for tested components/load** and **capacity gap/untested** for production MBCO; never claim the whole system meets requirements.

**Question 4.** Backup restore succeeds, yet a suspected compromised admin credential can still read backups and alter network rules. Is cyber recovery achieved?

**Hint:** insufficient evidence of restored trust; address compromised privileges per IR/cyber recovery, run negative tests, and record risk decisions.

## 21. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Counting tabletops as proof of system recovery | Backups may still be unrestorable | Report exercise tier and evidence per objective |
| Running failover without RoE/stop conditions | Causes unintended outages or data loss | Approve scope, safety controller, rollback |
| Testing tiny datasets and committing production RTO | Misrepresents restore throughput and real load | Document representativeness, load/capacity validation |
| Starting RTO clock at restore launch | Skips detection, decisions, and routing | Anchor t0 per BIA and measure business-ready |
| Using replica lag as sole RPO evidence | Data consistency remains unknown | Transaction markers, integrity, and reconciliation |
| Treating Pod startup as recovered service | Business flows, IdP, or DB may still be broken | Test transactions, authorization, MBCO |
| Focusing only on databases | Misses queues, objects, payments, and event histories | Verify multi-store business invariants |
| Sharing admin credentials across primary and backups | Attackers wipe backups too | Separate trust boundaries, privileges, and retention |
| Shifting traffic while old primary still writes | Split-brain, conflicting data | Fencing, decision gates, and failback protocols |
| Skipping failback tests | Unknown how to return safely without data loss | Design and rehearse controlled failback |
| Restoring newest backup after ransomware | May reintroduce infected data | Pick clean points from evidence; verify artifacts/identities |
| No independent observer | Timestamps and errors easily missed | Timekeeper/safety controller, decision logs |
| Skipping permission or audit log checks in DR | System runs yet violates security controls | Positive/negative tests, log canaries |
| Reusing last year's PASS after architecture shifts | Stale, unrepresentative evidence | Trigger retests after major changes |
| Marking a failing test "exercise succeeded" without breakdown | Hides unmet objectives | Separate execution outcomes from control outcomes |
| Omitting excluded scenarios | Readers assume full coverage | Report scope, exclusions, untested dependencies |
| Writing only "improve DR" in postmortems | Zero accountability, unmeasurable | Findings, owners, deadlines, and retest criteria |
| Closing findings upon editing runbooks | Unverified control effectiveness | Re-exercise or targeted retests with evidence |
| Leaving keys/PII in shared log folders | Creates new risk from the drill | Redaction, vault access controls, and retention |
| Confusing accepted risk with PASS | Misleading assurance reporting | Keep technical status and risk decisions distinct |

## 22. Summary

A **DR Exercise** is a planned activity providing **empirical, evidence-based verification** of a system's ability to recover data, services, and business operations under a specific disruptive scenario. It differs from merely having BCP/DR plans, backups, or standby sites: those artifacts are simply **inputs** to test.

A valuable exercise flows from **BIA/risk → RTO/RPO/MBCO → scenario and RoE → asset/data prep → coordinated execution → milestone measurement and business checks → security control verification → evidence capture → scoped conclusions → remediation → retest**. Tests must be safely bounded, equipped with stop/rollback plans, avoid mishandling sensitive data/credentials, and never equate rebooting infrastructure with business recovery.

For **SECURITY_SECURITY_ASSURANCE**, conclusion integrity is paramount: **scoped PASS, actionable FAIL, reasoned INCONCLUSIVE, disclosed UNTESTED**, and evidence sufficient for independent verification. A continuous DR Exercise program strengthens not only availability, but also **data integrity, post-attack recovery safety, security control effectiveness, and confidence in business decisions**.
