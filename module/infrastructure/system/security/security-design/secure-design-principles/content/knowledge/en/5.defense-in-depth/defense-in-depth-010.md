# Measuring Operational Impact of Multiple Layers

## 1. Why Measure the Operational Impact of Defense in Depth?

**Defense in depth** combines multiple preventive, containment, detective, responsive, and recovery layers to protect a system. An API might simultaneously use TLS, an API Gateway, identity controls, resource authorization, request filtering, rate limiting, database least privilege, and audit logging. These layers reduce security risks, yet can also alter **latency, throughput, availability, resource consumption, false-denial rates, on-call operational toil, and cost**.

For example, checking permissions on every request is essential to stop unauthorized access. However, if each check synchronously calls a policy service in a distant network region, response times and dependency counts increase. If the policy service becomes unavailable, *fail securely* must deny sensitive operations instead of auto-allowing; thus, the system must also be designed for fault tolerance and clear user failure communication.

**Measuring operational impact of multiple layers** is the process of verifying via metrics that controls:

1. **Protect the right identified risks**: block unauthorized behavior, narrow blast radius, and support detection/recovery.
2. **Maintain legitimate functionality**: authorized users and services can still perform necessary work.
3. **Meet operational targets**: response time, throughput, availability, recovery, and operability remain within acceptable bounds.
4. **Do not cause uncontrolled cost or dependencies**: each layer has an owner, telemetry, upgrade paths, and error-handling procedures.

The purpose is **optimizing how protection measures are implemented within acceptable risk limits**. A system made faster by removing resource authorization does not count as a successful operational improvement. When a mandatory measure causes overload, change the design or execution method to uphold safety conditions while meeting service targets.

## 2. Measurement Scope: Entire Request Journey and Operational Lifecycle

Do not measure just one library or single API. Many layers sit **on the synchronous processing path**, while some operate asynchronously or appear only during faults and incidents.

```mermaid
flowchart LR
    U["Client"]
    G["Gateway / TLS / WAF"]
    A["Authentication"]
    P["Authorization"]
    S["Service logic"]
    D[("Database / KMS")]
    Q[("Audit queue")]
    M["Monitoring / SOC"]
    B[("Backup / recovery")]

    U --> G --> A --> P --> S --> D
    P -.-> Q
    S -.-> Q
    Q --> M
    D -.-> B
```

In the diagram, solid lines represent flows potentially in a request's **critical path**; dashed lines illustrate supporting tasks that can be asynchronous. The diagram is only an example: a real architecture might authenticate at the Gateway, authorize inside the service, or call KMS at startup or per record. To measure accurately, map the **real path** and determine which operations must complete before returning a response.

| Scope | What to Measure? | Why Is It Important? |
| --- | --- | --- |
| **Client to outcome** | End-to-end latency, success rate, errors by type, page load or task completion time | Reflects the experience users actually receive. |
| **At each control** | Processing time, call count, cache hits, errors/timeouts, allow/deny/challenge decisions | Pinpoints layers causing overload or wrong decisions. |
| **Infrastructure resources** | CPU, RAM, network, connections, queues, KMS call volume, log volume | Reveals cost and capacity limits. |
| **Asynchronous paths** | Queue delay, lost/duplicate events, event age, backlog size | Auditing or background jobs can lag even when APIs respond fast. |
| **During incidents** | MTTD, isolation/revocation time, MTTR, actual RTO/RPO | A security layer only matters if operable under attack. |
| **People and processes** | Alert volume, actionable alert ratio, triage time, exceptions, support tickets | Defenses can add operational toil and manual errors. |

### 2.1. Placing Trust Boundaries So Costs Are Not Missed

A request can cross Internet → Gateway, Gateway → backend, backend → IAM/KMS, backend → database, then emit events to queues and monitoring. Each boundary carries its own controls: peer authentication, authorization, encryption, input validation, or service privileges.

Measurements must pinpoint **where network hops are added**, where duplicate checks exist, where retries occur, and where one dependency outage can cascade across batches of requests. When a service is shared across multiple applications, measure impact **on downstream consumers and other customers**, not just the application under test.

## 3. Setting Security Objectives and Service Objectives Before Measuring

A finding of "40 ms added" is meaningful only if you know **40 ms on which business path, under what load, and in exchange for what protective effect**.

Start with minimum context:

- **Asset and risk scenario:** e.g., user trying to view another tenant's grades; worker using leaked token to read out-of-scope data.
- **Security objective:** safety condition to uphold, e.g., all grade reads check object and tenant permissions; when permission checks fail, deny.
- **Service-level indicator (SLI):** measurable indicators like valid request success rate, p95/p99 latency, error counts by type, detection time.
- **Service-level objective (SLO):** self-defined service threshold, e.g., 95% of valid requests complete within allowed time. All numbers in this article are examples, not universal standards.
- **Load and context:** peak hours, request types, cache hit rates, data sizes, network regions, host resources, and client/mobile ratios.
- **Non-negotiable conditions:** resource authorization, peer verification, key management policies, and sensitive-action logging requirements must remain protected per approved risk decisions.

Set **two independent criteria groups**: (1) do protection measures actually satisfy the security objective; (2) do legitimate functions satisfy operational criteria? A deployment is accepted only when satisfying both or holding a risk decision approved under organizational governance.

## 4. Metrics System to Track

### 4.1. Latency: Observing p50, p95, p99, and Business Completion Time

**Latency** is the duration from when a request starts until the result is observed at the measurement point. Record whether measured at client, load balancer, or backend, as these are not equivalent.

- **p50:** half of requests take at most this time; reflects typical experience.
- **p95:** 95% of requests take at most this time; highlights the slower request group.
- **p99:** 99% of requests take at most this time; surfaces *tail latency* caused by timeouts, queuing, dependencies, or contention.
- **Timeouts and deadlines:** requests exceeding processing limits can become errors even if average latency barely shifts.

Example measuring the same workload: p95 before adding the control layer was **180 ms**, afterward **225 ms**. Difference is **45 ms**, or **25% above baseline**. Continue measuring p99, error rates, CPU, and dependency query counts to identify root causes, rather than concluding a layer is "45 ms slow" from a single run.

**Never directly add component p95 values to derive end-to-end p95.** Percentiles measure across different request distributions; component durations can correlate, execute in parallel, or run conditionally. To get end-to-end p95, measure the full request chain directly while using tracing to explain it.

### 4.2. Throughput and Resources

**Throughput** can be measured in successful requests/second, transactions/second, or events/second; clearly note units and workload type. On identical hardware, adding TLS handshakes, JWT checks, complex policies, encryption/decryption, or audit writes can consume extra CPU, RAM, network, and dependency connections.

Related metrics include:

| Metric | Meaning | Analysis Tip |
| --- | --- | --- |
| **Successful requests/second** | Processing capacity maintaining service quality | Compare at matching load and error rates; never count blocked requests as successful business processing. |
| **CPU time/request** | Computational cost per request | Track costs of TLS, signature checks, encryption, and policy evaluation. |
| **Memory/connection usage** | Risk of resource exhaustion and connection waiting | Check connection pools, TLS session reuse, policy caches, and leaks. |
| **Queue depth/age** | Whether async processing keeps up with load | Sustained growth can signal insufficient workers or downstream errors. |
| **KMS/IdP/policy calls** | Dependency count and call overhead | Find duplicate requests, cache appropriately, cap limits and timeouts. |
| **Log/event volume** | Cost of storing, transmitting, analyzing, and processing time | Avoid logging sensitive data and excessively high label cardinality. |

**Never trade away security decision correctness just to reduce check counts.** If caching authorization results, account for role changes, permission revocations, tenants, resources, TTLs, and stale-cache consequences. Appropriate cache TTLs must derive from the threat model.

### 4.3. Availability, Errors, and New Dependencies

A synchronously invoked defense layer can introduce new failure points: identity provider, policy service, key service, certificates, network, or database policy engine. When a dependency fails, the system must **fail securely**, while lessening operational impact via timeouts, redundancy, bounded retries, and clear error UX.

Measure:

- **Availability of valid business journeys**, not merely running processes.
- Rates of **5xx, policy-driven 4xx, timeouts, connection failures, TLS handshake failures**, separating proper security blocks from errors breaking valid requests.
- Failing dependencies, recovery time, retry rates, open circuit breakers, and error propagation.
- Availability of privileged operations, normal operations, and public functions separated where sensible.

In a simple model of three serial dependencies each with **99.95%** availability, independent and all mandatory, path availability is approximately:

```text
A_end_to_end = 0.9995 × 0.9995 × 0.9995
             ≈ 0.99850075 = 99.850075%
```

This is a **mathematical illustration to grasp dependency risk**, not an exact forecast formula for real systems. Dependencies often share common failure causes, caches, redundancy, failovers, and degraded modes, so independence cannot be assumed. End-to-end availability must come from real measurements under corresponding scenarios.

### 4.4. Impact on Users and Security Decisions

A WAF, bot-defense rule, MFA, or fraud-detection system can block attacks while also slowing down or wrongly denying legitimate users. Hence measure **false positives**, **false negatives**, precision, and task completion rates.

| Concept | In Labeled Testing | Consequences to Measure |
| --- | --- | --- |
| **True positive (TP)** | Dangerous request accurately blocked/detected | Control layer addresses threat scenario. |
| **False positive (FP)** | Legitimate request wrongly blocked/flagged | Users face errors, rising support load and abandonment. |
| **False negative (FN)** | Dangerous request missed/unblocked | Residual security risk. |
| **True negative (TN)** | Legitimate request properly accepted | Normal functionality keeps working. |

With sufficiently reliable labeled test data:

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
False-positive rate = FP / (FP + TN)
```

You cannot compute true production *false negative* rates solely from blocked requests in logs: undetected attacks usually **lack ground-truth labels**. Combine attack test suites, controlled drills, incident investigation feedback, and risk assessments. Even a test suite with high detection rates does not guarantee blocking all novel techniques.

### 4.5. Human Operational Load and Cost

A detection layer consumes not only CPU but also generates alerts. Measure **alerts/day, actionable ratio, median/p95 triage time, escalations, key rotation time, exceptions, and user support tickets**.

Suppose a system emits **240 alerts/day**, yet only **12 alerts require action** after triage. The observed actionable alert ratio is **5%**. This is not automatically the detection model's precision if labeling isn't standardized, yet signals the on-call team is spending effort on noisy alerts.

Measure cost **per business unit**, such as currency/successful request, CPU-seconds/1,000 requests, GB logs/day, on-call hours/week, KMS call costs, or drill costs. Monetary figures depend on service pricing and actual traffic; never use numbers from a synthetic test environment for budget forecasts without stating assumptions.

## 5. Designing Reliable Measurements

### Step 1. Choose Representative Journeys and Establish Baseline

Select at least one read flow, one data-modifying flow, one privileged operation, and one async flow if applicable. Define **baseline** before changes, current configuration, load, cache hit ratio, worker count, environment, versions, and dependencies. If the baseline already has severe vulnerabilities, document them clearly; baseline serves only to **compare operational impact**, never as a safe design to revert to.

### Step 2. Hold Experimental Conditions Constant

Keep key variables comparable: data sizes, request patterns, read/write ratios, tenant distribution, connection regions, CPU/memory, replica counts, cache states, and traffic volume. Measure both off-peak and expected peak load; run enough iterations to understand natural variance.

Test datasets should be representative while avoiding real personal data unnecessarily. Security tests use actors/tenants created for the test environment with valid and unauthorized scenarios.

### Step 3. Measure End-to-End and Per Layer

Use **distributed tracing** to break down time along the processing path; use histograms to observe latency distributions; workload metrics for CPU, RAM, rates, and queues; and secure audits to measure authorization decisions. Avoid relying solely on one middleware's timing when users experience total completion time.

Example model of one span:

```text
request: GET /courses/{course_id}
  ├─ gateway_and_tls             8 ms
  ├─ token_verification          3 ms
  ├─ authorization_policy       14 ms
  │    └─ policy_service_call   11 ms
  ├─ business_and_db            42 ms
  └─ response_serialization      5 ms
