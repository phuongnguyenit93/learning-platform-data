# Designing Metrics from User and System Resource Perspectives

A dashboard may show that CPU, memory, and request counts are all within thresholds, while users still cannot complete transactions. Conversely, CPU may spike during a batch run while critical user journeys continue to meet their targets. Measuring only resources makes it hard for operations teams to know whether the service is producing the right outcomes for users. Measuring only user outcomes can cause engineering teams to detect incidents late and leave them unaware of which component is running out of capacity.

Observability metric design must connect both perspectives:

- **User and business perspective:** Are users completing their journeys, receiving accurate results on time, and able to use the service?
- **System and resource perspective:** Do components have sufficient capacity to handle load, remaining headroom, no saturation, and the ability to sustain operations?

A good metric set links user outcomes to the technical signals capable of explaining those outcomes. Metrics require clear definitions, units, measurement sources, scopes, aggregation methods, evaluation thresholds, and owners. In the DevOps Reliability Operations module, this forms the foundation for defining SLIs/SLOs, detecting degradation, investigating bottlenecks, capacity planning, and providing evidence for the Operational Readiness Review (ORR).

## 1. Start from User Journeys

Metrics should begin with what the user needs to accomplish. An endpoint may return HTTP 200 while the business process still fails in a later step. For example, an order creation API returns a success code, yet the order is not persisted durably, payment is not confirmed, or inventory is not reserved. Measuring HTTP status alone does not reflect the quality users experience.

### Identify Critical Journeys

A user journey typically passes through multiple steps and components:

1. The user opens a feature or submits a request.
2. The system authenticates and checks authorization.
3. The application validates input data and business state.
4. The service reads or writes data.
5. Dependencies such as payment providers, inventory, or message brokers are invoked.
6. The system confirms the result or returns an in-progress status.
7. The user sees the final result.

Define the start and end points of the journey. For asynchronous flows, an accepted request does not necessarily mean the work is complete. Two metrics may be required: acceptance time and business completion time.

### Choose Outcomes Users Truly Care About

Outcomes commonly needing measurement:

- **Success:** valid actions completed according to business definition.
- **Latency:** time the user waits to receive a result or usable state.
- **Availability:** ability to complete the action within a defined time window.
- **Correctness:** accurate results, no losses, no duplicates, and preserved invariants.
- **Freshness:** data fresh enough for the decision being made.
- **Continuity:** essential journeys continue working when a component degrades.
- **Coverage:** percentage of users or tenants actually able to use essential functionality.

Not every service requires every metric. Prioritize critical journeys by criticality and business impact.

### Journey and Measurement Point Map

| Journey | Outcome to Protect | User Measurement Point | Related Technical Metrics |
|---|---|---|---|
| Login | Valid users gain access | Login success rate, completion time | Identity dependency latency, token validation errors, connection saturation |
| Search | Relevant results returned | Search success rate, p95 latency, freshness | Query latency, cache hit, search shard saturation |
| Order creation | Order recorded accurately | Business success rate, completion latency | Database commit latency, lock wait, pool usage |
| Payment | Transaction has deterministic, accurate state | Payment completion rate, unknown state rate | Provider latency, timeout, retry, queue age |
| Report download | Report ready with accurate data | Completion time, freshness, failure rate | Worker utilization, storage I/O, queue backlog |
| Data sync | Changes reach consumers within limits | Propagation lag, stale-read rate | Replication lag, consumer lag, retry count |

Every technical metric must be tied to a specific journey or operational goal. Without knowing what a metric protects, teams may optimize metrics without improving user experience.

## 2. Distinguish Metrics, SLIs, SLOs, and KPIs

These terms are related but serve different roles.

- **Metric** is a named measurement with a value, timestamp, and associated attributes. Examples: completed requests per second, CPU utilization, or p95 latency.
- **SLI (Service Level Indicator)** is an indicator measuring the quality of an aspect of a service from a defined perspective. An SLI is usually calculated from one or more metrics.
- **SLO (Service Level Objective)** is an internal target for an SLI over a time window.
- **SLA (Service Level Agreement)** is a service commitment to customers or stakeholders, potentially with clauses and consequences if missed.
- **KPI (Key Performance Indicator)** tracks business outcomes or goals. A KPI may relate to reliability, but it is not automatically an SLI.

