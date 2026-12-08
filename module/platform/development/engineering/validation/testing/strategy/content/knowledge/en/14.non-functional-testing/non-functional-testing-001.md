# Turning Speed and Capacity Goals into Performance Testing Scope

## Learning Objectives

After this lesson, learners can:

- Distinguish between latency, throughput, processing capacity, and load targets that a system needs to meet.
- Translate speed and capacity requirements into measurable metrics, thresholds, load conditions, and testing scope.
- Build a workload model from user journeys, transaction ratios, data, and peak periods.
- Select appropriate performance testing types: baseline, load, stress, spike, soak, scalability, and capacity tests.
- Identify components, boundaries, environment, data, and metrics to observe within the testing scope.
- Set pass/fail criteria considering percentile latency, successful throughput, error rate, and resource utilization.
- Analyze results to identify bottlenecks, capacity limits, and residual risks.

## 1. Why Translate Goals into Testing Scope?

Within **VALIDATION_TESTING_STRATEGY**, performance testing verifies whether the system meets agreed speed and capacity targets under defined usage conditions. A requirement like "the page must be fast" or "the service can handle many users" is not enough to plan testing. The team needs to know which operations must be fast, how many requests or transactions occur concurrently, what scale the data has, where and when measurement starts and ends, and what conditions count as passing.

If the scope only measures a single endpoint with small data, the results may not represent real journeys. If it only generates heavy load without checking business outcomes, the system might achieve a high number of requests per second while returning errors or writing incorrect data. If it only looks at average response time, slow requests that users frequently encounter can be hidden.

A good performance testing scope connects the following chain:

1. **Business and experience goals**: Which operations do users need to complete, at what times, and at what service level?
2. **Metrics and thresholds**: How are latency, throughput, error rate, concurrency, or completion time measured?
3. **Workload model**: What are the number of users, request arrival rate, journey distribution, data, and load duration?
4. **System scope**: Which components, dependencies, environment, and boundaries are included in the measurement?
5. **Method and evidence**: What are the test types, observability approach, pass criteria, and result reporting?

The goal is to prove capability in a defined context, not to produce a large load number detached from usage needs.

## 2. Distinguishing Latency, Throughput, and Capacity

Performance goals are often interrelated but measure different aspects.

- **Latency** is the time a request or operation takes to complete according to the defined measurement points. Latency directly affects users' perception of speed.
- **Throughput** is the number of requests or transactions processed in a unit of time, such as requests/second (RPS) or transactions/second (TPS).
- **Capacity** is the load level or volume of work that the system can process while still meeting established quality conditions.
- **Concurrency** is the number of operations or requests being processed at the same time. It is not synonymous with the number of logged-in users.
- **Error rate** is the proportion of requests within the measurement scope that do not complete according to the definition of success.

A system can achieve high throughput while having excessive p99 latency; it can also respond quickly at low load but start failing when request volume increases. Therefore, capacity goals usually must be paired with latency and error rate limits.

### 2.1. Average Latency Is Not Enough

Average time can hide a group of very slow requests. Percentiles are commonly used to describe the distribution:

- **p50**: 50% of observations have latency no greater than this value.
- **p90**: 90% of observations have latency no greater than this value.
- **p95**: 95% of observations have latency no greater than this value.
- **p99**: 99% of observations have latency no greater than this value.

For example, p95 of 800 ms means 95% of observations fall at or below 800 ms and roughly the remaining 5% are slower. Sample size and measurement window must be considered: p99 from a very small sample can be unstable. When aggregating data from multiple load generators or multiple time intervals, use histograms or proper percentile aggregation methods; do not average individual p95 values to infer system-wide p95.

### 2.2. Throughput Must Be Measured on Successful Work

The number of requests sent is not the same as the number of requests processed successfully. A system may receive 1,000 RPS but only complete 700 RPS and return errors or timeouts for the rest. Reports must distinguish:

- Traffic generated.
- Traffic accepted by the system.
- Number of requests completed successfully.
- Number of requests failed, timed out, rejected, or still queued.

For business systems, throughput should be measured in meaningful transactions—such as the number of orders successfully created per second—rather than only counting HTTP requests if one transaction requires multiple requests.

