# Operating Conditions, Observation Duration, and Target Load

*Chapter: Requirements and Risks*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing uses real operational measurements and scenarios to determine whether a service can sustain its committed quality. The learning scope covers SLI/SLO targets, long-running tests, fault injection, failover, and post-incident recovery. This lesson focuses on three decisions to finalize before execution: under which conditions the system will be tested, how long it must be observed, and what load profile must be generated.

If these three decisions are unclear, results easily mislead. A low-load run in a data-sparse environment may make a service appear stable even though production would exhaust its connection pool under high load. A short run can miss memory leaks or periodic jobs. A run with traffic unlike real users can yield false conclusions about latency and load capacity.

## 1. Turn Reliability Goals into Measurable Criteria

Before designing load, define the service, business flow, and behavior considered successful. For example, for an order-creation API, an HTTP 200 response alone does not prove success if the order is not durably persisted or is duplicated. Criteria must reflect the outcome actually needed by users and dependent systems.

Core terms:

- **SLI (Service Level Indicator):** a metric measuring one aspect of a service, such as request success rate, p95 latency, timeout count, or data synchronization delay.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a defined time window, such as 99.9% of valid requests succeeding over 30 days.
- **Error budget:** the permissible error allowance under the chosen SLO and measurement method. For a 99.9% availability SLO, the corresponding error budget is 0.1% of requests over the same measurement window. Do not apply that figure mechanically to a short test run when sample size and calculation differ from the operational SLO.

| Aspect | Metrics or evidence to collect | Question to answer |
|---|---|---|
| Availability | Valid request success rate; 5xx errors; timeouts | Can the service continue serving? |
| Latency | p50, p95, p99 per business flow | Do users have to wait too long? |
| Processing capacity | Requests/second, messages/second, completed tasks | Does the service meet the target load? |
| Resources | CPU, memory, I/O, connection pool, thread pool | Is the system approaching resource limits? |
| Queues | Queue depth, oldest message age, consumption rate | Does backlog grow continuously or drain completely? |
| Data correctness | Missing/duplicate records, wrong state, wrong order, reconciliation mismatch | Does the system preserve consistency when load or faults occur? |
| Recovery | Recovery time, maximum data loss, replica state | Does the service meet the defined RTO/RPO? |

Define the denominator and scope of each metric clearly. For example, request success rate must state which request types are counted, how canceled requests are handled, and which error codes reflect service failures. Do not lump client input errors with internal errors when the two have different meanings. For latency, monitor percentiles instead of only averages, because a small group of very slow requests can be hidden inside an average.

Test pass criteria must be written before execution. A good criterion reads: “At 150 requests/second with the specified business-flow distribution, Order Creation API p95 does not exceed 300 ms, timeout and server-error rates do not exceed agreed thresholds, no duplicate orders occur, and queues return to baseline within the prescribed window.” That statement is verifiable with data; “the system runs stably” is not.

## 2. Lock In Operating Conditions of the Test Environment

The test environment needs to represent actual service operation well enough. Not every component has to match production identically, but any difference capable of altering results must be documented and evaluated.

| Condition group | Define in advance | Risk if omitted |
|---|---|---|
| Version and config | Commit/build, runtime, config variables, feature flags, CPU/memory limits, replica count | Impossible to reproduce results or compare two runs |
| Infrastructure | Machine type, container limits, autoscaling, storage, network, deployment region | Bottlenecks in test environment differ from production |
| Data | Volume, age, distribution, cardinality, indexes, warm/cold cache, data growth rate | Undersized dataset makes queries and memory look better than reality |
| Dependencies | Databases, caches, message brokers, external APIs, quotas, and timeouts | Missing cascading failures or dependency limits |
| Background jobs | Schedulers, consumers, retries, backups, cleanup, sync, and batch jobs | Failure to observe resource contention or periodic backlog |
| Operational mechanisms | Health checks, restarts, autoscaling, alerts, circuit breakers, retry policies, failover | Results do not reflect how the system handles incidents on its own |
| Observability | Metrics, logs, traces, dashboards, clock sync, and run-session labels | Cannot identify root cause when metrics degrade |