For example, total daily orders is a KPI or business metric. The percentage of valid orders successfully created within the specified time can be an SLI. A target of 99.9% over a 30-day window is an SLO. A contractual commitment with specific terms may be an SLA.

### A Metric Becomes an SLI When Semantics Are Clear

A metric only becomes a useful SLI when it defines:

- The action or object being measured.
- Which conditions count in the denominator.
- Which conditions count as success.
- Data source and measurement boundary.
- Time window.
- How canceled, timed-out, retried, or insufficient-data requests are handled.
- Scope by service, region, tenant, or user group.
- Owner and associated target.

Do not use CPU or memory metrics as direct SLIs for user experience. They are resource health signals used to explain issues or forecast risks.

## 3. Design SLIs by Outcome Ratios and Time Distributions

Many SLIs are constructed as the ratio of good operations to total valid operations. How the denominator is defined matters greatly.

### Availability or Success Rate

A common SLI:

\[
SLI_{\text{success}} =
\frac{\text{Successful eligible events}}
{\text{Total eligible events}} \times 100\%
\]

Eligible events must be defined. For example, malformed requests might be excluded from a backend success SLI while still tracked separately as validation failures. Requests timing out due to the server or a dependency must generally count as failures. Client-canceled requests may need separate classification depending on the objective.

For a multi-step journey, success should reflect the final outcome. If order creation succeeds but payment recording fails, the payment journey must not be counted as successful merely because the initial endpoint returned 2xx.

### Latency SLI

Latency can be measured as the completion time of an operation. Determine:

- Does it start at the client, gateway, or server?
- Does it end when the response is sent, data is committed, or business work completes?
- Are queue wait or dependency wait times included?
- Are retried requests measured as a single attempt or as the entire journey?
- How are timeout durations recorded?

For users, end-to-end latency is usually more meaningful than internal processing time of a single service. However, per-hop latency must also be measured for investigation.

### Percentiles and Tail Latency

Latency typically has a skewed distribution. Averages can hide a group of very slow requests. Common percentiles:

- p50: median level.
- p90: 90% of operations complete no slower than this value.
- p95: 95% of operations fall below the threshold.
- p99: tail latency of the slowest 1% of operations.

If p95 is 300 ms, it does not mean every request finishes within 300 ms. Select percentiles according to the journey and criticality. At low request volumes, percentiles can fluctuate heavily; use sufficiently large windows or combine with synthetic checks.

### Correctness SLI

A journey can be fast and return protocol-level success while still producing incorrect data. You may need to measure:

- Percentage of transactions ending in a valid final state.
- Percentage of events processed effectively once in terms of business side effects.
- Percentage of records matching reconciliation.
- Percentage of updates reaching consumers within the freshness budget.
- Percentage of requests without invariant violations.

Correctness metrics typically come from business events, ledgers, reconciliation, or validation pipelines. Correctness should not be inferred solely from HTTP status codes.

## 4. Use Golden Signals to Observe Services

Golden Signals are four signal groups commonly used to evaluate service health:

1. **Latency:** time to process requests.
2. **Traffic:** volume of work entering the system.
3. **Errors:** count or rate of failed operations.
4. **Saturation:** degree to which resources or queues approach limits.

These four signals form a baseline framework for detecting degradation. They should be supplemented with business outcomes and service-specific metrics.

### Latency

Measure latency by percentiles and journey types. Break latency down into components when needed:

- Queue wait.
- Application processing.
- Database query/commit.
- External dependency.
- Serialization and network.
- Client-perceived end-to-end time.

Measuring only service-wide averages allows a slow endpoint to be masked by many fast ones. Yet creating separate metrics for every dynamic URL or request ID causes excessive cardinality. Use route templates and stable operation groups.

### Traffic

Traffic reflects the amount of work the system receives. Measurable dimensions:

- Requests/s or operations/s.
- Number of business transactions.
- Bytes in/out.
- Messages published/consumed.
- Batch size and job arrival rate.
- Active sessions or concurrent users when clearly defined.

Traffic helps distinguish whether a system is slow due to increased load or degraded performance at the same load. Measure both offered traffic and completed traffic to detect rejected or unprocessed requests.

### Errors

Errors can include:

- HTTP 5xx.
- Timeouts.
- Dependency failures.
- Validation or business rejections.
- Retry exhaustion.
- Queue dead-letters.
- Transaction rollbacks.
- Invalid business outcomes.