### 2.3. Capacity Is a Conditional Operating Point

Capacity should not be described merely as "maximum 5,000 users." You must specify:

- According to which model the load is generated.
- The ratio of operation types and data sizes.
- Maximum allowable latency and error rate.
- Resource levels and deployment configuration.
- How long the system must sustain the load.

For example, "the service processes 500 order transactions per minute" is only meaningful when specifying the read/write ratio, how a successful transaction is defined, the sustained duration, and the latency threshold. Capacity achieved for one minute may not be sustainable for one hour if queues or memory grow steadily.

## 3. Turning Requirements into Measurable Goals

A performance goal needs to be clear enough that the load designer, operator, and evaluator share the exact same measurement definition.

### 3.1. Components of a Goal

Each goal should state:

1. **Journey or operation**: Which feature, API, or transaction is in scope.
2. **Metric**: Latency, throughput, concurrency, error rate, or completion time.
3. **Threshold**: Maximum, minimum, or acceptable range.
4. **Load condition**: Number of users, RPS/TPS, operation mix, ramp-up rate, and sustain duration.
5. **Environment condition**: Application configuration, infrastructure, database, cache, network, and dependencies.
6. **Measurement window**: Warm-up time, steady-state duration, measurement interval, and sample handling.
7. **Definition of success**: Conditions counted as correct completion and which error types are included in the denominator.
8. **Evidence sources**: Load generation tools, metrics, logs, traces, and business state checks.

You can use a template sentence:

> For **[journey/operation]**, under **[workload model and environment]**, the system must achieve **[latency and throughput thresholds]**, with **[error limit]**, sustained over **[duration]**, measured at **[measurement point]**.

### 3.2. Examples of Converting Vague Statements

| Initial requirement | Points to clarify | Testable goal |
|---|---|---|
| The catalog page must be fast. | Which page, how much data, under what load, measured from where? | p95 main content load time does not exceed the agreed threshold at expected user load. |
| The API must handle high load. | Which API, successful traffic rate, error rate, and sustained duration? | The lookup API completes at least the target RPS, with p95/p99 and error rate within limits during the measurement window. |
| The system supports 10,000 users. | Concurrent users or registered accounts? How many operations does each user generate? | Sustain the number of concurrent sessions with the described behavior model and transaction mix while meeting latency and throughput goals. |
| Reports must not take too long. | Data size, freshness, completion deadline? | 95% of in-scope report jobs complete within the defined deadline on representative data sizes. |

Thresholds must be agreed upon from user needs, operational data, architecture, cost, and service commitments. Do not treat illustrative numbers as official SLOs.

### 3.3. Defining Measurement Points and Time Boundaries

Response time can be measured at multiple points:

- **Client-perceived time**: From when the user initiates an action until the required content or result is usable.
- **API response time**: From when the gateway or service receives a request until it sends the response.
- **Server processing time**: Processing time inside a component, excluding some external network latency.
- **Background completion time**: From accepting an asynchronous job until the final state is recorded.

These measurement points answer different questions. If the goal is user experience, measuring only internal processing time may miss DNS, TLS, network, asset loading, or UI rendering. If the goal is API performance, define the start and end points at the API boundary and do not mix them with client-side time.

## 4. Building a Workload Model from Real Behavior

A workload model describes how users or systems generate work. This is one of the most critical parts of testing scope: unrealistic load can produce attractive numbers with little predictive value.

### 4.1. Identifying User Groups and Journeys

List the main user groups or clients, the journeys they perform, and their relative proportions. For example, for an online store:

- Visitors browsing the catalog and searching.
- Users viewing product details.
- Users logging in and viewing the cart.
- Buyers creating orders and paying.
- Staff looking up and updating orders.

Not all groups generate the same type of load. Catalog browsing may account for most requests, while ordering occurs less frequently but involves more writes and service dependencies.

### 4.2. Defining Operation Ratios

A workload profile must describe the ratio or frequency of each behavior type. Illustrative example:

| Journey | Transaction share |
|---|---:|
| Browse catalog / search | 55% |
| View product details | 25% |
| Login / view cart | 12% |
| Create order | 6% |
| Order lookup | 2% |

