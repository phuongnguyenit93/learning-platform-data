# Building Traffic Models from Usage Demand and Growth Forecasts

A traffic model describes how usage demand translates into the work a service must process over time. A good model specifies how many users or systems call the service, what types of requests they generate, when those requests arrive, and with what payload sizes and concurrency levels. From there, teams can estimate throughput, concurrency, load on each dependency, data volume, and required resources.

In Operational Readiness, traffic forecasting is an input for assessing whether a service has sufficient capacity to serve expected demand, which limits may be hit first, and how to prepare for scaling or load shedding. A single number such as "100,000 users" is not enough to determine production configuration: 100,000 users spread evenly across the day create a very different load from 100,000 users acting simultaneously within a short window. The model must describe demand shape, request composition, short-term peaks, growth, and uncertainty.

For the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, the traffic model links user demand to SLIs/SLOs, load testing, application and dependency capacity, scaling plans, alerting, and release decisions. It must include data sources, assumptions, owners, scenarios, and an update schedule so reviewers can verify and reuse it.

## What Questions Does a Traffic Model Answer?

A model can be divided into five interconnected layers:

1. **Usage demand:** the expected number of active users, customers, devices, tenants, transactions, or integrated systems.
2. **Load-generating behavior:** usage frequency, number of sessions, operations per session, endpoint distribution, payload size, retries, and batch schedules.
3. **Time distribution:** load by day, hour, day of week, seasonality, campaigns, events, and bursts.
4. **Technical work:** requests/second, transactions/second, messages/second, concurrency, fan-out, CPU, memory, I/O, connections, and storage capacity.
5. **Growth and uncertainty:** changes in user count, behavior, features, data, integrations, and high/low scenarios within the forecast range.

The model must support concrete decisions: initial configuration, safety limits, minimum replicas, autoscaling, quotas, batch schedules, database capacity, cache, network, cost, load testing, and when to add capacity. If a figure in the model cannot be tied to data or an assumption, reviewers cannot judge how trustworthy it is.

## Distinguishing Common Quantities

Do not use users, requests, and concurrency interchangeably. Each quantity measures a different aspect.

| Quantity | Meaning | Example |
|---|---|---|
| Registered users | Total registered accounts | 500,000 accounts |
| Active users | Users with activity within a defined time period | 80,000 daily active users (DAU) |
| Sessions | Number of usage sessions; session start/end rules must be defined | 2.5 sessions per DAU per day |
| Operations per session | Number of business operations in a session | 12 operations/session |
| Requests | Number of requests sent to an interface or service | 3.6 million requests/day |
| Throughput / arrival rate | Units of work arriving or processed per unit of time | 80 requests/second during peak hour |
| Concurrency | Number of work units being processed simultaneously | Average 35 concurrent requests |
| Payload size | Size of request/response or message | Median 8 KB, p95 80 KB |
| Data growth | Amount of new data generated over time | 120 GB logical data/month |
| Peak factor | Ratio between peak load and a reference load level | 5-minute peak is 1.8x peak-hour average |

Measurement windows must be defined for active users, sessions, peaks, and throughput. DAU, WAU, and MAU are not directly interchangeable; a single user can generate multiple sessions, and each session can generate multiple requests. Requests from bots, health checks, retries, batches, or internal systems can also generate load even when they do not correspond to active users.

### Demand Is Not Synonymous with Traffic to a Single Service

One user interface operation can generate one or more requests. One gateway request can call multiple internal services, query databases, read caches, and publish messages. Therefore, edge traffic must be distinguished from internal traffic caused by fan-out.

For example, a page view operation might call a profile API, a catalog API, and a recommendation API. If one edge request generates an average of 2.4 requests to a dependency, that dependency can receive 2.4 times the corresponding edge request volume, excluding retries and background work. Model each layer separately rather than taking a single RPS number at the gateway to represent the entire system.

## Collecting Demand and Usage Behavior Data

The model should combine actual telemetry, product forecasts, and engineering assumptions. Each source has its own reliability and limitations.

### Quantitative Data Sources

