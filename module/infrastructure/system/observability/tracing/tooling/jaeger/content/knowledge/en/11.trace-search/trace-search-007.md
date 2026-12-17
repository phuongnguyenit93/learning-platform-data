# Reading the Result List, Scatter Plot, and Duration Distribution

Jaeger's Search page helps operators move from a set of stored traces to specific requests worth investigating. After selecting a service, operation, time range, and filter criteria, Jaeger Query returns a list of matching traces. The list shows when each trace started, how long it lasted, and how many spans or services participated. The scatter plot gives a quick visual view of traces by start time and duration, making it easier to spot slow request clusters, outliers, and changes over time.

In Jaeger v2, traces are ingested via OTLP, routed through the Collector pipeline, and written to storage. The Query component reads from storage to serve the search interface. Consequently, results in the UI depend on search criteria, sampling, indexing capabilities, and backend query limits. Reading the result table and plot accurately helps avoid false conclusions from looking at a single trace or a sampled subset alone.

## 1. From search criteria to the result set

Before interpreting charts, understand which dataset Jaeger is querying. A query typically specifies:

- **Service:** the service emitting traces or selected in the interface.
- **Operation:** the specific action or endpoint belonging to that service.
- **Time range / Lookback:** the time interval to inspect.
- **Tags or attribute filters:** filtering traces by fields searchable in storage.
- **Duration:** minimum or maximum duration bounds if supported by the UI and backend.
- **Limit:** the maximum number of traces returned in one search.

These filters combine to produce the result set. For instance, searching service `checkout`, operation `POST /orders`, over the last 30 minutes, with duration over 1 second returns requests matching all of those conditions. The plot and list describe only the filtered result set; they do not inherently represent all system traffic.

A query should start broad enough to reveal trends, then narrow gradually. Choosing a very high minimum duration or overly specific tag upfront can filter out important traces. Conversely, an overly broad time range can slow down the query or exceed result limits.

Always keep track of active criteria when comparing two searches. If one query covers 15 minutes while another covers 24 hours, or one filters by operation while the other does not, the shapes of their duration distributions cannot be compared directly.

## 2. Reading the trace result list

The result list is where you pick specific traces to open and inspect. Depending on the Jaeger UI version and backend, column names or available fields may differ, though they typically include:

| Common field | Meaning | How to use |
|---|---|---|
| Trace ID | Unique identifier of the trace | Used to open the trace or correlate logs |
| Start Time | Timestamp when the trace began | Determine which phase of an incident the trace belongs to |
| Duration | Overall time span of the trace | Identify slow requests or outliers |
| Service / Operation | Service and action associated with the result | Identify the searched business flow |
| Spans | Number of spans in the trace | Gauge how many instrumented steps occurred |
| Services | Number of services participating in the trace | Gauge cross-service fan-out of the request |

Not every UI view shows every field in the same table. Some versions place service and operation in the search filters while the result list focuses on trace ID, start time, duration, and span count. Check the actual column labels of your deployed Jaeger version.

### Start Time

Start Time indicates when the trace started. During incident investigations, correlate this timestamp with deployments, alerts, application logs, and infrastructure changes. A cluster of slow traces starting right after a rollout may suggest correlation with the new version; however, temporal correlation alone does not prove causation.

Distinguish the browser's display timezone from the timestamps stored inside the trace. When cross-referencing logs or other systems, align timezones and check clock synchronization across nodes. Clock skew can distort span ordering or make displayed timestamps differ from reality.

### Duration

Trace duration reflects the interval from the start of the earliest activity to the end of the latest activity within the trace. It is not the sum of all span durations. Child spans frequently execute nested or in parallel; summing their durations double-counts overlapping time.

For example, a request lasting 800 ms may contain two downstream calls running in parallel, each taking 500 ms. The sum of child span durations is 1,000 ms, yet the trace finishes in roughly 800 ms because the two calls overlap in time. Therefore, use trace Duration to assess end-to-end latency, then open the trace to see which spans contribute to the delay.

