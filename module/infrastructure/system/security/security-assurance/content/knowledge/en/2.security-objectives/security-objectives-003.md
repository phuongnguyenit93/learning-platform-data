# Availability in Security Assurance

## 1. What Is Availability and Why Is It a Security Objective?

**Availability** is the ability of **authorized** users, systems, or processes to use the right data, functions, and services **when needed**, under acceptable quality and response-time conditions. Within the **CIA** (*Confidentiality – Integrity – Availability*) security triad, availability complements:

- **Confidentiality:** information is not disclosed to unauthorized principals.
- **Integrity:** information and processing are not improperly altered without authorization or detection.
- **Availability:** essential functions and information remain usable by authorized principals.

An API with strong authentication, encrypted data, and no unauthorized modifications still **fails its security objective** if legitimate customers cannot access the service when they need to transact. This is especially critical for payment systems, hospitals, ticketing, identity providers, incident response, or any business workflow with severe consequences upon disruption.

In the **SECURITY_SECURITY_ASSURANCE** module, availability is treated as **an objective that must be proven with evidence**, not merely a slogan like "the system runs 24/7." To evaluate it rigorously, connect risk analysis, measurable requirements, *security controls*, testing, monitoring, audits, finding remediation, and reassessment throughout development and operations.

### "Service Is Up" Does Not Mean "Service Is Available"

All of the following situations can represent **loss or degradation of availability** even while application processes remain running:

| Situation | Why Does It Impact Availability? |
| --- | --- |
| Health check page returns HTTP 200, yet the order API always times out. | The component is running, but the user-facing function is unusable. |
| API responds after 45 seconds when customers must finish within 3 seconds. | Service quality fails latency requirements. |
| One geographic region is unreachable while other regions work normally. | Availability is degraded for a specific user group. |
| The application opens, but the database is locked or unreadable. | A critical dependency fails, preventing business completion. |
| A queue accepts messages, but orders are not processed within the committed timeframe. | Request intake works, yet end-to-end service fails expectations. |
| Backup systems spin up, but required data cannot be restored. | Restoring compute capacity without restoring business state still fails requirements. |

Availability must therefore be defined by **business workflows, target audiences, observation windows, and success conditions**; never equate it with server uptime or a simple ping check.

## 2. Defining Precisely "What Must Be Available"

Before buying redundancy or targeting "four nines," understand the business operations and critical components.

### 2.1. Business Impact Analysis (BIA)

For each critical service or workflow, clarify:

1. **Who needs to use it?** Customers, operators, internal services, partners, or automated jobs.
2. **Which functions do they use?** Login, browsing, creating transactions, receiving alerts, retrieving records, or restoring data.
3. **When is it needed?** Always, trading hours, peak seasons, during incidents, or scheduled processing windows.
4. **What are the consequences of disruption?** Revenue loss, delayed support, compliance breaches, loss of trust, safety impacts, or cascading effects.
5. **How long is a disruption unacceptable?** Tolerance thresholds must reflect actual impact and recovery capability.
6. **What does it depend on?** DNS, identity, network, databases, caches, queues, service providers, infrastructure, and people.

For example, viewing analytics reports may tolerate minutes of delay, whereas payment confirmation must respond much faster. Two functions within the same system do not necessarily share **the same** availability target.

### 2.2. Distinguishing Service Status from Task Completion

Availability can be evaluated across layers:

~~~mermaid
flowchart LR
    U["Authorized User"] --> N["DNS / Network / Edge"]
    N --> A["Application / API"]
    A --> D["Data / Queues"]
    D --> P["Dependent Services"]
    P --> B["Business Outcome"]
~~~

- **Infrastructure availability:** are servers, networks, and platforms operational?
- **Service availability:** do endpoints and core components accept and process valid requests?
- **Business transaction availability:** can users actually complete the committed operation?

Lower-layer metrics may look healthy while upper layers fail. For security assurance, claims about user-facing availability must carry **evidence at the business layer**, alongside infrastructure evidence.

## 3. Turning Availability into Measurable Requirements

"The service must always be available" is too vague to design or verify. Start by defining **SLI, SLO, and SLA**:

| Term | Meaning | Example |
| --- | --- | --- |
| **SLI – Service Level Indicator** | Actual measurement of service quality. | Ratio of valid order requests completed successfully within 2 seconds. |
| **SLO – Service Level Objective** | Internal target set on an SLI over a defined window. | That SLI reaches at least 99.9% in every 30-day window. |
| **SLA – Service Level Agreement** | External commitment, potentially with terms and consequences on breach. | Service terms specifying thresholds, measurement methods, exclusions, and liabilities. |

SLOs and SLAs can differ. A system can also define **multiple SLIs/SLOs**: success rate, latency, timely data processing, or availability per region or user segment.

### 3.1. Writing a Well-Scoped Requirement

Example for an ordering service:

> "Within every 30-day window, at least **99.9% of valid order-creation requests** from authorized users in published deployment regions must receive durable acknowledgment within **at most 2 seconds**. System errors, overload, and timeouts count in the denominator; rules for excluding invalid requests must be defined and auditable."

To make this requirement actionable, the team must also agree on:

- What counts as a **valid request** and **completion**; do not assume HTTP 200 equals business success.
- Whether the SLI is **request-based** or **time-based**; the two carry different meanings.
- Fixed vs. rolling windows, time zones, user scopes, tenants, geographic regions, and peak periods.
- How user cancellations, validation errors, auth failures, timeouts, retries, rate-limited requests, and third-party outages are accounted for.
- Approved maintenance windows, if any. Never silently exclude outage intervals from the denominator to inflate metrics.

**A request-based Availability SLI formula:**

\[
\text{Availability SLI} = \frac{\text{Valid requests meeting success criteria}}{\text{Total in-scope valid requests}} \times 100\%
\]

Suppose a measurement window has **1,000,000 valid requests**, of which **998,800** meet the success definition. The availability SLI is **99.88%**, below the **99.9%** SLO. At a 99.9% SLO, the *error budget* is 0.1% of valid requests, or **1,000** failed requests in this example. With **1,200** failures, the error budget is exceeded by **200** requests.

Note: 99.9% by **requests** is not strictly identical to "at most 43.2 minutes of downtime per 30 days." 43.2 minutes equals 0.1% of 30 days **when using time-based availability**. When traffic fluctuates, the two measurements can diverge significantly.

### 3.2. Detection and Recovery Metrics

| Metric / Concept | Question Answered | Key Distinction to Remember |
| --- | --- | --- |
| **MTTD – Mean Time To Detect** | On average, how long does it take to detect an incident? | Fast detection does not mean recovery has occurred. |
| **MTTR – Mean Time To Restore/Recover** | On average, how long does it take to restore service as defined by the team? | Calculation, start/end timestamps, and incident types must be defined; MTTR is an observed average, not a maximum guarantee. |
| **RTO – Recovery Time Objective** | Maximum target time to restore a process after disruption in a defined scenario? | A response/recovery design target; cannot simply be inferred from average MTTR. |
| **RPO – Recovery Point Objective** | Maximum acceptable data loss or time gap upon recovery? | Measures data state recovery capability; distinct from service recovery time (RTO). |
| **Error budget** | Acceptable deviation from an SLO within a measurement window? | A reliability governance mechanism, not permission to carelessly cause outages. |

For example, a BIA specifies **30-minute RTO** and **5-minute RPO** for order intake when an entire deployment region is lost. The organization must design the capability to resume service within 30 minutes and protect/recover data so the recovery point lags by no more than 5 minutes under that scenario. These figures are **illustrative**; actual targets must reflect impact and cost, then be verified via drills.

## 4. Threats and Causes of Availability Degradation

Availability belongs to security because disruptions can stem from **deliberate attacks** as well as **mistakes, failures, and disasters**. Assurance must cover both; focusing solely on DDoS attacks overlooks many real-world causes.