```

Numbers above **illustrate a single request**, not benchmark results; child spans inside parent spans must not be double-counted. In practice, traces may include parallel time, waits, retries, and sampling; distinguish **elapsed time**, **CPU time**, and **time across nested spans**.

### Step 4. Add or Tune Layers Incrementally

Measure before/after adding mTLS, permission checks, network policies, rate limits, WAF controls, encryption, auditing, or new layers depending on architecture. Per-layer experiments help **isolate hypotheses**, yet never assume total impact equals the sum of individual deltas: layers can interact via caches, queues, connection pools, and load.

If evaluating causal impact, design controlled, sufficiently equivalent A/B or staged rollouts, yet **never place real users into a group missing mandatory controls** just to sample. Use test configs only in isolated environments or configurations preserving safety criteria.

### Step 5. Test Under Failure and Attack

Beyond normal traffic, measure **KMS timeouts, IdP failures, policy service overload, bad/expired certs, congested audit queues, network partitions, and spikes in blocked traffic**. Observe:

- Does any path fall back to `allow` or plaintext?
- Does the service trigger *retry storms*, exceed connection limits, or cascade errors to other dependencies?
- Can non-sensitive public functions keep operating if the auth layer is failing?
- Are alerts, logs, and accountability mechanisms sufficient to respond?
- Upon recovery, do backlogs, tokens/certs, and access permissions return to valid states?

### Step 6. Synthesize by Risk and Make Decisions

Each result must state **security objective**, config changes, test conditions, confidence, before/after figures, user impact, cost/toil, and next actions. Post-deployment measurements must be monitored to spot **configuration drift** and impact trends as traffic evolves.

## 6. Worked Example: Adding Three Layers to a Grade Score API

A `Score API` already has TLS yet needs stronger service authentication, object-level authorization, and abuse detection. The team tests three additions: mTLS between services, policy-service-based object authorization, and anti-abuse rules at the Gateway. The numbers below are **purely hypothetical learning data**, measured in an environment of matched scale and representative workload.

| Metric | Baseline | After All New Layers | Difference |
| --- | ---: | ---: | ---: |
| p50 latency | 72 ms | 85 ms | +13 ms |
| p95 latency | 180 ms | 240 ms | +60 ms (**+33.3%**) |
| p99 latency | 410 ms | 620 ms | +210 ms (**+51.2%**) |
| Max throughput meeting SLO | 900 req/s | 780 req/s | −120 req/s (**−13.3%**) |
| Operational error rate on valid requests | 0.20% | 0.35% | +0.15 **percentage points** |
| CPU time per valid request | 6.0 ms | 7.2 ms | +1.2 ms (**+20%**) |

Metrics do not use identical arithmetic: **percentage points** represent the absolute difference of percentages; going from 0.20% to 0.35% is a 75% relative increase, yet a 0.15 percentage-point difference. "Max throughput meeting SLO" does not equal total incoming requests if the system rejects or times out many requests.

Example p95 percentage change calculation:

```text
Delta p95 = 240 ms - 180 ms = 60 ms
Relative change = 60 / 180 * 100% = 33.3%
```

To explain the delta, tracing shows many requests waiting for connections to the policy service, whereas mTLS signature checks are usually smaller than connection wait times. The team should try reducing network hops, reusing connections, optimizing the policy evaluator, and scaling service capacity. **Never disable object-level authorization** to recover p95 if it is a mandatory control of the security objective.

### 6.1. Measuring Security Outcomes Simultaneously

In a labeled test set with **20,000 valid requests** and **400 simulated attack requests**, after enabling rules:

- **90/20,000 valid requests** wrongly blocked → false-positive rate on valid requests is **0.45%**.
- **380/400 simulated attack requests** detected/blocked → recall on **this test set** is **95%**.
- Precision over blocked cases in the test set is `380 / (380 + 90) ≈ 80.9%`.

These numbers allow discussing both blocking effectiveness and user impact. However, attack ratios in a synthetic test suite typically differ from live traffic; **precision measured on a test suite cannot automatically transfer to production**. Analyze the 90 false positives by client type, behavior, and rule; analyze the 20 missed attacks to improve rule quality.

### 6.2. Which Optimization Decisions to Prioritize?

Suppose business requirements cap p95 at **no more than 220 ms** at target load and the mandatory security objective is preventing cross-tenant grade access. When post-deploy numbers hit 240 ms p95, the new design **misses operational targets**, despite improved defense. Investigate the policy wait path, optimize or add capacity, and re-test under identical conditions. If still unable to meet the SLO, change the design, adjust rollout plans, or execute an authorized risk decision; never treat disabling authorization as a normal solution.

Prioritize improvements cutting overhead while preserving controls:

1. Reduce duplicate calls to the policy engine; optimize rules and data queries.
2. Reuse connections and cut handshakes where architecture permits.
3. Consider safe decision caching with cache keys containing full user, tenant, resource, action, policy version, and suitable revocation mechanisms.
4. Decouple async audits/events from the synchronous path **only while upholding requirements not to lose critical evidence**.
5. Tune WAF/rate limits based on false-positive and attack tests; never just lower alert sensitivity to make charts look prettier.
6. Add capacity and redundancy for shared dependencies.

If permissions risk being revoked while cache still permits, longer cache TTLs may lower latency yet **widen the unauthorized access window**. Decisions belong in the threat model, measuring both revocation lag and cache invalidation.

## 7. Measuring Individual Impact of Defense Layers

| Layer | Common Operational Impact | Priority Signals to Measure | What Must Be Preserved When Optimizing? |
| --- | --- | --- | --- |
| **TLS / mTLS** | Handshake CPU, cert issuance/rotation cost, connection errors on expiry | Handshake latency, reuse, certificate failures, rotation time | Peer verification and protocol policies; never skip certificate verification. |
| **WAF / anti-bot / rate limit** | Edge processing lag, false denials, support tickets | Decisions per rule, false positives, challenge completion, 429s, CPU | Abuse-blocking capability, correctness of thresholds and allowlists. |
| **Authentication / MFA** | IdP dependency, extra login steps, session errors | Login success, MFA time, token-validation latency, abandon rate | Verified identity, permissions, and strong auth for sensitive actions. |
| **Authorization** | Policy evaluation, external calls, cache and invalidation | p95/p99 policy span, rightful denies, false denies, errors/timeouts, revocation lag | Resource/tenant authorization and fail securely. |
| **Network segmentation** | Opening connection flows, debugging blocked calls, config complexity | Denied connections by path, service reachability, error detection time | Need-based network paths; never open entire network as a quick fix. |
| **Encryption and KMS** | CPU, KMS call latency, quota limits, rotation | Encrypt/decrypt rate, KMS latency, denied calls, key rotation/recovery | Key management and privilege separation; never store plaintext keys in source. |
| **Audit logging / SIEM** | Log volume, network/queue load, analysis cost, alert noise | Event loss, queue age, storage cost, actionable alerts, triage time | Evidence of critical events and protection of sensitive data inside logs. |
| **Backups / immutable data** | Storage cost, backup/restore duration, operational permissions | Backup success, restore verification, RTO/RPO, retained volume | Recoverability and tamper/delete protection matching risk. |
| **Runtime isolation** | App compatibility issues, config effort, occasional overhead | Permission errors, workload performance, exceptions, remaining privileges | Never auto-enable privileged/root or unneeded host mounts. |

**Measure effectiveness under your system's conditions**: there is no fixed overhead figure across all applications. For instance, TLS may be negligible in long-lived requests yet dominate short transactions performing constant fresh handshakes.

## 8. Designing Observability Without Creating New Vulnerabilities

Telemetry is essential for measuring operational impact, yet traces, logs, and metrics can also leak accounts, tokens, personal data, or infrastructure details.

A signal set should include:

```text
http_requests_total{route,method,status_class}
http_request_duration_seconds_bucket{route,method}
security_decisions_total{control,decision,reason_class}
security_control_duration_seconds_bucket{control}
security_dependency_errors_total{control,error_class}
security_alerts_total{detector,severity,status}
security_event_queue_age_seconds
security_certificate_expiry_seconds
```

These are Prometheus-style metric name examples, **not a mandatory schema**. Precisely define `allowed`, `denied`, `challenge`, `error`, and avoid high-cardinality labels like raw `user_id`, tokens, `email`, `file_id`, or URLs carrying personal data; such labels both explode cardinality and risk information disclosure.

To trace a request, use a secret-free **correlation ID**, propagate it across components, and include it in controlled audits. Spans should show which layer waited on a dependency or timed out, while **never logging access tokens, passwords, secret keys, full sensitive payloads, or authorization headers**. Access rights and retention periods for telemetry must also be clear.

You can combine:

- **Metrics** for trends, rates, and alerting.
- **Tracing** for timing breakdowns of sampled requests.
- **Audit logs** for security actions and forensic evidence.
- **Synthetic checks** for valid functional flows, unauthorized flows, and certificate/key status.
- **Runbooks/drills** for human responsiveness to alerts and dependency outages.

If trace sampling captures only successful requests, p99 latency and authorization error metrics can be misjudged. Sampling design must consider retaining sufficient error signals and rare cases; dashboard metrics must state the measurement sample.

## 9. Testing Fault Scenarios and Interactions Across Layers

A control may perform well normally yet cascade outages when a shared dependency fails. Therefore, design **controlled failure injection** experiments with safe boundaries, owners, and stop criteria.

### 9.1. Scenarios to Consider

| Scenario | Questions to Measure | Safety Condition to Preserve |
| --- | --- | --- |
| **Policy service timeout** | Valid request errors, retries, queues, recovery speed? | Sensitive requests must not flip to allow. |
| **KMS unavailable** | Failure rate of decryption requests, backlog, and recoverability? | Never use hardcoded keys or plaintext fallbacks. |
| **IdP/certificate expired** | Which features are affected, failover and alerting capability? | Never accept invalid tokens/certs. |
| **WAF false-positive spike** | Failed valid transaction rate, affected traffic sources? | Fix rules based on evidence; never open entire ingress. |
| **Audit pipeline congested** | Event loss or lag, latency impact, buffering limits? | Comply with defined critical-event recording requirements. |
| **Network policy change** | Which valid connections blocked, incident resolution time? | Network scope stays restricted; controlled config rollback. |
| **Load-inducing attack** | CPU, queues, valid request success rate, isolation capability? | Never sacrifice permission and data checks to absorb load. |

**Fail closed** can lower availability of a sensitive operation when a security dependency stops working. This is an impact to measure and mitigate via redundancy, sensible timeouts, failover, notification mechanisms, and prioritizing low-risk flows. Returning `200 OK` by dropping permission verification never counts as a valid availability improvement.

### 9.2. Avoiding Fault-Amplification Loops

For example, three layers each retrying a failed KMS call 3 times per layer can generate up to **27 calls** on one request path under nested retries. The result overloads KMS further and stretches timeouts. Set **end-to-end deadlines**, bounded retries with backoff/jitter, standardize where retries happen, and monitor duplicate query rates.

The number 27 is simply a `3 × 3 × 3` model, not a claim every system behaves identically. Tracing must inspect actual retry paths and operation idempotency before applying retry mechanisms.

## 10. From Metrics to Architectural Decisions

When reviewing a new layer, use one decision table covering both security and operations:

| Field | Example Question |
| --- | --- |
| **Asset and threat** | Which data does the layer protect against which access type or incident? |
| **Mandatory safety condition** | If the layer fails, where are unauthorized requests still blocked? |
| **Components and owner** | Who configures, measures, investigates, and revokes exceptions? |
| **Baseline and test load** | Measured in which environment, version, request volume, and dataset? |
| **Security effectiveness** | Which attack cases blocked; what evidence exists for false positives/negatives? |
| **User impact** | p95/p99, valid requests wrongly blocked, business completion time? |
| **Operational impact** | CPU, storage/logs, dependencies, alerts, on-call hours, recovery? |
| **Common failure modes** | Do two layers depend on one service, credential, or flawed policy? |
| **Improvement measures** | Can network hops be reduced, rules tuned, permissions narrowed, or capacity scaled? |
| **Residual risk** | What remains unblocked and who holds authority to accept it? |

### 10.1. Sample Acceptance Criteria

Example set by an organization (illustrative only):

- **Security gate:** unauthorized cross-tenant access denied in all defined cases; policy errors never yield allow; logs contain no secrets.
- **Service gate:** valid request p95 does not exceed 220 ms at target load; p99 and error rates reported; no retry storms on policy service timeout.
- **Usability gate:** valid requests wrongly denied by anti-abuse rules stay below product-approved threshold.
- **Operations gate:** critical alerts have owners and runbooks; credential revocation and recovery drills prove functional.
- **Evidence gate:** test results, dashboards, configs, and review records satisfying the threat model exist.

Thresholds must reflect business nature and risk level; there is no universal "220 ms" or "0.1% false-positive" rule for every service. If a gate fails, state the root cause and remediation action. Never use pretty aggregate numbers to mask a critical security path still permitting unauthorized access.

## 11. Hands-on Practice: Evaluating Multiple Layers for a Document Download System

A learning platform has `Document Gateway`, `Document API`, `Authorization Service`, `Document Store`, and `Audit Collector`. The team is adding object-level authorization, rate limiting, per-request auditing, and network segmentation to block unauthorized or abnormally bulk document downloads.

Hypothetical measurement data on identical machine specs, request types, and test loads:

| Metric | Before Additions | After Additions |
| --- | ---: | ---: |
| p95 latency | 210 ms | 260 ms |
| p99 latency | 540 ms | 810 ms |
| SLO-compliant throughput | 800 req/s | 690 req/s |
| Operational error rate on valid requests | 0.25% | 0.40% |
| Valid requests wrongly denied out of 10,000 | 0 | 45 |
| Simulated attacks blocked out of 200 | 70 | 190 |
| Alerts/day | 6 | 30 |
| Actionable alerts/day | 3 | 6 |

**Tasks:**

1. Compute absolute and relative deltas for p95, p99, throughput, and error rate.
2. Compute false-denial rate of valid requests and attack-blocking rate **in the test set**.
3. Compare before/after actionable alert ratios; explain why a lower ratio does not suffice to conclude detection got worse.
4. Propose telemetry at two trust boundaries: Gateway → Document API and Document API → Authorization Service.
5. Write one failure test when Authorization Service is unresponsive and one negative test for cross-tenant document access.
6. If the security objective requires per-object authorization, propose optimizations to regain the SLO without dropping that control.

### Suggested Answers and Reasoning

- **p95:** rose `260 - 210 = 50 ms`, or `50/210 ≈ 23.8%`.
- **p99:** rose `810 - 540 = 270 ms`, or `270/540 = 50%`.
- **Throughput:** dropped `800 - 690 = 110 req/s`, or `110/800 = 13.75%`.
- **Error rate:** rose `0.40% - 0.25% = 0.15 percentage points` (60% relative increase).
- **False denials in valid set:** `45/10,000 = 0.45%`.
- **Attack-blocking rate on test set:** before `70/200 = 35%`; after `190/200 = 95%`. Do not extrapolate immediately to all real-world attack techniques.
- **Actionable alerts:** before `3/6 = 50%`, after `6/30 = 20%`. Inspect content, severity, newly detected capabilities, and triage time; the new system catches more actionable events even though the actionable ratio fell.

**Telemetry:** at Gateway measure TLS/WAF/rate-limit decisions, 429s, and end-to-end latency; at API → Authorization Service measure policy evaluation, timeouts, cache hits, verified permissions/tenant, and allow/deny decisions without personal data or tokens. **Failure test:** when policy service times out, sensitive document downloads must deny or return a controlled error with no default `allow`. **Negative test:** a tenant A user requesting tenant B's `file_id` must be denied even when authenticated.

To optimize, analyze traces and connection pools first; reduce duplicate policy calls, scale dependency capacity, choose proper check placement to avoid transferring unneeded data, optimize policy evaluation, and design caches per revocation and risk requirements. Re-run positive/negative/failure tests after every change.

## 12. Pre-Deployment Operational Impact Measurement Checklist

- [ ] Clear threat scenarios, assets, and security objectives exist for each control layer.
- [ ] Synchronous paths, asynchronous paths, and trust boundaries are classified by real data flows.
- [ ] Baseline exists under matching load, version, infrastructure, and representative data sensitivity.
- [ ] Measured end-to-end p50, p95, p99, error rate, throughput, CPU/RAM, and queues by request type.
- [ ] Dedicated metrics/tracing exist for layers introducing network hops, policy waits, KMS, TLS handshakes, or retries.
- [ ] Tested false positives on valid requests and blocking effectiveness on labeled attack scenarios.
- [ ] Have metrics on actionable alerts, triage time, grant/revocation operations, and operational cost.
- [ ] Tested failures in IdP/KMS/policy service/log pipeline; failure handling remains secure.
- [ ] Evaluated shared dependencies, retry storms, stale caches, and system-wide timeout impacts.
- [ ] Telemetry never logs tokens, secrets, unneeded personal payloads, or high-cardinality labels.
- [ ] Separate security and operational acceptance criteria exist, with owners and remediation actions for unmet targets.
- [ ] Rollout plan, post-deployment monitoring, drift checks, and re-evaluation triggers when load or architecture changes exist.

**Expected outcome:** every decision to add a defense layer carries **evidence of reduced risk**, **metrics on impact to legitimate operations**, and **plans to control failures/costs**. Measurement thinking helps select genuinely valuable complementary defense layers, preserve least privilege and secure defaults, and keep the service operable and recoverable when one component stops working.