The percentages above are only examples. Use logs, analytics, business data, or product owner interviews to build representative ratios. State clearly whether ratios are calculated by session, transaction, or request; the three methods can yield different results.

### 4.3. Defining Think Time and Request Pacing

Users generally do not send requests continuously like machines. They read content, think, enter data, and navigate between pages. **Think time** describes the pause between actions of a virtual user. Omitting think time can create unrealistically dense load; setting it too long may fail to reach concurrency or throughput targets.

Choose the appropriate model:

- **Closed workload model**: The number of virtual users is held constant; each user completes a cycle before starting the next. This model fits when users have response-time interaction and think time.
- **Open workload model**: New requests or transactions arrive at a specified rate, independent of system response time. This model fits simulating work arrival rates and detecting when the system cannot keep up with incoming traffic.

If the system slows down, a closed model can automatically throttle its sending rate because virtual users are waiting for responses; this can mask backlog buildup when external incoming traffic does not slow down accordingly. An open model requires controlling the dispatch schedule and accurately measuring actual emitted requests so a load generator that falls behind schedule does not falsely report target load.

### 4.4. Estimating Concurrency with Little's Law

Little's Law describes the relationship between the average number of work items in a system, the arrival rate, and the residence time:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests or work items in the system.
- \(\lambda\) is the average arrival rate (for example, requests/second).
- \(W\) is the average time a request spends in the system (seconds).

For example, if an API receives an average of 100 requests/second and each request stays in the system for an average of 0.2 seconds, the average number of requests being processed or waiting is approximately 20. This is a steady-state estimate and must use consistent measurement boundaries; it does not replace measuring actual concurrency or evaluating latency distributions.

For virtual users, you can use action cycle time and think time to estimate the required number of sessions. Do not equate the number of open sessions with the number of requests currently being processed.

### 4.5. Considering Peak Periods and Seasonality

Load can vary by hour, day, season, campaign, or event. The scope must specify:

- Normal load level.
- Expected peak load level.
- Ramp-up rate at campaign start.
- Sudden spikes from notifications or events.
- Background jobs overlapping with user traffic.
- Expected growth in the near term.

Do not use only the daily average to design tests if the system regularly experiences short but very high peaks.

## 5. Choosing Performance Test Types

Each test type answers a different question. The scope can combine multiple types depending on goals and risks.

| Test type | Key question | Load pattern | Results to observe |
|---|---|---|---|
| Baseline | How does the system behave at standard load? | Low load or repeatable baseline level | Latency, throughput, errors, and resources as a reference point. |
| Load test | Does the system handle expected load? | Ramp up to normal or peak load and sustain | Latency, successful throughput, error rate, saturation. |
| Stress test | How does the system degrade and fail beyond capacity? | Increase load past expected levels until hitting limits | Saturation point, failure modes, rejection behavior, and recovery. |
| Spike test | How does the system react to sudden load increases/decreases? | Create rapid load step changes | Stabilization time, backlog, errors, and recovery capability. |
| Soak / endurance test | Does the system remain stable over a long duration? | Hold steady load over a long period | Memory leaks, queue growth, throughput and resource degradation. |
| Scalability test | Does adding resources improve capacity? | Vary instance counts or resources across steps | Added capacity, scaling efficiency, and new bottlenecks. |
| Capacity test | What is the maximum capacity that still meets SLOs? | Increase load in controlled steps to find the highest passing level | Maximum throughput within latency/error thresholds and resource limits. |

Do not call a single run at target load a stress test if there is no step exceeding target load. Nor can maximum capacity be concluded from a single load test at one fixed level.

## 6. Defining System Scope and Measurement Boundaries

Performance testing must clarify which components participate in the results. A journey may pass through the client, CDN, gateway, multiple services, databases, caches, message brokers, and external providers.

### 6.1. In-Scope and Out-of-Scope Boundaries

Explicitly state:

- Applications, endpoints, interfaces, or journeys measured.
- Services, databases, caches, queues, and infrastructure involved.
- Whether external components are called live, via sandbox, or mocked.
- Parts excluded from scope and reasons for exclusion.
- Load generator placement and network path to the system.
- Version configuration, instance counts, resources, and autoscaling settings.

