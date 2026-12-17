# Connecting Pyroscope and Reading Flame Graphs by Measured Resource

## 1. From an Anomalous Metric to the Function Consuming Resources

A Grafana dashboard may show checkout service CPU rising, memory working set growing steadily, or latency increasing after a deployment. Metrics show **what is happening and how much it changed**, logs provide events and error messages, and traces show which services/spans a request passed through. To determine **which code or call path is consuming CPU, creating heavy allocations, or waiting on locks**, profiling data is required.

**Grafana Pyroscope** collects and stores profiles over time. Grafana can query this data and display timelines and **Flame graphs** to inspect stack frames contributing to the measured resource. When the profile type is CPU, a branch's width represents its share of CPU time; when the profile type is memory allocation, width represents allocation volume in that profile's unit. Thus, **reading the profile type accurately is the first prerequisite for interpreting a Flame graph**.

This lesson belongs to the **Signal Correlation** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal correlation, access control, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Explain continuous profiling and Pyroscope's role alongside metrics, logs, and traces.
2. Choose the right profile type for the resource under analysis: CPU, wall time, memory allocation, in-use memory, goroutines, mutex, block, or lock.
3. Distinguish **allocations** from **retained memory**, **CPU time** from **wall time**, and **count** from **duration**.
4. Read Flame graphs by stack hierarchy, width, **self**, and **total**.
5. Use the Pyroscope data source in Grafana Explore to select service, profile type, labels, time range, and query type.
6. Choose views among Flame graph, Top Table, timeline, Sandwich/Call tree, and Diff flame graph when supported by the version.
7. Design dashboards with appropriate variables, metric/profile queries, and links.
8. Connect trace spans with profiles using **Trace to profiles** when the app has compatible SDK, tracing, and span-profiling bridge.
9. Cross-check profiles with Prometheus, Loki, and Tempo to locate bottlenecks without over-extrapolating from a single sample.
10. Diagnose No data, wrong profile type, label mismatch, missing symbols, overly wide time ranges, and permission errors.

> **Principle:** Before reading a Flame graph, verify **service, profile type, units, labels, and time range**. A Flame graph does not inherently say “CPU,” “memory,” or “latency”; its meaning comes from the selected profile type.

## 2. Continuous Profiling and Pyroscope's Place in Observability

### 2.1. Profiling Measures How a Program Uses Resources

Profiling captures stack trace samples or resource events while a program runs. Each sample describes the call stack at sampling time or according to the profiler's mechanism. Aggregating many samples reveals:

- Which functions consume the most **CPU time**;
- Which functions create heavy **bytes/objects allocations**;
- Which areas retain significant **heap memory**;
- Which goroutines/threads exist or are waiting;
- Which code paths experience **mutex contention** or long blocking;
- How a deployment change alters resource consumption breakdown.

**Continuous profiling** collects profiles periodically in live environments and stores them over time so you can inspect spikes retrospectively or compare two periods. This complements manual profiling run only after bugs appear.

### 2.2. Pyroscope Does Not Replace Other Signals

| Signal | Answers the Question | Example |
|---|---|---|
| **Metrics** | Magnitude, trend, and scope of impact? | CPU utilization, memory, p95, requests/s |
| **Logs** | Which specific events or messages occurred? | Out of memory, timeout, exception |
| **Traces** | Which steps did a request take and where was time spent? | Checkout called payment then database |
| **Profiles** | Which code path uses the measured resource? | Serialize function consumes heavy CPU; parser allocates many objects |

A high CPU metric does not immediately point to the CPU-heavy function. A trace with a long span does not identify the exact line of code consuming time. Profiles drill down to **call stacks/functions**, without replacing latency/error metrics or trace request context.

### 2.3. General Data Flow

```mermaid
flowchart LR
    A[Application runtime]
    B[Pyroscope SDK / Grafana Alloy]
    C[Pyroscope backend]
    D[Grafana Pyroscope data source]
    E[Explore / Profiles Drilldown]
    F[Flame graph / Top Table / Timeline]
    A -->|sampled stacks| B
    B -->|profiles + labels| C
    C --> D --> E --> F
```

Applications must be instrumented or profiled by a profiler/collector. Simply adding a Pyroscope data source to Grafana **does not automatically generate profiles** if no data is being sent to the backend.

## 3. Select the Measured Resource Before Reading a Flame Graph

Pyroscope supports multiple profile types. Available profile types depend on **language, runtime, SDK/agent, profiler, and ingestion setup**. Not every app has CPU, memory, goroutine, mutex, block, and exception profiles.

### 3.1. Profile Type Selection Table

| Profile Type | Measured Quantity | Used to Find | Should Not Be Interpreted As |
|---|---|---|---|
| **CPU time** | CPU time/samples across call stacks | Compute-heavy functions, serialization, compression, GC work | Request wall-clock latency |
| **Wall time** | Stacks sampled by real elapsed time, depending on profiler/runtime | I/O waits, sleep, blocking, or call path lifetime | Pure CPU time |
| **Alloc objects** | Number of allocated objects | Object creation frequency, allocation churn | Live objects retained in heap |
| **Alloc space** | Bytes allocated | Functions producing heavy temporary data, allocation pressure | Heap currently retained right now |
| **In-use objects** | Number of retained objects | Where persistent heap objects originate | Total objects ever allocated |
| **In-use space** | Bytes retained in heap | Areas holding memory long-term, suspected retention/leaks | Total bytes allocated across the whole interval |
| **Goroutines** | Goroutine count/distribution per profile | Goroutine growth, call paths spawning goroutines | CPU utilization |
| **Mutex count** | Mutex-related samples/events per profiler | Lock/contention frequency | Lock duration |
| **Mutex duration** | Time affected by mutexes | Lock contention causing long waits | Lock count |
| **Block count** | Blocking events count | Frequent blocking locations | Total blocked time |
| **Block duration** | Blocked duration | Wait points for I/O/channels/synchronization | CPU time |
| **Lock count/duration** | Lock events and durations per runtime | Lock contention in JVM/.NET or supported profilers | Mutex profiles of every language |
| **Exceptions** | Exception profile where runtime supports | Where exceptions originate | Direct HTTP 5xx count |

