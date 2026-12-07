# Reading the Service Page and Request, Error, and Duration Metrics

A service can handle fewer requests yet experience a higher error rate. Average latency can remain nearly unchanged while a small group of requests becomes very slow. A drop in an error chart can also be the consequence of users no longer being able to send requests to the service.

The service page in Datadog APM brings together views for reading a service's behavior. Three key metric groups are **request**, **error**, and **duration**: the volume of work, error outcomes as defined by instrumentation, and measured processing time.

This lesson guides you through reading the three groups together, maintaining the right scope, and using traces to verify hypotheses. Layout, action options, and displayed data may differ by product, permissions, runtime, and version; the goal is to understand the meaning rather than memorize a fixed button position.

## 1. Learning objectives

After this lesson, you will be able to:

- Confirm service, env, time range, and operation before reading metrics.
- Distinguish request count from request rate.
- Distinguish error count, error rate, and business failures.
- Read duration, units, averages, and percentiles.
- Identify the impact of rollups, incomplete buckets, and missing data.
- Break down by resource, version, or meaningful source groups.
- Use traces and dependency signals to verify an observation.

You should understand that a tracer generates spans for instrumented operations, while retained data has its own collection policies and retention periods.

## 2. What scope does the service page represent?

A service is the logical identity of a component, such as `checkout-api`. A single service can have multiple instances, versions, and operation types.

Before reading a number, identify:

```text
Organization and site.
Environment.
Service.
Time range and timezone.
Operation or operation type being aggregated.
Other filters or groupings currently applied.
```

Getting just one dimension wrong can make a chart answer a different question.

### Example of a proper scope

```text
Production.
Service checkout-api.
HTTP server operation as instrumented by the application.
09:00–09:15 UTC on the day of investigation.
All instances of the service matching the selected filters.
```

Do not assume a service only contains HTTP requests. It can include background jobs, messaging operations, or multiple operations. The word "request" on a view should be read according to the unit of work of the underlying data.

### Service name may not match Deployment name

Service is determined by instrumentation and configurations such as `env`, `service`, and `version` per supported mechanisms. A repository or pod name does not automatically prove the value used in APM.

If the name changes across a deployment, traffic may shift to the new identity. Check the actual data before claiming the old service has stopped running.

## 3. View the page structure as sequential questions

A useful way to read it:

```mermaid
flowchart TD
    A[Scope: service / env / time / operation] --> B[Request: is incoming work higher or lower?]
    B --> C[Error: how many errors and at what rate?]
    C --> D[Duration: how is processing time changing?]
    D --> E[Which resource / version / source group differs?]
    E --> F[Traces along with logs and dependencies to verify]
```

Additional sections such as infrastructure resources, dependencies, service maps, or deployment markers provide context if integrated and data is available.

An empty section does not automatically indicate a healthy state. It may lack instrumentation, lack permissions, fail to match filters, or belong to a capability that is not enabled.

## 4. Request count: number of operations in the measured set

Request count refers to the number of executions aggregated in the data for a given scope and time range.

You need to know what counts as one execution:

- An incoming server-side HTTP request?
- A client call to a dependency?
- A processed message?
- A span of another operation type?

A single incoming request can generate multiple spans. Do not count every span in a trace and call that the number of HTTP requests that reached the service.

### Boundaries that can cause counts to differ

An API gateway may receive requests that the application never sees. A call with retries creates multiple attempts to a dependency. A batch may contain multiple items yet be instrumented as a single batch operation.

APM request count is not automatically the number of users, orders, or completed transactions. Business quantities require their own appropriate definitions and data.

### Found traces differ from aggregated metrics

The service page may use APM metrics or statistics, whereas the list of found traces is a dataset collected and retained under different mechanisms.

Do not assume the count of displayed traces equals total requests. Sampling, retention, and span selection rules can make the two sets different.

Nor should you claim that all APM data is always independent of every sampling choice. Identify the source and scope of the specific metric in use.

## 5. Request rate: work intensity over time

Rate usually expresses the number of operations per unit of time, such as requests/second.

For example, in a five-minute window with 60,000 requests according to complete problem data:

```text
Five minutes = 300 seconds.
Average rate = 60,000 / 300 = 200 requests/second.
```

60,000 is the count within the window. 200 is the average intensity per second. They cannot be read interchangeably.

### Total count vs. traffic shape

Two windows that both have 60,000 requests can still differ:

- One window steady at around 200 requests/second.
- One window with a high burst followed by low activity.

Peak load and distribution over time can affect queues, pools, and resources. Do not look only at the total count.

### When you see requests drop

Check:

- Are users actually less active?
- Is a gateway, network, or frontend failing before reaching the service?
- Was traffic shifted to another version or service?
- Did part of instrumentation or a source lose data?
- Is the final bucket still open?

A drop in requests is not automatically an improvement. Nor is it automatically an incident if the service has known operating hours or scheduled traffic.

## 6. Error count: errors according to instrumentation semantics

Error count relates to operations recorded with an error in APM data according to the integration and configuration. Determination may be based on exceptions, response status, or information set by instrumentation.

You need to know:

```text
The operation type being measured.
The condition under which instrumentation marks an error.
Errors caught by code or converted into another outcome.
Configurations that alter classification, if any.
```

Do not assume error count equals all HTTP 5xx responses, all in-process exceptions, or all business failures without checking the contract.

### Child span errors differ from parent request outcomes

A dependency call may fail and then succeed on retry. The client span of the failed attempt carries error information, yet the incoming request may ultimately succeed.

If you count both dependency error spans and parent requests and call that the number of failed incoming requests, you are mixing multiple units.

Select the right operation and outcome to track. Traces help read retry chains, fallbacks, and final impact.

### Business errors may not be marked as system errors

"Out of stock" can be an expected outcome returned intentionally. A successful HTTP response can also contain a business result that fails to meet its goal.

Supplement with business outcome data when operational questions require it. Do not use APM status colors to replace every product definition of success.

## 7. Error rate: always read with the denominator

A rate model:

```text
Error rate = number of failed operations / total operations × 100%.
```

Example with the same service, operation, filter, and window:

```text
1,200 failed operations / 60,000 operations = 2%.
```

The numerator and denominator must share the same definition. Do not divide client span error counts by total server requests and treat that as the request error rate.

### Count and rate complement each other

| Illustrative group | Requests | Errors | Error rate |
| --- | --- | --- | --- |
| A | 1 | 1 | 100% |
| B | 10,000 | 20 | 0.2% |

Group A has a high rate but a small sample. Group B has more absolute errors. Prioritization also depends on the impact of the operation, users affected, and service requirements.

### Aggregating properly across multiple groups

Suppose:

```text
Group 1: 10 errors / 1,000 requests = 1%.
Group 2: 5 errors / 10 requests = 50%.
```

Error rate across all requests:

```text
(10 + 5) / (1,000 + 10) ≈ 1.49%.
```

The average of the two rates is 25.5%, which answers a different question. Check how the page or query aggregates, and do not average group rates yourself and call that the service-wide rate.

### Zero and missing need separate handling

Having no errors across 100 covered requests is different from having no requests or no data. Dividing 0/0 does not automatically yield a 0% error rate.

When metrics are empty or zero, check traffic and freshness before concluding the service is healthy.

## 8. Duration: time within the instrumented boundary

A span's duration measures the interval from start to end according to the tracer mechanism. On the service page, you need to know which span type or statistic is being aggregated.

HTTP server duration may cover processing inside the application, but it does not automatically equal all the time a user perceives:

```text
DNS, connection establishment, and data transfer.
Waiting at a gateway or a hop before the application.
Instrumented backend processing.
Sending the response back.
Client-side processing and rendering.
```

Boundaries can vary by stack. Read the metric name, units, and instrumentation contract, not just the word duration.

### Elapsed time differs from CPU time

A long span can result from waiting on the network, a pool, a lock, I/O, or retries. Low CPU does not rule out requests waiting for a long time.

High CPU also does not prove itself as the cause if traffic increased and duration remains appropriate.

### An unfinished request may not yet enter the completed duration set

If data is emitted when an operation finishes, stuck requests may not yet contribute fully to current statistics.

Combine in-flight, queue, timeout, and independent checks when needed. Temporarily good latency metrics do not rule out pending work that has not yet finished.

## 9. Averages and percentiles answer different questions

| Metric | Conceptual reading | Limitation |
| --- | --- | --- |
| Average | Total duration divided by matching observations | Can hide the tail and be skewed by large values |
| P50 | Middle position of the observation set by calculation method | Does not fully describe the slow group |
| P95 | Roughly 95% of values are at or below this mark per set and method | Not all requests have the same duration |
| P99 | Deeper view into the tail | Requires checking sample count and variability |

Available options depend on the data and feature in use. Percentiles may be approximated by system mechanisms; do not treat many displayed digits as a guarantee of exact precision.

### Example of a small group of slow requests

If 95 requests take around 100 ms and 5 requests take around 2,000 ms, the average is:

```text
(95 × 100 + 5 × 2,000) / 100 = 195 ms.
```

Under the nearest-rank convention of this hand-calculated example, P95 is 100 ms, while a higher percentile can fall into the slow group. That shows why you need to read multiple angles together with impact, not just one number.