**Environment and configuration.** Record deployment configuration before running, including instance count, resource limits, scaling policies, timeouts, retries, and pool sizes. If testing autoscaling, specify trigger thresholds, scale-out/scale-in times, and maximum limits. Do not alter configuration between runs unless recorded as an intentional experimental step.

**Data and initial state.** Use anonymized data or synthetic data shaped closely to reality. Care about both volume and distribution: a table with the same row count but different cardinality, skew, or ratio of old records can produce completely different query behavior. Record whether caches start warm or cold, whether queues were drained, and which snapshot the database starts from.

**Dependent services.** List dependencies per business flow and document latency, timeouts, quotas, connection limits, retry mechanisms, and behavior when unresponsive. If using stubs or simulators, specify which behaviors are simulated. Stubs help control tests, yet do not by themselves prove fault tolerance against real dependencies.

**Impact and safety boundaries.** Use isolated test environments or test accounts, limit traffic, and set stop conditions in advance. Never let load generators or fault injection inadvertently affect real users or shared services outside authorized scope. Record who operates the test and how to stop load, remove injected faults, or restore configuration.

## 3. Determine a Grounded Target Load

Load levels should derive from operational telemetry, growth forecasts, product commitments, or capacity requirements. You can use appropriately aggregated and processed production telemetry combined with seasonal forecasts and planned campaigns. If the test environment differs in scale from production, document scaling factors and caveats; do not assume halving instance count halves every metric.

A load profile should describe at least:

- **Arrival rate:** requests or messages per second, including averages and short-term peaks.
- **Concurrency:** in-flight requests, active user sessions, or active consumers.
- **Business mix:** ratio of reads/writes, searches, creates/updates, logins, checkouts, or other key operations.
- **Data sizes:** payloads, record counts, file sizes, and data distribution.
- **Load shape:** ramp-up, steady load, bursts, idle gaps, and time-varying traffic.
- **Background tasks:** consumer rate, batch schedule, sync, retries, and concurrent jobs.
- **Fault conditions:** dependency latency or error rates when the test intentionally evaluates fault tolerance.

Define separate load levels rather than a single figure:

| Load level | Meaning | Test purpose |
|---|---|---|
| Baseline | Low or normal measured load | Establish behavior and resource baseline when healthy |
| Normal target | Expected load under typical operating conditions | Verify daily service quality |
| Expected peak | Data- or plan-backed peak load | Verify SLIs/SLOs during busy periods |
| Burst | Rapid short-duration load spike | Test queues, autoscaling, limits, and recovery capability |
| Stress | Controlled load increase beyond target | Find limits and determine overload degradation behavior |

Do not substitute a stress test for peak-load testing. A system might survive a very brief spike yet fail to sustain peak load for several hours. Conversely, a system may perform well under steady load yet fail under sudden traffic jumps because autoscaling or connection pools react too slowly.

When converting between request arrival rate and concurrent requests, Little's Law can serve as an approximation in relatively steady state:

\[
\text{In-flight requests} \approx
\text{Request arrival rate} \times \text{Average response time}
\]

For example, at 120 requests/second and an average response time of 0.25 seconds, estimated in-flight requests are roughly 30. This estimates requests inside the system, not 30 active users. When the system is unstable, queues are growing, or traffic changes rapidly, this approximation does not replace measuring actual concurrency.

Choose a load generation model matching the behavior under test:

- **Open workload:** the load generator emits requests at a specified arrival rate, largely independent of response time. Useful when testing the system against a defined traffic arrival rate even if the service slows down.
- **Closed workload:** a fixed number of clients or virtual users send the next request after the previous one completes. Suits user behavior with think time between actions, though request rate can drop when the service slows.

Monitor the load generator itself too. Generator CPU, network, or socket exhaustion can become a bottleneck, causing actual emitted traffic to fall below configuration. Confirm generated requests, requests received by the service, completed requests, and any discrepancy among them.

## 4. Choose Sufficient Observation Duration to Uncover Risks

Test duration depends on the failure types sought and the system's operating cycles. There is no fixed hour count suitable for every service. A run of a few minutes can expose immediate throughput limits, yet is usually insufficient to conclude on memory leaks, gradual connection-pool exhaustion, queue buildup, periodic jobs, or degradation after repeated retries.

