# Choosing Signals That Reflect User Experience

A valuable alert must indicate what problem users are experiencing or are at risk of experiencing soon. Increasing CPU, nearly full memory, or a pod restart are useful signals for operational investigation, but they do not by themselves prove that users cannot complete their tasks. Conversely, a service can answer every request with HTTP 200 and still cause users to wait too long, receive stale data, or fail to complete a transaction.

In the `DEVOPS_ALERTING_STRATEGY` module, signal selection starts from service health, SLOs, and user impact. Therefore, you need to identify the journey or commitment to protect, measure the quality users actually receive, and then add internal signals to explain and forecast problems. This lesson focuses on how to select those signals and verify whether they accurately represent the experience.

## 1. Start from user behaviors and critical journeys

Before choosing metrics, describe what users need to accomplish. For example, in an online store, critical behaviors might include:

- Opening a product page and viewing valid, up-to-date information.
- Adding a product to the shopping cart.
- Completing payment and receiving order confirmation.
- Checking order status after placing an order.

Each behavior may traverse multiple components: browser or app, API gateway, business services, database, payment system, and background processing queues. One component reporting a healthy status does not guarantee the entire journey succeeds. For example, the order creation API may return quickly while the message sent to the payment system is stuck in a queue; the user still has not received confirmation.

For each behavior, clarify:

1. **Success condition:** what result must the user receive for it to be considered complete?
2. **Failure condition:** timeouts, business errors, incorrect data, or a result not appearing after what deadline?
3. **Acceptable duration:** how long can the user wait before the experience is considered degraded?
4. **Scope to protect:** the entire service, a business flow, a region, a platform, or a specific user group?
5. **Criticality:** does this behavior affect core functionality or only a secondary utility?

For example: for a payment operation, success is not just the API returning HTTP 200. The system must record a valid transaction, send the request to the payment gateway, and create a status that the user can look up. The definition of success must match the system's business contract; if you only measure HTTP responses, alerts may miss failures in downstream processing steps.

A simple journey map helps find the right measurement points:

```text
User
   |
   v
Browser / app
   |
   v
Order creation API
   |
   +------> Database
   |
   v
Payment processing queue
   |
   v
Payment gateway
   |
   v
Order status and confirmation
```

At each step, identify which signal proves that the step is working and which signal proves the entire journey has completed. If there are asynchronous operations, measure the total time from when the user submits the request until the final result is usable.

## 2. Translate experience into measurable SLIs

An SLI (Service Level Indicator) is a quantitative measurement of an aspect of service quality. A good SLI has a clear definition, an identified data source, a reasonable denominator, and a direct relationship to what users experience.

Common SLI categories:

| Experience dimension | Question to answer | Example measurement |
|---|---|---|
| Availability / Success | Can users complete valid operations? | Ratio of eligible requests processed successfully |
| Latency | How long do users have to wait? | p95 API response time or journey completion time |
| Correctness | Are results accurate and consistent? | Ratio of transactions with valid outcomes, without incorrect recording |
| Freshness | Is the data users see fresh enough? | Age of data or synchronization lag |
| Completion | Do asynchronous tasks finish? | Ratio of tasks completed within the committed deadline |

Not every service needs all of these SLIs. Choose the dimensions tied to critical behaviors. A search service may need latency, success, and freshness; a payment processing service needs success, correctness, and completion; a content delivery system may need availability, latency, and freshness.

### Success ratio and denominator definition

Success ratio is commonly calculated as:

`success ratio = number of valid successful requests / total number of valid requests`

The difficulty lies in defining "valid" and "successful". Do not mechanically include every request in the denominator. Health probe requests, internal requests, intentionally canceled requests, or operations outside the service commitment may need to be classified separately. However, do not exclude errors just because they carry a 4xx status code: if the error is caused by the service returning an invalid contract or rejecting valid data, users are still impacted.

Define outcomes using business labels or deliberate classification, such as `outcome="good"` and `outcome="bad"`, rather than relying solely on HTTP status codes. Timeouts, closed connections, dependency errors, and indeterminate results need consistent classification rules.

Example Prometheus query illustrating the success ratio of classified checkout requests:

```promql
sum(rate(http_requests_total{
  service="checkout",
  outcome="good"
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout",
    outcome=~"good|bad"
  }[5m])),
  0.000001
)
```

