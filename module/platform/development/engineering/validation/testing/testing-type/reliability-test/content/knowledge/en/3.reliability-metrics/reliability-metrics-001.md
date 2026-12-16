# SLI, SLO, and Service Commitment Scope

Reliability testing needs to answer two questions: how well is the service performing, and what level of quality must be maintained for users to complete their work? SLI, SLO, and SLA form a measurable way to express those questions. An SLI describes what is being measured, an SLO sets a target for the measurement result, and an SLA states the service commitment to customers or partners.

These three concepts are only useful when the measurement scope is clearly defined. An API might respond quickly while the business operation still fails because a downstream dependency is down. A service might achieve its average success rate while frequently being slow for a particular user group or region. Therefore, you must choose indicators at the right boundary, precisely define good events and bad events, establish a measurement window, and only then set targets.

In the reliability testing module, SLIs/SLOs are the foundation for designing load tests, fault injection, failover checks, and recovery evaluations. They turn vague remarks like “the system must be stable” into criteria that can be observed, calculated, and verified with evidence.

## 1. Distinguishing SLI, SLO, and SLA

| Concept | Question to Answer | Description |
|---|---|---|
| SLI (Service Level Indicator) | What is being measured and how is it measured? | A quantitative metric reflecting service quality or user experience |
| SLO (Service Level Objective) | What level is considered passing? | A quantitative target applied to an SLI within a defined scope and time window |
| SLA (Service Level Agreement) | What does the provider commit to the customer? | A service agreement specifying conditions, responsibilities, and remedies when commitments are not met |

Example for a search feature:

- SLI: the proportion of valid search queries returning accurate results within no more than 500 ms.
- SLO: at least 99.5% of valid queries meet that condition in every 30-day window.
- SLA: a contractual clause committing to a monthly service level and specifying service credits if the provider fails to meet it.

An SLI is a measurement, not a target. An SLO is an agreed internal or operational target and does not automatically become a contractual term. An SLA is a commitment with an agreed scope and consequences; it may reference an SLO, but it does not necessarily use the same threshold, calculation method, or measurement window.

Do not write “99.9% SLA” and omit the measurement definition. You must know which requests the 99.9% is calculated over, in which region, over what time period, under which exclusions, and from which data source. Otherwise, two parties may interpret the same number differently.

## 2. Choosing SLIs Tied to User Outcomes

A good SLI reflects an attribute that users or calling systems truly care about. Infrastructure-level metrics such as CPU, memory, or running process count are very useful for diagnosis, but they are usually not direct measures of service quality. Low CPU does not prove users can complete transactions; high CPU does not necessarily mean the service has violated its objective.

Start from the business outcome, then find technical signals that have a clear relationship to that outcome. For example:

| Desired User Outcome | Usable SLI | Additional Diagnostic Metrics |
|---|---|---|
| Successful sign-in | Proportion of valid sign-ins that succeed | Authentication duration, identity provider errors, retry count |
| Search with timely results | Proportion of valid queries returning results within latency threshold | p50/p95/p99, data store query time |
| Accurate order placement | Proportion of requests creating an order in the right state | Inventory errors, payment errors, commit latency |
| Receive up-to-date data | Data freshness at the consumer | Event age, replication lag, queue depth |
| Download saved documents | Proportion of downloads completing with intact content | Storage errors, read duration, checksum mismatches |

An SLI can represent a component or a business flow. If users only care about completing payment, the most important SLI should measure the payment outcome at the transaction boundary, rather than only measuring the HTTP 200 response rate of the API Gateway.

Use internal metrics to explain root causes. For example, a drop in the checkout SLI might coincide with increased latency in the inventory service or an increased timeout rate at the payment gateway. These figures help isolate faults, but they do not replace measuring the checkout outcome itself.

## 3. Common SLI Categories

### 3.1. Availability and Success Rate

Availability expresses the ability to provide functionality when requested. For a request-processing service, you can measure the ratio of good events to total eligible events:

\[
\text{SLI}_{success} =
\frac{\text{good requests}}
{\text{total valid requests}}
\times 100\%
\]