Percentiles on real datasets also follow the system's conventions and aggregation methods. State the scope clearly when comparing.

### Do not average per-source percentiles

Averaging the P95 values of multiple instances is not automatically the P95 of all requests to the service. A global question requires appropriate distribution data and supported aggregations.

## 10. Units, rollup, and the final bucket

Before comparing two charts, check whether duration uses seconds, ms, or another unit. A value of 0.2 seconds is 200 ms, not 0.2 ms.

Longer viewing windows can change resolution. A short spike may become less prominent when aggregated over larger intervals.

Note:

- Absolute time range and timezone.
- Rate or count within the window.
- Aggregation across sources and over time.
- Whether the latest bucket has completed its full interval.
- Whether there is late-arriving data or absent sources.

Do not compare the total requests of the first 10 seconds of a one-minute bucket against a full minute and conclude traffic dropped sharply.

### Missing data can change the shape

A group of slow instances stopping data emission can cause observed overall duration to drop. A line that carries forward values or interpolates can hide gaps.

Cross-check source counts, collector errors, and the request set. Better-looking observed metrics only matter when coverage remains intact.

## 11. Reading the three metric groups together

| Observed pattern | Hypotheses to verify |
| --- | --- |
| Requests up, duration up, errors up | Capacity or a dependency is under pressure; needs verification |
| Requests nearly steady, duration up, errors not clearly up | Waiting on dependency, pool, lock, or slow operation that still completes |
| Requests drop sharply, error count drops | Could be lower load, failure before the service, or lost telemetry |
| Error rate rises while requests are very low | Small sample, special operation, or real error needing impact assessment |
| Duration drops while errors rise | Requests may be failing fast, timeouts/configs changed, or workload mix changed |
| All metrics disappear together | Sources stopped, routing changed, filter issue, or collection pipeline problem |

This table guides hypothesis generation; it does not deterministically map one shape to a single cause.

For example, fail-fast behavior can lower latency while worsening user experience. Do not judge operational health solely by falling duration.

## 12. From service to resource

A service can have many routes with different costs. After detecting a change, inspect the relevant resources using the provided features.

For example:

```text
GET /products
POST /orders
GET /orders/{order_id}
```

Check:

- Which resources account for the largest traffic?
- Which resources show changed error rate or duration?
- Are low-traffic critical resources hidden by totals?
- Are names normalized, or do they contain dynamic IDs?

A catalog with too many raw URLs fragments the data. A single name for all endpoints can be too coarse. Use resources with meaningful work units.

### Request composition changes alter totals

If today brings more requests to a route that is inherently slower, service-wide duration can rise even if each individual route did not change. This is a traffic mix change that must be distinguished from a regression in a route.

Compare within the same resource or workload when evaluating deployment performance.

## 13. Comparing versions, regions, or instance groups

Dimensions like version, region, and infrastructure metadata can help narrow down issues if properly tagged and supported by the UI.

Keep these conditions steady:

```text
Same service and env.
Same operation type or logical resource.
Comparable time range.
Sample count inspected.
Units and error/duration definitions.
Coverage of the compared groups.
```

A higher P95 on a new version does not automatically prove new code caused a slowdown. A canary may receive a different mix of requests or run on a different resource group.

An instance with few requests yet high duration needs to be evaluated by impact. Do not average non-equivalent group statistics to replace totals.

### Deployment markers are clues

A latency increase after a rollout is a temporal correlation worth checking. Cross-check version, route, dependencies, and concurrent changes before concluding a cause.

If a tracer upgrade changes service or operation names, the data shape can split due to identity changes. Check telemetry contracts alongside application changes.

## 14. Using dependencies and infrastructure as context

Additional signals can help frame questions:

- Time and errors when calling dependencies.
- Connection pools, queues, and wait times per collected data.
- CPU, memory, restarts, or resource limits.
- Deployment and configuration markers.
- Observed service relationships.

A missing dependency edge on a map does not prove no calls occurred. It may be uninstrumented or absent from the window's data.

Normal group-average CPU does not rule out a single overloaded instance. Nor does it rule out a call waiting on I/O or the network.

State which data supports or weakens each hypothesis. Placing two charts side by side does not prove causality.

## 15. Moving from charts to sample traces

When duration rises on `POST /orders`, select traces within the exact time range and scope. Found traces are subject to retention policies, so use them to investigate concrete examples.

Check:

- Does the entry span belong to the right service and env?
- Are the resource, version, and timestamp accurate?
- Which operations consume the observed time?
- Are there retries, exceptions, or uninstrumented gaps?
- Do operations run in parallel or nested?
- Are related logs or metadata available via correlation mechanisms?

Do not sum all span durations and call that the total request time. Do not treat a single slow trace as representative of all requests without cross-checking statistics.

