# Evaluating the Cost of Assembling Large Traces on the Query Service and Browser

A large trace can slow down both the Jaeger Query service and the investigator's browser. The Query service has to locate and read spans from storage, decode them, assemble them into a trace, and build the response. The browser then downloads the payload, parses JSON, reconstructs parent-child relationships, calculates layout positions, and renders the timeline or graph. Thus, a query can respond slowly even when storage is healthy—or the backend responds quickly while the browser tab spikes in memory and freezes.

With Jaeger v2, evaluate the full cost from query execution through UI rendering. Never rely on span count alone as a metric: two traces with identical span counts can differ hugely in cost if they differ in attribute size, events, links, tree depth, or fan-out. This article builds a measurement model, shows how to construct representative workloads, covers backend and browser profiling, and details limits and optimizations that preserve trace semantics.

## 1. Where Do Large Traces Incur Cost?

A trace typically consists of many spans linked by trace ID, span ID, and parent span ID. Each span can carry resource attributes, span attributes, events, links, status, and timestamps. As span counts or payloads grow, costs accumulate across multiple layers:

~~~text
Browser / Jaeger UI
  | 1. Send query by trace ID
  v
Ingress / Query service
  | 2. Authenticate, validate request, and route
  v
Storage backend
  | 3. Lookup indices and read spans/documents
  v
Query service
  | 4. Decode, group spans, assemble trace response
  v
Network
  | 5. Transfer payload to browser
  v
Browser
  | 6. Parse, build model, construct relationships and layout
  v
UI
     7. Render timeline, graph, attributes, and events
~~~

Each step can become a bottleneck. The Query service can be constrained by storage I/O, decoding CPU, memory to buffer results, or bandwidth. The browser can be constrained by JSON parsing, object allocation, layout calculation, DOM node count, event handling, and tab memory.

Evaluations should measure separately:

- Query service request processing time.
- Storage read duration.
- Response size after serialization and compression.
- Response network transfer duration.
- Browser parse and model-building duration.
- Graph/timeline construction and initial render duration.
- Peak memory in both Query service and browser.
- Responsiveness/interactivity once the trace is displayed.

## 2. Factors That Make a Trace Expensive

Span count is the most visible factor, yet insufficient on its own to predict cost.

| Trace characteristic | Backend impact | Browser impact |
|---|---|---|
| High span count | Many records to read, decode, and serialize | Many rows, nodes, and relationships to construct |
| Many attributes or long values | More bytes read, allocations, and larger response size | Longer parse time, higher memory, heavier detail views |
| Many events | Larger payloads and more nested objects | Long event lists, heavy detail panels |
| Many links | More data and relationships to hold | Higher display/navigation cost if UI renders links |
| High fan-out trace | May read spans across many services | Multi-branch graph, harder layout |
| Deep span tree | Must maintain parent-child relationships and ordering | Multi-level timeline and deep scrolling |
| Many services | May query multiple partitions/indices depending on backend | Complex legends, service grouping, and coloring |
| Large string payloads | Increases I/O, decoding, and serialization | Strings consume heap, attributes panel renders sluggishly |

A 5,000-span trace with a few short attributes per span can be lighter than a 1,000-span trace packed with large event payloads and long stack traces. Therefore, measure span count, byte count, and structural topology together.

## 3. End-to-End Cost Model

User wait time can be decomposed into:

\[
T_{total} =
T_{queue} + T_{storage} + T_{decode} + T_{assemble}
+ T_{serialize} + T_{network} + T_{browser}
\]

Where:

- `T_queue`: wait time at ingress, worker pools, or Query service.
- `T_storage`: index lookup and span read time.
- `T_decode`: decoding data read from storage.
- `T_assemble`: grouping spans, sorting, and linking parent/child relationships.
- `T_serialize`: building JSON response or wire payload.
- `T_network`: transferring response to the browser.
- `T_browser`: parsing, building models, layout, and rendering.

This is an analytical model, not an exact latency equation for every backend. Steps can overlap or hit caches. Use traces, profiles, and metrics to determine actual timings.

Memory costs also appear in multiple places:

- Storage backend holds page caches, indices, and buffers.
- Query service holds read records, span objects, and response buffers.
- Proxies may buffer requests/responses.
- The browser holds raw responses, object graphs, UI state, and DOM/layout structures.

When parsing a 20 MB response, browser memory can grow far beyond 20 MB due to object overhead, string representations, arrays, and derived UI data. Do not assume a fixed multiplier; measure actual heap on your target browser and workload.

