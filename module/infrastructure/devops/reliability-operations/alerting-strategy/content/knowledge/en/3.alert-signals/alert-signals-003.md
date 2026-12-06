# Applying RED for Services and USE for Resources

When a service becomes slow or returns errors, operations teams need to know how users are affected and which component is limiting processing capacity. RED and USE are two complementary signal sets that answer those two perspectives. RED focuses on the request flow and outcomes a service delivers. USE focuses on utilization, queuing/waiting, and errors of the underlying resources.

In the operational alerting strategy `DEVOPS_ALERTING_STRATEGY`, properly applying both signal sets helps detect service health degradation, determine blast radius, pinpoint infrastructure causes, and design actionable alerts. Not every metric should trigger a page. A signal only becomes an urgent alert when it indicates current impact or clear risk to users and reliability targets.

After this lesson, you will be able to:

- Explain Rate, Errors, and Duration in RED and Utilization, Saturation, and Errors in USE.
- Choose RED metrics suited for APIs, background services, and user journeys.
- Select USE metrics for CPU, memory, disk, and network.
- Write basic Prometheus queries to observe traffic, error ratios, latency, and resource pressure.
- Combine RED and USE to distinguish symptoms from likely underlying causes.
- Build alert thresholds based on impact, persistence, and actionability.

## 1. Two perspectives on a service

An API can return a high error rate while CPU stays low, such as when a dependent database fails. Conversely, CPU can hit 95% during a short load burst while the API still responds well because sufficient processing capacity remains. Looking at only one group of metrics easily leads to wrong conclusions.

RED observes a service from the perspective of the requests or work it processes:

- **Rate:** the rate of requests or work passing through the service.
- **Errors:** the count or ratio of failed requests/jobs.
- **Duration:** processing time, typically examined via distributions and latency percentiles.

USE observes each resource that the service consumes:

- **Utilization:** how busy or consumed a resource is relative to available capacity.
- **Saturation:** the amount of work waiting because the resource cannot keep up.
- **Errors:** errors occurring when the resource or device performs work.

The observation flow can be visualized as follows:

    Users or workflows
                 |
                 v
              Service
                 |
          +------+------+
          |             |
          v             v
       RED signals    Resources
     Rate/Errors/    CPU, memory,
      Duration       disk, network
                         |
                         v
                    USE signals
              Utilization/Saturation/
                       Errors
          |             |
          +------+------+
                 |
                 v
       Impact assessment and alerting
                 |
                 v
       Routing, investigation, action

RED tells you how the service is behaving. USE helps identify which resource is busy, queuing, or generating errors. When both sets are placed side by side on the same timeline, on-call engineers can correlate when errors started with changes in load, latency, and resource pressure.

## 2. RED: observing services through requests

### Rate — request rate

Rate is the number of requests or units of work processed per unit of time, commonly requests per second (RPS), messages per second, or jobs per minute. Rate helps answer:

- Is current traffic higher or lower than normal?
- Is there a sudden traffic spike or has a workflow stopped?
- Is a specific endpoint or tenant driving most of the traffic?
- Does the incoming request count match the completed count?

For HTTP APIs, a total request counter metric is typically queried using `rate()`:

    sum by (service, route) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

The result is the average request rate over a 5-minute window, grouped by service and route. Use normalized routes such as `/orders/{id}` rather than paths containing actual IDs; high-cardinality labels increase storage costs and make dashboards harder to read.

Rising rate is not automatically an incident. A sales campaign can legitimately increase traffic as expected. What matters is the relationship between load, processing capacity, errors, and latency. A rate dropping close to zero can also be an important signal if the service is expected to receive traffic continuously: the cause may be a routing error, lost connectivity, stopped consumers, or an upstream source no longer producing work.

For workers or queue systems, separate the counts of messages received, processed successfully, failed, and remaining backlog. Measuring only processed messages will not detect when incoming work outpaces consumption capacity.

### Errors — request failures

Errors measure the count of failed requests or the ratio of failed requests to total valid requests. Absolute error count indicates failure volume; error ratio enables comparison as traffic varies.

For an API with an HTTP status code label, the 5xx response ratio can be calculated as:

    sum by (service, route) (
      rate(http_server_requests_total{service="checkout", status=~"5.."}[5m])
    )
    /
    sum by (service, route) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

The result is the error ratio over a 5-minute window. The query assumes the counter has a `status` label; other systems might use `code`, `outcome`, or custom labels. Substitute the actual metrics and labels of your application.

