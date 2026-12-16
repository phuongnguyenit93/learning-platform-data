# Measuring Outcomes at User-Observed Points

A system can report low CPU, all processes running, and all internal health checks green, while users still cannot log in, wait too long, or fail to complete transactions. Therefore, reliability testing needs to measure outcomes at the point where users actually consume the service. Infrastructure metrics and component states help explain root causes; they do not replace evidence that users completed what they needed to do.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO targets, long-running tests, fault injection, failover, and post-incident recovery capability. The focus is on selecting appropriate measurement points, defining successful requests or business journeys, measuring latency and availability from the user's perspective, combining synthetic data with real user observation, and collecting reconcilable evidence across normal and failure scenarios.

## 1. Why Measure at User-Observed Points?

Users evaluate a service by its final outcome: does the page render, does the operation finish, is the data accurate, and how long do they have to wait? What happens inside the system only matters when tied back to that experience.

For example, an API might return HTTP 200 in 50 ms while the response body reports that the transaction failed. A health check endpoint might respond normally while the order creation endpoint times out because the database ran out of connections. An application might accept requests successfully while background processing messages remain stuck for hours, leaving users without confirmation. If you only measure server status or HTTP response codes, these issues can be missed.

Measuring at user-observed points helps answer:

- Can users access critical functions?
- Do requests complete with the correct business outcome?
- How long is it from when the user initiates an action until they receive a useful result?
- Does an error affect all users, a specific region, a device type, or a single tenant?
- During degradation or failover, how long is the experience disrupted and when does it recover?
- Once the service works again, are data and transaction states accurate?

This measurement point typically sits at the client, browser, mobile app, public API, or a user-simulating probe. Combine those measurements with server-side metrics, logs, and traces to navigate from symptoms to root causes.

## 2. Defining the Measurement Unit: Request, Operation, or Business Journey

Not every request represents a user outcome. One screen might call multiple APIs; one transaction might traverse multiple services; an asynchronous API might only acknowledge receipt and process later. Before creating SLIs, identify the unit the user intends to complete.

### 2.1. Single Request

For a simple action such as looking up a profile or listing items, you can measure the ratio of valid requests completing successfully and latency from when the client starts sending until it receives a useful response.

A request counted as successful must satisfy defined criteria, for example:

- Valid request processed according to the API contract.
- Response has valid structure and content, not merely a successful HTTP status code.
- Completion time falls within the latency SLI threshold if the SLI enforces a time limit.
- No functional errors hidden inside the payload or returned status.

If a user sends invalid data, a contract-compliant rejection can be a successful outcome for input validation. Clearly distinguish invalid requests from valid requests rejected by the system due to overload, dependency errors, or broken permissions. Do not strip system errors from the denominator just to make the success rate look better.

### 2.2. Business Operation

An operation may involve multiple requests, yet the user only cares about the final outcome. For example, a “Save profile” button might call validation, file upload, data update, and screen refresh APIs. The operation should only be counted as complete when the state is saved accurately and the user receives appropriate confirmation.

Measure time from the user-triggered start event to the meaningful completion event. If a step fails and the user must retry, record the attempt, total elapsed time, and final outcome according to SLI rules.

### 2.3. Multi-Step Business Journey

For flows such as checkout, registration, or payment, measure the ratio of users completing the entire critical journey. Individual steps might each have high success rates while the probability of completing the whole journey is lower due to cumulative failures or user abandonment.

Example checkout journey:

```mermaid
flowchart TD
    A[User starts checkout] --> B[Confirm address]
    B --> C[Select payment method]
    C --> D[Submit order request]
    D --> E[Receive valid order confirmation]
    E --> F[Journey completed]
```

An SLI can measure the ratio of validly started journeys that end with a valid order confirmation within the time limit. Specify how to handle users voluntarily leaving the flow, session expirations, cancelled requests, and system errors. Do not automatically treat every incomplete journey as a system error if the user changed their mind; conversely, do not exclude abandonments caused by frozen pages or excessive latency without analysis.

## 3. Defining SLIs from the User Perspective

An **SLI (Service Level Indicator)** is a quantitative measure reflecting an aspect of service quality that users care about. A good SLI has a clear definition, repeatable measurement, and direct tie to service consumption outcomes.

Common SLIs:

| Aspect | User-Point SLI | Question |
|---|---|---|
| Availability | Ratio of valid requests or operations completing successfully | Can users use the feature when needed? |
| Latency | Ratio of operations completing under threshold; p50/p95/p99 | How long must users wait? |
| Correctness | Ratio of results matching business expectations | Is the returned result accurate? |
| Journey completion | Ratio of critical journeys completed | Do users accomplish the end-to-end task? |
| Freshness | Delay from data change until users observe it | Do users see sufficiently up-to-date data? |
| Recovery | Time from when users are impacted until operations succeed again | How fast is the experience restored? |

