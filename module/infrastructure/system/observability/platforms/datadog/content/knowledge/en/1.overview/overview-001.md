# What Is Datadog and What Observability Problems Does It Solve

An e-commerce system may still return HTTP success codes while customers have to wait eight seconds to complete checkout. Servers are still running and average CPU is not high, yet user experience has degraded. If each team only looks at a separate screen for servers, applications, or databases, identifying where latency originates will take a lot of time.

Datadog is an observability platform, commonly used as a SaaS service, that helps collect and analyze data from infrastructure and applications. Within the scope of this module, we focus on metrics, logs, APM traces, dashboards, and alerts, while learning how to correlate signals, investigate errors and latency, manage tags, and control ingestion costs.

The practical value of the platform lies in its ability to support a chain of questions: **What is wrong with the system? Who is affected? When did the issue start? Which component should be checked next?** Observability data helps answer those questions; operators still need to verify hypotheses before concluding the cause.

## 1. Learning objectives

After this lesson, you can:

- Explain how Datadog addresses the fragmentation of operational data.
- Distinguish the intended uses of metrics, logs, and traces.
- Describe the basic path from data sources to dashboards and alerts.
- Choose which signal to start investigating a latency or error incident.
- Identify the roles of tags, data quality, security, and cost in an observability deployment.

You do not need to install the Agent or write Datadog queries to take this lesson. Basic knowledge of HTTP, backend applications, and servers will help you relate to the examples more easily.

## 2. From monitoring to observability

### Monitoring: tracking known conditions

Monitoring usually begins with a condition that the operations team has predefined:

- Available disk space falls below an allowed threshold.
- The error request rate exceeds a threshold over a period of time.
- A component stops sending heartbeat signals.

The goal is to detect notable changes and notify the responsible person. A good alert helps the on-call responder know when to act and where to begin checking.

### Observability: inferring internal state from emitted data

Observability emphasizes using the data a system emits to understand its internal behavior, even when the investigative question was not anticipated in advance.

For example, after seeing checkout latency rise, you may need to answer:

- Is only the production environment slow, or is staging slow as well?
- Is the new application version slower than the previous version?
- Is the payment service call or the database query step taking the time?
- Does the issue appear on all instances or only a subset of instances?

Monitoring and observability complement each other. An alert can initiate an investigation; contextualized signals help narrow the scope and test hypotheses.

A good-looking dashboard alone is not enough to create observability. If data lacks service names, does not distinguish environments, or lacks instrumentation in critical code paths, the investigation can still hit a dead end.

## 3. What problems does Datadog solve?

### 3.1. Fragmented operational data

In a system with many services, data can appear in many places: virtual machine metrics, container info, application logs, database statistics, and request processing times. When these sources are collected into a shared platform, operators can move from high-level symptoms to detailed data within the same time range and service scope.

The prerequisite is that sources must have consistent context. Two charts placed side by side do not automatically refer to the same environment or the same group of requests.

### 3.2. Healthy infrastructure while the application is still slow

CPU and RAM indicate resource state, but they do not fully describe user experience. A request can be slow due to waiting for a database connection, waiting on a downstream dependency, lock contention, or retries.

Datadog supports combining infrastructure signals with application signals. Investigators can correlate the timestamp when latency increased with changes in resources and request paths. Coincidence in time is a clue, not sufficient proof to conclude causality.

### 3.3. Not knowing where errors originate

In a distributed system, a request may pass through an API gateway, an order service, a payment service, and a database. If you only have total processing time at the entry point, it is hard to tell which segment consumes most of the time.

APM and distributed tracing represent instrumented operations across a request's lifecycle. Logs add information about business state or errors at a specific point in time. Combining the two sources can help explain why an operation took long, provided the necessary data was recorded.

### 3.4. Too many alerts that are hard to act on

If every minor fluctuation sends a notification, on-call responders easily lose focus. An alerting platform is useful when the operations team selects signals that reflect real impact, defines appropriate evaluation windows, and ties alerts to ownership.

Datadog provides the ability to build monitors on top of observability data. The operations team itself must design the conditions, scope, missing-data handling, and notification content appropriate for their service.

### 3.5. Collecting too much data without getting answers

Increasing log volume or attaching every attribute to a metric can drive up costs without improving investigations. An effective implementation needs to prioritize key operational questions, select appropriate data, and verify the practical usability of that data.

## 4. Three core signal groups

Metrics, logs, and traces are three key signal groups within the scope of this lesson. They represent different aspects of the same system.