### 3.2. CPU Time and Wall Time Differ

**CPU profiles** answer “where is CPU being used?” If a data-processing function accounts for many CPU samples, optimizing algorithms, loops, serialization, or related allocations can reduce CPU.

**Wall-time profiles** observe stacks against elapsed wall time and can reveal call paths spending time waiting. A function with high wall time yet low CPU time may be waiting on database, network, locks, or scheduler. Collection method and availability depend on runtime/profiler.

Do not conclude a long span is a CPU bottleneck if CPU profiles do not show the same call path consuming CPU. The request may be **waiting on I/O**, in which case check wall profiles, trace spans, and logs.

### 3.3. Allocation Differs from Memory Retention

Two most commonly asked memory profiles:

- **Alloc space / alloc objects:** where the program allocates during the collection window. A function creating many temporary objects can show large alloc space even if GC reclaims them rapidly.
- **In-use space / in-use objects:** where objects remain retained in the heap as measured by the profiler. This fits better when memory grows and fails to drop after GC.

Example:

| Function | Alloc Space | In-Use Space | Interpretation |
|---|---:|---:|---|
| `decodeRequest` | 800 MiB | 40 MiB | Creates lots of temporary data, mostly not retained |
| `cacheStore` | 150 MiB | 620 MiB | Fewer allocations in window, yet retains many objects |
| `formatResponse` | 300 MiB | 25 MiB | Likely allocates temporary strings/buffers frequently |

These numbers are hypothetical. If memory dashboards climb continuously, inspect **in-use** to locate retention; if GC/CPU rises due to allocation churn, inspect **alloc**. A large alloc Flame graph does not by itself prove a memory leak.

### 3.4. Count Differs from Duration

High mutex count can indicate a frequently contended lock; high mutex duration indicates large total wait impact. A lock acquired infrequently yet held very long each time can still cause latency. Similarly, block count and block duration answer two distinct questions.

### 3.5. Verify Available Profile Types

Do not guess that every app uses identical profile names. In the Grafana query editor or Profiles Drilldown, pick from available **Profile types**. Some common full IDs:

```text
process_cpu:cpu:nanoseconds:cpu:nanoseconds
memory:alloc_space:bytes:space:bytes
goroutine:goroutine:count:goroutine:count
```

These IDs are common examples in Pyroscope docs. Other profile types may have different names/units depending on ingestion. Pick from the datasource list rather than typing an unverified ID.

## 4. Instrumentation and Sending Profiles to Pyroscope

### 4.1. Three Common Collection Approaches

| Collection Method | Suitable When | Advantages | Limitations to Check |
|---|---|---|---|
| **Grafana Alloy / eBPF profiling** | Want CPU profiles from supported workloads with minimal app changes | Can profile at supported OS/runtime level | Language/profile type support varies; no span-level profile by default |
| **Pyroscope language SDK** | Need deep runtime integration and SDK-provided profile types | Fine control over profiles, labels, and language metrics | Requires installation/config and overhead testing |
| **SDK via Alloy** | Want SDK collection while collector handles routing/auth/metadata | Separates app and infrastructure responsibilities | Must configure both SDK and Alloy |

Grafana Alloy is Grafana's currently recommended collector for new deployments; Grafana Agent is legacy technology deprecated and reaching end-of-life per published schedules. When inheriting older systems, check versions and migration plans before swapping collectors.

### 4.2. Conditions for Useful Profiles

Applications need:

1. A profiler/SDK/collector compatible with the runtime and OS;
2. Collection of the right profile type for analysis;
3. Delivery of profiles to the Pyroscope endpoint;
4. Stable labels distinguishing service, environment, namespace, pod, version;
5. Time synchronization across profiles, metrics, logs, and traces;
6. Sufficient symbols/stack info to resolve functions, modules, or files;
7. Appropriate sampling/retention and access controls.

### 4.3. Labels Should Describe Service and Environment

Example profile labels:

```text
service_name="checkout"
namespace="production"
cluster="cluster-a"
region="ap-southeast-1"
version="2026.12.08-1"
```

These labels filter profiles by service, environment, and version. Label names must align with how Grafana dashboards and other signals map data.

Pyroscope enforces label naming rules; generally use ASCII letters, digits, and underscores, starting with a letter or underscore. If an OpenTelemetry resource attribute is `service.name`, the pipeline may map it to `service_name` because dots are not valid Pyroscope label names.

### 4.4. Avoid High Cardinality

Do not attach per-request/user IDs as service-level profile labels:

- `request_id`;
- `trace_id`;
- `user_id`;
- URLs containing dynamic IDs;
- Session IDs or tokens.

These values create huge cardinality and drive storage/query costs. **Span profiling** is a dedicated integration with a mechanism associating profile samples with traces/spans; do not manually stuff trace IDs into general label sets just to filter dashboards.

### 4.5. Sampling and Overhead

Profiling typically uses sampling to lower overhead compared to recording every event. Sampling rate, interval, profile types, and runtime affect:

- Stack detail granularity;
- Visibility of rare functions;
- Estimation variance;
- CPU/memory overhead;
- Profile size and transmitted data volume.

No single overhead figure fits every workload. Measure in staging and monitor app/collector/backend resources when enabling profilers. Decreasing sample intervals or enabling allocation/lock profiling can increase detail alongside cost.

## 5. Connecting the Pyroscope Data Source in Grafana

### 5.1. Versions and Integration Capabilities

According to current Grafana documentation, the **Pyroscope data source is built in starting from Grafana v12.3+**, requiring no separate datasource plugin installation. On older versions, UI and integration may differ; Pyroscope UI or a compatible app/plugin may be needed. Always verify your Grafana version before following UI steps.

The Pyroscope data source returns profiling data for Flame graphs and time-series metrics derived from profiles. It is not a logs/traces datasource; Tempo correlation is configured via the separate Trace to profiles feature.

### 5.2. Adding the Datasource

1. Log into Grafana with datasource administration permissions.
2. Open **Connections → Data sources** (menu labels may vary).
3. Click **Add data source** and search for **Pyroscope**.
4. Enter the Pyroscope backend URL or organization-provided endpoint.
5. Configure authentication, TLS, tenant, and proxy for the environment.
6. Click **Save & test**.
7. Verify the datasource reaches the backend receiving profiles.

