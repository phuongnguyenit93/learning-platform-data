# Availability Requirements in Security Assurance: From Business Objectives to Operational Evidence

## 1. What is an availability requirement?

**Availability** is the security property reflecting that **systems, data, and functions are usable by authorized subjects when needed**. Within the CIA triad (*Confidentiality – Integrity – Availability*), availability is not merely "the server is still running". A system returning HTTP 200 that fails to return grades, blocks user logins, misses deadlines for data access, or stalls queues is still **business-unavailable**.

An **availability requirement** is a testable specification defining *target services, behaviors to maintain, load and fault conditions, metrics, thresholds, time windows, exceptions, responsibilities, and verification methods*.

In the **Security requirements** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely writing "the system must always be available" but establishing the chain:

**Business context → risk scenarios → measurable requirements → architecture/controls → testing → evidence → pass/fail evaluation → remediation and reassessment.**

For example, in a Java/Spring Boot learning platform:

- Learners must be able to view lectures and submit assignments before deadlines.
- Instructors must be able to access class rosters and grade within authorized scopes.
- Authentication/authorization must not turn into "grant all access" when the IdP or policy service fails.
- Confirmed submission records must be protected against loss when databases or infrastructure zones fail.
- The system must measure **whether learners actually complete tasks**, not merely whether containers are alive.

> **Principle:** Availability must be defined for a **specific user journey, timeframe, and quality level**. Never equate infrastructure uptime with business completion capability.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish availability, reliability, resilience, durability, recoverability, performance, and security.
2. Write requirements that are **clearly scoped, measurable, and testable**, replacing vague adjectives.
3. Define SLIs/SLOs, error budgets, business criticality, RTO/RPO, and measurement assumptions.
4. Analyze threat scenarios: DDoS, resource exhaustion, dependency outages, deployment defects, ransomware, data corruption, and failures in security controls.
5. Select security controls/architectures for high availability, graceful degradation, rate limiting, circuit breakers, backups, disaster recovery, and monitoring.
6. Design **approved** load/stress/soak/failover/restore/chaos tests, evaluate outcomes, and preserve security invariants.
7. Build traceability matrices from business objectives to requirements, controls, tests, evidence, findings, and continuous assurance.

## 2. Availability vs. reliability, resilience, performance, and durability

| Concept | Question it answers | LMS example | What must not be inferred |
| --- | --- | --- | --- |
| **Availability** | Can authorized users use the function when needed? | Submitting an assignment before the deadline succeeds. | Active CPU does not guarantee tasks succeed. |
| **Reliability** | Does the function work accurately and consistently under defined time and conditions? | Every submission request is processed consistently. | High reliability does not guarantee fast disaster recovery. |
| **Resilience** | Under faults/attacks, how does the system absorb, adapt, and recover? | One node dies; remaining nodes absorb traffic. | Auto-restart does not mean surviving every fault class. |
| **Recoverability** | Can services/data be restored after disruption, and how fast? | Restoring the database and bringing the API back up. | Having backups does not prove restore succeeds. |
| **Durability** | Does committed data survive failures? | Submissions confirmed successful do not vanish. | High uptime does not guarantee data is unlost/uncorrupted. |
| **Performance** | What are latency/throughput under load? | Submission p95 completes below threshold. | Fast error responses still mean unavailable service. |
| **Capacity** | Ability to serve expected and burst loads. | Serving thousands of concurrent exams/submissions. | Scaling out does not fix DB or vendor bottlenecks. |
| **Security availability** | Are service disruptions from bugs or attacks prevented/detected/recovered? | Rate limits block bots without locking out valid learners. | Increasing availability must never sacrifice authentication/authorization. |

**These attributes are related yet non-interchangeable.** An API reporting 99.99% availability on network health checks is still unusable if each submission takes 3 minutes and times out.

## 3. Defining service boundaries and user journeys

Before setting percentage targets, state **which services and behaviors** are assured. Examples for a learning platform:

| User journey / capability | Core components | Consequence if disrupted |
| --- | --- | --- |
| **Learner login** | IdP/SSO, auth gateway, session service. | Blocked from system even if backend apps run. |
| **View lectures** | Web/API, CDN, object storage, authorization. | Learning disrupted; can fall back to permitted cached content. |
| **Submit assignments** | Submission API, DB, object storage, virus scan/queue. | Misses deadlines; risks lost submissions or duplicates. |
| **View grades** | Grade API, DB, authorization, audit. | Users cannot see results; sensitive data needs protection. |
| **Online exams** | Session/proctoring if used, timers, submissions, DB. | Affects assessment fairness and exam integrity. |
| **Send notifications** | Event bus, outbox, email/push vendors. | Delayed notices; controlled delay often acceptable. |
| **Operational reporting** | Warehouse/analytics/dashboards. | Can be deprioritized during exams to protect core tasks. |

### Sample scope statement

> **AV-SCOPE-01:** Evaluate availability for the journey "authenticated learner submits an assignment before deadline", spanning web/API gateway through authentication, metadata API, object storage, database commit, and submission receipt; applies to production in the designated deployment region during submission windows and rolling 30-day windows. Excludes end-user internet connection quality, yet all organization-selected dependencies must be inventoried with explicit measurement/exclusion rules.

Crucially, **do not automatically exclude all third-party incidents from SLOs**. If the organization chose an IdP or cloud storage dependency, users still suffer real impact when it fails. Measurement scope and contractual responsibilities must be defined transparently.

## 4. From business impact to availability targets

Do not pick "five nines" just because it sounds professional. Targets stem from disruption consequences across specific time windows and users.

| Criterion | Example question | Approach |
| --- | --- | --- |
| **Criticality** | How does downtime impact learners, exam scores, rights, or revenue? | Prioritize submissions/exams over analytics dashboards. |
| **Time sensitivity** | Are there deadlines or peak windows? | Set distinct peak profiles vs. off-peak if approved. |
| **User population** | Is one class or the entire organization affected? | Segment by region, tenant, and cohort. |
| **Data loss tolerance** | How much confirmed data can be lost? | Define RPO and acknowledgment semantics. |
| **Recovery urgency** | By when must recovery finish? | Define RTO per tier/service. |
| **Adversarial exposure** | Are bots/DDoS, credential attacks, malware, or ransomware risks present? | Design controls per threat model. |
| **Dependencies** | Which IdP, DNS, payments, storage, cloud region, or vendor is an SPOF? | Map dependency graphs and valid fallbacks. |
| **Legal/contract** | What availability commitments and notice/remediation duties exist? | Separate internal SLOs from contractual SLAs. |

### Business Impact Analysis (BIA)

A **BIA** links functions to impact across outage durations. It underpins recovery objectives and restoration priorities. BIA is not technical architecture: two services sharing an RTO may need totally different solutions due to dependencies, budgets, and data.

Guiding example: *If learners cannot submit during the final 15 minutes before a deadline, consequences may far exceed a one-hour dashboard outage at midnight.* Thus monitor **error distribution over time**, not just monthly averages.

## 5. Writing verifiable availability requirements

A good requirement typically includes:

1. **Identifier + version:** unique code, approver, status.
2. **Capability + eligible users:** feature and applicable subjects.
3. **Operating conditions:** load, region, time, dependencies, assumptions.
4. **Expected behavior:** clear outcome including error and data handling.
5. **Metric + threshold + window:** what is measured, threshold, and window.
6. **Measurement method:** observation point, denominator, exclusions, synthetic/user monitoring.
7. **Verification:** tests, expected/actual/evidence, and pass decision.
8. **Owner + escalation:** who implements, monitors, and approves exceptions.

### Vague requirements and improved rewrites

| Vague statement | Why inadequate | Better requirement |
| --- | --- | --- |
| "System must always be online." | Lacks feature, threshold, and window. | "Submission API maintains eligible successful submissions SLI ≥99.95% over rolling 30-day windows per SLI-AV-01." |
| "Recover quickly on failure." | Lacks start point, service order, tests. | "Following a declared regional DB outage, restore authorized submission intake within approved RTO, verified via failover drills." |
| "Never lose data." | Lacks which data, pre/post commit, fault class. | "Submissions returning COMMITTED receipts are protected per applicable RPO; tests reconcile receipts with objects/DB post-restore." |
| "Prevent DDoS." | Lacks load level, valid users, measurement. | "Under approved test loads, rate controls throttle bot traffic while preserving SLO/latency for eligible user cohorts." |
| "Have backups for availability." | Proves neither restore nor dependencies. | "Backups meet retention and RPO; restore drills pass RTO/data-integrity criteria with evidence." |

### Given–When–Then template

> **AV-REQ-01 – Submission availability:** **Given** an authenticated learner authorized to submit, file within limits, and the system operating within the approved traffic envelope; **When** sending valid submission requests in the measurement window; **Then** successful completion rate per SLI-AV-01 reaches at least 99.95% over 30 days, with failures measured and reported by cohort/region including in-scope dependencies.

The 99.95% value is an **example**, not a mandatory target for all organizations. Finalize measurement definitions and business reviews before committing.

## 6. SLI, SLO, and SLA: three non-identical concepts

- **SLI (Service Level Indicator):** actual measurement of a service property, e.g., ratio of successful eligible submission requests.
- **SLO (Service Level Objective):** target for an SLI over a defined window and scope, e.g., ≥99.95% over 30 days.
- **SLA (Service Level Agreement):** contractual/service commitment with scope, obligations, and remedies on breach; not necessarily identical to technical SLOs.

### Request-based availability SLI

\[
\mathrm{SLI}_{availability} =
\frac{\text{eligible good events}}
{\text{eligible total events}}\times100\%
\]

**"Good" and "eligible" must be defined.** For example:

- "Good": valid submission request receives a `COMMITTED` receipt backed by durable data per contract within approved latency limits.
- "Eligible": request from an authorized learner with valid format/size targeting an in-scope production endpoint.
- Client 4xx errors from missing authorization or invalid files may be excluded from the availability denominator, **yet 429/503 responses hitting valid learners due to server overload** must not be arbitrarily excluded to pad metrics.
- HTTP 200 returned after merely queuing a task without durability guarantees that later drops submissions **must not count as "Good"** when business rules require durable receipts.
- Retries inflate request counts and can mask user experience; measure both *attempt-based* and *user-journey-based* rates when needed.