Metric names and labels in the example must be adjusted to match actual instrumentation. The minimum denominator value only avoids division by zero; it does not solve the case of no traffic. When there are no requests, a ratio may not be statistically meaningful. Handle that situation separately, such as with synthetic checks or missing-telemetry alerts, instead of interpreting it as 100% success.

### Latency and percentiles

Average response time can hide a terrible experience for a small group of users. If most requests are fast but a few hang for several seconds, the average can still look normal. Therefore, observe percentiles:

- **p50:** the duration of the request at the middle of the distribution, representing the typical experience.
- **p95:** 95% of requests are faster than or equal to this value; helps expose a significantly slow tail.
- **p99:** focuses on the slowest group of requests, useful for services with strict requirements or high traffic.

Example p95 query from a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

The unit of the example metric is seconds. Confirm that the histogram has buckets suited to the SLO threshold and that the metric is collected across the proper request boundary. If you only measure duration in a single handler while the user has to wait on the gateway, database, and dependencies, that measurement does not fully represent the time they experience.

For multi-step journeys or asynchronous processing, measure end-to-end time from when the request is received until the result is usable. Per-stage timings can be added to pinpoint causes, but the primary SLI should reflect the commitment users care about.

## 3. Select foundational signals: traffic, errors, latency, and saturation

These four signal groups are commonly called the golden signals. They provide a good reference framework for services, though they are not a mandatory checklist to alert on everywhere.

### Traffic — actual demand

Traffic shows how many requests or how much work a service is receiving. It can be measured in requests per second, transaction count, tasks enqueued, or active users.

Traffic helps answer:

- Has traffic dropped suddenly compared to normal patterns?
- Is there a load spike exceeding serving capacity?
- Has a critical business flow stopped generating requests?

Low traffic is not always an error. At night, traffic may drop naturally. Conversely, a payment flow that normally has continuous demand suddenly having zero transactions may indicate a failure in the frontend, gateway, or login process. Understand operating schedules, seasonality, and baselines before setting thresholds.

### Errors — unsatisfactory outcomes

Errors measure the rate or count of failed operations. Classify them by cause and impact:

- Errors caused by the service or a dependency.
- Timeouts and dropped connections.
- Business errors that prevent users from completing an operation.
- True input errors caused by users submitting invalid data.
- Platform or client errors affecting a specific user segment.

Error ratio is usually more useful than absolute error count when traffic fluctuates. However, absolute error count remains valuable when estimating how many users or transactions are affected. A high error ratio across three requests may be less severe than a small ratio across millions of transactions; look at both ratio and scale.

### Latency — waiting time

Latency should be measured at the boundary users care about. For a synchronous API, that may be the time from receiving the request to sending the response. For a background processing flow, it may be the time from accepting the job until the result is complete.

Distinguish between:

- Application processing time.
- Wait time in a queue or connection pool.
- Time spent calling dependencies.
- End-to-end time observed by the client.

If you only measure internal processing time, the system may report healthy while requests have been waiting a long time at the gateway or in a queue.

### Saturation — proximity to limits

Saturation indicates how close a resource or component is to its capacity limit. Common signals include:

- CPU utilization and CPU throttling.
- Available memory, memory pressure, and OOM conditions.
- Queue depth, age of the oldest item, and wait time.
- Connection pool or worker pool utilization.
- I/O, file descriptor limits, or connection limits.

Saturation is often an early signal that helps forecast incidents. It becomes a high-urgency alert when there is evidence that the limit is reducing success, increasing latency, or threatening a critical flow. For example, increasing queue depth is not necessarily an incident if workers are still processing quickly; however, the oldest task age rising continuously and exceeding the completion deadline is a more direct indicator of user experience.

## 4. Measure at the right boundaries: client, service, and dependency

A service has multiple observation points. Each point answers a different question.

| Measurement point | Typical signals | What it can miss |
|---|---|---|
| Browser / app | Load time, client errors, completed user actions | Cannot always identify which backend component caused the failure |
| Synthetic monitoring | Outcome of a simulated journey from test locations | Does not represent every real device, network, and user |
| API gateway / edge | Request rate, status, latency from the edge perspective | May not reflect background processing outcomes after the response |
| Service | Per-endpoint SLIs, business errors, processing time | May miss latency at the client or gateway |
| Dependency | Errors, latency, pools, and limits of dependent systems | A slow dependency may not affect every journey |
| Business workflow | Completion ratio, final state, task age | Requires business instrumentation and accurate state definitions |

### Real User Monitoring and synthetic monitoring