Classify errors by cause and impact. An HTTP 4xx caused by invalid user input is not necessarily a backend reliability error, though it can be a product quality signal. An HTTP 200 with a failed business outcome still needs to be counted according to the journey definition.

### Saturation

Saturation shows how close the system is to its limits. Observable signals:

- CPU utilization and CPU throttling.
- Memory pressure, working set, heap, and garbage collection.
- Disk I/O latency, queue depth, and free space.
- Network throughput, drops, and retransmits.
- Database connections, lock waits, and query queues.
- Thread pools, worker pools, and in-flight requests.
- Queue depth, oldest message age, and consumer lag.
- Rate limits, quotas, and requests rejected by admission control.

Saturation typically rises before a service completely fails. Look at trends and time remaining before hitting limits, not just instantaneous values.

## 5. Use RED for Requests and USE for Resources

Golden Signals can be made concrete using two common observation frameworks.

### RED: Rate, Errors, Duration

RED fits request-handling services or endpoints:

- **Rate:** rate of requests or operations.
- **Errors:** count or rate of errors.
- **Duration:** distribution of processing time.

Example for Order API:

| RED Signal | Suggested Metric | How to Read |
|---|---|---|
| Rate | orders_api_requests_total | Whether traffic is increasing, decreasing, or stable |
| Errors | orders_api_failures_total / request count | Ratio of failed operations |
| Duration | orders_api_request_duration_seconds | p50/p95/p99 of processing time |

Separate routes or operations using labels with controlled cardinality. For asynchronous requests, duration may include time waiting for business completion, not just API message acceptance time.

### USE: Utilization, Saturation, Errors

USE fits infrastructure resources or components:

- **Utilization:** portion of the resource currently in use over an interval.
- **Saturation:** amount of queued work or demand exceeding immediate serving capacity.
- **Errors:** resource-related errors.

Examples:

| Resource | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | CPU usage | Run queue, throttling | CPU throttled periods |
| Memory | Working set / available memory | Swap, reclaim pressure | OOM kills, allocation failures |
| Disk | IOPS, throughput, used space | I/O queue depth, latency | Read/write errors |
| Network | Bandwidth usage | Interface queue, congestion | Drops, retransmits |
| Database pool | Active / max connections | Waiting clients | Connection timeout |
| Worker pool | Busy workers / total | Pending tasks | Rejected or failed tasks |

High utilization is not always a problem; a system may be designed to use resources efficiently. Saturation, latency, and errors help evaluate whether that utilization has started impacting serving capacity.

### Combining RED and USE

RED answers how well the service is serving requests. USE answers which resource is constraining the service. Combining both frameworks helps transition from symptom detection to root cause investigation.

For example, API p99 latency increases while rate remains stable. RED shows duration degrading while errors have not yet risen. USE shows database connection wait increasing and the connection pool nearly full. This points to requests waiting on connections even though application CPU is not high.

## 6. Measure System Resources with Proper Semantics

Resource metrics need accurate units and interpretation. A number without context easily leads to wrong conclusions.

### CPU

Metrics may include:

- CPU usage per core or ratio.
- CPU throttling in containers.
- Run queue or runnable threads.
- CPU time by process or cgroup.
- System/user/steal time depending on the environment.

90% CPU utilization can be normal for a batch worker designed to utilize nearly full cores. However, if CPU throttling is high, request latency rises, and queues build up, the system may lack CPU allocation. Distinguish host utilization from container quotas and workload shares.

### Memory

Measure:

- Working set or resident memory.
- Heap used/committed and allocation rate.
- Garbage collection pauses and frequency.
- Cache memory.
- Available memory and memory pressure.
- Swap, page faults, and OOM kills.

Do not use heap used alone to conclude an application is running out of RAM. The runtime may retain allocated heap for reuse; container memory limits, native memory, and page cache also affect total usage.

### Storage and Filesystem

Key signals:

- Used bytes and free bytes.
- Inode usage.
- Read/write IOPS and throughput.
- I/O latency.
- Queue depth.
- Filesystem errors.
- Database data/log volume growth.

Low free disk can prevent databases from writing transaction logs or applications from creating temporary files. A system with ample disk space can still fail to create files if inodes are exhausted.

### Network

