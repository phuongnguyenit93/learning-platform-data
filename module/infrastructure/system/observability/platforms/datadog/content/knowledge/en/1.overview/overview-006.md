# Data Flow from Emission Source to Querying and Alerting

An application writing a log does not mean that log is searchable yet. A running Agent does not mean every metric reaches Datadog. A dashboard displaying data does not prove that a monitor evaluates the right scope and sends notifications to the right responder.

To operate a system with data, you must understand the entire path: where data is created, who collects it, what gets transformed or dropped, when data becomes queryable, and what conditions trigger an alert. Each stage has its own responsibilities, latency, and verification methods.

This lesson builds a mental model for reading data flows in Datadog, applicable to infrastructure and applications with metrics, logs, traces, and related signals. The goal is to trace a data point from source to operational outcome rather than checking only a single component in isolation.

## 1. Big picture of the data path

A generalized flow can be represented as follows:

```mermaid
flowchart LR
    S[Emission source] --> C[Local collection or ingestion]
    C --> P[Processing and context enrichment]
    P --> T[Transport]
    T --> I[Platform ingestion]
    I --> R[Signal-specific processing]
    R --> D[Retention and query serving]
    D --> Q[Queries and dashboards]
    D --> M[Monitor evaluation]
    M --> N[Notification routing]
    N --> A[Human or response workflow]
```

This is a functional model. A real system may combine multiple steps into one component, include intermediate collectors, or go directly from source to an ingestion API. The order of certain processing steps also depends on the data type and integration path.

For example:

- Host metrics may be collected by the Datadog Agent and sent to Datadog.
- Applications may send custom metrics via DogStatsD to the Agent before forwarding.
- Tracing libraries may send APM data via the Agent per supported configuration.
- Logs may flow from files, stdout, or an integrated source through collectors and processing pipelines.
- Cloud service data may arrive from provider integrations via configured access or forwarding mechanisms.
- Systems using OpenTelemetry may have an SDK or collector in the path, then export data via Datadog-supported methods.

Not every signal passes through a host Agent. When diagnosing, sketch the exact route of the signal under inspection, including every intermediate component.

## 2. Stage 1: data emission sources

### 2.1. What can a source be?

| Source | Typical emitted data | Questions to clarify |
| --- | --- | --- |
| OS, host, container | CPU, memory, filesystem, network, process state | On which resource and within which scope is it measured? |
| Application | Business metrics, logs, spans, profiles | Which event is measured, at what moment, and with enough context? |
| Database, cache, queue | Connections, queries, latency, backlog, errors | Is access granted and necessary observability enabled? |
| Cloud services | Metrics, logs, events, and resource metadata | At what cadence does data update, and under which account and region? |
| Deployment systems | Deploys, config changes, versions | Are change markers tied to the right service and environment? |

Data exists only if the source actually emits it or a collector actually measures it. Installing the Agent does not automatically create every business span, error log, or revenue metric a user might want to view.

### 2.2. Defining data before sending

Suppose an application emits the metric `shop.checkout.completed`. You must define what "completed" means:

- Started checkout processing?
- Received successful payment result?
- Wrote the order successfully?
- Returned a success response to the client?

Different definitions produce different numbers when retries, timeouts, or asynchronous processing occur. If an operation can be retried, decide whether each attempt or each business outcome is counted once.

Units must also be explicit. A duration value of `250` could mean milliseconds or microseconds. If the source and dashboard interpret it differently, the transport pipeline may work flawlessly yet operational conclusions will be wrong.

### 2.3. Attaching time and identity at the source

The source should provide or allow determining:

- When the event or measurement occurred.
- Service, environment, and version where appropriate.
- Related resources such as host, container, cluster, or region.
- A correlation identifier for an operation, if logs and traces need linking.
- Business attributes sufficient to explain data without collecting unnecessary sensitive info.

An identifier attached inaccurately at the start can propagate across all dashboards and alerts. Conversely, an attribute not created at the source may be impossible to recover accurately at the end of the path.

## 3. Stage 2: collection and local ingestion

### 3.1. Role of the Agent and collectors