## 4. Measuring Trace Size Instead of Only Counting Spans

For each sample trace, collect:

- Total span count.
- Total service and operation counts.
- Total attributes, events, and links.
- Average and maximum attribute value size.
- Total uncompressed response size.
- Network transfer size after compression if enabled.
- Maximum tree depth and maximum child spans under a single parent.
- Number of spans lacking a parent in the payload or having incomplete relationships.

Traces can be grouped by size percentiles:

| Group | Suggested criteria |
|---|---|
| Small | Near low percentiles of real workloads |
| Typical | Around p50 |
| Large | p90 or p95 by span count / response bytes |
| Very large | p99 or traces exceeding operational limits |

Do not set a universal span-count threshold across all systems. A backend can process many tiny spans faster than a few spans with massive payloads. Track span count and response bytes side by side.

## 5. Cost at the Query Service

Upon receiving a trace lookup request, the Query service locates data in storage. Backends may store spans as documents, rows, partitions, or other structures. The Query service performs index lookups, reads relevant records, decodes them, and maps them into the trace model served to the UI.

Common slowdowns:

- Unselective index lookups or missing indices.
- Traces scattered across many shards/partitions or segments.
- High storage disk latency or cache misses.
- Query service reading massive numbers of documents/spans.
- CPU-heavy decoding/transformation.
- Rising memory pressure or garbage collection.
- Serializing huge responses.
- Concurrent large-trace queries exhausting workers/connections.

Separate storage duration from Query service processing duration if the backend exposes those metrics. If storage latency is low yet Query requests stay slow, profile CPU, allocations, decoding, and serialization. If storage latency is high, examine backend indices, shards/partitions, disks, caches, and concurrency.

## 6. Trace Assembly Cost in the Query Service

After reading data, the Query service returns spans with sufficient identifiers and relationships for the UI to display. Tasks may include:

- Converting types from the storage model to the trace model.
- Grouping spans by trace ID.
- Preserving resource/service metadata.
- Preserving parent span IDs, events, links, and status.
- Sorting or normalizing data chronologically.
- Serializing responses and handling partial errors.

With `N` spans, linear passes scale roughly with `N`, while some steps depend on relationship topology, sorting, and implementation. For instance, sorting spans by timestamp generally scales around `N log N`; building a span ID map can be nearly linear with good hash lookups. Do not infer Jaeger v2's internal algorithms from this model alone; profile your actual running version.

Traces with inconsistent timestamps, missing parent spans, or malformed data can complicate processing logic. The Query service should not have to repair trace semantics just to make the UI look clean; check instrumentation and collectors before adding transforms.

## 7. Response and Network Cost

Large responses drive up:

- Serialization time in the Query service.
- Compression CPU if compression is enabled.
- Bandwidth between Query service and ingress.
- Buffer memory at proxies.
- Download time over the user's network.
- Browser parse duration.

Measure both raw response bytes and transfer size. Compression saves bandwidth at the expense of CPU on both compression and decompression sides. For JSON responses full of repeated keys, compression usually helps; however, benchmark with real payloads and realistic concurrency.

Inspect reverse proxies/gateways:

- Is response buffering capped?
- Is any timeout shorter than the time Query service needs to assemble large traces?
- Are there response size or upstream buffer caps?
- Is compression enabled properly without double-compressing?
- Are connection and idle timeouts suitable?
- Are responses aborted when clients download slowly?

An HTTP 502 or 504 when opening a huge trace can come from a gateway timeout even while the Query service continues working. Cross-reference proxy access logs with Query logs and storage metrics to isolate which layer failed.

## 8. Cost Inside the Browser

After downloading the response, the browser must turn the payload into an interactive structure. Typical steps include:

1. Receiving bytes and decompressing if compressed.
2. Parsing JSON into objects.
3. Building a span ID map and resolving parent-child links.
4. Grouping spans by service, operation, or process.
5. Computing timeline coordinates.
6. Building graph or relationship visualization structures.
7. Rendering rows, nodes, labels, tooltips, and detail panels.
8. Maintaining state for filtering, collapsing, sorting, and selection.

Browser memory is not just the raw response. Object graphs, secondary maps/indices, component state, DOM nodes, and layout caches can bloat the heap significantly. Overly large traces can lag tabs, spike GC, freeze interactivity, or trigger browser tab discards.

Symptoms:

- The network request finishes fast yet the UI spinner stays visible long after.
- Tab CPU spikes after the response finishes downloading.
- Heap climbs sharply upon opening a trace.
- Scrolling or expanding/collapsing spans stutters.
- The tab prompts "Page Unresponsive" or crashes.
- The trace renders, yet attributes/events panels respond sluggishly.

