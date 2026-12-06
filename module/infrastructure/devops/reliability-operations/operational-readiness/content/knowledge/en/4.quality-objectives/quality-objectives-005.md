# Defining Latency, Availability, Throughput, and Accuracy Requirements

Quality objectives describe the level of service required so users can complete their work with predictable reliability. In **DevOps Reliability Operations – Operational Readiness**, teams must translate expectations such as "the service must be fast, stable, and process correctly" into measurable targets for latency, availability, throughput, and accuracy/correctness. These targets serve as the foundation for system design, load testing, dashboard and alerting setup, capacity planning, and deciding whether a service is ready for production.

No single set of numbers fits every service. An internal lookup API, a payment system, and a data-processing platform face different disruption impacts. Targets must derive from user journeys, business commitments, data risks, traffic patterns, and verified technical capacity. Teams must state the measurement method, scope, time window, and accountable owner for each target; without those elements, specified numbers are hard to operationalize.

## The Four Quality Dimensions to Define

| Dimension | Key Question | Example Target |
|---|---|---|
| Latency | How long must users wait for an operation to finish? | p95 response time of the order-creation API under 300 ms |
| Availability | When users need the service, what ratio of requests or time is it functional? | 99.9% of valid requests processed successfully over a 30-day window |
| Throughput | How much work can the service complete per unit of time at required quality? | Sustain 400 successful transactions per second under the defined workload |
| Accuracy (correctness) | Do returned results and business states conform to defined rules? | At least 99.99% of transactions recorded accurately without losing or duplicating confirmed transactions |

These four dimensions are interconnected. As load grows, queues lengthen and increase latency; exceeding timeouts reduces availability. If a system tries to increase throughput by skipping checks or processing unsafely, correctness can suffer. A service with high HTTP success rates that returns incorrect account balances still fails to deliver the quality users require.

Therefore, do not optimize a single metric in isolation. Objectives should be evaluated as a cohesive set reflecting business journey quality and the trade-offs the organization accepts.

## Distinguishing SLI, SLO, and SLA

These three terms frequently appear together, yet play distinct roles:

- **SLI (Service Level Indicator):** a metric measuring a quality dimension. Examples: ratio of valid requests processed successfully, p95 latency, or ratio of transactions matching business rules.
- **SLO (Service Level Objective):** an internal target set for an SLI over a time window. Example: at least 99.9% of valid requests succeeding over 30 days.
- **SLA (Service Level Agreement):** a service commitment with customers or partners, potentially including support terms, service credits, or contractual obligations.

SLOs are usually tight enough to help teams catch degradation before breaching an SLA. An SLA does not automatically become an SLO; the organization must establish corresponding internal measurement methods, scopes, and response procedures. A percentage figure without a clear SLI definition and measurement window is not yet a complete operational objective.

## Starting from User Journeys and Criticality

Before picking numbers, identify which jobs the service performs and what happens when those jobs become slow, fail, or return wrong results. One platform may contain multiple flows with differing quality requirements:

- Catalog browsing can tolerate slightly higher latency and use caching.
- Order creation requires fast enough responses so users know their transaction was received.
- Payment confirmation requires unambiguous state, avoiding duplicate records or reporting success before confirmation.
- Summary reporting can run in the background and finish over a longer duration, provided data is fresh enough and outcomes are accurate.

Map out business flows, identify the start and end points of each operation, affected users, criticality, and relevant dependencies. Then categorize by impact level—such as critical, high, standard, or best-effort per organizational conventions. Classification helps decide which flows need dedicated SLOs, what redundancy is required, and which findings can block deployment.

Do not assign the same SLO to every endpoint simply because they live in the same service. If operations have distinct characteristics and impacts, measure them separately or group them into meaningful journeys. Aggregate metrics can mask degradation on a critical flow while low-priority endpoints remain healthy.

## Defining Latency Objectives

Latency is the duration from a defined start milestone until a user or system receives the needed outcome. For synchronous APIs, measurement typically runs from when the gateway or application receives the request until the response completes. For asynchronous tasks, measure acceptance acknowledgment separately from the time between enqueueing and job completion.

