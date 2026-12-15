# Availability

## Lesson Objectives

**Availability** is the capability for authorized principals to access required information or use required functions at the time and within the timeframe specified. A running server does not prove users can log in, create transactions, or receive results on time.

In the Security Objectives chapter, availability is viewed from business impact: what happens if legitimate users cannot complete their work? From that answer, the team sets measurable targets and translates them into requirements for authentication, authorization, data processing, resource limits, logging, and recovery.

After this lesson, you can:

- Distinguish availability from process uptime, data durability, and recoverability.
- Describe an availability objective with clear scope, users, time bounds, and load conditions.
- Construct metrics, service objectives, and error budgets without mixing calculation methods.
- Specify behavior under overload, dependency failure, or degraded operating modes.
- Link requirements to risks, architectural enforcement points, test evidence, and operational responsibilities.

The systems, load thresholds, and timelines in this lesson are illustrative assumptions. They must be confirmed by business owners and service owners before being applied in a real project.

## 1. Available to whom, for what, and for how long?

### 1.1. Starting from a business capability

The statement "the system must always be available" does not tell you which capability must be protected. A good description must specify:

| Component | Question | Example |
|---|---|---|
| Legitimate principal | Who needs to use the service? | Staff belonging to an authorized tenant |
| Essential function | What work must be doable? | Creating and reading maintenance requests |
| Data scope | Which data is acted upon? | Requests within the tenant and assignment scope |
| Time bound | How quickly must the result arrive? | Receiving a durably stored request ID within 2 seconds |
| Operating condition | Under what load limits and dependencies? | Agreed valid load profile |
| Measurement window | Over what period is it evaluated? | Calendar month in UTC |
| Failure consequence | What work stalls? | Urgent requests cannot be accepted on time |

A **tenant** is the data and permission boundary of a customer in a shared system. Availability must consider each critical customer group: a good overall percentage can still hide the complete lockout of a single tenant.

### 1.2. Things easily confused with availability

| Concept | What it reflects | Why it is insufficient to conclude the service is available |
|---|---|---|
| Running process | The program has not stopped | It might be unable to connect to the database or have no worker threads left |
| Health check endpoint returning success | One check condition passed | It might not represent the functions users actually need |
| Data durability | Capability to keep data from being lost | Data exists, yet the service might be inaccessible |
| Recoverability | Capability to return the service to an operational state after an incident | Takes time; during recovery, users may still face disruption |
| Low latency on some requests | A subset of transactions respond quickly | Other transactions might fail, hang, or never reach the system |

A successful HTTP response is also insufficient. If an API returns a request ID while data has not been persisted per contract, or reads the wrong tenant's data, that outcome does not satisfy the legitimate function being protected.

## 2. Why is availability a security objective?

### 2.1. Not only denial-of-service attacks

Denial-of-service attacks prevent legitimate users from using resources. However, paths causing loss of availability can arise throughout design, implementation, and operations.

| Event source | Scenario | Business consequence |
|---|---|---|
| External abuse | Sending many resource-intensive requests or login attempts | Resources are exhausted; real users are not served |
| Authenticated user | One tenant triggers a massive data export job | Other tenants wait due to shared workers, database, or quotas |
| Application bug | Unbounded queries, connection leaks, retry loops | Resource exhaustion and prolonged incidents |
| Dependency failure | Email or identity service is slow; database is unresponsive | Business flows stall sequentially or fail to complete |
| Change error | Deploying misconfiguration; accidental permission revocation | Legitimate users are blocked or components fail to start |
| Infrastructure failure | Host loss, availability zone loss, storage exhaustion | Service disruption or inability to persist data |
| Privileged action | Deleting resources, deleting backups, or deleting decryption keys | Service cannot operate or recover within the required timeframe |

Threat modeling helps uncover resource exhaustion paths, abuseable permissions, and relevant trust boundaries. Risk analysis helps prioritize by business impact rather than assuming every component needs the same level of protection.

