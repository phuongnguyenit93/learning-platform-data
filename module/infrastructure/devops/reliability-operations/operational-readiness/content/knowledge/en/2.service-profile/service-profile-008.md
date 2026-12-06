# Defining Traffic Patterns, Peak Hours, and Business Cycles

A service profile documents how a service is used over time: who or which systems generate requests, which types of work account for most load, how traffic fluctuates, when peaks typically occur, and which business cycles shift demand. Within **DevOps Reliability Operations – Operational Readiness**, this profile helps the team understand actual and projected load before deciding production capacity, reliability targets, autoscaling mechanisms, maintenance windows, and support plans.

A figure like "an average of 100 requests per second" does not adequately describe load. With that same average, a service might receive steady traffic all day, surge many times higher at the start of business hours, or concentrate into a short burst when a batch job runs. Those scenarios exert vastly different pressures on CPU, memory, databases, queues, and dependencies. Therefore, the service profile must capture scale, composition, and temporal variation of the workload.

## What questions does the service profile answer?

A useful traffic profile should answer these questions:

- **Who generates the load?** End users, mobile apps, partners, internal services, schedulers, or data processing systems?
- **What work are they doing?** Reading data, searching, creating transactions, uploading files, sending notifications, running reports, or background processing?
- **What is the scale of the load?** Request rate, throughput, active sessions, concurrent tasks, payload sizes, and data volume.
- **When does load change?** By minute, hour, day of week, month-end, season, business deadline, or special event.
- **What happens when load increases?** How do latency, error rates, resource utilization, queues, and dependencies change?
- **How can the team forecast and control load?** Can capacity be provisioned, batch schedules adjusted, rate limits applied, autoscaling tuned, or on-call teams notified ahead of time?

The service profile connects business behavior with technical characteristics. Product or business owners explain events and the criticality of each workflow; development and SRE/operations teams translate that into measurable, testable, and operable workloads.

## Distinguishing components of a traffic pattern

Do not use a single metric to represent load. The concepts below complement one another.

| Component | Meaning | How to observe |
|---|---|---|
| Request rate | Incoming requests per unit of time, usually requests/second (RPS). | Count requests by endpoint, task type, client, or time window |
| Throughput | Amount of work completed per unit of time; e.g., transactions/sec, records/sec, or MB/sec. | Count successful completions, data read/written, or finished jobs |
| Concurrency | Number of requests, sessions, or tasks being processed simultaneously. | In-flight requests, active workers, open connections |
| Latency | Time required for an operation to complete. | p50, p95, p99 percentiles; internal processing time and dependency wait time |
| Payload and data size | Amount of data each request or task must read, write, or transfer. | Request/response sizes, record counts, file sizes |
| Workload mix | Proportion of different types of work. | Read/write ratio, search/transaction ratio, sync API/background job mix |
| Burstiness | Degree to which requests cluster within short intervals. | Per-second/minute peaks vs. baseline, variance, and ramp-up speed |
| Saturation | Degree to which a resource or queue nears its serving limit. | CPU, memory, connection pools, thread pools, queue depth, I/O, and quotas |

**Request rate is not synonymous with throughput.** One request may trigger many internal operations; conversely, a request may simply be accepted and queued for later processing. When building the profile, specify whether you are measuring incoming requests, accepted tasks, or completed business work.

**Average traffic does not reflect concurrent load.** By Little's Law, under steady-state conditions, the average number of items in a system approximately equals the arrival rate multiplied by the average time spent in the system: L = λ × W. For instance, with 80 requests/second and an average residence time of 0.25 seconds, average concurrent requests are roughly 20. When latency rises, concurrency rises even if request rate stays constant. That is why arrival rate, processing time, and queued work must all be tracked.

## Identifying load shapes to include in the profile

A service often experiences multiple load shapes simultaneously. The team must identify them to select appropriate measurement and testing strategies.

| Load shape | Characteristics | Example |
|---|---|---|
| Baseline load | Routine usage when no special events occur. | Users looking up data during normal business hours |
| Peak load | High load recurring by time of day or business cycle. | Many users logging in at start of day or submitting transactions before cutoff |
| Burst / spike load | Rapid, short-lived load surge. | A notification campaign causes many clients to call the API almost simultaneously |
| Sustained high load | Heavy load lasting long enough to expose thermal, memory, connection, or backlog issues. | Continuous data processing for several hours |
| Batch load | Many tasks triggered on schedule or by a dataset arrival. | End-of-day report aggregation, reconciliation, or data imports |
| Ramp-up load | Traffic increasing steadily over time. | User growth following a rollout to a new region |
| Mixed load | Multiple request types with varying resource costs running concurrently. | Fast read queries running alongside heavy reports and write transactions |
| Failure / degraded-mode load | Load shifts when dependencies slow down or fail, potentially introducing retries and backlogs. | Slow database causes requests to wait and clients to retry |