| Scenario | Impact to Analyze | Appropriate Control Direction |
| --- | --- | --- |
| **DDoS or API abuse** exhausting network, CPU, connections, or queues. | Legitimate users experience denials, timeouts, or severe latency. | Edge protection, identity-aware rate limiting, resource quotas, provider coordination, response drills. |
| **Ransomware / destructive malware** encrypting or wiping data and copies. | Service loses processing and recovery capability; potential data loss. | Least privilege, protected backups, verified recovery, anomaly detection, containment plans. |
| **Deployment / configuration failures** breaking an entire cluster. | Widespread outage right after release despite multiple redundant nodes. | Canary rollouts, pre-release testing, rollbacks, config control, fault-domain isolation. |
| **Internal overload** from traffic spikes or expensive queries. | Exhausted CPU, connection pools, caches, or databases; cascading failures. | Capacity planning, load testing, backpressure, quotas, bulkheads, graceful degradation. |
| **Region, network, DNS, or provider outages.** | One or more dependencies become unusable. | Dependency analysis, appropriate redundancy, rehearsed failover, shared-dependency checks. |
| **Expired certificates, secrets, quotas, or storage capacity.** | Unexpected service failures even when application code has not changed. | Certificate/secret lifecycle management, early alerts, quota and capacity checks. |
| **Human operational errors or insufficient responders.** | Slow recovery, poor decisions, or inability to react during incidents. | Runbooks, controlled emergency access, on-call rotations, drills, post-incident reviews. |

Shared dependencies can cause **common-cause failures**: two redundant servers relying on a single database, a single DNS provider, or a single admin account. Replicating one component **does not** automatically eliminate single points of failure.

## 5. Security Controls Protecting Availability

Control selection must start from concrete risks and requirements. Grouping by purpose helps avoid missing defensive layers.

### 5.1. Prevention and Blast-Radius Containment

- **Fault-domain isolation:** distribute critical components across multiple availability zones or independent infrastructure where BIA requires, alongside shared-dependency reviews.
- **Resource limits and isolation:** timeouts, rate limits, quotas, bulkheads, connection caps, and queue bounds so one workload cannot starve all capacity.
- **Load regulation:** backpressure and load shedding with policies prioritizing essential flows, protecting legitimate users during scarcity.
- **Circuit breakers and bounded retries:** stop prolonged dependency failures from cascading. Retries should use backoff, jitter, and caps; operations with side effects need proper idempotency to avoid duplicates.
- **Capacity and change management:** capacity planning, representative load testing, staged rollouts, rollback readiness, and configuration validation.
- **Attack surface reduction:** patch vulnerabilities, lock down admin access, protect resource management APIs, and mitigate abuse per the threat model.

**Trade-offs:** rate limiting can falsely block legitimate customers; caching can serve stale data; failover can affect consistency; multi-region setups add complexity and cost. Define **trigger conditions, acceptable degradation behavior, and test evidence** for each control.

### 5.2. Degradation Detection

- Monitor both **infrastructure** and **business transactions**: success rate, latency, errors by user cohort, backlog depth, processing time, and data freshness.
- Use **synthetic transactions** or end-to-end checks with managed test accounts and data; do not rely solely on health endpoints.
- Tie alerts to SLOs, error budget burn, and leading indicators such as rising queue wait times, backlogs, or nearing capacity limits.
- Protect telemetry quality: clock synchronization, regional/tenant breakdowns, release tagging; prevent logging/monitoring from becoming a failure point or exposing sensitive data.

### 5.3. Response, Minimum Viable Operation, and Recovery

- **Incident response:** define on-call roles, authority to shift regions, throttle traffic, roll back, and communicate with stakeholders.
- **Graceful degradation:** preserve critical workflows while temporarily shedding secondary features under an approved policy. Never silently sacrifice confidentiality or integrity controls to boost uptime.
- **Business continuity:** sustain vital operations while part of the system is unavailable.
- **Disaster recovery:** backups, recovery procedures, and failover, including post-restore data verification.
- **Post-incident review:** capture root causes, impact, recovery time, monitoring blind spots, and preventive actions; track verification of fixes.

**Backup existence does not prove recovery capability.** You need evidence that restoration works in a realistic scenario, yields usable data, and finishes within RTO/RPO targets.

## 6. Turning Availability Objectives into an Assurance Argument