Not every service needs every SLI. Select indicators matching functionality, commitments, and business impact. For example, a lookup API may focus on availability, latency, and freshness; a payment service additionally needs correctness, transaction uniqueness, and reconcilability.

### 3.1. Request-Based Availability

A common formula is:

\[
Availability_{request} = \frac{\text{Number of valid requests completed successfully}}{\text{Total number of valid requests attempted}} \times 100\%
\]

The denominator must include valid requests attempted by users, including timed-out requests, server errors, or rejections due to overload. Separately define exclusions such as malformed client requests, out-of-scope bots, or operations cancelled by the user before sending.

For example, in a measurement window with 100,000 valid requests, 99,920 complete per criteria. Request-based availability is 99.92%. If the remaining 80 requests timed out or returned system errors, they must count as failures even if servers report healthy.

Request-based availability differs from time-based availability. A service can process huge volumes of successful requests yet suffer a short outage that severely disrupts users during that window. Choose the measurement matching your commitment, and track both when needed.

### 3.2. Time-Based Availability

For time-based measurement, define when the service is considered available at the observation point. One formulation is:

\[
Availability_{time} = \frac{\text{Time meeting availability criteria}}{\text{Total time in measurement window}} \times 100\%
\]

For example, a probe tests the login journey every minute. Each interval is classified per defined success criteria. Document measurement resolution, handling of missed probes, failures of the probe itself, and interval spacing. A once-per-minute probe cannot pinpoint the exact second an outage starts or ends; sampling error must be understood when reporting.

If there is no user traffic during an interval, a request-based SLI has no samples to evaluate. Synthetic probes provide continuous signals, but probe results must be kept distinct from real user results.

### 3.3. Client-Side Latency

User-perceived latency can comprise multiple components:

- DNS lookup and connection establishment time.
- TCP/TLS handshake or equivalent secure connection setup.
- Network latency between client and service ingress.
- Wait time at gateways, load balancers, queues, and pools.
- Server-side and dependency processing time.
- Response transmission and payload download time to the client.
- Parse, render, and UI update time when measuring browser/app operations.
- Retry time or wait time for the user to re-attempt the action.

Thus, low server-side processing time does not guarantee low user-perceived latency. To measure accurately, choose start and end markers at the client. For example, page load operations can be measured from navigation start until critical content renders and becomes interactive, rather than only measuring the first API return time.

### 3.4. Correctness and Useful Outcomes

HTTP 200, 201, or 202 alone does not prove an operation succeeded in business terms. A response can carry a failure status, stale data, or an invalid transaction ID. A correctness SLI must verify outcomes against the business contract.

For example, an order creation operation might require:

- The user receives a valid order ID.
- The order exists in an appropriate state.
- Total amount and line items are accurate.
- Duplicate transactions are not created on request retries.
- If the API only returns `202 Accepted`, the final completion state must be reached within a defined deadline.

For asynchronous flows, maintain at least two measures: the ratio of requests accepted properly and the ratio of final jobs completing accurately within deadline. Measuring only accepted responses can hide stuck messages.

## 4. Measuring Latency via Percentiles and Distributions

Averages can hide a subset of users experiencing very long waits. Therefore, inspect latency distributions and percentiles.

- **p50:** half of measurements have latency at or below this value; represents the distribution midpoint.
- **p95:** 95% of measurements do not exceed this value; helps observe the slower tail of requests.
- **p99:** 99% of measurements do not exceed this value; more sensitive to tail latency, though it requires enough samples to interpret.
- **Max:** largest observed value; useful for finding extreme outliers but easily skewed by a single anomalous sample.

For instance, p50 is 120 ms while p99 is 4 seconds. Most users see fast responses, yet a small group suffers very slow experiences. Reporting only the mean or p50 overlooks tail distribution problems.

### 4.1. Avoiding Incorrect Percentile Aggregation

You cannot average p95 values across multiple servers or regions and treat that as system-wide p95. Percentiles are not additive like sums or means. Aggregate proper histograms or compute percentiles from properly merged sample sets, and inspect groups that behave differently.

Break down latency by:

- Endpoint or business journey.
- Geographic region and network type if reliable data exists.
- Device type, app version, or browser.
- Tenant or user cohort using safe classifications.
- Success/failure outcome and cache state.

Avoid high-cardinality labels like user ID, request ID, or email. Those values belong in controlled logs/traces rather than aggregated metric labels.