### A slow span points to where to inspect

A long database call span may include waiting for a connection, sending the request, or processing depending on instrumentation boundaries. Know what it measures before claiming the database server is the cause.

Similarly, a long HTTP client span may involve the caller, network, or target. Combine appropriate data from both sides if collected.

## 16. Illustrative scenario: steady requests, slower tail

Suppose the same five-minute window and the same HTTP server operation:

| Metric | Before deploy | After deploy |
| --- | --- | --- |
| Request count | 60,000 | 61,500 |
| Average request rate | 200/second | 205/second |
| Error rate | 0.5% | 2.5% |
| P50 duration | 80 ms | 85 ms |
| P95 duration | 400 ms | 2,200 ms |

These values merely illustrate a reading approach.

### Observations that can be made

Traffic is near the previous level, error rate rose, and tail duration degraded much more sharply than P50. There is an impact worth investigating even though the middle of the request distribution shifted only slightly.

### Next checks to perform

1. Does the new data still have full source coverage and the same semantics?
2. Which routes concentrate the change?
3. Do the new and old version groups have comparable traffic?
4. Which dependencies show increased errors or waiting?
5. Do slow and error traces point to a common mechanism?
6. Which deployments, configuration changes, or load sources coincide in time?

You cannot definitively conclude from the table alone that CPU, the database, or the new version is to blame. The table quantifies the change and prioritizes investigation.

### After action

Re-check requests, errors, duration, and coverage. If errors drop because requests no longer arrive, you cannot call it a recovery.

If latency returns to normal while a large queue backlog remains, assess the ongoing consequences. Recovery must be tied to user impact and active workload.

## 17. Common misinterpretation errors

| Claim | Problem | Grounded reading |
| --- | --- | --- |
| Service has traffic so every route is healthy | Totals can hide a failing operation | Break down critical resources |
| Error count dropped so things improved | Denominator or sources may have dropped | Read count, rate, and requests together |
| P50 is steady so no users are slow | The tail can be degraded | Check distributions, percentiles, and impact |
| Duration dropped so the new version is faster | May be fail-fast or changed traffic mix | Cross-check errors and workload |
| CPU is low so the app is not bottlenecked | May be waiting on resources or dependencies | Inspect traces and wait signals |
| Counting traces in the list equals total requests | Search results are subject to retention policies | Confirm the APM statistics source |
| Averaging error rate/P95 across groups equals service total | Non-equivalent aggregations | Use counts or appropriate distributions |
| No data means zero | Missing differs from a measured value of 0 | Check sources, freshness, and filters |

## 18. Template for recording a service page reading

```text
Question or impact under investigation:
Organization / site:
Service / env / operation:
Time range and timezone:
Other filters and groupings:

Request: count or rate, unit and value:
Error: definition, count, rate, and denominator:
Duration: measurement boundary, unit, avg/percentiles:
Rollup and final bucket:
Coverage, missing, or late data:

Resource / version / source group differences:
Dependency and infrastructure signals:
Authorized sample traces or logs:
Observations made:
Open hypotheses:
Next verification step:
Outcome after action, if any:
```

Do not put API keys, tokens, or sensitive payloads into notes. Use trace reference IDs with appropriate permissions and record enough scope for others to reproduce.

## 19. Thinking exercise

A service had 10,000 requests in the five minutes before a change and 1,000 requests in the five minutes after. Error count dropped from 100 to 50. Average duration also decreased. Some people concluded the new version is healthier.

Answer:

1. What are the error rates before and after, assuming the same definition and coverage?
2. How did the average request rate change?
3. Why are dropping error count and duration insufficient to prove improvement?
4. What upstream failures or fail-fast behaviors might need checking?
5. What conditions must be held steady when inspecting by resource and version?
6. What can sample traces verify, and what can they not represent?
7. What evidence is required to confirm user experience has recovered?

A satisfactory answer examines denominators, workloads, and coverage rather than cherry-picking declining numbers to draw conclusions.

## 20. Self-check

1. Which dimensions must be confirmed before reading the service page?
2. How do a request, a dependency attempt, and a span differ?
3. Which time units should count and rate be read in?
4. Under what conditions do APM errors differ from log severity and business errors?
5. Why does error rate require an equivalent numerator and denominator?
6. How does backend duration fail to automatically cover all user wait time?
7. What are the limitations of avg, P50, P95, and P99 when read in isolation?
8. How can traffic mix, missing data, and incomplete buckets alter metrics?
9. What evidence links overview charts to a testable hypothesis?

Answer using a specific service, operation type, and time range. The service page is valuable when request, error, and duration are read together and then used to select the right data for further investigation.