### Using Percentiles Rather Than Averages Alone

Latency typically has a skewed distribution: most requests are fast, while a small fraction can be much slower. Averages conceal that slow group. Commonly used percentiles:

| Metric | Meaning |
|---|---|
| p50 | Half of requests complete in this time or less; represents typical experience |
| p90 | 90% of requests complete in this time or less |
| p95 | 95% of requests complete in this time or less; commonly useful for tracking most user experiences |
| p99 | 99% of requests complete in this time or less; sensitive to slow requests in the distribution tail |
| Max | Highest observed value; easily skewed by single outliers, yet helpful in incident investigations |

For example, a p50 of 80 ms with a p99 of 2.5 seconds shows that typical experience is brisk while a subset of requests waits significantly longer. Relying on averages alone misses tail issues. Pick percentiles suited to traffic volume and impact; p99 on a very low-traffic endpoint can fluctuate widely due to small sample size.

### Defining the Measurement Clearly

A latency objective must state:

- **Scope:** which endpoint, journey, or task type is measured.
- **Start and end points:** from gateway, application, or user action; synchronous response vs. business completion.
- **Unit:** milliseconds or seconds.
- **Percentile and window:** e.g., p95 across 5-minute intervals, rolled up to a 30-day SLO evaluation.
- **Load conditions:** workload mix, deployment region, payload sizes, and dependencies.
- **Timeout and error handling:** timed-out requests must be recorded as failures for the relevant indicator, not silently dropped from measurements to make latency look better.

For asynchronous tasks, two durations usually need separate tracking:

1. **Acknowledgement latency:** time from request submission until the system confirms safe receipt.
2. **Completion latency:** time from receipt until the job finishes and its status can be verified.

For instance, an API accepting a report export request might respond in 100 ms while the report is only ready 4 minutes later. Measuring only API response time misses the complete user experience.

### Selecting Thresholds Based on Real Needs

Latency thresholds should derive from user expectations, downstream steps in the journey, and dependency limits. An illustrative example for an order-creation API might be p95 under 300 ms and p99 under 800 ms at defined peak load. These are not universal benchmarks; teams must validate them with production data or representative tests.

If targets are overly tight relative to user benefit, infrastructure costs and complexity can climb without matching experiential gains. If targets are too loose, users can suffer unacceptable wait times even while the system is marked "passing."

## Defining Availability Objectives

Availability describes whether users can use required capabilities when they need them. For request-driven services, it can be measured as the ratio of eligible requests handled successfully. For continuously running components, it can be measured as uptime ratio. Choose a model aligned with service behavior and do not mix the two without stating so clearly.

### Request-Based Success Rate

A common definition is:

~~~text
Availability (%) =
  successful valid requests
  / total valid requests
  × 100
~~~

The team must define what counts as valid and successful. For example, an invalid-input request sent by a user may not count as a service availability failure; a 5xx error, timeout, or internal error preventing completion typically counts as failure. Classification rules must be applied consistently, avoiding dropping failed requests from the denominator just to inflate success rates.

### Time-Based Availability

For time-based measurement:

~~~text
Availability (%) =
  (eligible time - outage time)
  / eligible time
  × 100
~~~

State clearly how an interval is classified as an outage: is the entire service unreachable, or is a critical function unable to complete? An endpoint may return HTTP 200 while failing to create transactions; hence synthetic checks should verify user journeys or essential business outcomes rather than probing network ports alone.

### Understanding Percentage Levels

Assuming a continuous 30-day window, the approximate downtime budgets correspond to:

| Availability Target | Max Downtime in 30 Days |
|---|---:|
| 99% | 7 hours 12 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19 seconds |

These values are mathematical conversions for a 30-day month and do not account for specific SLA formulas, maintenance windows, or contractual exclusions. When evaluated by requests, the error budget depends on total request count and traffic distribution; one peak minute affects far more requests than one off-peak minute.

### Distinguishing Component Availability from Journey Availability

An API may stay healthy while users still cannot finish transactions because the database, identity system, or payment provider is failing. Therefore, beyond individual component availability, measure the ability to complete critical journeys from the user's perspective. Dependency maps help identify which components sit on the mandatory path and which can degrade without breaking core functionality.