If a provider is mocked, the measurement does not include the real latency and limits of that provider. Reports must state this limitation clearly and may require a separate integration test against a sandbox or permitted environment.

### 6.2. Choosing the Test Level

- **API or service-level tests** are suitable for measuring a service or endpoint and determining component capacity.
- **Component performance tests** are suitable for measuring a component together with its required internal dependencies.
- **End-to-end performance tests** are suitable for measuring journey experience across multiple components.
- **Platform-level capacity tests** are suitable for understanding overall limits and scalability.

Do not rely solely on one E2E measurement to locate every bottleneck. When E2E is slow, component-level metrics and traces are needed to identify where time is spent.

### 6.3. Testing Background Load and Concurrent Jobs

In real environments, background jobs such as batch processing, backups, syncing, reindexing, queue consumers, or reporting jobs may run concurrently with user traffic. If they significantly affect SLOs, include them in the workload model or run a dedicated scenario to evaluate their interaction.

## 7. Designing Scenarios and Execution Phases

A performance scenario must clearly describe how load is generated and what data is used.

### 7.1. Typical Phases

1. **Precondition**: Verify environment, data, versions, configuration, and dependency state.
2. **Warm-up**: Ramp activity to warm caches, JIT compilation, connection pools, or required resources.
3. **Ramp-up**: Gradually increase load to target or test levels.
4. **Steady state**: Sustain load long enough to measure under stable conditions.
5. **Ramp-down**: Decrease load in a controlled manner.
6. **Cool-down and cleanup**: Wait for queues to drain if appropriate, collect data, and release resources.

Warm-up should not be merged into the measurement window if the goal is measuring steady state. However, if the goal is evaluating startup time or immediate post-deploy behavior, warm-up itself is part of what must be measured. The scope must state this choice clearly.

### 7.2. Scenario Description

A scenario should include:

- Name, objective, and related requirements/SLOs.
- Measurement start and end points.
- Workload type (open/closed), arrival rate, or virtual user count.
- Operation mix, think time, and session duration.
- Input data, record sizes, and initial state.
- Warm-up, ramp-up, steady-state, and ramp-down phases.
- Number of runs and handling of anomalous results.
- Collected metrics and stop criteria.

### 7.3. Data Must Be Representative

Data that is too small can keep caches unrealistically hot or cause queries to take trivial execution paths. Data that is very large yet unrealistic can also produce different behavior. Consider:

- Number of users, products, orders, or records.
- Distribution of popular and rare data.
- Read/write ratio and concurrent updates.
- Request/response payload sizes and uploaded/downloaded file sizes.
- Key contention, tenant skew, or data partitioning.
- Cache hit/miss behavior and data freshness.

Do not use real personal or confidential data without proper authorization and protection. Prefer synthetic data or safely processed data.

## 8. Metrics to Collect

A meaningful performance result requires combining metrics from the load side, application, and infrastructure.

### 8.1. Load Generator Metrics

- Scheduled vs. actually sent requests or transactions.
- Total throughput and successful throughput.
- Latency p50, p90, p95, p99, and max where meaningful.
- Error rate, timeouts, connection failures, and rejected requests.
- Active virtual users or in-flight requests.
- Duration of each journey and critical step.

Load generators must have sufficient capacity to produce the required load. If load generator CPU or network saturates before the system under test, results do not represent application capacity. With multiple generators, synchronize clocks and aggregate data properly.

### 8.2. Application and Service Metrics

- Processing time by endpoint or transaction.
- In-flight requests, active threads/workers, and connection pool usage.
- Error rates by type, timeouts, and retries.
- Query latency, lock waits, and connection waits.
- Queue depth, message age, and consumer processing rate.
- Cache hit ratio, evictions, and cache access latency.
- Dependency call duration and error rates per dependency.

### 8.3. Infrastructure Metrics

- CPU, memory, garbage collection, and pause counts/durations.
- Disk I/O, IOPS, capacity, and storage latency.
- Network throughput, connections, retransmissions, and packet loss where observable.
- Instance counts, autoscaling events, and per-node utilization.
- Database CPU, active connections, locks, slow queries, and replication lag.
- Container restarts, throttling, quotas, or resource limits.

