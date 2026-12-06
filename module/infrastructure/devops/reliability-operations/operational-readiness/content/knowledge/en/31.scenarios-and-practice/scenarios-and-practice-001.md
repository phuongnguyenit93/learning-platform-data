# Building an Operational Readiness Package for a New Service

A new service can run well in a test environment and still not be ready for production. The development team may have finished the feature, the deployment pipeline may be green, and dashboards may already exist, while there is still no on-call owner, restore has not been tested, alerts are not routed to the right person, or nobody knows when to stop a rollout if data becomes inconsistent. An Operational Readiness Review (ORR) helps teams evaluate these conditions based on evidence before taking on operational and release responsibility.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the readiness package connects ownership, SLI/SLO, capacity, dependencies, security, data protection, monitoring, runbooks, incident response, release, and handover. This exercise uses a hypothetical service end to end to build a package from initial requirements to an ORR decision. Learners will define the scope, design operational controls, build an evidence register, identify gaps, classify blockers and improvements, and present a decision with clear conditions. The numbers in the case are simulated data for practice; when applying this to a real service, they must be replaced with actual business requirements, policies, and test results.

## 1. Practice Objectives and Deliverables

After completing this exercise, learners will be able to:

- Translate business and architectural requirements into a testable readiness scope.
- Identify the service owner, technical owner, operator, approver, and escalation path.
- Write SLIs/SLOs, capacity objectives, and recovery objectives aligned with critical journeys.
- Build a dependency map and identify critical failure modes.
- Develop plans for security, backup/restore, monitoring, alerting, and runbooks.
- Design incident response, on-call, release/rollback, and handover.
- Link each criterion to a verification method, evidence, and an owner.
- Classify findings into blockers, accepted exceptions, or post-release improvements.
- Conduct an ORR and record a traceable go/no-go/conditional go decision.

### 1.1. Final Package

The complete case package should include:

1. Service charter and scope.
2. Architecture/dependency overview.
3. Ownership and support model.
4. Critical user journeys, SLIs/SLOs, and error budget policy.
5. Capacity/performance assessment.
6. Data lifecycle, backup/restore, and continuity plan.
7. Security/access assessment.
8. Monitoring, alert routing, and runbook catalog.
9. Incident response and on-call readiness.
10. Release, rollback, and stop-condition plan.
11. Vendor/integration inventory.
12. Evidence register, finding/action register, and ORR decision record.
13. Handover acceptance and hypercare plan.

### 1.2. Approach

Work in sequence from understanding the service to proving operational capability. Do not mark a criterion as passed just because documentation was written. For each item, clearly indicate whether it is a requirement, design, test plan, test result, or decision. If verification results do not yet exist, leave the status as pending and record an owner and due date.

## 2. Scenario: Inventory Reservation API

An e-commerce company is preparing to launch the **Inventory Reservation API** into production. The service reserves a quantity of inventory during checkout to prevent multiple orders from consuming the same last unit of stock.

### 2.1. Business Context

- Customers can place a hold on inventory when starting checkout.
- Reservations have an expiration time; if checkout does not complete, the reservation is released.
- When an order is confirmed, the reservation transitions to committed.
- Other systems receive events to update order status and inventory.
- If the API is unavailable, checkout may fail or display inaccurate inventory availability.

### 2.2. Core Functions

| API/operation | Purpose | Operational impact |
|---|---|---|
| `POST /reservations` | Create a reservation by SKU, quantity, and cart reference. | Has side effects on inventory and requires idempotency. |
| `GET /reservations/{id}` | Read reservation status. | Critical for checkout and support. |
| `POST /reservations/{id}/commit` | Confirm a reservation as committed. | Must prevent duplicate commits or invalid state transitions. |
| `POST /reservations/{id}/release` | Release a reservation. | Must ensure committed reservations are not released. |
| Expiry worker | Automatically release expired reservations. | Can build up a backlog or process incorrectly if clock/state drifts. |
| Event publisher | Emit reservation-created/committed/released events. | Requires retry, deduplication, and reconciliation. |

### 2.3. Service Boundaries

The Inventory Reservation API is responsible for reservation state and holding inventory quantities within its assigned scope. The service is not responsible for pricing calculation, payment processing, or catalog management. Those systems are dependencies or upstream/downstream owners.

### 2.4. Exercise Assumptions

The following assumptions are for the simulated case only:

| Attribute | Assumed value |
|---|---|
| Environment | Production, staging, and recovery test environment. |
| Region | One primary region and one recovery region. |
| Peak normal traffic | 400 requests/second. |
| Short burst | 600 requests/second for a short duration. |
| Availability objective | 99.9% monthly for critical API journeys. |
| Reserve API latency | p95 no more than 250 ms under the approved load profile. |
| Recovery Time Objective (RTO) | 60 minutes. |
| Recovery Point Objective (RPO) | 5 minutes. |
| Reservation TTL | 15 minutes, configured per business policy. |
| Initial rollout | 5% canary, followed by wave-based expansion. |

These values are not default recommendations for every service. Learners need to state assumptions, requirement sources, and how to validate them before using them in production.

## 3. Starting with the Service Charter

The service charter creates a shared description so that development, platform, security, and operations understand the same scope.

### 3.1. Sample Charter

| Field | Case content |
|---|---|
| Service name | Inventory Reservation API |
| Business capability | Hold and manage inventory quantities during checkout. |
| Service owner | Commerce Service Owner. |
| Technical owner | Inventory Platform Team. |
| Expected operational owner | Commerce Operations. |
| Criticality | High; directly impacts checkout and inventory accuracy. |
| Data classification | Reservation/customer references and inventory state per data policy. |
| Primary users | Checkout API and order workflow. |
| Support model | Rota-based on-call, specialist escalation to Inventory Platform and Database Operations. |
| Release model | Progressive delivery with canary and wave-based rollout. |