For certain functions, a degraded mode is acceptable. For instance, users might view cached data while an analytics service is temporarily down, though they cannot confirm write transactions. Where degraded mode is accepted, specify which functions remain operational, which data may be stale, and how full state is restored.

## Defining Throughput Objectives

Throughput is the volume of work a service completes per unit of time. Depending on the system, units may be successful requests/sec, transactions/sec, records/sec, jobs/hour, or MB/sec. Distinguish between:

- **Offered load:** volume of work sent to the system.
- **Accepted rate:** volume of work the system accepts for processing.
- **Completed throughput:** volume of work actually finishing successfully.

If queues grow continuously, accepted rate may be high while completed throughput lags behind offered load. Consequently, throughput targets must tie to completion state and quality, not just received requests.

A throughput objective must specify:

- Work type and counting unit.
- Baseline load, peak load, bursts, and sustained duration.
- Workload mix, payloads, and concurrency.
- Latency, error rate, and correctness thresholds to maintain while delivering that throughput.
- Headroom levels and behavior when a dependency degrades.

For example, "handle 400 transactions/sec" is incomplete. A better specification is: "complete at least 400 valid transactions/sec for 60 minutes under the defined workload mix, keeping p95 latency under 300 ms, error rate below 0.1%, zero unbounded backlog growth over time, and transaction outcomes matching business rules." Numbers are illustrative and must be confirmed through testing.

### Verifying Sustainable Throughput

Load tests should reproduce expected traffic rhythms and workload composition. Stress tests find breaking points and degradation behavior; spike tests evaluate response to rapid surges; soak tests uncover long-duration issues like memory leaks or connection exhaustion. For services with multiple dependencies, test paths through dependencies and quota limits as well.

As throughput increases, track latency, error rates, CPU, memory, I/O, connection pools, worker pools, and queue depth. Saturation usually appears before total failure. Teams must identify the safe operating zone rather than setting targets right at the peak observed in a single test.

Throughput also depends on scaling behavior. If autoscaling takes several minutes to provision instances, a brief spike may end before new capacity arrives. In such cases, evaluate headroom, queuing, rate limiting, backpressure, or prioritization of critical work.

## Defining Accuracy and Correctness Objectives

In a service quality profile, accuracy must be understood in terms of business-required outcomes. It refers to **the correctness of results and data state**, not machine-learning model accuracy unless the service actually performs prediction.

Questions to answer include:

- Do responses reflect accurate state and source data?
- Are transactions recorded completely, exactly once per business semantics, without conflicting states?
- Are calculations, pricing rules, taxes, balances, or authorization rules applied correctly?
- Does data across components converge within the permitted time?
- When retries, timeouts, or disconnects occur, can the system determine whether a transaction completed?

### Defining Units and Verification

Correctness must have a denominator, accuracy conditions, and verification methods. For example:

~~~text
Accurate Transaction Rate (%) =
  transactions verified accurate per business rules
  / total eligible transactions verified
  × 100
~~~

For an order-processing system, teams can verify quantities, prices, taxes, totals, payment status, and consistency between orders and inventory records. For inventory management, define concurrency rules and how two transactions competing for the same item are handled. For sync tasks, measure complete record transfer rate and convergence latency.

Certain high-impact errors should not be masked by aggregate percentages. Losing a confirmed transaction or double-recording a payment may require a zero-tolerance threshold within a specific control scope, alongside detection and exception-handling mechanisms. Teams must highlight critical invariants and reconciliation processes separately rather than relying only on a blanket percentage.

### Separating Correctness from Data Freshness

Data can be accurate yet stale, or fresh yet wrong. For example, a dashboard showing accurate numbers from 10 minutes ago may fail real-time inventory tracking needs. Therefore, for asynchronous flows or replicated data, set separate freshness objectives:

- Latency from event creation until destination data updates.
- Ratio of records synchronized within the allowed timeframe.
- Time to detect and resolve discrepancies.
- Reconciliation capability to identify missing, duplicate, or wrong records.

Correctness and freshness are separate metrics, even though both jointly shape experience quality.

