# Defining Correct Business Outcomes and Required Service Levels

## Learning Objectives

After this lesson, learners can:

- Distinguish business outcomes, business correctness, and service-level quality objectives.
- Translate user and organizational expectations into verifiable acceptance conditions.
- Explain SLIs, SLOs, and SLAs; select appropriate metrics to describe service levels.
- Define thresholds, measurement scope, time windows, and load conditions for a quality objective.
- Design testing activities and collect evidence to evaluate both business correctness and service levels.

## 1. Quality Objectives Answer Two Questions

Within the scope of **VALIDATION_TESTING_STRATEGY**, defining quality objectives helps the team know what outcome the product must produce and at what quality level it must maintain that outcome during use. A feature might return a successful response yet still execute the business logic wrong; a feature might produce correct results in a test environment yet become too slow or unstable when many users access it simultaneously.

Therefore, two groups of objectives must be defined concurrently:

1. **Correct business outcomes**: the system executes rules accurately, transitions states validly, preserves data, and produces the outcome expected by users or the organization.
2. **Required service levels**: the system delivers outcomes with agreed speed, availability, throughput, reliability, and quality attributes under defined usage conditions.

These two groups are closely linked but do not replace each other. An order may have its total calculated accurately, yet the buyer waits too long to receive confirmation. Conversely, an API may respond in a few hundred milliseconds while recording the wrong item quantity or creating two orders for one purchase. Quality evaluation needs to verify both **doing the right thing** and **meeting the right level**.

### Distinguishing Outputs, Outcomes, and Quality Objectives

- **Output** is what the system produces, such as an API response, an invoice, or an order record.
- **Business outcome** is a meaningful change for the user or organization, such as a buyer completing a transaction and receiving the exact items ordered.
- **Quality objective** is an evaluable condition determining whether outputs and services support that outcome—for example, totals must match pricing rules and 95% of order confirmation requests must complete within at most two seconds under defined load.

Do not rely solely on feature count, successful API status codes, or number of executed test cases as the only quality objectives. Those numbers only hold meaning when tied to expected outcomes and clear measurement conditions.

## 2. Starting from Users and Business Rules

Before setting technical thresholds, the team needs to understand who uses the feature, what they are trying to accomplish, what counts as success, and what consequences occur if the system errs. The same metric can have different meanings depending on context. An extra second of delay might be acceptable for an end-of-day batch report but frustrating during payment confirmation.

For each critical journey, clarify:

- **Actors and intent**: which user or system initiates the action, and what do they want to accomplish?
- **Input conditions**: what data, permissions, states, and preconditions must be valid?
- **Business rules**: what calculations, limits, priorities, rejection conditions, and exceptions must apply?
- **End state**: what data or state must be created, updated, or preserved?
- **Impact of errors**: could an error cause financial loss, duplicate data, data leaks, work disruption, or loss of user trust?
- **Usage conditions**: how do user counts, traffic, devices, networks, regions, and external dependencies affect behavior?

For example, the expectation "order placed successfully" is still too generic. The team needs to define success as: the order is created exactly once, contains the exact products and quantities, totals follow pricing and promotion rules, payment status is consistent, inventory is updated according to agreed rules, and the buyer receives an order ID. Because multiple services may coordinate these steps, both the final outcome and permitted intermediate states must be clarified.

## 3. Defining Business Correctness

Business correctness describes how accurately the system enforces rules and preserves critical conditions of the business domain. It is more than a function returning an expected value or an endpoint returning a successful HTTP status code.

### 3.1. Writing Rules as Verifiable Conditions

A rule needs to clearly specify applicable conditions, actions, and observable outcomes. The Given–When–Then format can be used:

```gherkin
Given a buyer has a valid cart containing 2 items of Product A
And the applicable price at confirmation is 100,000 VND per item
And there are no promotions or additional fees
When the buyer confirms the order
Then the system creates exactly one order
And the order contains 2 items of Product A
And the item subtotal is 200,000 VND
And the response contains the recorded order ID
```

This is a simple example to illustrate specification formatting. Real projects need to include rules for taxes, shipping, rounding, currency, price-lock timing, promotions, and payments if they fall within feature scope.

### 3.2. Identifying Business Invariants

An **invariant** is a condition that must always hold true across all valid states of the system. Invariants help catch defects that a single output check might miss. For example:

- The sum of line items, discounts, taxes, and fees must reconcile with the order total according to published calculation rules.
- One idempotency key may create at most one order within the specified scope and time limit.
- A canceled order must not transition back to shipping without a valid restoration workflow.
- Users may only view or modify data within their authorized scope.
- Inventory quantities must not drop below permitted rules; reservations and releases must have corresponding offsetting effects.
- A committed transaction must not disappear when a service restarts or a dependency fails, within committed durability levels.

Invariants must be confirmed with business owners and reflected in tests at appropriate levels. Do not infer critical rules solely from how the system currently behaves, as the current implementation may itself contain bugs.

### 3.3. Checking Error Flows and State Transitions

Correctness becomes especially clear in edge and exception cases: missing data, price changes, depleted stock, declined payments, duplicate requests, concurrent updates by two users, or a service disconnecting mid-flow. For each scenario, the team must determine which states are permitted and what data must be preserved or rolled back.

Order example:

| Scenario | Business Outcome to Define |
|---|---|
| Valid cart and successful payment | Create one order with exact details and paid status per workflow. |
| Invalid shipping details | Reject confirmation; do not create an order in an accepted state. |
| Payment declined | Record the decline result and keep order status per rules; do not display transaction as paid. |
| Client resends the same request | Return consistent result and do not create a duplicate order. |
| Payment service responds slowly | Handle pending state or retry per policy; do not mark success without confirmation. |
| Two concurrent requests buy the last item | Inventory allocation adheres to rules; do not oversell allowed stock. |

In distributed systems, data across services may not update synchronously. Teams need to distinguish immediate consistency from eventual consistency, define acceptable convergence times, and establish valid intermediate states. Do not treat every synchronization delay as a defect if the architecture permits asynchronous updates; equally, do not accept unbounded delay when the business needs results within a specific timeframe.

## 4. Defining Service Levels with Measurable Metrics

Service level describes how the system serves requests within a defined scope and set of conditions. Common attributes include availability, latency, error rate, throughput, data durability, and recoverability.

### 4.1. Distinguishing SLI, SLO, and SLA

Three terms are frequently used together:

- **SLI (Service Level Indicator)** is an actual measurement of a service. Example: percentage of valid requests processed successfully, p95 latency, or percentage of tasks completed within deadline.
- **SLO (Service Level Objective)** is a target set for an SLI within a defined scope and time window. Example: at least 99.9% of eligible requests receive a successful response over a 30-day window.
- **SLA (Service Level Agreement)** is a formal service commitment between provider and customer or consumer, usually including conditions, calculation methods, exclusions, and consequences for misses.

SLIs tell us what is happening; SLOs tell us what level the team aims for; SLAs stipulate formal commitments between parties. An organization can set internal SLOs stricter than SLAs to provide an operational buffer to resolve incidents before breaching external commitments.

### 4.2. Commonly Used Metrics

| Attribute | Usable SLIs | Interpretation |
|---|---|---|
| Availability | Ratio of eligible requests handled successfully; or percentage of time the service is available per agreed definition | Clarify whether measured by request or by time, and which components fall within scope. |
| Latency | p50, p95, or p99 duration from start point to result | High percentiles reflect slower request experiences; averages can hide tail distributions. |
| Error rate | In-scope failed requests divided by total eligible requests | Must classify system errors separately from invalid user inputs per published measurement rules. |
| Throughput | Requests or tasks completed per unit of time | Metrics must accompany load conditions and success criteria; high incoming traffic does not equal high successful processing. |
| Freshness | Percentage of data or events updated within a defined deadline | Useful for synchronization, reporting, or asynchronous event processing. |
| Recoverability | Recovery Time Objective (RTO), Recovery Point Objective (RPO), successful recovery rate | Must be verified through realistic failure and recovery scenarios. |
| Data durability | Ratio of committed transactions surviving incidents within test scope | Clarify incident types, observation period, and data reconciliation method. |

Examples of metric formulas:

```text
Successful request rate = successful eligible requests
                          / total eligible requests x 100%

Error rate = in-scope failed requests
             / total eligible requests x 100%

Throughput = successfully completed tasks / measurement duration

Request latency = completion timestamp - measurement start timestamp
```

Formulas are meaningful only when denominators and measurement conditions are defined. For instance, a request rejected because a user omitted a required field may be correct business behavior; it should not automatically count as a server availability error. Even so, teams should track business rejection rates separately to detect confusing UIs or overly restrictive rules.