Do not place tokens/credentials in dashboard variables or query URLs. Use secret management and Grafana datasource permissions.

### 5.3. Provisioning the Datasource

Datasources can be provisioned via Grafana-as-code configurations. Structure and fields depend on version; do not copy a YAML from another Grafana release without checking its schema. When provisioning:

- Keep datasource UIDs stable across dashboards and environments;
- Supply per-environment endpoints via secret/config management;
- Never commit plaintext tokens/passwords;
- Run an equivalent Save & test and verify backend health;
- Ensure Viewers only have permissions to query authorized profile data.

## 6. Querying Profiles in Explore

### 6.1. Pick Profile Type Before Running Queries

In Grafana Explore:

1. Select the Pyroscope datasource.
2. Select **Profile type** from the dropdown.
3. Choose a time range containing profile data.
4. Add a label selector to filter service/environment/pod/version.
5. Choose the right query type: **Profile**, **Metric**, or **Both** if Explore supports it.
6. Run the query and inspect results.

Without a valid profile type or matching app/service, queries may return no data. An empty label selector might be allowed in some UIs, yet the profile type must still be valid.

### 6.2. Label Selectors Use Prometheus-Like Syntax

Filter by service:

```text
{service_name="checkout"}
```

Filter by service and namespace:

```text
{service_name="checkout", namespace="production"}
```

Filter multiple pods via regex:

```text
{service_name="checkout", pod=~"checkout-.*"}
```

Common label selector operators:

| Operator | Meaning | Example |
|---|---|---|
| `=` | Exact match | `service_name="checkout"` |
| `!=` | Not equal | `namespace!="staging"` |
| `=~` | Regex match | `pod=~"checkout-.*"` |
| `!~` | Regex not match | `cluster!~"test-.*"` |

Label names and values must exist in the chosen profile type. Use autocomplete/label browser to explore; do not guess label names solely from Kubernetes resource names.

### 6.3. Choosing Time Range

Profile queries aggregate data across the selected time range. Start with a narrow window around the spike, e.g., 5–15 minutes, then expand as needed:

- Too short a window may have few samples;
- Too wide a window can produce large profiles that query slowly or are hard to read;
- The timeline helps locate the spike window;
- Zoom into a short interval to sharpen profile detail for that window;
- When comparing two periods, keep the same profile type and matching labels.

### 6.4. Query Type: Profile, Metric, and Both

| Query Type | Output | When to Use |
|---|---|---|
| **Profile** | Profile data rendered as Flame graph | Finding resource-consuming call stacks |
| **Metric** | Time series aggregated from profile type | Viewing trends/spikes over time |
| **Both** | Flame graph and time series together | Finding anomaly timing and inspecting call paths simultaneously |

In the current query editor, **Both works only in Explore**; a dashboard panel holds one visualization per panel, so pick the fitting result type or create two separate panels.

### 6.5. Key Query Options

| Option | Meaning | Notes |
|---|---|---|
| **Group by** | Groups metric time series by labels | Applies only to metric data, does not alter profile results |
| **Limit** | Caps returned time series when using Group by | Does not apply to profile queries |
| **Span ID** | Restricts profile linked to a specific span in Trace to profiles | Used when span profiling is configured |
| **Max Nodes** | Caps displayed nodes in Flame graph | Lowering node count speeds rendering but may merge details |
| **Annotations** | Shows profiling annotations on metric results when supported | Helps identify sampling/throttling events |
| **Exemplars** | Links sample profiles to points on metric graphs | Jump from a spike to a specific profile |
| **Heatmap** | Shows span-profile/resource distribution per version support | Requires span profile data and enabled feature |

Do not type dashboard variables into fields that lack interpolation support. In the Pyroscope query editor, fields like Profile type and Label selector support variables per current docs; Group by, Span ID, Max Nodes, and Limit may not interpolate variables. Check your running version's behavior.

## 7. Reading Flame Graphs by Measured Resource

### 7.1. Flame Graphs Represent Call Stacks

A Flame graph is a hierarchical visualization of stack frames. Each block represents a function/frame in the call stack; its width represents the profile value attributed to that frame for the chosen profile type; layers represent caller/callee relationships.

```mermaid
flowchart TB
    A[main / process root]
    B[HTTP handler]
    C[serialize response]
    D[compress]
    E[database query]
    F[allocate buffer]
    A --> B
    B --> C
    C --> D
    B --> E
    C --> F
```

The diagram above is an illustrative call stack tree, not a screenshot of an actual Flame graph.

### 7.2. The Horizontal Axis Is Not Time

A common misconception is reading Flame graphs as timelines. In reality:

- **Horizontal axis:** share/value of resource in the profile;
- **Vertical axis:** depth and caller/callee relationship of functions in the call stack;
- **Block width:** wider means higher profile value associated with that branch/function;
- **Left/right position:** does not mean a function ran earlier or later.

To see changes over time, use the **timeline/time-series** alongside the Flame graph. To inspect a specific period, zoom into the timeline and read the recalculated Flame graph for that window.

### 7.3. Root and Stack Frames

The root block represents the total data of the profile query. Child blocks represent call paths. Drilling deeper, readers trace:

```text
HTTP server
  -> checkout handler
      -> build response
          -> json encoder
              -> escape string
```

If the `json encoder` branch is wide in a CPU profile, it accounts for a significant share of CPU samples in the query. However, to know how much the **encoder itself consumes** versus child functions, inspect `self` and `total`.

### 7.4. Self and Total

| Metric | Meaning | Used To |
|---|---|---|
| **Self** | Resource attributed directly to the frame, excluding child functions | Find functions doing heavy work themselves |
| **Total** | Combined resource of the frame and descendant functions below it | Find branches/call paths with large overall impact |

Example:

| Frame | Self CPU | Total CPU | Interpretation |
|---|---:|---:|---|
| `checkoutHandler` | 4% | 55% | Parent does little work itself, yet sub-branches are heavy |
| `jsonEncode` | 8% | 31% | Function and children account for 31% |
| `escapeString` | 18% | 18% | Function directly consumes 18% |
| `dbQuery` | 2% | 12% | Overall database branch is smaller than encode branch |