Split duration into distinct phases for analysis:

1. **Warm-up:** start instances, populate caches, establish connections, and let autoscaling reach expected state. Record this phase separately; do not mix it into the steady-state measurement window if the goal is evaluating steady state.
2. **Baseline:** run baseline load to establish initial latency, error rate, and resource usage.
3. **Ramp-up:** increase load in steps or at a defined rate. Watch when latency, error rate, queues, or saturation begin shifting abnormally.
4. **Steady-state:** hold target load long enough to verify whether the system maintains SLIs/SLOs and whether resources remain stable.
5. **Burst or load shift:** generate a short peak, then drop back to the defined level to observe absorption and backlog drain.
6. **Soak:** sustain load for an extended duration to look for cumulative trends such as memory leaks, connection leaks, queue growth, performance degradation, or periodic faults.
7. **Recovery:** stop or reduce load; observe time for queues to return to baseline, resources to be released, and business flows to resume normal operation. If fault injection or failover occurs, record fault start time and recovery time separately.

Choose duration according to the longest cycle relevant to the risk being tested. If the service runs hourly batch jobs, observe across multiple batch runs. If risks lie in daily backups, token rotation, cleanup tasks, or periodic sync, the test must span the corresponding cycle or simulate that event. If the goal is solely determining peak capacity in a short window, state clearly that conclusions apply only to that window.

Run duration must also yield enough samples. Percentiles such as p95 and p99 are meaningful only when request volume in the measurement window is large enough and properly segmented. For rare errors, extending time does not guarantee observing an error. If the per-request failure probability is \(p\), the probability of seeing at least one failure across \(n\) independent requests is:

\[
P(\text{at least one failure}) = 1 - (1-p)^n
\]

Illustrative example: with a per-request failure probability of \(10^{-5}\) and 100,000 independent requests, the probability of observing at least one failure is roughly 63%. Independence assumptions may not hold in real systems; errors often cluster by node, time, or load condition. Therefore, combine sample size with observation duration, scenario coverage, and per-component analysis.

## 5. Example of Building a Test Profile

Suppose a team tests an ordering API with normal load around 50 requests/second and expected peak of 150 requests/second. The numbers below are purely illustrative for writing requirements; the team must substitute real data and service commitments.

| Phase | Example load profile | Duration | What to observe |
|---|---:|---:|---|
| Warm-up | Ramp gradually from 0 to 50 req/s | 15 minutes | Cache, connections, autoscaling |
| Baseline | 50 req/s | 30 minutes | SLIs and resources at normal load |
| Ramp-up | Ramp from 50 to 150 req/s | 15 minutes | Degradation onset point |
| Peak steady-state | 150 req/s | 2 hours | p95/p99, errors, CPU, memory, queues |
| Burst | 225 req/s | 10 minutes | Short-spike absorption capability |
| Return to peak | Return to 150 req/s | 30 minutes | Whether queues and latency stabilize again |
| Soak | 80 req/s | 6 hours | Trends in resources, pools, queues, and background jobs |
| Recovery | Stop load | 30 minutes or until criteria met | Backlog, resources, and data state |

The team can set illustrative test criteria as follows:

- Order-creation flow p95 does not exceed 300 ms and p99 does not exceed 800 ms in the peak window.
- Timeout and server-error rate does not exceed 0.1% in the defined measurement window.
- No lost or duplicate orders; outcomes reconcile with source data after the run.
- Queues do not grow continuously during steady state and return to baseline within the agreed limit after burst.
- Memory, connection pools, and thread pools show no uncontrolled upward trend across consecutive soak windows.
- If the test includes failover, recovery time does not exceed approved RTO and data loss does not exceed approved RPO.

Those thresholds are not universal standards for every API. For example, an 800 ms p99 may fit a background operation yet be far too high for an interactive operation. The team must tie thresholds to user experience, service contracts, and real SLOs. A 30-day 99.9% SLO also cannot be proven by a few hours of execution; testing provides evidence of behavior under tested conditions, whereas meeting operational SLOs requires observability data over the corresponding window.

When testing recovery, document the measurement method clearly:

- **RTO (Recovery Time Objective):** the duration from the incident as defined by test convention until the service recovers and meets the defined serving criteria again. A service merely returning health checks is not necessarily recovered if business flows still fail or queues remain unprocessed.
- **RPO (Recovery Point Objective):** the maximum acceptable data interval lost, usually verified by timestamp or latest committed marker surviving recovery. Reconcile actual data rather than relying solely on a healthy replica status.

## 6. Collect Evidence and Define Stop Conditions

Every run needs a session ID, start/end timestamps, application version, configuration, data snapshot, topology, load profile, and dependency list. Synchronize clocks across load generators, services, and observability systems so logs, traces, metrics, and fault injection events can be correlated.

Save evidence per phase rather than taking only a single dashboard screenshot at the end. At minimum, capture:

- Planned vs. actual traffic generated, received, and completed.
- SLIs per business flow and per time window.
- CPU, memory, I/O, network, pools, queues, and replica counts.
- Sample logs and traces of successful and failed requests, plus triggered alerts.
- Scaling, restart, failover, retry, or fault-injection events with timestamps.
- Data reconciliation results and the timestamp when serving criteria were met again.

Set stop conditions before running, such as risk of impacting out-of-scope systems, severe corruption of test data, error rates exceeding safety limits, resources climbing toward dangerous thresholds, or inability to stop the load generator. Operators must know how to cut load and restore test state.

Classify results as **pass**, **fail**, or **inconclusive / insufficient evidence**. “Insufficient evidence” applies when the load generator bottlenecked, telemetry was lost, the environment differed from target configuration, or run duration did not cover required cycles. Never interpret a fault-free run as proof that the system has no faults.

## 7. Common Mistakes

- **Choosing load by guesswork:** using an ungrounded requests/second number. Trace back to telemetry, forecasts, or capacity requirements and record assumptions.
- **Testing only average load:** ignoring peaks, bursts, and business mix. Describe load distribution over time and by request type.
- **Running too briefly:** concluding reliability from a test of a few minutes. Choose duration based on job cycles and cumulative risks.
- **Unrepresentative data:** using a tiny database, an always-warm cache, or a single payload type. Simulate realistic data scale and distribution.
- **Not monitoring dependencies:** measuring only the main application. Collect latency, errors, quotas, and saturation of dependent services.
- **Looking only at averages:** ignoring p95/p99, timeouts, and per-flow breakdown. Inspect distributions and separate time windows.
- **Skipping post-load checks:** stopping the test as soon as a burst ends. Observe backlog, pools, and resources until recovery.
- **Not saving configuration and evidence:** making runs impossible to repeat or compare. Store metadata and artifacts together with the run ID.

## 8. Pre-Run Specification Template

You can use the following template in a test plan. All values must be replaced with confirmed service details.

~~~yaml
test_scope:
  service: "<service and business flow name>"
  build: "<commit or version>"
  environment: "<environment, topology, resource limits>"
  data_profile: "<size, distribution, cache state, and snapshot>"

dependencies:
  - name: "<dependency>"
    expected_latency: "<threshold or distribution>"
    timeout_retry_quota: "<configuration and limits>"

workload:
  model: "open or closed"
  normal_rate: "<requests/second>"
  peak_rate: "<requests/second>"
  burst_rate_and_duration: "<requests/second for how long>"
  request_mix: "<ratio per business flow>"
  payload_and_concurrency: "<data size and concurrency level>"

observation:
  warmup: "<duration>"
  baseline: "<duration and load level>"
  ramp_up: "<load step increases>"
  steady_state: "<duration and load level>"
  soak: "<duration and task cycles to cover>"
  recovery: "<observation end condition>"

acceptance:
  sli_slo: "<metric, threshold, denominator, and measurement window>"
  data_consistency: "<reconciliation rules>"
  rto: "<target recovery time>"
  rpo: "<target acceptable data loss>"
  stop_conditions: "<safe abort conditions>"

evidence:
  metrics: "<dashboards and metrics to store>"
  logs_traces: "<log/trace sources>"
  run_id: "<run session ID>"
~~~

Before starting, test leads and service owners should jointly confirm the environment profile, load provenance, observation windows, pass thresholds, and stop conditions. When this information is clearly recorded, test results can be reproduced, compared across versions, and used as evidence for reliability improvement decisions.