## How to Build a Quality Objectives Set

A practical workflow can follow these steps:

### 1. Identify Critical Business Flows

List user journeys, transaction types, and mandatory dependencies. Document the consequences of slow, failed, or wrong operations. Prioritize flows affecting data, money, access rights, or core operations.

### 2. Select Appropriate SLIs for Each Flow

Pick metrics that directly measure user-perceived quality. For instance, measure order-creation success rate rather than running pod counts; measure report completion time rather than API acceptance time alone; measure accurately reconciled transactions rather than raw HTTP 200 counts.

### 3. Define Measurement Methods and Time Windows

Specify metric sources, measurement points, denominators, exclusion rules, percentiles, units, deployment regions, and handling of missing telemetry. Choose windows matching detection speed and business cycles—such as rolling 5 minutes for rapid alerting and 30 days for monthly SLOs.

### 4. Gather Baselines and Understand Distributions

Use existing production data, synthetic monitoring, logs, traces, test results, and input from business teams. Break down by endpoint, region, user tier, and peak hours. Inspect special-event periods to avoid basing objectives on a single ordinary day.

### 5. Propose Thresholds and Align with Stakeholders

Product/business owners confirm user expectations and business impact; service owners hold overall accountability; SRE/operations assess measurability, alerting, and operability; development teams confirm technical feasibility. Security, data, or other specialized teams participate when flows involve relevant requirements.

### 6. Test Objectives Under Representative Conditions

Run load, stress, spike, and soak tests where appropriate. Test correctness across edge cases, retries, concurrency, timeouts, and recovery. Unverified objectives must be marked as assumptions or risks—never marked met merely because configuration exists.

### 7. Establish Dashboards, Alerts, and Ownership

Every SLI/SLO needs a place to view it, a data source, a maintainer, and response guidance on breach. Alerts should reflect user impact or SLO-breach risk, with thresholds, sustained durations, routing paths, and corresponding runbooks. Avoid alerting solely on fluctuating resource metrics without clear operational actions.

### 8. Review and Update

Track SLO attainment, error budgets, incidents, and workload shifts. Adjust targets when user behavior, architecture, or business commitments evolve. Every change needs a documented rationale and history to avoid lowering targets after an incident without fixing the root cause.

## Example: Quality Objectives Set for an Order-Processing Service

Suppose an order-processing service handles order creation and status lookup. The table below illustrates how to write objectives; thresholds must be replaced with values fitting the real system.

| Flow | Dimension | Illustrative Target | How Measured |
|---|---|---|---|
| Order creation | Availability | At least 99.9% of valid requests complete successfully over a 30-day window | Successful requests / total valid requests at gateway reconciled with order-creation events |
| Order creation | Latency | p95 under 300 ms and p99 under 800 ms at defined peak load | Latency histogram from gateway receipt until safe confirmation response |
| Order creation | Throughput | Sustain 400 completed transactions/sec for 60 minutes under test workload mix | Count completed transactions while tracking queues, errors, and saturation |
| Order creation | Correctness | At least 99.99% of transactions verified accurate; zero lost confirmed transactions or unhandled duplicates | Reconciliation across orders, payments, inventory, and business events |
| Status lookup | Latency | p95 under 200 ms under defined normal and peak load | Latency histogram by endpoint and region |
| Status lookup | Availability | At least 99.9% of valid requests succeed over a 30-day window | Request success rate, synthetic journey checks |
| Status sync | Freshness | 99% of updates appear in read systems within 30 seconds | Time from source event until destination state is readable |

These objectives alone do not prove readiness. The team must still verify production measurement works, test loads are representative, dependencies behave properly, and procedures exist when targets are breached. If transactions include asynchronous steps, distinguish when the API acknowledges receipt from when the order actually finishes.

## Error Budgets and Trade-offs Between Objectives

When an SLO is set as a good-event ratio over a window, the remainder can be viewed as an error budget. For instance, a 99.9% request-based availability SLO allows at most 0.1% of eligible requests to fail within that window. Error budgets help teams discuss change risk, weigh reliability against release speed, and decide when to slow down changes to address failure causes.