Monitor:

- Bytes/s and packets/s.
- Connection count and connection churn.
- Retransmissions, packet drops, and errors.
- Socket state and backlog.
- DNS lookup latency.
- TLS handshake latency.
- Egress throughput and quotas.

Low network utilization does not rule out connectivity problems. A service may suffer DNS timeouts, connection exhaustion, or packet loss on a specific path while total bandwidth remains abundant.

### Database and Connection Pools

Metrics to consider:

- Active, idle, and max connections.
- Connection acquisition wait and timeouts.
- Query latency by query group.
- Lock wait, deadlocks, and transaction duration.
- Buffer/cache hit ratio.
- Replication lag.
- WAL/binlog generation.
- Storage IOPS and free space.

A connection pool can fill up even while database CPU is low. This frequently happens when transactions hold connections too long, queries are slow, or downstream calls are made while holding a transaction open.

### Queues and Workers

For asynchronous systems, message count in a queue is insufficient to describe serving capacity. Measure:

- Queue depth.
- Oldest message age.
- Arrival rate and processing rate.
- Consumer lag.
- Active/idle workers.
- Retry and dead-letter counts.
- Processing time per message.
- Completion rate before business deadlines.

Queue depth may decrease while oldest message age remains high if older messages are stuck. Conversely, a large queue temporarily may be acceptable if consumers process quickly and deadlines are not threatened.

## 7. Link User Metrics to Resources

The goal is not two separate dashboards, but linking them to explain the relationship between symptoms and causes.

### Correlation Chain

An analysis flow typically follows:

1. Users experience high latency or failed journeys.
2. Service metrics show which specific endpoint or operation is affected.
3. Traces show time concentrated in the database, queue, or dependency.
4. Resource metrics confirm a saturated connection pool, CPU, I/O, or queue.
5. Logs and events provide error details or configuration changes.
6. Operations cross-references deployments, traffic spikes, or dependency incidents.

### Do Not Infer Causation from Correlation Alone

CPU rising alongside latency does not prove CPU is the root cause. A slow dependency could cause requests to hold threads longer, or retries could drive CPU up after latency already degraded. Traces, event timelines, resource waits, and testing are needed to establish relationships.

Metrics are useful for detection and narrowing scope. Logs and traces assist detailed investigation. Deployment/configuration change events help connect incidents to changes near the onset time.

### Correlation Dimensions

Useful linking dimensions include:

- service and operation.
- environment and region.
- deployment version.
- dependency name.
- outcome/error category.
- workload class or tenant tier.
- trace ID in logs/traces, not as a metric label.
- release/change reference.

Use consistent naming conventions and timestamps so dashboards, alerts, and traces can be cross-referenced. Do not put every identifier into metric labels, as cardinality will grow rapidly.

## 8. Design Metric Names, Types, and Labels

Metrics need stable semantics so teams understand and query them correctly.

### Metric Types

| Type | Meaning | Usage Examples |
|---|---|---|
| Counter | Monotonically increasing value; may reset on process restart | Total requests, errors, processed messages |
| Gauge | Value that can increase or decrease | Active connections, queue depth, memory |
| Histogram | Distribution of observations across buckets | Request duration, payload size |
| Summary | Summary of quantiles or stats at measurement source depending on implementation | Latency quantiles within a process |
| Derived / recording metric | Value computed from other metrics | Error ratio, saturation ratio, SLI |

Counters usually require `rate` or `increase` over a window rather than reading absolute values. Gauges should be interpreted by point-in-time or trend. Histograms support aggregating distributions across instances if buckets are designed consistently.

### Naming Conventions

Metric names should:

- Describe the quantity being measured.
- Have clear units, typically indicated in the suffix.
- Be consistent across services.
- Never embed dynamic values into the name.
- Distinguish totals, ratios, and durations.

Examples:

~~~text
http_server_requests_total
http_server_request_duration_seconds
process_cpu_seconds_total
process_resident_memory_bytes
db_pool_connections_active
db_pool_connections_waiting
queue_messages_ready
queue_oldest_message_age_seconds
business_orders_completed_total
business_payment_failures_total
~~~

Exact names must follow the conventions of the metrics system in use.

### Choose Labels with Controlled Cardinality

Labels slice metrics along meaningful dimensions, but every label combination creates an additional time series. Cardinality grows as the product of the value counts of each label.