### 3.2. In-Scope and Out-of-Scope

**In-scope:** API availability, reservation state, concurrency control, expiry processing, event publication, inventory consistency, operational telemetry, recovery, and on-call response.

**Out-of-scope:** payment authorization, pricing calculation, product catalog correctness, and delivery fulfillment. However, these systems still need to appear in the dependency map and incident escalation.

### 3.3. Questions to Verify the Charter

- Which business owner is accountable for impact on checkout?
- Who decides business behavior when inventory state is indeterminate?
- Which teams own the database, event broker, and deployment platform?
- Who is on-call after hours and who is the backup?
- Are there any operations that require dual control or special approval?
- Does the service depend on any contracts, vendors, or shared platforms?

**Exercise 1:** Rewrite the charter for a service you know. Clearly specify at least three in-scope items, three out-of-scope items, and an owner for each critical dependency.

## 4. Building the Architecture and Dependency Map

A readiness architecture diagram must show request flows, where state is stored, event boundaries, monitoring, and operational paths. The goal is to help the on-call engineer understand where failures can occur and who owns each part.

```mermaid
flowchart LR
    C[Checkout API] --> G[API Gateway]
    G --> R[Inventory Reservation API]
    R --> DB[(Reservation / Inventory DB)]
    R --> Q[(Event Broker)]
    Q --> O[Order Workflow]
    Q --> I[Inventory Projection]
    W[Expiry Worker] --> DB
    W --> Q
    R --> M[Metrics / Logs / Traces]
    W --> M
    M --> A[Alerting / On-call]
    S[Identity Provider] --> G
    V[Vendor / Cloud Platform] --> DB
```

### 4.1. Dependency Inventory

| Dependency | Role | Failure mode | Owner/escalation |
|---|---|---|---|
| API Gateway | Routing, authentication policy, and rate limiting. | Routing errors, rising 401/429s, or gateway latency. | API Platform. |
| Reservation DB | Stores reservation and inventory state. | Connection saturation, lock contention, replication lag. | Database Operations. |
| Event Broker | Publishes events to downstream consumers. | Queue backlog, publish timeout, duplicate delivery. | Messaging Platform. |
| Identity Provider | Authenticates service/user identity. | Token issuance/validation failure. | Identity Team. |
| Checkout API | Upstream consumer. | Retry storm or request contract mismatch. | Checkout Team. |
| Order Workflow | Downstream consumer. | Events not consumed or processed twice. | Order Platform. |
| Cloud/hosting provider | Compute, storage, network. | Region/zone degradation or quota limits. | Cloud Platform/Vendor Support. |

### 4.2. Failure Modes and Operational Implications

Do not just list dependencies. For each dependency, answer:

- Are there timeouts, retries, and circuit breakers?
- Are requests idempotent?
- Is there a fallback or degraded mode?
- Could a failure make reservation state ambiguous?
- Is there a queue or backlog that needs draining/replaying?
- Who has the authority to decide on failover or disabling an integration?
- Are there a vendor escalation path and support entitlement?

### 4.3. Data Flow and Trust Boundaries

Document where data flows from and to, which identities are used, where data can be written, and where audit logs are stored. Define the boundaries between checkout, the reservation service, the database, the broker, and downstream consumers. This serves as input for threat assessment, access reviews, and incident response.

**Exercise 2:** Pick one dependency and write a failure scenario covering symptom, impact, detection, containment, owner, recovery, and evidence to capture.

## 5. Defining Ownership and the Support Model

A service involves multiple teams, but final accountability must be clear. Do not use generic team names if it is unclear who receives alerts, who approves changes, and who has change permissions.

### 5.1. Sample Ownership

| Activity | Responsible | Accountable | Consulted |
|---|---|---|---|
| Service roadmap and business behavior | Inventory Platform | Commerce Service Owner | Checkout/Product |
| Application deployment | Release Operations | Inventory Technical Owner | Platform |
| Database backup/restore | Database Operations | Data Platform Owner | Service Owner |
| Alert triage | Commerce Operations | Operations Lead | Inventory Platform |
| Security incident | Security Response | Security Incident Authority | Service Owner |
| Vendor escalation | Cloud Platform | Platform Service Owner | Operations |
| ORR decision | ORR Coordinator prepares package | Readiness Decision Authority | Domain owners |

The matrix needs to be adapted to actual governance. The party responsible for execution is not automatically the one authorized to accept risk.

### 5.2. On-Call Coverage

Document primary/backup rotations, timezones, response expectations by severity, paging routes, escalation timeouts, and specialist contacts. Test actual paging or send test notifications; a list of phone numbers does not prove coverage works.

### 5.3. Decision Rights

Define who has authority to:

- Pause a rollout or halt traffic expansion.
- Disable the expiry worker or event publisher.
- Switch the service to degraded/read-only mode.
- Approve a restore/failover.
- Accept a data reconciliation exception.
- Roll back application/configuration changes.
- Reopen traffic after recovery.
- Accept residual risk.

### 5.4. Support Boundaries

Commerce Operations can triage, run read-only checks, and execute approved routines. Database restores are performed by Database Operations. Security containment is coordinated by Security Response. The handover must specify when an operator hands off work to a specialist and what information must be provided during escalation.

## 6. Defining Critical Journeys and SLIs/SLOs

SLIs/SLOs should tie to behaviors that users or the business care about. Measuring pod health alone is not enough to prove that the reserve operation succeeds.