“Good requests” must be defined by the business outcome. An HTTP 200 response can still contain a failure at the business layer; conversely, a request rejected due to invalid input data may not be a service reliability failure. Classification rules must be consistent across versions and documented clearly.

For services without continuous traffic, request ratios alone may not adequately demonstrate availability. You can use periodic synthetic checks to confirm that a critical flow can still execute. When using synthetic checks, document the frequency, execution location, test account, and scenario limitations.

### 3.2. Latency

Latency is the time from a defined start mark to a defined completion mark. You must clearly define where measurement starts and ends: at the client, gateway, or service; whether dependency wait time is included; and whether background processing time is included.

Do not rely solely on average latency. A small number of extremely slow requests can severely impact users even when the average remains low. Commonly tracked percentiles include:

- p50: half of all requests complete in this time or less.
- p95: 95% of all requests complete in this time or less.
- p99: 99% of all requests complete in this time or less.

For example, an SLO might require 99% of valid search queries to complete within 500 ms. When calculating an SLI as a proportion of good events, only queries within the threshold count as good. This approach is usually easier to relate to an error budget than setting a threshold on an average value.

### 3.3. Throughput and Load Capacity

Throughput is the number of units of work completed over a period of time, such as requests/second, transactions/minute, or events/second. Throughput should be read alongside latency and error rate. A system can achieve high throughput by accepting many requests while leaving them waiting in a queue for a very long time.

For asynchronous systems, you should also track:

- Incoming event rate and processed event rate.
- Queue depth and age of the oldest event.
- Time from when an event is created to when its business effect completes.
- Retry rate, dead-letter rate, and dropped event rate.

A short queue at the moment of observation does not prove the system is meeting deadlines if waiting events are already too old. Conversely, a queue may grow during a short load burst and still recover on time if subsequent processing speed is high enough. Therefore, SLIs must reflect the processing deadlines required by the business.

### 3.4. Correctness and Data Integrity

A service can respond quickly with few protocol errors and still produce wrong data. Correctness SLIs can measure the proportion of transactions satisfying business invariants, the proportion of records reconciled successfully, or the number of lost/duplicate data cases.

Examples for order placement:

- Each idempotency key produces at most one order-placement side effect.
- Total amount charged matches the recorded payment status.
- Confirmed orders have a matching inventory state.
- Redelivered events do not increment balances or quantities a second time.

Some properties are absolute constraints by design. If a system must not allow any duplicate charges, a “duplicate charge rate” indicator may require a threshold of 0 within the test scope, rather than an average ratio that can easily mask rare but severe defects.

### 3.5. Data Freshness and Consistency

Freshness measures the duration from when data or an event is created to when it can be read or used at the destination. This indicator matters for systems using replication, stream processing, caching, or asynchronous synchronization.

For example: 99% of profile update events appear in the analytics system within 2 minutes of source commit. This is a freshness SLI, not the request success rate of a data-writing API.

With eventual consistency, data may temporarily differ across replicas. Objectives must define the acceptable convergence window and the invariants that must still hold while waiting. You should not treat every replication delay as an error if the architecture publishes an allowable lag window; nor should you ignore cases where data fails to converge beyond that limit.

### 3.6. Recoverability

Recoverability can be measured through function recovery time, detection time, recovery scenario success rate, or tolerable data loss. RTO and RPO are typically recovery objectives at the service or business level:

- RTO (Recovery Time Objective): the maximum target duration set to restore functionality.
- RPO (Recovery Point Objective): the maximum acceptable data rollback window after recovery.

Drill results can be used to verify these two objectives. You must agree on when the RTO clock starts, when functionality is considered restored, and how the recovery data point is determined to measure RPO. Merely restarting a service process does not mean it has recovered if users still cannot safely execute transactions.

## 4. Defining Good Events, Bad Events, and the Denominator

The most common mistake when building SLIs is failing to define the denominator clearly. If each team excludes different types of errors, numbers cannot be compared and may make quality appear better than reality.

For each ratio-based SLI, describe:

1. **Unit of measurement:** request, transaction, event, user session, or time interval.
2. **Eligibility criteria:** which events are included in the measurement.
3. **Good events:** which outcomes satisfy the requirement.
4. **Bad events:** which outcomes violate the requirement.
5. **Excluded events:** which cases are out of scope and the reason for exclusion.
6. **Data source:** which metrics, logs, traces, business data, or synthetic probes provide evidence.

For example, for an order creation API:

| Field | Illustrative Definition |
|---|---|
| Unit of measurement | A valid order creation request with a unique request ID |
| Eligibility | Passed authentication and input validation per the API contract |
| Good event | Order created in the correct state and responded within 1 second |
| Bad event | Timeout, server error, wrong state response, or completed over 1 second |
| Exclusion | Invalid requests rejected according to published input rules |
| Data source | Gateway metrics joined with order state via correlation ID |

This definition is an example, not a universal rule. If users also expect validation errors to be returned quickly, the team may need another SLI for error response latency. If validation fails because the service cannot load rules, that case may be a service error and must be counted in the appropriate SLI.

Avoid excluding errors solely because they “come from a dependency.” If users call your service and it cannot complete work because a dependency failed, user experience is still impacted. You can create separate internal SLIs to identify the fault source, but end-to-end SLIs must reflect the actual outcome.

## 5. Choosing Measurement Boundaries and Commitment Scope

Commitment scope defines who or what is protected by an SLO. An SLO without clear boundaries easily leads to measuring the wrong component, missing a region, or lumping together user groups with very different experiences.

Dimensions to consider:

- **Functionality:** which API, operation, transaction, or business flow is measured?
- **Audience:** all users, a tenant group, paying customers, or internal systems?
- **Geography:** global, a single deployment region, or per region?
- **Protocol and version:** public API, legacy version, mobile app, or internal channel?
- **Time:** business hours, all times, or a specific operating schedule?
- **Dependencies:** is external service call time included in the end-to-end SLI?
- **Load type:** interactive requests, batch jobs, background tasks, or data streams?

For example, a storage service might have separate SLOs for write APIs and read APIs because the two operations have different characteristics and impacts. A region-wide SLO can also mask an outage occurring in only one zone. When experiences differ significantly across groups, split the SLI or track slices to detect issues.

Measurement boundaries should be close to where users receive the outcome. For a multi-service business flow, you can measure at the start and completion points of the transaction while collecting component SLIs for diagnosis.

~~~mermaid
flowchart LR
    A[User starts business action] --> B[API Gateway]
    B --> C[Business Service]
    C --> D[Data Dependency]
    C --> E[External Dependency]
    D --> F[Business Outcome]
    E --> F
    F --> G[End-to-end SLI]
    B --> H[Component SLIs]
    C --> H
    D --> H
    E --> H
~~~

End-to-end SLIs answer “did the user complete their work?”. Component SLIs answer “which segment is causing degradation?”. These two measurement layers complement each other.

## 6. Choosing Time Windows and Aggregation Methods

An SLO must specify the time period used for evaluation. The same SLI might pass over one day but fail over 30 days, or vice versa if there is a brief incident.

Two common window types:

- **Fixed calendar window:** for example, from the start to the end of a month. This makes periodic reporting and SLA reconciliation easy, but an incident at the month boundary may be split across two periods.
- **Rolling window:** for example, the trailing 30 days at every point in time. This continuously reflects recent quality and fits SLO alerting and operations, though you must understand how old data drops out of the window.

For request-based SLIs, aggregate by dividing total good events by total eligible events in the window. Do not take a simple average of per-minute ratios if traffic varies significantly between minutes.

Example:

| Time Interval | Good Requests | Total Requests | Ratio |
|---|---:|---:|---:|
| Minute A | 99 | 100 | 99% |
| Minute B | 9,900 | 10,000 | 99% |
| Combined two minutes | 9,999 | 10,100 | 99.000% |