Percentages are illustrative. A frame with high total does not mean code in that frame itself consumed the whole amount; most may sit in child frames.

### 7.5. Flame Graphs by Profile Type

Visual layouts look similar while quantities differ:

- CPU Flame graph: width tracks CPU time/samples;
- Alloc space: width tracks bytes allocated;
- In-use space: width tracks bytes retained;
- Goroutine profile: width tracks profiled count;
- Mutex/block duration: width tracks duration recorded by the profiler.

Do not directly compare widths of a CPU graph and a memory graph to decide which resource is “larger.” Each graph has **different units and populations**.

## 8. Choosing Views in Flame Graphs

### 8.1. Flame Graph and Top Table

Depending on Pyroscope UI/Profiles Drilldown:

- **Flame Graph:** view call stack structure and proportions;
- **Top Table:** sortable table by function and value;
- **Both:** table and Flame graph side by side when panel space permits;
- **Call tree:** expand one branch step by step along call relationships;
- **Sandwich view:** view callers and callees around one function when UI supports it.

Top Table is great for quickly finding functions with large Self/Total. Flame graph shows which branch holds that function. Once a frame is picked, Sandwich view helps understand **who calls it and what it calls**.

### 8.2. Finding Functions

Use the Search box to highlight matching function/package/file names. Once found:

1. Check `self` and `total`;
2. Inspect parent branches for context;
3. Inspect child frames;
4. Cross-reference source/symbols if integration supports it;
5. Verify whether the frame appears across multiple profiles/time windows or only during one spike.

### 8.3. Color Does Not Automatically Indicate Severity

Colors may distinguish packages, frame groups, or values per UI settings. Do not assume warm/red means error or green means healthy. Read the legend/settings, tooltips, self/total, and profile type.

### 8.4. Max Nodes and Detail Granularity

Large profiles can contain vast numbers of stack nodes. The **Max Nodes** limit speeds rendering by merging/trimming detail per system behavior. If a small function disappears from the graph:

- Zoom to a narrower time range;
- Increase Max Nodes if backend/browser resources allow;
- Use Top Table to locate the function;
- Check sampling and symbols;
- Do not conclude a function never ran just because the graph capped nodes.

## 9. Profiles Drilldown and Pyroscope UI

### 9.1. Two Interfaces with Similar Goals Yet Non-Identical Features

**Pyroscope UI** is Pyroscope's interface for picking service, profile type, labels, timeline, and Flame graph.

**Profiles Drilldown** in Grafana provides views to explore profiles by service, type, labels, Flame graph, and comparison. Features/menu paths depend on Grafana version, edition, and app availability.

When following guides:

- Use the UI present on your instance;
- If Drilldown > Profiles is absent, check version/app and permissions;
- You can still use Explore with the Pyroscope datasource when the query editor is supported;
- Do not assume identical menu names mean completely identical features.

### 9.2. Selecting Service, Profile Type, and Time Range

In Profiles Drilldown or Pyroscope UI:

1. Pick the service emitting profiles;
2. Pick the profile type matching your question;
3. Pick the time range;
4. Add label filters to scope namespace, pod, version, or region;
5. Inspect the timeline;
6. Zoom into the spike;
7. Read Flame graph/Top Table;
8. Export the profile or save a link if workflow supports it.

### 9.3. Diff Flame Graph

Diff Flame graph compares two profile sets:

- **Baseline:** reference period or filter;
- **Comparison:** period or filter under evaluation;
- Can align time ranges or pick two distinct intervals;
- Diff view shows changes in **relative share** of functions between two profiles.

Example pre/post-deploy comparison:

| Function | Baseline Share | Comparison Share | Share Change |
|---|---:|---:|---:|
| `jsonEncode` | 18% | 31% | +13 pp |
| `compress` | 25% | 20% | -5 pp |
| `dbQuery` | 12% | 11% | -1 pp |

Numbers are illustrative. Diff is normalized by percentage/share, so **an increased share does not automatically prove absolute CPU time increased**. If total CPU dropped sharply, a function's share can rise even if absolute nanoseconds did not increase. Cross-check CPU metrics/time series and workload/traffic.

For fair comparisons:

1. Choose the same service and profile type;
2. Keep labels/populations comparable;
3. Pick meaningful time windows, noting traffic differences;
4. Inspect diff to locate branches with shifting share;
5. Check absolute CPU/memory metrics to verify real impact;
6. Open individual frames to verify Self/Total and call paths.

## 10. Using the Pyroscope Data Source in Grafana Panels

### 10.1. Profile Panels and Metric Panels Serve Different Goals

A dashboard may need:

- **Profile/Flame graph** panel to inspect call stacks within a time range;
- **Metric/time series** panel to observe profile values over time;
- Prometheus panel for CPU utilization, memory, latency, traffic;
- Loki panel for errors;
- Tempo/trace link panels for request drilldown.

Query types and visualizations must match. A Profile query cannot render properly in Time series if the panel does not accept profile data; a Metric query produces no call stack.

### 10.2. Creating a Profile Panel

1. Open the dashboard and Add visualization/panel.
2. Select the Pyroscope datasource.
3. Choose profile type;
4. Choose label selector;
5. Choose Query Type **Profile**;
6. Choose Flame graph/profile visualization if supported by the version;
7. Set an appropriate time range;
8. Check preview and tooltips;
9. Save the panel with a title stating service, resource, and profile type.

If the panel editor lacks that visualization or query mode, use Explore/Profiles Drilldown and add links from the dashboard. Do not assume all Grafana versions share identical panel capabilities.

### 10.3. Creating a Metric Panel from Profiles

To plot profile values over time:

1. Select profile type;
2. Select Query Type **Metric**;
3. Select Group by labels if splitting by service/pod/namespace;
4. Set a reasonable Limit to prevent excessive series;
5. Select Time series visualization;
6. Label exact units matching the profile type.

Group by applies only to metric data; it does not modify profile Flame graphs. Do not use Group by thinking the profile has been split per function.

### 10.4. Using Both Profile and Metric in Explore

In Explore, query type **Both** displays a Flame graph alongside a time series. This helps when:

- Metrics show a spike in one interval;
- Users zoom into that exact segment;
- The Flame graph recalculates for the new window;
- Users locate top contributing functions.

Dashboard panels do not offer the same Both mode across every version; if needed, split into two panels or pivot to Explore.

## 11. Dashboard Variables for Profiles

The Pyroscope datasource supports query variables to build dynamic dropdowns. Query variables commonly fetch:

| Variable Query Type | Returns | Example |
|---|---|---|
| **Profile type** | Profile types present in datasource | CPU, alloc space, goroutine |
| **Label** | Label names for a profile type | `service_name`, `namespace`, `region` |
| **Label value** | Values of a label for a profile type | checkout, production, ap-southeast-1 |

You can chain them:

1. Variable `profile_type` fetches the list of profile types;
2. Variable `label` fetches label names for `profile_type`;
3. Variable `label_value` fetches values for `profile_type` and `label`;
4. Panel queries use `profile_type` and selectors with appropriate labels/values.

### 11.1. Multi-Value and Include All

When a variable allows multiple values or All, values may interpolate into regex like `checkout|payment`. Use regex matcher `=~` rather than exact match `=`.

Single-service selector example:

```text
{service_name="$service"}
```

Multi-value variable example:

```text
{service_name=~"$service"}
```

Inspect queries after interpolation, especially when values contain regex special characters. Overly broad All selectors can make profile queries heavy.

### 11.2. Fields Without Variable Interpolation Support

Per current datasource documentation, variables are supported in **Profile type** and **Label selector**; fields such as Group by, Span ID, Max Nodes, and Limit may not support interpolation. Typing a variable into an unsupported field causes Grafana to send literal `$variable` to the backend. Verify in your running version's query editor.

### 11.3. Filters Variable

Some Grafana/Pyroscope versions support a **Filters variable** letting viewers add label filters via a filter bar UI. When used, confirm filters apply to the right Pyroscope queries and do not trigger overly broad dashboard queries.

## 12. Connecting Pyroscope with Tempo via Trace to Profiles

### 12.1. Why Is Span Profiling Needed?

Service-level profiles show call paths consuming resources within a service/time range. Traces show which spans a request traversed. **Span profiling** combines both signals to view profiles attached to a specific span, helping answer:

- Inside the payment span, which function consumed CPU?
- What call path differed in a slow request compared to a normal request?
- Which code inside a specific span generated many CPU samples?

This is a dedicated integration; having both Pyroscope and Tempo datasources alone **is not enough** to link individual spans with profiles.

### 12.2. Required Components

Typically all three are required:

1. **Profiling:** Pyroscope SDK or Grafana Alloy sends profiles to Pyroscope;
2. **Tracing:** OpenTelemetry SDK sends traces to Tempo;
3. **Span profiling bridge:** language-specific integration package linking profiling samples with trace spans and attaching required attributes onto spans.

Without the bridge, profiles and traces still exist as two independent signals with no span-level link.

### 12.3. Configuring Trace to Profiles in the Tempo Datasource

In Grafana:

1. Open **Connections → Data sources**;
2. Select the Tempo datasource;
3. Locate **Traces to profiles / Trace to profiles**;
4. Select the Pyroscope datasource;
5. Select tags to use in queries, e.g., service name/namespace if present on span resource/attributes;
6. Select a profile type that has data;
7. Use default config or custom query if needed;
8. Save & Test;
9. Open a trace, select a span with a profile link, and verify **Profiles for this span** or the embedded Flame graph in span details if supported by the UI.

Section names and steps may vary by Grafana version. If the datasource is provisioned and read-only in the UI, edit the provisioning file or an editable datasource copy per governance policy.

### 12.4. The pyroscope.profile.id Attribute

Spans can carry the `pyroscope.profile.id` attribute marking that the span has a linked profile; the value is usually the span ID per the bridge contract, even though the attribute name contains "profile." If this attribute is missing, check:

- Correct language and version of the bridge package;
- Span was instrumented and exported;
- Attribute appears in Tempo span details;
- Profile data has matching labels/time range;
- Pyroscope datasource and profile type are selected;
- Tag mappings match actual attributes/resources.

Do not manually inject a fake attribute onto a span after trace recording to force a profile link; the bridge/instrumentation must create valid correlation at collection time.

### 12.5. Span Profiles Usually Support CPU Only

Per current Pyroscope documentation, span profiles support the **CPU profile type**. Do not assume memory, goroutine, mutex, or block profiles can all be attached directly to individual spans via the same mechanism.

Some integrations default to attaching profiles to the process's local root span; child spans may lack dedicated profiles. Per-span attachment depends on language/bridge and configuration.

### 12.6. eBPF Profiles and Span-Level Correlation

eBPF profiling can collect CPU profiles per service/process without app code changes in supported environments. However, linking profiles to **a specific span** requires context provided by the SDK and span-profiling bridge. eBPF-only collection does not know which span is active and therefore does not produce equivalent span profiles. With eBPF, you can still inspect service/time-range profiles and correlate at the appropriate signal level.

## 13. Reading Profiles by Resource: Real-World Scenarios

### 13.1. High CPU After Deploy

**Symptom:** Prometheus shows checkout CPU usage rose after a new version; p95 latency also rose.

Workflow:

1. Select service `checkout` and profile type CPU;
2. Compare time ranges before/after deploy;
3. Filter by version label if available;
4. Inspect the CPU profile timeline;
5. Zoom into the spike segment;
6. Open Flame graph and Top Table;
7. Locate frames with high Self CPU;
8. Inspect callers/callees to understand the call path;
9. Cross-check logs/trace spans and traffic metrics.

If a function's total is high while self is small, the bottleneck likely sits in child functions. If the function itself has high self, inspect its algorithms/loops/serialization directly.

### 13.2. Memory Growing While CPU Stays Flat

**Symptom:** Memory working set climbs over several hours while CPU stays relatively steady.

Choose **In-use space** or **In-use objects** profile type if provided by the runtime:

1. Inspect memory timeline by service/pod;
2. Compare profiles at low vs. high memory points;
3. Locate branches with high total in-use;
4. Open callers to see where retained objects are created;
5. Check caches, global maps, listeners, sessions, and reference lifecycles;
6. Cross-check heap/GC metrics and restarts/rollouts.