- **Product analytics:** DAU/WAU/MAU, sessions, funnels, operation counts, user segments, and retention rates.
- **API gateway/load balancer:** request counts, routes, status codes, latency, payloads, clients, tenants, and traffic over time.
- **Application telemetry:** completed business operations, request fan-out, cache hits, retries, queue publish/consume, errors, and processing time.
- **Database and middleware:** query rates, transactions, connections, locks, IOPS, queue depth, message age, cache operations, and storage capacity.
- **Business systems:** orders, transactions, invoices, bookings, activated devices, or generated records.
- **Campaign and event calendars:** marketing pushes, holidays, closing periods, payroll runs, flash sales/registration openings, or partner integration schedules.
- **Customer/partner profiles:** expected tenants, committed usage levels, quotas, onboarding schedules, and contractual maximum traffic.

### Qualitative and Planning Sources

When a new service lacks telemetry, gather forecasts from product owners, business teams, pilot customers, integration teams, and architects. Interviews must be converted into measurable assumptions: active users, sessions, operations, read/write ratio, peak hours, payload sizes, and growth timeline.

Do not record "expect many users" as a capacity planning input. Document the forecast source, date provided, responsible owner, market/customer scope, estimation basis, and confidence level. If a forecast comes from a marketing campaign, obtain the budget, channels, conversion rates, and campaign timing to evaluate plausibility.

### Normalizing Data Before Use

Before aggregating, define:

- Timezone and timestamp handling; prefer UTC in measurement data.
- Counting units: requests, transactions, messages, sessions, or unique users.
- How to filter duplicate events, retries, synthetic checks, bots, and internal traffic.
- Missing data intervals, sampling, and retention limits.
- Changes in instrumentation, endpoints, or event definitions across versions.
- Segmentation by tenant, region, client, operation type, and endpoint.

Do not discard anomalous traffic simply because it inflates the peak. A retry storm or bot surge may be real load that production must withstand. Classify the cause and decide whether it represents valid demand, malicious traffic, or a system defect requiring protection mechanisms.

## Converting Usage Behavior into Traffic

A simple starting point is modeling from active users to daily requests, then distributing across time and operation types.

For a session-based model:

\[
R_{day}=U_{active}\times S_{user/day}\times O_{session}\times R_{operation}
\]

Where:

- `U_active`: daily active users.
- `S_user/day`: average sessions per active user per day.
- `O_session`: average business operations per session.
- `R_operation`: average edge requests generated per operation.

If each operation triggers multiple request types, split them by endpoint or service. This formula is an input model, not an assumption that all users behave identically. Power users, enterprise customers, automated devices, and large tenants can generate vastly different load profiles from typical users.

### Daily Traffic Calculation Example

Suppose a service has 80,000 DAU. Each user creates an average of 2.5 sessions/day, each session has 12 operations, and each operation generates an average of 1.5 edge API requests:

\[
R_{day}=80,000\times2.5\times12\times1.5=3,600,000
\]

The model estimates 3.6 million requests per day. This figure does not yet tell us peak RPS, as traffic may concentrate in specific hours. It also excludes internal requests, retries, batch jobs, health checks, or machine-to-machine integration traffic. Those components must be added separately to the model.

### Separating Request Types and Read/Write Ratios

Total request counts often hide cost differences. A cache-read request may be lightweight, whereas a transaction-write request may write to multiple tables, publish events, and call external services. Classify by endpoint or user journey:

| Request Group | Assumed Share | Characteristics to Measure |
|---|---:|---|
| Catalog data read | 45% | Cache hit ratio, response size, query rate |
| Profile/state read | 25% | Query latency, database call count, authorization checks |
| Transaction write | 20% | Transaction rate, locks, consistency, event publishing |
| Search/reporting | 10% | CPU, I/O, query complexity, payload, and execution time |

Shares must be derived from observed behavior or validated assumptions. For each group, record request rate, payload size, response size, dependency calls, error rate, and processing time. If a new feature changes the request mix, update the model even if DAU remains unchanged.

### Fan-Out, Retries, and Background Work

One edge request can generate multiple internal requests. Build a fan-out multiplier table for each dependency, for example:

| Work Source | Multiplier per Edge Request | Notes |
|---|---:|---|
| Profile service | 1.0 | Called once for each request requiring profile data |
| Catalog service | 0.8 | Only certain journeys require catalog data |
| Recommendation service | 0.3 | Can be disabled or served from cache during degradation |
| Database query | 2.2 | Average query count; separate reads/writes and query cost |
| Event publish | 0.25 | Some operations publish asynchronous events |