The Datadog Agent is a common component for collecting infrastructure data and connecting application data to the platform. Depending on configuration, related functions can include running integration checks, receiving metrics via DogStatsD, collecting logs, or receiving tracing data.

Alongside the Agent there may be in-app libraries, OpenTelemetry collectors, cloud forwarders, or other components. Each component should be defined by its specific role:

```text
Application creates span
  → tracing library holds context and finishes span
  → configured tracing receiver
  → transport to Datadog
```

An active tracing library inside a process does not mean the receiver is ready. A healthy Agent also does not prove the library was initialized or that real requests are instrumented.

### 3.2. Check three things independently

For a collector, three questions to check independently are:

1. **Is it running?** The process or service is active and not crash-looping.
2. **Can it read the source?** Paths, permissions, sockets, endpoints, or cloud permissions are correct.
3. **Is it discovering and sending the right data?** Checks, source settings, filters, and outputs actually match the target signals.

For example, a running log collector without read permission on new files will not ship application logs. An Agent connected to Datadog that fails to discover containers properly will still miss data from those containers.

### 3.3. Pull and push models

In a pull model, the collector actively reads a source or queries an endpoint. In a push model, the source or an intermediary sends data to a receiver. A pipeline can combine both.

| Model | Things to watch |
| --- | --- |
| Pull | Collection frequency, access permissions, source timeouts, last check status |
| Push | Receiver address, authentication, reachability, send rate, and behavior when receiver is busy |
| Intermediate forwarding | Configuration at each hop, cumulative lag, buffers, and retry policies |

Cloud data may have its own publication cadence. An integration newly enabled without immediate data is not necessarily broken; distinguish reasonable initialization time from permission errors or wrong resources.

### 3.4. Short-lived resources make collection harder

Containers or jobs can terminate before the next collection cycle. Log files may be rotated or deleted; buffered data in memory can be lost when a process stops abruptly. Emission and flush-on-exit behavior must match the job's lifespan.

Do not assume every signal can be re-read from the source after the source disappears. If data is required to investigate incidents on short-lived jobs, verify both normal completion and abrupt termination cases separately.

## 4. Stage 3: processing and data enrichment

Data can be processed at the source, Agent, intermediate collector, or within the platform. Know which transformations happen where, because an attribute stripped early usually cannot be used for filtering downstream.

### 4.1. Common processing operations

| Operation | Purpose | Risk when misconfigured |
| --- | --- | --- |
| Parse | Extract fields from JSON or text | Fields remain inside the message and are not recognized as expected |
| Time normalization | Determine timestamp and time zone | Data appears outside the query window |
| Normalize service, env, version | Create consistent context | One service splits into multiple groups or mixes environments |
| Metadata enrichment | Add host, container, cloud, team | Wrong tags can mislead investigations to the wrong resource |
| Filter | Drop unneeded data | Lose evidence if conditions are overly broad |
| Sample | Reduce volume per policy | Retained subset misrepresents the whole if misinterpreted |
| Mask or scrub sensitive data | Reduce unnecessary data collection | Leaks may remain in other fields or needed context may be lost |
| Aggregate | Combine multiple observations into compact data | Details are lost; aggregation may not suit the quantity |

Not every data path supports every operation at every location. Actual design must rely on the capabilities of the integrations and products in use.

### 4.2. Example of a log through processing

The application emits the following illustrative record:

```json
{
  "time": "2026-11-29T03:15:00.120Z",
  "severity": "ERROR",
  "app": "checkout-api",
  "environment": "prod",
  "release": "2026.11.29.1",
  "message": "Payment authorization timed out",
  "duration_ms": 2000,
  "request_id": "req-pipeline-example-01"
}
```

Processing rules can interpret `time` as the event timestamp and `severity` as the log level, while mapping source fields into the appropriate service, environment, and version context. This mapping must be configured or supported by the integration; picking an arbitrary JSON key does not guarantee it becomes a standard Datadog attribute.

After processing, operators expect to search records by service, environment, time range, and defined error attributes. If the log is present yet `service` was mapped wrongly, searching by the correct service may return empty results.

### 4.3. Impact of processing order