**Real User Monitoring (RUM)** collects experience data from real user sessions. It helps detect differences across browsers, devices, app versions, regions, or network quality. RUM is useful when the backend is healthy yet a group of users still experiences JavaScript errors, slow rendering, or failed requests due to network issues.

**Synthetic monitoring** proactively runs a test journey on a schedule or from multiple locations. It helps detect loss of accessibility even when no real users are sending requests. A synthetic check can log in with a test account, open a critical page, and verify that an operation completes. Test accounts must have restricted permissions, protected credentials, and must not trigger unintended real transactions.

The two approaches complement each other. Synthetic checks are controlled and repeatable; RUM reflects diverse real-world environments. Do not treat a single probe in one region as proof that all users have a good experience.

### Web experience signals

For web applications, Web Vitals metrics can supplement the view of loading and interaction experience:

- **LCP (Largest Contentful Paint):** time until the largest content element in the viewport is rendered.
- **INP (Interaction to Next Paint):** response delay after a user interaction.
- **CLS (Cumulative Layout Shift):** extent of unexpected layout shifts during loading.

Analyze these by percentiles and appropriate segments, such as device, page type, or release version. These metrics help evaluate frontend quality; they do not replace SLIs for business outcomes like payment completion.

## 5. Signals for asynchronous tasks and data

Not every operation finishes when the API returns a response. An API can accept a task quickly while the actual work is still waiting to be processed. For queues, workers, and data pipelines, choose signals tied to the deadline that users or downstream systems expect.

Useful signals:

- **Completion ratio:** ratio of successfully completed tasks out of total valid tasks.
- **Queue age:** age of the oldest unprocessed task.
- **End-to-end completion time:** time from accepting the job until the result is ready.
- **Freshness:** how up-to-date the data shown to users or provided to downstream systems is.
- **Backlog growth:** rate of incoming new work compared to processing rate.

For example: a data sync pipeline may process thousands of records per minute and still fall behind if the input rate exceeds the processing rate. Queue depth only shows how many items are waiting; queue age shows how long users have to wait. If the contract requires data to be updated within 10 minutes, the age of the latest processed record is a signal closer to the commitment.

For tasks with deadlines, an SLI can be defined as the ratio of tasks completed before the deadline. Clearly specify how retries, canceled tasks, duplicate tasks, and permanent failures are handled so the measurement is not artificially inflated by dropping failed jobs.

## 6. Choose sufficiently useful breakdown dimensions

A single service-wide aggregate signal can hide localized problems. For example, 99% system-wide request success can still coexist with a specific geographic region or critical endpoint failing almost completely.

Dimensions that can be useful for breakdown:

- Service, endpoint, or route template.
- Environment, cluster, region, or availability zone.
- Client platform, app version, or device group.
- Business operation type or dependency group.

Choose dimensions based on how the operations team can act. If the team can shift traffic between two regions, breaking down by region is helpful. If there is no way to differentiate or act on a label, adding that label can clutter dashboards without improving response.

Avoid putting user IDs, session IDs, emails, arbitrary URLs, or unbounded values into metric labels. High-cardinality labels increase storage and query costs and can introduce personal data into telemetry systems. If you need to investigate a specific request, use a trace ID or correlation ID in access-controlled logs/traces; do not turn them into metric labels.

## 7. From signals to meaningful alerts

Not every SLI needs an independent alert. Choose to alert when a signal indicates an impact or risk that requires action within a defined timeframe.

A practical process:

1. Choose a critical behavior and define its success condition.
2. Select an SLI that directly reflects that behavior, along with a reliable data source.
3. Define the SLO, measurement window, and level of degradation requiring response.
4. Inspect normal distribution, minimum traffic, seasonality, and no-data cases.
5. Choose supporting signals that help isolate causes, such as saturation or dependency latency.
6. Define the owning team, severity, initial action, and runbook.
7. Test against normal data, abnormal data, low traffic, and telemetry loss scenarios.

For example, with checkout, a design might include:

| Purpose | SLI or signal | Role in alerting |
|---|---|---|
| Detect users unable to pay | Checkout transaction success ratio | Primary symptom signal |
| Detect users waiting too long | p95 checkout completion time | Primary symptom signal |
| Detect delayed processing work | Age of oldest payment task | Asynchronous completion signal |
| Isolate the cause | Payment provider latency and errors | Diagnostic signal |
| Forecast overload risk | Queue age, worker utilization | Leading signal |