These multipliers are illustrative examples. If requests retry, calculate retry rates based on error conditions and retry limits. Synchronous retries can simultaneously amplify load on both client and dependency, especially when timeouts are too long or multiple layers retry at once. Background work must also be added: consumers, scheduled jobs, reconciliation, webhook retries, exports, and reports.

## Building the Traffic Shape Over Time

Daily request totals cannot replace the distribution of requests over time. Analyze at least by day of week, hour of day, and shorter intervals suited to system behavior.

### From Daily Traffic to Peak Hour

If 3.6 million requests/day are distributed uniformly, the theoretical average is:

\[
R_{avg} = \frac{3,600,000}{86,400}\approx41.7\ RPS
\]

In practice, however, users cluster into specific windows. Suppose 8% of daily requests occur during the busiest hour:

\[
R_{peak-hour}=\frac{3,600,000\times0.08}{3,600}=80\ RPS
\]

If the 5-minute peak has a factor of 1.8 relative to the peak-hour average, short-term load can reach:

\[
R_{peak-5m}=80\times1.8=144\ RPS
\]

This example illustrates how to translate daily demand into peak load. In an actual model, hourly shares and peak factors must come from telemetry or event plans rather than assuming a universal ratio across all services.

### Time Windows to Consider

- **Daily average:** useful for total cost and average capacity, insufficient for sizing peak capacity.
- **Peak hour:** used to evaluate peak-hour capacity and autoscaling.
- **1–5 minute peak:** reveals bursts, connection limits, rate limits, and queueing.
- **Second or millisecond peak:** needed for systems sensitive to bursts or tight concurrency limits.
- **Soak / sustained load:** verifies ability to sustain load over hours and uncovers memory leaks, queue buildup, or long-term resource limits.
- **Batch window:** evaluated when multiple jobs or integrations run concurrently in a scheduled window.

Choose a resolution matching your protection mechanisms. An autoscaling system that takes several minutes to add replicas cannot react in time to a 10-second burst; in that case, sufficient headroom, queueing, rate limiting, or higher minimum capacity is required.

### Seasonality, Campaigns, and Events

Traffic can vary by holidays, billing cycles, start/end of month, sales seasons, registration openings, marketing campaigns, or enterprise customer cycles. Do not extrapolate an ordinary week across the entire year if the product has clear seasonality.

Document planned events separately: start/end times, demand-generating channels, expected users or transactions, confidence levels, and risk mitigation plans. For major events, build a staged load-ramp plan: pre-warm caches, increase replicas, verify quotas, check dependencies, set stop thresholds, and assign on-call coverage.

## Estimating Concurrency and Processing Time

Throughput and concurrency are related but are not the same quantity. Little's Law describes their steady-state relationship:

\[
L=\lambda\times W
\]

Where `L` is the average number of work items in the system, `λ` is the average arrival/processing rate, and `W` is the average time a work item spends in the system. For example, if an API processes an average of 120 requests/second and average response time is 0.25 seconds, the average number of active requests is approximately 30.

Do not substitute p95 latency for `W` and treat the result as average concurrency. Percentiles are valuable for analyzing tail behavior and setting limits, but Little's Law uses mean values over the same measurement scope under steady-state conditions. For systems with queues, distinguish active executing concurrency from queued waiting items.

### Modeling by Endpoint and Dependency

For each request group, record:

- Average and peak arrival rate.
- Mean, p50, p95, and p99 processing time.
- Dependency call counts and fan-out.
- Synchronous/asynchronous ratio.
- Active connections or workers.
- Timeout, retry, error, and cancellation rates.
- Concurrency or connection pool limits.

A request with high p95 latency can hold connections or workers longer, increasing concurrency even when RPS stays constant. During load testing, monitor latency, throughput, queue depth, and saturation together. Observing CPU alone can miss connection pool bottlenecks, database locks, thread pools, or provider limits.

## Translating Traffic Models into Resource Requirements

CPU or replica counts cannot be derived from DAU alone. Combine the traffic model with test results on a representative configuration. The goal is to determine the sustainable capacity of one deployment unit, its saturation point, and how capacity scales as instances are added.

### Capacity per Replica

Suppose load testing shows one replica can stably handle 50 RPS of the expected request mix while meeting latency and error-rate SLOs. If the forecast peak is 144 RPS, the minimum number of replicas by ideal division is:

\[
N_{raw}=\left\lceil\frac{144}{50}\right\rceil=3
\]

The number 3 excludes headroom, single-replica failure, uneven load distribution, dependency limits, and autoscaling lag. If the organization targets no more than 65% utilization of measured capacity at peak, replica demand by target utilization is:

\[
N=\left\lceil\frac{144}{50\times0.65}\right\rceil=5
\]

This remains an initial estimate. Test with at least one replica lost if HA is required, verify load balancer distribution, and verify dependencies can support five replicas. Do not assume capacity scales linearly without limit as instances are added.

### Identifying Bottlenecks by Layer

End-to-end system capacity is constrained by the component with the lowest processing capacity along a journey's path. Layers that typically require separate modeling:

| Layer | Quantities to Forecast | Common Limits |
|---|---|---|
| Ingress/API gateway | RPS, connections, TLS handshakes, request size | Connection limits, rate limits, encryption CPU, rule counts |
| Application | RPS by request mix, concurrency, CPU, memory, threads/workers | CPU saturation, heap, thread pools, locks, or GC |
| Cache | Operations/s, hit ratio, key count, memory, and eviction | Memory, network, hot keys, connections |
| Database | Queries/s, transactions/s, connections, IOPS, storage, locks | CPU, I/O, lock contention, connection pools, replica lag |
| Message broker | Publish/consume rates, message size, partitions, backlog, and age | Throughput, partitions, storage, consumer lag |
| External dependency | Request rate, quota, latency, errors, and concurrency | API quotas, rate limits, vendor SLAs, network |
| Observability | Log/metric/trace volume, cardinality, retention, and ingest rate | Ingest quotas, storage, cost, and cardinality |

For each layer, account for load arriving from edge requests, fan-out, retries, and background work. For example, adding application replicas can increase concurrent database connections and overload the database before application CPU reaches its threshold.

### Headroom and Reserve

Headroom is the remaining capacity relative to expected load or operational thresholds. No single headroom percentage fits every service. Reserve levels depend on:

- Traffic volatility and predictability.
- Time required to scale out or provision new quotas.
- Service criticality and SLOs.
- Fault tolerance when losing a node, zone, or dependency.
- Elasticity of databases, brokers, and external services.
- Cost of holding idle capacity versus the impact of capacity shortfall.

Headroom must be evaluated at normal load, forecast peak, and degraded states. If a node or zone is lost, remaining components may need to absorb additional load. The capacity plan should explicitly state N+1 or failure scenarios to satisfy rather than simply dividing total cluster CPU by average load.

## Growth Forecasting

Forecasts must state the time horizon, input variables, methodology, assumptions, and uncertainty. A 12-month forecast must separate user growth from load growth per user. User count might grow 20% while a new feature increases requests per session by 40%; total load then grows faster than user count.

### Common Forecasting Methods

| Method | When Appropriate | Cautions |
|---|---|---|
| Linear extrapolation | Near-steady growth in absolute volume with suitable historical data | Does not capture percentage-based growth or saturation points |
| Compound growth | Users, data, or transactions grow by a percentage per period | Growth rates can shift; easily overstates over long horizons |
| Cohort / funnel | Products with onboarding, retention, conversion, and time-based user cohorts | Requires sufficient cohort history and consistent activity definitions |
| Business plan driven | New services with market launch, customer, or campaign schedules | Plans can change; must record source and confidence level |
| Time series | Sufficiently long data series with seasonality and repeating patterns | Must account for holidays, product changes, outliers, and step changes |
| Driver-based model | Load depends on business drivers such as orders, devices, transactions, or batches | Requires understanding conversion factors from drivers to requests and resources |

Do not adopt complex models when data is insufficient. For new services, driver-based scenarios and onboarding plans can be more transparent than a data-starved statistical forecast. Once a service has sufficient history, compare multiple methods and measure forecast error periodically.

### Compound Growth

If a quantity grows by a fixed percentage each period, the forecast formula is:

\[
D_t=D_0(1+g)^t
\]

Where `D0` is the current level, `g` is the growth rate per period, and `t` is the number of periods. For example, 80,000 DAU growing 5% per month over 6 months:

\[
D_6=80,000(1.05)^6\approx107,201\ DAU
\]

This calculation assumes a constant growth rate. Validate it against acquisition, retention, churn, and product plans; do not treat a 5% rate as a guaranteed forecast.