In particular, retries can amplify incidents. When a dependency slows down, clients or intermediate services may resend requests, increasing load precisely when processing capacity is degraded. The service profile should document timeout, retry, backoff, concurrency limits, and behavior when dependencies are unavailable, rather than capturing only normal-state traffic.

## Identifying peak hours and business cycles

Peak hours are periods when demand rises markedly above baseline. However, "peak hours" are not necessarily a single fixed window. A service may have multiple peaks by user segment, geography, feature, or business calendar.

### Common cycles

- **Intraday:** opening hours, start of workday, lunch break, end of day, system sync or batch times.
- **Weekly:** weekdays vs. weekends, Mondays, weekly cutoff days, or partner operating schedules.
- **Monthly:** start of month, paydays, billing cycles, reconciliation days, financial close, or payment due dates.
- **Quarterly and annual:** reporting, inventory audits, tax settlement, contract renewals, admissions seasons, shopping seasons, or industry peak periods.
- **Event-driven:** marketing campaigns, feature launches, mass notifications, promotions, live events, or policy changes.
- **By timezone and region:** users in different regions create offset peaks; a global service may have a continuous baseline and multiple local peaks.

Business cycles often explain *why* traffic shifts. For example, billing close can increase read queries, write transactions, and file exports; a notification campaign can trigger a burst on the notification intake API followed by load on queues and delivery services. Recording the business drivers helps teams anticipate future events and coordinate operational calendars.

Do not infer peak hours solely from a single aggregate chart. A read endpoint may peak in the morning while a write endpoint peaks late in the day. A heavy overnight report may barely raise RPS while consuming substantial CPU, I/O, and memory. Analyze by business flow, endpoint, client type, region, and critical dependency.

### Distinguishing recurring peaks from anomalies

A peak appearing regularly on monthly close may be normal business behavior. A sudden unexplained spike may be an incident, bot traffic, a retry bug, or shifted user behavior. Both must be documented, yet forecasting and response differ.

When classifying a peak, check:

1. At what intervals does it appear, and does it recur?
2. Which request types or users generate the peak?
3. Do business events, batch schedules, campaigns, or software changes coincide with it?
4. How long does the peak last, how fast does it ramp up, and how does load taper off?
5. How does it affect latency, error rate, saturation, and dependencies?

## Collecting data to build the service profile

A good profile combines technical telemetry with business calendars and context. Do not rely solely on one person's estimates or a single test run.

### Technical data sources

- Metrics from API gateways, load balancers, service meshes, or applications: request rate, throughput, latency, status codes, and payload sizes.
- Resource metrics: CPU, memory, network, disk I/O, thread counts, connection pools, workers, and queue depth.
- Logs and traces: operation types, dependency paths, wait times, errors, retries, and inter-service fan-out.
- Platform data: pod/instance counts, scaling times, quota limits, connection counts, and throttling history.
- Test results: load tests, stress tests, spike tests, soak tests, and recovery tests.

### Business data sources

- Operational and business close calendars from relevant teams.
- Transaction counts, active users, active sessions, and conversion rates over time.
- Approved campaign plans, launches, deadlines, or scheduled events.
- Forecasts for user growth, markets, data volumes, and transaction volumes.
- Partner commitments, sync schedules, and usage limits from external systems.

### Choosing appropriate time ranges and granularity

Collection windows must be long enough to observe meaningful cycles. A few hours of data may reveal intraday peaks but cannot prove weekend, month-end, or seasonal patterns. For services with monthly cycles, examine multiple close periods; for seasonal services, inspect matching periods from prior years if data remains relevant.

Granularity matters too. Daily aggregates can hide a multi-minute spike. Minute-level granularity suits analyzing short peaks, while hourly or daily data reveals long-term trends. Retain sufficiently granular data in accordance with organizational retention and privacy policies.

During analysis, check for telemetry gaps, instrumentation changes, system clocks, timezones, excluded requests, and anomalies. A dashboard counting only successful requests can cause teams to underestimate load if failed or rejected requests are excluded. Understand each metric's exact definition before comparing numbers.

## How to analyze and forecast traffic

A practical workflow can follow these steps.

### 1. Define service boundaries and workflows

Pinpoint the exact start and end points of measurement. For example, a request entering the API gateway, a request accepted by the application, a business transaction completing, and a message being processed are distinct events. Specify request types, clients, endpoints, dependencies, and background jobs in scope.

### 2. Establish baselines

Calculate or observe baseline levels over appropriate intervals. Use medians and percentiles to prevent a few anomalies from skewing typical values, while retaining maximums when evaluating spikes. Analyze weekdays, weekends, regions, and request classes with different costs separately.