### Span count and service count

A trace with many spans may reflect a request traversing many steps or detailed instrumentation. A trace with few spans may indicate a simple operation, or missing instrumentation/sampling in some components. Service count indicates cross-service participation, but does not tell you which service caused slowness. Open the trace to inspect the span tree and individual step durations.

## 3. Reading the scatter plot

The scatter plot on the results page visualizes traces across two dimensions: start time and duration. In the standard layout, the horizontal axis represents Start Time and the vertical axis represents Duration; each dot represents one trace in the result set. Labels, scales, and interactions vary across UI versions.

```mermaid
flowchart TB
    A["Vertical axis: Duration"] --> B["Higher dots generally represent longer traces"]
    C["Horizontal axis: Start Time"] --> D["Dots further right represent later-starting traces"]
    B --> E["Look for clusters of high dots or outliers"]
    D --> E
    E --> F["Select trace and open details to find slow spans"]
```

Common visual patterns:

- **Low, relatively uniform cluster:** most traces share similar durations over the viewed window.
- **A few dots noticeably higher:** isolated abnormally slow traces compared to the baseline.
- **A band of high dots appearing together:** a period where many requests slowed simultaneously; correlate with deployments, load, or dependencies.
- **Scattered high dots:** may indicate special requests, varying input payloads, or intermittent errors.
- **A cluster drifting gradually over time:** may reflect steadily increasing latency, shifting traffic mix, or a degrading dependency.

Never conclude root cause from dot position alone. High trace duration can result from heavy business logic, database waits, retries, locks, network delays, or message queue wait times. The plot only helps locate traces to open; the span waterfall and attributes inside the trace reveal which step consumed time.

If the chart uses a logarithmic scale or auto-scales its axes, visual distance between two dots does not necessarily represent a linear difference. Read axis labels and units before estimating magnitudes. When comparing time windows, keep identical filters and display settings so you do not mistake axis rescaling for a performance change.

## 4. Understanding the duration distribution of the result set

Duration distribution shows whether traces in the result set cluster in fast or slow bands, how wide the spread is, and whether a long tail exists. You can read distribution from the scatter plot, duration filters, and the list's Duration column; if your UI version or integrated tooling offers a dedicated histogram, use it to inspect trace counts per duration bucket.

Example result set distribution:

| Duration range | Trace count | Interpretation |
|---|---:|---|
| Under 100 ms | 620 | Majority fast request group |
| 100–300 ms | 270 | Moderate duration group |
| 300–1,000 ms | 85 | Slower group requiring monitoring |
| 1–3 seconds | 20 | Clearly slow cases |
| Over 3 seconds | 5 | Outliers needing trace inspection |

This table is illustrative only, not a default Jaeger statistic. When inspecting real results, check total returned trace counts and query limits. If the UI caps display count, the distribution tail may be truncated or underrepresented.

Right-skewed distributions are common in request-serving systems: many short traces, few very long traces. In such cases, the mean can be pulled upward by a handful of outliers. Median (p50), p95, and p99 are usually more informative for describing different bands of the distribution, though the Jaeger UI does not necessarily compute or display every percentile for a result set. Export appropriate data or use a metrics backend to compute percentiles over a representative observation set.

Distinguish trace duration from service latency metrics. Traces are recorded requests that may have undergone sampling; latency metrics are usually aggregated over a broader set of requests. The two sources may differ in scope, sampling, buckets, and aggregation windows. Do not treat a handful of traces in the UI as a substitute for service SLIs or latency histograms.

## 5. Combining the list and plot to find outliers

An effective workflow uses the plot to spot regions of interest, then the list to select specific traces:

1. Run a query with appropriate service, operation, and time range.
2. Scan the scatter plot for high-duration clusters or shifts over time.
3. Narrow the time range around the anomalous region if needed.
4. Use the Duration column to pick the longest traces or compare nearby results.
5. Open a representative slow trace and a normal trace side by side for comparison.
6. Compare server, client, and dependency spans to pinpoint which step increased latency.
7. Check Resource attributes such as `service.version`, `deployment.environment.name`, and Kubernetes metadata if present.
8. Cross-reference logs, metrics, deployments, and infrastructure state at the exact timestamp.