### 4.2. Choosing Meaningful Latency Thresholds

Thresholds should tie to user experience or functional contracts. For example, if 95% of search actions must finish under 500 ms, the SLI can measure the ratio of valid actions meeting that threshold. A p95 under 500 ms expresses the same target provided the window, scope, and sampling are explicit.

For multi-step journeys, measure both per-step latency and end-to-end duration. One slow step can trigger user drop-off; several slightly slow steps combined can also push the overall journey over threshold.

## 5. Selecting Measurement Points and Observation Methods

No single measurement source covers every aspect. Combine synthetic monitoring, Real User Monitoring (RUM), API checks, and server-side telemetry.

### 5.1. Synthetic Monitoring

Synthetic monitoring uses scheduled automated probes or scripts to simulate user actions. Probes can run from one or more vantage points executing journeys such as logging in with test accounts, searching, reading data, or creating cleanable test transactions.

Advantages:

- Can run even when no real users are active.
- Consistent schedule, data, and outcomes for comparison.
- Tests critical journeys end-to-end.
- Useful for detecting issues before user reports arrive.

Limitations:

- Probes do not represent all user devices, networks, or behaviors.
- Test accounts, test data, and probe network paths may differ from real traffic.
- Probes themselves can fail; monitor the health and latency of the measurement system itself.
- Probes creating real transactions or side effects require isolation and safe data cleanup.

Run probes from multiple appropriate vantage points with controlled frequency, distinguishing single-point failures from service-wide outages. Do not treat a single probe as conclusive proof for all users.

### 5.2. Real User Monitoring (RUM)

RUM collects signals from actual usage sessions in browsers or apps, such as page load time, JavaScript errors, API timing, client version, connection type, and operation outcomes.

RUM reveals differences across devices, networks, regions, app versions, and interaction patterns. It can uncover issues affecting a specific client cohort or carrier that synthetic probes do not simulate.

RUM also has limitations: it only observes users who reach the point of sending telemetry; users unable to load the app cannot emit events. Sampling, telemetry blockers, offline mode, privacy controls, and SDK versions can create data gaps. Combine RUM with synthetic probes and server-side signals.

Collect RUM data under data-minimization principles. Do not capture form contents, tokens, passwords, payment details, or sensitive personal data in metrics, logs, or traces. Use random session IDs or time-bounded correlation IDs when linking events, and comply with data protection policies.

### 5.3. External API Checks

Black-box API probes invoke public endpoints according to the user contract and verify status, schema, body content, access controls, latency, and expected side effects. This checks APIs without relying on internal state inspection.

For write APIs, use dedicated test accounts and data, idempotency keys, namespaces, and cleanup procedures. Sending requests without reconciling data afterward can miss duplicate creation or data loss.

### 5.4. Server-Side Telemetry for Explanation

Server-side metrics, logs, and traces pinpoint root causes when user-facing SLIs degrade. For example, higher client p99 might relate to DNS, gateway queues, database pools, slow dependencies, or network retransmissions. Traces split time across spans; logs give event detail; metrics reveal trends and scope.

Do not substitute an internal metric for a user SLI. Link telemetry to requests or journeys via trace context/correlation IDs, while avoiding private IDs in metric labels.

## 6. Designing SLIs/SLOs and Error Budgets

An **SLO (Service Level Objective)** is a quantitative target for an SLI over a time window. An SLO must specify functional scope, request types, user cohort, calculation method, and measurement window.

Examples:

- 99.9% of valid lookup requests complete successfully over a 28-day window.
- 95% of search actions finish under 500 ms over a 7-day window.
- 99.5% of order creation journeys complete accurately within 30 seconds, excluding cases where users voluntarily cancel before final submission.

These figures are examples only. Actual SLOs must reflect business requirements and usage data.

### 6.1. Error Budget

The error budget is the amount of failure or non-compliance permitted by the SLO within the measurement window. If a request success SLO is 99.9%, the failure budget is 0.1% of valid requests in that window. If a time-based availability SLO is 99.9% over 30 days, the unavailability budget is approximately 43.2 minutes.

Do not mix request-based budgets with time-based budgets. A service can consume little request budget yet experience an outage window that severely disrupts users; the two SLIs measure different perspectives.

### 6.2. Choosing SLOs for Core Functions

Do not force a single SLO across every endpoint when criticality and experience characteristics differ. Payment, authentication, or order creation functions may require stricter correctness and availability SLOs than a retryable reporting job.

When a journey depends on multiple services, measure an end-to-end user-point SLI alongside component SLIs for diagnostics. Do not mechanically add or multiply component SLOs without accounting for dependencies, correlated failures, retries, caching, and fallbacks.