### 6.1. Critical User Journey

1. Checkout sends a reserve request for a SKU and quantity.
2. The API validates the request and idempotency key.
3. The service checks available quantity and creates the reservation atomically.
4. The service returns the reservation ID and expiry time.
5. An event is published so downstream systems update state.
6. The order workflow commits or releases the reservation.
7. The expiry worker releases overdue reservations.

### 6.2. Proposed SLIs

| SLI | Definition | Notes |
|---|---|---|
| Successful reservation rate | Ratio of valid requests completing with the right business outcome. | Exclude requests legitimately rejected due to out-of-stock. |
| Reserve latency | Time from API receiving the request to returning a valid response. | Tracked per endpoint and percentile. |
| Reservation correctness | Ratio of reservations holding accurate quantity/state per invariants. | Requires reconciliation or invariant checks. |
| Commit/release completion | Ratio of transitions completing within target time. | Classify timeouts and duplicates. |
| Event delivery lag | Time from event publish to consumer processing. | Tracked per consumer group and event type. |
| Expiry processing lag | Age of expired reservations not yet processed. | Tied to TTL and inventory accuracy. |

### 6.3. Sample SLOs for the Case

| SLO | Assumed target | Window | Owner |
|---|---|---|---|
| Reserve API availability | 99.9% | Rolling 30 days | Service Owner/SRE |
| Reserve API latency | p95 ≤ 250 ms | 5-minute window, sufficient samples | Inventory Platform |
| Correct reservation state | No unexplained inventory invariant violations | Continuous detection | Data Owner |
| Event processing lag | p95 ≤ 30 seconds | 5-minute window | Messaging/Service Owner |
| Expiry backlog | Oldest eligible item ≤ 2 minutes | Continuous | Operations/Platform |

Targets are simulated assumptions. Real SLOs must be agreed upon with the business, measurable via instrumentation, and backed by an error budget policy.

### 6.4. Error Budget and Rollout Guardrails

Define how good/bad events are counted, maintenance exclusions if policy permits, measurement windows, and burn-rate alerts. During rollout, use more sensitive guardrails to catch regressions early. If a critical SLI loses telemetry, do not treat it as zero errors; keep the rollout paused until measurement is restored or an approved alternative method is in place.

### 6.5. Alerts Are Not SLOs

SLOs describe service objectives; alerts are mechanisms for notifying that action is needed. Do not page for every metric. Page when urgent response is needed; file tickets/reports for trends to address during business hours. Every page needs an owner, severity, runbook, and tested route.

**Exercise 3:** Write two SLIs for the critical journey, define good/bad events, and explain how to handle valid requests rejected due to insufficient stock.

## 7. Assessing Capacity and Performance

Capacity readiness must prove the system handles expected workloads with appropriate headroom and failure behavior.

### 7.1. Workload Profile

For the simulated case:

- Normal peak: 400 RPS.
- Short burst: 600 RPS.
- Request mix: reserve 55%, get 25%, commit 12%, release 8%.
- Hot-spot SKUs can create lock contention.
- The expiry worker runs concurrently with request traffic.
- The event broker has throughput limits and consumer lag.

### 7.2. Required Tests

- Baseline/load test matching the request mix.
- Peak test and burst test.
- Soak test to detect leaks or queue growth.
- Hot-key/concurrency test to verify inventory invariants.
- Dependency degradation test.
- Worker backlog/catch-up test.
- Scale-out/scale-in and quota test.
- Failover test if part of the recovery design.

### 7.3. Interpreting Test Results

Do not look only at throughput. Check latency percentiles, errors, saturation, database locks, connection pools, queue age, retries, duplicates, and business invariants. A test that hits the RPS target while creating duplicate reservations is still a failure.

### 7.4. Capacity Headroom

Document capacity targets, measured utilization, saturation thresholds, and growth assumptions. Headroom must be sufficient for bursts, background jobs, recovery workloads, and node/zone failures per the design. Do not pick a generic headroom percentage without a workload model.

### 7.5. Simulated Results for Triage Practice

| Test | Simulated result | Interpretation |
|---|---|---|
| 400 RPS, 30 minutes | p95 190 ms, error 0.2%, invariants pass. | Baseline passed. |
| 600 RPS, 10 minutes | p95 235 ms, DB connections 78%, invariants pass. | Within assumed guardrails. |
| 650 RPS, 10 minutes | p95 310 ms, connections 94%, rising timeouts. | Exceeds approved profile; review admission control/headroom. |
| Worker catch-up | Backlog drains slower than expiry arrival rate. | Risk of continuously growing expiry lag. |

These results are simulated exercise data, not evidence for a real service.

## 8. Data Readiness and Consistency

The Inventory Reservation API manages state that directly affects inventory. The system must define invariants and how discrepancies are detected.

### 8.1. Invariants to Protect

- Available quantity must never be negative.
- One idempotency key must not create multiple reservations beyond the contract.
- A reservation can only undergo one valid transition at a time.
- Committed reservations must not be released by the expiry worker.
- A release must not increment available quantity twice.
- Event replay must not produce duplicate business effects.
- Total reserved/committed/available must reconcile according to the approved data model.

### 8.2. Idempotency and Concurrency

The design must describe idempotency key scope, TTL, storage, and behavior when a request times out after commit. For indeterminate transaction states, query the reservation by key before retrying. Use conditional updates/version checks or appropriate locking to prevent races between commit and expiry.

### 8.3. Event Delivery

Document delivery semantics, event IDs, deduplication, retry/backoff, dead-letter queues, replay authority, and reconciliation. Do not assume events are delivered only once. Consumers must handle duplicates according to the contract.

