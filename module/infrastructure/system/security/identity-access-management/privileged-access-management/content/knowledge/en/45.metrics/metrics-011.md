# PAM availability: measuring availability of privileged access services

## 1. Learning objectives

PAM availability is the degree to which Privileged Access Management services stand ready to serve legitimate access needs within committed scope. A running PAM server does not by itself prove administrators can open sessions, applications can retrieve credentials, or JIT privileges are granted and revoked on time.

In the Metrics chapter, this metric helps answer an operational question: **can authorized users or workloads complete permitted privileged access flows within acceptable time and with mandatory controls active?** Answers must tie to specific service boundaries, measurement data, and time windows.

After this lesson, learners can:

- Define PAM service boundaries and journeys requiring measurement.
- Build request-based and time-based availability metrics.
- Classify successes, failures, valid denials, and data gaps.
- Calculate SLI, SLO, error budgets, and budget burn rates.
- Read dashboards without mistaking component health for access experience.
- Propose operational actions from measurement evidence while preserving least privilege, JIT/JEA, vaulting, credential rotation, and session monitoring.

Thresholds, numbers, and scenarios in this lesson are examples for learning how to measure. They are not default targets for every organization or every PAM product.

## 2. Defining what must be available

### 2.1. PAM services consist of distinct journeys

An organization may use PAM to serve human administrators, service accounts, and sensitive infrastructure access. These needs traverse different components and carry different latency commitments.

| Journey | Measurement start point | Typical completion criteria |
|---|---|---|
| Opening interactive admin session | Valid request satisfying journey prerequisites | Session reaches ready target within deadline with mandatory controls active |
| Retrieving workload credentials | Workload submits valid request using authorized identity | Receives properly scoped, valid credential within deadline |
| Granting JIT privileges | Request eligible for auto-grant or already approved | Privilege takes effect on right resource, right scope, within deadline |
| Revoking privileges on expiry | Policy-mandated revocation timestamp reached | Privilege actually removed within defined revocation deadline |
| Maintaining active sessions | Session established successfully | Session maintains committed functionality across observation window |
| Retrieving audit evidence | Authorized requester queries data within retention window | Retrieves right authorized evidence within deadline |

Do not lump everything into one single number and use it to assure every journey. Availability for issuing new sessions, sustaining active sessions, and retrieving credentials can diverge during the same incident.

For example, a broker stops accepting new sessions while existing sessions keep running. To teams already working inside sessions, the incident seems minor; to teams needing urgent access to another target, the service is failing to meet demand.

### 2.2. Success must preserve all protective conditions

An access does not count as "successful" merely because a user reached the target machine by any means.

If policy requires approval, MFA, session recording, or command restrictions, a journey is good only when those conditions are satisfied when needed. An access path bypassing controls to keep a dashboard green cannot be counted as a standard PAM journey success.

Also separate two evaluation dimensions:

- **Availability:** whether the service fulfills valid demand within deadline.
- **Control correctness:** whether the service permits only the right privileges, conditions, and duration.

A correct denial against an unauthorized account is a proper control outcome. An authorized account blocked by a broken policy engine is a service failure. Both cases might display "denied" on the UI, yet must carry different classification causes.

PAM failing closed when protective conditions cannot be verified may be the right security behavior. If legitimate demand goes unserved, availability impact must still be recorded; do not erase the outage from metrics simply because the system failed safely.

## 3. Choosing measurement boundaries before selecting formulas

### 3.1. End-to-end availability vs. internal availability

End-to-end measurement views from the user or workload side. It may include DNS, network, identity provider, MFA, approvals, broker, vault, and target connectivity depending on the measurement contract.

Internal measurement examines only the PAM platform's technical responsibility, such as vault APIs or session establishment services post-authentication.

Both are useful, answering two different questions:

- End-to-end SLIs show whether consumers receive the service.
- Internal SLIs help isolate failing components and remediation ownership.

If the IdP goes down and administrators cannot sign in, end-to-end SLIs can record failures per published scope. An internal vault health check may stay green. Do not use that green check to conclude access experience remains available.