Suppose a pipeline needs to scrub sensitive data from one field, then derive another field from the original. If ordering or conditions are wrong, the new copy may still contain sensitive info. Similarly, filters based on `env` only work as intended if `env` has already been extracted by the time the filter applies.

When modifying pipelines, think about both new data and usability of historical data. Changing an ingestion rule should not be assumed to rewrite all previously stored history.

### 4.4. Tags have operational value and cost

Keys like `service`, `env`, `version`, region, or cluster help slice query scope accurately. However, adding per-request identifiers as metric tags can create vast numbers of time series.

A sensible rule is to select attributes based on the question to answer and the signal type. Detailed fields used to locate a single log or trace are not necessarily suitable for grouping every metric. Endpoint names with unique parameters should also be normalized into routes where possible, rather than generating a new name for each resource.

## 5. Stage 4: transport to Datadog

### 5.1. Destination, authentication, and connectivity

The transport path must target the organization's right Datadog site or region, using the right receiver type and matching authentication method. Configuring submission to the wrong site can prevent users from seeing data in the open organization even when the sender appears active.

Common failure categories include:

- Non-functional DNS or network connectivity.
- Firewalls, proxies, or network policies blocking egress.
- Missing, invalid, or revoked credentials.
- Mismatched endpoint, site, or TLS configuration.
- Rate limits or capacity constraints causing data rejection or throttling.
- Full internal queues or processes terminating before flushing finishes.

Credentials must be managed via appropriate secret mechanisms. Avoid placing keys in public examples, diagnostic logs, or source repositories.

### 5.2. Bounded buffering and retries

Buffers help absorb brief fluctuations between data creation rate and send rate. Retries can overcome transient errors. However, both depend on memory limits, disk capacity, time bounds, and the implementation of each component.

Do not assume the Agent, library, or collector always durably persists all data until the network recovers. You need to know:

1. Is data held in memory or on disk?
2. What is the maximum queue size and what gets dropped when full?
3. How long do retries continue and is backoff used?
4. On restart, does queued data survive?
5. Does the component expose metrics or logs on dropped data, send failures, and queue depth?

For datagram-based submission paths, a successful send call in the application may mean only that data entered the local network stack. It does not guarantee the destination platform ultimately received and stored the data. Reliability guarantees must be evaluated end-to-end across the full transport path.

### 5.3. Retries can create duplicates

If the sender receives no acknowledgment after the receiver has already processed the payload, retrying can produce duplicate data depending on transport and receiver mechanisms. Do not assume all telemetry data carries exactly-once processing guarantees.

For critical business figures, understand the impact of duplicates, retries, and counting methods. Observability data supports operations; using it as a financial ledger or transaction source of truth requires a dedicated design meeting those requirements.

### 5.4. Latency is the sum of stages

```text
Visible data latency ≈
  collection wait time
  + batching or flush wait time
  + queue wait time
  + network and retry time
  + ingestion processing time
  + time until query visibility
```

This formula is a mental model, not a Datadog timing commitment. Stages can overlap, and specific characteristics vary by signal type.

A chart lagging behind real time by a constant offset differs from a delivery pipeline whose lag keeps growing. The second case can reflect a backlog or processing throughput failing to keep pace with the source.

## 6. Stage 5: ingestion, retention, and queryability

### 6.1. Distinguishing data states

The states below help avoid premature conclusions:

| State | What is known | What is NOT yet guaranteed |
| --- | --- | --- |
| Generated | Source emitted or wrote the data | Collector successfully read it |
| Collected | A component received source data | Successfully sent to Datadog |
| Sent | A transport action occurred | Receiver accepted and fully processed it |
| Ingested | Platform received data along configured path | All fields are accurate and every query sees it |
| Processed, retained | Passed through corresponding policies | Current user has permissions and is querying the right scope |
| Queryable | Data appears in a matching query | Dashboards and monitors use the exact same conditions |
| Evaluated | Monitor ran evaluation per configuration | Notifications were routed and received successfully |

For logs, concepts of ingestion, indexing, long-term archiving, or searchability depend on configuration and products in use. For traces, collected data and the subset of traces retained for search can also differ. Do not use one state as an umbrella term for all the others.