### 8.4. Data Retention and Privacy

Define reservation retention, customer reference minimization, audit retention, deletion requirements, and data access. Do not log customer payloads unless necessary. Distinguish operational data from business data that must be retained.

## 9. Backup, Restore, and Continuity

Backup readiness must prove the required state can be restored within approved objectives. A successful backup job does not replace a restore test.

### 9.1. Case Recovery Objectives

- Assumed RTO: 60 minutes.
- Assumed RPO: 5 minutes.
- The recovery region requires appropriate capacity and access permissions.
- Event broker state and database recovery must have a coordinated order.
- After restore, events/transactions must be reconciled so reservations are neither lost nor duplicated.

### 9.2. Evidence to Collect

- Backup policy and retention configuration.
- Backup job/catalog records and recovery point timestamps.
- Encryption/key access and owner.
- Restore rehearsal report.
- Measured RTO/RPO.
- Data integrity/invariant checks.
- Event replay/reconciliation results.
- Recovery owner and escalation contacts.

### 9.3. Simulated Result

The first restore rehearsal took 74 minutes, exceeding the 60-minute RTO. Integrity checks passed, but event reconciliation took extra time and lacked automation. This is a finding that must be evaluated as a release blocker under the case's recovery gate.

### 9.4. Recovery Plan

Specify who decides on failover, who executes database restore, who handles the broker/consumers, who confirms data consistency, and who decides to reopen traffic. Create checkpoints to avoid replaying events twice. Rehearse failure of the recovery region as well if that is a critical assumption.

**Exercise 4:** Write a recovery sequence covering the database, broker, consumers, and traffic. Identify which steps can run in parallel, which must be sequential, and what evidence permits reopening traffic.

## 10. Security and Access Readiness

Security readiness must cover identity, authorization, secrets, networking, data handling, dependencies, and incident response.

### 10.1. Security Checklist

- Service-to-service identity and token validation are verified.
- Authorization scopes by service/tenant/resource are correct.
- Workload identities follow least privilege.
- Secrets are retrieved from a secrets manager and have a rotation owner.
- TLS/certificate lifecycle and expiry monitoring are in place.
- Network ingress/egress allowlists and segmentation are configured.
- Dependency/container/library scans follow policy.
- Threat model covers reservation abuse, replay, and race conditions.
- Audit events exist for privileged operations and data mutations.
- Security alert routing and containment runbooks are defined.
- Log masking and data retention are appropriate.

### 10.2. Threat Scenario

For example: an attacker replays a request or compromises credentials of a downstream consumer to commit reservations without authorization. Define detection, rate limiting, idempotency, authorization, revocation, incident escalation, and post-containment reconciliation.

### 10.3. Access Matrix

| Role/identity | Permissions | Restrictions |
|---|---|---|
| Reservation API workload | Read/write reservations per contract. | No database admin privileges. |
| Expiry worker identity | Read eligible reservations and release per state rules. | Cannot release committed records. |
| Commerce on-call | Read-only diagnostics and delegated operations. | Privileged actions require approval/break-glass. |
| Database Operations | Backup/restore/admin under change control. | Dual control/audit per policy. |
| Security Response | Containment/access revocation per incident authority. | Record decisions and scope. |

### 10.4. Security Findings

If production credentials appear in logs and have not been rotated/revoked, do not treat this as a documentation improvement. Containment, rotation, verification, and incident/security processes are required before release under the case policy.

## 11. Monitoring, Alerting, and Runbook Catalog

Monitoring must cover both service health and business correctness. Runbooks must guide the on-call engineer from a signal to safe actions.

### 11.1. Minimum Dashboards

- API availability, latency percentiles, and errors by endpoint.
- Reservation create/commit/release counts and outcomes.
- Idempotency duplicates/replays and invariant violations.
- Database connections, lock waits, replication lag, and storage.
- Broker publish errors, consumer lag, DLQ, and oldest event age.
- Expiry backlog, oldest eligible reservation, and worker throughput.
- Dependency latency/errors and timeouts.
- Resource saturation and capacity headroom.
- Deployment version, feature flags, and canary cohorts.

### 11.2. Sample Alert Catalog

| Alert | Assumed severity | Route | Runbook |
|---|---|---|---|
| Reserve critical journey failure | SEV-2 | Commerce On-call | RB-API-01 |
| Inventory invariant violation | SEV-1 | Incident Commander + Data Owner | RB-DATA-01 |
| DB connection saturation | SEV-2 | DB + Service On-call | RB-DB-02 |
| Event consumer lag over guardrail | SEV-2 | Messaging On-call | RB-EVENT-01 |
| Expiry backlog increasing | SEV-2 | Inventory Operations | RB-WORKER-01 |
| Certificate expiry warning | Ticket/SEV per policy | Platform Owner | RB-SEC-03 |

Actual severities and thresholds must follow incident policy and the impact model. Test end to end to confirm alerts route to the right person.

### 11.3. Runbook Catalog

| ID | Procedure | Safety boundary |
|---|---|---|
| RB-API-01 | Triage reserve API latency/errors. | Start read-only; do not perform mass restarts before understanding dependencies. |
| RB-DATA-01 | Inventory invariant violation. | Halt related mutations/replays; engage the data owner. |
| RB-DB-02 | DB connection saturation. | Do not kill sessions arbitrarily; identify owner/queries first. |
| RB-EVENT-01 | Consumer lag/DLQ. | Replay only with deduplication and approval. |
| RB-WORKER-01 | Expiry worker backlog. | Do not increase concurrency beyond DB capacity. |
| RB-REC-01 | Database restore/reconciliation. | Only data/recovery specialists execute under change control. |