### 3.2. Business wait times must be defined separately

A request waiting on a human approver does not necessarily reflect a platform failure. Separate:

1. Time from request submission to approval.
2. Time from eligibility satisfaction to ready privilege or session.
3. Total end-to-end user wait time.

If the goal is measuring automated provisioning speed after approval, that SLI's clock starts once valid approval exists. Approval wait time is still measured and displayed as part of the user experience, rather than silently disappearing.

Do not promote "post-approval processing time" as "total access time" when the two measurements start from different points.

### 3.3. Scheduled service coverage

A 24/7 committed service differs from one committed only during support hours. Before measuring, document schedule, time zone, applicable days, and served population.

For accounts operating production systems or continuously running workloads, an overly narrow measurement schedule can hide off-hours outages that still cause real impact. Schedules must match actual usage demand, not merely polish percentages.

## 4. Establishing a measurement contract

An auditable metric requires more than a metric name and a percentage threshold.

| Attribute | Content to lock down |
|---|---|
| Journey name | Example: establishing recorded SSH sessions to production target group |
| Target population | Administrators, workloads, regions, target criticality tier |
| Boundary | Where it starts, where it ends, which dependencies lie inside measurement |
| Valid demand | How eligible requests are identified under policy |
| Good criteria | Right outcome, sufficient controls, completed before deadline |
| Unit of measure | One logical request, one session, one revocation opportunity, or one time interval |
| Window | Calendar month, rolling window, or contractual interval |
| Exclusions | Fixed list, with justification, published upfront |
| Missing data | How detected, how reported, criteria for inconclusive status |
| Evidence sources | Relevant clients, gateways, audits, probes, and target systems |
| Owners | Who maintains the definition, operates it, and approves changes |

Example compact contract for one journey:

~~~yaml
measurement:
  journey: privileged_session_establishment
  population: production_admins_region_a
  boundary: eligible_request_to_target_session_ready
  unit: logical_request
  deadline_seconds: 10
  good_requires:
    - policy_allows_requested_scope
    - required_approval_and_authentication_satisfied
    - target_session_ready
    - required_session_controls_active
  window: calendar_month_utc
  objective_percent: 99.9
  missing_final_outcome: unresolved_until_reconciled
~~~

This is an illustrative measurement-design model, not a specific product's configuration. The `population` attribute must be precise enough for others to reproduce the exact same dataset.

When changing deadlines, target groups, or valid-request rules, create a new definition version and record its effective timestamp. Otherwise, percentage shifts might stem merely from changing counting rules.

## 5. Calculating request-based availability

### 5.1. Basic SLI

Given a defined request set with final outcomes:

~~~text
N = valid logical requests within the measurement window
G = logical requests meeting all good criteria

Availability_request = G / N × 100%
~~~

Where:

- "Logical request" is a single business need with an identifier linking retries.
- Good requests must succeed within that specific journey's deadline.
- A request returning the right outcome past deadline does not belong in `G`.
- The denominator must reflect valid demand, not merely requests that reached the backend.

If users cannot reach the gateway, the backend may record nothing. Counting only backend success logs creates a wrong denominator and misses the very period when service was down.

### 5.2. Classifying outcomes

| Observed outcome | Handling for valid-demand serving SLI |
|---|---|
| Right credential or session to right target, full controls, on time | Good |
| Service error, timeout, or connection failure within scope | Bad |
| Succeeded past deadline | Bad for deadline-bound SLIs |
| Unauthorized user properly denied | Track separately under policy decisions; do not mix into authorized demand |
| Authorized user blocked by policy deployment defect | Bad |
| Workload sent invalid input | Classify input errors per contract with separate counts |
| User canceled proactively before service errored | Handle per agreed cancellation rules; do not auto-exclude all cancels |
| Missing final outcome evidence | Unresolved or unknown, requires reconciliation |

Avoid circular classification: "only requests allowed by PAM are valid requests." If a policy deployment accidentally locks out all administrators, that definition would exclude every failure from the denominator.

