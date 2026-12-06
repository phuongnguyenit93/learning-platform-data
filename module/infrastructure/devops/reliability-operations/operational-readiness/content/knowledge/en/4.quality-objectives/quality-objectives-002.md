# Defining Service Level Indicators (SLIs) Aligned with Real Behavior

A Service Level Indicator (SLI) is a measurement showing how well a service performs a critical capability from the user's or business's perspective. A useful SLI reflects what users actually experience: whether requests complete, whether results are accurate, whether data is fresh enough, and whether work finishes within an acceptable timeframe.

Within the scope of **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, defining SLIs is part of evaluating operational readiness before bringing a service into production. The module examines ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, SLIs must help teams tell whether a service meets its committed business behavior while providing evidence for Operational Readiness Review (ORR) to assess monitoring and response capabilities when quality degrades.

Not every collected metric is an SLI. CPU, memory, connection counts, or pod counts may explain the cause of a problem, but they usually do not directly indicate whether users can complete their tasks. Good SLIs start from an important behavior, clearly specify the measured events, the condition that counts as success, the denominator, the measurement window, and the data source. This enables teams to make decisions based on actual experience rather than the feeling that the system "looks green."

## 1. Understanding SLIs from User Behavior

### 1.1. Start with the Outcome Users Need

Before choosing metrics, describe what the user is trying to accomplish. For example:

- A buyer wants to create an order and receive a valid confirmation.
- An operations agent wants to look up order status and receive sufficiently fresh results.
- A partner system wants to send a webhook and know the request was safely accepted.
- A user wants to download a completed report before a business deadline.
- A downstream service needs to receive events quickly enough to continue the workflow.

Each behavior can span multiple components. An order creation request may pass through a gateway, application, database, and message broker. If the API returns HTTP 200 after merely enqueuing the request, the caller has received an acceptance acknowledgment, but the order may not yet have completed processing. The SLI must accurately express the guarantee at that boundary: "accepted" versus "business-completed." Do not use a single indicator to mean both.

Write the behavior as a verifiable statement:

> For a valid request sent to the order creation function, the caller receives an acceptance confirmation conforming to the contract; the order is then durably stored and processing completes within a business-acceptable timeframe.

This statement can yield multiple SLIs: acceptance success rate, processing completion rate, and duration from acceptance to completion. They measure different parts of the journey and help pinpoint exactly where quality degrades.

### 1.2. An SLI Is a Measurement, Not a Target

Several concepts are often used together but serve different roles:

| Concept | Meaning | Example |
|---|---|---|
| Metric | A value measured from a system | Request count, CPU utilization, processing duration |
| SLI | A metric or aggregation defined to represent the quality of a service behavior | Proportion of valid requests completing successfully |
| SLO | A quality target to achieve over a measurement window | Agreed completion success rate target over 30 days |
| SLA | A service commitment with clauses agreed with customers or stakeholders, often carrying consequences on breach | Contractual availability commitment |
| KPI | An indicator tracking business outcomes or organizational performance | Order conversion rate, daily revenue |

A metric can be used to compute an SLI, but only when it reasonably represents the chosen behavior. An SLI does not specify what target must be met; targets belong to SLOs. SLAs may use similar SLIs or measurement methods, but must follow contractual definitions. KPIs may relate to business outcomes, yet not every KPI measures service reliability.

## 2. Process for Defining SLIs

SLIs can be defined through the following steps:

1. Select a critical behavior or business journey to protect.
2. Determine the measurement boundary and the consumer of the outcome.
3. Identify the eligible events included in the measurement.
4. Define verifiable success and failure conditions.
5. Choose the SLI type, numerator, denominator, unit, and measurement window.
6. Select telemetry sources, labeling conventions, and handling of missing or duplicate data.
7. Validate that the SLI reflects real experience across normal and failure scenarios.
8. Document the definition, owner, limitations, and usage in dashboards, alerts, SLOs, and ORR.

### 2.1. Selecting Important Behaviors

Do not start by asking "what metrics do we have?". Start with "what do users need the service to do?". List behaviors by criticality, usage frequency, failure impact, and observability.