### 2.2. Writing the risk before selecting technology

Example:

> Because data export jobs and maintenance request creation share a single connection pool without separate limits, one tenant can consume most connections, preventing other tenants from creating requests on time.

From this risk, an objective can be set: preserve request-creation capability for remaining tenants when one tenant generates abnormal load. Simply writing "add autoscaling" does not prove the objective is met, because the bottleneck may lie in a shared database or dependency quota.

## 3. Setting objectives first, selecting controls second

### 3.1. Distinguishing objectives, requirements, solutions, and evidence

| Layer | Example |
|---|---|
| Security objective | Legitimate users can still create requests when the email sending function fails |
| Specific requirement | Email sending must not sit on the synchronous path deciding request creation completion; pending send events must be stored durably |
| Architectural solution | Persist the request and event-emission record using a consistency mechanism, then have a worker send emails |
| Acceptance evidence | When blocking the email dependency, requests are still created per contract and notifications are reprocessed after dependency recovery |

An availability objective can be supported by multiple measures: resource limits, workload isolation, redundancy, timeouts, controlled retries, functional degradation, and recovery. No single technology fulfills the entire objective on its own.

### 3.2. Prioritizing functions by impact

Suppose the maintenance portal has three groups:

1. **Essential:** policy-compliant login, creating requests, and reading information needed for processing.
2. **Deferrable:** sending confirmation emails and generating summary reports.
3. **Suspendable during incidents:** bulk data exports or secondary analytics functions.

The business team must confirm priority order and acceptable deferral durations. The engineering team should not unilaterally decide that a function is unimportant just because it is hard to keep available.

Grouping also does not permit bypassing security controls. If read permissions cannot be verified, the system must not open data to everyone just to maintain successful response rates.

## 4. Measuring availability with SLIs, SLOs, and error budgets

### 4.1. How do SLI, SLO, and SLA differ?

- **SLI — Service Level Indicator:** an observed metric of service quality, such as the proportion of valid operations completed properly within the time bound.
- **SLO — Service Level Objective:** the target set for an SLI over a specific window and under specific conditions.
- **SLA — Service Level Agreement:** a service level agreement between parties, which may use specific indicators and conditions. Do not assume internal numbers and agreement numbers always share the same measurement scope.

For example, an SLI shows this month's valid request ratio is 99.93%; the SLO sets a minimum of 99.9%. Without definitions of the request set, measurement method, and window, those two numbers are insufficient for evaluation.

### 4.2. Request-based calculation

An SLI can be defined as follows:

```text
Time-bounded availability SLI
  = number of eligible requests completed properly within 2 seconds
    / total number of eligible requests observed
```

In the maintenance request creation example:

- The measurement unit is each call to the create-request API at the public edge; retries are counted under the same rule.
- Eligible inputs are contract-valid requests sent by an authorized principal within the agreed load profile.
- A good outcome must return a tenant-accurate request ID and be durably persisted within 2 seconds.
- Server errors, timeouts, responses slower than the time bound, or returning success without persisting data per contract are not good outcomes.
- All maintenance windows falling within the measurement window remain counted under the example's policy.

Eligibility must be determined independently of success outcomes. An otherwise authorized user must not be excluded from measurement just because the authentication dependency is failing and the system returned a denial. Similarly, returning rate-limit errors to legitimate traffic within committed levels does not turn those denials into successes.

Malformed requests, unauthorized accesses, or traffic exceeding published quotas may be handled in a separate category if policy defines this beforehand. Do not change categorization after an incident to make metrics look better.

### 4.3. Setting windows and load conditions

Suppose the SLO is:

> During each calendar month in UTC, at least 99.9% of eligible create-request API calls at the edge must complete properly within 2 seconds, under a valid load profile of up to 100 requests/second for this flow and payload size up to 64 KiB, excluding file attachment uploads.

This is an illustrative objective. Real load profiles also require tenant distribution, sustained duration, background data volume, connection counts, query patterns, and resource-competing flows. A single requests/second figure does not fully describe processing cost.