### 6.2. Signal type determines storage and query form

Metrics are typically served as time series, with aggregations over time and by tag groups. Logs retain records with attributes for searching and analysis per configured capabilities. Traces retain span details and execution relationships per collection, processing, and retention policies. Profiles retain aggregated execution information by profile type and context.

Therefore, you cannot assume "telemetry stored" means every query has identical resolution, retention duration, and granularity.

A multi-day chart may use different aggregation granularity than a few-minute chart. A subset of traces selected for investigation may prioritize errors or slow requests. Understand the data source behind results before using them to compute ratios across all requests.

### 6.3. Cost policies live at multiple points

Filtering decisions at the source can reduce generated and transported volume. Filtering after an ingestion stage impacts only from that stage onward. Indexing or retention choices can alter searchability and associated costs, yet should not be assumed to reduce every upstream cost component.

When setting cost-reduction goals, state explicitly which quantity is being reduced: metric series count, log volume shipped, data processed, searchable dataset, or retention duration. Specific billing mechanics must be cross-checked against configurations and service terms in use.

## 7. Stage 6: from data to queries and dashboards

### 7.1. Queries can make valid data look missing

A query depends on:

- Correct metric name or data type.
- Time range and time zone.
- Filters for service, environment, version, region, or resource.
- Access permission scope.
- Grouping, aggregation, and transformation functions.
- Sampling, retention, or late-arriving data characteristics.

Suppose a source records a wrong timestamp from the previous day. Logs can still be ingested yet fail to appear when a user searches "last 15 minutes." If logs are tagged `env:production` while the query filters `env:prod`, widening the time window will not fix the mismatch.

Start troubleshooting with a controlled, sufficiently broad filter, then narrow down one condition at a time. Avoid changing multiple conditions randomly at once, as it becomes hard to tell what actually made the data appear.

### 7.2. Aggregations affect conclusions

Total traffic sum and average traffic per instance answer two different questions. Service-wide error rate must be computed from total errors and total requests in the same scope; averaging rates across groups carrying different loads causes bias.

Similarly, do not average instance percentiles to infer a system-wide percentile. Use distribution data and aggregations that preserve that mathematical meaning.

Dashboards should clearly display units, observation windows, and tag scope. A widget titled "Latency" without stating whether it shows average, p95, or p99 easily leads to wrong decisions during an incident.

### 7.3. Dashboards do not define monitors

A dashboard may use viewer-selected filters or template variables. A monitor has its own query, evaluation window, and scope. If a dashboard views `prod` while a monitor includes test environments, the two results can differ despite using the same metric.

When reconciling, compare actual components: query, tag scope, aggregation, evaluation window, missing-data handling, and evaluation delay. Identical display names do not guarantee two objects are equivalent.

## 8. Stage 7: monitor evaluation

A monitor turns data into states according to configured conditions and evaluation schedules. States can reflect normal, warning, alert, or no-data depending on monitor type and settings.

### 8.1. A monitor needs more than a threshold

For example, an operational intent is: "Detect when the checkout request failure rate spikes in production." To turn this intent into a meaningful configuration, specify:

1. How requests and failures are defined.
2. Which data source and metric are used.
3. Which service, environment, and groups to isolate.
4. Evaluation window and data arrival cadence.
5. Warning threshold, alert threshold, and recovery conditions if applicable.
6. Behavior when there is zero traffic or missing data.
7. Data arrival delay to account for.
8. Recipients and required investigative information.

If a service receives only one request in several minutes, one error creates a 100% rate yet lacks context about scale. You may need a minimum-traffic condition or logic aligned with real impact severity.

### 8.2. Late-arriving data and evaluation windows

Suppose an event occurs at 10:00:00, is sent at 10:00:15, and becomes queryable only at 10:00:30. A monitor evaluating too close to the current moment might not see that data yet.

Monitor types and data sources may support options for evaluation windows or evaluation delays. The goal is balancing detection speed against data completeness. Waiting too little can cause flapping; waiting too long slows response.

Evaluation delay cannot fix permanently lost data. It helps only when data genuinely arrives after a predictable lag.