Example for an e-commerce service:

| Behavior | Impact on Degradation | SLI Question |
|---|---|---|
| Create order | Buyers cannot complete transactions | How many valid requests produce a valid order? |
| View order status | Users do not know order state | How many lookups return accurate and sufficiently fresh results? |
| Accept payment | Orders may get stuck or be recorded incorrectly | How many transactions are confirmed accurately within the deadline? |
| Send notifications | Users receive information late | How many notifications are delivered to the provider or recipient on time? |
| Periodic reconciliation | Data discrepancies may persist | How many reconciliation runs finish before deadline with zero unresolved records? |

A service may have many important behaviors. Do not create SLIs for every internal operation; prioritize behaviors that directly affect users, data, critical workflows, or operational obligations.

### 2.2. Defining the Measurement Boundary

The measurement boundary determines what falls inside the SLI's responsibility. Measurements can be taken client-side, at the API gateway, inside the application, or end-to-end across an asynchronous journey.

- **Client-side:** reflects user experience most closely, including part of network latency and errors outside the application. Suitable for behaviors measurable from client apps or synthetic probes.
- **Edge/gateway:** measures what the service receives at the entry point; useful for public APIs and request/response contracts.
- **Service-side:** measures processing outcomes within the service boundary; helps diagnose application or dependency errors.
- **End-to-end:** tracks from start until business completion, including queues and workers; especially important for asynchronous processing.

A server-side SLI may look healthy while client experience is poor due to DNS, TLS, network, frontend, or external providers. Conversely, client-side measurements may include failures outside the service team's control. Therefore, document the boundary explicitly and add diagnostic indicators when needed to separate causes.

### 2.3. Identifying Eligible Events

The SLI denominator must represent the exact set of behaviors users expect. For APIs, specify which requests count: valid requests, authenticated requests, requests not throttled by quota, or all requests reaching the gateway. For jobs, determine whether a run, a scheduled period, or an input record is the unit of measurement. For consumers, the unit may be an eligible message delivered by the broker.

Document explicitly how to handle:

- Whether requests failing due to invalid input are included in the denominator.
- Whether requests rejected due to insufficient caller permissions belong to the committed service behavior.
- Whether requests canceled by the client before the service receives them are counted.
- Whether retries of the same transaction count as one business behavior or multiple technical attempts.
- How duplicate messages, poison messages, or messages routed to a DLQ are counted.
- Whether jobs skipped for scheduled maintenance are excluded under a published rule.

Rules must be defined before viewing results. Changing exclusion rules after seeing poor numbers biases the SLI and makes it unusable for comparisons over time.

## 3. Designing Clear SLI Formulas

An SLI can usually be expressed as the ratio of good events to total eligible events, or as a distribution of a quantity such as latency. What matters is defining the numerator, denominator, unit, and start/end timestamps clearly.

### 3.1. Success Rate

Given the set of eligible events \(E\), where \(G\) represents events meeting the success condition:

\[
SLI_{success}=\frac{|G|}{|E|}\times 100\%
\]

For example: in a measurement window with 10,000 valid order-creation requests, 9,970 produce a contract-compliant result. The success rate is 99.7%. Before relying on this figure, confirm that duplicate requests, retries, authentication failures, and invalid requests were handled according to the defined rules.

### 3.2. Error Rate

If failure is defined as the complement of good events within the same eligible set:

\[
SLI_{error}=\frac{|E|-|G|}{|E|}\times 100\%
\]

Success rate and error rate are two ways of expressing the same aspect when the event set and classification rules match. Avoid defining success on one dashboard and error on another with different denominators, as they will no longer reconcile.

### 3.3. Threshold-Based Latency

For latency, you can define the proportion of events completing within a threshold \(T\):