| Signal | What does it represent? | Suitable questions | Limits to keep in mind |
| --- | --- | --- | --- |
| Metrics | Numerical values or distributions over time, groupable by tags | How many requests? How does the error rate change? When did latency increase? | Aggregated data usually does not retain full details of individual requests |
| Logs | Event records with timestamp, message, and related attributes | What error did the application record? What state appeared around the incident time? | Difficult to correlate events if lacking structure or context |
| Traces | Instrumented operations during the processing of a request or job | Where did the request go? Which operation took time? | Reflects only instrumented parts and data actually collected and retained |

### 4.1. Metrics: seeing the shape of the problem

Example metrics include request count, failed request count, CPU usage, or processing time distribution.

Suppose in five minutes there are 10,000 requests and 200 requests fail according to the operations team's definition:

```text
Error rate = failed requests / total requests
           = 200 / 10,000
           = 2%
```

It is necessary to clearly define what counts as an error. Counting only HTTP 5xx may not fully reflect business errors; conversely, an HTTP 4xx may be a valid response to invalid input. The definition must match the question being tracked.

For latency, an average can mask a group of users experiencing poor performance. P95 is a percentile: roughly 95% of observed values lie at or below that value, depending on the dataset and calculation method in use. If P95 processing time is 1.2 seconds, that does not mean every request takes 1.2 seconds.

When comparing latency, units, time windows, and request sets must be consistent. Do not average the P95 values of multiple instances and treat that as the P95 of the entire service.

### 4.2. Logs: reading events with context

A log that only says `payment failed` is harder to use than a structured log indicating environment, service, version, and error type.

The example below is **illustrative data**, not a mandatory configuration or proof that correlation features are enabled:

```json
{
  "timestamp": "2026-01-15T09:12:30Z",
  "level": "error",
  "env": "production",
  "service": "checkout-api",
  "version": "1.8.0",
  "message": "Payment dependency timed out",
  "dependency": "payment-api",
  "timeout_ms": 2000,
  "trace_id": "1234567890123456789"
}
```

From this record, an investigator can form the hypothesis that a call to the payment service timed out. The record does not yet prove the payment service is the ultimate cause: the issue could also involve networking, timeout configuration, or caller-side resources.

Jumping from a log to a trace depends on collection configuration, compatible ID formats, and whether the corresponding trace is still available for querying. Adding an arbitrary field named `trace_id` does not guarantee the platform can correlate them automatically.

### 4.3. Traces: seeing the path of work

A trace consists of spans. Each span describes an operation with a start time, duration, and related context. Relationships between spans represent the steps of a request.

```text
Request: POST /checkout
└─ checkout-api: process checkout
   ├─ database: read cart
   ├─ payment-api: send payment request
   └─ database: save result
```

A long span on the `payment-api` call is a reasonable starting point for investigation. You need to examine child spans, errors, logs, retries, and signals from the downstream dependency to understand where that time was spent.

In practice, operations can run in parallel or be nested. Do not simply sum all span durations to infer total request time.

Traces also do not automatically cover every request. Instrumentation, context propagation, sampling, and retention policies affect what can be found. Not finding a trace does not mean that request never occurred.

## 5. How does data flow through Datadog?

The basic flow can be visualized as follows:

```mermaid
flowchart LR
    A[Infrastructure and cloud platforms] --> C[Collection and forwarding]
    B[Instrumented applications] --> C
    C --> D[Datadog: ingestion and data processing]
    D --> E[Queries and dashboards]
    D --> F[Monitors and notifications]
    E --> G[Investigation and operational decisions]
    F --> G
```

### Data sources

Sources can be servers, containers, cloud platforms, databases, or application code. Each source has its own integration mechanism. Some signals require the Agent; some go through integrations, instrumentation libraries, or other forwarding mechanisms.

### Collection and forwarding

The Datadog Agent is a common component for collecting data from the runtime environment. However, one should not assume that simply installing the Agent will make all application signals appear automatically and completely.

For example, to observe the detailed path of a request, the application typically needs appropriate instrumentation and trace context propagation across components. To make good use of logs, the application must emit useful logs and the pipeline must parse the required fields properly.

### Ingestion, processing, and retention

Data must be interpreted with the right types, timestamps, and attributes. An incorrect timestamp or an improperly parsed field can make searching and time correlation difficult.

Filtering, sampling, and retention policies affect both investigative capability and cost. You need to know what data is sent, what data can actually be retrieved, and how long that data remains available.

### Querying, visualization, and alerting

Dashboards help view the state and trends of multiple signals. Monitors evaluate a condition to detect states that require attention. The same metric can be used on a dashboard and in a monitor, but a chart having data does not mean the alert is designed properly.