Validity must rest on business need, identity, resource, and approved policy. When disputed or lacking evidence, hold as undetermined and investigate; do not force into a proper denial.

### 5.3. Retries must not alter the counting unit

Suppose a workload needs a credential. First try times out, second fails with error, third succeeds.

- If the logical request deadline is 5 seconds and the third try finishes in 4 seconds, this demand can count as good under that definition.
- If the third try finishes after 8 seconds, it is a late-completed demand.
- The first two failures remain important operational signals and should have a separate attempt-level metric.

Do not count three attempts in the denominator during one period and one logical request in another. Also do not reset the clock on every retry to turn one long wait into multiple "fast" tries.

A stable `request_id` or `journey_id` groups attempts, measures deadline from original start time, and prevents duplicate counting.

### 5.4. Numerical example

In a measurement window, credential retrieval has 20,000 valid logical requests. Disjoint outcome groups:

| Outcome | Count |
|---|---:|
| In scope, eligible, within deadline | 19,970 |
| Confirmed service error | 10 |
| Correct result returned past deadline | 12 |
| Caller-confirmed timeout failure | 8 |
| Total | 20,000 |

~~~text
Availability = 19,970 / 20,000 × 100% = 99.85%
Bad requests = 30
~~~

If the target is 99.9% for the same denominator, allowed bad requests are:

~~~text
Allowed_bad        = 20,000 × (1 − 0.999) = 20
Consumed_bad       = 30
Remaining_budget   = 20 − 30 = −10
Budget_consumption = 30 / 20 = 150%
~~~

99.85% sounds high yet misses the 99.9% SLO. Reading dashboards requires comparing against targets and budget burn, not merely admiring the number of nines.

## 6. Calculating time-based availability

### 6.1. Formula and "bad interval" criteria

For time-based measurement:

~~~text
T = total time within committed coverage schedule
D = total time service failed availability criteria

Availability_time = (T − D) / T × 100%
~~~

What matters most is defining `D`. For example, an organization may consider an interval bad when a critical journey cannot execute from representative vantage points, or when the interval's success rate drops below an agreed threshold.

Specify upfront:

- Observation interval length and probe frequency.
- Evidence threshold needed to confirm an outage.
- Start and end conditions of a bad interval.
- How missing probes or faulty vantage points are handled.
- How partial incidents affecting a subset of users or targets are recorded.

Probing once per minute does not prove the system worked during every second between checks. Measurement resolution must appear when stating precision limits.

### 6.2. Do not double-count overlapping outage intervals

In a hypothetical 30-day month, the service is measured 24/7:

~~~text
T = 30 × 24 × 60 = 43,200 minutes
~~~

Three component failure intervals affect the same journey:

| Interval | Time | Duration |
|---|---|---:|
| Broker error | 09:00–09:07 | 7 minutes |
| Vault connectivity error | 09:03–09:15 | 12 minutes |
| Another outage | 17:10–17:16 | 6 minutes |

The first two intervals overlap by 4 minutes. Total journey outage is the union of intervals, not the sum of every component reporting error:

~~~text
D = (7 + 12 − 4) + 6 = 21 minutes
Availability_time = (43,200 − 21) / 43,200 × 100%
                  ≈ 99.95139%
~~~

If the time-based SLO is 99.95%, the corresponding budget in this example is:

~~~text
Allowed_downtime = 43,200 × 0.0005 = 21.6 minutes
Remaining_budget = 21.6 − 21 = 0.6 minutes
~~~

Remaining budget is only 36 seconds in this calculation model. If tooling only has one-minute resolution, note that limitation rather than presenting 36 seconds as directly observed precision.

Also do not round percentages prematurely to mask nearly exhausted budgets. Keep raw precision for math, rounding only for display.

### 6.3. Two availability types can lead to different conclusions

A 5-minute outage during peak hours may impact thousands of requests. A 5-minute outage when few users are active may impact very few requests. Both look identical in time-based SLIs, yet differ in request-based SLIs.