### 11.4. What a Runbook Must Include

- Trigger, symptom, and scope.
- Severity and impact assessment.
- Preconditions, permissions, and approvals.
- Read-only diagnostics.
- Ordered actions and stop conditions.
- Expected results/postconditions.
- Rollback/compensation if needed.
- Escalation and communication.
- Evidence/ticket fields.

**Exercise 5:** Pick one alert from the catalog and write a runbook outline. Add an ambiguous state scenario to specify when the operator must stop.

## 12. Incident Response and On-Call Readiness

The incident process must define how incidents are detected, confirmed, classified, coordinated, contained, recovered, and communicated.

### 12.1. Severity and Escalation

Define severity by user/business impact, data/security impact, scope, and duration. Specify who has authority to escalate/downgrade severity, the incident commander, and specialist owners. Do not tie severity solely to CPU or the number of unhealthy pods.

### 12.2. On-Call Validation

- Primary/backup rotas have coverage.
- Paging routes and acknowledgements are tested.
- Runbook links are accessible.
- Operators have required read-only permissions.
- Specialist escalation works after hours.
- Vendor support cases have contract/entitlement details.
- Shift handovers record open incidents, risks, and ongoing changes.

### 12.3. Tabletop Scenario

Simulate simultaneous database connection saturation and rising event consumer lag. The on-call engineer must assess impact on reserve/commit, assign incident roles, handle containment, ensure data safety, manage communication, and execute the recovery sequence.

### 12.4. Incident Evidence

Record incident ID, timeline, alerts, SLIs, log/trace references, decisions, actions, actors, approvers, customer impact, and recovery validation. Handle secrets and customer payloads according to data handling policy.

## 13. Release, Rollout, and Rollback Readiness

The release plan must prove deployment can proceed within approved scope and stop safely when guardrails are breached.

### 13.1. Deployment Strategy

- Artifacts and configurations have versions/checksums.
- Change approvals and release windows are valid.
- Canary scope and waves are clear.
- Smoke/synthetic tests cover critical journeys.
- SLI/SLO guardrails and observation windows are defined.
- Stop authority and decision owner are clear.
- Feature flags/traffic controls can operate independently if the design supports it.

### 13.2. Rollback Assessment

Check whether the previous application version is compatible with migrated schemas. Separate application, configuration, traffic, data, and event replay rollbacks. If a migration is not reversible, a reviewed forward-fix/reconciliation plan is required.

### 13.3. Go-Live Stop Conditions

- Reservation correctness/invariant violation.
- Critical SLI breaches guardrail.
- Uncontrolled database/broker saturation or backlog.
- Loss of critical telemetry.
- Security incident or credential exposure.
- On-call/decision authority unavailable.
- Recovery assumptions no longer hold.

### 13.4. Resume Criteria

Only resume after the trigger is explained/mitigated, SLIs stabilize within the approved window, data state is verified, dependencies have sufficient headroom, and owners and decision authority agree. Do not expand a rollout just because an alert self-cleared.

## 14. Vendor and External Support Readiness

The Inventory Reservation API may depend on a cloud database, event broker, or managed identity provider. For each vendor/service provider, record:

- Product/service, plan/edition, and region.
- Technical/business contacts and support portal.
- Contract/SLA/support hours and escalation tiers.
- Maintenance windows and notice sources.
- Supported API/versions and EOL/EOS dates.
- Data residency, security responsibilities, and shared responsibility boundaries.
- Backup/export/exit strategy and lock-in risk.
- Incident case references and communication procedures.

The on-call team needs to know who opens cases, what information may be shared, and when to escalate to the account/service owner. Do not assume vendor support replaces internal operational responsibility.

## 15. Handover and Operational Acceptance

Handover is complete only when the receiving team has competency and coverage matching their assigned responsibilities.

### 15.1. Competency Matrix

| Task | Assumed required level | Evidence |
|---|---:|---|
| Dashboard/alert triage | 3 - independent | Practical assessment. |
| Routine read-only checks | 3 - independent | Reverse-shadow. |
| Application rollback | 3 - independent per rota | Controlled rehearsal. |
| Database restore | 2 - coordinate; specialist executes | Recovery coordination exercise. |
| Inventory reconciliation | 2 or 3 by role | Scenario exercise. |
| Incident communication | 3 - independent | Tabletop assessment. |

Required levels must be confirmed against actual roles, risks, and authority.

### 15.2. Acceptance Criteria

- Critical tasks have owners and required competency levels.
- Sufficient primary/backup rota coverage exists.
- Critical runbooks have been reverse-shadowed/rehearsed.
- Dashboards, alert routes, incident channels, and access have been tested.
- Gaps have remediation, owners, due dates, and temporary controls.
- Conditional responsibilities have scope, expiry, and specialist backup.
- Effective dates align with the service catalog and rotas.

### 15.3. Hypercare

Define the enhanced support period, primary operators, transition support, review checkpoints, and exit criteria. Record instances where the handing-over team had to step in so competency gaps or runbooks can be updated.

## 16. Building the Evidence Register

The evidence register is the hub linking criteria, tests, artifacts, owners, and reviewers. A file link alone is not enough; metadata must identify which service/version/environment the evidence belongs to and whether it is still valid.

### 16.1. Sample Evidence Register