### 4.3. Measuring Percentiles Instead of Only Looking at Averages

Suppose most requests finish in 200 ms, while a small group takes 8 seconds. The average may still look acceptable even as users suffer very slow requests. Thus, latency objectives commonly use percentiles:

- **p50**: half of the observations have latency at or below this value.
- **p95**: 95% of observations have latency at or below this value.
- **p99**: 99% of observations have latency at or below this value.

Choose percentiles aligned with criticality and traffic volume. With low traffic, p99 might rest on too few samples to be stable; record sample size, time window, and aggregation method. When aggregating across multiple machines or time windows, use histograms or proper quantile-merging methods rather than averaging individual p95 values.

## 5. Writing Complete Quality Objectives

A measurable objective should describe at least:

1. **Subject and journey**: which service, feature, user group, or transaction type is in scope.
2. **Metric**: what is measured, in what unit, and start/end points of measurement.
3. **Target threshold**: minimum, maximum, or allowed range.
4. **Load and environment conditions**: traffic, data, configuration, region, devices, and relevant dependencies.
5. **Measurement window**: single run, one hour, one day, or 30 days; handling of missing samples and scheduled events.
6. **Evidence source**: which metrics, logs, traces, test reports, business data, or reconciliation results confirm the objective.

You can use the template:

> For **[journey or user group]**, under **[scope and load]** conditions, the metric **[SLI and calculation]** must achieve **[threshold]** within **[measurement window]**, verified by **[evidence source]**.

Examples:

- For valid order detail view requests, API p95 response time does not exceed 500 ms under sustained load of 200 requests/second for 30 minutes, measured from when the service receives the request until the response finishes sending.
- Over a 30-day window, at least 99.9% of eligible order read requests must be processed successfully per the agreed SLI definition.
- After the system receives a successful payment event, 99% of affected orders must reflect the correct payment status within 5 seconds.
- When recovering from a single-node service failure scenario, the order service must resume operation within at most 15 minutes and committed data must satisfy the agreed RPO.

The thresholds above are illustrative examples. Every project must establish objectives based on user needs, risk levels, operational data, technical capacity, costs, and customer commitments. Do not copy example numbers as commitments without agreement from accountable stakeholders.

### Avoiding Vague Objectives

| Unclear Phrasing | More Verifiable Phrasing |
|---|---|
| The system must be fast. | p95 response time of the lookup operation does not exceed the agreed threshold at the described load and environment. |
| The service is always up. | Successful eligible request rate meets the target within the defined measurement window; incident and maintenance counting rules are published. |
| The system supports many users. | The service successfully completes target traffic over the load test duration within specific latency and error rate limits. |
| Data must update immediately. | 99% of valid events are reflected in the target system within 5 seconds of receipt. |
| No data loss allowed. | Committed transactions are preserved across in-scope incident scenarios per the agreed RPO and reconciliation method. |

## 6. End-to-End Example: Quality of the Ordering Journey

Suppose an online store wants buyers to complete orders accurately and receive confirmation fast enough during peak hours. The team can translate that expectation into two separate groups of objectives:

### 6.1. Business Correctness Objectives

| Objective ID | Condition to Meet | Verification Method |
|---|---|---|
| `BO-01` | Order contains the exact products and quantities confirmed by the buyer. | Compare cart at checkout lock with saved order details. |
| `BO-02` | Total amount is calculated per applied prices, promotions, taxes, and fees. | Test calculation cases, boundaries, rounding, and reconcile against business rules. |
| `BO-03` | Resending the same idempotency key does not create a second order. | Resend sequentially and concurrently; verify recorded order counts and responses. |
| `BO-04` | Order status accurately reflects the payment outcome. | Simulate payment success, decline, pending, and slow responses; reconcile state across components. |

### 6.2. Service-Level Objectives

| Objective ID | Illustrative Metric and Threshold | Measurement Conditions |
|---|---|---|
| `SLO-01` | p95 confirmation request response does not exceed 2 seconds. | 300 valid requests/second for 30 minutes, with data and configuration close to the target environment. |
| `SLO-02` | At least 99.9% of eligible confirmation requests are processed successfully over a 30-day window. | Measured at the order service boundary; exclude malformed requests per agreed rules and track them separately. |
| `SLO-03` | 99% of orders receive final payment status within 5 seconds of a valid result event. | Measure latency from event receipt to state reflection; classify failed or retried events. |