### Time-based availability

\[
\mathrm{Availability}_{time} =
\frac{\text{time meeting service criteria}}
{\text{total in-scope time}}\times100\%
\]

Time-based metrics may suit service probes, yet **"process alive" does not mean "journey usable"**. Time-based and request-based rates can diverge sharply during peak hours; when tracking both, publish each clearly.

## 7. Error budgets and avoiding hidden outages

**Error budget** expresses the portion of failures/downtime permitted by an SLO within a defined window.

With a 99.95% request-based SLO, the error budget is 0.05% of eligible events. Across 2,000,000 eligible events in that window, the budget equals **1,000 bad events**. With a 99.95% time-based SLO over 30 days (43,200 minutes), the budget equals roughly **21.6 minutes** below service criteria. The two calculations are **not interchangeable** when traffic volume varies over time.

| Illustrative SLO | 30-day time-based error budget | Conditions |
| --- | --- | --- |
| 99.0% | 432 minutes (7 hours 12 minutes) | Assumes measurement over full 43,200 minutes. |
| 99.9% | 43.2 minutes | Do not automatically exclude planned maintenance unless defined/approved. |
| 99.95% | 21.6 minutes | Agree on rounding and error-interval calculation rules. |
| 99.99% | 4.32 minutes | Cost and operational difficulty may rise substantially. |

**Error budgets are not licenses to cause failures or bypass security.** They balance change velocity, releases, and risk; security controls must still satisfy their own obligations.

### Ways SLOs get gamed

- Measuring uptime only on the healthiest node.
- Ignoring authentication outages because "the vendor runs the IdP".
- Dropping all peak-hour 5xx responses as "abnormal traffic".
- Changing SLI definitions mid-month without versioning/reconciling.
- Averaging outage minutes across zero-traffic regions to dilute user-facing downtime.
- Measuring synthetic probes from inside the same VPC while external internet users cannot connect.

**Assurance requires reproducible measurement methods**, including query pipelines, metric labels, retention, exclusion decisions, and dashboard change controls.

## 8. Error distribution and experience-based metrics

Never judge availability solely by overall averages. Inspect:

| Perspective | Why needed? | Example |
| --- | --- | --- |
| **Region/AZ** | Global averages mask single-region outages. | Learners in region A cannot load lectures. |
| **Tenant/cohort** | One school or class fails while overall system stays green. | One tenant has a broken storage bucket mapping. |
| **User journey** | Login works yet submissions fail. | Submit receipts fail to commit. |
| **Time of day** | A 5-minute outage right before a deadline outweighs off-peak downtime. | Exam system during peak test hours. |
| **Client type** | Mobile, web, and older browsers fail differently. | Mobile timeouts due to DNS/certs. |
| **Dependency** | API availability hinges on DB/IdP/storage. | Stale read-only DB replica or storage outage. |
| **Latency/tail** | Rising p95/p99 makes journeys unusable without 5xx errors. | Submissions take 90 seconds, users abandon. |

An availability requirement may need a **companion latency/quality requirement**, e.g., "95% of good submissions complete within 3 seconds at defined load", yet **thresholds and measurement methods must be approved per business need** rather than assumed identical across all use cases.

## 9. RTO, RPO, and recovery objectives

**RTO (Recovery Time Objective)** is the target duration to restore an operation/service after an incident from a defined start anchor and usability definition. **RPO (Recovery Point Objective)** is the maximum acceptable time-equivalent data loss upon recovery.

| Objective | Answers | Example and check |
| --- | --- | --- |
| **RTO** | After a defined disruption, how soon must service capability return? | Restore submission API to usable state within ≤30 minutes after declaring incident; test failover/restore. |
| **RPO** | At most how much recent pre-outage data may be lost? | Recovery point no older than 5 minutes prior to outage; reconcile commits. |
| **Maximum tolerable downtime / disruption** | Max outage duration before unacceptable impact? | BIA sets limit; RTO should generally fit inside it. |
| **Backup retention** | How long are recovery copies kept? | 30 days or actual policy; does not replace RPO. |
| **Recovery verification** | Post-restore, are data, permissions, and controls intact? | Receipt reconciliation, security invariants, corruption tests. |

Figures above are **illustrative**, selected per risk/business needs. RTO and RPO are **design/measurement targets**, not automatic guarantees across every incident.

### Distinguishing recovery point from backup schedule

If the DB backs up only once every 24 hours, you cannot claim a 5-minute RPO. Achieving tight RPOs requires log shipping/replication, frequent backups, transaction durability, and failover testing. **Replication does not replace backups**: accidental deletes, corruption, or ransomware replicate to standbys too.

### When does the RTO clock start?

Define the anchor: when the fault begins, when detected, when declared, or when failover triggers? If an SLO states "30 minutes from declaration" yet detection takes 45 minutes, users suffer 75 minutes. Also measure **time to detect, time to declare, time to mitigate, and total user-visible outage**.

## 10. Dependency diagrams and single points of failure

A submission journey spans multiple independent components; end-to-end availability requires checking the full chain.

```mermaid
flowchart LR
  U["Learner"] --> EDGE["DNS / CDN / API Gateway"]
  EDGE --> AUTH["IdP / session / authorization"]
  EDGE --> APP["Submission API (Spring Boot)"]
  AUTH --> APP
  APP --> DB[("Primary DB / replication")]
  APP --> OBJ[("Object storage")]
  APP --> OUTBOX[("Outbox / queue")]
  OUTBOX --> SCAN["AV / processing worker"]
  DB --> BACK[("Backup / recovery copies")]
  OBJ --> BACK
  OBS["Telemetry / synthetic probes"] -.-> EDGE
  OBS -.-> APP
  OBS -.-> DB
  OBS -.-> OUTBOX
```

**Design questions:**

- Do DNS, ingress, load balancers, nodes, and service discovery have redundancy?
- Do IdP/token validators/authorization cause outages when unreachable?
- Do databases/queues/storage have single points of failure or quota/rate bottlenecks?
- If object storage accepts a file yet DB commit fails, what state is the submission in?
- If DB commits yet the HTTP response drops, do retries create duplicate submissions?
- If virus scanning/workers slow down, should intake block or separate pending/accepted semantics?
- Can backups restore if the primary account is compromised, encryption keys are lost, or the region is down?

**Availability is a journey property**, not simple multiplication of advertised vendor uptimes; failures correlate (shared region, DNS, IAM, control plane, KMS, or operators).

## 11. Security boundary: availability must never cause fail-open

A system that stays up by allowing unauthorized access fails security assurance. When security dependencies fail, apply an **intentional failure policy**.

| Scenario | Dangerous behavior | Behavior to evaluate |
| --- | --- | --- |
| **IdP down** | Disable auth so learners "can still get in". | Separate already-verified sessions/tokens from new logins; TTL/caching per risk. |
| **Authorization PDP unavailable** | Permit all roles/tenants because "cannot reach policy". | Fail closed for sensitive actions, or tightly bounded stale decisions if approved. |
| **KMS unavailable** | Fall back to plaintext or hardcoded keys in production. | Degrade/queue/retry where feasible; never expose data/keys. |
| **WAF/rate limit outage** | Disable all abuse protections indefinitely. | Emergency policy with traffic protection, owner, expiry, and monitoring. |
| **Audit pipeline unavailable** | Silently drop critical security events. | Buffer/retry or restrict unauditable actions per policy; alert on evidence gaps. |
| **Storage read-only** | Accept submissions and return SUCCESS without committing. | Reject or durably queue with accurate receipt semantics. |

Not every feature must halt when a security dependency breaks. Systems may keep serving **public content**, honor **verified short-lived caches for authorized users**, or show maintenance notices. Yet any graceful degradation requires **policy, scope, security invariants, and tests**.

## 12. Threat modeling for availability

| Threat ID | Scenario | Consequence | Controls to evaluate |
| --- | --- | --- | --- |
| **THR-AV-01** | Volumetric edge DDoS. | Legitimate learners locked out. | Upstream mitigation, CDN/WAF, traffic drills, vendor capacity. |
| **THR-AV-02** | App-layer request flood or login bots. | Exhausts threads, connections, DB pools. | Identity/IP/context rate limits, quotas, backpressure. |
| **THR-AV-03** | Slowloris/huge payloads, zip bombs, parser abuse. | Exhausts memory/CPU, crashes workers. | Body limits, timeouts, bounded parsing/scanning. |
| **THR-AV-04** | Primary DB power loss or region outage. | Submissions fail to commit. | HA/failover, multi-AZ, tested recovery. |
| **THR-AV-05** | Queue consumers stall, backlog grows unbounded. | Submission notices/scans delayed, disk fills. | Queue depth alerts, DLQ, scaling, retries, priorities. |
| **THR-AV-06** | IdP, KMS, or DNS vendor outage. | User journeys disrupted. | Dependency risk, cache policy, valid alternate paths. |
| **THR-AV-07** | Bad deploy or incompatible schema migration. | Widespread API crashes/5xx. | Canaries, feature flags, compatibility, rollbacks, release gates. |
| **THR-AV-08** | Ransomware deletes/encrypts DB and online backups. | Service halts, data recovery blocked. | Immutable/offline backups, credential separation, restore drills. |
| **THR-AV-09** | Certificate/key expiry or botched rotation. | TLS/secret access breaks. | Inventories, expiry alerts, overlap tests. |
| **THR-AV-10** | Learner submits repeatedly on response timeouts. | Duplicate writes, inconsistency, extra load. | Idempotency keys, transaction semantics, retry budgets. |
| **THR-AV-11** | Cache stampede/hot keys. | Cascading failure to DB. | TTL jitter, request coalescing, concurrency bounds. |
| **THR-AV-12** | Observability pipeline dies. | Outages undetected, bogus SLOs reported. | Synthetic probes, telemetry health, independent checks. |
| **THR-AV-13** | Attacker abuses account lockout/rate limits. | Denial-of-service against valid users. | Adaptive controls, safe lockouts, anti-enumeration. |
| **THR-AV-14** | Data corruption replicates across standbys. | Restoring from replica fails. | Point-in-time recovery, backup isolation, restore verification. |
| **THR-AV-15** | Split-brain/dual-master writes during failover. | Lost/overwritten submissions. | Fencing, leader election, consistency policies, drills. |
| **THR-AV-16** | Privileged employee deletes resources or breaks policy. | Major outage or disabled DR. | Least privilege, change reviews, break-glass, auditing. |

