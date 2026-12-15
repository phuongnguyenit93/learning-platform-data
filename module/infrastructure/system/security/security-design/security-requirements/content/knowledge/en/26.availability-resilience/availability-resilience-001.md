# Availability requirement — Specifying availability requirements

## 1. Objective and role in security requirements

An **availability requirement** describes which system capability must continue serving whom, under what conditions, at what minimum quality, and for how long when faults or disruptive behavior occur. A good requirement must include a measurement method and acceptance criteria, rather than simply stating "the system is always available" or "has high availability."

In security requirements specification, availability protects the ability of legitimate principals to use the service. Threats may include resource-exhausting traffic, expensive operations from an authenticated account, data destruction, disabling an identity service, or disrupting operational capability. Software defects, infrastructure failures, and configuration changes must also be included in verification conditions when they produce the same business impact.

This lesson focuses on translating information security objectives and threat models into measurable, traceable, and testable availability requirements. After studying this lesson, the reader can:

- Identify the business journeys, users, and resources that must be protected.
- Write clear metrics, service objectives, failure scopes, and error budgets.
- Specify behavior under overload, dependency failure, and recovery.
- Link requirements to risks, architectural decisions, and acceptance evidence.

The thresholds in this lesson are **illustrative figures for a hypothetical system**. They must be calibrated according to business impact, operational capability, budget, and test results of the actual system.

## 2. Distinguishing concepts before setting numbers

| Concept | Question to answer | Example |
|---|---|---|
| Availability | Can legitimate users use the required capability when needed? | Can a buyer create an order within the allowed time limit? |
| Reliability | Does the system perform its functions correctly and consistently under stated conditions and over a specified period? | Confirmed orders are not lost or misprocessed during sustained operation. |
| Resilience | How does the system maintain or restore functionality during disruption? | When one process terminates, the remaining processes continue serving and capacity is restored. |
| SLI — Service Level Indicator | Which metric measures the service experience? | The proportion of valid order creation requests correctly confirmed within two seconds. |
| SLO — Service Level Objective | What threshold must the metric meet over which window? | The SLI reaches at least 99.9% in each rolling 30-day window. |
| SLA — Service Level Agreement | What do the parties commit to, and how are violations handled? | An agreement with customers specifying measurement methods, exclusions, and compensation mechanisms. |
| RTO — Recovery Time Objective | How long is allowed to restore the capability after a defined disruption? | Restore order creation within 60 minutes from the moment the capability becomes unavailable. |
| RPO — Recovery Point Objective | How much recent data loss is acceptable? | After an incident within the agreed scope, the recovered data point is no older than five minutes before the incident. |

A service with running processes can still be unavailable if every operation times out, authorization checks hang, or responses return incorrect data. Conversely, rejecting an unauthorized request may be the correct behavior; such a request does not automatically belong in the denominator of legitimate user experience.

A high availability percentage also does not guarantee the absence of prolonged outages. The same amount of error budget can be concentrated in a single severe incident or spread across the month. Therefore, constraints on continuous outage duration, detection time, or recovery time must be added when required by business impact.

## 3. Starting from business impact and threat modeling

Suppose a B2B ordering portal provides login, catalog browsing, order creation, and report export functions. Order creation is a critical capability; report export can be delayed. Users are grouped by subscribing organizations, called tenants.

You should not assign a single generic target to every endpoint just because they share the same server. You must determine separately which journey is disrupted, who is affected, and how damage grows over time.

| Risk scenario | Impact to limit | Direction for turning into a requirement |
|---|---|---|
| One account exports many heavy reports | Exhausts CPU or database connections, preventing others from creating orders | Limit expensive jobs and isolate resources between reporting and critical transactions. |
| One tenant sends high traffic volume | Other tenants time out even while staying within their limits | Set scoped quotas and test the ability to serve non-overloading tenants. |
| Identity service does not respond | New logins fail or all transactions hang | Bound wait times; specify separate rules for new logins and existing valid sessions. |
| An application process terminates abruptly | In-flight requests fail, risking retries and duplicate orders | Bound disruption and specify outcomes when retrying with the same idempotency key. |
| External traffic exceeds system capacity | Resource exhaustion at the edge or inside the service | Define committed traffic boundaries, rejection behavior, and capacity to maintain. |
| Admin account is compromised and deletes data | Service stops operating with no trustworthy state remaining | Require recovery-copy protection, separation of duties for operations, and secure recovery drills. |

