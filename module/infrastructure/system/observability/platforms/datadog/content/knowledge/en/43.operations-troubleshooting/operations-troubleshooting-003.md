# Investigating missing metrics, wrong units, wrong tags, or duplicate writes

A chart with no data is not enough to conclude the application failed to emit the metric. A line doubling is also not enough to conclude the system is processing twice the work. Results in Datadog depend on the measurement source, delivery path, metric type, series-identifying dimensions, and query definition.

When operating infrastructure and applications, you must be able to explain both the path and the meaning of the numbers. Without clarity on both, decisions about alerts, capacity scaling, or collection cost reduction may rest on faulty data.

This lesson builds an investigation workflow for four symptom groups: missing metrics, wrong units or values, wrong tags, and duplicate writes. Commands are examples for appropriate environments, not a checklist to run on every system.

## 1. Define expectations before hunting for root causes

Replace "the metric is wrong" with a testable description:

- Exact metric name and expected delivery path.
- Organization and Datadog site under inspection.
- Host, container, service, or environment scope.
- Time range, timezone, and last known accurate timestamp.
- Expected values or submission cadence, along with a reference source.
- Active query: filter, grouping, function, and rollup.
- Changes near the onset of the issue.

Example:

```text
Metric: shop.queue.depth
Source: queue reader process, sent via DogStatsD
Meaning: pending items, not total jobs processed
Expectation: roughly 5–20 items during the test phase
Scope: env:lab, service:queue-worker
Symptom: unfiltered query has data, dashboard shows none
Start time: after deploying new tag configuration
Reference: queue counter at source in the same window
```

This description prioritizes checking the query and tags before re-inspecting the entire network path.

For duplicate writes, specify what is duplicated: the same event counted twice, an endpoint scraped along two paths, or a single resource appearing under two identities. Those cases require different evidence.

## 2. Map the actual path of the metric

Common paths include:

```text
Application → DogStatsD → Agent or Agent Data Plane → intake → query
Metrics endpoint → Agent check → forwarder → intake → query
Application → OpenTelemetry SDK → Collector/exporter → intake → query
Custom system → Metrics HTTP API → intake → query
```

Not every metric passes through a local Agent. A healthy Agent does not prove an HTTP request sent directly by the application succeeded. Metrics generated from logs or spans inside Datadog also require starting the investigation at the generating source and its configuration.

Mark three points requiring evidence:

1. What value did the source produce?
2. What did the collector or exporter receive and process?
3. What dataset is the query reading?

The gap between two proven points is where you inspect next. Hold other layers steady while testing one hypothesis so results remain explainable.

## 3. Quick symptom triage

| Symptom | First check | Priority hypothesis |
| --- | --- | --- |
| Metric invisible in every query | Name, site/org, time range, and source | Not emitted, wrong destination, or delivery failure |
| Removing filters reveals data | Actual received tags vs. filter | Tags changed, missing tags, or wrong scope |
| One host/container missing | Compare with a healthy source | Local config, permissions, or connectivity |
| Value smaller than expected | Type, interval, and timestamp | Count/rate semantics, series collision, or partial loss |
| Off by 100x or 1,000x | Raw value and unit | Fraction/percent or second/millisecond mismatch |
| Sum jumped after adding collector | Enumerate paths and identities | Double collection |
| Zooming chart changes numbers | Rollup and function | Comparing different time buckets |
| Only dashboard or monitor wrong | Independent reference query | Template variable, formula, or window mismatch |

This is an investigation order, not a conclusion. One metric can simultaneously lack a tag and be collected twice.

## 4. Check the query before editing collection

In Metrics Explorer, select the exact name and a time range covering when the source emitted. Start with a minimal query:

```text
avg:shop.queue.depth{*}
```

Then add one condition at a time:

```text
avg:shop.queue.depth{env:lab}
avg:shop.queue.depth{env:lab,service:queue-worker}
avg:shop.queue.depth{env:lab,service:queue-worker} by {host}
```

Metric and tags here are hypothetical examples already verified at the source. Choose the aggregator according to semantic meaning when analyzing values. Using `avg` to check presence does not determine the system's total queue depth.

Datadog's query engine tracks type, unit, interval, and tags. Filtering, time aggregation, space aggregation, and functions are distinct query stages. [Querying](https://docs.datadoghq.com/dashboards/querying/)