### 8.4. Business Metrics

Do not measure servers alone. Track completed business transactions, orders created, payment success rate, pending tasks, and data correctness after load runs. A system may respond quickly while failing to produce valid business outcomes.

## 9. Defining Pass Criteria and Stop Conditions

Pass criteria must reflect speed, capacity, and correctness simultaneously. Example of composite criteria:

- Successful throughput meets at least the target level during the steady-state window.
- Journey p95 and p99 remain within agreed thresholds.
- In-scope error rate does not exceed the limit.
- No data discrepancies or business invariant violations occur.
- Queues and resources do not grow continuously to a point causing degradation after the measurement window.
- The system recovers to a stable state after load decreases.

Thresholds must come from requirements or be agreed upon by service owners prior to execution. Do not change thresholds after seeing results just to turn a failed run into a pass.

### 9.1. Safe Stop Conditions

For stress, spike, or load tests in environments that could affect others, define stop thresholds in advance, such as:

- Error rate exceeds the safety threshold for a specified duration.
- Latency exceeds recoverable levels or the system becomes unresponsive.
- Database, queue, CPU, or memory reaches dangerous limits.
- Risk of impacting other tenants, services, or teams.
- Transactions or side effects occur outside permitted scope.

Observers must know how to stop the load, notify stakeholders, and verify the system returns to normal. Do not run heavy load on production or third-party services without appropriate scope and authorization.

### 9.2. Do Not Pass Based on a Single Good Metric

For example, if throughput passes but p99 exceeds the threshold, the goal is not met. Low latency with a high error rate is also a failure. Low resource usage while queues grow continuously may indicate the system is accumulating unprocessed work. Evaluate the full set of defined criteria.

## 10. Preparing the Performance Test Environment

The environment can significantly alter results. Configuration must be recorded for comparison and reproducibility.

### 10.1. Production Parity

The ideal environment should resemble production in:

- Architecture, application version, and runtime configuration.
- Machine types, CPU, memory, storage, and network.
- Instance counts, autoscaling, load balancers, and caches.
- Database, schema, indexes, and data size.
- Dependent services, API versions, and rate-limit policies.
- Security settings, TLS, and authentication mechanisms that impact performance.

If the environment is smaller than production, document the differences and avoid mechanical linear extrapolation. Capacity does not always scale proportionally with CPU or instance counts due to locks, networking, databases, and shared bottlenecks.

### 10.2. Controlling Noise

- Restrict unrelated tasks during measurement.
- Record backup schedules, batch jobs, deployments, or other teams' activities.
- Verify load generators are not resource-constrained.
- Check clock synchronization across components being correlated.
- Use identical configuration and data when comparing two versions.
- Run enough repetitions to understand variance.

If noise cannot be eliminated, the report must describe its impact and the limits of conclusions.

### 10.3. Cache Warming and Initial State

Cold cache and warm cache can yield very different results. Clarify which state the goal measures. If users frequently access fresh data after deployment, a cold-cache scenario is needed. If the goal is steady daily load, warm up before the measurement window. Similarly, connection pools, JIT, and autoscaling may require stabilization time.

Do not merge results from different cache states into a single metric if they represent distinct usage conditions.

## 11. Analyzing Results and Finding Bottlenecks

When a goal fails, do not immediately conclude that more servers are needed. Identify the limiting component and the relationship between load, latency, throughput, and resources.

### 11.1. Reading Trends Across Load Levels

Observe as load increases:

- Does successful throughput scale proportionally?
- Does latency rise gradually or jump sharply after a load point?
- At what level do error rates and timeouts begin to climb?
- Do queues grow faster than consumer processing rates?
- Are CPU, memory, disk, network, or database saturated?
- When load drops, does the system return to a steady state?

If throughput stops increasing despite rising load, the system may have hit a saturation point. If latency spikes and queues lengthen, downstream components may not be keeping up with the arrival rate.