For security assurance, the central question is: **"Do we have sufficient grounds to trust that the service meets its defined availability objectives?"**

Arguments can follow **Claim – Argument – Evidence (CAE)**:

1. **Claim:** concrete statement about availability within a defined scope and conditions.
2. **Argument:** explanation of why architecture, controls, and operational capabilities meet the claim; explicitly state assumptions and dependencies.
3. **Evidence:** artifacts allowing others to verify the argument, including counter-evidence or unresolved limitations.

~~~mermaid
flowchart TD
    A["Disruption risks + BIA"] --> B["Claim: SLO / RTO / RPO / scope"]
    B --> C["Argument: architecture + controls + processes"]
    C --> D["Evidence: load test / failover / restore / telemetry"]
    D --> E{"Evidence sufficient and valid?"}
    E -- "Pass within scope" --> F["Scoped conclusion and decision"]
    E -- "Fail / findings" --> G["Risk handling + remediation + retest"]
    G --> D
    F --> H["Monitor changes, incidents, periodic re-verification"]
    H --> A
~~~

### Example Risk – Control – Evidence Mapping Table

| Sub-Claim | Control / Measure | Evidence to Collect | Common Limitations |
| --- | --- | --- | --- |
| Order flow meets SLO under projected load. | Performance tuning, autoscaling, backpressure, capacity management. | Load tests with representative workloads; production SLIs with adequate coverage. | Test load does not reflect real peaks; secondary endpoints omitted. |
| Loss of one instance does not halt order intake. | Multiple instances, health-aware routing, automated replacement. | Controlled instance termination test; recovery time and error rate logs. | Multiple instances share a single database. |
| On region failure, service recovers within RTO. | Failover plan, target infrastructure, runbooks. | Timed failover drill confirming real transactions succeed. | Only component drills run without end-to-end business checks. |
| Data recovery satisfies RPO. | Replication, backups, verified restoration. | Recovery point logs, post-restore data integrity, permission checks. | Backups succeed but copies are corrupt, undecryptable, or in the same fault domain. |
| DDoS does not collapse critical flows under defined conditions. | Traffic filtering and limiting, provider coordination, critical-flow priority. | Authorized traffic simulation in controlled environments; threshold and false-positive review. | Test results cannot be generalized to arbitrary attack scales or patterns. |
| Degradation is detected and responded to promptly. | Monitoring, alerting, on-call, runbooks. | Alert test results, on-call drills, actual incident timelines. | Monitoring only CPU while business transactions are failing. |

**Evidence quality** depends on provenance, version, environment, load/scenario, timestamp, repeatability, coverage, assessor independence, and artifact integrity. A "test passed" report lacking configuration, inputs, pass criteria, and detailed metrics cannot convincingly support a critical claim.

## 7. Practical Scenario: Assuring an Order Intake Service

Suppose an e-commerce platform has the flow:

~~~text
Customer -> API Gateway -> Order API -> Order Database
                                |
                                +-> Event Queue -> Fulfillment Worker
~~~

The system must receive and confirm orders even during peak hours. Threat modeling highlights risks: API abuse causing overload, instance crashes, database connection exhaustion, queue buildup, bad deployments, and region loss.

### Step 1: Define the Right Objectives

Following a BIA, the team sets illustrative targets:

- **Order intake SLO:** at least 99.9% of valid requests receive durable confirmation within at most 2 seconds, in every 30-day window.
- **Region-loss RTO:** 30 minutes for minimum order-intake capability.
- **Order data RPO:** at most 5 minutes under the corresponding recovery scenario.
- **Scope:** user order-creation API in published regions; asynchronous fulfillment has its own SLO.

Defining "durable confirmation" is critical: returning 202 before order data is reliably persisted can create false success signals. The team must choose an appropriate acknowledgment point by design and verify it under failure conditions.

### Step 2: Argue Why the Design Meets the Targets

The proposed solution uses multiple Order API instances, health-aware load balancing, connection pool management, rate limiting, queue controls, and a data recovery plan. Idempotency keys prevent retries from creating duplicate orders. Region loss relies on a failover runbook to a standby region.