**A threat model describes potential events; a finding requires evidence** that a control fails a requirement in scope. Use risk to prioritize assessments rather than marking every threat FAIL automatically.

## 13. Fault classes to include in the reliability envelope

A testable requirement must state **which fault types** the system can survive:

| Fault model | Example | Test evidence |
| --- | --- | --- |
| **Single-instance failure** | One Spring Boot pod crashes. | Kubernetes restarts, traffic reroutes, request outcomes. |
| **Zone failure** | One availability zone becomes unreachable. | Multi-AZ failover drill, regional metrics. |
| **Region failure** | Data center/cloud region lost. | DR switch procedure, data recovery, and DNS timing. |
| **Dependency degradation** | IdP/KMS/queue latency spikes or times out. | Timeouts/circuit breakers, security failure tests. |
| **Network partition** | Services lose reachability to DB/leader. | Consistency/fencing, failover correctness. |
| **Capacity pressure** | Traffic spike, connection pool exhausted. | Stress/overload tests, queue/backpressure metrics. |
| **Malicious traffic** | Bots drive up request rates. | Approved load + abuse tests, legitimate-user SLIs. |
| **Data loss/corruption** | Storage error, operator mistake, ransomware. | PITR/immutable backup restores and reconciliation. |
| **Change-induced failure** | Botched deploy/schema/cert/secret rotation. | Canary/rollback/compatibility drills. |

Never claim "disaster resilient" after only killing one pod. Fault models must document **assumptions, recovery tiers, test bounds, and source evidence**.

## 14. Availability controls must align with failure domains

**High Availability (HA)** encompasses designs reducing impact from faults within the chosen failure model. HA does not mean "zero downtime ever" and does not replace **Disaster Recovery (DR)**.

| Objective | Design control | Failure mode to watch | Assurance evidence |
| --- | --- | --- | --- |
| One instance dies yet service continues. | Replicas, readiness probes, health routing. | Shared configs/DB/pools can still fail. | Pod-kill drills, synthetic user flows. |
| One AZ lost yet other AZs serve. | Multi-AZ, load-balancer spread, DB failover. | Quorum, cross-AZ latency, zonal dependencies. | AZ-failure exercises, placement and traffic evidence. |
| Bad release avoids wide outage. | Canary/blue-green, feature flags, rollbacks. | Schema changes, shared migrations, bad configs. | Canary gates, rollback tests, change records. |
| DB failover avoids corrupting submissions. | Replication, fencing, transaction durability. | Split-brain, stale replicas, lost acked writes. | Failover tests + data reconciliation. |
| Region outage stays within RTO. | Cross-region DR, backups, runbooks, routing. | Control plane, data sync, DNS TTL, regional KMS/IdP. | Timed recovery drills + RPO evidence. |
| Attack traffic does not block valid users. | Upstream DDoS protection, rate limiting, quotas. | Shared rate-limit stores, false positives, exhaustion. | Approved adversarial capacity tests. |

### Avoiding "illusory redundancy"

Two instances on the same node or AZ, two storage copies in the same account, or two API gateways sharing one IAM/control plane **do not provide corresponding fault independence**. Assess:

- **Failure domains:** process, node, rack, AZ, region, account, provider, organization.
- **Common-mode failures:** shared configs, buggy releases, certificates, DNS, identity providers, KMS, networks.
- **Operational dependencies:** humans, recovery permissions, documentation, and tool access during incidents.
- **Capacity after failover:** can survivors handle traffic when part of the infrastructure is gone?

Stricter availability targets demand **evidence of failure independence and recoverability**, not merely replica counts.

## 15. Tiering criticality and setting grounded targets

Organizations can classify services into **criticality tiers** with distinct profiles. This table illustrates the concept and **is not a mandatory standard**:

| Illustrative tier | Capability | Primary objective | Priority verification |
| --- | --- | --- | --- |
| **T1 – Mission critical** | Exam submissions during timed sessions. | Tight journey/peak-window SLO, BIA-aligned RTO/RPO. | E2E submit, overload, AZ/DB outages, restores, receipts. |
| **T2 – Business critical** | Login/viewing personal data. | Journey SLOs, no authn/authz fail-open. | IdP outages, token TTLs, DB failover, p95/p99. |
| **T3 – Important** | Viewing lectures, authorized materials. | Graceful degradation, caching, regional metrics. | CDN/object storage failures, client experience. |
| **T4 – Deferrable** | Non-real-time analytics reports. | Backlogs/reprocessing and completion deadlines. | Queue recovery, idempotency, data freshness, batch completion. |

T1 does not always require "99.999%"; sometimes **exam timing and formal deadline-extension processes** matter more than optimizing monthly uptime averages. Business owners must approve recovery strategies, not SREs setting SLOs alone.

## 16. Graceful degradation: reducing features while keeping security invariants

**Graceful degradation** lets a system continue offering a **smaller feature subset** when a dependency fails, displaying status honestly.

| Outage | Can retain | Must avoid |
| --- | --- | --- |
| Recommendation engine down | Display non-personalized course catalog. | Serving another user's recommendations from cross-tenant cache mix-ups. |
| Email provider down | Persist submissions durably; ship notices later via outbox. | Treating email delivery as the sole confirmation of submission. |
| Analytics warehouse down | Keep learning/submissions running, delay dashboards. | Letting all APIs hammer warehouse retries and exhaust resources. |
| Auth service slow | Honor verified sessions within approved TTL/rules. | Allowing unverified new logins or dropping authorization. |
| DB read-only | Allow reading permitted valid data. | Returning success receipts for uncommitted submissions. |
| One AZ lost | Route to healthy AZs with enough capacity. | Writing to dual primaries causing split-brain. |

### Sample degraded-mode requirement

> **AV-REQ-07:** When the recommendation dependency is unavailable past the approved timeout, the course catalog page must keep displaying public/authorized courses without synchronous calls to the recommendation API; no personal data may leak, and degraded status must appear in telemetry.

"Fail closed" on authorization and "gracefully degrade" in the UI do not conflict when **public vs. verified paths** are designed cleanly.

## 17. Resource exhaustion, rate limiting, and admission control

Availability requirements must account for both **benign load** and **adversarial load**. Under overload, systems must prevent one slow component from triggering cascading failures.

### Control layers

1. **Edge/WAF/CDN/DDoS protection:** filter/block/slow invalid traffic at appropriate boundaries.
2. **Authentication-aware rate limits:** per account, IP, tenant, token/client, action, and risk profile.
3. **Per-resource quotas:** cap upload sizes, API concurrency, session creation, and job budgets.
4. **Timeouts/deadlines:** cap total wait times; propagate deadlines across call chains.
5. **Bulkheads:** isolate thread/connection pools between critical and non-critical flows.
6. **Circuit breakers:** stop piling requests onto failing dependencies, with half-open/recovery policies.
7. **Backpressure/admission control:** fail fast or enqueue with bounds rather than buffering infinitely.
8. **Autoscaling/capacity planning:** scale on meaningful signals with headroom and budgets.
9. **Retry discipline:** retry only recoverable errors with jitter/exponential backoff and capped attempts.
10. **Priority/fairness:** protect legitimate traffic and critical functions; avoid starvation.

### Rate limits can cause DoS for valid users

If a whole campus shares one NAT IP, a single bot can exhaust IP limits and lock out learners. Check **fairness, user/tenant limits, distinguishing abuse from peak hours, retry-after headers, and unlock paths**. Never cite blocked-request rates as high availability if valid requests were dropped.

### Retry storms

Suppose API A calls B, which calls C; each layer retries three times. One failing request multiplies calls to C during cascading outages. Enforce **end-to-end retry budgets**, deadlines, idempotency, circuit breakers, exponential backoff, and jitter; never "retry forever just in case".

## 18. Spring Boot: health probes are signals, not guarantees

Spring Boot Actuator exposes **liveness** and **readiness** probes. Understand:

- **Liveness:** is the process stuck in an unrecoverable state requiring a restart? Used solely to trigger restarts when truly needed.
- **Readiness:** can the instance safely receive new traffic? Used for traffic routing.
- **Dependency availability:** are DB/IdP/KMS responding? Not necessarily equivalent to process liveness.
- **User-journey availability:** can learners actually complete tasks? Requires synthetic/E2E probes and telemetry beyond health checks.

### Illustrative configuration

```yaml
# Spring Boot configuration example; check actual Boot/Actuator version.
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          additional-path: server:/readyz
        liveness:
          additional-path: server:/livez
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

**This is an illustrative configuration**, not guaranteed compatible across all versions/ports/topologies. Metrics endpoints must be protected appropriately without exposing secrets/PII. With Kubernetes/ingress, test **readiness transitions, startup, graceful termination, and routing** inside real clusters.

### Common probe pitfalls

| Anti-pattern | Consequence | How to evaluate |
| --- | --- | --- |
| Liveness checks external DB/KMS/IdP. | Dependency outage causes constant mass pod restarts. | Dependency-failure drills, restart counts. |
| Readiness always returns UP even when broken. | Traffic routes to failing instances. | Synthetic transactions, controlled dependency failures. |
| Probes too heavy or over long networks. | Probes amplify load/outages themselves. | Probe latency/timeout tests. |
| Missing startup probe for slow-booting apps. | Pods get killed before becoming ready. | Cold-start/load tests. |
| No graceful shutdown. | In-flight requests sever, causing lost/duplicate submissions. | Rolling update/drain tests. |
| One readiness failure drops all pods simultaneously. | Cascading outage. | Fault injection and capacity analysis. |

**Bounded conclusion:** `/actuator/health` returning UP supports only a narrow **component health** claim; it does not replace user-journey SLO evidence.

## 19. Java/Spring: idempotency for submission operations

Improving availability often requires retries; retrying write requests risks **creating duplicate data or unintended state changes**. Receipts must carry clear semantics: return `COMMITTED` only when durable data/transactions satisfy the contract.

### Illustrative pseudocode

```java
// Simplified application pseudocode, not copy-paste production code.
@Service
public class SubmissionService {
    private final SubmissionRepository submissions;
    private final AuthorizationPolicy policy;
    private final ReceiptRepository receipts;