## 9. Timeline vs. Graph Costs Differ

The timeline visualizes start/end times and nested relationships. The graph visualizes relationships between spans, services, or dependencies depending on the view mode. Deep trees strain timeline readability; wide fan-outs produce dense nodes and edges in graphs.

Graph layout cost depends on node count, edge count, and layout algorithms. Some layout algorithms scale super-linearly on dense graphs or graphs with many edge crossings. This is a general visualization property; do not assume Jaeger UI uses a specific layout algorithm without profiling the corresponding source/build.

Timelines can also become costly when the UI creates a DOM element per span or recalculates many rows. If the UI supports virtualization or collapsed groups, those can reduce simultaneously rendered elements. Check your exact Jaeger UI version's behavior; do not assume every version enables virtualization.

## 10. Evaluating with Controlled Workloads

Create a synthetic trace suite covering varied topologies:

| Workload | Characteristics | Objective |
|---|---|---|
| A | Many small spans, shallow tree | Measure cost by span count |
| B | Fewer spans, rich attributes/events | Measure payload cost |
| C | Deep tree, many parent-child levels | Measure timeline and relationship assembly |
| D | Wide fan-out, many services | Measure graph/layout cost |
| E | Some spans with long attribute values | Measure serialization, network, and browser memory |
| F | Large trace queried concurrently | Measure contention and throughput |

Hold other variables steady:

- Same Jaeger v2 and storage backend versions.
- Same Query service, proxy, and browser configurations.
- Same background load and dataset.
- Same network path.
- Same browser version, reference hardware, and resource caps.

Run multiple iterations, discard the initial cold-cache run if applicable, and record cold vs. warm results separately. Never compare a single run on a developer laptop against a run on a differently spec'd production node.

## 11. Metrics to Record During Benchmarks

### Backend

- Query request count and error rate.
- Query latency p50/p95/p99.
- Storage read latency and documents/rows read if exposed by the backend.
- CPU time, heap/RSS, and allocation rate.
- Garbage collection pauses/duration.
- Active requests and concurrency.
- Response bytes, compression ratio, and serialization duration if available.
- Timeouts, cancellations, and upstream proxy errors.

### Browser

- Navigation/request start and response end.
- Response transfer size and decoded size.
- Parse/long-task duration.
- Main-thread blocking time.
- Heap size before and after opening the trace.
- DOM node count where relevant.
- Time to first useful render.
- Interaction latency during scroll, filter, collapse, or span selection.

### User Experience

- Time from click until a readable trace appears.
- Time until a span can be selected and its detail panel opened.
- Rate of large queries timing out or tabs becoming unresponsive.
- Number of page reloads required.

Do not measure HTTP request time alone. For users, a trace is only ready once the UI renders and responds to interaction.

## 12. Profiling the Query Service

Profile in staging or a controlled environment:

1. Pick representative Trace IDs for small, typical, and very large workloads.
2. Record baseline query latency, CPU, and memory.
3. Send a single isolated query to measure uncontended cost.
4. Profile CPU to spot hotspots in decoding, transformation, sorting, or serialization.
5. Profile heap/allocations to catch repeatedly allocated or long-retained objects.
6. Ramp concurrency gradually while watching queues, storage connections, and memory.
7. Compare response sizes against storage read metrics.
8. Repeat after every configuration or version change.

If your Jaeger v2 build exposes `pprof` or other profiling endpoints, enable them only in controlled environments, restrict network access, and disable them after collection. Never expose profiling endpoints to the internet or general user networks. Endpoint names and availability depend on distribution.

Distinguish memory leaks from legitimate memory peaks. A large trace query can temporarily spike heap and drop back after GC; a leak shows retained heap climbing across repeated identical cycles. Use heap profiles and multiple iterations to confirm.

## 13. Profiling the Browser

Use Browser Developer Tools on a sample trace:

- **Network:** inspect request duration, response size, compression, and waterfall.
- **Performance:** record a profile covering trace open, parsing, layout, and interaction.
- **Memory:** take before/after heap snapshots and inspect retained objects.
- **Rendering:** watch long tasks, layout, and paint if supported by the tool.
- **Console:** inspect parse errors, render errors, or aborted requests.

Test the same trace on a reference machine with known specifications. Close other heavy tabs and repeat several times. If network transfer is fast yet the main thread stalls, optimize payloads or rendering; if network transfer is slow, inspect Query service, compression, and links.