When the transaction success ratio drops, the on-call engineer needs to know how many transactions are affected, which flow is affected, and where to start checking. Payment provider latency and queue age signals can help narrow down the cause. Alerts should prioritize the symptom users are experiencing; internal signals provide evidence and investigation direction.

### Separate symptom alerts from diagnostic signals

Symptom alerts are based on what users experience, such as a drop in request success ratio or completion time exceeding the SLO. They are appropriate for triggering incident response.

Diagnostic signals help explain why, such as CPU throttling, exhausted connection pools, or a slow dependency. They usually live on dashboards and in runbooks; they can become standalone alerts when they clearly predict an imminent incident and have a specific preventive action.

If you only alert on causes, you may miss incidents whose causes have not been modeled yet. If you only alert on symptoms, on-call engineers may spend a long time isolating the cause. A good design combines both while keeping each signal's role clear.

## 8. Common mistakes when selecting signals

| Mistake | Consequence | How to improve |
|---|---|---|
| Alerting only on CPU or memory | May wake on-call when users are fine; misses business errors | Use user SLIs as primary signals and resources as supporting signals |
| Using only HTTP 5xx | Misses timeouts, business errors, wrong results, or failed background jobs | Define success by the business contract and measure completion |
| Using only average latency | Hides the slow group of requests | Track p95/p99 and appropriate histograms |
| Aggregating all endpoints into one number | A critical endpoint can fail while other endpoints look healthy | Separate critical routes or journeys with controlled cardinality |
| Ignoring low traffic | A few requests cause ratios to swing wildly | Set minimum sample conditions or use synthetic checks |
| Treating no data as normal | Telemetry pipeline breaks and nobody knows | Have dedicated signals for scrape failures, missing heartbeats, or unexecuted probes |
| Measuring only API responses | Misses incomplete asynchronous outcomes | Measure end-to-end completion time and completion ratio |
| Adding too many labels | Cardinality and costs rise, queries become hard to operate | Keep only dimensions with investigative and actionable value |

An alert should not rely on data of unclear quality. When instrumentation changes, metrics reset, labels change, or sampling loses representativeness, re-verify the SLI before using it as the basis for an SLO.

## 9. Signal specification sheet before implementation

Before creating rules, write a short specification for each signal. For example, for the payment success ratio SLI:

| Field | Sample content |
|---|---|
| Behavior to protect | Users complete payment for valid orders |
| SLI | Ratio of transactions with a final successful outcome |
| Good event definition | Transaction confirmed successful according to business state |
| Bad event definition | Transaction failed due to service error, timeout, or did not complete before deadline |
| Denominator | All eligible payment transactions in the window |
| Data source | Normalized business events and aggregated metrics |
| Breakdown | Service, payment method, region if actionable |
| SLO | Target agreed upon by service owner and stakeholders |
| Alert | Burn rate or degradation large enough within an appropriate window |
| Owner | Payment service operations team |
| Runbook | Check failure rate, dependencies, queues, and transaction state |

This specification helps development, operations, and product owners share the same definition. It also helps review whether the metric actually measures the quality users receive or merely measures an internal step that is convenient to collect.

## 10. Verify signals before trusting them

After instrumenting and creating the SLI, verify it using scenarios with predictable outcomes:

- Does one successful request increment the good event count exactly once?
- Is a timed-out or disconnected request counted as a bad event?
- Do retries double-count requests or mask the initial failure?
- Are asynchronous tasks that were accepted but never completed detected?
- When traffic is zero, how do the SLI and alert behave?
- When a region or route fails, does aggregation hide the problem?
- When telemetry stops arriving, does the system distinguish data loss from a healthy service?

Compare metrics against logs, traces, business events, and synthetic checks to confirm the measurement. During testing, generate controlled good and bad cases, then reconcile expected event counts against collected metrics. If you cannot explain how the SLI changes in each scenario, do not use it as an automated basis for paging yet.

A reliable signal needs maintenance as the system evolves. When adding endpoints, changing business flows, switching dependencies, or releasing new clients, review the success definition, measurement boundaries, labels, and baselines. The SLI owner is responsible for measurement accuracy, and the operations team is responsible for verifying that it still produces actionable alerts.

Choosing signals that reflect user experience is the foundational step in building an alerting strategy. When the behavior to protect, SLI, telemetry source, breakdown dimensions, and verification methods are clearly defined, teams can detect incidents by actual impact, use internal signals to isolate causes, and protect SLOs consistently.