| ID | Criterion | Evidence | Owner | Reviewer | Case status |
|---|---|---|---|---|---|
| EV-OWN-01 | Owner and on-call coverage | Service catalog + paging test | Operations Lead | ORR Coordinator | Pass |
| EV-SLO-02 | Measurable SLIs/SLOs | SLO spec + dashboard query | SRE Owner | Service Owner | Pass |
| EV-CAP-03 | Capacity within profile | Load test report | Platform Owner | Performance Reviewer | Pass with observation |
| EV-DATA-04 | Inventory invariants | Concurrency test + reconciliation | Data Owner | Architecture Reviewer | Pass |
| EV-REC-05 | RTO/RPO restore | Restore report | Database Operations | Recovery Reviewer | Fail |
| EV-SEC-06 | Secret/access control | IAM review + secret scan | Security Owner | Security Reviewer | Pending |
| EV-OBS-07 | Alert routing | Notification test | Observability Owner | On-call Lead | Pending |
| EV-REL-08 | Rollback safety | Rehearsal report | Release Owner | Change Authority | Pass |
| EV-HOV-09 | Receiving team competency | Reverse-shadow record | Operations Lead | Service Owner | Pending |

### 16.2. Minimum Metadata

- Evidence ID and criterion ID.
- Service, release/version, environment, region, and component.
- Source system, query/test version, or run ID.
- Captured timestamp/timezone.
- Producer, owner, and reviewer.
- Result, limitations, sample, and assumptions.
- Artifact reference, access classification, and retention.
- Freshness/expiry or change triggers.

### 16.3. Status

Use statuses such as `not_started`, `in_progress`, `pending_review`, `pass`, `fail`, `partial`, `stale`, `not_applicable`, or `exception`. `not_applicable` requires justification and a reviewer; `exception` requires authority and expiry. Do not turn `pending` into `pass` because a release date is approaching.

## 17. Classifying Case Findings

The ORR rehearsal uncovered the following situations. Classify them based on policy and evidence, not the desire to keep the schedule.

| Finding | Simulated evidence/observation | Suggested classification | Reason |
|---|---|---|---|
| F-01 Restore exceeds RTO | Restore took 74 minutes vs. 60-minute RTO. | Blocker | Recovery gate not met. |
| F-02 Secondary dashboard missing | Critical SLIs/alerts work; secondary dashboard aids diagnosis. | Improvement | Does not break critical detection if confirmed by evidence. |
| F-03 Secret in logs | Production credential appeared and is unrotated. | Blocker | Security exposure not contained. |
| F-04 Weekend backup on-call unconfirmed | Rota test missed backup acknowledgement. | Blocker or hold | Critical coverage not proven. |
| F-05 Manual report automation | Reports are still generated via an owned, reviewed runbook. | Improvement | Reduces toil; not a hard gate in this case. |
| F-06 Expiry worker backlog | Catch-up throughput lower than arrival rate during bursts. | High risk/possibly blocker | May delay reservation expiry and corrupt inventory accuracy. |

Suggested classifications must be confirmed by the owner/authority. F-06 requires checking business semantics and containment capability before concluding; it must not be downgraded to an improvement if the backlog could cause overselling or incorrect stock holds.

### 17.1. Risk Record

For each finding, record impact, likelihood, exposure, blast radius, detectability, recoverability, residual risk, mitigation, owner, due date, and retest criteria. If evidence is insufficient, record uncertainty instead of assigning low likelihood.

### 17.2. Blockers and Improvements

A failed hard gate cannot be offset by good scores in other domains. Post-release improvements still require an owner, due date, and acceptance criteria. Risk acceptance is valid only if permitted by policy and approved by the proper authority; do not use it to waive non-waivable obligations.

## 18. Conducting the ORR

### 18.1. Preparation

- Finalize service/release/environment scope.
- Send the criteria register and evidence register ahead of the meeting.
- Confirm reviewers have access to evidence.
- Summarize blockers, stale/missing evidence, exceptions, and overdue actions.
- Invite appropriate service, operations, security, data, platform, release, and business owners.
- Designate a decision owner and scribe.

### 18.2. During the Review

1. Confirm scope, critical journeys, and changes since the previous review.
2. Review hard gates first.
3. Open representative evidence; check source, scope, and freshness.
4. Assess capacity, recovery, security, alerting, and incident response.
5. Review competency/on-call coverage and vendor support.
6. Classify findings, residual risks, and exceptions.
7. Issue a go/no-go/conditional go/defer decision per authority.
8. Record owners, conditions, due dates, stop triggers, and next review.

### 18.3. Do Not Hide Blockers Behind Coverage Percentages

For example, 18/20 criteria passing is not enough for a go if the two failing criteria are secret exposure and restore readiness. Summaries must separate status by criticality rather than giving only a single completion percentage.

## 19. Simulated ORR Outcome: Initial No-Go

In the first ORR, domain reviews produced these results:

| Domain | Result | Remarks |
|---|---|---|
| Ownership | Pass | Owner and primary rota defined. |
| SLI/SLO | Pass | Definitions and dashboards have evidence. |
| Capacity | Pass with observation | 650 RPS exceeds profile; rollout must stay within approved capacity envelope. |
| Data correctness | Pass | Concurrency/invariant tests passed within approved profile. |
| Backup/restore | Fail | Actual RTO 74 minutes, exceeding 60 minutes. |
| Security | Fail | Credential in logs not yet rotated/revoked. |
| Alerting | Pending | Weekend backup route not tested. |
| Release/rollback | Pass | Application rollback compatible with expanded schema. |
| Handover | Pending | Reverse-shadow and rota coverage incomplete. |

**Decision:** No-go. Hard gates on recovery and security failed; on-call coverage and handover lack evidence. Capacity has a known limit so the rollout profile must be constrained, which does not substitute for resolving blockers.

### 19.1. Post-No-Go Actions