Looking only at Alloc space may highlight functions creating temporary objects without finding what holds heap memory. In-use profiles fit retention questions better.

### 13.3. GC Pressure and Allocation Churn

**Symptom:** CPU rises alongside GC time/count, p95 latency fluctuates, post-GC heap grows little.

Choose **Alloc space** and/or **Alloc objects**:

- High Alloc space: function allocates many bytes;
- High Alloc objects: function allocates many objects;
- In-use much lower than alloc: many objects are likely being reclaimed;
- Compare against traffic to determine allocations per request if metrics exist.

Do not conclude a memory leak simply because alloc space is large. A workload creating heavy temporary objects may need allocation optimization without leaking memory long-term.

### 13.4. Rising Goroutines

**Symptom:** Go service exhibits growing goroutine count over time.

Choose Goroutine profile if collected:

1. Compare goroutine counts over time;
2. Inspect large stack groups;
3. Find where goroutines are spawned and their wait states;
4. Cross-check channel receives, network I/O, worker queues, and context cancellation;
5. Compare against request rate/queue depth.

Goroutine profiles show where goroutines currently live and their stacks, yet runtime profile semantics must be understood. Do not infer deadlocks solely from one large stack group.

### 13.5. Mutex Contention or Blocking

**Symptom:** Throughput drops, p95 rises, CPU is not correspondingly high.

Choose mutex/block duration or count profile types per runtime:

- **Mutex duration** locates locks causing wait time;
- **Mutex count** locates frequently contended locks;
- **Block duration** reveals call paths suffering blocking time;
- **Block count** reveals blocking frequency.

Open call stacks and identify shared locks/resources. Cross-check traces to see which spans prolonged and logs for timeouts/retries. A CPU flame graph may not highlight lock wait time if CPU is idle while waiting.

## 14. Correlating Profiles with Metrics, Logs, and Traces

### 14.1. Metrics → Profiles

From a Prometheus CPU/memory/latency panel:

1. Pick the anomalous service/namespace/pod;
2. Keep the same time range;
3. Open a Pyroscope query with matching labels;
4. Choose the profile type matching the resource;
5. Zoom into the exact spike;
6. Locate contributing functions/call paths.

A profile may aggregate across multiple pods; to inspect a single pod, add a label selector and verify the population.

### 14.2. Profiles → Metrics

Profile metric/time series can show CPU samples/time or allocation values per profile type. Use group by labels to compare service/namespace/pod when Metric query type supports it. Cross-check with Prometheus metrics:

- Profile CPU values do not necessarily share units with node/container CPU utilization;
- Alloc space is bytes allocated, not working set;
- In-use memory profiles can differ from RSS/cgroup working set;
- Differences due to sampling, aggregation, and scrape intervals must be explained.

### 14.3. Profiles → Logs

When a Flame graph points to a parser/serializer function, use Loki logs for the same service/version/time range to inspect input patterns, errors, or payload shapes. Logs do not necessarily contain function-level detail; profiles provide call stacks, while logs provide events and context.

### 14.4. Profiles ↔ Traces

Traces help select requests/spans; profiles reveal CPU-consuming code. With Trace to profiles configured, open span details in Tempo and select the profile link. Without span-level links, filter profiles by service/version/time and cross-check with traces cautiously.

### 14.5. Multi-Signal Workflow

```mermaid
flowchart TD
    A[Prometheus: CPU / memory / latency spike]
    B[Pyroscope: pick profile type]
    C[Timeline: zoom into spike]
    D[Flame graph: self / total / call path]
    E[Loki: logs for same service and time]
    F[Tempo: related request trace/span]
    G[Trace to profiles if bridge supported]
    H[Cross-check evidence and choose optimization step]
    A --> B --> C --> D
    D --> E --> H
    D --> F --> H
    F --> G --> H
```

Correlation is only valid when service, environment, version, time range, and labels align. An hourly aggregated Flame graph cannot be definitively tied to a 200 ms trace without span profiling or a linked profile ID.

## 15. Exemplars and Jumping from Spikes to Specific Profiles

In profiling, exemplars can represent a sample profile at a specific timestamp/value on a time-series graph. When supported and enabled:

1. View the profile metric timeline;
2. Enable Exemplars;
3. Select a marker at the spike;
4. Check profile ID, timestamp, value, and labels;
5. Select View profile;
6. The Flame graph switches to that specific profile rather than the whole-range aggregate profile.

This shifts from **aggregated trends** to **a single sample profile**. Not every point on a time series has an exemplar. Missing markers do not prove profiles are absent; it may stem from ingestion, sampling, or backend behavior.

## 16. Query Performance and Limitations

### 16.1. Overly Wide Time Ranges

Flame graphs over long durations require the backend to merge many profiles, increasing query time, memory, and render cost. Start with a short interval, such as a few minutes around the spike, then expand gradually.

### 16.2. Overly Broad Label Selectors

A service-only selector may include many pods/instances/versions. To investigate a rollout, add version/namespace/cluster. For a service overview, avoid pod selectors that exclude part of the population.

### 16.3. Max Nodes

Max Nodes caps rendered nodes. The default shown in the query editor may be 16384 per current docs, though it varies by version/configuration. Increasing the node limit yields finer detail at higher render cost.

### 16.4. Limit and Group By

When querying Metric and grouping by many labels, time series counts can grow large. Set Limit to cap returned series; do not confuse this option with Flame graph node count. Limit applies to metric series in supported contexts, not profile queries.

### 16.5. Profile Annotations

Some query options display profiling annotations such as sampling/throttling events on metric results. Use them to see when ingestion/collection was constrained; do not treat them as application logs or deployment annotations unless stated by the source.