For example, a metric with 5 regions, 20 services, 10 operations, and 4 outcomes has up to 4,000 combinations before other labels. Adding user ID or request ID with millions of values can multiply series counts rapidly.

Use stable labels such as:

- service.
- environment.
- region.
- operation or route template.
- status class.
- dependency.
- workload type.

Avoid labels with unbounded values such as:

- user ID.
- request ID.
- session ID.
- raw URL or query string.
- email or phone number.
- exception message.
- full SQL statement.
- timestamps or random values.

Detailed identifiers belong in logs or traces with appropriate access control and retention.

### Do Not Mix Quantities with Different Semantics

Do not use the same metric for accepted requests and completed requests. Similarly, do not mix client errors, business errors, and infrastructure errors if different decisions are needed. Aggregate metrics can exist, but component metrics must be preserved to explain them.

## 9. Choose Proper Aggregation and Percentiles

Aggregation can lose information if used improperly. A system-wide average can hide a failing region or tenant.

### Counter Aggregation

Counters are typically computed as rates over a time window:

\[
\text{Request rate} =
\frac{\Delta \text{request counter}}{\Delta t}
\]

Counter resets during process restarts must be handled. Use `rate`/`increase` according to the metrics system's semantics rather than arbitrarily subtracting two points when restarts or scrape gaps occur.

### Histograms and Latency Percentiles

Histograms store observation counts in buckets. When buckets are defined uniformly, data can be aggregated across multiple instances to compute approximate percentiles.

Summaries typically compute quantiles per process or instance; independent quantiles cannot be added or averaged to produce a system-wide percentile. Do not average p95 across instances to conclude overall p95.

When service-wide percentiles are needed, use histograms or distribution aggregation methods that support merging.

### Choosing Buckets

Buckets should cluster around SLO thresholds and actual latency distributions. If an SLO is 300 ms but buckets only exist at 100 ms and 1 second, accuracy at the threshold may be insufficient. Overly dense buckets increase storage and query cost; balance resolution against cardinality.

### Segment by Meaningful Groups

Aggregate by:

- Overall service.
- Critical operations.
- Region or zone.
- Dependency.
- Workload class.
- Tenant tier.

Only segment when there is a specific operational question. Do not build dashboards for every imaginable dimension without a user or corresponding action.

## 10. Design Dashboards from Overview to Investigation

Dashboards must help viewers quickly answer: are users impacted, which feature is affected, since when, to what extent, and which resource is constraining the system.

### Service-Level Dashboard

Prioritize:

- SLIs/SLOs of critical journeys.
- Request rate and business throughput.
- Error ratio and business failure rate.
- p50/p95/p99 latency.
- Saturation and headroom.
- Dependency health.
- Queue age or replication lag if applicable.
- Deployment/change timeline.
- Error budget consumption.

### Resource-Level Dashboard

Can include:

- CPU, throttling, and run queue.
- Memory, GC, OOM, and pressure.
- Disk, inode, IOPS, and I/O latency.
- Network throughput, drops, and retransmits.
- Connection pools, lock waits, and database latency.
- Worker utilization, queue depth, and oldest age.
- Autoscaling, quotas, and replica counts.

### Investigation Dashboard

An investigation dashboard can drill down from service to:

- Operation/route.
- Region/zone.
- Dependency.
- Instance or pod.
- Deployment version.
- Trace exemplar or correlation ID.
- Log error category.

Do not place every metric onto a single screen. Overcrowded dashboards slow down symptom recognition. Organize by questions and viewer roles.

### Example Dashboard Structure

~~~mermaid
flowchart TD
    A["Service overview"] --> B["User journey SLI / SLO"]
    A --> C["RED: rate, errors, duration"]
    A --> D["Dependency health"]
    A --> E["USE: resource utilization, saturation, errors"]
    B --> F["Drill down by operation / region"]
    C --> F
    D --> G["Dependency trace and logs"]
    E --> H["Instance, pool, queue and host metrics"]
    F --> I["Correlate with deploy and change events"]
    G --> I
    H --> I
~~~

## 11. From Metrics to Actionable Alerts

Not every metric needs an alert. Dashboards support exploration and trends; alerts must indicate conditions requiring action within an appropriate timeframe.

### User-Symptom Alerts

Prioritize alerting when:

- Success or availability SLI drops below threshold.
- p95/p99 breaches SLO over a sufficiently long window.
- Business journeys fail to complete.
- Freshness or queue age exceeds deadline.
- Error budget burn rate increases rapidly.

Symptom-based alerts reflect actual impact and help prioritize handling.

### Resource Alerts

Resource alerts detect risks before users are impacted:

- Free disk approaching exhaustion given growth rate.
- Connection pool waiting rising continuously.
- Queue oldest age increasing.
- Sustained CPU throttling or memory pressure.
- Increasing database lock waits and replication lag.
- Autoscaling hitting max replicas or quota.

Do not alert merely because CPU momentarily crosses a threshold without evidence that action is required. Use duration, trends, saturation, or combination with user-facing signals.

### Alerts Must Have Owners and Actions

Every alert should specify:

- Trigger condition and evaluation window.
- Severity level.
- Affected service or journey.
- Receiving person or team.
- Related dashboard and runbook.
- Initial action and escalation criteria.
- How to confirm the alert has resolved.
- How to avoid repetition or noise.

An alert without a clear action increases on-call load without improving reliability.

### Multi-Window Burn Rate

For error-budget-based SLOs, alert on error budget consumption speed across multiple windows. Short windows detect severe incidents; long windows confirm trends and reduce false positives. Specific thresholds must fit the SLO, traffic volume, and on-call policy.

## 12. Avoid Misleading Metrics

A metric set may look complete yet lead to wrong decisions if definitions or measurement sources are flawed.

### Averages Hide the Tail

Average latency can be low while a subset of requests is very slow. Percentiles or histograms are necessary, especially for critical journeys.

### Low CPU Does Not Mean Remaining Capacity

Requests may be waiting on connections, locks, queues, I/O, or dependencies. Observe wait times and saturation across related resources.

### Successful Requests Do Not Equal Business Success

HTTP 200 may only confirm the request was received. Measure business outcomes and final states.

### Low Queue Depth Does Not Guarantee Queue Health

A queue can contain a message stuck for a long time. Measure oldest message age and processing rate.

### High Cache Hit Ratio Does Not Prove Data Correctness

A cache may serve stale data or cache under wrong keys. Freshness and correctness signals are needed.

### Missing Metric Data Is Not Zero

Collector failures or scrape gaps can make dashboards show null or missing points. Never interpret missing telemetry as zero errors. Monitor telemetry pipeline health.

### Aggregation Hides Affected Groups

A large healthy region can mask a small failing region. Segment along meaningful operational dimensions and set appropriate thresholds per group.

## 13. Metric Design Process

Can be implemented through the following steps:

1. **Select critical journeys.** Identify users, outcomes, and criticality levels.
2. **Define outcomes.** Describe success, failure, latency, correctness, and freshness.
3. **Choose SLIs.** Select measurable ratios or distributions along with denominators and data sources.
4. **Map the service path.** Identify components and dependencies involved in the journey.
5. **Select Golden Signals/RED.** Measure latency, traffic, errors, and saturation at service boundaries.
6. **Select USE.** Measure utilization, saturation, and errors for critical resources.
7. **Define metric semantics.** Name, type, unit, labels, cardinality, and aggregation.
8. **Correlate telemetry.** Connect metrics to traces, logs, and change events using appropriate dimensions.
9. **Design dashboards.** Organize overview, service, resource, and drill-down views.
10. **Configure alerts.** Choose symptoms, thresholds, windows, owners, and runbooks.
11. **Validate.** Generate load, simulate failures, and confirm metrics accurately reflect behavior.
12. **Record in ORR.** Document SLIs/SLOs, dashboards, alerts, owners, limits, and evidence.

~~~mermaid
flowchart TD
    A["User journey and business outcome"] --> B["Define success, latency, correctness, freshness"]
    B --> C["Choose SLI and measurement boundary"]
    C --> D["Map service path and dependencies"]
    D --> E["Instrument RED / Golden Signals"]
    D --> F["Instrument USE for critical resources"]
    E --> G["Metric schema, labels and aggregation"]
    F --> G
    G --> H["Correlate metrics, logs, traces and change events"]
    H --> I["Build dashboards and actionable alerts"]
    I --> J["Load / failure validation"]
    J --> K["Evidence and ownership in ORR"]
~~~