### 11.2. Common Bottleneck Patterns

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| High CPU and flat throughput | CPU-intensive algorithms, serialization, contention, or excessive threads | CPU profiling, flame graphs, lock and worker count inspection. |
| Continuously rising memory | Memory leaks, unbounded caches, or long-lived object retention | Heap profiles, GC logs, cache eviction, and soak tests. |
| Slow database | Missing indexes, locks, connection pool limits, or I/O | Slow queries, execution plans, lock waits, connections, and storage. |
| Continuously growing queues | Insufficient consumer capacity or slow dependencies | Queue depth, message age, producer/consumer throughput, and retries. |
| High p99 with good p50 | Slow code paths, skewed data distribution, GC pauses, or dependency tail latency | Analyze per-request traces, data skew, and dependencies. |
| Errors rising under high load | Connection, thread, quota, or service-limit exhaustion | Error codes, resource saturation, rate limits, and timeout chains. |
| Saturated load generator | Insufficient generator workers, CPU, or network | Distribute across multiple generators, monitor generators, and verify dispatch pacing. |

Symptoms only suggest causes. Combine metrics, logs, traces, and profiling to confirm.

### 11.3. Tracing Time Across Multiple Components

For multi-service journeys, distributed tracing breaks duration down into spans. For instance, a 1.2-second API call might consist of 30 ms at the gateway, 100 ms in the Order service, 700 ms in database queries, and 300 ms calling the Payment provider. These numbers only illustrate the analysis method; avoid summing parallel spans as if they always execute sequentially.

Correlation IDs or trace IDs must propagate across components to link a transaction. Do not log sensitive data into spans or logs merely for debugging convenience.

## 12. Reporting Results and Conclusion Boundaries

A performance report should help readers understand the test conditions, results, and how representative the measurement is.

Minimum contents:

1. Goals, SLOs, and journey/API scope.
2. Application version, infrastructure configuration, and environment.
3. Workload model, data, generator count, arrival rate, and run duration.
4. Warm-up, ramp-up, steady-state, and ramp-down phases.
5. p50/p90/p95/p99 latency, sent and successful throughput, and error rate.
6. Application, database, queue, cache, and infrastructure metrics.
7. Business and data reconciliation results.
8. Bottlenecks, verified hypotheses, and open questions.
9. Pass/fail criteria and deviations from targets.
10. Environment limitations, noise, mocked dependencies, and residual risks.

Conclusions should state clearly which goals the system met, under what conditions, and what has not been proven. A successful run at 100 RPS does not prove the system can handle 500 RPS. A measurement against a sandbox does not prove production provider latency.

## 13. End-to-End Example: Scoping Performance for an Online Store

Suppose an online store wants to ensure product browsing and ordering perform well during a promotion. The team agrees on the following illustrative goals:

- Search API: p95 no higher than 400 ms at 300 RPS.
- Product detail API: p95 no higher than 500 ms at 200 RPS.
- Order confirmation journey: p95 no higher than 2 seconds at 40 transactions/second.
- In-scope technical error rate does not exceed the threshold approved by the service owner.
- Successful order transactions must create exactly one order, with accurate totals and appropriate payment status.

These numbers are examples illustrating how to define scope, not default recommendations.

### 13.1. Workload Model

The team uses analytics data to build journey ratios, then defines a workload covering search, product detail views, login, cart views, and order placement. Load ramps up to peak levels, holds during the measurement window, and includes a separate spike scenario for the promotion launch.

The team also specifies product catalog size, cache hit/miss query ratio, historical order volume, and customer distribution. Test data is synthetic, reproducible, and contains no real personal information.

### 13.2. Test Types

1. **Baseline**: Run at low load to validate the environment and gather reference metrics.
2. **Load test**: Ramp to peak load and verify latency, successful throughput, and error rate.
3. **Spike test**: Rapidly surge search and product view traffic over a short period, observing autoscaling and queues.
4. **Stress test**: Push load beyond targets to determine saturation point and rejection behavior.
5. **Soak test**: Sustain representative load long enough to detect memory leaks or queue buildup.
6. **Capacity test**: Step up load incrementally to find the highest level still meeting established SLOs.

### 13.3. Observation Scope