## 17. Troubleshooting: Missing Profiles or Misleading Flame Graphs

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No data | Time range lacks profiles | Widen time range moderately |
| No data | App not sending profiles | Check SDK/Alloy and ingestion health |
| No data | Wrong profile type selected | Pick an available type for the service |
| No data | Overly restrictive selector | Remove labels, verify `service_name` |
| Empty Flame graph despite running query | Query Type set to Metric only | Choose Profile or Both in Explore |
| Query returns data yet graph fails to render | Invalid profile response or high node count | Query inspector, narrow time range/Max Nodes |
| Graph times out on long range | Backend merging many profiles | Start with a few minutes then expand |
| Functions show unknown/addresses | Missing symbols or stack unwinding issues | Check debug symbols, frame pointers/unwind data, and profiler |
| Flame graph lacks detail | Low sampling rate or low max nodes | Check sampling and zoom time range |
| CPU profile does not explain latency | Request may be waiting on I/O/locks | Check wall profiles, block/mutex, and traces |
| Alloc space high while heap stable | Heavy temporary allocations reclaimed | Compare alloc vs. in-use profiles |
| In-use memory high | Retained objects/references | Inspect in-use profile, heap/GC, and object lifecycle |
| Profile type unavailable | Unsupported by runtime/SDK or disabled | Check supported profile types/instrumentation |
| Trace-to-profiles link missing | Missing bridge or attribute | Check `pyroscope.profile.id` and Tempo config |
| Span profile has no data | No span profiling or wrong profile type | Check bridge; span profiles currently support CPU |
| eBPF profile fails to link to span | eBPF lacks active span context | Use service-level profiles or SDK + bridge |
| Profile mismatches trace | Clock/time range or label skew | Verify timestamps, service tags, trace/span IDs |
| Diff flame graph misleading | Comparing different profile types/populations or share only | Align baseline/comparison, inspect absolute metrics |
| Dashboard variable fails to filter | Wrong label/value or unsupported interpolation | Inspect query post-interpolation |
| Cannot access profiles | Wrong endpoint, auth, tenant, or RBAC | Check datasource, tenant, and permissions |

### 17.1. No Data Workflow