The traceability chain should follow the form:

> Assets and impact → threat scenarios → requirements → architectural decisions → test cases → evidence.

For example, the risk of one tenant exhausting all resources leads to a requirement to maintain order creation for other tenants under a defined load scenario. Architectural decisions may include queues, quotas, or resource partitioning. Evidence must prove the serving outcome, not merely prove that a rate-limit configuration was enabled.

## 4. Mandatory elements to clarify

A requirement statement may be short, but the accompanying specification must fully answer the following points.

| Element | Content to specify |
|---|---|
| ID and owner | Stable identifier, business owner, operational owner, and risk acceptor. |
| Protected capability | Specific journey or operation; end-to-end measurement boundary. |
| Users and scope | Tenants, user groups, regions, or access channels covered by the commitment. |
| Eligibility conditions | Input data, access permissions, session state, and published quotas. |
| Load conditions | Rate, concurrency, operation mix, data size, and tenant distribution. |
| Disruption conditions | Single faults, dependency faults, overload patterns, or attack scenarios considered. |
| Metrics and thresholds | Numerator, denominator, response deadline, target, and measurement window. |
| Degraded behavior | Which functions are delayed or rejected; which functions must be maintained. |
| Security constraints | Authentication, authorization, integrity, logging, and data confidentiality to preserve. |
| Evidence sources | Measurement points, logs, counters, calculation queries, and telemetry-loss detection. |
| Acceptance criteria | Test scenarios, passing thresholds, environment, and result sign-off authority. |
| Dependencies and exclusions | Critical dependencies, responsibility boundaries, and transparent exclusion conditions. |

A template statement you can use:

> For [capability] serving [user group], under [load and fault conditions], the system must achieve [metric, threshold, window]; when unable to satisfy this, it must [degraded behavior] while maintaining [security constraints]. Compliance is verified by [measurements and scenarios].

"Having two servers," "using multiple regions," or "having autoscaling" describes a solution. They only become mandatory design requirements when there is a specific reason. Service-outcome requirements still need to exist to evaluate whether that solution is effective.

## 5. Defining SLIs around real experience

### 5.1. Choosing measurement units and boundaries

For order creation, an eligible event can be defined as a request submitted through the managed ingress with permission to create orders, valid data, and usage within the committed quota.

A good event must simultaneously satisfy:

1. The system returns a confirmation result within at most two seconds, measured from when the ingress receives the request until the ingress finishes sending the response.
2. The order is durably persisted according to the system commitment before confirming success.
3. The order is bound to the correct tenant and principal, and is not duplicated when the user resends with the same idempotency key within the supported window.
4. Mandatory authentication and authorization controls have been enforced.

The boundary above does not include the entire network path to the user's device. If the commitment covers experience from a specific access region, external measurements from that region must be added and the measurement limits explicitly documented.

An HTTP success status is only one signal. A success response where the order does not exist, belongs to the wrong tenant, or was duplicated must be counted as a failure when evaluating journey correctness. Correctness reconciliation may arrive later than latency measurements; the rule for updating SLI results must be defined upfront.

### 5.2. Event-based formula

~~~text
SLI = number of good events / total number of eligible events

Good event = functionally correct
             AND security controls enforced
             AND completed within the deadline
~~~

For example, in a window with 2,000,000 eligible events and 1,998,400 good events:

~~~text
SLI = 1,998,400 / 2,000,000 = 99.92%
~~~

With a 99.9% target, this window meets the ratio requirement. However, additional constraints such as continuous outage duration or isolated impact on a single tenant must still be checked.

Retried requests require a consistent counting rule. If the measurement unit is individual attempts, every valid attempt is counted. If measured per unique business transaction, an identifier and aggregation rule must be defined. The aggregation rule must not be changed after an incident to make metrics look better.

### 5.3. Do not let classification hide failures