Conversely, if zero traffic arrives during an hour, request-based SLIs have no denominator to conclude. Never assign 100% merely because zero errors were logged. Probes or time-based measurements provide complementary visibility.

Time-based and request-based metrics should appear together with their own definitions. Do not directly convert a request percentage into downtime minutes without a data model proving that relationship.

## 7. Missing data and demand that never reaches PAM

### 7.1. Lost logs do not mean zero errors

During an outage, the very system producing logs may stop running. If dashboards pull data solely from the failing component, the worst period can appear as "no traffic."

Combine appropriate vantage points:

- Events on the caller side or an independent ingress point.
- Outcomes from gateways or brokers.
- Vault and policy engine audits.
- Probes from vantage points representing user groups.
- Target-side evidence for journeys requiring confirmation of effective privileges.

No single source is automatically the sole truth for every case. When they conflict, reconcile using journey identifiers and timestamps.

### 7.2. Distinguishing unknown from confirmed bad

If the caller confirms a timeout, that may be a known journey failure even if server logs never arrive. If completion records are simply missing and the real outcome is unknown, the proper status is `unresolved`.

For example, suppose 1,000 valid requests are known at ingress:

~~~text
Good_confirmed = 970
Bad_confirmed  = 10
Unresolved     = 20
~~~

If all 1,000 requests were completely inventoried, bounds can be presented as:

~~~text
Lower_bound          = 970 / 1,000 = 97%
Upper_bound          = (970 + 20) / 1,000 = 99%
Outcome_completeness = (970 + 10) / 1,000 = 98%
~~~

The 97%–99% range reflects unknowns, not a statistical confidence interval. It holds only under the assumption that the 1,000 total count is complete. If requests failing before ingress went uncounted, that range cannot yet establish end-to-end availability.

An organization may predefine that outcomes unconfirmed past a reconciliation deadline conservatively count as bad. That rule must be fixed, transparent, and support revision if new evidence arrives—never applied selectively only during low-rate months.

### 7.3. Data arrival time differs from event time

Measurement windows usually bind to event time or logical request start time per contract. Late-arriving logs should not be pushed into next month merely to help this month meet its target.

For requests near window end, wait for deadlines and defined reconciliation buffers before finalizing reports. Provisional reports must carry a "provisional" label, update timestamp, and rate of undetermined outcomes.

## 8. Separating PAM-specific availability layers

### 8.1. New access issuance vs. sustaining existing access

Already-open sessions may keep running when the new-session portal fails. Similarly, a workload can keep using a still-valid credential or lease while credential issuance experiences an outage.

Measure separately at least the facets matching actual design:

| Observation layer | Question to answer |
|---|---|
| New access | Can sessions open, new credentials be fetched, or new privileges be granted? |
| Existing sessions | Do already-open sessions keep operating as committed? |
| Lease renewal | Can workloads renew leases before expiration? |
| Revocation | Are privileges or credentials due for revocation actually revoked on time? |
| Required evidence | Is mandatory evidence captured and retrievable as committed? |

An application still working with an existing credential does not prove the vault is issuing properly. Active sessions still running do not prove the system revokes privileges on time. Display these states side by side so on-call operators see accumulating risk.

### 8.2. Rotation and availability are related but not identical

Credential rotation can finish in the vault yet fail to sync properly with applications or targets. If checks stop at job status "completed," dashboards stay green while applications fail authentication.

For affected usage paths, examine post-rotation serving outcomes:

- Is the issued credential still accepted by the target?
- Can applications retrieve and use the right version?
- Did a sync error interrupt access during any interval?
- Did out-of-policy use of old credentials occur?

Successful rotation job metrics remain necessary, as process metrics. Journey availability reflects the actual outcome received by users or workloads.

### 8.3. Availability of break-glass paths

Emergency access paths must be tested and measured under their own approved procedures. They do not automatically turn a standard-path failure into success.

For example, during a 15-minute primary broker outage, two admins successfully use the emergency path. Report:

- The standard journey suffered a 15-minute disruption.
- The emergency mechanism served two needs per procedure.
- Access evidence, scope limits, and post-use cleanup occurred.
- Operational impact was mitigated via emergency procedures.