Never share heap snapshots containing production traces or sensitive data outside authorized environments. Snapshots can retain URLs, user IDs, exceptions, SQL queries, and span attributes.

## 14. Example Measuring Response with curl

You can measure HTTP response duration and size from an authorized environment:

~~~bash
curl -sS -o /tmp/trace-response.json \
  -w 'status=%{http_code} total=%{time_total}s size=%{size_download}B starttransfer=%{time_starttransfer}s\n' \
  'https://jaeger.example.internal/trace/TRACE_ID'

wc -c /tmp/trace-response.json
~~~

This URL only illustrates measuring an HTTP request. Actual Query/API routes must come from your exact Jaeger UI/API version; some UI routes return HTML rather than trace JSON. To measure Query responses, call the deployed query endpoint using a sample Trace ID. If the endpoint requires authentication, use secure credentials in a test environment without leaving tokens in command history.

`curl` measures command-line HTTP timing, not browser parsing and rendering. To separate server processing from network transit, cross-check Query service metrics/logs, proxy timings, and browser performance profiles.

## 15. Controlling Queries and Bounding Size

Large traces can consume extreme resources or overload the Query service. Enforce limits across multiple layers:

- Cap concurrency of heavy queries.
- Enforce request timeouts and cancellations.
- Cap response bytes or result sizes if supported by the API/backend.
- Rate-limit per user/tenant.
- Bound query time ranges and search filters.
- Cap traces returned in search results.
- Protect Query service against clients repeatedly reloading huge traces.

Do not assume Jaeger v2 has one universal flag limiting spans per trace response. Capabilities and parameter names depend on the Query service, storage plugin, and version. Without native limits, enforce quotas or admission controls at the gateway/application layer; avoid silently truncating a trace mid-flight as that breaks span relationships.

## 16. Optimizing Data at the Source

The most effective way to lower trace assembly cost is avoiding unnecessary payloads:

- Keep large request/response bodies out of span attributes.
- Avoid storing full SQL statements or sensitive data.
- Normalize routes and operation names.
- Bound events inside loops or large batches.
- Use span links when modeling decoupled work instead of creating artificial deep parent-child trees.
- Create spans for meaningful units of work rather than instrumenting trivial micro-operations unnecessarily.
- Choose sampling policies matched to investigative needs and budget.

Do not delete spans just to shrink traces if they are needed to isolate latency or errors. Retain vital spans at service boundaries, dependencies, and meaningful operations while trimming bloat inside attributes and events.

## 17. Sampling and the Limits of Large Traces

Sampling reduces total stored traces, reshaping the queryable dataset. Head sampling decides early at the SDK; tail sampling can retain traces conditionally after the Collector receives needed spans. When choosing sampling, consider:

- Are error and high-latency traces sufficiently retained?
- Are rare yet critical requests captured?
- Are oversized traces capped or rejected at any stage?
- Does the tail sampler have enough memory and decision wait time for high-span-count traces?
- Are spans of the same trace routed to the same sampler instance?

Sampling does not replace response limits or Query service protection. It governs what gets kept at ingest; a retained trace can still be massive. Exceptionally large traces require dedicated instrumentation rules, quotas, and query safeguards.

## 18. Caching and Repeated Queries

Caching in storage, Query service, proxies, or browsers can accelerate repeated queries, though cache behavior depends on implementation and configuration. Do not assume Jaeger UI or Query service caches full traces by default.

When benchmarking, distinguish:

- Cold query: caches contain no data yet.
- Warm query: storage/page caches or higher-tier caches are warmed.
- Concurrent query: multiple users opening the same or distinct large traces simultaneously.

If adding proxy caching, account for authorization and multi-tenancy. Never cache sensitive trace responses in a shared cache without proper cache keys and authorization semantics. Trace data expires under retention; caches must never expose expired or unauthorized data.

## 19. Browser and UX Optimizations

If the browser is the bottleneck:

- Trim payload size by removing redundant attributes/events at the source.
- Use grouping/collapsing if supported by your UI version.
- Render detail panels only for the selected span instead of rendering every attribute simultaneously.
- Prefer virtualization for long lists if the UI supports it.
- Avoid opening dense graphs when users only need the timeline.
- Display warnings for very large traces with expected load time based on measurements.
- Provide direct links to specific spans or time ranges when supported rather than forcing users to expand everything at once.

Suggestions around virtualization, lazy rendering, and collapsing depend on specific UI capabilities. If your current Jaeger UI lacks them, do not assume a config flag turns them on. Upgrading versions or custom contributions may be required; measure the bottleneck first to avoid optimizing the wrong layer.