Not all 4xx responses are service errors. An invalid request sent by a user is handled properly when the API returns 400. However, some business journeys may need separate tracking for rejection rates, failed payments, or authentication failures. The definition of "error" must align with the service contract and user experience.

When traffic is zero, error ratio division may lack a denominator or return an undefined value. Do not interpret missing data as 0% errors. If a service is expected to receive continuous traffic, configure separate signals for no requests, failed scrapes, or disrupted metric pipelines.

### Duration — processing time

Duration measures the time from when a service receives work until it completes according to the chosen boundary. For HTTP, p50, p90, p95, and p99 are typically observed rather than averages alone. Averages can obscure a small group of very slow requests; higher percentiles show the experience of the slower fraction.

If the application exposes a Prometheus histogram, p95 can be calculated as:

    histogram_quantile(
      0.95,
      sum by (le, service, route) (
        rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
      )
    )

The unit of the example metric is seconds. The histogram must have buckets suited to the latency range to be observed. If buckets are too coarse or miss the critical latency region, the estimated percentile may be inaccurate. When aggregating histograms across multiple instances, preserve the `le` label in `sum` before calling `histogram_quantile()`.

Measure duration at meaningful boundaries. Server-side processing time does not necessarily include DNS, connection setup, data transfer, or browser wait time. For asynchronous flows, distinguish the time spent processing a single message from the total time from when the user submitted the request until the job completed.

### Reading the three RED signals together

| Observation | Initial interpretation | What to check next |
|---|---|---|
| Rate up, Errors up, Duration up | Service may have exceeded capacity or a dependency is overloaded | CPU, queues, connection pools, database, downstream limits |
| Rate steady, Errors up, Duration steady | A business branch or dependency may be failing fast | Status codes, business errors, timeouts, and trace-correlated logs |
| Rate steady, Duration up, Errors not yet up | System is slowing down but has not crossed timeout thresholds yet | Saturation, locks, slow queries, retries, and queues |
| Rate drops abnormally, Errors not up | Traffic source or routing path may be disrupted | Gateway, load balancer, consumers, scrape targets, and work producers |
| Rate up, Duration and Errors steady | Load increased but service is currently keeping up | Resource trends and remaining capacity headroom |

This table provides investigative leads, not root-cause conclusions. Cross-check dashboards, traces, logs, deployment changes, and dependency signals before acting.

## 3. USE: observing resource health

USE applies to each individual resource. For hosts, containers, or nodes, look at CPU, memory, disk, and network. For distributed systems, this perspective can extend to connection pools, thread pools, worker slots, quotas, or specialized devices.

### Utilization — usage level

Utilization indicates how much of a resource is currently used relative to available capacity. Examples: percentage of busy CPU, percentage of memory used, network bandwidth relative to link speed, or fraction of time a storage device spends performing I/O.

CPU utilization can be estimated from non-idle CPU time:

    1 - avg by (instance) (
      rate(node_cpu_seconds_total{mode="idle"}[5m])
    )

The result lies between 0 and 1 if the exporter reports all logical CPUs. Multiply by 100 to display a percentage. Be clear about whether you are measuring the whole node, a logical CPU, or a container quota. Short bursts of high CPU utilization can be normal if latency remains stable and queues do not grow.

Memory usage ratio from node exporter data can be estimated with:

    1 - (
      node_memory_MemAvailable_bytes
      / node_memory_MemTotal_bytes
    )

`MemAvailable` is usually more useful than subtracting `MemFree` from total RAM because the OS uses memory for reclaimable caches. For containers, examine cgroup memory limits and the corresponding working set; node-wide metrics do not show whether an individual container is nearing its own limit.

For disks, `rate(node_disk_io_time_seconds_total[5m])` indicates the fraction of time the device was busy during the window. For networking, transmission byte rates can be compared against link capacity if interface capacity is accurately known. These measurements depend on the exporter, hardware, storage type, and capacity calculation; do not apply one percentage threshold across all environments.

### Saturation — queuing and pressure

Saturation shows work that cannot be processed immediately because the resource is busy or capacity is insufficient. It is often an earlier and more valuable signal than a standalone utilization number.

Examples:

- **CPU:** runnable process count, prolonged run queue, CPU throttling, or rising CPU wait time.
- **Memory:** memory pressure, continuous reclaim, swap-in/swap-out, allocation stalls, or containers nearing limits and getting OOM-killed.
- **Disk:** I/O queue depth, I/O wait time, and rising read/write latency.
- **Network:** transmit/receive queues, packet drops, retransmissions, or congestion at interfaces and intermediary devices.
- **Connection pools:** waiter count, connection acquisition wait time, and active connections relative to limit.