## 14. Example: Designing Metrics for a Payment Journey

An e-commerce platform has a payment journey comprising: create request, verify order, call payment provider, record transaction status, and notify result.

### Metrics from the User Perspective

| Metric | Illustrative Definition | Purpose |
|---|---|---|
| Payment completion rate | Valid transactions in completed state / total eligible valid transactions | Measure payment completion capability |
| Payment completion latency | Time from user confirmation to final result or clear status | Measure wait time |
| Unknown payment state rate | Transactions with undetermined result / transactions sent to provider | Detect states needing reconciliation |
| Duplicate charge rate | Transactions recorded or charged multiple times / total transactions | Protect correctness |
| Confirmation freshness | Time from provider confirmation until status appears to user | Measure data freshness |

Definitions must clarify whether pending transactions count as incomplete or are evaluated separately against business deadlines. Do not exclude unknown transactions from the denominator just to make the success rate look better.

### Metrics from the Service and Dependency Perspective

| Component | Metrics |
|---|---|
| Payment API | Request rate, error ratio, p95/p99 duration |
| Order service | Commit latency, transaction failures, lock wait |
| Payment provider | Request rate, timeouts, provider errors, latency |
| Database pool | Active, idle, waiting connections, acquire timeouts |
| Message broker | Publish failures, queue depth, oldest event age |
| Worker | Processing rate, retries, dead-letter count |
| Network | Connection errors, retransmits, DNS/TLS latency |

### Resource Metrics

- CPU usage and throttling of payment workers.
- Memory working set and GC pauses.
- Database connection pool saturation.
- Database I/O latency and lock waits.
- Queue oldest message age.
- Network connection count and provider timeouts.

### How to Investigate a Scenario

If payment completion latency rises while request rate stays stable:

1. Check journey p95/p99.
2. Break down time across payment API, provider, and database.
3. Inspect provider latency and timeouts.
4. Check connection pool waiting and worker concurrency.
5. Inspect queue age if confirmations are processed asynchronously.
6. Cross-reference deployments or configuration changes near onset time.
7. Check unknown payment states and reconciliation to ensure no incorrect transactions occur.

The metric set must help the team identify impacted users, the location of slowness, and the next action, rather than merely showing one aggregate number.

## 15. Testing Metric Quality

Metric instrumentation must be verified as part of the service. A dashboard may display numbers while measuring wrong boundaries or missing a subset of requests.

### Definition Testing

- Does the denominator include the exact eligible requests?
- Are timeouts, retries, cancellations, and duplicates counted consistently?
- At which endpoint is business success confirmed?
- Do metrics have clear units and semantics?
- Are counter resets and scrape gaps handled properly?
- Are label cardinalities controlled?

### Testing via Load and Fault Injection

Scenarios to generate:

- Increase traffic to verify rate and saturation.
- Increase dependency latency to verify duration and trace breakdown.
- Return controlled errors to verify error ratios.
- Slow down consumers to test queue age and lag.
- Constrain connection pools to test waiting and timeouts.
- Increase CPU or I/O load to verify resource signals.
- Shut down collectors or scrape targets to verify telemetry health.
- Deploy a new version to verify change events and dashboard correlation.

Perform fault injection only in authorized environments with clear stop conditions.

### Cross-Check Measurement Sources

Compare metrics against independent sources where appropriate:

- Request counters against gateway access logs.
- Business completions against the transaction ledger.
- Queue depth against the broker console or consumer offsets.
- Database connection metrics against pool telemetry.
- Error rates against incident samples.
- Resource usage against host/container platform metrics.

The goal is to detect missing metrics, double counting, or mismatched definitions.

## 16. Incorporating Metrics into the Operational Readiness Review

ORR must confirm that operations teams can see service health from user experience down to resources and dependencies.

Questions to answer:

- Have critical user journeys been identified?
- Are success, failure, latency, and correctness clearly defined?
- Do SLIs measure the true endpoint of the business journey?
- Are Golden Signals or RED sufficient for critical service boundaries?
- Does USE cover resources and pools that could become bottlenecks?
- Do metrics have clear units, types, owners, and label semantics?
- Is cardinality bounded and monitored?
- Are percentiles and histograms suitable for latency SLOs?
- Do dashboards link user outcomes with dependency/resource metrics?
- Are alerts actionable, with owners and runbooks?
- Is telemetry pipeline health observed independently?
- Have metrics been validated through load/failure tests?
- Are any metrics distorted by sampling, aggregation, or missing data?