If a minimal query has data while the dashboard does not, check:

- Which value the template variable is currently selecting.
- Whether an exclusion filter accidentally filters out the source.
- Whether `by` grouping references a dimension that actually exists.
- Whether a formula has a missing sub-query or zero denominator.
- Whether the window is too short relative to submission cadence.
- Which time span the widget actually displays.
- Whether interpolation or fill hides gaps.

Keep the failing query and reference query on the exact same window. Do not tweak multiple conditions at once just to force data to appear.

## 5. Check timing, submission cadence, and freshness

An hourly job may have no data points inside a five-minute window. A gauge emitted only on state change has a different cadence from a periodic gauge. Before calling data missing, verify the source's emission contract.

Distinguish three timestamps:

| Timestamp | Meaning |
| --- | --- |
| Measurement | When the state or event was observed |
| Submission | When the client/exporter transmitted data |
| Visibility | When a query can read the matching data |

Differences can arise from buffering, scrape schedules, flushes, retries, or upstream delays from external sources. Do not impose one fixed wait time across all integrations.

For payloads carrying timestamps, check the exact endpoint schema. Unix seconds and milliseconds differ; other protocols have their own representations. Never truncate timestamp digits before understanding the schema.

Compare the source clock against UTC. Display timezone does not repair an incorrect payload timestamp. Widen the query around measurement time to distinguish late arrival from non-arrival.

Do not turn gaps into zeros just to keep charts continuous. "No events" and "no report received" are two distinct states. Only treat missing as zero when the source contract and reporting-path health permit it.

## 6. Verify the value at the source

Capture one concrete measurement:

```text
Name: shop.queue.depth
Value: 7
Unit: item
Observation type: current state
Tags: env:lab, service:queue-worker
Timestamp: a recorded UTC time
Delivery path: DogStatsD at configured address
```

If this value was not produced, investigate instrumentation or the integration: unexecuted code branch, disabled feature, missing read permissions, changed endpoint, authentication failure, or invalid input.

A log stating "metrics client initialized" does not prove a metric was emitted. Application request success also does not prove instrumentation ran. Look for evidence near the measurement point: check output, source counters, or exporter telemetry.

If the failure affects only one instance, compare it against a healthy instance with equivalent expected version and config. Differences in identity, environment variables, and endpoints usually narrow the issue faster than restarting everything.

## 7. Inspect Agent status and runtime configuration

On Linux with an Agent installed in a supported manner:

```shell
sudo datadog-agent status
sudo datadog-agent configcheck
sudo datadog-agent hostname
```

`status` reports Agent and integrations; `configcheck` shows resolved configuration; `hostname` reports the identity used by the Agent. Check flags against `--help` on your installed binary. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Extract only necessary output and strip credentials before sharing. Runtime config may be generated by Autodiscovery or deployment tooling; a file on disk is not necessarily the active effective source.

Agent status includes Running Checks, config errors, clocks, hostname, forwarder, and DogStatsD depending on version. Metric Samples gives evidence at the check level; Success, Errors, RetryQueueSize, and Dropped evaluate delivery. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Read by question:

1. Is the required check loaded and running?
2. Does the instance with the right endpoint appear?
3. Did the latest run collect samples?
4. Is the Forwarder succeeding or retrying/dropping?
5. Does the hostname match the source you are searching for?
6. Are clocks, site, and endpoints consistent?

A running Agent does not mean every check works. Successful forwarder transactions also do not prove the failing metric was inside them. Track the same window and exact data path.

## 8. Run a targeted check when needed

Choose the check name from integration documentation. Linux example:

```shell
sudo -u dd-agent datadog-agent check <CHECK_NAME>
```