### 3. Identify peaks and measure peak characteristics

Record peak rates, durations, ramp-up rates, sustained hold times, concurrent tasks, and resource usage. Examine both per-second/minute peaks and multi-hour sustained peaks. For each peak, identify business causes if applicable and observe which dependencies become bottlenecks.

### 4. Align technical data with business calendars

Cross-reference fluctuations against campaign calendars, batch schedules, payment deadlines, close dates, and other events. Consult product owners and stakeholders to confirm links. Never treat coincidence in time as causation without evidence.

### 5. Build scenario-based forecasts

Create scenarios for at least baseline load, regular peaks, special events, and projected growth. For critical systems, add burst, sustained load, batch overlap, and degraded-dependency scenarios. State assumptions about user counts, activity rates, actions per session, requests generated per action, and retry rates.

### 6. Validate forecasts

Compare forecasts against observed data after each cycle or event. Run load tests matching the profiled workload mix and ramp-up cadence. If results diverge significantly, update assumptions and capacity plans. A forecast is a model to be calibrated, not an absolute promise.

## Back-of-the-envelope calculations from business activity

Simple calculations help translate business forecasts into initial technical workloads. These are estimates only; validate them with telemetry and testing.

**Average transaction rate in a window:**

```text
Transactions/s = Number of transactions in window / Seconds in window
```

Suppose a service receives 12,000 transactions during peak hour. The average rate in that hour is:

```text
12,000 / 3,600 ≈ 3.33 transactions/second
```

If each transaction generates an average of 5 requests to the analyzed service, estimated request load is roughly 16.7 RPS before counting additional read requests, retries, or background jobs. Looking only at 3.33 transactions/second risks underestimating technical load. Actual fan-out factors should be measured from traces or logs.

**Estimating concurrency:**

```text
Average concurrency ≈ Request rate × Average latency (seconds)
```

At 16.7 RPS and an average latency of 0.3 seconds, average in-flight requests are roughly 5. If latency climbs to 1.2 seconds while request rate stays unchanged, estimated concurrency rises to about 20. Therefore, teams must evaluate wait times alongside worker and connection limits.

**Estimating by growth rate:**

If transaction volume is expected to grow at rate (g) over (n) periods, you can use:

```text
V_n = V_0(1+g)^n
```

Where (V_0) is current volume and (V_n) is projected volume. This formula only fits when assuming relatively steady compound growth. Events such as campaigns, pricing changes, market expansions, or workflow changes must be modeled separately rather than forced into a single uniform growth rate.

## Example: profiling an order processing service

Suppose an order processing service serves daytime users, an evening transaction surge, and a recurring monthly campaign. These figures are illustrative to explain the analysis method, not data from a specific production system.

| Aspect | Illustrative observation or assumption | Operational implication |
|---|---|---|
| Baseline load | 2,000 transactions/hour for most of the day | Baseline reference for capacity and dashboards |
| Daily peak | 12,000 transactions during evening peak hour | Must measure peak RPS, latency, and resources in this window |
| Request composition | Each transaction generates ~5 internal service requests | Technical workload exceeds business transaction count |
| Campaign burst | Traffic can surge rapidly within a few minutes | Requires spike tests, rate limits, queues, and scaling-time checks |
| Batch | Reports and reconciliation run at end of day | Prevent batch jobs from starving critical transaction paths |
| Degraded mode | Slow payment dependency makes requests wait and retry | Requires timeouts, backed-off retries, concurrency limits, and backlog alerts |

From this profile, the team does not simply run a single load test at 16.7 RPS. They must test realistic workload mixes, ramp-up speed, sustained duration, batch overlap, and slow-dependency behavior. If autoscaling takes minutes to add instances, a spike ramping in seconds can cause failures before new capacity arrives. The team may need headroom capacity, queues, rate limiting, or controlled graceful degradation.

## Documenting the profile into a usable artifact

The service profile should be concise enough for quick reference yet detailed enough for design, testing, and operations. A reference structure:

```yaml
service: order-processing
scope:
  entrypoint: public-order-api
  measured_events:
    - accepted_request
    - completed_order
traffic:
  baseline:
    request_rate_rps: 20
    window: "09:00-17:00 on business days"
  recurring_peak:
    request_rate_rps: 85
    window: "19:00-21:00 local time"
  burst:
    expected_multiplier: 3
    duration: "5 minutes"
workload_mix:
  reads_percent: 60
  writes_percent: 40
business_cycles:
  - event: monthly_reconciliation
    window: "last business day of month"
    impact: "higher writes and batch processing"
assumptions:
  - "Illustrative values; validate against production telemetry"
evidence:
  - "dashboard and trace query"
  - "load test report"
owner: service-team
reviewed_at: "2026-12-01"
```

