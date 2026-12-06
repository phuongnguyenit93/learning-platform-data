# Building a Catalog of Failure Scenarios to Detect

A system may emit thousands of metrics, logs, and traces, yet that alone does not guarantee the operations team will catch important incidents. To design useful alerts, first answer the question: **what scenarios can degrade user experience or threaten the service's reliability objectives?** A failure scenario catalog turns that question into a structured inventory with owners and concrete detection methods.

In the **DEVOPS_ALERTING_STRATEGY** module, this catalog serves as input for selecting service health signals, tying them to SLIs/SLOs, setting thresholds, classifying impact severity, and designing response workflows. Each scenario should specify observable signs, the accountable team, actions upon detection, and how to test it. A strong catalog ensures user-meaningful incidents are caught while curbing alert creation for every minor infrastructure fluctuation.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a failure scenario, root cause, symptom, and alert rule.
2. Build a scenario catalog around user journeys, service boundaries, and dependencies.
3. Describe each scenario by impact, detection signals, urgency, owner, and handling guidance.
4. Assess gaps between critical scenarios and current detection coverage.
5. Prioritize, test, and maintain the catalog as architecture or service behavior evolves.

## 1. What Is a Failure Scenario?

A **failure scenario** is a plausible state or progression that prevents a service from meeting defined expectations. Scenarios are described from an operational and impact perspective—for example: users cannot complete payment, valid requests take too long, data is not processed on time, or a deployment region can no longer serve traffic.

Do not confuse the following four concepts:

- **Failure scenario:** what can happen and why it matters. Example: users cannot complete checkout.
- **Cause:** the underlying condition producing the scenario. Example: database connection pool exhaustion or payment provider timeout.
- **Symptom:** the observable manifestation. Example: checkout success rate drops, latency rises, or request timeouts increase.
- **Alert rule:** the technical condition evaluating signals and deciding whether to notify. Example: SLO burn rate exceeds an agreed threshold across consecutive time windows.

One cause can produce multiple symptoms; one symptom can stem from multiple causes. For example, slow checkout could be caused by the database, payment provider, a recent release, or worker saturation. Therefore, the scenario catalog should not merely list technical error names or rule names. It must describe what users and operations teams need to recognize.

Nor is the catalog a list of every imaginable failure. Prioritize scenarios with significant impact, realistic likelihood, a need for timely response, or potential to cause data loss, SLA/commitment breaches, and operational disruption.

## 2. Start from User Journeys and Critical Capabilities

Failure scenarios should stem from the capabilities a service delivers. Begin by outlining the journeys or functions users must complete, such as:

- Logging in and authenticating.
- Searching and viewing product details.
- Creating orders and completing payment.
- Receiving confirmation and tracking order status.
- Querying data or downloading reports.

For each journey, define what counts as success: valid requests complete, results are accurate, response times stay within bounds, and required data is available. These conditions form the basis for SLIs and SLOs. Next, ask what could make the journey fail, slow down, return wrong results, or operate only partially.

Example for checkout:

1. The user submits an order creation request, but the API returns an error or times out.
2. The order is created, but the payment step fails to finish.
3. Payment succeeds, but order status is never updated.
4. A single deployment region fails, blocking checkout for a subset of users.
5. Requests succeed, but latency rises so high that users abandon the process.

These scenarios have distinct impacts and require distinct signals. A dashboard watching only CPU might miss the case where payment succeeds while order status remains out of sync. Starting from journeys prevents missing business failures that infrastructure metrics cannot reveal.

## 3. Group Scenarios by Degradation Type

After identifying critical capabilities, categorize scenarios to verify coverage. The categories below are a suggested framework; a scenario may belong to more than one category.