\[
SLI_{latency}=\frac{\#\{e\in E: latency(e)\leq T\}}{|E|}\times 100\%
\]

For example, the percentage of valid requests with response time under 300 ms. The threshold must be tied to user behavior and expectations; a lower latency value is not automatically better if the response has not completed business logic or contains wrong data.

### 3.4. Data Freshness

For a result or data replica, you can measure the age of the data when a user queries it:

\[
Age = t_{observed}-t_{source}
\]

The SLI can be the percentage of reads returning data whose age is less than or equal to the allowed threshold. Distinguish when data was created, committed, synchronized, and read. Inconsistent timestamps or clock skew can distort the result.

### 3.5. On-Time Completion

For scheduled or event-triggered jobs, you can measure the percentage of jobs finishing before their deadline:

\[
SLI_{on\_time}=\frac{\#\text{ jobs completed on time}}{\#\text{ jobs due}}\times 100\%
\]

The denominator is jobs due in the period, not just jobs that ran successfully. If a job fails to trigger or hangs, it must still appear as a miss once the deadline passes. This is an important distinction to avoid hiding missed work.

## 4. Common SLI Types and When to Use Them

Not every service needs every type of SLI. Choose the types that match actual behavior and risks.

| SLI Type | What It Measures | Suitable Behaviors |
|---|---|---|
| Availability / success | Whether behavior completes per contract | APIs, transactions, user operations |
| Latency | How quickly behavior completes | Lookups, transaction creation, interactive responses |
| Correctness | Whether results are accurate in content and business rules | Pricing, balances, permissions, transaction status |
| Freshness | Whether data is recent enough when needed | Dashboards, read replicas, data synchronization |
| Durability | Whether confirmed data remains intact and readable | Order writes, record storage, critical outcomes |
| Throughput / capacity | Whether the service processes the required volume of work | High-load APIs, streams, batches, and consumers |
| Processing lag | How far behind asynchronous work is from creation time | Queues, event pipelines, workers |
| Completion / timeliness | Whether tasks finish before business deadlines | Batches, reconciliation, periodic reports |
| Coverage | Whether required data or target scope was covered | Sync jobs, audits, batch processing |

### 4.1. Availability and Success

Availability is commonly used for the ability to serve requests when users need them. Do not assume HTTP 2xx always equals success. For example, an API returning `202 Accepted` may only confirm the message was received. If users need the final workflow to finish, add an SLI tracking job completion status.

Defining success may require checking multiple conditions: valid response schema, valid business state, committed data changes, and queryable results. For some functions, returning "not found" according to contract counts as success rather than expecting only HTTP 200.

### 4.2. Latency

Latency must measure the actual duration the user waits. For synchronous requests, measure from when the gateway receives the request until the response is sent, or from client send until the full response is received. For asynchronous workflows, measure both the time from request receipt to acceptance and the time until the final result is ready.

Latency distributions are typically skewed with long tails. Averages can hide a small group of users waiting very long. Consider percentiles such as p50, p90, p95, or p99 depending on scale and behavior, while checking sample size. Very high percentiles on low traffic volumes can fluctuate wildly; combine them with the percentage of events meeting a threshold to understand impact.

### 4.3. Correctness

A service can respond quickly with zero technical errors and still return incorrect results. For calculations, authorization, or state updates, correctness can matter more than raw availability.

Defining correctness requires a source of truth for comparison, business rules, and a way to detect discrepancies. For example, an SLI might measure the ratio of transactions whose totals match the applied pricing rules, or the ratio of synchronized records matching the source of truth. Do not rely solely on HTTP codes or "success" logs to infer correctness.

### 4.4. Freshness

Freshness matters when users need data updated within a certain timeframe. A query may return quickly yet serve stale data. Measure freshness by data age, replication/sync lag, or the percentage of reads within the allowed age threshold.

Choose timestamps matching business meaning. For dashboards, measure from when an event occurred until it appears on the dashboard. For payment status, measure from when the provider confirms until the internal system displays that status.

### 4.5. Durability and Write Correctness

When a service confirms data has been saved, users expect it not to vanish after a restart or failover. A durability SLI can track the ratio of confirmed writes that remain readable after a period of time or after a defined recovery procedure.

This is difficult to measure continuously without dedicated checks. Combine periodic checks, synthetic transactions, and reconciliation checks. Distinguish data durably committed from data merely buffered or temporarily accepted.

## 5. Selecting SLIs for Synchronous APIs

Synchronous APIs typically have clear request/response boundaries, yet what counts as complete must be specified precisely.

For each critical operation, define:

- Which requests are eligible to be counted.
- What constitutes success per contract and business logic.
- Start and end timestamps for latency measurement.
- Timeouts for client, gateway, service, and dependencies.
- How errors are attributed across caller, service, and dependencies.
- How retries, idempotency, and duplicate requests are handled.
- Necessary segmentation labels such as operation, region, tenant tier, or API version.

For example, the SLI for `POST /orders` could be the ratio of valid requests creating an order with an ID and valid initial state in the response. If the API only accepts requests for asynchronous processing, define success at acceptance and add an SLI for the rate of orders completing before deadline. When analyzing latency, measure both API response time and order completion time if both affect user experience.

Do not lump all routes into one overall ratio if a low-traffic critical route could be masked by high-traffic routes. Create separate SLIs for critical behaviors or segment by operation, provided each segment is meaningful and has enough samples to interpret.

## 6. Selecting SLIs for Asynchronous Flows, Queues, and Events

In asynchronous processing, an HTTP response or successful publish status reflects only part of the journey. Users or consuming systems usually care whether messages are processed accurately and on time.

Distinguish these timestamps:

1. `created_at`: when the business work or event is created.
2. `accepted_at`: when the service confirms receipt.
3. `published_at`: when the message is accepted by the broker.
4. `started_at`: when the consumer starts processing.
5. `completed_at`: when the business outcome finishes and is durably stored.

From these milestones, different latencies can be derived: publish wait time, queue message age, consumer processing time, and end-to-end completion latency. Pick the interval matching the commitment. If users wait for the final outcome, the primary SLI should measure from `created_at` or `accepted_at` to `completed_at`.

Useful queue/consumer SLIs include:

- Percentage of eligible messages processed successfully.
- Percentage of jobs completing before the business deadline.
- Age of the oldest unprocessed message or processing lag.
- Percentage of messages sent to the DLQ or requiring manual intervention.
- Rate of accurate results without duplicate side effects.
- Time from publish until the final state is updated.

Queue depth alone is a diagnostic metric. A deep queue where consumers drain faster than messages arrive may cause no degradation; a shallow queue with stuck old messages can be a serious issue. Therefore, measure message age or lateness against deadlines rather than counting items alone.

For retries, do not count each attempt as an independent business job if the user submitted only one request. Track attempt counts as an operational metric, while basing the completion SLI on a unique job identifier. Duplicate messages must be handled according to system semantics; if the same business action executes twice, that may be a correctness failure even if the consumer ACKed both messages.

## 7. Selecting SLIs for Schedulers, Batches, and Periodic Jobs

For periodic jobs, measuring only the duration of successful runs misses jobs that failed to start or were skipped. Maintain a schedule of expected runs or deadlines so the denominator reflects all work due.

Possible SLIs include:

- Percentage of scheduled runs completing before the deadline.
- Percentage of eligible records processed successfully.
- Percentage of batches completing without unresolved error records.
- Latency from data availability to result publication.
- Percentage of post-processing data matching checksums or the source of truth.

For example, an hourly reconciliation job. An appropriate SLI could be the percentage of reconciliation periods finishing within 20 minutes of the scheduled time with zero transactions left unclassified. A low `job_duration_seconds` metric does not prove the job processed all data; the job could have exited quickly after processing only a subset of records.

For batches, specify the unit of success: the entire batch, individual records, or partitions. If a batch has 100,000 records and 3 fail, marking the entire batch successful may hide discrepancies; conversely, marking the whole batch failed may overstate impact if most results committed safely. Define the SLI around the business commitment and add indicators for partial failures.

## 8. Selecting SLIs for Data Pipelines and Storage Systems

Data pipelines often have multiple points where results can be distorted: producers, brokers, consumers, transformations, datastores, and reporting systems. Define where data is considered ingested, durably stored, and ready for users.

Useful questions:

- Can data be lost, duplicated, or reordered?
- Do records reach the final destination within the required timeframe?
- Do reads reflect the latest state required by the contract?
- Are critical records durably stored after confirmation?
- Can discrepancies between source and destination be detected?

For data synchronization, SLIs can measure the ratio of records arriving within a time window, replication lag, ratio of records matching after reconciliation, or ratio of reads returning data within the freshness threshold. For storage, distinguish write latency, write success rate, and durability; these three aspects do not substitute for one another.

Do not rely on a single aggregate measurement if it hides data groups of differing criticality. You may segment by transaction type, data source, region, or customer tier, while avoiding high-cardinality labels or sensitive data.

## 9. From SLIs to Reliable Telemetry

An SLI is trustworthy only when its data source accurately reflects events without loss, double counting, or semantic drift across versions.

### 9.1. Choosing Measurement Sources

| Source | Suitable For | Limitations to Consider |
|---|---|---|
| Gateway metrics | Request rate, status, edge latency | May not know the final business outcome |
| Application metrics | Operations, business states, dependency calls | Requires consistent instrumentation without missing code paths |
| Distributed traces | End-to-end latency, cross-component relationships | Sampling can drop samples; traces should not be the sole denominator if sampled |
| Event/audit logs | Acceptance, completion, reconciliation states, and critical actions | Must guarantee durable event emission, schemas, and avoid unnecessary sensitive data |
| Synthetic monitoring | External perspective, periodic path verification | Does not represent all traffic or all user segments |
| Client telemetry | Actual user-side experience | May be limited by privacy settings, devices, and connectivity |
| Database/broker telemetry | Commits, replication lag, backlogs, consumer state | Usually component indicators; must be linked to business behavior |

For success rates, event counters are generally better suited than sampled traces. For latency, histograms allow computing distributions across high request volumes. Synthetic probes provide an independent viewpoint, especially when user traffic is low, but keep probe results separate from live-traffic SLIs when the two sources have different semantics.

### 9.2. Ensuring Consistent Definitions

Metric names and labels should remain stable across versions. Changing how status codes are classified, operation names, or completion markers can introduce artificial jumps on dashboards. When modifying instrumentation, record the version and verify data continuity before comparing periods.

Practical guidelines:

- Use a transaction or job identifier to correlate steps; do not put personal IDs in metric labels.
- Distinguish requests, attempts, messages, and business transactions.
- Increment completion counters only after state has been committed per defined semantics.
- Handle late-arriving, duplicate, and out-of-order events explicitly.
- Monitor the telemetry pipeline itself so you know when metrics are missing or delayed.
- Store metric definitions, queries, and dashboards with their owners so they can be audited.

### 9.3. Illustrative PromQL Examples

Suppose the application emits a counter `service_requests_total` with `operation` and `result` labels, where `result="good"` is incremented only when a valid request completes per contract. The success rate over a 5-minute window can be expressed as:

```promql
sum(rate(service_requests_total{operation="create_order", result="good"}[5m]))
/
sum(rate(service_requests_total{operation="create_order"}[5m]))
```

This is a syntax example only. It is accurate only if the denominator counter includes every eligible request and each request is recorded exactly once. If the metric is incremented before the business outcome commits, or if the `result` label fails to capture all error cases, the formula yields wrong results even though the query executes cleanly.

For latency, histograms support quantile estimation:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(service_request_duration_seconds_bucket{operation="create_order"}[5m]))
)
```

Percentiles should be read alongside volume, error rate, and threshold-exceedance rate. For an SLI measuring the ratio of requests below a threshold, use histogram buckets or a dedicated counter for threshold-meeting events, provided the denominator remains consistent.

## 10. Segmenting SLIs to Avoid Masking Issues

An aggregate SLI can look healthy even while a subset of users or a critical path is failing. Segment whenever there are genuine differences in behavior, contracts, or impact.

Commonly useful segmentation dimensions:

- Business operation or journey.
- Deployment region, zone, or cell.
- API version or client version.
- Service tier or tenant criticality.
- Job type, event type, or job schedule.
- Outcome categories such as success, validation rejection, dependency failure, and internal error.

For example, a service has a 99.95% overall request success rate while its payment-confirmation route achieves only 96%. The aggregate SLI masks the issue because the payment route receives less traffic than lookup routes. Segmenting by operation allows ORR reviewers and on-call engineers to see the critical path.

Do not segment without bounds. High-cardinality labels increase telemetry cost and clutter dashboards. Never put emails, phone numbers, order IDs, tokens, or identifying data in labels. Use normalized groups and retain only dimensions with operational value.

## 11. Validating Whether SLIs Reflect Real Behavior

After defining an SLI, test it against concrete scenarios. A good SLI must change sensibly as user experience improves or worsens.

### 11.1. Normal Scenario Checks

- When users complete transactions properly, the success SLI rises as expected.
- When valid requests are rejected due to internal errors, the success SLI drops.
- When data arrives late, freshness or completion-latency SLIs reflect the delay.
- When a job fails to run, the denominator still reflects the due period once the deadline passes.
- When a consumer picks up a message without finishing, the end-to-end SLI does not prematurely record success.

### 11.2. Failure Scenario Checks

| Scenario | What the SLI Must Reflect | Verification Question |
|---|---|---|
| Gateway returns 5xx | Success/availability drops | Is the request counted in the denominator? |
| Dependency timeout | Success or latency degrades | Is the error misclassified as a caller error? |
| API returns 202 but worker hangs | Completion latency or timeliness worsens | Does the SLI wait for the final state? |
| Message routed to DLQ | Completion or correctness fails | Is DLQ counted as incomplete? |
| Job is missed | Timeliness drops | Is there an expected schedule serving as the denominator? |
| Stale data returned quickly | Freshness drops | Does the SLI measure data age rather than latency alone? |
| Wrong calculation with HTTP 200 | Correctness drops | Is there a source of truth or business validation? |
| Telemetry pipeline stops sending | Measurement quality untrustworthy | Is telemetry loss detected? |

### 11.3. Using Tests for Verification

Use synthetic transactions, fault injection, load tests, or operational exercises in an appropriate environment to produce known conditions. Observe whether the SLI reacts properly and reconcile against logs, traces, data states, or business outcomes.

For example, pause a consumer in pre-production and send several test messages. Queue depth rising is a component signal; processing lag and end-to-end completion latency must rise alongside it. Once the consumer resumes and finishes processing, the completion SLI should reflect the completed work. If the SLI remains green while users are waiting for results, the definition or instrumentation is inadequate.

## 12. Common Pitfalls When Designing SLIs

| Pitfall | Why It Misleads | Remedy |
|---|---|---|
| Using CPU or memory as the sole SLI | Measures resources, not user outcomes directly | Keep them as diagnostic metrics; add behavior-based SLIs |
| Treating HTTP 2xx as business success | May only indicate receipt or return business errors inside payload | Define success by contract and final state |
| Measuring only internal processing time | Ignores queues, network, and external wait times | Choose an appropriate client-side or end-to-end boundary |
| Counting only successful jobs | Ignores missed runs | Use expected schedule/deadlines as the denominator |
| Tracking only queue depth | Does not show oldest message age or lateness | Measure lag, age, and completion deadlines |
| Using average latency | Hides tail distribution and slow user experiences | Check percentiles, ratio under threshold, and volume |
| Not defining eligible requests | Denominator changes across dashboards or query authors | Document inclusion/exclusion rules upfront |
| Counting retries as new transactions | Can skew business success rates | Distinguish transactions from attempts |
| Using sampled traces as denominator | Samples are incomplete and may vary under load | Use unsampled counters/histograms for primary SLIs |
| Aggregating all operations | High volume masks errors on critical functions | Segment by behavior or operation |
| Not monitoring telemetry quality | Metric loss makes dashboards look normal | Add freshness/completeness indicators for the telemetry pipeline |
| Changing formulas without tracking | Destroys historical comparability | Version definitions and mark change timestamps |

An SLI can also be gamed if a team focuses solely on improving the number while ignoring actual outcomes. For instance, reducing latency by returning an early acknowledgment before data is durably stored makes the metric look better while increasing data-loss risk. Check complementary indicators and success conditions to avoid incentivizing undesirable behavior.

## 13. Bringing SLIs into SLOs, Dashboards, and Alerts

Once SLIs are defined and validated, the team can choose appropriate SLOs. An SLO must specify the target, measurement window, exception handling, and owner. Do not pick a target simply because a number "looks nice"; weigh user expectations, criticality, technical capability, and operational cost.

Dashboards should display:

- Current SLI values and trends over relevant windows.
- Eligible event counts so viewers understand sample reliability.
- Breakdowns by operation or critical user segment.
- Diagnostic components such as dependency errors, saturation, queue lag, and job duration.
- Telemetry health status to surface missing or delayed measurement data.

Alerts should focus on meaningful user degradation or risk of missing an SLO. For ratio-based SLIs, consider both error rate and event volume; a high error ratio across a handful of requests carries a different meaning than thousands of failed transactions. For batches and jobs, alerting on deadlines and work age is usually more meaningful than a static CPU threshold.

SLIs aid diagnosis, but they do not replace runbooks. When an alert fires, the runbook must specify how to confirm impact, which dashboards to check, which dependencies to inspect, mitigation actions, and how to verify quality has recovered.

## 14. Documenting SLI Definitions as Reviewable Records

Each SLI needs a clear record so engineers, SREs, Product Owners, and ORR reviewers share the exact same understanding.

| Field | Content |
|---|---|
| `sli_id` | Stable identifier |
| Name and behavior | User/business behavior being measured |
| Boundary | Client, edge, service, or end-to-end |
| Event unit | Request, transaction, message, record, batch, or scheduled run |
| Eligibility condition | Rules for including an event in the denominator |
| Good condition | Rules for counting an event in the numerator |
| Formula and unit | Ratio, duration, data age, or count |
| Measurement window | Time span or business period |
| Telemetry source | Metrics, events, logs, synthetic checks, or client telemetry |
| Segmentation | Operation, region, tier, or job type |
| Exclusions | Excluded cases and rationale |
| Owner | Person accountable for the definition and measurement quality |
| Limitations | Sampling, telemetry lag, margin of error, or missing data |
| Operational links | Related SLOs, dashboards, alerts, and runbooks |
| Version | Definition version and effective date |

### 14.1. Sample SLI Definition

```yaml
sli:
  id: SLI-ORDER-001
  name: Order creation success
  user_journey: "Buyer successfully creates a valid order"
  boundary: service_and_persisted_business_result
  event_unit: business_transaction
  eligible_event: "Valid order creation request accepted by the service"
  good_event: "Order with a valid ID and initial state has been committed"
  formula: "good_business_transactions / eligible_business_transactions"
  unit: ratio
  measurement_window: 30d
  telemetry:
    source: application_counter
    good_metric: 'order_creation_transactions_total{result="good"}'
    total_metric: order_creation_transactions_total
  dimensions:
    - operation
    - region
  exclusions:
    - "Contract-invalid requests classified before processing"
  owner: "[service owner]"
  limitations:
    - "Completeness of commit events must be monitored"
  slo_reference: "[link to agreed SLO]"
  dashboard: "[link to dashboard]"
  runbook: "[link to runbook]"
  definition_version: 1