## 7. Measuring Asynchronous Operations and Final States

Many APIs return fast with `202 Accepted` because work is queued for later processing. From the user's perspective, having a request accepted does not mean the work is done.

Measure separately:

1. **Acceptance SLI:** ratio of valid requests accepted with proper acknowledgment.
2. **Completion SLI:** ratio of jobs completing accurately within the business deadline.
3. **Freshness/queue SLI:** oldest message age, queue wait time, or delay from acceptance until output appears.

For example, a user triggers a report export and receives `202 Accepted`. The system might satisfy the acceptance SLI, yet if the report is not generated within 10 minutes, the completion SLI fails. Measure from request submission until a valid file is downloadable, not just API response time.

For notifications, emails, or webhooks, define the appropriate completion milestone. “Enqueued”, “consumer processed”, “provider accepted”, and “recipient received” are distinct milestones. Use only observable milestones aligned with the service commitment; do not claim to know a recipient read a message if the system lacks that evidence.

## 8. Measuring Outcomes in Fault Injection and Failover Tests

When injecting controlled faults, keep the user perspective as the primary axis. You need to know when users start seeing impact, which operations fail, when service recovers, and whether final data is accurate.

A scenario can record these milestones:

- \(t_0\): time when fault injection starts or failure is triggered.
- \(t_i\): time when the first probe or client observes impact.
- \(t_f\): time when failover/switchover starts or completes as defined.
- \(t_r\): time when user operations stably meet success criteria again.
- \(t_c\): time when backlogs and data state converge within the defined deadline.

From these, you can distinguish detection time, switchover time, experience recovery time, and backlog completion time. Explicitly define which milestone serves as RTO per organizational commitment. Do not assume the moment a process turns green is when users have recovered.

### 8.1. Continuous Probing and Event Marking

Run synthetic probes at an appropriate cadence before, during, and after fault injection. Record request ID, start/end timestamps, probe location, operation type, outcome, and latency. If probes create data, use dedicated markers to locate and reconcile them post-test.

Do not record only the first failed probe. Retain the continuous sample series to detect prolonged errors, flapping, or unstable recovery. A single successful probe after failover does not prove stability; require stability criteria over a predefined duration or sample count.

### 8.2. Differentiating Impact by User Cohort

In RUM or multi-region synthetic probes, segment results by region, device, client version, and business flow. An issue may impact only users on one network region or an older app version. System-wide averages can mask affected cohorts.

Segment only by necessary and safe attributes. Avoid direct personal identifiers; grouping by broad region, device class, or version is often sufficient to expose failure patterns.

### 8.3. Reconciling Outcomes After Failover

Once requests succeed again, inspect data and side effects. Compare transaction markers, idempotency keys, order/payment references, or business IDs between client logs and recovered data. Look for lost, duplicated, mis-stated, or incomplete transactions.

A service can satisfy an availability SLI after failover while still violating correctness if confirmed transactions were lost. Therefore, user-facing success must be paired with correctness and RPO checks.

## 9. Time Synchronization and Evidence Correlation

To measure end-to-end duration and reconstruct event sequences, components need comparable timestamps. Clock skew across clients, gateways, services, and databases can make traces look as if an event happened before a request started or distort RTO/RPO calculations.

Recommended practices:

- Synchronize server and test environment clocks using the organization's standard time service.
- Use timestamps with explicit timezones, recording accuracy and time source.
- Distinguish wall-clock timestamps from durations measured via monotonic clocks within the same process.
- Propagate trace context or correlation IDs across gateways and involved services.
- Record client start/end timestamps alongside server spans.
- Document clock uncertainty or telemetry gaps when verification is impossible.

An end-to-end trace shows how long a request spent in DNS, gateway, service, database, and dependencies. However, sampled traces or traces missing spans should not be treated as complete evidence for all requests. Use aggregated metrics for SLIs and traces/logs to investigate representative samples or failure cases.

## 10. Example: Measuring an Order Placement Journey from the User Side

Suppose an e-commerce platform has a journey: open checkout, confirm address, select payment, submit order, and receive confirmation. The service owner sets illustrative targets:

| SLI | Illustrative Target | Measurement Method |
|---|---|---|
| Journey completion | 99.5% of valid checkout journeys complete accurately | Ratio of validly started sessions receiving valid order confirmation |
| Latency | 95% of order submissions complete under 2 seconds | Measured from user trigger until useful result arrives |
| Correctness | Zero duplicate orders per idempotency key | Reconcile markers, order IDs, and retry requests |
| Async completion | 99% of confirmation events processed within 30 seconds | Measured from event acceptance until final state appears |