These objectives must be calibrated to actual traffic, business requirements, and infrastructure capacity. Meeting SLO-01 does not prove BO-01 through BO-04 are correct; passing business objectives in a low-load run also does not prove the service meets SLOs under high load.

## 7. Using SLOs and Error Budgets to Manage Reliability

When an SLO is defined by a successful event ratio, the allowable unreliability forms an **error budget**. For example, a 99.9% success rate SLO allows at most 0.1% of eligible events to fail within the measurement window. If there are 1,000,000 eligible requests in that window, the budget allows up to 1,000 failed requests.

For time-based availability SLOs, a 99.9% target over a 30-day month corresponds to roughly 43.2 minutes of maximum downtime. This conversion applies only to time-based definitions; if the SLI is request-based, use request count as the denominator rather than converting into minutes.

Error budgets help teams balance change velocity and reliability:

- When budget consumption is low, the team can continue releasing under agreed risk control processes.
- When budget is burning quickly, the team should investigate causes, prioritize reliability fixes, and reduce risk in upcoming changes.
- When the budget is exhausted, the organization may enforce a policy to pause or restrict new feature releases until the service stabilizes.

This is a governance mechanism that must be agreed upon across the organization. Do not apply it mechanically while ignoring the severity of business, security, or compliance bugs; a defect with severe consequences still requires immediate action even if overall SLO percentages remain within target.

## 8. Turning Objectives into a Testing Strategy

Every quality objective must have appropriate verification methods. A single type of test rarely suffices to prove both business correctness and service levels.

| Method | Suitable Objectives | Typical Evidence Collected |
|---|---|---|
| Unit test | Formulas, rules, conditions, and invariants at function or small-component scope | Test results, boundary data, branch conditions, and appropriate coverage reports. |
| Integration test | Coordination rules, API contracts, transactions, and states across components | Requests/responses, events, storage states, related logs, and traces. |
| System / end-to-end test | Complete journeys from user action to business outcome | Scenarios, actual results, transaction IDs, final states, and supporting screenshots or logs. |
| Acceptance test | Fulfillment of criteria from the perspective of users or business owners | Sign-off records, scenario outcomes, authorized confirmations, and remaining exceptions. |
| Load test | Capability to handle expected load levels | Throughput, p95/p99, error rates, resources, and load configuration. |
| Stress / spike test | Behavior under overload or sudden traffic surges | Saturation points, failure modes, degradation times, and recoverability. |
| Soak test | Stability over extended durations | Trends in latency, errors, memory, queues, and resources over time. |
| Resilience / recovery test | Fault tolerance, failover, and restoration | Outage duration, RTO, RPO, data reconciliation, and recovery outcomes. |

### 8.1. Designing Performance Tests Aligned with SLOs

Load scenarios should reflect realistic usage: read/write ratios, payload sizes, concurrent sessions, think time between actions, hourly traffic patterns, and dependency behavior. Reports must record load generator specs, generator count, environment, version, and run duration. If the load generator itself becomes the bottleneck, results do not represent service capacity.

Do not look solely at maximum throughput. Evaluate concurrently:

- Does successful traffic reach the required level?
- Do p95 or p99 exceed thresholds?
- Do error and timeout rates rise with load?
- Do queues, connections, CPU, memory, or dependencies saturate?
- When load drops, does the system recover and drain backlogs?

### 8.2. Checking Correctness Under Load and Failure

A system may meet latency targets while corrupting data under concurrent access. Therefore, load tests should include checks on business postconditions, such as order counts, totals, inventory levels, uniqueness of transaction IDs, and payment statuses. When simulating dependency failures, verify that the system does not report success before valid confirmation is recorded and does not lose or duplicate transactions upon retries.

### 8.3. Collecting Evidence from Operations

Pre-release testing proves behavior in tested environments and conditions. Operational metrics, logs, and traces verify whether assumptions still hold when real users interact with the system. Telemetry should be tagged with relevant journeys and transaction IDs so service metrics can be connected to business outcomes.

For example, a dashboard showing only CPU and response time does not reveal whether buyers are placing orders successfully. Adding order confirmation success rates, duplicate order rates, payment status update latency, and count of pending transactions clarifies business impact. When collecting logs or traces, restrict personal data and secrets per organizational data protection policies.

## 9. Evaluating Results and Acceptance Decisions