Do not erase those 15 minutes from the standard path's SLI merely because an out-of-band backup existed. If a failover design sits inside the standard service boundary and still satisfies every good criterion, end-to-end results can remain good; that boundary must be established prior to the incident.

## 9. Designing measurement sources and synthetic checks

### 9.1. Probes must go far enough to be meaningful

A probe checking only a TCP port or login page proves a tiny slice of the system. It does not prove target reachability, credential validity, or session-control status.

Maintain layered probes with clear labels:

1. Component checks, e.g., API responsiveness.
2. Journey checks inside dedicated test environments or test resources.
3. Reconciliation against aggregated, privacy-protected real access outcomes.

A PAM journey probe can authenticate with a test identity, check granted rights on a test target, open a session running a harmless check, verify readiness signals, and close and clean up created resources.

Probe permissions must be minimal and restricted to authorized test assets. Never grant broad production admin rights to a probe just to measure availability, and never run business-data-mutating commands as health checks.

### 9.2. Representing user vantage points

A probe sitting on the same network as the vault may stay green while admins in another region cannot reach the broker. When serving multiple regions or access channels, place corresponding vantage points.

You do not need a probe per individual. Pick meaningful paths: network zones, identity domains, target types, service criticality tiers, and journey types.

Probe outcomes must remain separate from real traffic. If a continuous probe generates tens of thousands of good checks, mixing them into the denominator can drown out hundreds of real user failures.

### 9.3. Protecting measurement data

Telemetry should suffice to reproduce results without turning into a leak of special privileges.

Store fields such as:

~~~text
journey_id
attempt_id
event_time
journey_type
region
target_class
eligibility_result
policy_reason_code
outcome
duration_ms
required_controls_ok
definition_version
~~~

Never put passwords, private keys, tokens, full credentials, or sensitive session contents into metric labels or availability logs. For user and target IDs, consider surrogate identifiers and investigation-need-based access controls.

`journey_id` should appear in logs or event stores for reconciliation. Do not put each unique ID into time-series metric labels because cardinality explodes rapidly. Dashboards typically aggregate over bounded dimensions like journey, region, and target class.

## 10. SLOs, error budgets, and alerting

### 10.1. Setting targets by serving impact

An SLO is an internal target tied to a defined SLI. An external customer SLA may carry different scope, windows, and exclusions. Do not share one name and treat them as identical.

Targets should derive from failure impact: critical system operations, incident response, credential-dependent applications, or routine administrative tasks.

Example of two separate targets:

| Illustrative journey | Good criteria | Illustrative SLO |
|---|---|---|
| Open production admin session | Controls active, session ready within 10 seconds post-eligibility | 99.9% logical requests |
| Fetch credential for critical workload | Right scope, valid, completed within 2 seconds | 99.95% logical requests |

Do not average these two percentages into one generic PAM SLO. If an aggregate executive metric is needed, document weights and scope while keeping per-journey figures beside it.

### 10.2. Error budget burn rate

Under the same request-based definition:

~~~text
Allowed_error_fraction  = 1 − SLO_fraction
Observed_error_fraction = Bad / Eligible_requests
Burn_rate               = Observed_error_fraction / Allowed_error_fraction
~~~

If the SLO is 99.9%, the allowed error fraction is 0.1%. In an interval experiencing 1% errors:

~~~text
Burn_rate = 1% / 0.1% = 10
~~~

This means the interval's error rate is 10 times the target's uniform budget pace. It does not prove the entire monthly budget will exhaust in a fixed time, because future traffic and error rates can shift.

Watch both short windows to catch fast-rising outages and long windows to avoid overreacting to tiny samples. For low-volume journeys, a large percentage can stem from just a few requests; display counts, impact, and probe evidence.

A failure on an ultra-critical target may still require immediate attention despite low volume. Do not let minimum sample-size thresholds suppress alerts in those situations.

### 10.3. Availability alerts differ from resource alerts