## 20. Load Testing and Setting Operational Thresholds

Structure benchmarks incrementally:

1. Increase span count while holding payload per span constant.
2. Increase attributes/events while holding span count constant.
3. Increase fan-out and depth.
4. Increase concurrent querying users.
5. Test cold and warm storage.
6. Test varying network latency and bandwidth.
7. Test browsers on both low-spec and high-spec reference hardware.
8. Record p50/p95/p99, peak memory, timeouts, and errors.

Set thresholds based on query SLOs and resource budgets:

- Query service p95 under target.
- Browser first-useful-render under target.
- Peak memory causes neither OOM nor unresponsive tabs.
- Storage read latency does not degrade ingest.
- Query concurrency does not cause abnormal ingest queue growth.
- Timeout/error rates stay within acceptable limits.

Never set a trace size limit solely from runs on a developer laptop. Use a production-like environment, representative workloads, and realistic capacity.

## 21. Symptom-Based Diagnosis

| Symptom | Likely bottleneck | How to verify |
|---|---|---|
| Query service responds slowly, high CPU | Decoding, assembly, or serialization | CPU profile and Query latency |
| High storage read latency | Indices, shards, disk, or backend saturation | Storage metrics and query profiles |
| Query service memory climbs steeply | Large trace objects/response buffers or high concurrency | Heap profile, RSS, and active requests |
| HTTP 504 when opening large traces | Query exceeds gateway timeout | Compare upstream timings and Query logs |
| Network download fast yet UI freezes | Browser parsing/layout/rendering | Performance profile and long tasks |
| Tab crashes or high memory | Object graph/DOM too large | Heap snapshot and browser task manager |
| Graph slow while timeline is fine | Expensive fan-out/edge layout | Compare trace topology and view mode |
| Trace has few spans yet huge response | Attributes/events hold long payloads | Measure response bytes and inspect span fields |
| Slow only under multiple users | Query concurrency or storage contention | Load tests and connection/queue metrics |
| Trace incomplete after limits applied | Payload truncation or wrong filter | Compare span count/parent IDs before and after |

During investigations, record test Trace IDs, timestamps, Jaeger version, backend, response bytes, browser version, and profiles. Never upload raw production traces or heap snapshots containing sensitive data to unauthorized shared spaces.

## 22. Workflow for Evaluating a Large Trace

1. Pick a representative trace and confirm it contains no out-of-scope sensitive data.
2. Record span count, service count, events, links, attributes, and response bytes.
3. Measure query latency and storage read latency.
4. Measure Query service CPU, heap/RSS, and allocations.
5. Measure response transfer size and proxy transit time.
6. Open the trace in a reference browser and record parse/render duration.
7. Record peak heap and time to first useful interaction.
8. Repeat for small, typical, and very large traces.
9. Test concurrency to find the degradation point.
10. Set thresholds and actions: source optimization, capacity scaling, concurrency caps, or UX improvements.

Archive results by Jaeger, Collector, storage, and browser versions. After upgrades, rerun the same workload to separate release-driven performance shifts from data changes.

## 23. Production Checklist

Before permitting large-trace queries in production:

- Span count and response byte measurements exist, not just trace counts.
- Query service has dashboards for latency, CPU, memory, and concurrency.
- Storage read latency and backend saturation are monitored.
- Proxy timeouts and response size limits match SLOs.
- Browser profiling has been tested on representative large traces.
- Concurrency caps, timeouts, and rate limits are in place.
- Spans are not arbitrarily truncated in ways that break trace relationships.
- Oversized attributes/events and sensitive data are controlled at the source.
- Sampling policies retain data necessary for investigations.
- Alerts fire when Query service or browser-facing request timeouts rise.
- A benchmark regression procedure runs after Jaeger or storage upgrades.
- Runbooks distinguish backend, network, and browser bottlenecks.

## 24. Conclusion

The cost of assembling large traces spans far beyond storage or raw span count. The Query service must read, decode, assemble, and serialize data; the network must transmit responses; the browser must parse, build relationships, calculate layouts, and render the UI. Rich attributes/events, deep trees, wide fan-out, and concurrent queries can all drive up latency or memory.

With Jaeger v2, measure each tier separately using representative sample traces. Use metrics and profiling to separate storage, Query service, network, and browser bottlenecks; control bloat at the source, tune sampling and concurrency, and apply UI limits or optimizations only after confirming the true bottleneck. The objective is keeping traces informative enough for investigations while keeping query latency and user experience within operational budgets.