### Cohort and Behavioral Growth

For products with new users arriving in cohorts, active users at time `t` depend on new user volume, retention rates, and activity frequency per group. This can be modeled as:

\[
U_{active,t}=\sum_{c=0}^{t} NewUsers_{t-c}\times Retention_c
\]

Then convert active users into sessions, operations, and requests according to each cohort's behavior. New users may perform more operations in their first week, whereas tenured users show steadier behavior. Multiplying current DAU by a fixed factor risks missing behavioral shifts across the user lifecycle.

### Low, Base, and High Scenarios

Instead of providing a single figure, prepare at least three scenarios:

- **Low:** slower growth, lower conversion or usage than expected.
- **Base:** current plans and observed behavior represent the most likely outcome.
- **High:** successful campaigns, early onboarding of large customers, new features increasing usage frequency, or bursts exceeding expectations.

The high scenario need not be an absolute theoretical maximum. It should reflect a plausible scenario for designing tests and response plans. For critical services, add failure scenarios such as losing a zone, hitting a dependency quota limit, or a sudden spike in retries.

## Example Traffic and Growth Model

Suppose an API has 80,000 DAU, averaging 2.5 sessions/user/day, 12 operations/session, and 1.5 edge requests/operation. Estimated total demand is 3.6 million requests/day. Telemetry shows 8% of daily traffic concentrates in the peak hour, and the 5-minute peak is 1.8 times the peak-hour average.

| Quantity | Basis | Illustrative Result |
|---|---|---:|
| DAU | Activity data | 80,000 |
| Sessions/user/day | Average behavior | 2.5 |
| Operations/session | Average behavior | 12 |
| Requests/operation | Average edge fan-out | 1.5 |
| Requests/day | 80,000 × 2.5 × 12 × 1.5 | 3,600,000 |
| Average RPS | 3,600,000 / 86,400 | 41.7 |
| Peak-hour RPS | 8% daily requests / 3,600 seconds | 80 |
| Peak 5-minute RPS | Peak-hour × 1.8 | 144 |

The team forecasts DAU growing 5% per month. After 6 months, DAU under the compound growth model is approximately 107,201. Assuming constant behavior, the 5-minute peak scales proportionally with DAU:

\[
144\times\frac{107,201}{80,000}\approx193\ RPS
\]

However, the constant-behavior assumption must be verified. A new feature could raise requests/operation, a caching change could lower database queries, and a new enterprise customer could generate batch peaks quite unlike individual users.

Suppose load testing on a representative configuration confirms one replica sustainably handles 50 RPS with the target request mix and SLO. Maintaining a 65% target utilization gives an initial requirement of 5 replicas at current peak. For the forecast 193 RPS peak in 6 months, the corresponding estimate is:

\[
N=\left\lceil\frac{193}{50\times0.65}\right\rceil=6
\]

This replica count is an application-tier estimate only. Before finalizing capacity, the team must verify the database, cache, broker, external quotas, load distribution, and N+1 requirements. If 6 replicas exceed database connection limits, adjust pool sizing, caching, queries, or database capacity instead of simply adding more replicas.

## Validating the Model with Load Tests and Production Data

A model is a testable hypothesis. Load tests should reproduce request distribution, payloads, concurrency, peak duration, fan-out, retries, and background work. Testing only a single simple endpoint with small payloads does not represent the real request mix.

### Designing the Test Workload

A test scenario should specify:

- Request mix by endpoint and business journey.
- Arrival pattern: steady, ramp-up, burst, peak hour, or batch schedule.
- Payload and response size distributions rather than a single fixed size.
- Virtual user count, session length, think time, and concurrency.
- Cache hit/miss ratios, read/write ratios, retries, and dependency errors.
- Ramp, steady-state, peak, and soak durations.
- SLIs/SLOs and guardrails: latency percentiles, error rate, throughput, queue age, saturation.
- Stop criteria to avoid impacting shared environments or systems.

### Comparing Forecasts with Actuals

After testing or each release, compare the model against telemetry:

- Forecast vs. observed RPS and request mix.
- Forecast peak factor vs. hourly and minute-level peaks.
- Actual fan-out, retries, and dependency calls.
- Concurrency, latency, and queue depth at equivalent load.
- CPU, memory, I/O, connection pools, and quota usage.
- Data growth, log volume, and observability costs.