    @Transactional
    public SubmissionReceipt submit(
            AuthenticatedPrincipal principal,
            UUID assignmentId,
            String idempotencyKey,
            SubmissionCommand command) {
        policy.requireCanSubmit(principal, assignmentId);

        // One subject + assignment + idempotency key identifies an intent.
        // A real implementation must use a DB unique constraint/lock
        // and verify matching request payload for repeated keys.
        SubmissionReceipt previous = receipts.findCommitted(
            principal.subjectId(), assignmentId, idempotencyKey);
        if (previous != null) {
            previous.requireSamePayload(command);
            return previous;
        }

        Submission stored = submissions.createAuthorized(
            principal.subjectId(), assignmentId, command);
        return receipts.recordCommitted(
            stored.id(), idempotencyKey, command.digest());
    }
}
```

**Critical limitation:** this pseudocode covers only the database transaction. If files upload to object storage outside the DB transaction, there is no automatic atomicity across both systems. Design **upload/session state, content checksums, transactions/outboxes, compensation/reconciliation, durable receipt semantics, duplicate requests, and crash recovery** explicitly. Never cite `@Transactional` as proof that writes across storage/queues are atomic.

### Sample acceptance criteria

> **AV-REQ-09:** When a valid submission request times out after server commit, retrying with the same idempotency key and payload must return the same receipt without creating another submission or overwriting data; retrying the same key with a different payload must be rejected or handled as a conflict per policy with safe auditing.

**Integrity is a precondition for meaningful availability:** "the service responded" is worthless if results are duplicated or corrupted.

## 20. Circuit breakers, timeouts, and bulkheads for dependencies

For example, `course-page` calls `recommendation-service` for course suggestions. When recommendations slow down, the main learning page must not hang forever.

### Illustrative Resilience4j config pseudocode

```yaml
resilience4j:
  circuitbreaker:
    instances:
      recommendation:
        slidingWindowSize: 100
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        waitDurationInOpenState: 30s
  timelimiter:
    instances:
      recommendation:
        timeoutDuration: 800ms
  bulkhead:
    instances:
      recommendation:
        maxConcurrentCalls: 30
        maxWaitDuration: 0ms
```

**These numbers are illustrative only and require load testing/tuning**; property support varies by Resilience4j/Spring versions, execution models, and how annotations/decorators are actually wired. Written configs do not prove code uses the circuit breaker or that time limiters actually cancel underlying HTTP calls.

### Mandatory questions

- Does the call-chain timeout budget fit user-journey deadlines?
- When the circuit breaker is OPEN, does the fallback remain **safe, authorized, and PII-free**?
- Do failure counters separate user-input 4xx errors from genuine 5xx/timeouts?
- Does half-open behavior avoid spiking traffic onto a recovering dependency?
- Are thread/connection pools isolated from critical submission flows?
- Upon dependency recovery, are stale/cached items still allowed and freshness-checked?
- Do tests prove fallback works **at runtime** rather than trusting property files alone?

## 21. Kubernetes and autoscaling: adding pods does not automatically hit SLOs

### Illustrative manifest

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: submission-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: submission-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

Values are illustrative only. An HPA requires **resource requests and metrics**, scheduling capacity, pod startup time, DB/storage/headroom, autoscaler behavior, and rollout constraints; `minReplicas=3` does not prove 3 pods span independent failure domains.

### Conditions to evaluate alongside HPA

| Control | Why needed? | Test |
| --- | --- | --- |
| **Pod distribution/anti-affinity/topology spread** | Avoid placing all pods on one node/AZ. | Terminate node/AZ scenarios. |
| **PodDisruptionBudget** | Limits voluntary disruptions; does not prevent all involuntary outages. | Rolling upgrades/drains. |
| **Readiness/startup/liveness** | Accurate routing and restarts. | Cold starts, dependency faults. |
| **Resource requests/limits** | Gives scheduler placement basis; avoids OOM/starvation. | Stress, OOM/load tests. |
| **Connection pools** | Scaling APIs can exhaust DB connections. | Connection exhaustion drills. |
| **Queue and worker capacity** | Fast API intake can explode worker backlogs. | Queue depth, processing deadlines. |
| **Circuit breakers/backpressure** | Stop hammering overloaded dependencies. | Inject timeouts/429/503. |

Availability architecture requires **capacity after failure**: when one AZ drops, do autoscaling/remaining nodes handle critical peak loads within target limits?

## 22. Database availability, consistency, and durability

Databases are typically the hardest dependency in high-availability architectures:

| Scenario | Problem | How to evaluate |
| --- | --- | --- |
| Primary failover | Leader switches while in-flight transactions may be incomplete. | Failover duration, transaction outcomes, duplicate retries. |
| Async replication lag | Replicas may lack latest writes. | RPO measurement, lag alerts, user-visible consistency. |
| Split-brain | Dual leaders accept conflicting writes. | Fencing, quorum/leader election, conflict tests. |
| Storage corruption | Errors replicate across copies. | PITR/backup restores, integrity checks. |
| Connection exhaustion | Retrying API pods starve DB connections. | Pool quotas, backpressure, and stress tests. |
| Schema migration | New/old code incompatible mid-rollout. | Expand-migrate-contract and rollback rehearsals. |
| Hot partitions | One overloaded tenant/assignment degrades everyone. | Per-tenant rate/capacity, workload isolation. |
| DB credentials/key rotation | Clients lose access after botched rotation. | Overlap/reconnect, secret distribution, KMS tests. |

### A boundary to define in the submission API

**At what point is "submission succeeded" considered durable?** If the database ACKs before replicating to the required level, potential data loss during failover must be accounted for in RPO. If the frontend displays success while files remain in unpersisted memory/queues, durability/availability requirements fail.

**Zero RPO** is a very strong commitment requiring specific architecture/consistency and fault-model testing. Never claim unconditional zero data loss across all disasters.

## 23. Backups and Disaster Recovery: restoration must actually work

**Having backups** is necessary in many recovery plans yet insufficient. DR programs must test **data, systems, encryption keys, access rights, people, and playbooks**.

### Backup/restore checklist

1. **Coverage:** DB, object storage, configs, IaC, KMS/keys, certificates, secret references, audits, metadata.
2. **Consistency:** related data backed up to aligned recovery points or clear reconciliation procedures.
3. **Frequency/retention:** matches RPO, data lifecycles, obligations, and threat models.
4. **Separation:** isolated accounts/regions/permissions, immutable/offline controls where needed against ransomware.
5. **Integrity:** checksums/signatures, alerts on backup job failures, verifying actual data rather than just files.
6. **Confidentiality:** backup/restore encryption and access controls; key recovery verified.
7. **Restore environment:** sufficient compute/network/IAM/DNS/KMS and capacity budgets during recovery.
8. **Runbooks:** procedures, service ordering, owners, approvals, fallbacks, and safety checks.
9. **Drills:** measure elapsed time and actual recovery points; reconcile receipts against records.
10. **Evidence:** test dates, restore scope, data samples, expected vs. actual RTO/RPO, gaps, retests.

### Ransomware and backup immutability

Attackers holding production admin rights can wipe online backups or break KMS credentials. If recovery from ransomware is required, implement **isolation, write-once/immutability, separation of duties, protected recovery identities, and compromise drills**, not just replication inside the same security boundary.

### DR runbooks cannot be just PDFs

They must be exercised by on-call staff on infrastructure running under real failure conditions. A runbook requiring login through a downed IdP or decrypting backups with keys trapped inside the lost region is a **circular dependency**. Evaluate break-glass access under security policy and audits.

## 24. Recovery ordering and multi-component systems

DR is not merely "restart all pods". Define **restoration ordering and principles**:

```mermaid
flowchart TD
  INC["Incident declared"] --> IMP["Assess blast radius and data integrity"]
  IMP --> SEC["Verify trusted recovery environment, identity and KMS"]
  SEC --> DATA["Restore DB / storage to approved recovery point"]
  DATA --> VERIFY["Reconcile receipts, records, schema and permissions"]
  VERIFY --> AUTH["Restore IdP / authn / authz paths"]
  AUTH --> CORE["Reopen core submissions under control"]
  CORE --> MON["Synthetic transactions + SLI, logs, saturation"]
  MON --> Q{"Meets acceptance and security invariants?"}
  Q -- "No" --> FIX["Fix / rollback / restrict"]
  FIX --> VERIFY
  Q -- "Yes" --> REST["Expand traffic, async workers and reports"]