However, this argument only holds after verifying its assumptions: does the database have capacity after failover, are emergency accounts accessible, does DNS fail over properly, and does the standby region share any single point of failure with the primary region?

### Step 3: Collect Scenario-Based Evidence

| Scenario to Prove | Controlled Experiment | Recorded Criteria |
| --- | --- | --- |
| High load within design capacity | Generate representative workloads covering normal and peak traffic. | Transaction success rate, latency, errors by cause, route coverage. |
| An Order API instance fails | Terminate one instance in staging or a controlled drill environment. | Transient error rate, rerouting time, order completion ability. |
| Slow database or exhausted connection pool | Inject authorized latency/faults into the dependency. | Timeouts, fault isolation, no cascading failures, retry behavior, order integrity. |
| Abnormal traffic | Authorized traffic simulation in an approved test environment. | Ability to sustain core flows, blocking thresholds, impact on legitimate customers. |
| Loss of a deployment region | Execute failover drill per runbook, timing from incident start to working order intake. | RTO, authentication readiness, ingress/egress data, dependency failure points. |
| Data recovery | Restore from protected backups; validate data samples and consistency. | Measured recovery point vs. RPO, integrity, and data usability. |
| Real outage | Reconcile metrics, logs, alerts, incident timeline, and user impact. | Observed SLI/SLO, MTTD/MTTR as defined, lessons and action items. |

Example *evidence record* for traceability (illustrative syntax, not a mandatory template):

~~~yaml
claim_id: AVAIL-ORDER-01
claim: "Order API meets 99.9% SLO within a 30-day window"
service: order-api
release: "2.8"
scope: "Valid order creation from published service regions"
sli:
  numerator: "Valid transactions durably recorded within 2 seconds"
  denominator: "Total valid order creation transactions in scope"
  window: "30 days"
  target: ">= 99.9%"
evidence:
  - id: "slo-dashboard-snapshot-2026-11"
    type: "production-metrics"
    verifies: "observed business-transaction SLI"
  - id: "load-test-order-release-2.8"
    type: "test-report"
    verifies: "behaviour under representative declared load"
  - id: "failover-drill-order-2.8"
    type: "drill-report"
    verifies: "recovery path and measured time"
limitations:
  - "DDoS scales beyond the drill scenario have not been verified"
decision: "Pending assurance review"
owner: "Order platform team"
~~~

Report names in the example are **illustrative labels**, not real evidence. In actual use, link to artifacts, measurements, executors, versions, timestamps, and exact environments.

### Step 4: Handling Findings

Suppose the drill reveals failover took **47 minutes**, exceeding the **30-minute RTO**. The accurate outcome is **RTO claim not met** in the tested scenario, even if other uptime dashboards look green.

The team must log the finding with impact, owner, and due date; identify root causes (such as manual DNS updates and missing operator permissions); update runbooks or automate safely; **repeat the drill**; and record new measurements. If remediation cannot happen immediately, an authorized owner must approve residual risk and interim mitigations. Never mark a claim as met merely because "a remediation plan exists."

## 8. Embedding Availability Assurance into Continuous Development and Operations

Availability shifts with releases, traffic, configuration, and dependencies. Assurance therefore requires a clear loop:

| Phase | Required Activities | Evidence / Outputs |
| --- | --- | --- |
| **Design** | BIA, threat modeling, define SLI/SLO, RTO/RPO, dependencies, and common failure points. | Risk register, architecture, acceptance criteria, owners. |
| **Development** | Implement timeouts, proper retries, idempotency, fault isolation; test failure paths. | Code reviews, test reports, configs, approved changes. |
| **Pre-release** | Load/soak tests, capacity checks, rollback validation, testing critical flows at risk. | Release-bound test reports, release decision. |
| **Production** | Track user-facing SLIs, error budgets, alerts, capacity, and dependencies. | Dashboards, alert history, controlled logs, operational evidence. |
| **Response / Recovery** | Failover, restore, and dependency-loss drills; handle real incidents via runbooks. | Timelines, measured RTO/RPO, restore results, risk decisions. |
| **Post-change / Incident** | Re-evaluate claims, fix findings, re-verify, and update risk records. | Retests, action tracking, updated claim/evidence versions. |