For example, the plot shows a group of `checkout` traces jumping from ~200 ms to over 2 seconds during a period. Opening a slow trace reveals the client span calling `payment` takes most of the duration; inspect downstream child spans or related traces to check databases, retries, and network. If normal traces on the same route have short payment spans, that clue narrows the issue down to the dependency.

Do not pick only the single slowest trace and assume it represents the whole incident. Extreme traces can come from edge-case inputs or cancelled requests. Open multiple traces across different parts of the distribution—for example near the median, near p95, and in the upper tail—to understand the variance.

## 6. Reading distributions over time and comparing phases

The Start Time axis helps identify when slow traces began appearing. Split the search timeframe into phases before, during, and after an incident or rollout. Keep service, operation, tag, and duration filters constant when comparing.

Example:

| Phase | Typical duration | Signals to watch |
|---|---|---|
| Before rollout | 100–250 ms | Baseline for comparison |
| Immediately after rollout | 200–600 ms | Latency climbs across many traces |
| During peak load | 300 ms–2 s | Latency may rise alongside traffic or queuing |
| After rollback | Returns to 100–250 ms | Correlates with version change |

Durations in the table are examples. In real analysis, rely on actual results and metrics from your operating environment. If a band of slow traces coincides with pod restarts or dependency disconnects, examine corresponding logs and metrics.

If returned trace volume rises or drops sharply across phases, verify sampling and traffic volume before concluding latency changed. A new sampling policy can alter how many traces are retained; low-traffic operations may not appear in short windows even while the service remains healthy.

When comparing versions, use the `service.version` Resource attribute if instrumented consistently. If the UI does not filter directly by that field, open traces to inspect attributes or use backend-supported tag filters. Do not assume every Resource attribute shown in trace details is equally searchable.

## 7. Factors that distort result interpretation

### Sampling

If the SDK uses head sampling, only a subset of traces may be sent to Jaeger. If the Collector uses tail sampling, traces are kept or dropped by policy. The resulting set is not a simple random sample if policies prioritize error or slow traces. The duration distribution in Jaeger may have a heavier tail than reality because slow traces are deliberately retained; or it may miss certain groups if head sampling dropped them early.

### Result limits

Query may cap returned trace counts to protect storage and the UI. If matching traces exceed `limit`, the list may not cover the entire time range. Do not infer request volume or error rates from displayed row counts without knowing both limits and sampling.

### Search filters

Duration filters, tags, services, or operations remove traces from the dataset. If you apply `minDuration` to view only slow requests, the chart no longer contains fast traces as a baseline. Record active search criteria whenever saving screenshots or sharing results.

### Storage indexability

Some attributes appear in trace details yet are unsupported as search filters or unindexed in the backend. If a tag filter returns no results, verify field names, data types, and storage search support before concluding traces do not exist.

### Clocks and time ranges

Clock skew between hosts can shift Start Time and span ordering. Choosing an overly narrow time range can also miss traces that started before the window and ended inside it, depending on how the backend defines search timestamps. When investigating long requests, widen lookback and cross-check timestamps inside traces.

## 8. Opening a trace from results to identify root cause

After clicking a row or plot dot, open trace details to inspect all spans Jaeger stored. Trace view typically displays a waterfall timeline, parent-child tree, services, operations, durations, tags, events, and links.

Practical reading steps:

- Find the root/server span to understand end-to-end request duration.
- Identify which child spans start earliest, finish latest, or occupy large intervals.
- Distinguish overlapping parallel spans from sequential ones; do not sum parallel span durations.
- Check status, exception events, HTTP response codes, and retry attributes.
- Open client spans to identify called dependencies and cross-check downstream server spans if present.
- Verify trace ID and parent span IDs to confirm parent-child links are intact.