- Unauthorized requests or requests violating the API contract may be excluded from the business SLI, but must still be observed to detect attacks and integration bugs.
- Valid requests within quota that receive rejection codes due to system resource exhaustion must be counted as serving failures.
- Requests must not be excluded simply because they timed out before reaching the application. Counters must be observable at the chosen boundary.
- When the authentication service fails, you cannot conclude that every rejected request is an "invalid user." Test data with known identities and a method to reconcile authentication failures are required.
- Attack traffic outside the denominator of legitimate user experience must still be recorded in attack metrics and infrastructure impact metrics.
- Telemetry gaps must be represented as missing evidence, along with an agreed handling rule; they must not be assumed by default to be healthy operation.

Evaluate per tenant or per region when impact may be uneven. An aggregate 99.9% metric can conceal a small tenant losing complete service availability.

### 5.4. When to use time-based metrics

For periodically probed functions, you can use:

~~~text
Time-based availability
  = time confirmed available / time within measurement scope
~~~

You must specify probe frequency, probe origin, checked operation, failure confirmation criteria, and rules for inferring outage start and end times. Probing only the homepage does not prove that order creation works.

Multiple overlapping incidents during the same period must not be summed into multiple outage durations for the same scope. At the same time, sparse probes can miss brief outages; measurement precision must match the threshold being proven.

Do not directly convert an event-based error rate into downtime minutes without assumptions about traffic distribution. The two measurement approaches answer different questions.

## 6. Setting targets and error budgets

For time-based SLOs, in a fixed 30-day window, assuming the entire period is within commitment scope:

| Target | Maximum error time ratio | Maximum error time in 30 days |
|---|---:|---:|
| 99.9% | 0.1% | 43 minutes 12 seconds |
| 99.95% | 0.05% | 21 minutes 36 seconds |
| 99.99% | 0.01% | 4 minutes 19.2 seconds |

For event-based SLOs, the error budget is calculated in events:

~~~text
Error budget = (1 - SLO) × number of eligible events
~~~

In the 2,000,000-event example, a 99.9% target allows at most 2,000 bad events. Having 1,600 bad events means 80% of that window's budget has been consumed. With a rolling window, both total events and error events change as data enters and leaves the window; this is not a permanently fixed quota.

Additional agreements required:

- Whether to use calendar months or rolling windows; calculation boundaries and time zone.
- Whether maintenance counts as downtime. If excluded, specify windows, notification methods, and impact; overall user experience should still be observed.
- Separate targets for critical functions or customer groups with different requirements.
- Alert thresholds when the budget burns rapidly and who must respond.
- Operational decisions when the budget is nearly exhausted, such as prioritizing bug fixes or deferring risk-increasing changes.

Latency should be incorporated into the definition of a good event or into a separate SLO. A low average can hide many users waiting too long. When using percentiles, specify the sample set and window; do not average per-machine p99 values to treat them as an overall p99.

## 7. Specifying load and fault conditions

A commitment to "withstand 1,000 requests/second" leaves out critical details. A small data-read request differs vastly from a large report-export request. The same total traffic concentrated on one tenant or a hot data key can produce different consequences.

A load specification must describe at least:

- Rate and concurrency of each operation group, along with sustained duration.
- Request sizes, data volumes, and expensive edge cases.
- Tenant, connection, and account distribution; cache state at test start.
- Load generation model: fixed arrival rate (open loop) or waiting for responses before sending next (closed loop).
- Load generator placement, generator capacity, and measurement start point.
- Protected valid traffic, noisy traffic, and rules for identifying them.

A load generator that waits for each response before sending the next can throttle itself when the system slows down. Results may therefore miss overload levels produced by real users. Choose the appropriate model and report intended, actually sent, and generator-dropped request counts.

Fault scope must also be specific:

| Scenario | Details to specify |
|---|---|
| Loss of one process | Which process stops, abrupt termination or graceful drain, remaining processes, and state of in-flight transactions. |
| Slow dependency | How much latency is injected, percentage of affected requests, whether timeouts or connection drops occur. |
| Loss of write database | Failover mode, semantics of committed transactions, read and write capability during switchover. |
| Connection or queue exhaustion | Resource limits, behavior when full, maximum wait time for a task. |
| Loss of an availability zone | Which zone, whether dependent resources share that zone, and out-of-scope conditions. |
| Identity service disruption | Impact on new logins, existing sessions, permission revocation checks, and sensitive operations. |