If discrepancies are large, investigate root causes rather than merely inflating buffer multipliers. The model may be missing a large tenant, misdefining sessions, omitting retries, experiencing increased bot traffic, seeing a shifted request mix, or suffering from data sampling. Version the model, input data, and calibration rationale so future decisions remain traceable.

### Do Not Rely on a Single Peak as the Sole Test Target

A system may survive a 5-minute burst yet degrade after 4 hours due to a memory leak or queue backlog. Conversely, it may hold steady load yet fail when a burst exceeds connection limits. Combine load, stress, spike, and soak tests according to risk.

## Managing Assumptions and Uncertainty

Every forecast has error. What matters is making uncertainty explicit and knowing what confidence level backs each decision.

Each assumption should include:

| Field | Content |
|---|---|
| ID | Stable identifier |
| Description | Assumed quantity or behavior |
| Source | Telemetry, analytics, business plan, contract, or expert estimate |
| Time horizon | Applicable data period or forecast window |
| Confidence level | High, medium, low, or quantitative range if available |
| Verification method | Testing, production measurement, product/partner confirmation, or cohort analysis |
| Owner | Person responsible for verification |
| Review date | Date or event requiring an update |
| Impact if wrong | Effect on capacity, SLOs, cost, or readiness |

Assumptions that could alter a release decision must be verified beforehand or mitigated. For instance, a vendor quota lower than forecast can render the entire model infeasible; confirm the quota or constrain the rollout. Low-impact assumptions may be accepted temporarily if they have an owner and review date.

## Linking Traffic Models to Operational Readiness

In an ORR, reviewers need to understand how the model informed configuration and test results. A documentation package can include:

- Demand sources, telemetry history, and product forecasts.
- Definitions of DAU/sessions/operations/requests and data sanitization methods.
- Request mix, fan-out, retries, batches, and peak distribution.
- Low/base/high scenarios with the forecast horizon.
- Layer-by-layer capacity model and dependency limits.
- Load/stress/soak test results tied to the release candidate and configuration.
- Headroom, N+1, autoscaling, quotas, and scaling plans.
- Dashboards, saturation alerts, queue age, and capacity trends.
- Open assumptions, owners, deadlines, and release conditions.

Key ORR questions:

1. Do demand and request mix have reliable sources, measurement windows, and owners?
2. Does the model reflect short-term peaks, seasonality, batches, and fan-out?
3. Do growth scenarios account for behavioral shifts and large customers/tenants?
4. Did load tests use a representative workload and verify SLOs at forecast peak?
5. Do databases, brokers, caches, and dependencies have sufficient capacity for application-generated load?
6. Does headroom cover scaling time and node/zone loss scenarios?
7. Were autoscaling, quotas, and limits tested at an appropriate load ramp rate?
8. Are alerts configured before saturation or queue age impacts users?
9. Is there a plan for load shedding, rate limiting, queueing, or graceful degradation if demand exceeds the model?
10. When must the model be updated and who is responsible?

If a service lacks history, an assumption- and scenario-based model can be accepted provided rollout scope is bounded, monitoring is heightened, and the model is updated with production data. If forecast peak exceeds test capability or dependency quotas remain unconfirmed, that is a readiness gap requiring an explicit decision.

## Post-Release Capacity Tracking

Capacity planning does not end at deployment. After release, teams must compare actual traffic with the model, track usage trends, and detect saturation points early.

Useful signals:

- Request rate, transaction rate, and request mix by endpoint/tenant.
- Peaks across multiple windows and traffic growth rate.
- Concurrent requests, active connections, and thread/worker utilization.
- CPU, memory, GC, I/O, disk, network, and connection pool saturation.
- Database query rate, locks, replica lag, IOPS, and storage growth.
- Queue depth, oldest message age, consumer lag, and retry rate.
- Cache hit ratio, evictions, hot keys, and memory pressure.
- External API quotas, rate limits, latency, and error rates.
- Log/trace/metric volume, cardinality, and ingest cost.

Alert on trends and time remaining before hitting limits, not just when CPU reaches 100%. For each limit, define alert recipients, runbooks, load-shedding actions, and lead time to add capacity. For example, if a database quota takes several days to raise, capacity alerts must fire well before forecasts hit the threshold within hours.

## Traffic Model Template