If a client span takes a long time yet has no matching server span, the downstream service may lack instrumentation, context propagation may be broken, or the server span may have been dropped by sampling/storage. When both client and server spans exist, compare timestamps and attributes to separate network wait from internal service processing.

Trace details only show data successfully exported and stored. Spans dropped by sampling, removed by filters, or failed during export do not appear. Therefore, a span tree missing a branch does not necessarily prove the request never called that dependency.

## 9. Investigation example from a duration distribution

Suppose operations receives a latency alert for `checkout`. They search service `checkout`, operation `POST /orders`, with a 1-hour lookback and receive 1,000 traces. The scatter plot shows most dots below 300 ms, yet a cluster of roughly 40 dots stretches between 1.5 and 4 seconds in the last 10 minutes.

Investigation workflow:

1. Keep filters constant and narrow the time window to the 10 minutes containing the high cluster.
2. Open one trace near 2 seconds and one trace near 4 seconds.
3. Compare root spans and downstream spans to find the time-consuming dependency.
4. Notice slow traces consistently show a long client span calling `inventory`, while `payment` remains normal.
5. Inspect `inventory`'s server span and find elevated database wait times and retries.
6. Correlate `inventory` database metrics, connection pool metrics, and logs at the exact same timestamp.
7. Check service versions, pod names, and nodes to see whether the issue is isolated to one workload subset or spans the entire service.

The outcome of this example does not rest on the chart alone. The plot uncovered the anomalous cluster; the list selected representative traces; trace details supplied span evidence; metrics and logs confirmed the root cause in the dependency.

## 10. When the plot or list behaves unexpectedly

| Symptom | Possible cause | How to check |
|---|---|---|
| Traces exist in storage but missing in search | Wrong service, operation, lookback, or tag filter | Clear filters progressively and widen time range |
| List has results but scatter plot is blank | Rendering error, insufficient data for plot, or UI version difference | Refresh, check browser console/UI version, and rely on result table |
| Plot shows a few very tall dots | Outlier traces, long requests, or dependency errors | Open several high-region traces and compare spans |
| Slow traces missing despite metrics reporting high latency | Sampling, filters, result limits, or backend not storing enough traces | Check sampling policy, exporter drops, and query limits |
| Span counts differ widely across traces | Different business paths, instrumentation, or sampling | Compare service, operation, version, and span trees |
| Duration looks abnormal | Clock skew, missing spans, or time interval misreading | Check timestamps, host clocks, and trace details |
| Tag search returns no results | Backend does not index the field or type/key mismatch | Verify schema and storage search capabilities |
| Results shift drastically after rollout | Traffic mix, sampling, or service version changed | Compare identical operation, timeframe, and policy |

If Jaeger Query returns errors or timeouts, check Query service logs and metrics, storage latency, indexes, and query limits. The UI cannot display data that Query does not return. If Query returns search results but trace detail fails to load, inspect the trace retrieval path and backend storage.

## 11. Checklist for reading search results

- Confirm service, operation, lookback, duration filters, tags, and limit before analyzing.
- Read Start Time, Duration, Trace ID, and span/service counts in the list.
- Check units and axis scales on the scatter plot.
- Use the plot to locate clusters or outliers, not to conclude root causes.
- Read the duration distribution across fast, median, and slow-tail bands; keep result limits in mind.
- Open multiple representative traces across different duration regions.
- Analyze the waterfall, status, events, links, and span attributes.
- Cross-check `service.version`, environment, pod, and node when metadata is available.
- Account for effects of head/tail sampling and filters.
- Compare time windows under identical search criteria.
- Correlate traces with metrics, logs, deployments, and dependency health.
- Record query filters and time ranges when sharing investigation findings.

The result list shows which traces to inspect, the scatter plot reveals when and how long traces in the search set ran, and the duration distribution distinguishes fast, slow, and outlier groups. Combining these three views with trace details and metrics lets operators move from anomalous symptoms straight to the responsible span or dependency. Always account for sampling, query limits, and storage behavior to accurately understand the data Jaeger v2 displays.