```

This is an illustrative template. In an actual implementation, metric names, labels, data sources, and exclusion rules must match existing instrumentation. If transactions can be retried, metrics must use a business transaction identifier to prevent double counting.

## 15. SLIs and Operational Readiness Review Requirements

In an ORR, reviewers need to confirm not only that dashboards exist, but also that SLIs are meaningful, trustworthy, and owned.

| ORR Question | Evidence to Inspect |
|---|---|
| Do SLIs derive from critical behaviors? | User journey descriptions, criticality ratings, and measurement boundaries |
| Are success/eligibility definitions clear? | Formulas, numerators, denominators, exclusion rules, and event units |
| Do SLIs capture asynchronous processing through final outcome? | Event timelines, traces, consumer/job metrics, and completion states |
| Is telemetry complete and stable? | Instrumentation, counter/histogram checks, and pipeline quality |
| Have SLIs been verified under failure conditions? | Fault test results, synthetic tests, or exercise records |
| Is there an owner and a change process for definitions? | Service catalog, versioned SLI docs, and change records |
| How are SLIs used in operations? | SLOs, dashboards, alerts, runbooks, and on-call schedules |

An unverified SLI or one lacking a reliable data source must be recorded as a gap. If an SLI underpins a go-live decision, that gap can block the ORR until the team proves measurement capability or obtains approval for an acceptable alternative.

## 16. End-to-End Example: Selecting SLIs for an Ordering Service

Suppose an ordering service includes an order creation API, a status lookup API, an event-publishing broker, a notification worker, and a payment reconciliation job. Behaviors to protect can be described as follows:

| Behavior | Proposed SLI | Good Event | Denominator |
|---|---|---|---|
| Order creation | Valid order creation success rate | Transaction with valid ID and state committed | Accepted valid order creation transactions |
| Order creation response | Ratio of responses within latency threshold | Response completes within chosen threshold | Eligible order creation requests |
| Async order processing | On-time completion rate | Order reaches final state per rules before deadline | Orders due for completion in period |
| Status lookup | Accurate and sufficiently fresh query rate | Valid status with data age below threshold | Eligible lookup queries |
| Notification delivery | On-time notification delivery rate | Provider confirms acceptance or recipient confirms per commitment | Eligible notifications due |
| Payment reconciliation | Ratio of reconciliation runs completing with zero unclassified discrepancies | Run completes and data reconciled per rules | Reconciliation runs due |

These SLIs must not be merged into a single "order health" percentage. Users can create orders successfully while notifications lag; payments may be confirmed externally while internal status has not updated yet. Separate indicators tell the team which function is affected and which runbook to trigger.

```mermaid
flowchart LR
    C[Client] -->|Request| API[Order API]
    API --> DB[(Order DB)]
    API -->|Accepted event| Q[(Broker)]
    Q --> W[Order Worker]
    W --> DB
    W --> N[Notification]
    S[Reconciliation Job] --> P[Payment Provider]
    P --> S
    S --> DB