```

This diagram is a **conceptual template**: exact ordering depends on architecture, BIA, and incident specifics. If authn/authz is needed to open DBs or restore apps, sequence per real dependencies, avoid deadlocks, and enforce controlled shortcuts only.

## 25. Observability: measuring availability when telemetry can fail too

Common operational signals include **latency, traffic, errors, and saturation** alongside business outcomes/quality. Yet pretty dashboards alone do not prove reliability.

| Data | Example | Interpretation risk |
| --- | --- | --- |
| **Business SLI** | Ratio of compliant submission receipts. | Counting only API successes misses users blocked at login. |
| **Latency distribution** | p50/p95/p99 per journey/region. | Averages hide tail latency and peaks. |
| **Errors** | 5xx, timeouts, DB commit failures, auth dependency errors. | 4xx/429 may reflect overload; never drop unconditionally. |
| **Traffic** | Eligible requests/s, concurrent sessions, deadline peaks. | Low traffic may reflect DNS/edge outages, not healthy systems. |
| **Saturation** | CPU, memory, thread pools, DB connections, queue depth, disk. | Low CPU does not prove end-to-end availability. |
| **Dependency health** | DNS, IdP, KMS, DB, object storage, vendors. | Internal health checks may differ from user paths. |
| **Telemetry health** | Collector lag, dropped metrics/logs, probe coverage. | "0 alerts" when sensors stop means NOT VERIFIED. |
| **Recovery** | Detect/declare/mitigate/recover timing, RPO loss. | Starting the clock at declaration hides detection lag. |

### Synthetic checks

Synthetic probes should run from **independent, user-representative** vantage points using valid test identities/data, exercising journey steps without leaking real content or causing uncontrolled side effects. For submissions, use **synthetic assignment classes** with cleanup/reconciliation and rate limits; never inject heavy load blindly into production.

### Error-budget-burn alerting

Do not alert merely because CPU crossed 80% for a minute. Combine **SLI burn rates, multi-window checks, business impact, and saturation** to cut false positives. Maintain owners/on-call, runbooks, severities, and escalation paths.

**When data is missing**, report "SLI unknown" or NOT VERIFIED rather than 100% availability.

## 26. Availability threats introduced by security controls

Security controls can **protect availability or trigger outages** if misdesigned. This is central to security assurance:

| Control | What it protects | Availability degradation risk | Recommended tests |
| --- | --- | --- | --- |
| **WAF / bot defense** | Blocks malicious traffic. | False positives block valid learners en masse. | Peak login/submission under mixed traffic. |
| **Rate limiting / account lockout** | Stops brute-force/abuse. | Attackers intentionally lock out accounts. | Fairness, NATs, lockout recovery. |
| **MFA / IdP** | Prevents account takeover. | Provider outage blocks all logins. | Outages, token/session validity, no fail-open. |
| **Authorization PDP** | Prevents privilege bypass. | PDP timeouts block legitimate features. | Safe caches/degraded modes, TTLs, and audits. |
| **Encryption / KMS** | Protects data and keys. | KMS outages render data unreadable. | Graceful handling, DR key recovery, no plaintext fallback. |
| **Malware scanning** | Blocks dangerous files. | Scan queue bottlenecks block submissions. | Pending/accepted semantics, scan bounds, and quarantine. |
| **Audit requirements** | Forensics/incident trails. | Blocking loggers crash APIs or drop logs. | Backpressure, loss accounting, secure buffers. |
| **Policy-as-code** | Protects deployments. | Faulty policies block all connections. | Canary policies, rollbacks, change gates. |

**The right requirement is not "availability beats security"**, but defining **security invariants** (no impersonation, no privilege bypass, no data/key exposure, no unconfirmed commit receipts) and testing that the system preserves them while degraded or recovering.

## 27. Sample requirement baseline for a learning platform

Codes `AV-REQ-01` through `AV-REQ-20` are **illustrative specification exercises**, not legal/mandatory standard clauses. All thresholds, metrics, and exceptions must be approved by owners.

| Requirement ID | Verifiable requirement statement | Verification method |
| --- | --- | --- |
| **AV-REQ-01** | Eligible learner submission journeys achieve successful completion SLI ≥99.95% over rolling 30-day windows per SLI-AV-01. | E2E telemetry + independent synthetic checks; verify numerator, denominator, exclusions. |
| **AV-REQ-02** | Within approved traffic envelopes, p95 submission completion latency stays within 3 seconds for defined test flows. | Load tests and production latency distributions by cohort/region. |
| **AV-REQ-03** | Losing one submission API pod leaves remaining instances serving eligible traffic without breaching SLOs/security invariants per fault model. | Pod kill/drain tests, readiness, and real journey outcomes. |
| **AV-REQ-04** | Losing one AZ does not block submissions beyond approved RTO; failover capacity handles peak envelopes. | Zone-failure exercises, autoscaling/DB failover, recorded outages. |
| **AV-REQ-05** | Regional disasters have recovery plans/tests proving RTO ≤30 minutes for designated capabilities. | Timed end-to-end DR drills; log detect/declare/recover separately. |
| **AV-REQ-06** | Recovery points for committed submissions meet RPO ≤5 minutes within the approved fault model. | DB/object storage restores + receipt reconciliation; inspect acked writes. |
| **AV-REQ-07** | Recommendation outages do not block access to authorized course content; no over-privileged fallbacks. | Dependency timeout/circuit-breaker tests, negative authz tests. |
| **AV-REQ-08** | Security dependency outages never fail open on protected data/actions. | IdP/PDP/KMS fault injection, deny/access audit tests. |
| **AV-REQ-09** | Retrying submissions with the same idempotency key/payload creates no duplicates; same key with differing payload triggers defined conflict handling. | Concurrent retries + lost-response tests, DB checks. |
| **AV-REQ-10** | Upload/file/body sizes, timeouts, and concurrency are bounded to prevent resource exhaustion past envelopes. | Abuse-resistant overload tests, memory/pool metrics. |
| **AV-REQ-11** | Under approved simulated bot traffic, service rates for legitimate learners remain within approved profiles. | Mixed legitimate+adversarial traffic tests, cohort fairness. |
| **AV-REQ-12** | Graceful deployments/rollbacks never drop committed submissions or issue bogus receipts. | Rolling/canary/rollback tests with in-flight requests. |
| **AV-REQ-13** | Data stores maintain failure-domain-isolated recovery copies restorable per approved retention/RPO. | Backup policies, integrity/restore drills, IAM/key access reviews. |
| **AV-REQ-14** | Monitoring detects business SLI drops, broken telemetry pipelines, or abnormal error-budget burn. | Alert pipeline tests, synthetic monitor failures, incident records. |
| **AV-REQ-15** | Queue backlogs, retries, and dead-letter queues are bounded/monitored; workers recover without duplicating tasks. | Queue crash/retry/replay tests, completion SLIs. |
| **AV-REQ-16** | KMS/IdP/cert rotations and outages have tested runbooks/paths without unsafe secret/auth fallbacks. | Rotation/outage drills, configuration and negative tests. |
| **AV-REQ-17** | Every critical dependency has an owner, failure mode, recovery dependencies, and impact mapping. | Dependency inventory, architecture review, third-party evidence. |
| **AV-REQ-18** | Service interruptions follow policy on-call/escalation, incident timelines, communications, and post-incident reviews. | Incident drills, evidence sampling, and retrospectives. |
| **AV-REQ-19** | Security/availability changes pass approved release gates and SLO impact assessments; rollbacks tested where feasible. | Change records, CI test reports, rollout evidence. |
| **AV-REQ-20** | Findings, exceptions, evidence, and reassessment triggers have clear owners/expiries and statuses. | Control registers, reviews/retests, and risk decisions. |

### Analyzing granularity of AV-REQ-05 and AV-REQ-06

Targets like RTO ≤30 minutes and RPO ≤5 minutes remain **under-specified for implementation** unless they document:

- Which fault triggers measurement: single-node crash, AZ loss, region loss, or ransomware?
- Does RTO start at fault occurrence, detection, declaration, or recovery trigger?
- Which data falls under RPO: DB rows only, file objects, or **all submissions holding receipts**?
- Does it apply during peak exam hours or only off-peak?
- Is read-only/degraded recovery permitted, and what defines "usable"?
- How are security/authorization and data reconciliation verified post-restore?

Baseline tables are **starting points**; owners must attach measurement contracts and acceptance tests prior to commitment.

## 28. Requirement records should be versioned

A requirement record in a backlog/control register can include:

| Attribute | Example |
| --- | --- |
| ID | `AV-REQ-01` |
| Name | Successful submission availability |
| Security objective | Availability of legitimate submission operations. |
| Business capability | Submission API and web journey. |
| Source/rationale | BIA exam-deadline impact and `THR-AV-01/04/07/10`. |
| Scope | Production tenants/cohorts/regions/endpoints, excluded assumptions. |
| Trigger/conditions | Traffic envelope, network conditions, fault model. |
| Measurable statement | SLI ≥99.95% in rolling 30-day windows. |
| SLI definition/version | `SLI-AV-01/v1` with queries/data dictionary, eligibility rules. |
| Controls | Edge protection, HA, DB durability, admission, idempotency. |
| Verification | `TC-AV-01/03/09/14` and operating evidence. |
| Owners | Submission service owner; business approver; independent assessor. |
| Evidence | Dashboard snapshots + exported query versions + tests + builds. |
| State | PROPOSED/APPROVED/IMPLEMENTED/VERIFIED/FAILED/EXCEPTION (per workflow). |
| Review triggers | Peak traffic, schema/IdP/DB changes, incidents, standard updates. |

**Approving a requirement differs from assessment results**. An APPROVED requirement may be unimplemented, an IMPLEMENTED control may be unproven operationally, and exceptions never turn FAIL into PASS.

## 29. Traceability from threats to evidence

An availability requirement gains assurance value when traceable back from **risks and business objectives** to tests and outcomes.

| Business/Risk | Requirement | Control | Assessment test | Evidence | Limitation |
| --- | --- | --- | --- | --- | --- |
| Learners lose submission access when pod dies. | AV-REQ-03 | Replicas, readiness, graceful shutdown. | TC-AV-03 | Pod kills + request outcomes + placement. | Does not prove zone/region failover. |
| DDoS chokes valid learner flows. | AV-REQ-11 | WAF/rate limits, quotas, capacity. | TC-AV-11/12 | Mixed-traffic synthetic results, false-block rates. | Valid only within approved test loads. |
| DB failure loses confirmed submissions. | AV-REQ-06/09 | Transactions/receipts, replication, restores. | TC-AV-06/09/18 | Receipt reconciliation + recovery points. | Does not cover all ransomware variants. |
| KMS outage triggers plaintext fallback. | AV-REQ-08/16 | Key isolation, timeouts, controlled failure. | TC-AV-16 | Audits, negative decrypt paths, config reviews. | Still needs backup/legacy app reviews. |
| New rollout causes wide outage. | AV-REQ-12/19 | Canaries/rollbacks, compatible migrations. | TC-AV-17 | Change records, deploy traces, rollback drills. | Specific to one build/cluster/release. |
| Metrics collector dies yet reports "100%". | AV-REQ-14 | Telemetry health, independent synthetic checks. | TC-AV-22 | Missing-data alerts and incident tests. | Does not guarantee all vantage points. |

### Assurance case

**Claim C1:** "Authorized learners can complete submissions within the approved availability profile."

**Subclaims:** gateway and auth do not fail open; API sustains load; DB/object store preserve committed data; single-component failures are tolerated; recovery meets bounds; telemetry reflects real behavior.

**Evidence:** SLI definitions/queries, scoped production observations, load+failure tests, DR drills, identity/authorization negative tests, database receipt reconciliation, approvals, and exceptions.

**Limitation:** Never extrapolate claim C1 globally or across all disaster scenarios without measuring those exact conditions.

## 30. Test suite for verifying availability requirements

Test IDs below are internal examples. Execution requires **authorization, scope, test data, and rollback plans**; never launch DDoS/fault injection outside authorized environments.

| Test ID | Scenario | Acceptance criteria/evidence |
| --- | --- | --- |
| **TC-AV-01** | Send valid requests under normal load. | Durable receipts created; accurate E2E SLI numerator/denominator. |
| **TC-AV-02** | Send unauthorized/malformed requests, then valid requests. | Errors classified accurately; never pad metrics by dropping server failures. |
| **TC-AV-03** | Kill an API pod under live load. | Traffic shifts to healthy instances; duplicates/losses stay within contract. |
| **TC-AV-04** | Drain nodes/rolling update at hypothetical peak load. | Graceful shutdown and readiness preserve SLO/RTO profiles. |
| **TC-AV-05** | Lose one AZ while traffic spikes in surviving AZs. | Failover and capacity measured; security invariants preserved. |
| **TC-AV-06** | Fail primary DB during concurrent submissions. | RPO/transaction consistency, receipts reconciled; failover duration measured. |
| **TC-AV-07** | Network partition between app and DB. | No split-brain, no SUCCESS unless data is durable. |
| **TC-AV-08** | Object storage accepts upload yet DB commit fails. | Pending/cleanup/reconciliation policy active; no false receipts. |
| **TC-AV-09** | Server commits submission yet client times out and retries. | Same idempotency key/payload returns same receipt without duplicates. |
| **TC-AV-10** | Retry same idempotency key with different content. | Conflict/denial per contract with safe auditing. |
| **TC-AV-11** | Stress/load ramp up to approved thresholds. | SLIs/latency/queues/pools measured; no uncontrolled OOMs. |
| **TC-AV-12** | Mix legitimate traffic with simulated bots. | WAF/rate policies block abuse without excessively blocking valid cohorts. |
| **TC-AV-13** | Recommendation dependency latency/timeouts. | Safe fallback, core functions continue, circuit breaker trips. |
| **TC-AV-14** | IdP down while service holds valid sessions. | Login/authz obeys policy; no unauthorized permissions opened. |
| **TC-AV-15** | Authorization PDP unavailable. | Protected operations do not fail open; degraded behavior recorded. |
| **TC-AV-16** | KMS down or invalid/corrupted encrypted data. | No plaintext fallback, proper error/telemetry handling, no key leaks. |
| **TC-AV-17** | Deploy broken release then roll back. | Canaries/rollbacks meet criteria; no schema/transaction corruption. |
| **TC-AV-18** | Restore database + object store to recovery point. | Measurable RPO/RTO; receipts, objects, and permissions align. |
| **TC-AV-19** | Attempt backup deletion using restricted production rights. | Policy-compliant isolation/immutability; audited. |
| **TC-AV-20** | Queue worker crashes mid-processing. | Idempotent retries, DLQ/backlog, processing deadlines met. |
| **TC-AV-21** | Botched TLS cert/key rotation or expired test cert. | Alerts, safe failure behavior, recovery paths meet targets. |
| **TC-AV-22** | Shut down a collector and synthetic probe in lab. | Dashboard displays missing data/unknown; coverage-loss alerts fire. |
| **TC-AV-23** | One tenant/region fails while others stay healthy. | Slice reports by tenant/region rather than masking outages behind global SLIs. |
| **TC-AV-24** | Mobile/web clients suffer high network latency. | User-journey metrics capture timeouts and retries. |
| **TC-AV-25** | DR region failover with primary unreachable. | End-to-end recovery, DNS/cert/IdP/KMS/DB readiness measured. |
| **TC-AV-26** | Cloud control plane unavailable during scale/failover. | Runbooks/automation state clear limits without impossible promises. |
| **TC-AV-27** | Backup restores yet decryption key is lost. | Drill uncovers recovery dependency and opens finding. |
| **TC-AV-28** | Peak-hour submissions with one ultra-hot course/assignment. | Verify fairness, hot partitions, queue/DB saturation, and p99. |
| **TC-AV-29** | Client gets HTTP 200 before DB/object commit. | Test catches false-positive success and fixes receipt semantics. |
| **TC-AV-30** | Stale sessions/caches after failover or auth outage. | No cross-tenant reads, no resurrected revoked permissions. |
| **TC-AV-31** | Incident report claims fast recovery yet slow detection. | Incidents log actual start/detect/declare/mitigate/restore without hiding delays. |
| **TC-AV-32** | Evidence omits release, traffic profile, or test scope. | Evaluate NOT VERIFIED for claims exceeding evidence. |

### What should each test case record?

- **ID and requirement link**, test environment, fault type, date/time, and executor.
- **Traffic envelope** (users, rate, payload size, duration, data shape, regions).
- **Pre-test baseline state**: versions, topology, configs, datasets, backup points.
- **Injection/trigger** and safety guards preventing out-of-scope impact.
- **Expected outcome**: SLIs/latency/RTO/RPO, security invariants, data integrity.
- **Observed outcome**: timeline, logs, metrics, traces, receipt reconciliation, exceptions.
- **Cleanup/recovery**, re-run results, and limitations.

Passing a single pod kill **does not** prove regional-outage RTO. Conversely, a failover meeting RTO while dropping submissions past RPO **fails full recovery assurance**.

## 31. Load, stress, spike, soak, and chaos: distinct testing methods

| Method | Objective | Key measurements |
| --- | --- | --- |
| **Load test** | Verify app at expected/baseline load. | Throughput, successful business outcomes, p95/p99, pools/DB/queues. |
| **Stress test** | Identify limits and failure behavior past normal load. | Saturation, controlled rejection, post-stress recovery. |
| **Spike test** | Evaluate sudden surges/drops in load. | Autoscale lag, request bursts, admission, and queue backlogs. |
| **Soak/endurance** | Catch leaks/creeping exhaustion over time. | Memory, threads, connections, queue lag, error trends. |
| **Failover test** | Verify switchover when one failure domain drops. | Business SLIs, downtime, data consistency, capacity after failure. |
| **Chaos experiment** | Test resilience hypotheses via controlled fault injection. | Steady-state hypotheses, blast radius, guardrails, outcomes. |
| **Restore/DR drill** | Measure data/service recoverability. | Actual RTO/RPO, data integrity, security posture. |
| **Abuse-resistant test** | Observe valid vs. malicious traffic competition. | False blocking, legitimate SLIs, rate-limit impact. |

### A good chaos hypothesis

> "When one `submission-api` pod terminates under a simulated load of 500 concurrent users, traffic reroutes to healthy replicas within approved bounds, ≥99.95% of eligible submissions record accurately within the test window, and no duplicate committed records or authorization bypasses occur."

Tests require **stop conditions**, execution authorization, tracking both user impact and security, and rollback/fault cleanup. Never run fault injection/DDoS against production or third-party infrastructure without approval.

### Load tests do not prove absolute DDoS mitigation

Passing 10,000 requests/second in a lab does not prove survival against arbitrary volumetric DDoS: network ingress, upstream ISPs, adversary distribution, bot patterns, and DDoS scrubbing services differ. State **traffic type, attack model, network vantage, rates, and claim limits**.

## 32. Specifying SLIs with metrics and data contracts

A good SLI traces back to **semantic business events** rather than generic HTTP response counts.

### Example metrics

```text
submission_attempts_total{
  environment="prod", region="r1",
  eligibility="eligible", outcome="committed"
}