## 6. Tags are the foundation for correlating signals

Tags are attributes describing data across dimensions such as environment, service, version, region, or owning team. In Datadog, the `env`, `service`, and `version` tag set is commonly used to unify service context.

For example:

```text
env:production
service:checkout-api
version:1.8.0
team:commerce
region:ap-southeast-1
```

If metrics record `service:checkout-api` while logs use `service:checkout`, the same service can be split into datasets that are difficult to correlate. Similarly, mixing production with staging can cause aggregated indicators not to reflect the real user experience.

A tagging convention should answer:

- What is the canonical service name?
- What valid values exist for environment?
- Which deployment does a version correspond to?
- Which team is responsible for handling issues?
- Which attributes are permitted for grouping metrics?

### Cardinality and why not to attach everything as metric tags

Cardinality represents the number of distinct values or value combinations across data dimensions. For metrics, many tag combinations can generate many separate time series.

Suppose a metric is split by 3 environments, 20 services, and 4 regions. If every combination exists, those three dimensions alone can create 240 combinations. Adding a `user_id` dimension with very many values can cause the combination space to grow sharply.

This is a conceptual example of combination counts, not a Datadog billing formula. Actual billing depends on products, data types, configuration, and terms of use.

Values that change per request, such as request IDs, are generally better suited for finding specific events in logs or traces rather than serving as grouping dimensions for every metric. Regardless of where they are placed, sensitivity, access permissions, and cost must still be evaluated.

## 7. Investigation example: slow checkout after deployment

Suppose the system has three components:

```text
User → checkout-api → payment-api → payment gateway
               └────→ database
```

The numbers below are for illustration only. They are not general recommended thresholds.

| Metric | Before deployment | After deployment |
| --- | --- | --- |
| Checkout throughput | About 120 requests/sec | About 125 requests/sec |
| Checkout P95 latency | 350 ms | 2,400 ms |
| Checkout error rate | 0.2% | 0.3% |
| Host group average CPU | 40% | 43% |

### Step 1: determine impact and scope

The error rate rose only slightly, but latency increased sharply. Users may be waiting a long time even though most requests still succeed. Therefore, looking only at error counts will miss part of the impact.

First, verify that the data belongs to production, the right service, the right route, and the right time window. Compare against the baseline under similar traffic conditions if possible.

### Step 2: look for related changes

Check the timestamp when latency began rising against the deployment marker. If data by `version` is available, compare the new version against the old version.

Latency increasing after a deployment makes the software change a hypothesis worth testing. It is not enough to confirm the deployment is the cause, because dependencies or traffic could also have changed at the same time.

### Step 3: use traces to narrow down the location

Select several slow traces with the same context as the metric under inspection. Suppose they show that the `payment-api` call operation is taking much longer than before.

Continue inspecting operations on the `payment-api` side if data has been collected and context propagated. Also check for parallel operations, retries, and uninstrumented gaps.

One slow trace is a single investigative sample. Additional samples and aggregated metrics must be checked before generalizing to the entire service.

### Step 4: use logs and dependency signals to verify

Search logs in the same time range, same service, and same trace when possible. If many logs record timeouts, cross-check with downstream service latency, connection pool status, and available network data.

Nearly unchanged average CPU does not rule out resource exhaustion on a single instance or another component. A group-wide average can hide hot spots.

### Step 5: choose an action and confirm the result

The operations team may consider rolling back, adjusting configuration, or shedding load depending on evidence and change procedures. After the action, continue monitoring latency, error rate, and traffic for long enough to evaluate the impact.

If P95 returns to normal levels, that is evidence of impact mitigation. Determining the root cause may still require further analysis. Record the hypotheses, evidence, actions, and results to avoid mistaking a recovery measure for a complete explanation.

## 8. Dashboards and alerts serve two different needs

Dashboards generally help answer "what are the current state and trends?". For an API, an initial set of views might include:

- Request throughput.
- Error rate or error count according to an agreed definition.
- Latency distribution, such as P50 and P95 when supported by the data.
- Resources and signals of critical dependencies.
- Relevant deployment markers or configuration changes.

Monitors help decide when a condition requires attention. For example, an operations team may want to know when high latency persists while the service has sufficient traffic. Thresholds and evaluation windows must be based on service requirements, baselines, and user impact.

An actionable alert should include the service name, environment, impact description, owning person or team, and initial troubleshooting steps. Links to dashboards or runbooks help shorten the time to find data.