```mermaid
flowchart TD
    A[Pyroscope query No data]
    B{Right datasource and tenant?}
    C[Check URL, auth, tenant, Save & test]
    D{Right service/profile type?}
    E[Select service and profile type with data]
    F{Appropriate time range and labels?}
    G[Widen time range, remove filters step by step]
    H{App sending profiles?}
    I[Check SDK/Alloy, collector, and ingestion]
    J[Query inspector, backend health, and retention]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

Test one layer at a time. Do not change datasource, profile type, time range, and labels simultaneously, as that obscures the root cause.

## 18. Security, Privacy, and Operations

Profile data can reveal function names, packages, code structure, endpoints, database queries, or runtime internals. When designing:

- Never put secrets/tokens/passwords into profile labels;
- Avoid labels containing user IDs, session IDs, raw URLs, or sensitive payloads;
- Enforce RBAC/tenant isolation on Pyroscope datasources and Grafana folders;
- Control who can view source-level symbols and profile exports;
- Manage authentication via secrets, never hard-code in dashboards;
- Verify retention against security and operational requirements;
- Evaluate profiler overhead in representative environments;
- Document enabled profile types and sampling settings.

Hiding functions/labels on a dashboard does not replace backend permissions. Anyone permitted to query the datasource or download profile exports can access deeper data than panels display.

## 19. Provisioning and Maintaining Profiling Dashboards

When managing dashboards via provisioning/version control, verify:

1. Is the Pyroscope datasource UID stable?
2. Are profile types available across all environments?
3. Do label selectors follow each environment's label schema?
4. Is the default time range suitable so profile queries are not overly broad?
5. Does Query Type Profile/Metric match the visualization?
6. Are Group by/Limit/Max Nodes scoped properly?
7. Do variables support interpolation in the fields where used?
8. Does Trace to profiles mapping target the right Pyroscope datasource and profile type?
9. Do Tempo spans carry necessary attribute/bridge data?
10. Can Viewers open the related datasources?
11. Do dashboard clones/imports preserve UIDs, panel links, and datasource mappings?
12. Does the target Grafana version support the corresponding Pyroscope datasource/Profiles Drilldown?

Do not copy a dashboard or datasource configuration from another version without verifying schema. Provision to staging, verify queries, flame graphs, variables, and links before promoting.

## 20. Lab: Locating CPU-Spike Functions and Allocation Pressure

**Hypothetical scenario:** the `checkout` service has Pyroscope profiles, Prometheus metrics, Loki logs, and Tempo traces. After a deployment, CPU increases and p95 latency rises. The goal is to identify CPU-consuming call paths, distinguish allocation churn from memory retention, and correlate profiles with traces if the bridge is supported.

### Part A — Inspect Data and Profile Types

1. Verify the Grafana version and connected Pyroscope datasource.
2. Open Explore and select Pyroscope.
3. Select the CPU profile type from the list; verify profile data exists for checkout.
4. Inspect labels `service_name`, `namespace`, `cluster`, `version`, and `pod`.
5. Pick a short time range around the spike; run a query without overly tight filters.
6. Test Query Type Profile/Metric/Both per Explore capabilities.

### Part B — Read CPU Flame Graph

7. Pick CPU profile type and checkout/production label selector.
8. Open timeline and zoom into the elevated CPU window.
9. Inspect Flame graph and Top Table.
10. Locate frames with high Self CPU; record Total CPU and callers/callees.
11. Open Sandwich/Call tree if supported by the UI.
12. Cross-check the same interval against Prometheus CPU utilization and requests/s.
13. Form a hypothesis on the CPU-heavy code path without concluding from a single frame alone.

### Part C — Distinguish Allocation vs. Memory Retention

14. Select Alloc space; locate functions allocating many bytes.
15. Select Alloc objects if available; locate heavy object creation sites.
16. Select In-use space/objects if provided by runtime; locate heap-retaining areas.
17. Compare allocation against in-use, GC metrics, and working set.
18. Write a conclusion distinguishing allocation churn from memory leaks/retention.

### Part D — Pre/Post-Deploy Comparison

19. Open Diff Flame graph/Comparison view if supported by the version.
20. Select the same service and profile type for baseline and comparison.
21. Pick two corresponding time ranges before/after deploy.
22. Keep labels/populations comparable; compare function shares.
23. Cross-check absolute CPU/memory metrics so share is not mistaken for total resource usage.
24. Document functions/call paths with major changes and supporting evidence.

### Part E — Correlate Trace Spans and Profiles

25. Open Tempo datasource and configure Trace to profiles if the environment has SDK + bridge.
26. Check whether spans carry the `pyroscope.profile.id` attribute.
27. Open a checkout trace and select a span with a profile link.
28. Select Profiles for this span and inspect the embedded/Explore CPU Flame graph.
29. If no link appears, check bridge, tags, profile type, and time range; if eBPF-only collection is used, note that span-level correlation is unavailable.
30. Cross-check Loki logs and Prometheus metrics for the same service/time range.

### Part F — Report

31. Record profile type, unit, labels, time range, and sampling/collection context.
32. Cite functions with large Self/Total and related call branches.
33. Separate profile evidence from causal hypotheses.
34. Propose benchmarks or code changes requiring verification.
35. Document limitations: sampling, symbols, missing profile types, trace completeness, and retention.

### Pass Criteria

| Competency | Evidence |
|---|---|
| Profile type | Selects right CPU/alloc/in-use/lock for the question |
| Labels | Filters accurately by service/environment/version/pod |
| Flame graph | Explains width, stack depth, Self, and Total |
| CPU analysis | Finds CPU-intensive call paths and cross-checks metrics |
| Memory analysis | Distinguishes allocation churn from retained heap |
| Diff | Compares matching profile types/populations, understands normalized shares |
| Explore | Uses appropriate query types and time ranges |
| Variables | Verifies label/profile type interpolation |
| Trace correlation | Verifies span bridge and profile links when supported |
| Multi-signal | Cross-checks Prometheus, Loki, and Tempo |
| Quality | Recognizes sampling, symbols, retention, and overhead |
| Security | No leaked secrets/PII; accurate datasource permissions |

## 21. Self-Check Questions

1. How does continuous profiling differ from a single manual profiler run?
2. Why does a Pyroscope Flame graph require a profile type to define the measured quantity?
3. What investigation question distinguishes CPU time from wall time?
4. How does Alloc space differ from In-use space?
5. How does Alloc objects differ from In-use objects?
6. How does Mutex count differ from mutex duration?
7. Why do not all runtimes expose the same profile types?
8. In a Flame graph, what do the horizontal and vertical axes represent?
9. Why is a Flame graph not a timeline?
10. How do Self and Total differ?
11. What does a frame with high Total and low Self suggest?
12. Why can't you directly compare widths of a CPU graph and a memory graph?
13. How do Query Types Profile, Metric, and Both differ?
14. Why does Both only fit Explore in the current query editor?
15. Which output type do Group by and Limit apply to?
16. What effect can a low Max Nodes setting have?
17. Does an increased share in a Diff Flame graph prove absolute CPU increased?
18. Why must you keep the same profile type and labels when comparing baseline and comparison?
19. What components does Trace to profiles require?
20. What role does the `pyroscope.profile.id` attribute play?
21. Which profile type do span profiles currently support per Pyroscope documentation?
22. Why don't eBPF-only profiles automatically link to individual spans?
23. Does finding no profiles prove the application was not running?
24. Why isn't a long trace automatically a CPU bottleneck?
25. When should you look at Alloc profiles vs. In-use profiles?

**Hints:** (1) continuous over time rather than one-off; (2) CPU/memory/count/duration by type; (3) active CPU execution vs. elapsed/wait time; (4) bytes allocated vs. bytes retained; (5) objects created vs. still alive; (6) occurrence count vs. duration; (7) SDKs/runtimes/profilers differ; (8) value share and call-stack depth; (9) horizontal axis is not time; (10) exclusive vs. inclusive; (11) child functions may be consuming the resource; (12) different units; (13) flame graph, time series, both; (14) dashboard panels have one visualization each; (15) metric series; (16) merges/reduces node detail; (17) no, diff shows normalized share; (18) to compare the same quantity/population; (19) Pyroscope, Tempo, SDK, OTel, and span bridge; (20) marks a span with a linked profile; (21) CPU; (22) no active span context from eBPF-only; (23) no; (24) it may wait on I/O/locks; (25) allocation pressure vs. memory retention.

## 22. Key Takeaways

**Connecting Pyroscope and reading Flame graphs by measured resource** starts with choosing the right profile type. CPU profiles locate CPU-consuming call paths; wall profiles can reveal waiting; alloc profiles show allocation churn; in-use profiles show retained memory; goroutine, mutex, and block profiles answer distinct concurrency questions. In Flame graphs, **horizontal width represents profile value, vertical depth represents call-stack hierarchy**; **Self** is the frame's direct portion, while **Total** includes child functions. Use Explore/Profiles Drilldown to filter service, labels, profile type, and time range; use Diff to compare shares while always cross-checking absolute metrics. Trace to profiles only works when profiling, tracing, and span-profiling bridge are properly instrumented; service-level eBPF profiles do not automatically produce span links. Finally, cross-check profiles against Prometheus, Loki, and Tempo while accounting for sampling, symbols, retention, overhead, and permissions. Flame graphs are valuable when **units are understood, call paths are read accurately, and conclusions are verified against real workloads**.

## 23. Official References

- [Grafana Pyroscope – Continuous profiling](https://grafana.com/docs/pyroscope/latest/introduction/continuous-profiling/)
- [Grafana Pyroscope – Profile types and instrumentation](https://grafana.com/docs/pyroscope/latest/configure-client/profile-types/)
- [Grafana – Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/pyroscope/)
- [Grafana – Query profile data](https://grafana.com/docs/grafana/latest/datasources/pyroscope/query-editor/)
- [Grafana – Pyroscope template variables](https://grafana.com/docs/grafana/latest/datasources/pyroscope/template-variables/)
- [Grafana – Flame graphs](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/concepts/flame-graphs/)
- [Pyroscope – Self vs. Total](https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/self-vs-total/)
- [Grafana – Configure Trace to profiles](https://grafana.com/docs/grafana/latest/datasources/pyroscope/configure-traces-to-profiles/)
- [Pyroscope – Link tracing and profiling with Span Profiles](https://grafana.com/docs/pyroscope/latest/configure-client/trace-span-profiles/)
- [Grafana – Troubleshoot Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/pyroscope/troubleshooting/)