| Action | Owner | Closure criteria |
|---|---|---|
| Optimize restore workflow and re-run rehearsal | Database Operations | Restore meets RTO/RPO and integrity checks. |
| Revoke/rotate credential, verify log exposure | Security Owner | Secret invalidated, access review and verification pass. |
| Test weekend primary/backup paging | Operations Lead | Page/acknowledgement/escalation recorded. |
| Complete reverse-shadow for critical runbooks | Receiving Operations | Competency evidence reaches required level. |
| Keep rollout within capacity envelope | Release/Platform Owner | Guardrails, canary, and stop conditions configured. |

## 20. Retesting and Final Decision

After remediation, the team collects new evidence and re-reviews affected criteria. Do not overwrite old results to pass; link the retest to the original finding.

### 20.1. Simulated Retest Results

| Finding | Simulated retest result | Status |
|---|---|---|
| F-01 Restore RTO | Restore completed in 48 minutes; RPO 3 minutes; integrity passed. | Closed/pass |
| F-03 Secret exposure | Credential revoked/rotated; new scan finds no active secrets; access audit passed. | Closed/pass |
| F-04 Weekend coverage | Primary and backup page tests/acknowledgements succeeded. | Closed/pass |
| F-06 Expiry backlog | Worker concurrency/partitioning tuned; catch-up test passed within approved burst profile. | Closed with monitoring |
| F-02 Secondary dashboard | Incomplete, but critical alerts and runbooks tested. | Post-release improvement |
| F-05 Report automation | Not automated; manual reporting has an owner and review. | Post-release improvement |

### 20.2. Conditional Go

If policy permits and all hard gates pass, the decision authority may approve a conditional go with these conditions:

- Initial canary limited to 5% traffic in one region.
- Do not open the next wave until critical SLIs, invariants, and queue lag meet guardrails through the approved observation window.
- Maintain heightened monitoring and backup on-call coverage during hypercare.
- Halt rollout if an invariant violation, security alert, or critical telemetry loss occurs.
- Secondary dashboard has an owner and due date; if its absence impairs actual diagnosis, re-evaluate risk.
- Re-review if traffic exceeds profile, dependencies change, or a related incident occurs.

Conditional go does not mean accepting blockers. It applies only when hard gates pass and remaining items carry risk within tolerance, guardrails, and clear authority.

## 21. Handover and Post-Go-Live Tracking

After the ORR decides go, the receiving team takes over the service within the verified scope.

### 21.1. Handover Checklist

- Service catalog has updated owners/contacts.
- On-call rota and backup coverage are active.
- Dashboards, alert routes, incident channels, and runbooks are accessible.
- Access is granted per least privilege.
- Competency matrix and practical assessments are stored.
- Open findings/improvements have owners and deadlines.
- Vendor contacts/support entitlements are accessible.
- Recovery procedures and specialist escalation are clear.
- Effective time and hypercare boundaries are recorded.

### 21.2. Hypercare

During hypercare, monitor incidents, alert acknowledgements, manual interventions, backlogs, SLIs/SLOs, and escalations to the handing-over team. Every instance where the previous team must step in to perform a task for the new team should be logged to review competency gaps.

### 21.3. Post-Go-Live Review

At the scheduled checkpoint:

- Compare actual traffic/latency/errors against readiness assumptions.
- Check expiry backlog and event reconciliation.
- Review incidents/near misses and alert noise.
- Track progress on improvements and exceptions.
- Evaluate hypercare exit criteria.
- Update service documentation and the evidence register.

## 22. Sample Consolidated Readiness Package

The template below illustrates how components link together. References are simulated IDs; in real implementations, point to existing artifacts in a controlled repository.

```yaml
service_readiness:
  service:
    name: inventory-reservation-api
    release: "1.0.0"
    environment: production
    criticality: high
    owner: commerce-service-owner
    technical_owner: inventory-platform-team
    operational_owner: commerce-operations
  scope:
    critical_journeys:
      - create-reservation
      - commit-reservation
      - release-expired-reservation
    regions: [primary, recovery]
  objectives:
    availability_slo: "99.9% monthly"
    reserve_latency_p95: "250ms"
    rto: "60m"
    rpo: "5m"
  controls:
    monitoring: verified
    alert_routing: verified
    incident_runbooks: verified
    backup_restore: verified
    security_access: verified
    release_rollback: verified
    oncall_coverage: verified
  evidence_register: ORR-EVIDENCE-001
  findings:
    blockers: []
    improvements:
      - id: F-02
        owner: observability-team
        due_date: "2026-12-15"
  decision:
    status: conditional_go
    authority: production-readiness-authority
    conditions:
      - canary_5_percent
      - heightened_monitoring
      - stop_on_inventory_invariant_violation
    review_checkpoint: after_initial_canary_window
```

The template is not a real record and does not assert that controls are verified. Learners must link each `verified` entry to an evidence ID, reviewer, and check timestamp. If blockers exist, do not fill in `conditional_go` just to complete the template.

## 23. Capstone Practice Exercise

Work in teams and prepare a brief ORR package for the Inventory Reservation API. Use the case assumptions or substitute a service you know well.

### Part A — Service Context

1. Write the service charter, business capability, and criticality.
2. Define in-scope/out-of-scope items.
3. Draw the architecture/dependency map.
4. Establish ownership/RACI and on-call escalation.

### Part B — Reliability Objectives

1. Identify at least two critical user journeys.
2. Write at least three SLIs and two SLOs with measurement windows.
3. Define error budgets/rollout guardrails.
4. Build a workload profile and capacity test plan.
5. Write an RTO/RPO and restore validation plan.

### Part C — Operational Controls

1. Build an access/security checklist.
2. Write an alert catalog with owner, severity, route, and runbook.
3. Choose three critical runbooks and describe stop conditions.
4. Write an incident response/tabletop scenario.
5. Write a release, pause, rollback/forward-fix, and resume plan.