Missing data needs to be considered separately. It can stem from a stopped service, a broken collection pipeline, or a period with zero traffic. Do not automatically interpret every missing-data case as a healthy state or an error state without considering context.

## 9. Cost and data safety are part of the design

### Collect to serve specific questions

Before expanding data collection, define the questions that need answers. For example:

| Question | Minimum data to consider |
| --- | --- |
| Are users waiting longer? | Latency distribution by service, environment, and operation |
| Which version has increased errors? | Error metrics with version context and a clear error definition |
| Which step is a request slow in? | Traces with instrumentation for the relevant steps |
| What type of error did the application record? | Structured logs with accurate timestamps and useful error attributes |

"Minimum" here is a design starting point, not a guarantee that it suffices for every incident. You need to test against a realistic investigation scenario to discover what data is still missing.

### Control volume and retention

Choices such as log level, sampling, retention, metric dimensionality, and number of collection sources all affect queryable data volume and cost. Reducing data can save resources, but it can also lose rare evidence.

Operations teams need to understand the impact of each policy before applying it. Do not treat sampling or data filtering as measures that always preserve full investigative capability.

### Avoid sending unnecessary sensitive data

Do not put passwords, API keys, access tokens, card numbers, or unnecessary personal data into logs and telemetry attributes. Prioritize limiting data at the source, then apply appropriate processing mechanisms and access permissions.

If a transaction needs an identifier for investigation, use a reference ID designed for that purpose. Data appearing in an observability tool does not remove the organization's data protection requirements.

## 10. What does Datadog support and what does it still depend on?

| Need | What Datadog supports | Prerequisites the implementation team must prepare |
| --- | --- | --- |
| Centralized view of system state | Collecting, querying, and visualizing multiple data sources | Connecting sources properly and verifying complete data arrival |
| Investigating errors and latency | Exploring metrics, logs, and APM traces | Appropriate instrumentation, consistent context, and retained data |
| Detecting anomalies needing action | Monitors and notification workflows | Reasonable conditions, ownership, and response procedures |
| Comparing versions | Filtering and grouping by available attributes | Accurate version tags and scoped comparisons |
| Managing collection efficiency | Configuring and tracking data per product capabilities used | Understanding cost models, checking usage, and data trade-offs |

An observability platform does not automatically ensure that an application is adequately instrumented, that data is interpreted correctly, or that root causes are accurately identified. Those factors come from telemetry design, shared conventions, and the investigative capability of the operations team.

## 11. Thought exercise: design a view for a service

Pick a service you understand, such as a login API, order processing, or email sending. You do not need to connect that service to Datadog yet. Write a short note following this template:

```text
Service:
Environment to monitor:
Owning team:

One user experience to protect:
One sign indicating that experience has degraded:

Metric to identify scope and trend:
Log to explain a specific event:
Key operations that need spans:

Tags to standardize:
Sensitive data to exclude:
One collection choice that could increase cost:

When an alert fires, the first three check steps:
```

For example, with an email-sending service, "API request returned success" may not be enough to confirm the email was sent. You need to distinguish request acceptance, queue processing, and actual delivery outcome. How success is defined determines the telemetry required.

Complete the exercise when your note allows someone else to understand the impact to monitor, know which signal starts an investigation, and identify at least one remaining data limitation.

## 12. Common misconceptions

- **Monitoring only CPU and RAM:** easily misses requests that are slow due to waiting on dependencies or shared resources.
- **Assuming lots of logs means good observability:** unstructured logs, inaccurate timestamps, or missing context remain hard to use.
- **Treating a single trace as representative of all requests:** one sample must be cross-checked against other samples and aggregated data.
- **Equating time coincidence with causation:** simultaneous changes are clues that require verification.
- **Setting the same threshold for every service:** latency requirements, traffic, and business impact can differ.
- **Attaching individual user identifiers to every metric:** can sharply increase tag combinations and introduce additional data risks.
- **Treating missing data as no errors:** the collection pipeline itself can fail.

## 13. Self-check

1. Why can a system with a low HTTP 5xx rate still require incident handling?
2. When P95 latency increases, which three parts of an investigation do metrics, logs, and traces support?
3. Why must `env` and `service` tags be consistent across signals?
4. Is a long database call span sufficient to conclude the database is the root cause?
5. If you cannot find a trace for a request, what assumptions do you need to check?
6. How can a new collection rule simultaneously affect cost and investigative capability?

A good answer should relate data to its scope and limitations. For example, question 4 should state that a long span points to where time was observed, while the cause could involve queries, connection waiting, networking, or other factors requiring verification.