Load conditions bound commitment scope and verification design, not as an excuse to ignore attacks. Separate requirements are needed for overload behavior and protection levels for legitimate users under chosen abuse scenarios.

### 4.4. Error budgets and two calculation methods that must not be mixed

An **error budget** is the allowable failure portion under an SLO within a window. With a request-based SLO of 99.9%, the failure budget is 0.1% of total eligible requests. With 1,000,000 such requests, the corresponding budget is 1,000 failed requests.

If measured by time, the formula differs:

```text
Time-based availability
  = time during which the service meets availability criteria
    / total time within the measurement scope
```

Over a 30-day window and a 99.9% time-based target, the corresponding unavailability budget is 43.2 minutes. This is not a default conversion from the 1,000-request budget above: traffic varies over time, and an incident may affect only a subset of users.

When there are no eligible requests, a request-based SLI lacks a denominator to draw conclusions. Synthetic probes or other metrics must be added; do not automatically record 100% merely because no errors were observed.

### 4.5. Observing from the user's perspective

Edge SLIs cannot see failures occurring before requests reach the edge, such as name resolution or connection establishment failures. State this limitation clearly and supplement with external journey checks: resolving the service name, establishing connections, logging in per policy, creating and reading a test request.

Synthetic probes must use dedicated test identities and test data without exposing real data or causing unintended business side effects. Also monitor per tenant or critical customer group to avoid aggregate percentages hiding one group losing service.

## 5. Protecting availability in architecture

### 5.1. Bounding work and isolating resources

Limits that may be needed include input size, records per page, queued tasks, concurrent running tasks, query duration, and usage per identity/tenant.

Each limit must state the target, threshold handling, and impact on legitimate users. Limiting solely by network address may fail to distinguish multiple users sharing an egress path; limiting solely by account also fails to address all load sources. An appropriate combination matching threat scenarios must be chosen.

Resource isolation can be implemented via separate worker pools, queues, connection pools, or infrastructure domains. What must be proved is that load in one group does not exhaust capacity reserved for essential flows; creating two queues that still share an unbounded bottleneck may not achieve the objective.

### 5.2. Timeouts and budgeted retries

Timeouts prevent infinite waiting, yet must align with the end-to-end operation deadline. If an operation must finish in 2 seconds, total dependency wait times, retries, and internal processing must fit within that budget.

Unbounded retries can amplify load on a struggling dependency. Requirements must specify which errors are retried, maximum attempts, backoff intervals, stop conditions, and overall bounds. Backoff intervals should avoid causing all callers to retry simultaneously in lockstep.

For write operations, retries also require controlling side effects. If the first call persisted data but the response was lost, a retry must not create another unintended business request. An idempotency key must have tenant/principal scope, expiration, and rules for same key with different content; do not merely add an optional field and consider it solved.

### 5.3. Containing cascading failures and intentional degradation

Calls to a continuously failing dependency can be temporarily paused to reduce load and return a specified result. This approach is commonly called a circuit breaker. It requires opening conditions, retest intervals, and recovery behavior, not an "ignore all errors" flag.

For example, losing email may defer notifications while still creating requests. Losing the database needed for durable persistence must not return "created successfully" unless another durable acceptance mechanism permitted by contract exists.

If an API uses an "accepted" response for asynchronous processing, distinguish durable acceptance from business completion. Monitor task age, completion rate, and final error reporting; do not use fast accepted responses to hide an unprocessable queue.

### 5.4. Redundancy and fault domains

Multiple running instances can reduce the impact of single failures, but only when dependencies and fault domains have been analyzed. Instances sharing one database, one bad configuration, or one account with permission to delete all resources can still lose service together.

Availability percentages of components should not be arbitrarily added or multiplied. A probabilistic model is meaningful only when dependency structure, independence assumptions, and failover conditions are stated. In practice, common failures and recovery paths must be verified through concrete scenarios.