Do not infer zone-wide fault tolerance from a test that stops a single process. Do not infer resilience against all attacks from an application-layer request-rate test. If traffic saturates the network link before reaching the control point, in-application rate limiting cannot by itself guarantee reachability.

## 8. Example of a verifiable requirement set

Assume the business owner identifies order creation as a critical capability. The IDs below illustrate how to separate requirements so each has dedicated evidence.

### SR-AVL-001 — Availability of the order creation journey

In each rolling 30-day window, at least 99.9% of eligible order creation attempts through the managed ingress must be confirmed correctly within two seconds. Correctness and measurement boundaries follow Section 5. Maintenance windows are included in this metric.

Service scope covers activated tenants that have order creation permission and operate within published quotas. Eligible attempts rejected due to resource exhaustion or dependency errors count as failures.

Evidence consists of ingress counters, transaction outcome logs, per-tenant order reconciliation, and versioned SLI calculation queries. The 30-day operational objective is monitored post-deployment; a short test only provides evidence under test conditions and does not by itself prove the entire operational SLO.

### SR-AVL-002 — Isolating resource-exhausting traffic

In an acceptance environment with documented configuration and data, the system must serve a valid order creation stream of 200 requests/second for 60 minutes. During the middle 15 minutes of the test, inject an additional 1,000 requests/second from a noisy account group exceeding that group's published quota.

At least 99.9% of valid attempts from protected tenants must succeed correctly within two seconds, calculated strictly over that 15-minute interference interval. Traffic before and after this interval is reported separately so normal operating periods do not mask the impact.

Requests exceeding quota may be rejected with the specified response. Queues, memory, and connections must have configured limits; authorization checks must not be bypassed to boost success rates. The load generator must prove it sent the planned load and did not itself become a bottleneck.

With 200 requests/second fully delivered over 15 minutes, there are 180,000 valid attempts; the 99.9% threshold corresponds to at most 180 bad attempts. This test proves a defined resource-exhaustion scenario, not a commitment to withstand all forms of DDoS.

### SR-AVL-003 — Behavior when the identity dependency is unresponsive

When the identity service is unresponsive during a ten-minute test:

- New login attempts must conclude with a success response or a specified temporary error within at most three seconds at the measurement boundary; never wait indefinitely.
- Logins that fail due to the dependency are recorded in the login SLI, even when the error response is returned on time.
- Operations requiring online permission verification must fail securely if verification cannot be completed; errors must not lead to default permission grants.
- Existing sessions may continue to be used only within the approved policy scope regarding validity, signature verification, and revocation capability. This requirement does not create an automatic exemption for authentication or authorization.
- Failures must emit an operational event with a correlation ID; user-facing messages must not contain tokens or sensitive internal details.

Evidence must separate new logins, currently valid sessions, expired sessions, and principals whose permissions have been revoked. A fast rejection protects resources but must not be recorded as a success for the login journey.

### SR-AVL-004 — Recovery after an in-scope incident

Under a scenario where the primary deployment zone is lost and recovery sources are assumed reachable, the order creation capability must be restored within 60 minutes. The start point is when independent measurement confirms the capability is unavailable; the end point is when correctness transaction tests and mandatory security checks all pass on the recovered system.

The recovered data point must be no older than five minutes before the incident according to the reference transaction set. This requirement accepts potential partial loss of data close to the incident; the business owner must accept that loss level and define how to reconcile orders previously reported as successful.

If the business cannot accept losing any confirmed order, separate durability and RPO requirements must be set for those orders, and the persistence mechanism must be proven to satisfy them. Do not keep a five-minute RPO and then interpret it as "zero data loss."

A scenario where malware corrupts data over an extended period requires a separate recovery requirement, because the latest replica may already be infected or hold corrupted state. Targets for infrastructure incidents do not automatically prove safe recovery after an intrusion.

## 9. Designing degraded modes while preserving security

Degraded modes must be specified prior to an incident. The goal is to reserve resources for essential capabilities and communicate transaction status clearly to users.