A resource may have moderate average utilization while still suffering saturation in a small part of the system. For example, one specific disk, CPU core, shard, or connection pool may be bottlenecked while the cluster-wide average looks normal. Therefore, keep breakdown dimensions by instance, device, pool, or shard during investigation.

### Errors — resource failures

Errors in USE are failures generated by the resource or resource access operations. Examples: storage device read/write errors, packet receive/transmit errors, hardware faults, OOM kills, allocation failures, or operations rejected due to quotas.

With node exporter, interface receive packet errors can be observed via:

    sum by (instance, device) (
      rate(node_network_receive_errs_total[5m])
    )

Exact metric names depend on exporter version and operating system. Storage errors, hardware faults, OOM events, and quota errors may come from other exporters or specialized monitoring systems. Verify that the metric exists along with its counter semantics, unit, and labels before alerting on it.

Do not conflate all application errors with USE Errors. HTTP 500 is an error from the RED service perspective; its cause could be code, input data, or a dependency. USE Errors focus on failures of resource operations such as devices, network interfaces, or allocation limits. A resource-layer error can cause RED errors, but the two signals describe different layers.

### USE examples by resource

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | Busy CPU, consumed quota | Run queue, throttling, wait time | Hardware errors or CPU-related events if exported by platform |
| Memory | Working set, memory used vs. limit | PSI, reclaim, swap, OOM pressure | OOM kills, allocation failures, memory hardware errors |
| Disk | Busy time, throughput, IOPS | Queue depth, I/O wait, latency | I/O errors, filesystem errors, disconnected devices |
| Network | Throughput vs. capacity | Queues, packet drops, retransmissions | RX/TX errors, interface faults |
| Connection pool | Active connections | Waiters and connection acquisition wait time | Connection resets, acquire timeouts, connection errors |

## 4. Combining RED and USE for investigation

RED shows symptoms at the service level; USE helps find resources showing signs of constraint. Use onset timing, scope, and correlation between signals to form a hypothesis, then verify it with traces, logs, and recent changes.

For example, a search API sees p95 jump from 120 ms to 1.8 seconds. Rate is nearly unchanged and error ratio starts ticking up slightly. The USE dashboard shows CPU on a node group remains low, but I/O wait time and queue depth on the volume holding the index surge sharply. This suggests an issue in the storage layer or index access pattern. On-call needs to inspect per-volume latency, queries, caches, and device status before concluding.

Another case: an API experiences rising p95 and rising 5xx errors while application node CPU sits at 95%, run queue grows, and containers are throttled. This provides stronger evidence that the service lacks CPU capacity. Actions may include checking abnormal load, profiling, limiting concurrency, or scaling capacity according to system policy.

Suggested investigation workflow:

1. Confirm RED: which endpoint or flow is affected, what is the rate, which errors increased, and which duration percentile changed.
2. Determine scope: entire service, one zone, one instance, one tenant, or one route.
3. Correlate USE for the same timeframe and scope: which CPU, memory, disk, network, pool, or quota shows busyness, waiting, or errors.
4. Check dependencies and changes: database, cache, queue, deployments, configuration, traffic shifts, or new limits.
5. Select an action that reduces impact and re-check RED afterward.
6. Record evidence, verified cause, and any metrics that should be added if data was insufficient.

Do not conclude "high CPU caused latency" just because two charts rose together. A load spike or abnormal query might drive both CPU and latency up simultaneously. Look for evidence of wait time, throttling, profiles, or traces to establish causality.

## 5. Designing alert thresholds from RED and USE

Alert thresholds should reflect the action the recipient must take. With RED, prioritize alerting when errors or latency indicate degraded user experience. Rate usually provides context to gauge scale and avoid ratio alerts from a few isolated requests. With USE, high utilization is typically a monitoring signal; sustained resource saturation or resource errors that threaten to degrade SLIs may require urgent alerts.

Practical guidelines:

- **Base alerts on SLOs and user journeys.** If p95 or error ratio breaches agreed targets, the alert should clearly state the severity and duration of the breach.
- **Use both ratio and volume.** A 100% error ratio from one request is not the same as 10,000 failed requests per minute. Require a minimum rate when firing ratio alerts.
- **Sustain long enough to filter fluctuations.** Choose query windows and `for` durations suited to metric resolution, detection speed, and required response time.
- **Combine related signals.** High CPU alongside growing run queue matters more than high CPU alone; rising p95 alongside rising errors matters more than an infrastructure metric rising while the service stays healthy.
- **Separate pages from tickets.** Page when human action is needed right away to reduce impact; use tickets or non-waking alerts when scheduled investigation is needed.
- **Handle no-data explicitly.** Missing metrics, failed scrapes, or zero traffic must be modeled states, never silently treated as healthy.
- **Set thresholds by baseline and capacity.** Different devices, workloads, and environments have different characteristics. Percentage thresholds must be validated against actual load.

The following Prometheus rule example illustrates an alert for high 5xx ratio over 10 minutes while requiring a minimum traffic of 1 request per second:

    groups:
      - name: checkout-red
        rules:
          - alert: CheckoutHighServerErrorRatio
            expr: |
              (
                sum by (service) (
                  rate(http_server_requests_total{service="checkout", status=~"5.."}[5m])
                )
                /
                sum by (service) (
                  rate(http_server_requests_total{service="checkout"}[5m])
                )
              ) > 0.05
              and on (service)
              sum by (service) (
                rate(http_server_requests_total{service="checkout"}[5m])
              ) > 1
            for: 10m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout server error ratio is elevated
              description: Verify affected routes, request volume and dependencies.
              runbook: checkout-high-server-error-ratio

The example assumes the metric has `service` and `status` labels and that a 5xx ratio above 5% requires on-call action for this service. The 5% value, 5-minute window, minimum rate, and `for` duration are illustrative only; choose them based on SLOs, traffic, and service traits. If the denominator is 0, the ratio expression does not emit a healthy signal; add no-traffic or scrape-failure alerts where appropriate.

With USE, do not page just because CPU exceeds 85% for one minute. You can create a ticket alert for sustained high utilization, then escalate severity when saturation and RED impact occur. Examples of logic to monitor include high busy CPU alongside a rising run queue, or low available memory alongside PSI/OOM events. PSI and cgroup metrics must be checked against the deployed kernel, runtime, and exporter.

An alert should provide the service, instance or resource, metric and current value, observation window, threshold, start time, dashboard, and runbook. If a signal is purely diagnostic, send it to a dashboard or investigative notification to avoid waking on-call unnecessarily.

## 6. Organizing dashboards and metric labels

A RED dashboard should provide a service overview and allow breakdowns by route, method, region, or dependency. Useful panels typically include:

- Incoming rate and completion rate, optionally split by route or job type.
- Error rate and absolute error count, categorized by status code or outcome.
- Duration p50, p95, and p99, with reference targets or thresholds.
- In-flight request count, queue depth, or oldest message age if the service is asynchronous.

A USE dashboard should be organized by resource type and preserve instance/device dimensions to expose local bottlenecks:

- CPU utilization, run queue, throttling, and CPU by container or workload.
- Memory working set, available, pressure, swap, and OOM events.
- Disk throughput, IOPS, busy time, queue depth, and I/O latency.
- Network throughput, drops, errors, retransmissions, and interface state.
- Pools or quotas: usage, limits, waiters, timeouts, and allocation errors.

Labels must be consistent to link dashboards, alerts, and traces. Useful labels typically include `service`, `environment`, `cluster`, `region`, `instance`, `route`, and `team`. Avoid using `user_id`, `request_id`, session ID, or URLs containing dynamic identifiers as metric labels because time series counts can grow uncontrollably. Use traces or logs to query granular identifiers.

Ensure metrics have clear units and semantics: seconds vs. milliseconds, bytes vs. bits, cumulative counter vs. gauge, node-level vs. container-level values. For counters, use `rate()` or `increase()` to analyze rate or total growth within a window; do not treat raw counter values as instantaneous error counts. For gauges, do not apply `rate()` unless the metric has appropriate counter semantics.

## 7. Testing signals before going on call

Metrics can exist and still be wrong due to misplaced instrumentation boundaries, inconsistent labels, unsuitable histogram buckets, or exporters stopping collection. Before enabling pages, verify:

| Check | How to run | Expected result |
|---|---|---|
| RED Rate | Generate controlled test traffic and compare request counts with logs or gateway | Rate and total requests match within expected tolerance |
| RED Errors | Induce a few deliberate errors in a test environment | Error counter and error ratio increase for the right error type |
| RED Duration | Send controlled fast and slow requests | Histogram records proper units and percentiles reflect changes |
| USE Utilization | Apply bounded CPU, memory, disk, or network load | Metrics change for the right resource and scope |
| USE Saturation | Create controlled queuing, e.g., limit concurrency or I/O | Queues, waiters, PSI, or resource latency reflect pressure |
| USE Errors | Test via safe mechanisms suited to the test environment | Error metrics increment properly when resource operations fail |
| Alert rule | Use test data or rule tests to trigger the condition | Correct labels, threshold, pending duration, and severity |
| No data | Temporarily stop scraping a target in the test environment | System distinguishes data loss from a healthy service |
| Routing and runbook | Verify receiver, on-call team, dashboard, and instructions | Recipient knows which service is impacted and the first step to take |

Do not induce hardware faults or exhaust resources in production just to test. Use test environments, simulated loads, or bounded testing tools with a rollback plan.

## 8. Applied scenario: order processing service

An order processing service consumes messages from a queue and calls an inventory API. The operations team tracks RED for the worker service: incoming message rate, processing failure ratio, and time from worker pickup to completion. Meanwhile, the USE dashboard monitors worker CPU, memory, disk, and connection pools.

During a load surge, incoming rate triples. Successful processing rate does not rise proportionally, oldest message age climbs, and p95 duration increases. Error ratio initially stays low. USE shows CPU is not very high, but connection pool waiters increase and connection acquisition time lengthens. This suggests workers are waiting for connections to the database or a dependent service.

On-call inspects the connection pool, open connection count, query duration, and database-side limits. After verifying the pool was configured too small for legitimate concurrency, the team adjusts it within safe limits and re-checks RED: backlog drops, duration returns to normal, and successful processing rate rises. USE also confirms waiters and connection wait times decreased.

Looking only at CPU might have led the team to scale out workers and worsen database connection contention. Looking only at RED would tell the team the worker is slow without pinpointing where it is waiting. Combining both signal sets helps choose an action closely aligned with the cause.

## 9. Common mistakes

- **Treating Rate as a standalone health target.** High rate can be normal load; low rate can be a traffic source failure. Compare against expectations and other signals.
- **Counting errors without calculating ratios.** Absolute errors rise as traffic rises; error ratio helps compare quality but requires a minimum traffic check.
- **Looking only at average latency.** High percentiles and histograms often reveal slow requests hidden by averages.
- **Treating CPU utilization as saturation.** Busy CPU does not always mean queuing; check run queues, throttling, and service latency.
- **Treating high memory used as out-of-memory.** Caches can be reclaimed; check available memory, pressure, swap, and OOM.
- **Using one utilization threshold for all disks and networks.** Device capacities differ; saturation and latency can matter more than busy percentage.
- **Using cluster averages that hide bottlenecks.** A single instance, volume, or shard can be overloaded while the cluster average looks fine.
- **Putting high-cardinality labels into metrics.** Request and user identifiers belong in traces or logs.
- **Paging on diagnostic metrics without an action.** Only page when on-call needs to act immediately to mitigate impact or prevent an imminent incident.
- **Ignoring data collection failures.** Missing metrics does not mean no errors; monitor scrapes, exporters, and telemetry pipelines.

## 10. Self-check

1. What signals make up RED, and what question does each signal answer about a service?
2. Why should error ratio be viewed alongside request rate?
3. What examples distinguish CPU utilization from CPU saturation?
4. Why are memory available and memory pressure usually more meaningful than a standalone memory used figure?
5. An API has rising p95, rising error rate, low CPU, and rising disk queue. What evidence will you check next?
6. Which labels should be avoided in metrics due to high cardinality?

**Answer hints:** RED consists of Rate, Errors, and Duration; rate shows traffic scale, errors show failure levels, and duration shows processing time. Error ratios at very low traffic can swing widely, so view them alongside request volume. CPU utilization is the busy portion of CPU, while saturation reflects waiting work such as run queues or throttling. Memory available reflects allocatable memory, while pressure and OOM show actual strain on the system. With rising p95 and errors alongside disk queue growth, inspect per-volume latency, I/O wait, queries, caches, traces, and change timestamps. Avoid user IDs, request IDs, session IDs, and dynamic paths.

RED and USE form two connectable observation layers: one measures the service quality users receive, while the other shows whether resources have enough capacity to serve or are developing pressure and errors. When metrics are clearly defined, thresholds reflect impact, data is tested, and runbooks are provided, these signals help on-call teams spot problems early and act on solid evidence.