### Changes That Trigger Evidence Reassessment

Examples: adding database-heavy features, traffic growth, changing authentication mechanisms, region migration, switching DNS providers, adding resource-intensive batch jobs, updating rate-limit policies, changing backup strategies, or emerging attack patterns.

Not every change warrants a full disaster recovery drill. However, you must **assess the impact on claims**, choose appropriate verification, and know whether older evidence still represents the updated system.

### Independence and Auditability

For high-impact claims, involve reviewers who did not directly implement the controls, proportionate to risk. Audit records should preserve **target definitions, scope, measurement methods, raw results, exceptions, approvers, and reassessment dates**. Independent review increases confidence, though passing an audit does not by itself guarantee future availability under every condition.

## 9. Common Mistakes When Evaluating Availability

| Mistake | Accurate Assessment |
| --- | --- |
| "Multiple servers prevent downtime." | Check common failure points, data, network, IAM, DNS, and failover workflows. |
| "A 200 health check means customers can use the app." | Measure end-to-end transactions and latency against business requirements. |
| "A 99.99% SLO is best for every feature." | Set thresholds by BIA, risk, cost, feasibility, and real business need. |
| "Autoscaling handles any traffic level." | Check quota limits, scaling speed, database capacity, queues, and traffic spikes. |
| "Daily backups mean RTO/RPO are met." | Backups must restore cleanly; measure recovery time and recoverable data points per scenario. |
| "Overall system average SLO passes, so all customers are fine." | Break down by region, tenant, channel, and critical business flows. |
| "DDoS protection guarantees continuous access." | Assess thresholds, false-positive filtering, dependencies, and attack scenarios; no protection is absolute. |
| "Every retry improves reliability." | Unbounded retries can overload dependencies and trigger cascades; bound retries and enforce idempotency. |
| "Once an incident ends, the claim automatically passes again." | Verify recovery, review evidence, measure impact, and address root causes. |

## 10. Checklist for Building an Availability Claim

When planning assurance for a critical feature, answer in order:

1. **Which features and user cohorts** need availability, in which regions and timeframes?
2. **What are the disruption consequences**; have risk scenarios and key dependencies been documented?
3. **Are SLIs, SLOs, and success criteria** measurable without omitting errors, timeouts, or latency?
4. **Are RTO/RPO** needed per BIA and defined for specific recovery scenarios?
5. **Have preventive, detective, response, and recovery controls** been selected by risk; are there shared failure points?
6. **Do test and operational evidence** match environment, version, load, and scope, with traceable raw results?
7. **Do limitations and open findings** have owners, priorities, due dates, and risk acceptance decisions?
8. **Are re-evaluation triggers** established for changes, incidents, and periodic drills?

### Self-Check Scenarios

**Scenario A:** A system reports 99.99% time-based uptime, yet 15% of users in one region cannot complete checkout. Can checkout availability be marked as passing?

**Hint:** Server uptime alone is insufficient. Define claims and SLIs for checkout transactions scoped by region/users and measure actual errors and impact.

**Scenario B:** A drill completes failover in 20 minutes, but restored copies miss the last 40 minutes of transactions. If targets are 30-minute RTO and 5-minute RPO, how should this be assessed?

**Hint:** Recovery time may meet RTO under drill conditions, but it **fails RPO**. Do not declare the overall recovery objective satisfied.

**Scenario C:** A stress test passed six months ago, after which the team switched databases and launched a new export endpoint. Is the old evidence sufficient for today's availability claim?

**Hint:** Not sufficient. Analyze change impact, re-verify affected dependencies and flows, and cross-check current operational telemetry.

## Conclusion

Availability is the system's capability to **serve legitimate demand at the right time with committed response quality**. Substantiating this objective with evidence requires moving from **business impact and risk** to **measurable definitions**, implementing **controls**, collecting **test/operational evidence**, evaluating **limitations**, resolving **findings**, and **re-verifying across changes**. A system with many layers of redundancy yet lacking end-to-end measurement, rehearsed recovery plans, and an evidence dossier still lacks sufficient grounds to claim that availability objectives are met.