PowerShell example on Windows with an Agent supporting this path, using appropriate privileges:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" check <CHECK_NAME>
```

Documentation includes `--check-rate` when checking rate metrics is needed. Running `check` performs live collection, so evaluate its impact on rate-limited or sensitive endpoints. [Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/)

Compare the output: metric names, tags, values, instances, and errors. If the endpoint is readable yet the target metric is missing, check mappings, collected metric lists, and emission conditions.

Reading one metric from an endpoint does not prove all metrics were read. If config files differ from `configcheck`, find the true config source before editing. Do not restart the Agent as a substitute for knowing which configuration is effective.

## 9. Investigate DogStatsD hop by hop

DogStatsD supports UDP and Unix domain sockets. The default UDP port for a standard Agent is 8125; clients must match the configured address and port. UDP does not wait for acknowledgment from DogStatsD. [DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/)

| Hop | Evidence | Not yet proven |
| --- | --- | --- |
| Code calls client | Measurement branch ran, value valid | Buffer flushed |
| Client sends packet | Client-side send telemetry | Listener received it |
| Listener receives | Receive counter increments | Packet parsed into metric |
| Metric processed | Sample or name at collector | Backend accepted it |
| Upload pipeline | Relevant send outcome | Query scoped properly |

In containers, loopback usually belongs to the application's network namespace. Do not assume `127.0.0.1` is the node Agent. Verify the real topology: sidecar, host IP, service, socket mount, or designed route.

If packets do not arrive, check address, UDP/TCP mismatch, port mapping, routing, and network policies. For sockets, verify mount path and process permissions. Do not widen listener binding beyond your intended topology just to test.

If the listener receives packets but parsing fails, inspect payload and type. If drops happen only under high load, examine client buffers, queues, and drops at each hop. Raising every buffer at once hides the bottleneck and increases resource consumption.

When Agent Data Plane is enabled, it handles DogStatsD instead of the main Agent while checks stay on the main Agent. ADP has its own status/logs; legacy DogStatsD counters on the main Agent may read zero. Use tools matching the active mode. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/)

Record version and architecture in your notes. A debug command from the wrong architecture returning empty is insufficient proof of metric loss.

## 10. Use a small-scope probe

If a lab environment confirms a UDP listener on loopback, you can send a test gauge. Use a dedicated metric name and bounded tags.

DogStatsD datagrams carry name, value, type, and tags; `g` denotes gauge, and the tag section starts with `|#`. [Datagram Format](https://docs.datadoghq.com/extend/dogstatsd/datagram_shell/)

```powershell
$probeClient = [System.Net.Sockets.UdpClient]::new()
try {
    $probeClient.Connect('127.0.0.1', 8125)
    foreach ($probeValue in @(7, 8, 9)) {
        $probeMessage = "lab.metric_path_probe:$probeValue|g|#env:lab,service:metric-check"
        $probeBytes = [System.Text.Encoding]::UTF8.GetBytes($probeMessage)
        [void]$probeClient.Send($probeBytes, $probeBytes.Length)
        Start-Sleep -Seconds 12
    }
}
finally {
    $probeClient.Dispose()
}
```

This is a learning example, not a request to emit test data into production. Adjust the endpoint to match verified config.

Search for `lab.metric_path_probe` in the right organization, unfiltered at first, then add `env:lab` and `service:metric-check`. Record execution timestamps and allow time for pipeline processing.

Sending three times does not guarantee three distinct raw points on every chart due to aggregation and rollup. The probe identifies which hop works, rather than measuring production-load packet loss.

A working probe only proves the test path within that scope. If application metrics are still missing, compare network namespace, payload, client, and application configuration.

## 11. For HTTP and OTLP, check the right pipeline

Collect response codes, timestamps, endpoints, and relevant errors. Never record API keys in notes. An "export completed" log is insufficient if the library logs retries or drops separately.

Check site/org, protocol-specific endpoint, authentication source, schema, type, interval, timestamp, and dimensions. Check whether processors filter, rename, convert units, or drop data. Enumerate exporters to catch duplicate delivery paths.

Do not apply the HTTP Metrics API schema to OTLP, or assume identical headers and timestamps. Read errors against the exact endpoint.

With OTLP cumulative temporality, state across consecutive points matters. Datadog notes that points of the same series must pass through the same Agent/exporter when handling cumulative metrics; initial points after a restart may be dropped until a baseline start point is established. [OTLP Delta Temporality](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/)

If points drop after every restart or when load-balancing across Collectors, inspect temporality and routing before raising timeouts. Do not switch every instrument to delta as a blanket rule; verify SDK and intake path support.

## 12. Distinguish type, unit, and aggregation

| Concept | Question | Examples |
| --- | --- | --- |
| Type | How are measurements interpreted and aggregated? | Gauge, count, rate, distribution |
| Unit | What physical quantity does the value represent? | Byte, second, item |
| Aggregation | How are sources or time buckets combined? | Sum across sources, average over time |