High CPU, long queues, replication errors, or near-full disks are predictive and diagnostic signals. Availability alerts should trigger on impacted serving demand or strong evidence that a journey is failing commitments.

A useful alert indicates:

- Affected journey, region, and target class.
- Good/bad counts, deadline, and calculation window.
- Budget consumption and data completeness.
- Links or evidence IDs for on-call verification.
- Remediation runbook and accountable owner.

Do not wait for monthly reports to react to active access outages. Long-term reporting and incident alerting serve different goals.

## 11. Aggregation patterns that mislead conclusions

### 11.1. High volume masking critical services

Suppose two groups in one window show:

| Group | Good requests | Valid requests | Availability |
|---|---:|---:|---:|
| Development environment | 99,900 | 100,000 | 99.9% |
| Critical production targets | 900 | 1,000 | 90% |

The overall request-weighted rate is:

~~~text
(99,900 + 900) / (100,000 + 1,000) × 100%
≈ 99.802%
~~~

The aggregate sits far above the 90% experienced by critical production targets. Always retain segmentation by criticality rather than showing only module totals.

Conversely, the arithmetic mean of both percentages is 94.95%, which also is not the request-based overall rate. Each aggregation carries a different meaning; state which method is used.

### 11.2. Planned maintenance

Planned maintenance can still cause real disruption. If an SLO contract permits excluding certain maintenance windows, publish and preserve evidence of that scope.

Transparent reporting shows all three:

- Experienced availability across total observation time.
- SLO-defined availability after approved exclusions.
- Minutes and requests impacted by exclusions.

Do not add exclusions retroactively after an incident happens to fix scores. Also do not rename an unplanned outage as "maintenance" after impact is known.

### 11.3. Node availability vs. service availability

Two nodes can report healthy while target connectivity fails, leaving the journey unavailable. One node can fail while failover works seamlessly and users stay within deadline, keeping end-to-end service healthy.

Therefore, node availability is diagnostic data; it does not replace journey availability. Multiplying component availability percentages is also insufficient to replace real measurement, especially under shared failures in networking, identity, configuration, or power.

### 11.4. RTO is not an availability rate

RTO expresses a recovery time objective in a defined scenario. Availability expresses the serving ratio within a measurement window.

A team can recover within RTO after every incident yet still miss monthly SLOs due to too many incidents. Conversely, the monthly percentage can stay high while one urgent need stays down too long. Both metrics belong together to capture frequency and impact duration.

## 12. Minimum dashboard usable for decisions

A useful PAM availability dashboard lets viewers quickly see which service is affected, severity, and data certainty.

| Display panel | Primary content |
|---|---|
| End-to-end outcomes | SLI, SLO, good/bad/eligible counts per journey |
| Segmented impact | Regions, target tiers, critical user/workload groups |
| Error budget | Allowed, consumed, remaining, and burn rate by window |
| Retention and revocation | Active sessions, new grants, renewals, privilege revocations |
| Data quality | Unknown, completeness, missing sources, last updated time |
| Component diagnostics | Relevant IdP/MFA, broker, vault, policy, network, and targets |
| Operational markers | Deploys, rotations, failovers, maintenance, and incidents |
| Definitions | SLI version, deadlines, service schedules, and exceptions |

Trend lines should carry raw counts beside percentages. "99.9% across 10 requests" and "99.9% across one million requests" convey very different information.

When data is insufficient to conclude, dashboards must show that status rather than defaulting green. Finalized reports should keep data versions or revision trails so auditors can trace back.

## 13. Operational scenario: broker fails after configuration change

A team deploys a broker configuration change. Afterward:

- The login page still opens normally.
- Vault APIs still pass health checks.
- Already-open sessions keep working.
- Many new session-open requests to one target group time out.
- Most requests in development still succeed.

If dashboards inspect only vault health checks and aggregate traffic, the incident can be underestimated. A journey-based view reveals new-access issuance to the affected target group dropped while session maintenance did not drop correspondingly.

### 13.1. Collecting impact evidence

Operations inspects:

1. Valid logical requests starting during the impact window.
2. Final outcomes and deadlines from the caller side, not only broker logs.
3. Impact across target groups and regions.
4. Timing of configuration change versus error onset.
5. Session recording status and mandatory controls during recovery attempts.
6. Undetermined requests queued for reconciliation once logs finish arriving.

A configuration change near error onset is a root-cause hypothesis, not conclusive proof. Correlate against impact scope and operations verification outcomes.

### 13.2. Verifying recovery along the exact failing journey

After applying an authorized recovery plan, do not merely check that the broker is "up." Confirm:

- New sessions open to the exact affected target tier.
- Setup time falls inside deadline.
- Approvals, entitlements, session limits, and mandatory evidence remain accurate.
- Real traffic and representative probes both confirm service recovery.
- Queued demands are handled without granting excess privileges or creating duplicate sessions.

Closing an incident and finishing metric reconciliation can happen at different times. Service recovery does not mean every request during the outage already has complete outcome data.

### 13.3. Turning measurement into improvements

If errors occur mainly post-deploy, strengthen pre-change checks and rollback gates. If errors concentrate along one network path, prioritize hardening that path. If credentials issue cleanly yet applications fail post-rotation, inspect sync chains and usage evidence.

The goal is minimizing impacted demand and outage duration while preserving privileged controls. Raising uptime by issuing long-lived rights, disabling MFA, or widening account scopes fails PAM objectives.

## 14. Practice exercises

### Exercise 1: Calculating deadline-based SLI

A session-open journey has 5,000 valid logical requests:

- 4,975 complete properly within deadline.
- 10 fail due to service errors.
- 15 reach the right target but past deadline.
- 200 additional requests were properly denied for lacking entitlement; tracked in a separate policy-decision set.

Calculate availability SLI, bad count, allowed budget if SLO is 99.5%, and determine whether the target was met.

Reference solution:

~~~text
Availability     = 4,975 / 5,000 × 100% = 99.5%
Bad              = 10 + 15 = 25
Allowed_bad      = 5,000 × 0.005 = 25
Remaining_budget = 0
~~~

The target was barely met in this window with zero budget remaining. Mixing the 200 proper denials into the serving denominator would distort the metric's meaning.

### Exercise 2: Identifying data limits

For one hour, the vault emits zero logs and the dashboard shows "0 errors, 0 requests." A probe from the admin region reports inability to reach the gateway.

Explain why 100% availability cannot be concluded. Which additional sources are needed to inventory actual demand and confirm the outage interval?

Guidance: zero requests makes request-based SLI undetermined for that source. Missing logs can be a symptom of the outage; probes prove path failure without counting total real demand. Reconcile caller side, ingress points, relevant network telemetry, and independent sources per locked boundary.

### Exercise 3: Separating journeys

The vault stops issuing new credentials for 12 minutes. Workloads holding valid credentials keep running, though some lease renewals fail.

Propose at least three separate metrics to avoid concluding "apps still run so PAM is available."

A sound design separates new credential issuance, lease renewals, and continued usability of active privileges. If revocations fall due in the same window, also track revocation outcomes rather than assuming the system succeeded.

### Exercise 4: Spotting definition shifts

Last month's SLI measured from user request submission. This month it measures from post-approval, yet the dashboard keeps the same name and claims access latency improved dramatically.

Identify the problem and how to fix reporting.

Guidance: the two months measure different boundaries. Publish definition versions, separate approval wait time from provisioning time, and compare only datasets sharing identical semantics or recompute with eligible data.

## 15. Key points to remember when using the metric

PAM availability must bind to a specific journey, demand set, and clear success criteria. Percentages hold value only when denominators reflect true valid demand and failures do not disappear due to lost logs, retries, or shifting definitions.

When evaluating service health, read end-to-end outcomes alongside critical segments, error budgets, and data completeness. Health of the vault, broker, or individual nodes helps explain results, but does not replace serving evidence.

An available PAM service enables the right human or workload to finish the right job on time with committed privileged controls intact. Good measurement provides the foundation for improving reliability while keeping privilege boundaries, access durations, and required evidence intact.