Before accepting a change or release, the team must review evidence against both sets of objectives:

1. **Business correctness**: were critical rules, invariants, access permissions, and state transitions tested? Are there unresolved severe defects or data discrepancies?
2. **Service levels met**: were SLIs measured under representative conditions? Do latency, availability, throughput, and recovery meet thresholds?
3. **Traceable evidence**: are results tied to the exact version, environment, data, timestamp, and measurement scope?
4. **Exceptions and residual risks**: which tests were skipped, blocked, or lacked sufficient data? Who has authority to accept risk and for what duration?

Do not collapse all metrics into a single average score. A service may meet latency and availability targets while violating a critical data invariant. Critical objectives need separate acceptance thresholds and handling rules when missed.

When an objective fails, the report should state the metric, threshold, actual value, measurement conditions, impact severity, and supporting evidence. After fixing, the team must re-run relevant tests and regression tests to confirm the change did not break other rules or SLOs.

## 10. Common Mistakes When Setting Quality Objectives

- **Setting only technical objectives**: the team tracks CPU or latency without knowing if users complete their tasks accurately. Add business outcome metrics and data rules.
- **Testing only happy paths**: normal flows pass while errors, duplicate submissions, concurrency, and transitional states remain undefined. Specify exception scenarios and invariants.
- **Using unmeasurable words**: "fast," "stable," and "always available" define no threshold or scope. Define SLIs, thresholds, and measurement windows.
- **Undefined denominators**: success rates can be interpreted differently without stating which requests count. Publish classification rules for valid requests, system errors, and business errors.
- **Looking only at averages**: averages obscure the experience of slow requests. Track appropriate percentiles and sample sizes.
- **Setting ungrounded objectives**: overly high thresholds inflate costs unnecessarily; overly low thresholds fail to protect users. Use baselines, needs, and risks to agree on objectives.
- **Equating SLOs with SLAs**: internal targets and contractual commitments carry different scopes, exclusions, and consequences. Specify accountable parties and calculation rules.
- **Load testing without data reconciliation**: the service runs fast but may record incorrect or duplicate transactions. Verify business postconditions after load runs.
- **Using stale test results for new versions**: changes in code, configuration, or dependencies can invalidate earlier results. Tag evidence with versions and re-run when affected scope demands it.

## 11. Process for Establishing and Verifying Objectives

Teams can apply the following process when building or updating a testing strategy:

1. **Identify critical journeys**: select features and user groups with major impact on business outcomes.
2. **Clarify rules and invariants**: align on validity conditions, calculations, states, permissions, and exception handling with business owners.
3. **Define expected outcomes**: describe final states and evidence proving the system acted properly.
4. **Choose service attributes to measure**: base choices on user experience, risks, architecture, dependencies, and existing commitments.
5. **Specify SLIs and SLOs**: state formulas, denominators, measurement points, thresholds, time windows, load conditions, and exclusions.
6. **Design tests**: map each objective to appropriate functional, integration, acceptance, performance, or recovery tests.
7. **Prepare observability and data**: ensure metrics, logs, traces, and test data suffice for evaluating results without collecting unnecessary sensitive information.
8. **Execute and evaluate**: record version, environment, load, results, deviations, and measurement limitations.
9. **Decide and improve**: address defects, accept risk with authority, monitor SLOs, and adjust objectives when needs or operational data change.

## 12. Self-Check

Before concluding a feature or service meets quality expectations, ask yourself:

- Which business outcomes matter most to users and the organization?
- Which rules, invariants, and states must always hold true?
- Have error, duplicate submission, concurrency, and slow-dependency scenarios been given expected outcomes?
- Which service attributes directly affect that journey?
- Does each SLI have a clear formula, denominator, measurement point, and time window?
- Are SLO thresholds grounded in needs, risks, baselines, and system capacity?
- Is there evidence showing the system both processes business logic correctly and meets service levels under representative conditions?
- Have exceptions and residual risks been documented and accepted by an authorized person?

## Conclusion

Quality objectives must clearly articulate the business outcomes that must be right and the service levels that must be maintained under defined usage conditions. Business rules and invariants safeguard data accuracy and user journeys; SLIs, SLOs, and SLAs enable measuring, targeting, and managing service commitments. When every objective is linked to verification criteria, testing methods, and traceable evidence, the team has clear grounds to evaluate quality and make release decisions.