Datadog distinguishes gauge as state, count as amount over an interval, and rate as per-second normalized. Histograms aggregate on the Agent, while distributions provide global statistical aggregations across distributed hosts. Submission type and in-app type can differ; changing type metadata can affect existing charts and monitors. [Metric Types](https://docs.datadoghq.com/metrics/types/)

Do not alter a shared metric's type just to make one chart look appealing. Determine the source contract first:

- Is this a state or an event count?
- Does the source send increments or a cumulative total since startup?
- Do instances measure independent slices or the same resource?
- Has the source already normalized by time?
- Do you need global percentiles or local statistics?

Having `requests` in the name does not guarantee the unit is request. It might represent requests/second or retry attempts, differing from successful transactions.

## 13. Count and rate: smaller numbers can be right

DogStatsD counts are stored as rates normalized over the flush interval, so decimal values can appear. [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

Hypothetical example of a 10-second window with 60 events:

```text
Interval count = 60 events
Average rate = 60 / 10 = 6 events/second
```

Seeing around 6 on a rate chart does not prove 54 events were lost. Conversely, if a source already computed 6 events/second yet submits it as a 6-event count for the interval, a different error occurs.

Datadog provides `.as_count()` and `.as_rate()` to select the appropriate representation. Counts depend on rollup; modifiers also affect aggregation and interpolation. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

The following example applies only when type and semantics are verified:

```text
sum:shop.orders.accepted{env:lab}.as_count()
```

Read each point according to the active bucket size. Zooming the time window changes bucket widths, changing the events per displayed point.

Compare counts against business counters over the exact same complete window and scope. Processing attempts, HTTP requests, and completed orders are not necessarily equal.

## 14. Investigate wrong units from the raw number

Datadog metric units control scale prefixes and unit labels. When no unit is configured, k, M, and G may simply be magnitude prefixes. Units can be viewed and edited in metric metadata. [Metric Units](https://docs.datadoghq.com/metrics/units/)

Check four layers:

```text
Value at source → instrumentation/exporter conversion
→ unit metadata → widget formulas and formatting
```

A 250-millisecond measurement can be submitted as 250 milliseconds or 0.25 seconds, provided the contract stays consistent. If the source sends 250 while consumers assume seconds, setting a widget title to "ms" will not fix downstream monitors.

| Confusion | Ratio to verify |
| --- | --- |
| Second/millisecond | 1 second = 1,000 milliseconds |
| Byte/bit | 1 byte = 8 bits |
| Fraction/percent | 0.25 corresponds to 25% |
| Per-second/per-minute | Steady 1/second corresponds to 60/minute |
| GB/GiB | Decimal vs. binary conventions differ |

A scaling factor is a clue; a 1,000x discrepancy can also stem from interval or aggregation differences.

Take one reference measurement, inspect the raw submitted number, trace every conversion, and set canonical units. Fix the right layer, then audit linked dashboards, monitors, and reports. Record the change timestamp and how to read historical data.

If an existing metric name implies a unit contradicting the new contract, evaluate introducing a new metric name and migration plan for consumers. Avoid silently giving one metric name two incompatible meanings.

## 15. Investigate actual received tags

Tags must be checked at the receiving end, not only in manifests. Datadog normalizes metric tags to lowercase; the Agent can combine multiple values for the same key across configuration sources rather than letting one value win cleanly. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

| Key | Expected | Illustrative received | Source to check |
| --- | --- | --- | --- |
| env | prod | production | Deploy config |
| service | checkout | checkout and shared-host | Client and host tags |
| region | ap-southeast-1 | Missing | Mapping/enrichment |
| version | Running release | Old release | Runtime and rollout |

Metrics do not automatically share the same tag set simply by coming from the same system. Logs having `service` does not prove metrics carry `service` in the same way.

Workflow:

1. View the unfiltered metric in a window containing points.
2. Inspect tags on the failing source.
3. Re-add filters one by one.
4. Identify the condition that makes data vanish.
5. Trace the config source producing that key/value.
6. Check consumers still querying old values prior to normalization.

`env:prod` and `env:production` may carry the same intent to humans yet remain distinct values in queries. A single tag rename can push a monitor into no-data while metrics keep arriving steadily.

## 16. Check inheritance, origin, and tag indexing

Tags can originate from clients, containers, hosts, or enrichment. If one container lacks tags while another has them, compare the paths: is origin detection working, is metadata available, and does config apply to the workload?

When one key holds multiple values, locate every source setting that key. For example, the host sets `service:shared-host` while the application sets `service:checkout`. Adding a new value does not necessarily overwrite the old one. Align infrastructure keys separately from application keys.

Metrics without Limits can restrict which tags remain queryable. Unindexed tags may still be submitted yet no longer act as queryable dimensions. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/)

Consequently, a payload carrying a tag that cannot be grouped may mean the tag never arrived as expected or was excluded by indexing configuration. Verify which branch applies before changing config.

Do not re-enable every tag just to test. Identify needed dimensions, dependent consumers, and usage impact. Per-request or per-user identifiers are not the default remedy for identity bugs.

## 17. Distinguish duplicate collection from series collisions

Describe the identity under investigation as:

```text
Metric name + relevant source/resource/host identity
+ actual dimensions + telemetry source/intake path if applicable
```

Then trace points across time. Two series sharing a metric name is not sufficient proof of duplication.

Datadog notes that points sharing the same timestamp in the same series can overwrite according to the last-arriving point. OTLP Metrics Intake explicitly documents that identical per-second timestamps and dimensions keep only the last point. [Metrics](https://docs.datadoghq.com/metrics/), [OTLP Metrics Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/)

| Scenario | Possible visible effect | Investigation |
| --- | --- | --- |
| Two paths measure one object under two identities | Sum inflates | Group and enumerate paths |
| Two independent sources forced onto same identity/timestamp | Values lost or overwritten | Check identity and raw payloads |
| Event hits accumulator twice before send | Inflated count/rate | Inspect instrumentation and collector |
| Summing gauges that re-measure the same resource | Total exceeds reality | Check measured object and aggregator |

Do not rely on overwrites to assume retries or dual collectors are harmless; overwrites are not a guaranteed deduplication contract across all delivery paths.

Do not attach random tags per point to dodge collisions. Differentiate sources with meaningful identities or aggregate observations properly before submission. Keep dimensions bounded according to the measurement model.

## 18. Map suspected duplicate paths

Pairs to examine:

- An integration and OpenMetrics scraping the same endpoint.
- Static config and Autodiscovery targeting the same source.
- Host Agent and workload collector both measuring a shared resource.
- Two Collectors receiving the same data and exporting to the same destination.
- SDK auto-instrumentation and manual code counting the same event.
- Log/span-generated metrics overlapping semantically with application metrics.
- Cluster-wide scrapes running from multiple unintended locations.

These are hypotheses. Some mechanisms avoid duplication within certain scopes; verify actual runtime config and versions.

For each path, document observation source, measured target, collector, config discovery mechanism, check/receiver, exporter, destination, metric name, identity/tags, cadence, and owner.

Do not just count config files: one file can spawn multiple instances, and multiple files may not all load. Compare `configcheck`, `status`, and the actual series received.

If testing removal of one path, pick a narrow scope with an owner, keep the remaining path, and define rollback. Do not stop the entire Agent over one suspected duplicate metric. A valid fix must prove reduced redundant measurement while preserving required coverage.

## 19. Incorrect summation is not always duplicate submission

Two workers reading a shared queue each report a depth of 20. Summing them to 40 does not create 40 items. If the two workers own two independent queues, a sum of 40 could be accurate.

The deciding question is: "Does each series measure an independent partition or re-measure the same resource?"

For counts, if a reference shows 100 job pickups yet two instrumentation branches both increment for those same 100 pickups, 200 is double-counting prior to aggregation. Dividing the query by 2 hides the symptom and breaks whenever one branch changes.

For distributions, repeating a subset of observations weights that subset more heavily. An average line coincidentally looking unchanged does not prove absence of duplication; inspect observation counts and source sets.

For locally computed summaries, never treat the average of instance percentiles as a system-wide percentile. Without full observation-set and weighting context, a simple sum or average may fail to answer the intended question.

## 20. Use logs and traces as conditional cross-checks

Signals can differ in sampling, retention, and filters. Cross-checks require matching time windows, environments, event definitions, and coverage awareness.

A "job started" log differs from completed jobs. A trace containing retries differs from successful transactions. Logs remaining in an index after exclusions do not represent every event emitted at the source.

Use deploy markers and config logs to pinpoint change timestamps. Compare identities across metrics, logs, and traces to catch divergent enrichment paths. For units, an operation with a known duration provides a clue, though raw metric values must still be verified.

Never inject sensitive data or unbounded identifiers into metric tags just to join a single log. Cross-checking by matching scope, time, and source is usually sufficient to test a hypothesis.

## 21. Three investigation scenarios

### A. Dashboard empty after deploy

Unfiltered query for `shop.queue.depth` still shows fresh points; adding `env:prod` drops data. Actual received tag is `env:production`, matching the newly deployed configuration.

The root cause lies in tag convention drift. Standardize the value, migrate config and affected consumers, and verify fresh data. You do not need to restart every Agent or strip all production filters.

Done when tags match, properly scoped dashboards and monitors work, and unrelated sources are not pulled in accidentally.

### B. Latency off by 1,000x

An operation taking ~200 ms previously submitted 0.2 seconds. The new release submits 200 while keeping the old name, metadata, and thresholds. The exporter applies no compensating conversion.

The root cause is a changed source contract. Fix instrumentation or migrate to a new metric name per compatibility plan; do not just divide one widget by 1,000.

Done when source, query, and consumers share a consistent interpretation, historical transition timestamps are documented, and alert thresholds match the unit.

### C. Sum doubled after adding a collector

The shared queue did not grow, yet the dashboard sums two identity groups moving in lockstep. Runtime configuration shows two paths scraping the same endpoint. Scoped removal of one path restores the accurate total while maintaining coverage.

The root cause is the collection model plus summing observations of the same resource. Keep the clearly owned path, remove redundant config, and document measurement ownership.

Done when series match expectations, values match the reference source, consumers lose no data, and usage is observed over an adequate window.

## 22. Investigation and change record template

```text
Metric / site / organization:
Scope and time range:
Intended meaning, type, unit, interval:
Failing query:
Reference query:
Source and delivery path:
Agent/SDK/exporter versions:

Source evidence:
Collector/check evidence:
Delivery/intake evidence:
Actual received tags and identity:
Changes near start time:

Hypothesis:
Scoped test:
Result:
Confirmed root cause:
Change:
Owner:
Rollback procedure and stop conditions:
Verification across source/query/monitor/usage:
Remaining limitations:
```

Separate observations from inferences. "Total jumped after deploy" is an observation; "the new collector caused duplication" still requires verification.

If escalation is needed, prepare redacted queries, timestamps, versions, relevant errors, and tests already performed. Do not automatically ship flares or full configs externally. Diagnostic bundles may include broader data; use them only within agreed support scope.

## 23. Post-fix verification

| Verification axis | Passing evidence |
| --- | --- |
| Presence | Fresh points arrive on expected cadence |
| Value | Matches reference source in same scope/window |
| Type and unit | Known measurement reads consistently |
| Tags | Required filters/groupings return expected sources |
| Identity | Independent sources stay properly distinguished |
| Duplicate collection | Each measured slice has one clearly owned path |
| Consumers | Linked dashboards, monitors, and SLOs remain accurate |
| Cost | No unexpected rise in dimensions or volume |

Wait through full emission, submission, and aggregation cycles of the source. One accurate point does not prove stability across restarts, rollouts, or load shifts.

If changing tags, type, or unit of a shared metric, audit consumers and document the transition timestamp. Where historical data cannot be interpreted uniformly, document the limitation and follow an appropriate metric migration plan.

A green monitor alone does not prove the source is healthy: it may be green due to missing data or wrong scope. Completion criteria must rest on the metric contract and agreed evidence.

## 24. Lab exercise

In a lab environment or on paper, pick one hypothetical gauge and one count. For each metric, write its meaning, type, unit, tags, identity, submission cadence, and reference query.

Explain step by step how to investigate:

1. Unfiltered query has data; filtering by `env` returns nothing.
2. Source submits duration 500, while consumers expect seconds.
3. Count in a window looks smaller than event count because you are viewing a rate.
4. Two collectors measure the same queue under two identities.
5. Two independent sources submit under the same identity/timestamp.
6. Metric drops several points right after Collector restart.

For each case, record one piece of source evidence, one scoped test, and completion criteria. Do not fix by filling zeros, halving every query, or adding random tags.

The deliverable is an argument linking symptom to failure point, change, and verification. This workflow protects dashboard and alert reliability while avoiding extra data or cost just to mask a measurement flaw.