- Generator: actually sent requests, percentile latency, throughput, and errors.
- Gateway and services: per-endpoint timing, connections, threads, timeouts, and retries.
- Database: query latency, connection pools, locks, and I/O.
- Cache: hit ratio, evictions, and latency.
- Payment provider: response time, errors, and sandbox limits; clearly noted if mocked.
- Business: successfully created orders, order totals, duplicate transactions, and final states.

### 13.4. Conclusion Criteria

The team concludes pass only when every latency and throughput goal passes during the measurement window, the error rate stays within limits, business data is accurate, and the system shows no signs of sustained degradation. If the search API passes but the ordering journey fails due to database locks, the report must state that result and bottleneck separately rather than concluding overall that the system passed performance testing.

## 14. Common Mistakes

- **Goals using only "fast" or "high load"**: Impossible to design consistent measurements. Define metrics, thresholds, and conditions.
- **Equating logged-in users with concurrent users**: Session counts do not indicate operation rate. Describe behavior, think time, and arrival rate.
- **Measuring only sent requests**: Outbound load may be high while the system fails to complete work. Measure successful throughput and error rate.
- **Looking only at average latency**: Slow experiences at p95/p99 are masked. Track percentiles and sample counts.
- **Generating unrealistic load**: Data, operation ratios, and peak periods are unrepresentative. Build workloads from analytics or business data.
- **Not monitoring load generators**: Saturated generators skew results. Monitor generator resources and actual dispatch rates.
- **Using a different environment without disclosure**: Results are misextrapolated. Document configuration and environment limitations.
- **Ignoring business data**: High throughput with incorrect orders or states. Verify postconditions and invariants.
- **Running stress tests without stop thresholds**: Can affect shared environments or external services. Plan safety controls before execution.
- **Concluding capacity from a single load level**: Saturation point has not been found. Step up load in a controlled manner and measure the highest level still meeting SLOs.
- **Changing thresholds after seeing results**: Undermines objectivity of the check. Agree on criteria prior to execution.

## 15. Process for Turning Goals into Performance Testing Scope

Teams can follow this sequence:

1. **Clarify business goals**: Identify critical journeys, peak periods, and impact if slow or unable to process.
2. **Define metrics**: Select latency, throughput, concurrency, error rate, and completion time; state measurement points and formulas.
3. **Set thresholds and conditions**: Agree on SLOs, load, data, environment, and measurement window.
4. **Build workload model**: Describe user groups, operation mix, think time, arrival rate, and seasonality.
5. **Select test types**: Baseline, load, stress, spike, soak, scalability, or capacity based on the questions to answer.
6. **Lock boundaries and dependencies**: Identify live, sandbox, mocked components, and out-of-scope parts.
7. **Prepare environment and observability**: Check generators, config, data, metrics, logs, traces, and stop conditions.
8. **Execute in phases**: Warm-up, ramp-up, steady state, ramp-down, and cleanup as planned.
9. **Evaluate multi-dimensionally**: Cross-check latency, successful throughput, errors, resources, and business outcomes.
10. **Report and improve**: State bottlenecks, conclusion limits, residual risks, and re-test after optimization.

## 16. Self-Check

Before approving performance testing scope, ask yourself:

- Are speed and capacity goals tied to specific journeys or APIs?
- Have metrics, thresholds, measurement points, and measurement windows been defined?
- Is throughput calculated on successful work?
- Does the workload model reflect operation ratios, think time, and peak periods?
- Has concurrency been distinguished from logged-in user counts?
- Do the chosen test types answer the right questions about load, stress, spike, soak, or capacity?
- Are the environment, data, and load generators sufficiently representative and documented?
- Are application metrics, infrastructure metrics, and business outcomes collected?
- Were pass criteria and stop conditions agreed upon before running?
- Does the report state limitations and what has not been proven?

## Conclusion

For performance testing to provide value, speed and capacity goals must be translated into concrete metrics, thresholds, workload models, system boundaries, and measurement conditions. Scope must reflect user behavior, distinguish latency from throughput and capacity, and simultaneously track errors, resources, and business outcomes. By selecting the right test types, preparing a representative environment, setting criteria prior to execution, and clearly reporting limitations, teams can reliably evaluate how well the system meets performance needs.