### 5.5. Logging, alerting, and operations

Logs must help identify failures by function, tenant, dependency, and correlation ID while avoiding unnecessary recording of secrets or sensitive content. The logging path itself needs resource limits so it does not exhaust disk or block serving threads.

Distinguish diagnostic logs from mandatory audit records of sensitive transactions. If a transaction requires a durable trail, design mechanisms satisfying both conditions; do not silently drop auditing when the log store fails. When mandatory conditions cannot be upheld, deny the corresponding operation and count the impact toward availability per measurement policy.

An alert is only useful when it has a destination, a responder, and handling guidance. Detection and response time targets do not replace recovery targets; fast detection without recovery still causes long outages.

## 6. Specifying degraded modes while preserving security

| Incident | Acceptable behavior in the example | What must not be done arbitrarily |
|---|---|---|
| Email dependency fails | Durably store notification task, retry within defined limits | Report email sent without evidence |
| Report export load spikes | Throttle/pause reports per policy to protect essential flows | Let reports exhaust connections of the request-creation flow |
| Required permission decision unavailable | Deny operations needing that decision; keep independent flows if still safe | Open access to everyone or trust client-asserted tenant |
| Read data is stale | Permitted only if each function defines maximum staleness and notice method | Use revoked permission data or return out-of-scope data |
| Mandatory audit cannot be recorded | Complete only if a durable trail exists per approved design | Skip the trail to preserve success rates |
| Durable storage cannot be guaranteed | Return error or alternative acceptance state if genuinely supported by contract | Return success as if data were safely persisted |

Availability must be balanced with confidentiality and integrity. Increasing successful responses by skipping authentication, authorization, or persistence confirmation fails the system's security objectives.

## 7. Illustrative requirements set for the maintenance portal

### AV-REQ-01 — Creating requests within published service scope

During the monthly window and load profile stated in Section 4, the create-request API must achieve at least 99.9% good outcomes within a 2-second time bound. A good outcome must include a tenant-accurate request ID and durably stored data. Metrics must be segmented by monitored tenant groups in addition to aggregate results.

**Risk source:** legitimate users cannot submit maintenance requests on time.

**Evidence:** measurement data with numerator, denominator, timestamps, scope, and classification rules; load tests verifying both responses and stored data. A single short test does not prove achievement of a full month's SLO.

### AV-REQ-02 — External journey observation

The monitoring system must test the create/read journey using test data from at least two defined independent observation locations on a 30-second interval. In the example, if two consecutive failures occur at a location, an alert must reach the on-call operations queue within 2 minutes of the first failure in that streak.

**Risk source:** the service is unreachable externally while internal metrics still appear normal.

**Evidence:** simulating ingress and dependency failures within permitted scope; reconciling check timestamps, alerts, and destinations. Monitoring system health must also be tracked to distinguish loss of observation from genuinely healthy service.

### AV-REQ-03 — Isolating abusive load from essential flows

The team must define resource limits and tenant/identity rate-limiting rules for request creation and report exports. In the illustrative scenario, when one tenant sends 500 calls/second in an over-quota class for 10 minutes, two other tenants generating a combined 50 valid requests/second must achieve at least 99.9% good outcomes within the 2-second time bound during that same test.

**Risk source:** one party monopolizes shared resources, denying service to others.

**Evidence:** test records documenting abusive request types, datasets, configurations, tenant distribution, bottlenecks, and per-group outcomes. Results prove only the tested scenario, not resilience against every attack scale.

### AV-REQ-04 — Email dependency and write operations do not cause cascading failures

Email outages must not block valid request creation. Information to send must be durably persisted together with the business outcome using the chosen consistency mechanism. Retries must have limits on attempt count, wait intervals, and total processing time; exceeding limits must produce a defined state and assigned handler.

For request creation, the system must support idempotency within the tenant and caller identity scope. In the example, same key and same content retain results for retry handling for 24 hours; same key with different content must be rejected without creating a second request. After that expiration, behavior must follow the published contract.