submission_attempts_total{
  environment="prod", region="r1",
  eligibility="eligible", outcome="server_failed"
}

submission_attempts_total{
  environment="prod", region="r1",
  eligibility="eligible", outcome="timeout"
}
```

Assume the application exports counters with bounded cardinality. Never put arbitrary `studentId`, email, `assignmentId`, or tokens into metric labels due to **PII leaks/cardinality explosions**.

### Illustrative PromQL formula

```promql
# Illustration only: labels and instrumentation need validation.
sum(increase(submission_attempts_total{
  environment="prod", eligibility="eligible",
  outcome="committed"
}[30d]))
/
sum(increase(submission_attempts_total{
  environment="prod", eligibility="eligible"
}[30d]))
```

**Caution:** PromQL does not accept `#` comments in all dashboard expression contexts; comment lines are purely for reader comprehension. On Prometheus, long-range `increase` has limits from retention, counter resets, sampling, and partial data. Ensure sufficiently long recording rules/observability storage, aligned time windows, known measurement sources, and missing-data checks. Ratios are meaningful only when every eligible intent counts consistently; if each retry increments a new attempt, this SLI is **attempt-based**, not a user-journey SLI.

### Distinguishing error rates from latency

A timed-out request must be marked a bad event even if background work finishes later, if the SLA/journey demands timely responses. Conversely, if contracts specify "accepted asynchronously" with durable receipt guarantees, also define **time to final processing** so HTTP 202 does not hide massive backlogs.

## 33. Acceptance evidence: more than just "tests ran"

| Evidence artifact | What it can prove | Limitation |
| --- | --- | --- |
| **Approved BIA / business tier** | Criticality levels, impacts, and recovery priorities. | Does not prove implementation. |
| **Requirement/SLI contract** | Scope, targets, measurement rules, permissions, and ownership. | Requirements may still be unmet. |
| **Architecture and dependency graph** | Failure domains, control/dependency design. | May diverge from runtime topology. |
| **Traffic/capacity model** | Assumptions on concurrent users, throughput, hot spots. | May become stale relative to enrollment/peaks. |
| **Load/stress/chaos tests** | Behavior under specific faults/traffic. | Labs do not match all real incidents. |
| **Production SLI data** | Outcomes within measured windows. | Telemetry/regions/cohorts may be missing; queries can change. |
| **Backup and DR drills** | Restorability and actual RTO/RPO in fault model. | One drill does not cover every disaster path. |
| **Data reconciliation** | Receipts match submissions/objects post-failover. | Sampling scopes and point-in-time limits. |
| **Change/rollback evidence** | Release gates and reaction to bad builds. | Does not address vendor/region failures. |
| **Security negative tests** | No identity, policy, or data-access bypasses when degraded. | Covers tested paths, not every possible bypass. |
| **Third-party reports** | Provider controls within their period/scope. | Does not prove end-to-end app/tenant SLOs. |
| **Incident/postmortem records** | Timelines, remediation, and retests. | Closed tickets do not equal operating effectiveness. |