| Function | Specifiable degraded behavior | Constraint to preserve |
|---|---|---|
| View public catalog | Serve cached copies within acceptable staleness bounds | Do not use public caches for tenant-private data. |
| View private data | Use cache only when permissions and staleness meet policy | Do not leak data across tenants or retain revoked permissions beyond allowed bounds. |
| Export reports | Bounded queuing, deferral, or rejection when full | Limit resources, retention duration, and result-file access permissions. |
| Create order | Prioritize resources; reject explicitly when unable to process correctly | Do not report success before meeting persistence commitments; prevent duplicates on retry. |
| Modify permissions or sensitive operations | Pause if mandatory security conditions cannot be verified | Do not allow skipping checks merely because a dependency failed. |
| Security logging | Use bounded buffers or policy-approved fallback storage | Do not silently drop mandatory audit logs; do not log secrets to compensate for lost observability. |

If an operation is only allowed to complete when audit records are durably persisted, the requirement must state explicitly that the operation will fail or pause when that condition cannot be met. For diagnostic logs where partial loss is acceptable, specify the acceptable loss level and corresponding alerts.

Retry mechanisms must have bounded attempt counts, total duration, and appropriate backoff intervals. Multiple layers retrying concurrently can amplify traffic and prolong incidents. Requirements should constrain the journey-wide retry budget and transaction outcome, rather than merely requiring "automatic retry."

Choices such as timeouts, circuit breakers, bulkheads, quotas, or backpressure are design mechanisms. Their value is evaluated by how well they reduce impact, preserve correct permissions, and meet specified criteria.

## 10. Specifying recovery deeper than "having backups"

Backups are useful only when the right data, keys, configurations, and permissions can be restored within the allowed time. Backup creation frequency does not prove RPO; data copy time is not the entirety of RTO.

A complete recovery requirement must clarify:

1. **Start and end points:** whether detection, decision-making, and restoration times count toward RTO. In the example above, time is measured from unavailability, so detection latency is included.
2. **Data and dependencies to restore:** business data, configurations, required keys, service identities, and related infrastructure components.
3. **Trustworthiness of recovery sources:** how to detect corrupted backups, unauthorized source modifications, and who has permission to delete or replace copies.
4. **Restoration sequence:** which dependencies must come up first, resource limits, and administrative access paths when the primary system is down.
5. **Pre-cutover checks:** data reconciliation, tenant isolation, keys and secrets, revoked sessions or permissions, audit logging, and transactions in unknown states.
6. **Post-recovery reconciliation:** finding lost, resent, or duplicated transactions; assigning responsibility for resolution.
7. **Drill frequency:** schedule aligned with risk level, changes that mandate re-drilling, and evidence to retain.

Restoring an old data copy can resurrect revoked access permissions. Therefore, "the application starts up" is not sufficient to conclude safe recovery. Current permission-state sources or mechanisms to reapply security changes must be checked before opening sensitive transactions.

## 11. Linking requirements to architecture and tests

A traceability matrix helps uncover requirements lacking evidence or architectural choices that fail to serve defined objectives.

| Risk | Requirement | Architectural decisions to review | Acceptance evidence |
|---|---|---|---|
| Valid users cannot complete order creation | SR-AVL-001 | Ingress measurement points, processing time controls, outcome reconciliation | SLI reports, versioned queries, and reference transaction samples. |
| One tenant consumes shared resources | SR-AVL-002 | Quotas, bounded queues, resource isolation | Concurrent load results with dedicated metrics for protected tenants. |
| Identity failure causes hangs or open access | SR-AVL-003 | Timeouts, session handling, and policy when verification is impossible | Dependency outage scenarios; rejection and authorization check evidence. |
| Primary zone loss halts business | SR-AVL-004 | Recovery sources, admin permissions, dependencies in recovery zone | Drill logs with timestamps and data reconciliation. |

Faults must be injected in a controlled test or drill environment with defined scope and stop conditions. Unauthorized external traffic is not needed to prove a design requirement.

Example acceptance scenario for SR-AVL-002:

~~~gherkin
Feature: Maintain order creation when an account group causes overload

  Scenario: Tenants within quota continue creating orders
    Given configuration, data, and quotas are fixed in the test profile
    And valid order creation traffic runs at 200 requests per second for 60 minutes
    When the noisy group sends 1000 requests per second for the middle 15 minutes
    Then at least 99.9% of valid attempts during those 15 minutes succeed within 2 seconds
    And actual generated load matches the plan within published tolerance
    And no order is recorded under the wrong tenant or duplicated
    And over-quota rejections can be reconciled
    And observed resource limits and errors are reported
~~~

Load-generation tolerance conditions must be fixed before execution. If actual load falls significantly short, the test lacks sufficient evidence to conclude compliance at the committed level.

Test records should preserve application and configuration versions, dependency layout, test data, fault-injection schedule, required raw metrics, calculation formulas, and conclusions. When using test accounts to verify authorization or deduplication, verification results outside HTTP status codes must be captured.

## 12. Evidence across the development lifecycle

Requirements must be maintained alongside changes affecting serviceability:

- During business analysis, confirm acceptable outage duration and data loss; identify who accepts residual risk.
- During threat modeling, add resource-exhaustion scenarios, failed security dependencies, and abuse of legitimate functions.
- During design, map each requirement to enforcing components and measurement points; identify shared dependencies that could cause multi-layer failures.
- During development, implement resource limits and error contracts; ensure clients know when retries are permitted and how to handle unknown outcomes.
- During acceptance, verify load, disruption, recovery, and security constraints via corresponding scenarios.
- During operations, measure SLIs per agreed definitions, track error budgets, and update requirements when service scope changes.

For example, moving authorization checks from local processing to a network-called service introduces a new dependency on the order-creation path. That change must be reviewed against SR-AVL-001 and SR-AVL-003; old test results may no longer suffice to prove the new behavior.

Operational alerts must also tie to protected capabilities. High CPU is an investigation signal, whereas rising valid-transaction failure rates or rapid error-budget burn more directly reflect the impact requiring action. Both types of signals can complement each other.

## 13. Phrasings that easily cause misunderstandings

| Insufficient phrasing | Missing element | How to clarify |
|---|---|---|
| "The system is always available." | Lacks scope, threshold, or measurement method. | Specify journey, user group, SLI, SLO, and window. |
| "API returning HTTP 200 means available." | May return wrong data, wrong permissions, or unpersisted transactions. | Include correctness, committed durability, and security controls in good events. |
| "Multiple replicas guarantee 99.99%." | Ignores shared dependencies, actual traffic, and real operations. | Measure at the chosen boundary and test in-scope failures. |
| "Exclude provider downtime." | May cause metrics to stop reflecting user experience. | State responsibility boundaries explicitly and maintain end-to-end journey measurements. |
| "Grant temporary access when auth fails." | May grant permissions to unauthorized principals. | Specify by operation type, session state, and permission policy limits. |
| "Backups every five minutes give a five-minute RPO." | Does not prove backups are usable or verify actual recovery points. | Restore and reconcile transactions to measure actual data loss window. |
| "Passing load tests means monthly SLO will pass." | Test duration and conditions do not represent full operations. | Separate acceptance test results from post-deployment operational SLO evidence. |
| "Overall metric passes so every tenant is fine." | A small group may suffer most of the errors. | Add measurements per at-risk group and appropriate protection criteria. |

## 14. Practice exercise

An online learning platform specifies: "The exam system must be highly available, backed up, and resistant to attacks."

Rewrite this into testable requirements for three journeys: starting an exam, saving answers, and submitting the exam. For each journey:

1. Define legitimate users, measurement boundaries, and a good event.
2. Specify load conditions, peak periods, and fault or abuse scenarios to consider.
3. Choose an SLO and explain the impact when the error budget is exhausted.
4. Define behavior when connectivity to the identity service or storage system is lost.
5. Specify RTO, RPO, and handling for answers already reported as saved successfully.
6. Write one test case with sufficient evidence to decide pass or fail.
7. Link each requirement to a risk and an architectural decision to evaluate.

One point to analyze is the difference between "exam submission explicitly failed" and "displayed as submitted while losing the exam." Both affect learners, but the second also violates data integrity and confirmation trustworthiness. Availability specification must go hand in hand with outcome correctness and mandatory security controls.