Values in the example above only illustrate structure. In actual use, record units, timezones, measurement windows, data sources, service versions, endpoint scope, forecast confidence, and maintainers. Never copy illustrative numbers into production profiles.

A useful profile clearly distinguishes three types of information:

- **Observed:** measured in historical data, with timestamps and sources.
- **Expected/forecast:** projected for the future, with assumptions and forecasting methods.
- **Tested:** load levels and conditions verified in testing, with results and limitations.

These three cannot substitute for one another. Historically observed traffic does not prove the system handles that load under all conditions; forecasted load may not yet have occurred; and tests do not prove production shares the exact same workload mix or dependencies.

## Using the service profile in Operational Readiness

A traffic profile only adds value when translated into concrete operational decisions.

### Capacity and scalability

Teams use baseline, peak, burst, sustained load, and projected growth to build capacity plans. Check limits across CPU, memory, connection pools, workers, storage, network, quotas, and dependency capacity. Establish headroom suited to service criticality and scaling lead time. Do not treat historical peak as a capacity ceiling without accounting for growth and unexpected events.

### SLIs, SLOs, and alerting

The service profile helps identify load windows and critical business flows to monitor. Dashboards should show request rate, throughput, percentile latency, error rate, and saturation by endpoint or workload. Alerts must distinguish normal traffic peaks from user-impacting degradation, such as SLO latency breaches, rising error rates, or non-draining backlogs. An alert firing solely on high CPU can be noisy if high CPU is normal during scheduled batch runs.

### Autoscaling, queues, and rate limiting

To configure autoscaling, teams need to know which load signals accurately reflect demand: CPU, request rate, waiting requests, queue depth, or latency. Measure instance startup and scale-out durations to determine whether scaling keeps pace with bursts. For background workloads, queues absorb fluctuations, yet still require queue limits, backpressure policies, dead-letter handling, and backlog alerts. Rate limits and quotas protect the service from overload while prioritizing critical business flows.

### Batch, maintenance, and release schedules

Cross-check business cycles against batch, backup, reporting, maintenance, and release schedules. Avoid stacking heavy jobs onto peak windows. Where unavoidable, test resource contention and define ways to shed load or defer jobs. Change freezes or restrictions may be needed before critical business milestones per organizational policy.

### On-call and incident response

On-call teams must know which peaks are normal, which demand investigation, which batch jobs are running, and who can confirm business events. Runbooks should specify which dashboards to open, how to distinguish traffic spikes from retry storms, how to inspect queue backlogs, when to engage rate limits or pause background tasks, and when to escalate to dependency owners. On-call schedules should account for known business cycles when they elevate risk or support volume.

## Common mistakes when profiling traffic

- **Using averages alone:** overlooking peaks, bursts, concurrency, and expensive workloads.
- **Looking only at total RPS:** failing to distinguish endpoints, request types, users, regions, or read/write ratios.
- **Omitting batch jobs from the model:** scheduled jobs can consume heavy resources even when external request rates are low.
- **Omitting timezones and measurement windows:** skewing comparisons across regions or systems.
- **Using overly short data windows:** missing weekly, monthly, quarterly, or seasonal cycles.
- **Treating forecasts as actual data:** failing to document assumptions, uncertainty, and confirmation sources.
- **Ignoring retries and dependencies:** underestimating load amplification during system degradation.
- **Failing to update after changes:** user behavior, campaigns, architectures, and workload mixes evolve over time.
- **Using personal data beyond purpose:** collecting unnecessary identifying fields or retaining granular data longer than policy allows.

When using logs or behavioral data, collect only fields needed for load analysis, and apply proper access controls and retention periods. Aggregate by endpoint, client type, or time bucket instead of storing request payloads or user identifiers when unnecessary.

## Maintaining and reviewing the service profile

A service profile is a living document. Review it on a cadence matching service criticality and after changes such as feature launches, regional expansion, architectural shifts, user growth, major campaigns, batch schedule updates, or load-related incidents. After every peak season, compare forecasts with actuals, identify gaps, and update the profile.

Signals that a profile needs re-review include new peaks exceeding forecasts, shifted workload mixes, rising latency or saturation despite flat request rates, persistent queue backlogs, autoscaling falling behind load, or schedule changes by business teams. The service owner must define who maintains the data, who confirms business calendars, and who approves assumption updates.

Before a major production deployment, the team should be able to point to observed baseline and peak loads, upcoming business cycles, spike scenarios, potential dependency bottlenecks, corresponding test results, and unverified limits. When clearly recorded and kept current, the service profile becomes a dependable input for capacity planning, SLOs, alerting, runbooks, and operational readiness decisions.