Three readiness states can be used:

| State | Conditions Related to Metric Design |
|---|---|
| **Ready** | Critical journeys have SLIs; resources and dependencies have metrics; dashboards, alerts, and owners are validated |
| **Ready with actions** | Non-blocking gaps remain for essential functions, with compensating controls, owners, and due dates |
| **Not ready** | Unable to measure critical user outcomes, unable to detect saturation, or missing alerts/runbooks for major risks |

Having many metrics does not mean a service is ready. ORR must verify whether metrics help on-call engineers make accurate, timely decisions.

## 17. Metric Catalog Template

The template below illustrates how to document metric contracts. Names and thresholds must be adjusted to the actual telemetry system.

~~~yaml
metrics:
  - name: checkout_completion_ratio
    description: "Ratio of valid checkouts completing business flow"
    perspective: user
    type: ratio
    numerator: completed_eligible_checkouts
    denominator: total_eligible_checkouts
    unit: ratio
    owner: commerce-checkout
    sli: true
    dimensions:
      - region
      - checkout_method
      - outcome

  - name: checkout_duration_seconds
    description: "Duration to complete the checkout journey"
    perspective: user
    type: histogram
    unit: seconds
    owner: commerce-checkout
    sli: true
    dimensions:
      - region
      - checkout_method

  - name: payment_provider_request_duration_seconds
    description: "Duration of payment provider calls"
    perspective: dependency
    type: histogram
    unit: seconds
    owner: payments
    dimensions:
      - provider
      - outcome

  - name: db_pool_connections_waiting
    description: "Number of clients waiting for connections"
    perspective: resource
    type: gauge
    unit: connections
    owner: commerce-platform
    dimensions:
      - service
      - pool

  - name: worker_queue_oldest_message_age_seconds
    description: "Age of the oldest unprocessed message"
    perspective: resource
    type: gauge
    unit: seconds
    owner: order-processing
    dimensions:
      - queue
      - consumer_group
~~~

A metric catalog should also specify measurement sources, scrape/collection intervals, aggregation rules, retention, alert links, and definition documentation. Do not put user identifiers or request IDs into metric dimensions without a cardinality budget and concrete operational reason.

## 18. Common Mistakes

**Measuring only CPU, memory, and disk.** These indicators do not show whether users are completing journeys. Outcome and latency SLIs are required.

**Measuring only HTTP status.** 2xx responses may not reflect business success. Measure final states and invariants.

**Using average latency as the sole target.** Tail latency can degrade while average remains low. Use percentiles or histograms.

**Merging all endpoints into a single metric.** A failing route can be hidden by traffic on other routes. Segment by meaningful operations.

**Using unbounded labels.** User IDs, request IDs, or raw URLs cause cardinality to grow rapidly. Move detailed identifiers to logs/traces.

**Confusing utilization with saturation.** High resource utilization does not necessarily mean saturation. Measure queues, waits, throttling, and latency impact.

**Measuring only queue depth.** Old messages can be stuck even when depth is low. Measure oldest message age and processing rate.

**Computing SLIs from sampled telemetry without adjustment.** Sampling can skew error rates or latency. Measure SLIs from appropriate sources or use sampling-aware methods.

**Not measuring the telemetry pipeline.** Collectors or scrapes can lose data, creating falsely quiet dashboards. Monitor ingestion and dropped data.

**Not tying alerts to actions.** Alerts without owners, runbooks, or escalation create noise and increase on-call load.

**Not validating metrics.** Instrumentation can double-count, drop requests, or measure wrong boundaries. Cross-check against independent sources and test with fault injection.

## Conclusion

Metric design must start from user journeys and outcomes, then connect to the services, dependencies, and resources that can constrain serving capacity. SLIs describe the quality to protect; Golden Signals and RED show how the service handles requests; USE helps identify saturated resources. Metrics must have clear semantics, units, labels, aggregations, and owners.

A metric set has operational value when it detects user impact, supports root cause identification, triggers actionable alerts, and provides evidence for SLOs/ORR. Combining business outcomes with resource telemetry lets operations teams know not only how many resources the system uses, but also whether those resources are delivering service at the required quality.