**Risk source:** prolonged dependency waits, retry storms, or duplicate data creation when responses are lost.

**Evidence:** blocking email, dropping responses after data commit and resending requests; verifying record counts, returned outcomes, notification tasks, and recovery capability. The 24-hour mark is an illustrative assumption about the idempotency contract, not a default for every API.

### AV-REQ-05 — Recovery meets targets and preserves correct permissions

Suppose the service owner approves an RPO of at most 5 minutes and an RTO of at most 30 minutes for a primary storage loss scenario, while backups, keys, required identities, and the recovery environment remain usable.

- **RPO — Recovery Point Objective:** maximum acceptable data loss expressed in time. The recovery data point in the example must fall within 5 minutes prior to the incident for agreed in-scope data.
- **RTO — Recovery Time Objective:** target time to restore service. Measured from disruption until legitimate users can create/read requests and access required files with proper permissions, following mandatory recovery checks.

Recovery must cover data, files, keys, permission configurations, and related task states. Before opening traffic, reconcile transactions that caused external side effects and handle replay to avoid duplicate sends or reopening revoked permissions.

**Risk source:** data or workflows cannot return to an acceptable operational level after an incident.

**Evidence:** recovery drills recording incident timestamp, recovery data point, timestamp of meeting business criteria, and permission checks. A 5-minute backup schedule does not itself prove RPO is met; starting the database does not itself prove RTO is met.

Loss of the entire backup domain or keys falls outside the assumptions above. If protection against that scenario is needed, separate analysis and requirements must be added. Authorized stakeholders must understand the limits rather than reading an RTO figure as a guarantee for every incident type.

## 8. Availability verification matrix

| Scenario | What to observe | Conclusion to prove |
|---|---|---|
| Valid load matching profile | Success rate, time bounds, data state, tenant distribution | Essential flows meet objectives under stated conditions |
| One tenant exceeds quota | Per-tenant outcomes, queues, connections, CPU, and bottlenecks | Limits do not merely shift failures onto other users |
| Dependency responds very slowly | Total duration, retry counts, held resources | Timeouts/retries do not cause unbounded waits or load amplification |
| Email stops functioning | Request creation, pending events, task age, post-recovery processing | Deferrable functions do not break essential functions |
| Create response lost after commit | Idempotency keys, record counts, side effects | Retries do not create unintended requests |
| One application instance stops | Detection, traffic shifting, user outcomes | Redundancy operates within design scope |
| Authorization verification path unusable | Access outcomes, returned data, logs | Data isolation is not traded away to boost success rates |
| Diagnostic or audit log store fails | Resources, transaction states, durable trails | Behavior matches policy for each log type |
| Restoring from an older backup | Timelines, data points, permissions, files, and tasks | Meets RPO/RTO in the scenario while maintaining security conditions |

Scenarios must be executed within permitted environments and scope, with configurations representative of the requirement under verification. Document differences from production and limits of evidence. A load test lacking full permission checks or required dependencies cannot represent full real-world behavior.

Do not measure only low CPU or running instance counts. Primary results must reflect what legitimate users can accomplish; infrastructure metrics help explain root causes and remaining capacity.

## 9. Managing objectives across the development lifecycle

### Before implementation

The business owner confirms essential functions, disruption impact, and acceptable durations. The service owner confirms measurability, load conditions, and resources. The design team documents enforcement points and dependency assumptions; the testing team defines evidence collection methods.

Requirements should include ID, version, risk source, scope, metrics, window, accountable owner, and pass criteria. Limits or exceptions must be decided upfront, not added after metrics fail.

### During development and release

Changes such as adding synchronous calls, increasing data sizes, onboarding large tenants, or altering authentication policies can change required time and resources. Related requirements must be reviewed and affected parts verified.

When releasing, prepare ways to detect faulty versions and restore appropriate code/configuration versions. Rolling back an application does not always roll back data; compatibility and data impact require a separate plan.