Error budgets are useful only when SLIs are accurately defined and data is reliable. For multi-flow services, a single aggregate budget may hide failures on critical paths. Separate SLOs and corresponding error budgets may be needed for critical journeys.

Objectives can also conflict:

- Reducing latency may require extra capacity, caching, or skipping steps; caching can make data staler without an appropriate freshness policy.
- Increasing availability may require redundancy and failover; distributed systems must then weigh consistency during network partitions.
- Raising throughput via batching improves efficiency, yet extends completion time for individual tasks.
- Strict correctness checks can add latency, while skipping checks risks discrepancies or data loss.

Teams must document accepted trade-offs, business rationale, and controls. For payments or critical data writes, correctness can outweigh shaving a few milliseconds off response time. For public content reads, caching may be appropriate if freshness is clearly defined.

## Incorporating Quality Objectives into Operational Readiness Reviews

In ORR, quality objectives must be accompanied by evidence showing the system can measure and sustain them. Reviewers should verify:

- Critical flows and SLIs/SLOs are agreed upon by the service owner and business owner.
- Definitions of denominators, scopes, percentiles, time windows, and exclusion rules are documented.
- Dashboards display latency, availability, throughput, saturation, and correctness/freshness at required granularity.
- Alerts are tested, routed to the right on-call team, and linked to runbooks specifying actions.
- Load tests prove throughput under representative workloads while keeping latency and error rates within thresholds.
- Failure, retry, timeout, failover, and recovery tests verify transaction state is neither lost nor improperly duplicated.
- Reconciliation and discrepancy-handling processes exist; measurement data has proper access control and retention.
- Unmet or unproven objectives are logged as findings with impact, owner, due date, and risk acceptance decisions.

If a critical SLI cannot be measured, the team has no basis to prove the corresponding SLO. If throughput passes a short test while queues keep growing, sustainable capacity is unproven. If an API returns success without any way to verify business outcomes, correctness remains a gap.

An ORR outcome may be Go when critical objectives are verified; Conditional Go when residual risks have mitigations, owners, deadlines, and authorized acceptance; or No-Go when essential capabilities are missing or risks exceed acceptable levels. Decisions must record the exact version, scope, and evidence reviewed.

## Common Mistakes When Setting Objectives

- **Picking nice-looking numbers without basis:** setting 99.99% or ultra-low p95 simply because it sounds good, without understanding impact or cost.
- **Measuring only infrastructure:** low CPU or healthy pods do not prove users can finish work.
- **Using averages for latency:** masks slow requests in the distribution tail.
- **Counting accepted requests instead of completed work:** ignores backlogs and tasks failing after the API responds.
- **Omitting availability denominators:** dropping errors or timed-out requests skews SLIs.
- **Equating HTTP 200 with correctness:** protocol-level success responses can carry incorrect business state.
- **Combining all flows into one SLO:** critical paths are drowned out by high-volume low-criticality endpoints.
- **Omitting load conditions and windows:** test or dashboard results cannot be compared reliably.
- **Not verifying telemetry quality:** missing metrics, wrong labels, clock skew, or failing to capture error requests.
- **Failing to tie objectives to actions:** dashboards show numbers without alert thresholds, on-call responders, or runbooks.

## Maintaining Objectives After Entering Production

Quality objectives must be monitored continuously and reviewed whenever significant changes occur in traffic, user journeys, architecture, dependencies, deployment regions, or business commitments. After every peak period and incident, compare actual SLIs against targets, inspect error budgets, identify bottlenecks, and update capacity or runbooks if necessary.

The service owner is accountable for maintaining the objective set and coordinating with product/business owners when expectations change. SRE/operations maintain measurements, dashboards, alerts, and response workflows; development teams fix application root causes; data or security teams participate in verifying correctness and related requirements. Clear ownership ensures objectives do not become numbers nobody acts upon.

A strong set of quality objectives enables the team to answer how fast the service must be, how available it must remain, how much work it must finish under what conditions, and how accurate outcomes must be. When every objective has a measurement definition, verification evidence, an accountable owner, and a response path, objectives become practical criteria for assessing operational readiness before production and sustaining quality after handover.