### Part D — Evidence and Decision

1. Create an evidence register with at least 10 criteria.
2. Record producer, owner, reviewer, and freshness.
3. Classify the six findings in the case.
4. Create a remediation/retest plan.
5. Write an ORR decision record and handover acceptance.

### Part E — Presentation

Present in 10–15 minutes:

- What does the service do and what can cause the biggest impact?
- Which hard gates have been proven?
- Which evidence is missing or stale?
- Which findings are blockers and why?
- Who has authority to make the decision?
- If go/conditional go, what are the stop conditions and recovery plan?
- Which team assumes responsibility and from what point in time?

## 24. Practice Evaluation Rubric

| Criterion | Not met | Basic pass | Strong pass |
|---|---|---|---|
| Service scope | Vague, missing owners/dependencies. | Scope and primary owners clear. | Covers boundaries, critical journeys, and support interfaces. |
| Reliability objectives | Metrics not tied to user journeys. | Has SLIs/SLOs and windows. | Includes good/bad events, guardrails, error budgets, and limitations. |
| Capacity/recovery | Lists only config or backup jobs. | Has test plan and RTO/RPO. | Includes workload evidence, restore/reconciliation, and failure scenarios. |
| Security/operations | Missing access, alerts, or runbooks. | Has controls and owners. | Includes verification, stop conditions, and escalation evidence. |
| Evidence traceability | Scattered links, missing reviewers. | Criteria linked to evidence/owners. | Includes source, scope, freshness, result, reviewer, and decision. |
| Risk decision | Classified by gut feel. | Has blockers/improvements and rationale. | Based on residual risk, authority, expiry, and mitigation. |
| Handover | Only documentation/training attendance. | Has competency and rotas. | Includes practical evidence, coverage, acceptance conditions, and hypercare. |
| ORR presentation | No clear decision. | Has go/no-go and actions. | Decision is traceable with scope, stop/exit conditions, and owners. |

### 24.1. Critical Fail

The exercise fails if:

- Marking go while a hard gate fails without valid authority/policy.
- Using backup job success in place of restore evidence.
- Failing to identify owners/on-call for a critical service.
- Ignoring security exposure or data integrity risks.
- Having no way to stop a rollout or verify recovery.
- Marking out-of-scope evidence as passed.
- Transferring responsibility to a team lacking competency/coverage without valid guardrails.

## 25. Common Mistakes When Building a Readiness Package

**Starting from a checklist instead of understanding the service.** Checklists can miss critical journeys. Start from business capabilities, architecture, and failure modes.

**Using design documents as operational evidence.** Designs describe intent, not proven behavior. Add tests, rehearsals, and operational records.

**Measuring infrastructure instead of user journeys.** Healthy pods do not prove reservations succeed. Measure business outcomes and invariants.

**Leaving dependencies out of review scope.** Services can fail due to providers or consumers. Build a dependency map and escalation paths.

**Treating backups as recovery readiness.** Without restore tests, actual RTO/RPO is unknown. Rehearse restores and reconciliation.

**Alerts with no recipients.** Rules exist but pages never reach on-call. Test end to end including backup rotations.

**Runbooks without stop conditions.** Operators may continue mutating state when state is ambiguous. Document preconditions, guardrails, and escalation.

**Evidence without freshness/scope.** Stale artifacts or wrong environments create false confidence. Record versions, timestamps, and revalidation triggers.

**Aggregating pass rates to hide blockers.** Hard gates must be reviewed separately by criticality.

**Handover based on attendance.** The receiving team has not proven it can operate. Use reverse-shadowing and practical assessments.

**Conditional go without stop/expiry.** Conditions are forgotten after release. Attach owners, metrics, deadlines, and review triggers.

## 26. ORR Package Completion Checklist

- [ ] Service charter, business capability, criticality, and scope confirmed.
- [ ] Architecture, data flows, trust boundaries, and dependency map have owners.
- [ ] Responsibility/RACI, decision authority, and support model are clear.
- [ ] Critical journeys and failure modes identified.
- [ ] SLIs/SLOs have definitions, sources, windows, targets, and owners.
- [ ] Alerts have severities, routes, runbooks, and test evidence.
- [ ] Capacity profile, load/soak/burst tests, and headroom reviewed.
- [ ] Data invariants, idempotency, event replay, and reconciliation checked.
- [ ] Backup/restore has measured RTO/RPO and integrity evidence.
- [ ] Security, IAM, secrets, certificates, and vulnerability findings reviewed.
- [ ] Vendor/support lifecycle and escalation paths confirmed.
- [ ] Critical runbooks have preconditions, stop conditions, and postconditions.
- [ ] Incident response, on-call, and communication rehearsed.
- [ ] Release/canary/pause/rollback/forward-fix/resume plan verified.
- [ ] Evidence register links criteria, artifacts, owners, and reviewers.
- [ ] Findings/risks/exceptions have classifications, mitigations, authority, and expiry.
- [ ] Handover competency, rotas, access, and hypercare confirmed.
- [ ] ORR decision has scope, approver, conditions, and next review.
- [ ] Post-release improvements have owners, deadlines, and acceptance criteria.

A strong readiness package is not a thick pile of documents, but an evidence chain connecting business requirements to real operational capability. For each critical journey, the team must know what needs protection, who is accountable, what signals detect failures, how to act safely, and what evidence proves controls work. When evidence, owners, risks, and decisions are linked, the ORR can reach a clear conclusion, the receiving team can take over with verified competency, and the service has a solid foundation for monitoring and improvement after go-live.