### 8.3. Missing data needs a clear policy

No data can mean:

- The service has stopped.
- The collection path has failed.
- There was zero traffic in that interval.
- A tag group never existed or disappeared.
- The metric is emitted only when a specific event type occurs.

Choose behavior aligned with the metric's meaning. For a heartbeat from a component expected to run continuously, missing data may be an issue requiring investigation. For a counter emitted only on rare business events, zero new points can be normal.

If you need to distinguish a zero-traffic service from lost telemetry, you typically need additional signals about collection health or component liveness. A single metric alone is not always sufficient.

### 8.4. Alert grouping and recovery lifecycle

A monitor can evaluate the whole scope or evaluate per group such as service, host, or region. Too many groups can generate alert floods; grouping too broadly can mask a small but critical cohort.

Recovery conditions must reflect that the system has returned to an acceptable state. If new data stops arriving, do not assume "errors are gone" without understanding the missing-data policy. When testing a monitor, verify both the transition from normal to alerting and from alerting back to normal.

## 9. Stage 8: notification routing and response

### 9.1. Alerting and notifying are two different outcomes

A monitor can transition state correctly yet notifications never reach the responsible person. Causes include misrouting, incomplete integrations, mutes, maintenance windows, grouping policies, or failures at the receiving system.

An end-to-end test must confirm:

```text
Valid data
  → accurate query
  → accurate monitor state
  → notification action generated
  → received by the right target
  → responder understands what to do
```

Sending a test notification can verify part of the routing path, yet does not prove the monitor's query and conditions will accurately detect a real incident. Testing state transitions with controlled synthetic data is needed to verify that part.

### 9.2. Notifications need enough context to act

A useful notification typically states:

- Affected service and environment.
- Which condition was violated and over what time scope.
- Related resource group or version, if available.
- Links to the monitor, dashboard, or investigative query.
- Initial check steps and relevant operational runbook.
- Designated owner or escalation path.

A notification saying only "CPU high" fails to indicate which host, which service, or whether users are impacted. Conversely, stuffing too many logs and sensitive data into notifications makes them hard to read and unnecessarily expands access scope.

### 9.3. Response forms a feedback loop

Operators use data to investigate, mitigate impact, verify recovery, and improve the system. After an incident, blind spots should be converted into concrete changes: adding missing attributes, fixing parsers, tuning monitors, or recording deployments more completely.

This turns observability into a learning loop. Pipeline quality is judged by its ability to support decisions, not solely by the volume of data ingested.

## 10. Example: tracing a single data point end-to-end

Suppose a team wants to verify detection of checkout failures in a test environment.

### 10.1. Define an identifiable test marker

Trigger a controlled operation carrying a test identifier in logs or traces per data policy. For metrics, use names and tags with stable value sets, avoiding creating a new tag per test run.

Set explicit expectations:

| Step | Expectation |
| --- | --- |
| Source | One test operation produces exactly one failure per definition |
| Instrumentation | Related metric, log, and trace are created if configured |
| Collection | Collector reads the right source and reports no related errors |
| Transport | No signs of rejected submissions or abnormal backlog growth |
| Processing | Timestamp, service, and environment are recognized accurately |
| Querying | Data is found within expected time range and filters |
| Monitor | Test condition transitions monitor to expected state |
| Notification | Test-designated target receives accurate content |
| Recovery | When the operation returns to normal, state transitions as designed |

Execute within authorized test boundaries, using appropriate destinations to avoid triggering unintended operational alarms.

### 10.2. Record timestamps

An example observation might look like:

```text
10:00:00  Test operation occurs in application
10:00:01  Application writes log and completes span
10:00:12  Data begins appearing in matching query
10:01:00  Monitor evaluates window containing test operation
10:01:05  Test target receives notification
```

Timestamps are illustrative, not fixed product latency expectations. For aggregated data, intermediate timestamps of an individual request may not be observable. When so, note explicitly which timestamps were measured directly and which were inferred from data windows.

### 10.3. When results do not appear, stop at the last boundary with evidence

If logs appear in Datadog while metrics do not, do not assume the entire network path is broken. The two data types may traverse different configurations and endpoints.