| Scenario Category | What Needs Detection | Signal Examples |
|---|---|---|
| **Availability** | Service or capability cannot serve valid requests | Request success rate drops, health checks fail, endpoint unresponsive |
| **Latency** | Service still responds, but slower than users tolerate | p95/p99 rises, timeouts increase, journey completion time lengthens |
| **Errors/correctness** | Requests error or results are inaccurate | 5xx rate, abnormal business errors, transactions missing state, or data discrepancies |
| **Traffic/load** | Traffic shifts abruptly or exceeds expected capacity | Sudden spike/drop in requests, sharp swing in active sessions |
| **Saturation/capacity** | Resources or processing limits approach exhaustion | CPU, memory, connection pool, thread pool, or disk usage near limits |
| **Queue/async processing** | Work piles up, processing lags, or consumers stop | Queue depth grows, oldest message age rises, consumer lag increases |
| **Dependency** | External or shared component fails to respond | Timeouts, per-dependency error rates, circuit breaker open |
| **Data freshness/integrity** | Data arrives late, missing, duplicated, or inconsistent | Pipeline lag, reconciliation mismatch counts, stalled watermarks |
| **Regional/deployment** | Incident affects only one region, version, or user segment | Error rates sliced by region, version, zone, or release |
| **Operational/configuration** | Configuration changes, certificates, or job schedules introduce risk | Expiring certificates, missed cron jobs, inconsistent configuration |

This taxonomy helps teams spot different forms of degradation. However, do not turn every row in the table into a default page. Assess whether the scenario affects users, SLOs, data, or operability, and whether timely intervention is warranted.

## 4. Process for Building a Failure Scenario Catalog

### Step 1: Define Scope and Boundaries

Document the service, environment, core capabilities, deployment regions, and critical dependencies. Use the maintained service catalog and architecture diagrams to identify owning teams for each part. For external dependencies, note support channels and observability limits.

### Step 2: List Expected User Outcomes

Describe critical journeys as verifiable conditions. For example, "a valid checkout transaction is confirmed within two seconds" is more specific than "checkout must be fast." These conditions translate directly into success-rate and latency SLIs.

### Step 3: Identify Ways the Journey Can Fail

For each journey, ask:

- Can the capability stop working completely?
- Can it slow down, fail intermittently, or fail only for one user segment?
- Can results be wrong, incomplete, or updated out of sync?
- Can any dependency disrupt the journey?
- Can the system accumulate backlog or exhaust resources before errors surface?
- Can deployment changes, configuration edits, certificates, or scheduled jobs degrade the service?

Combine incident history, support tickets, postmortems, architecture changes, and on-call knowledge to surface realistic scenarios. Historical data reveals failures that have already occurred; architecture and dependency analysis uncovers failures that have not happened yet.

### Step 4: Describe Symptoms and Detection Evidence

For each scenario, specify direct or indirect observable signals. Prioritize SLIs reflecting user outcomes; add metrics, logs, traces, or synthetic checks to isolate causes. Specify how signals are sliced by service, region, version, or dependency.

If no reliable signal exists, log that as an observability gap to fix. Do not assume a single log line or internal health check always represents the entire user experience.

### Step 5: Assess Impact and Response Time

Estimate affected user scope, impacted capabilities, tolerable delay, and consequences if unaddressed. Factor in error budget burn rate where SLOs exist. A scenario needing immediate response may trigger a page; one handleable during business hours may open a ticket; a trend needing observation may belong on a dashboard.

### Step 6: Assign Ownership and Actions

Assign an owning team, on-call schedule or ticket queue, runbook, and escalation path. Actions should describe what the recipient will do to verify, mitigate, or recover. If no one is accountable or no viable action exists, do not treat that scenario as a production-ready page.

### Step 7: Test and Review Coverage

Test detection conditions in a safe environment to confirm signals appear, rules fire, notifications reach the right destination, and runbooks help. Then compare the catalog against critical journeys to uncover scenarios without signals, signals without owners, or alerts without actions.

## 5. Structure of a Catalog Entry

An entry should contain enough detail for someone else to understand, implement, and test without asking the author. You can use the following fields:

| Field | Information to Record |
|---|---|
| `scenario_id` | Stable ID for referencing in reviews and postmortems |
| `service` / `journey` | Service and affected journey or capability |
| `failure_mode` | How the service can degrade or fail |
| `user_impact` | What users observe, scope, and consequences |
| `possible_causes` | Potential causes; do not treat these as conclusions before investigating |
| `detection_signals` | SLIs, metrics, logs, traces, synthetic checks, or reconciliations used to detect |
| `detection_condition` | Condition, time window, or trend to evaluate |
| `severity` / `response_target` | Urgency level and target response time per organizational policy |
| `owner_team` / `route` | Owning team, on-call schedule, or notification target |
| `runbook` | Guidance for verification, mitigation, recovery, and escalation |
| `grouping_key` / `inhibition` | Event grouping keys and dependent alert relationships if applicable |
| `validation` | How to simulate or test the alerting pipeline |
| `review_date` / `status` | Review date and status such as proposed, active, needs-work, or retired |

Example catalog entry in YAML:

```yaml
scenario_id: CHECKOUT-AVAIL-01
service: checkout
journey: complete-purchase
failure_mode: checkout_requests_fail_across_multiple_regions
user_impact: "Users cannot complete transactions"
possible_causes:
  - payment_provider_timeout
  - database_connection_exhaustion
  - faulty_release
detection_signals:
  - checkout_success_ratio
  - checkout_request_error_ratio
  - payment_provider_timeout_ratio
detection_condition: "Evaluated against approved SLO and burn-rate windows"
severity: page
owner_team: commerce-platform
route: checkout-on-call
runbook: "<checkout-runbook-reference>"
grouping_key:
  - service
  - environment
  - region
validation: "Inject controlled errors in staging environment and verify page reaches the right on-call schedule"
status: proposed
```

This is a structural example, not a deployment-ready configuration. Specific thresholds, routes, and links must be replaced with your organization's actual policies and resources. One scenario may require multiple rules to catch distinct manifestations, but those rules should all reference the same catalog entry to preserve context.

## 6. Example Catalog for the Checkout Service

The table below illustrates turning journeys into detectable scenarios. Quantitative conditions must be tuned by the owning team to match SLOs, traffic, and normal behavior.

| ID | Scenario | Primary Signals | Response Direction |
|---|---|---|---|
| `CHK-01` | Checkout unable to serve valid requests at wide scale | Success rate drops, 5xx rises, synthetic checkout fails | Page checkout team; check SLO, recent releases, and dependencies |
| `CHK-02` | Slow checkout pushes journey past target latency | p95/p99 and timeouts increase | Page if SLO impact is severe; inspect traces by region and step |
| `CHK-03` | Payment provider unresponsive | Per-dependency timeouts and errors rise, circuit breaker opens | Check provider status, apply approved fallback, and contact dependency owner |
| `CHK-04` | Order created but payment status out of sync | Ratio of long-pending transactions and reconciliation mismatches rise | Trigger alert/ticket per severity; check queues, consumers, and reconciliation jobs |
| `CHK-05` | Order confirmation processing queue backs up | Queue depth, message age, and consumer lag increase | Alert before hitting limits; check workers, throughput, and dependencies |
| `CHK-06` | Only one region or version experiences failures | Error rate sliced by region/version diverges across groups | Route to checkout team; consider rollback or traffic shift per runbook |
| `CHK-07` | Database approaches connection limit | Pool usage, connection wait time, and query latency increase | Ticket or page depending on exhaustion rate and impact; coordinate with database owner |
| `CHK-08` | Reconciliation job misses schedule | Job completion delayed, watermark stalled, unreconciled records rise | Route to job-owning team; execute recovery or reconciliation procedure per runbook |

These scenarios do not necessarily map one-to-one to eight urgent alerts. For instance, rising database connections can serve as an early warning warranting a ticket; if it already causes widespread checkout failures, the checkout SLO alert is what triggers the page. Queue or reconciliation alerts should be classified based on how long data can wait and the consequences of delayed processing.

## 7. Prioritizing Scenarios and Choosing Detection Methods

Not every scenario needs to be implemented simultaneously. Prioritize by evaluating:

- **Impact severity:** affected users, critical capabilities, data, or commitments.
- **Likelihood:** historical frequency, complexity, and exposure to error-prone components.
- **Current detectability:** whether reliable signals exist or detection still depends on manual reports.
- **Required detection time:** how long the incident can wait before consequences escalate markedly.
- **Actionability:** whether an on-call responder, runbook, and viable mitigation exist.

A practical classification:

| Handling Method | When Appropriate | Example |
|---|---|---|
| **Page** | Severe impact or rapid SLO consumption; immediate responder needed | Widespread checkout failure |
| **Ticket / notify** | Risk needs remediation without waking on-call | Storage growing steadily and projected to hit limit during business hours |
| **Dashboard** | Trend tracking or investigation support, no immediate action | Brief CPU spike during batch processing while service still meets SLO |
| **Synthetic check / scheduled validation** | Need to verify journeys or periodic jobs work properly | Scheduled login and checkout checks |

Avoid relying solely on CPU usage, memory usage, or log volume to determine urgency. A service can run at high CPU while serving cleanly; conversely, a small volume of business errors can severely impact key customers. Let SLIs/SLOs and user impact drive decisions.

## 8. Checking for Detection Gaps

After building the catalog, create a simple matrix across critical journeys, failure scenarios, and detection capabilities:

| Journey / Capability | Critical Scenario | Has Signal? | Has Owner and Route? | Has Runbook and Test? |
|---|---|---|---|---|
| Checkout | Transaction failure rate rises | Yes / No | Yes / No | Yes / No |
| Checkout | Payment succeeds but order not updated | Yes / No | Yes / No | Yes / No |
| Checkout | Single region degraded | Yes / No | Yes / No | Yes / No |
| Order confirmation | Queue backlogged | Yes / No | Yes / No | Yes / No |

The matrix highlights three types of gaps:

1. **Signal gaps:** critical scenarios lack telemetry or signals fail to reflect user outcomes.
2. **Operational gaps:** signals exist, but lack an owner, route, on-call schedule, or runbook.
3. **Verification gaps:** rules and procedures exist, but have not been tested to prove alerts reach the right person and are actionable.

Do not mark a row "covered" just because a similar dashboard or rule exists. Verify that signals properly distinguish service, region, version, and journey, and confirm scenarios cannot be masked by grouping or inhibition.

## 9. Maintaining the Catalog Over the Service Lifecycle

The scenario catalog must evolve as the service changes. Add a catalog review check to these events:

- Designing a new user journey or dependency.
- Deploying a new region, version, or processing architecture.
- Changing SLIs/SLOs or user commitments.
- Following incidents, postmortems, or support reports revealing an undetected scenario.
- Retiring rules, altering thresholds, changing owners, or updating grouping/inhibition rules.
- Deprecating or decommissioning a service or dependency.

Each entry needs an assigned maintainer and explicit status. Untested `proposed` entries must not be counted as active detection coverage. `needs-work` entries must record the gap and owner. When a scenario becomes obsolete, preserve a record of the retirement decision to avoid accidentally restoring an old alert.

After every incident, ask: was this scenario in the catalog? Did signals detect it early enough? Were any alerts too noisy or wrongly inhibited? Who received it and what actions were viable? Answers update not only the catalog, but also rules, runbooks, and tests.

## 10. Checklist Before Considering the Catalog Ready

For each critical scenario, confirm:

1. Is the scenario described from a user-meaningful journey or capability?
2. Are impact and affected scope clearly explainable?
3. Are scenario, cause, symptom, and alert rule clearly distinguished?
4. Are detection signals reliable and sliced adequately by service, region, or version?
5. Do detection conditions account for SLIs/SLOs, sustain duration, and urgency?
6. Are owner, route, on-call schedule, runbook, and escalation path defined?
7. Do grouping and inhibition preserve signals for independent impacts?
8. Has the path from signal to notification been tested and confirmed actionable by recipients?
9. Is someone accountable for reviewing the catalog when the service or dependencies change?

Without knowing which scenarios must be detected, teams struggle to judge whether existing rules suffice or generate excessive noise. A well-maintained catalog focuses effort on critical degradation modes, clarifies observability gaps, and builds the foundation for an actionable alerting strategy.

## Conclusion

A failure scenario catalog describes how a service can fail or degrade, starting from user journeys and reliability goals. Each entry links impact, potential causes, symptoms, detection signals, urgency, owner, route, runbook, and validation tests. Prioritized by impact and maintained alongside the service lifecycle, the catalog tells operations teams what to detect, what evidence detects it, and who acts when an alert fires.