### During operations

Track SLIs strictly per definition, analyze error budget burn rate, and handle incidents according to impact level. An organization may establish policies restricting risky changes when the error budget is exhausted; that is a governance decision to agree upon, not an automatic consequence of the calculation.

After incidents, update threat models, load assumptions, requirements, and evidence with lessons learned. Last month's good rate does not prove next month will pass if deployment paths, data, or dependencies have changed.

Residual risks must state uncovered scenarios, consequences, existing controls, and the authorized person accepting them. A 99.9% target does not mean incidents are impossible; it establishes a concrete evaluation bar within an agreed scope.

## 10. Phrasings that need correction

| Original phrasing | Problem | How to clarify |
|---|---|---|
| "Always available 24/7" | Lacks functions, metrics, or measurement conditions | Specify journeys, request set, time bounds, window, and target |
| "99.9% uptime" | Unclear whether measuring processes, time, or requests | Define numerator, denominator, observation point, and exceptions |
| "Autoscaling prevents overload" | Bottlenecks and dependency limits are unknown | Define load scenarios, isolation requirements, and user outcomes to achieve |
| "Retry until success" | Can amplify load and create side effects | Bound retries, time budgets, and idempotency |
| "Return success then process later" | Can hide lost data or incomplete tasks | Specify durable acceptance, terminal states, and completion metrics |
| "Skip if permission service is down" | Increases responses by breaking security controls | Define which flows may degrade and which conditions remain mandatory |
| "Backups mean we can recover" | Data, keys, permissions, and time are unverified | Conduct drills against RPO/RTO scenarios and business criteria |
| "Aggregate rate passes so all customers are fine" | Can hide total outage for one tenant | Track critical cohorts and load-isolation scenarios |

## 11. Practice exercise

A system allows users to upload large attachments and create text-based maintenance requests. Both flows share connection limits and temporary disk storage. During peak hours, one tenant uploads many files, preventing another tenant from creating requests even when sending only short text.

Perform the following:

1. Write a risk scenario containing conditions, actions, and business consequences.
2. Identify essential functions and permitted degraded behavior for file uploads.
3. Write an SLI for request creation: eligible set, good outcomes, time bound, and observation point.
4. Propose resource-limiting/isolation requirements with measurable per-tenant evidence.
5. State the policy when a file is partially uploaded and the connection drops; include temporary files and retry operations.
6. Identify authentication, authorization, and data-persistence conditions that must not be bypassed during overload.

**Self-check hints:** the risk originates from shared resources, not just total traffic volume. Outcomes of non-offending tenants must be measured, and limits must be proven to be enforced where resources are actually consumed. Uploads exceeding policy may be deferred or rejected, but success must never be returned for an invalidly persisted file nor may unauthorized file downloads be allowed.

## 12. Availability requirements handoff checklist

- [ ] Legitimate users, essential functions, and disruption consequences are clear.
- [ ] SLIs have observation points, numerators, denominators, and pre-defined classification rules.
- [ ] SLOs have measurement windows, load conditions, and handling for maintenance periods.
- [ ] External journey checks and segmentation of critical customer groups exist.
- [ ] Time-based and request-based error budgets are not mixed.
- [ ] Resource limits, timeouts, and retries have scope, thresholds, and threshold-breach behavior.
- [ ] Degraded modes preserve required authentication, authorization, and integrity conditions.
- [ ] Write/retry operations have clear idempotency policies and result states.
- [ ] Redundancy accounts for dependencies and common-cause failures.
- [ ] Logs, audits, alerts, and responders are defined.
- [ ] RPO/RTO are bound to scenarios and verified via realistic recovery procedures.
- [ ] Requirements link to risks, architecture, evidence, and residual risk owners.

Availability has value when authorized users can perform the right work within required timeframes, even under abnormal load or in-scope incidents. Clearly specifying measurement, degraded behavior, and recovery conditions turns that objective into implementable and verifiable requirements.