If metrics are queryable yet the monitor has not changed state, check the query and evaluation schedule first. If the monitor changed state yet no notification arrived, move on to check routing, mutes, and the receiving system.

This approach narrows failure zones by evidence. Every step demands a concrete answer about the data under test, rather than merely checking the "running" status of a component.

## 11. Troubleshooting table by symptom

| Symptom | Priority stage to inspect | Evidence to look for |
| --- | --- | --- |
| No data at all from a host | Source, Agent, connectivity, and auth | Agent status, check errors, submission errors, right site and org |
| Metrics present but no logs | Log config and permissions, log shipping path | Log source enabled, right path, file has data, filters not dropping all |
| Raw logs exist but cannot filter by desired fields | Parsing and normalization | Parsed fields, data types, and accurate attribute names |
| Data appears outside expected time range | Timestamps and lag | Source clock, time zone, timestamp parser, ingestion time |
| Log-to-trace correlation broken | Context and correlation field processing | IDs injected properly, context propagated across processes, consistent service/env |
| Figures jump suddenly after pipeline edit | Processing rules, duplicates, group scope | Duplicate records, changed filters, new tags, whether count definition changed |
| Data appears progressively more delayed | Collection, queues, and transport | Backlog, ingress/egress rates, retries, and collector resources |
| Dashboard normal while monitor alerts | Query and evaluation | Tag scope, windows, aggregation, thresholds, and missing-data handling |
| Monitor in right state yet no notification | Routing | Recipients, integrations, mutes, maintenance, and delivery results |
| Cost increases while host count stays flat | Volume and cardinality | New metrics, tag combinations, repetitive logs, sampling or retention changes |

This table only suggests starting points. Confirm the actual data route before inferring which component is responsible.

## 12. Monitoring the observability pipeline itself

The observability path is itself a system that must be operated. Depending on components and supported capabilities, useful information includes:

- Whether collection components are running and using the intended configuration.
- Source read errors, parse errors, and dropped data counts.
- Queue fill levels, retry counts, and dropped payloads.
- Authentication errors or receiver responses.
- Latency from emission time to usability.
- Sources that went unexpectedly silent.
- Data volume and metric series counts by service or responsible team.

Avoid relying solely on a single observability source to confirm that very source is always healthy. If the entire export path breaks, health data traveling the same path can disappear too. Combining local checks, source status, and visibility at the receiving end increases reliability.

A periodic heartbeat signal or a controlled end-to-end canary check can prove data continues flowing through critical stages. Design checks so they do not create unbounded cardinality, do not distort business metrics, and have clear success criteria.

## 13. Practice exercise: map a service's data path

Choose a service you have permission to observe. Use a table to map the data path:

| Column | Content to record |
| --- | --- |
| Signal | A specific metric, log source, or tracing path |
| Emission source | Process, library, OS, or cloud service |
| Collection component | Agent, SDK, collector, forwarder, or integration |
| Processing operations | Parsing, tag enrichment, filtering, sampling, masking, or aggregation |
| Transport path | Intermediate hops and destination site |
| Data policies | Choices affecting searchability and retention |
| Verification query | Filters, time range, and expected results |
| Related monitor | Window, conditions, grouping, and missing-data behavior |
| Notification target | Destination and how delivery success is verified |
| Unknowns | Stages lacking evidence or unverified configurations |

Then complete these tasks:

1. Pick a safe test operation and describe expected data at the source.
2. Identify where `service`, `env`, and `version` are attached, if those fields apply.
3. Find evidence that data crossed each observable boundary.
4. Compare the event timestamp with when data appeared in queries.
5. Explain one scenario where data could be lost, delayed, or duplicated.
6. Compare the dashboard query and related monitor, pointing out meaningful differences.
7. Inspect how the monitor handles missing data and how notifications are routed.
8. Propose one concrete improvement to reliability, context quality, or collection cost.

Learners complete the exercise when they can explain a query result or alert based on the actual data path. When data is missing, they know which boundaries have been proven and which need inspection next; when data appears, they know what conditions make it reliable enough to support operational decisions.