In this example the ratios are identical so averaging makes no difference. However, if Minute A had 1/1 good request and Minute B had 9,000/10,000 good requests, the simple average of the two per-minute ratios is 95%, whereas the request-weighted ratio is about 90.01%. Aggregating by total events accurately reflects each request’s weight.

For time-based SLIs (such as per-minute uptime), define the time unit, how missing data gaps are handled, and state classification rules. Never automatically treat intervals without telemetry as good time. If data is missing to confirm status, mark it as missing data and have clear handling rules.

## 7. Setting SLOs and Calculating Error Budgets

An SLO typically takes the form:

> Within a defined measurement window, at least X% of eligible events must meet quality condition Y.

Example: “In every 30-day rolling window, at least 99.9% of valid profile read requests must return accurate data within at most 300 ms.”

A complete SLO should include:

- Referenced SLI.
- Target threshold.
- Measurement window.
- User, feature, and regional scope.
- Rules for eligible events and exclusions.
- Data source and handling of missing data.
- Owner and review cadence.

### 7.1. Request-Based Error Budget

An error budget is the maximum share of bad events allowed in a window while still meeting the SLO. If an SLO requires 99.9% good requests, the allowed error rate is 0.1%.

With 1,000,000 valid requests:

\[
\text{Error budget} =
1,000,000 \times (1 - 0.999) = 1,000
\]

The system can have at most 1,000 non-compliant requests in that sample and still sit right at the SLO threshold. If 700 bad requests have already occurred, the remaining budget is 300 requests. This calculation is only meaningful when the denominator and event classification rules remain consistent.

### 7.2. Time-Based Error Budget

For availability SLOs measured by time, the allowable non-compliant duration can be derived from the target percentage. For example, a 99.9% target over a 30-day window permits at most 0.1% unavailability. Over a continuous 30-day window, that corresponds to approximately 43 minutes 12 seconds.

Do not use this figure for request-based SLIs if traffic varies over time. Time-based and request-based error budgets can produce very different results.

### 7.3. Budget Consumption Rate

Burn rate describes how fast the error budget is being consumed compared to the expected pace. A brief incident can consume most of a month’s budget. Tracking burn rate across multiple windows helps distinguish a long-running low-grade error from a sudden major outage.

Interpretation examples:

- Burn rate near 1 over a long period: budget is being consumed at roughly the allowable pace.
- High burn rate over a short interval: a severe incident may be underway requiring immediate action.
- Budget nearly exhausted: the team should weigh the risk of upcoming changes and prioritize reliability fixes.

Error budgets help guide operational decisions, but they do not automatically replace business impact assessment. A rare bug affecting financial transactions may require immediate action even when plenty of overall budget remains.

## 8. SLO Scope for Multi-Component Systems

A business flow may depend sequentially or in parallel on multiple components. Even if every component has its own SLO, you cannot assume the end-to-end SLO equals the weakest component’s SLO or the average of component SLOs.

For serial components, if each component must work for a transaction to succeed and failures are independent, overall success probability can be estimated as the product of each component’s success probability. For instance, two serial dependencies each at 99.9% success yield a combined success rate of roughly 99.8001% under an independence assumption. In practice, failures can be correlated via shared networks, regions, identity systems, or infrastructure, so this calculation is only a reference model.

With parallel dependencies, retries, caching, fallbacks, or degraded modes, relationships are more complex. Measure the end-to-end outcome directly rather than deriving it from a simple formula.

One way to allocate objectives:

1. Define the end-to-end SLO from user experience.
2. Identify mandatory and optional dependencies.
3. Measure each component’s contribution to end-to-end errors and latency.
4. Set internal targets for critical components so room remains for errors in other layers.
5. Verify with end-to-end testing and operational data.

Not every component needs the same SLO. A notification service might tolerate a few minutes of delay, whereas a payment confirmation service requires tighter responsiveness. SLOs should reflect how critical each step is to the business outcome.

## 9. From SLI/SLO to SLA Scope and Commitment Terms

When SLOs serve as inputs to an SLA, carefully review terms and interpretations. An SLA may specify:

- Committed services or features.
- Applicable customers and environments.
- Target levels and evaluation periods.
- Measurement methods, data sources, and time zone.
- Pre-announced maintenance windows and valid exclusions.
- Incident notification process and response timelines.
- Remedies for missed commitments, such as service credits or contractual termination rights.

Exceptions must be defined upfront and verifiable. Do not add exclusions after an incident just to make results look better. If scheduled maintenance exists, state clearly whether maintenance is included in the denominator and how customers are notified.

An SLA must not promise an attribute the system cannot measure. If you commit to transaction completion time while only collecting gateway response metrics, the measurement source cannot prove that promise. Either add end-to-end telemetry or adjust the commitment wording.

Internal SLOs can be stricter than SLAs to provide a buffer for intervention before breaching customer commitments. The buffer should be based on technical capability and operational data, not chosen arbitrarily.

## 10. Example: Building SLIs/SLOs for a Checkout Flow

Suppose a user places an order through checkout. The flow traverses an API Gateway, Checkout service, Inventory service, Payment gateway, and order database. The business goal is that the user receives an accurate final status and is not double-charged.

### 10.1. Choosing Boundaries and SLIs

Measure from when checkout accepts a valid request until the transaction reaches a contractually resolved outcome. Do not stop measurement at the gateway response if payment and order persistence are still incomplete.

| SLI | Unit | Illustrative Good Condition |
|---|---|---|
| Checkout completion rate | Eligible transaction | Order created in the right state and payment state resolved |
| Checkout latency | Eligible transaction | Final result available within at most 2 seconds |
| Payment integrity | Processed transaction | No unexplained duplicate charges or amount mismatches |
| Order event freshness | Committed event | Event reaches consumer within the agreed time limit |

### 10.2. Setting Illustrative Objectives

| SLI | Hypothetical SLO | Window |
|---|---|---|
| Checkout completion | At least 99.9% of valid transactions complete properly | 30-day rolling |
| Checkout latency | At least 99% of valid transactions resolve within 2 seconds | 30-day rolling |
| Payment integrity | Zero unexplained duplicate charges | Continuous check and daily reconciliation |
| Event freshness | At least 99% of events reach consumer within 60 seconds | 7-day rolling |

These thresholds only illustrate how to write SLOs. Actual targets must be agreed upon with product and operations based on user expectations, load data, and acceptable risk.

### 10.3. Using SLOs to Design Tests

- **Normal load:** generate representative traffic and measure completion rate, latency, and throughput.
- **Slow payment dependency:** inject latency; verify timeouts, retries, and transaction states.
- **Inventory service failure:** verify checkout does not confirm orders with unchecked inventory state.
- **Broker disruption:** verify committed events are persisted durably and delivered once the broker recovers.
- **Database failover:** verify functionality recovers within RTO and data stays within RPO.
- **Reconciliation:** inspect orders, payments, inventory, and events to detect missing or duplicate data.

In each test, record load conditions, fault scope, measurement window, eligible event count, and evidence sources. A 10-minute test can verify behavior under fault injection, but it does not by itself prove a 30-day SLO. Operational data across the full window is the basis for concluding long-term objectives.

## 11. SLI/SLO Specification Template

Before building dashboards or alerts, write the specification in clear language. The template below can be used in design documents:

| Field | Content |
|---|---|
| Service / business name | Name of the measured capability |
| Affected users | User group, tenant, or calling system |
| Measurement boundary | Start and end points of the operation |
| SLI | Formula and unit of measurement |
| Eligible events | Rules for including an event in the denominator |
| Good / bad events | Verifiable classification conditions |
| Scope | Feature, region, version, load type |
| SLO | Threshold and time window |
| Data source | Metrics, logs, traces, business data, or probes |
| Missing data | How missing telemetry gaps are detected and handled |
| Owner | Team responsible for monitoring and acting |
| Breach action | Alerting, investigation, throttling changes, or recovery |

Hypothetical configuration example:

~~~yaml
service: checkout
sli:
  name: successful_checkout
  unit: eligible_transaction
  good_event:
    - order_state_is_valid
    - payment_state_is_resolved
  bad_event:
    - timeout
    - server_error
    - invalid_business_state