Targets are illustrative; projects must approve appropriate thresholds.

Synthetic probes run the journey with test accounts from multiple vantage points. RUM captures action durations and client errors from real user sessions without collecting payment details or sensitive content. Server-side traces link requests across gateway, order service, payment service, and database.

In a test simulating primary database disconnect, probes record order submission starting at 10:00:00 and stably succeeding only at 10:00:24. During that window, requests timed out and one retry occurred. Server-side traces show replica promotion finished before probes succeeded, yet transaction markers reveal one request confirmed prior to the fault is missing from post-switchover data. This shows experience recovered after 24 seconds, but correctness and RPO failed. The test cannot be reported as passing merely because the checkout page works again.

In another scenario, the order creation API returns `202 Accepted` in 100 ms, yet confirmation appears only after 90 seconds against a 30-second business deadline. Acceptance latency is good, but the completion SLI fails. This demonstrates why final outcomes must be measured at user-observed points.

## 11. Common Mistakes

- **Using internal health checks as availability SLIs:** green health checks do not prove users can complete functions.
- **Treating HTTP 2xx as business success:** responses may report payload errors, stale data, or merely job acceptance.
- **Measuring only server processing time:** omits DNS, connection, network, retries, payload transfer, and client rendering.
- **Reporting only average latency:** hides slow tail request cohorts.
- **Averaging per-machine percentiles:** yields an invalid system-wide percentile.
- **Relying solely on synthetic or solely on RUM:** each method has blind spots; combine appropriately.
- **Failing to distinguish acceptance from completion:** an accepted message does not mean business work finished.
- **Not measuring end-to-end journeys:** individual APIs may work while the full sequence fails.
- **Excluding overload rejections from denominators:** artificially inflates success rates.
- **Not synchronizing clocks or correlating traces:** makes event ordering and recovery timing hard to determine.
- **Checking only availability after failover:** misses lost, duplicated, or mis-stated transactions.
- **Collecting excessive client data:** raises cost and privacy risk without improving required measurements.

## 12. Process for Building User-Point Measurements

1. **Select critical journeys:** identify what users need to accomplish and which steps are in scope.
2. **Define success:** specify accurate business outcomes, final states, deadlines, and exclusions.
3. **Choose SLIs:** select appropriate availability, latency, correctness, completion, or freshness indicators.
4. **Define denominator and window:** specify valid requests, how to classify client cancellations, system errors, probe errors, and missing data.
5. **Select measurement points:** client/RUM, synthetic probes, black-box API checks, and server-side telemetry.
6. **Establish correlation:** clock synchronization, trace context, request/transaction markers, and oracle sources.
7. **Measure baseline:** capture latency distribution, completion ratio, client errors, business outcomes, and user cohorts.
8. **Run failure scenarios:** dependency fault, overload, failover, or restore while continuing to observe experience.
9. **Reconcile and conclude:** compare SLI/SLO, verify data, determine recovery time, and document evidence limits.

Overall flow:

```mermaid
flowchart TD
    A[Select user journey] --> B[Define valid outcome and deadline]
    B --> C[Design SLIs and denominators]
    C --> D[Instrument client, probes, and server]
    D --> E[Measure baseline and experience distribution]
    E --> F[Run fault injection or failover]
    F --> G[Measure impact and recovery time]
    G --> H[Reconcile data and compare SLOs]
    H --> I[Archive evidence and conclusion limits]
```

## 13. Completion and Reporting Criteria

An auditable user-facing measurement must record:

- Measured journey or operation, target user cohort, and functional scope.
- Definition of success, valid requests, failures, and exclusions.
- SLI formulas, denominators, measurement windows, latency thresholds, and reported percentiles.
- Measurement sources: synthetic, RUM, black-box API, client instrumentation, or server telemetry.
- Probe locations, client versions, device/region cohorts, and sampling rates if applicable.
- Timestamps, correlation IDs/trace context, and clock synchronization quality.
- Baseline results, during-fault results, recovery time, and business reconciliation results.
- Target SLOs, consumed error budget, and untested limitations.
- User data protection measures and telemetry retention period.

Before concluding, verify that measurement points actually sit on the user traffic path, include system errors, validate business semantics of responses, and reconcile final outcomes. If probes omit a region, RUM is sampled, or part of a journey runs via a sandbox, document those limitations explicitly.

Measuring outcomes at user-observed points connects reliability goals to real experience. By combining clear SLIs, end-to-end measurement, synthetic monitoring, RUM, correlated telemetry, and data correctness checks, teams can prove users could use features, know how long they waited, and pinpoint when experience recovered after an incident.