### Evidence quality and reasoning chains

Assessors must verify **who generated evidence, on which system, when, linked to which requirement and build, whether reproducible, whether sensitive data was masked, and what remains untested**.

For instance, a dashboard screenshot showing "99.98% availability" is insufficient without **SLI queries, time windows, eligible events, data completeness, monitoring health, deployment/region coverage, and exclusion logs**.

A backup console reporting "success" does not prove **restores** complete accurately, preserve access controls, and satisfy RTO/RPO.

## 34. Design vs. implementation vs. operating effectiveness

| Assessment layer | Question | Evidence |
| --- | --- | --- |
| **Design adequacy** | Are architecture and requirements capable of addressing the threat model? | Architecture reviews, BIA, SLO/RTO/RPO design, runbooks. |
| **Implementation correctness** | Do code/configs enforce controls cleanly without bypasses? | Tests, config reviews, pipelines, negative authz, failure simulations. |
| **Operating effectiveness** | Over the measurement period, did controls run consistently and handle drift/failures? | Production SLIs, incidents, DR exercises, alerts, access reviews. |

**These three layers do not replace one another.** Passing an architecture review does not prove failover works. Passing a failover test does not prove a 30-day SLO. A "green" dashboard does not prove security invariants hold during IdP/KMS outages.

## 35. Assessment conclusions, findings, and unverified states

| Status | Interpretation | Example |
| --- | --- | --- |
| **PASS** | Evidence proves requirement met within approved scope, timeframe, fault model, and measurement definition. | Single-AZ failover hits threshold, receipts reconcile, no authz bypass. |
| **FAIL** | Test/operating evidence shows requirement is unmet. | Restore takes 90 minutes against an approved 30-minute RTO. |
| **NOT VERIFIED** | Lacking evidence, insufficient data, differing scope, unrun tests, or uncertain outcomes. | Only "backup success" screenshot exists; restore never run. |
| **N/A** | Requirement inapplicable per approved scope/design, with rationale and reviewer. | DR for a retired feature removed from inventory. |
| **EXCEPTION / ACCEPTED GAP** | Applicable requirement unmet yet governed/accepted within authority if allowed. | Legacy dependency lacks cross-region support; bounded with compensating controls and deadline. |

### Never turn FAIL into PASS via risk acceptance

Suppose a DR test yields an actual RPO of 12 minutes against ≤5 minutes required. Even if the business risk owner temporarily accepts the risk, **the technical criterion remains unmet**; records must keep FAIL/exception and track remediation/retests.

### Illustrative finding record

| Field | Example value |
| --- | --- |
| Finding ID | `FIND-AV-07` |
| Requirement | `AV-REQ-06` – Submission RPO. |
| Expected | Recover confirmed data within RPO ≤5 minutes under regional outage fault model. |
| Actual | Failover test recovered to 12 minutes pre-outage; some receipts lacked objects. |
| Evidence | Backup/replication timelines, synthetic submissions, reconciliation scripts/reports, release/config IDs. |
| Risk/impact | Loss of confirmed submissions; severe impact during exams. |
| Owner | Database/storage recovery owner with submission service owner. |
| Immediate treatment | Restrict operations/adjust exam procedures under proper authority if needed. |
| Remediation | Redesign replication/PITR consistency, receipt semantics, and DR runbooks. |
| Closure criteria | Retests pass for RPO, receipt integrity, load/fault conditions, and independent review. |
| Residual risk decision | Business/risk owners, plus security/privacy/legal where obligations apply. |

Do not claim real submissions were lost solely from a simulated test; nevertheless, failing tests are **findings against requirement conformance** that may block production releases pending remediation.

## 36. Exceptions, changes, and residual risk controls

An exception must never just say "accept downtime". It requires:

1. **Requirement ID**, version, failure mode, service/tenant/region/time scope.
2. **Business impact** and why unmet; affected data or operations.
3. **Actual vs. target**: evidenced SLO, RTO, RPO, load/fault bounds.
4. **Tested compensating controls** (e.g., queue admission, manual exam deadline extensions, extra backups, support channels).
5. **Owner and approver** with proper authority; risks fully disclosed.
6. **Expiration and milestones** with remediation plans and retest deadlines.
7. **Monitoring/triggers** when metrics worsen or dependencies change.
8. **Communication** to affected users/units per policies and obligations.

If a control falls under non-waivable legal/contractual obligations, **a risk-acceptance signature cannot substitute**. Address per real obligations and competent authorities.

### Change management and freeze windows

Deployments may be restricted during peak exam hours, yet **freezes do not replace testing/rollbacks**. Urgent security patches may require immediate deployment; weigh **exploitation risk against disruption risk**, with approvals, suitable canaries/rollbacks, and post-change evidence.

## 37. Ownership, RACI, and shared responsibility

Availability requires collaboration across business owners, product, SRE, platform, security, data, and vendors—never just one on-call engineer.

| Role | Responsibilities |
| --- | --- |
| **Business capability owner** | BIA, deadlines, acceptable downtime/data loss, recovery priorities, business approvals. |
| **Service/application owner** | Requirement implementation, idempotency, graceful degradation, testing, remediation. |
| **SRE/operations owner** | SLI/SLO definitions, observability, incidents/on-call, error budgets, capacity, DR exercises. |
| **Platform/Kubernetes/cloud owner** | Fault domains, load balancing, autoscaling, ingress, networking, IaC, resilience. |
| **Database/storage owner** | Transaction durability, replication, backups, recovery points, reconciliation. |
| **IAM/security owner** | IdP/PDP/KMS dependencies, security invariants, rate limits, DDoS posture. |
| **Third-party/vendor owner** | Contracts, service commitments, escalations, recovery/reporting, shared controls. |
| **Security assurance assessor** | Reviewing requirements, risk-to-test mappings, evidence, scope, findings, retests. |
| **Risk owner** | Selecting treatments, deciding residual risks/exceptions within authority. |
| **Incident response/communications** | Coordinating containment, stakeholder updates, incident timelines, postmortems. |

### Illustrative RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed. Tailor to organizational structure and decision authority.

| Activity | Business owner | App/SRE | Platform/Data | Assessor | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Select business criticality, SLO/RTO/RPO | **A** | **R** | C | C | C |
| Write and apply requirements/baselines | C | **A/R** | R | C | I |
| HA/DR architecture, backups, capacity | C | **A** | **R** | C | I |
| SLI instrumentation and monitoring | I | **A/R** | R | C | I |
| Load/failover/restore tests | C | **A/R** | **R** | C | I |
| Independent assessment of evidence/controls | C | C | C | **A/R** | I |
| Remediate findings | I | **A/R** | **R** | C | C |
| Accept residual risk within authority | C | C | C | C | **A/R** |
| Incident reviews and reassessment | C | **A/R** | R | C | I |

### Shared responsibility with cloud/vendors

Cloud providers commit to baseline service availability within their SLAs, yet **applications must design multi-AZ, failover, retries, backups, keys/IAM, data integrity, and monitoring**. Never cite a 99.99% vendor SLA as proof of end-to-end submission journey availability.

When third-party outages make the app unusable, user-facing reporting must reflect **actual impact**, while contracts/escalations/risk treatments clarify inter-party responsibility.

## 38. Case study: peak-hour submissions and retry cascades

### Context

An online exam sees 12,000 learners submitting almost simultaneously in the final 10 minutes. Three `submission-api` replicas run with liveness/readiness all reporting UP. One database zone suffers intermittent connectivity drops. API calls time out, clients auto-retry four times, and backends retry storage/DB repeatedly. Connection pools saturate, queues back up, and some requests receive HTTP 200 before objects actually commit. Receipts lack traceability to persisted data.

Dashboards report "99.99% API uptime" because health probes stayed UP. Yet users complain they cannot submit or saw "success" while their work is missing from the DB.

### Availability assurance analysis

| Layer | Observation | Conclusion |
| --- | --- | --- |
| **Uptime measurement** | Liveness/readiness UP. | Fails to reflect business outcomes; wrong/incomplete SLI. |
| **Capacity** | Peak traffic + retries exhaust DB connection pools. | Lacks overload envelopes/backpressure/retry budgets. |
| **Durability** | API returns SUCCESS before durable commit/receipt. | Fails data integrity/receipt requirements. |
| **Fault tolerance** | Partial DB outage cascades globally. | Insufficient circuit breakers/bulkheads/DB failover. |
| **Idempotency** | Retries create duplicate/inconsistent pending records. | Lacks constraints/transactions/reconciliation. |
| **Monitoring** | Does not measure eligible submission success and storage commits. | Uptime evidence cannot support availability claims. |
| **Security** | Dropping authz during dependency faults risks grade/submission leaks. | Never use fail-open to boost uptime. |

### Illustrative remediation plan

1. **Containment:** shed campaign/analytics load, cap retries, apply fairness-based admission controls, and adjust exam workflows under business authority.
2. **Incident timeline:** establish start of user-visible failures, peak rates, timeouts, retry amplification, and receipt/data mismatches.
3. **Data reconciliation:** use idempotency keys/receipts and object metadata to find confirmed submissions missing data; assess real scope.
4. **Fix transaction semantics:** return `COMMITTED` only when durable contracts succeed; clarify async pending states.
5. **Retry discipline:** client/server retry budgets, backoff+jitter, timeouts, per-dependency circuit breakers, bulkheads.
6. **Capacity/HA:** DB pool caps, multi-AZ failover, hot-partition mitigation, zone-independent replicas, peak load tests.
7. **Monitoring:** business SLIs, p95/p99, receipt mismatches, queue age, DB saturation, and telemetry health.
8. **Security regression:** IdP/PDP/KMS outages do not fail open or bypass tenant/object authorization.
9. **Retest:** `TC-AV-06/08/09/11/12/17/28/29` under approved environments/loads, recording expected/actual and reviewers.
10. **Reassess:** align SLO/DR targets with BIA, update runbooks, incident/exception records, and release gates.

### Bounded conclusion

Post-remediation, assessors can state: **"Under the defined peak load tests and fault models, eligible submissions met success thresholds with zero bogus receipts or duplicates in the tested dataset."** Never declare "the platform cannot go down" or "all outages have been eliminated."