slo:
  target: 99.9%
  window: 30d_rolling
scope:
  operation: create_order
  traffic: valid_user_transactions
measurement:
  source: correlated_gateway_and_business_events
  missing_telemetry: mark_as_unknown_and_investigate
~~~

This is an illustrative structure showing the components of a specification, not a mandatory schema for any specific tool. During implementation, map fields to your actual telemetry system and verify that events correlate accurately.

## 12. Verifying the Quality of SLIs/SLOs Themselves

An SLI can follow its formula accurately and still measure the wrong thing for users. Therefore, you must also test the measurement pipeline itself:

1. **Classification check:** generate success, timeout, business error, invalid request, and unknown state cases; verify each event is placed in the right bucket.
2. **Denominator check:** compare request counts at the source against events used in calculations; detect dropped or double-counted requests.
3. **Time boundary check:** verify timestamps, time zones, rolling windows, and late-arriving event rules.
4. **Missing data check:** disable telemetry or drop an event source; confirm the system does not silently count missing data as success.
5. **Segmentation check:** compare across regions, versions, tenants, or request types to uncover issues masked by overall averages.
6. **Independent reconciliation:** compare metrics against logs, traces, and durably persisted business state.
7. **Post-change check:** when definitions, instrumentation, or service versions change, verify continuity and comparability of time series data.

Pay special attention to timeouts after the server has already committed. The client may record a failed request while the business operation succeeded. If the SLI only looks at client responses or only at server logs, figures may be undercounted or miscounted. Use correlation IDs and business data to determine the final outcome under agreed rules.

## 13. Common Mistakes When Setting SLIs/SLOs

| Mistake | Consequence | Improvement |
|---|---|---|
| Measuring only CPU, RAM, or health endpoints | Does not reflect user outcomes | Add SLIs at business boundaries |
| Using only average latency | Masks slow request groups | Track percentiles or ratio of requests within threshold |
| Unclear denominator | Reports cannot be compared | Define eligible events and exclusions |
| Excluding all dependency errors | Artificially inflated end-to-end SLI | Measure user outcome and classify root causes separately |
| Lumping all regions or tenants together | Localized outages are hidden | Track critical slices |
| SLO without measurement window | Cannot tell when it passes | Specify calendar or rolling window |
| Setting overly easy targets or lacking data | Fails to drive improvement or is unreasonably unachievable | Base on user needs and real baselines |
| Treating SLOs as SLAs | Creates wrong expectations and contractual liability | Distinguish internal targets from legal/commercial commitments |
| Treating missing telemetry as success | Overestimates reliability | Track data quality and unknown states |
| Using one SLI for all request types | Hides differences among critical operations | Split SLIs by function or criticality |

Do not game numbers by altering classification rules after every incident. Any definition change must have a rationale, approver, effective timestamp, and a plan to preserve comparability with historical data.

## 14. Service Commitment Completion Checklist

- [ ] SLIs are tied to user outcomes or business properties that need protection.
- [ ] Measurement units, start/end boundaries, and applicability scope are clear.
- [ ] Eligible events, good events, bad events, and exceptions are defined.
- [ ] Formulas have verifiable denominators and data sources.
- [ ] SLOs have thresholds, time windows, and user/feature scope.
- [ ] Error budgets are calculated properly per SLI type and measurement window.
- [ ] Dependent components have diagnostic metrics and end-to-end SLIs are measured separately.
- [ ] Missing data, late-arriving events, and duplicate requests have handling rules.
- [ ] SLAs commit only to measurable properties and have clear terms.
- [ ] Testing has verified measurements, event classification, and reconciliation against business data.

SLIs, SLOs, and SLAs create a shared language for describing service quality. SLIs tell you what is happening, SLOs define the quality level to maintain and error budgets show how much room remains, while SLAs establish commitments to customers. When measurement boundaries, denominators, time windows, and evidence sources are clearly defined, teams can design targeted reliability tests and draw data-backed conclusions.