The YAML below illustrates a version-controllable structure. It is not a mandatory standard schema; organizations may adapt it to spreadsheets, capacity planning systems, or internal tools.

```yaml
service: example-api
model:
  version: "2026-12"
  owner: "service-owner"
  last_updated: "YYYY-MM-DD"
  forecast_horizon_months: 6
  demand:
    active_users_daily: 80000
    sessions_per_user_per_day: 2.5
    operations_per_session: 12
    edge_requests_per_operation: 1.5
  traffic_shape:
    daily_peak_hour_share: 0.08
    short_peak_factor: 1.8
    short_peak_window: "5m"
  growth:
    method: "compound"
    monthly_rate: 0.05
    scenarios:
      low: 0.02
      base: 0.05
      high: 0.09
  request_mix:
    catalog_read: 0.45
    profile_read: 0.25
    transaction_write: 0.20
    search_report: 0.10
  capacity:
    tested_rps_per_replica: 50
    target_utilization: 0.65
    dependency_limits_verified: false
  assumptions:
    - id: A-01
      description: "Request behavior per session remains stable over 6 months"
      source: "product analytics"
      confidence: medium
      owner: "product-analytics-owner"
      review_date: "YYYY-MM-DD"
  evidence:
    load_test: "link-to-test-report"
    telemetry_dashboard: "link-to-dashboard"
```

Values and links in this example are illustrative placeholders. In practice, populate real sources, forecast ranges, metric definitions, test configurations, and owners. `dependency_limits_verified: false` indicates the model cannot yet assert end-to-end system capacity until dependency limits are verified.

## Checklist for Building and Maintaining the Model

- [ ] Define model objective, service, scope, release, and forecast horizon.
- [ ] Collect analytics, gateway, application telemetry, database, broker, and business plans.
- [ ] Normalize units, timezone, measurement windows, sampling, bots, retries, and internal traffic.
- [ ] Distinguish registered users, active users, sessions, operations, requests, and concurrency.
- [ ] Convert behavior into requests/day and distribute by endpoint/journey.
- [ ] Calculate peak hour, short-term peaks, seasonality, batches, and special events.
- [ ] Model fan-out, retries, background jobs, and request mix to each dependency.
- [ ] Estimate concurrency using processing-time data and check queues.
- [ ] Verify layer-by-layer capacity with representative load tests, alongside SLOs and guardrails.
- [ ] Prepare low/base/high scenarios and document uncertainty.
- [ ] Evaluate headroom, N+1, autoscaling, quotas, provisioning lead time, and cost.
- [ ] Link assumptions to sources, owners, verification methods, and review dates.
- [ ] Store test results, dashboards, and model versions for traceability.
- [ ] Configure saturation alerts and a post-release model update schedule.

## Common Mistakes

- **Using registered account counts as a proxy for load:** many accounts are inactive and active users have varying frequencies. Use DAU/sessions/operations and behavioral segmentation.
- **Calculating only daily averages:** ignores peak hours, bursts, and batches. Analyze multiple time windows.
- **Equating edge requests with internal requests:** fan-out, retries, and background work can multiply load on dependencies. Model layer by layer.
- **Applying one request mix to all customers:** large tenants, automated clients, or new features can create different load patterns. Segment by source and journey.
- **Using p95 latency in Little's Law as average time:** produces inaccurate concurrency estimates. Use the mean for average relationships and analyze percentiles separately.
- **Extrapolating replicas linearly from a single load test:** dependencies or bottlenecks can saturate before the application. Verify each layer and N+1.
- **Forecasting growth with a single rate:** changes in retention, product, campaigns, and cohorts can alter growth rates. Use scenarios and record assumptions.
- **Ignoring vendor quotas and observability capacity:** the application may have spare CPU yet still be constrained by quotas or ingest costs. Model every critical dependency.
- **Failing to update post-release:** models quickly go stale as behavior and features evolve. Compare forecast against actuals periodically.
- **Alerting only when already overloaded:** capacity provisioning lead time may exceed the time remaining before hitting limits. Use trends and lead times to set alerts.

A reliable traffic model starts from demand and usage behavior, accurately describes time distribution, and translates into work at each system layer. When forecasts are validated by load tests and telemetry—paired with scenarios, headroom, owners, and an update schedule—teams have a clear basis for production capacity decisions and maintaining readiness as the service grows.