## 39. Continuous assurance, common mistakes, and exercises

### 39.1. Continuous assurance cycle

| Phase | Activities | Evidence |
| --- | --- | --- |
| **Design** | BIA, criticality, threat modeling, SLO/RTO/RPO/SLI selection, exception policies. | Approved requirements, dependency graphs, risk decisions. |
| **Implementation** | HA, backups, resilience, security failure policies, instrumentation. | Code/config reviews, IaC, tests, architecture decisions. |
| **Release** | Canary/load/negative tests and rollback readiness. | Test results, build IDs, deployment approvals. |
| **Production** | Monitor business SLIs, error budgets, saturation, incidents, capacity. | Versioned dashboards, SLI queries, alerts, on-call logs. |
| **Periodic** | Failover/restore drills, third-party reviews, backup integrity, exception aging. | Drill reports, evidence completeness, findings. |
| **After change/incident** | Impact assessments, remediation, regressions, operating retests. | Postmortems, change records, updated control/evidence maps. |

### KPIs/KRIs to watch together

- **Journey SLO attainment:** pass rates by user journey, cohort, tenant, region, and peak.
- **Error-budget burn:** consumption across short/long windows and business impact.
- **Actual RTO/RPO:** measured recovery duration and data loss in drills/incidents.
- **Backup restore success:** ability to recover intact data, not just backup job success.
- **Dependency/telemetry health:** IdP/KMS/DB/DNS/vendor/monitor availability and data completeness.
- **Saturation and retry amplification:** queue age, thread/connection pools, retries per user intent.
- **Change-failure indicators:** canary rollbacks, failed deployments, time to roll back, and incidents.
- **Security invariant failures:** unauthorized fallbacks, token/key leaks, data integrity mismatches.
- **Finding/exception age:** remaining gaps, deadlines, retests, and owners.

### Reassessment triggers

1. Enrollment/capacity growth, new exam terms, or changed business deadlines.
2. Changes to regional/AZ topology, Kubernetes scheduling, load balancers, DNS/CDN.
3. Changes to DB/storage replication, queues, keys/certs/IdP/KMS, or retry policies.
4. Changes to submission receipt semantics, schema migrations, or data retention.
5. Adding vendors/regions/tenants, mobile clients, or external dependencies.
6. Changes to SLI definitions, metrics collectors, telemetry retention, or monitoring coverage.
7. DDoS attacks, ransomware, security incidents, prolonged outages, or FAILED DR tests.
8. Updates to SLAs/contracts, BIAs, risk appetite, or expiring exceptions.

### 39.2. Mistakes to avoid

| Misconception | Why wrong? | How to fix |
| --- | --- | --- |
| "3 replicas make the system HA." | Replicas may share nodes/AZs or a single DB. | Fault-domain reviews and kill/zone tests. |
| "Health 200 means users can submit." | Health checks ignore business commits. | User-journey SLIs and synthetic transactions. |
| "Vendor 99.99% SLA equals app availability." | End-to-end journeys span many dependencies. | Measure app/user outcomes, inventory shared responsibility. |
| "RPO 0 because we have a replica." | Async lag/corruption/split-brain can lose writes. | Replication models + receipt/restore tests. |
| "Backups exist, so DR passes." | Backups may lack keys/rights or fail restores. | Timed restores/drills, data reconciliation. |
| "Auto-restart recovers from all faults." | Does not fix common-mode/region/data corruption faults. | Resilience + recovery architecture. |
| "Infinite retries help availability." | Retry storms trigger cascades and duplicates. | Retry budgets, idempotency, backpressure. |
| "Skipping auth when IdP fails prioritizes availability." | Unauthorized access causes security failures. | Safe degraded modes, never fail-open. |
| "Measuring monthly averages is enough." | Exam hours/tenants/regions can suffer isolated outages. | Cohort/time/region slices, deadline windows. |
| "Missing metrics mean 100% uptime." | Evidence/telemetry is missing. | Mark Unknown/NOT VERIFIED; add synthetic monitoring. |
| "Passing load tests means surviving any DDoS." | Attack models and upstream networks differ from tests. | Scope/rate-bounded assurance claims. |
| "Signed exception means requirement passes." | Risk acceptance does not alter technical outcome. | Keep FAIL/exceptions separate; retest. |

### 39.3. Exercises with suggested answers

**A. Cloud SLA 99.9%, LMS needs 99.95%.** A cloud dependency advertises 99.9%, while business demands a 99.95% submission SLO. **Question:** Is there a conflict? **Hint:** One dependency SLA is not the whole-system SLO formula; consider redundancy/failover architectures, correlated outages, traffic/user SLIs, capacity, and measurable claims. Contracts alone prove nothing.

**B. Nightly backups, 5-minute RPO.** **Question:** What must change? **Hint:** Transaction logging/replication/PITR, backup consistency, restore drills; nightly backups alone cannot achieve a 5-minute RPO.

**C. IdP down, API lets all users enter temporarily.** **Question:** Does availability pass? **Hint:** No, because security invariants broke; define policies for already-verified sessions, public features, and fail-closed protected operations.

**D. Learner clicks submit three times due to timeouts, creating three records.** **Question:** Which requirement and tests? **Hint:** `AV-REQ-09` covering idempotency/duplicate constraints, matching vs. differing payloads; inspect DB and receipt semantics.

**E. Health endpoint green yet queue lags two hours.** **Question:** Is there an availability issue? **Hint:** Possibly, if journey contracts demand processing within deadlines; measure queue age, completion SLIs, pending/failed semantics, and telemetry health.

**F. One AZ fails, surviving AZ lacks capacity.** **Question:** What gap surfaced? **Hint:** Multi-AZ design failed to guarantee peak capacity after failover; verify capacity headroom, HPA, DB pools, and load tests in fault mode.

**G. DR report meets 20-minute RTO yet restores with missing submissions.** **Question:** Does it PASS? **Hint:** Cannot PASS overall; RPO/durability and reconciliation failed, requiring a separate finding despite meeting RTO.

**H. SLO dashboard shows 100% after metrics collector died for 8 hours.** **Question:** Assessment status? **Hint:** NOT VERIFIED for the evidence-gap window; monitor telemetry health, add independent synthetic checks, and fix data quality reporting.

## 40. Final checklist and references

Before marking an **availability requirement** verified, check:

1. **Business objective:** are BIA, critical user journeys, impacts, and deadlines clear?
2. **Scope:** are service endpoints, users, tenants, regions, dependencies, operating conditions, and exclusions clear?
3. **Risk/threat model:** DDoS, misuse, resource exhaustion, deploys, provider outages, corruption, ransomware, insiders?
4. **SLI:** are good/eligible events, observation points, numerators/denominators, and data quality defined?
5. **SLO/SLA:** are thresholds, windows, alerts/error budgets, and contractual distinctions clear?
6. **Latency/capacity:** are p95/p99, peak loads, payloads, concurrency, and fairness conditions specified?
7. **Recovery:** from which anchor are RTO/RPO measured, and what defines data consistency and user-visible recovery?
8. **Architecture:** failure domains, common-mode dependencies, redundancy, and post-failover capacity?
9. **Security:** fail-closed authorization, secret/key safety, no unauthorized degraded paths?
10. **Rate/overload:** DDoS/WAF/quotas, retry budgets, circuit breakers, bulkheads, backpressure?
11. **Stateful data:** receipts, idempotency, DB commits, object/queue consistency, duplicate protection?
12. **Backup/DR:** isolated copies, KMS/identity dependencies, restore drills, and reconciliation?
13. **Operations:** incident on-call, runbooks, escalation, communications, and rollbacks?
14. **Testing:** positive/negative/failure, load/stress/soak/failover/restore within approved scope?
15. **Runtime evidence:** SLI queries/versions, builds, environments, fault models, results, security/data checks?
16. **Provider responsibilities:** shared-control coverage, contracts, reporting, and risk dependencies?
17. **Evaluation state:** are PASS/FAIL/NOT VERIFIED/N/A/EXCEPTION separated?
18. **Remediation:** do findings have owners, root causes, impacts, deadlines, retests, and risk decisions?
19. **Measurement integrity:** when collectors/probes fail, does status turn unknown instead of auto-passing?
20. **Continuous assurance:** triggers for changes/incidents/peak traffic/provider reviews and evidence freshness?

**Remember:** Availability is not one process's uptime. It is the **ability to execute authorized behaviors at required quality and integrity under defined conditions**. A requirement holds assurance value only when it is **measurable, testable, owned, linked to risks/controls/evidence, and reassessed when systems or risks change**.

### Reference guidance

- **ISO/IEC 27001 and ISO/IEC 27002:** information security management systems, business continuity, information security, redundancy, and supplier scopes.
- **ISO 22301:** business continuity management; guidance on BIA and recovery objectives.
- **NIST SP 800-34:** Contingency Planning Guide for Federal Information Systems; contingency/DR/backup and testing methodology.
- **NIST SP 800-53, SP 800-53A:** controls and assessment methods (examine/interview/test), e.g., contingency planning, availability, system monitoring.
- **NIST SP 800-61:** incident response guidance; verify active version before citing specific obligations.
- **NIST Cybersecurity Framework:** Detect, Respond, Recover, and governance/risk alignment.
- **Google SRE Workbook / SRE Book:** SLIs, SLOs, error budgets, monitoring, incident response, and reliability engineering.
- **OWASP Denial of Service Cheat Sheet, API Security Top 10, and Authentication Cheat Sheet:** mitigating resource abuse, rate limits, and service protection.
- **Kubernetes Documentation:** readiness/liveness/startup probes, HPA, PodDisruptionBudget, and workload topology; check exact versions.
- **Spring Boot Actuator / Micrometer / Resilience4j Documentation:** health, metrics, resilience primitives; verify APIs/properties against actual versions.
- **Cloud provider documentation:** multi-AZ/region, backups, DR, KMS, SLAs, and shared responsibility per selected services/profiles.

All requirement IDs, example SLOs/RTOs/RPOs, YAML/Java/PromQL snippets, diagrams, thresholds, and test cases in this document are **educational templates**. They do not certify any production system meets an SLA or standard. In real deployments, verify **business risk, versions, measurement data, fault models, environments, testing authorization, and operating effectiveness evidence**.