```

Measurement points can be placed at multiple locations: the API measures acceptance and response; the database/event log records commits; the worker records completion; notification records delivery per chosen definition; the job records each scheduled run. Correlation IDs stitch steps across traces or logs, while unsampled counters and histograms provide stable measurements for ratios and latency.

When the consumer stops, the order-creation SLI may stay healthy if the API accepts requests and saves events successfully. The order-completion SLI or processing lag must reflect the delay. When the database confirms a write yet data disappears after failover, the durability SLI or reconciliation check must catch it. When the payment provider slows down, the payment-acceptance SLI and status-update duration will show different impacts. This is why SLIs must be defined around real behaviors.

## 17. Completion Criteria for Defining SLIs

An SLI is ready for review when it satisfies the following criteria:

1. Tied to a meaningful user behavior or business outcome.
2. Measurement boundary and event unit are clearly defined.
3. Eligibility, success, failure, and exclusion conditions are verifiable.
4. Formula, numerator, denominator, unit, and measurement window are documented.
5. Telemetry sources are trustworthy, avoiding sampled data as a denominator where inappropriate.
6. Synchronous flows, asynchronous flows, retries, duplicates, missed jobs, and partial failures match business semantics.
7. Necessary segmentation exists to avoid masking failures on critical behaviors.
8. The SLI has been tested under both normal and failure scenarios.
9. Ownership, definition version, dashboards, SLOs/alerts, and linked runbooks are in place.
10. Limitations regarding data quality, sampling, lag, or missing telemetry are clearly documented.

When SLIs are defined around real behavior, operations teams can observe the quality users actually experience, distinguish business issues from infrastructure issues, and prioritize fixes in the right place. This lays the groundwork for meaningful SLOs, actionable alerts, and evidence-based ORR decisions.
