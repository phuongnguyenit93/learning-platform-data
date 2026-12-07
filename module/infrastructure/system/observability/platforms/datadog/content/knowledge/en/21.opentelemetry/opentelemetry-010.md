# Generating Trace Metrics Before Sampling and Verifying Data

## 1. Learning objectives

Operations teams want to retain a subset of traces for investigation while still knowing total requests, error rate, and latency distribution. If those metrics are computed after a policy that keeps only errors or slow requests, results can reflect the selected subset rather than total traffic.

The architectural solution is explicitly separating the metric-generation point from the trace-reduction point. In the Collector, the metric-generation branch must see the intended span set before the sampling step whose bias you want excluded from metrics. Afterward, traces kept for investigation can be selected under their own policy.

After this lesson, you will be able to:

- Distinguish APM trace metrics, custom span-derived metrics, and queryable trace counts.
- Explain why placing metric generation relative to sampling determines the representative dataset.
- Design a stats/metrics branch ahead of the sampling branch in a Collector.
- Recognize limits when the SDK already sampled or data was lost before the calculation point.
- Select metric generation sources to avoid double counting.
- Verify request count, errors, and latency using a workload with known figures.

Component capabilities and mapping depend on the SDK, Collector distribution, connector, exporter, or Agent in use. Record versions and use compatible configurations; a pipeline receiving traces does not prove APM trace metrics are accurate.

## 2. Quantities with the word "trace" that mean different things

| Quantity | Unit or dataset | Question answered |
|---|---|---|
| APM trace metrics | Statistics of operations defined per APM mechanism | What are the service/resource request rate, errors, and duration? |
| Custom metrics from spans | Aggregations using chosen filters and dimensions | What are count/duration for a specific subset of operations? |
| Span count | Operations created, received, or stored in a scope | How many spans did the pipeline observe? |
| Traces found | Traces still accessible per query and retention policy | What execution evidence exists for investigation? |
| Business metrics | Orders, payments, or jobs as defined by the application | What are the actual business outcomes? |

One request can produce multiple spans. One trace can cross multiple services. Retained trace counts can also be lower than request counts due to sampling or retention policies.

Datadog uses APM trace metrics to represent rate, errors, and duration groups and power APM views alongside the `trace.*` namespace. The calculation source must be configured to match the OTLP path. [Trace Metrics with OpenTelemetry](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/).

Do not sum all span counts and call that the endpoint's request count. First determine which entry/server operation or set of operations corresponds to the request unit being measured.

## 3. The dataset at the calculation point is what matters

Name the conceptual sets:

```text
R: actual requests/operations that need to be measured.
S: related spans created and emitted by the application.
C: data reaching the metric-calculation point in the Collector.
K: traces retained after the sampling policy.
```

Do not assume these sets are equal. Instrumentation may have gaps, the SDK may sample, networks may fail, processors may filter, or pipelines may overload.

Generating metrics before Collector sampling prevents that sampling step from shrinking set C before aggregation. It does not guarantee C already includes all of R.

Therefore, the statement "metrics are computed on 100% of traffic" needs accompanying conditions: source coverage, prior sampling, transport, operation scope, and metric definitions must all be confirmed.

A more accurate phrasing before full proof is "metrics are computed before Collector sampling from the spans the Collector received." Only after cross-checking against an independent counting source can you judge how well it represents real traffic.

## 4. Architecture before and after sampling

```mermaid
flowchart LR
    A[Application sends spans] --> B[Ingestion and needed normalization]
    B --> C[Generate APM stats or appropriate metrics]
    C --> M[Metrics export path]
    C --> D[Traces path continues]
    D --> S[Sample traces]
    S --> T[Retained traces export path]
    M --> DD[Datadog]
    T --> DD
```

The diagram shows logical order: metrics see the pre-sampling set; traces for investigation pass through the sampler afterward. Components may forward traces to another pipeline or use supported branching.

Another design has two pipelines receiving from one pre-sampler source: a metrics branch and a sampled traces branch. Either way, verify there is no hidden sampler before the split point and no duplicate stats export path.

Putting a connector downstream of a tail sampler and raising the sampling rate does not fix the architectural flaw. Metrics remain dependent on the selected subset; only the magnitude of bias changes.

## 5. Bias when retaining errors and slow requests

Suppose real workload traffic has:

```text
1,000 requests
900 successes
100 errors
True error rate: 100 / 1,000 = 10%
```

A policy keeps all error requests and a fraction of successful requests. If the concrete result keeps 100 errors and 90 successes:

```text
Retained set: 190 requests
Error rate in that set: 100 / 190 ≈ 52.6%
```

52.6% can be completely accurate for the retained set yet wrong if presented as the error rate of all traffic. This is a denominator error, not a division mistake.

If a sampler favors slow requests, the latency distribution of retained traces is likewise skewed slow. P95 computed from that set is not automatically the P95 of all requests.

The sampled set is useful for finding failures and anomalous execution paths. Pre-sampling metrics serve a different goal: describing health and workload volume per chosen definitions. Both goals can coexist when data paths are separated cleanly.

## 6. Probabilistic sampling must also be read carefully

With uniform probabilistic sampling, retained trace counts fluctuate around an expectation. Keeping 20% does not mean every batch of 100 requests yields exactly 20 received or stored traces.

Multiplying sample counts by the inverse probability can yield an estimate under valid statistical conditions. It does not reconstruct missing individual requests, and cannot automatically fix biased sampling, unknown probabilities, or data lost under overload.

Specifically, never multiply arbitrary latency buckets or error counts by a self-selected factor and treat that as a supported APM mechanism. The system needs known sampling metadata, models, and specific compatibility.

In an initial lab, keep the source feeding the calculation point unreduced and place sampling after it. That separates ordering bugs from more complex extrapolation questions.

## 7. Head sampling in the SDK is an earlier boundary

If the SDK already drops spans before export, the Collector cannot observe those spans directly. Putting a connector before a tail sampler in the Collector does not bring dropped spans back.

Example:

```text
Application processes 1,000 requests.
SDK exports only a small subset.
Collector computes metrics before any of its own samplers.
```

Metrics still start from what the SDK sent, unless you have an independent measurement source or a supported extrapolation mechanism. "Before sampling" must specify before which sampler.

Some combinations of DDOT SDK and compatible receiving components can use probability metadata in `tracestate` to extrapolate trace metrics. That mechanism has version requirements and probability consistency rules; do not generalize it to every OpenTelemetry sampler. [Ingestion Sampling with OpenTelemetry](https://docs.datadoghq.com/opentelemetry/ingestion_sampling/).

Extrapolation is estimation from valid metadata, distinct from directly measuring every operation. When reporting, document data sources and mechanisms instead of calling both the same "100%."

## 8. Choosing the metric generation mechanism

Multiple paths exist depending on architecture:

| Mechanism | Points to confirm |
|---|---|
| Collector generates metrics before sampling | Do connector and config match APM semantics and dimensions? |
| Agent computes via supported OTLP path | Which data reaches Agent, and where are samplers before/after calculation? |
| HTTP metrics generated by SDK | Does the SDK emit suitable measurements with adequate use-case coverage? |
| Backend computes from received spans | Was the received set already sampled/filtered, and is the right mechanism enabled? |

Do not mix multiple sources representing the same request unit if the backend will double count. Add a second source only with an explicit design specifying its purpose and keeping them separate.

An application counter can serve as an excellent independent reconciliation source without simultaneously feeding APM stats generation. Reconciliation check and final metric production source are two distinct roles.

## 9. Generic metrics connectors do not automatically equal APM trace metrics

A generic span-to-metrics connector can produce counts and histograms by dimensions. That does not guarantee the output automatically satisfies all Datadog APM semantics: operation/resource, service entry, peer service, and identity must be processed per guided paths.

Datadog documentation for newer Collector configs moves toward the OTLP HTTP exporter alongside the `span_metrics` configuration provided in sample templates. The Datadog Exporter and Datadog Connector path also retains dedicated support documentation. [Configure the Datadog Exporter and Connector](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

With whichever template is chosen, retain the dimensions and transforms required for features rather than stripping down to just service and assuming all APM pages still have sufficient detail.

For a system already using the Datadog Connector, verify ordering within that mechanism rather than replacing the entire architecture in a single edit. Record distribution, component versions, and delivery path.

## 10. Lab example using the Datadog Connector

The following example illustrates a path with matching components: the connector receives traces first, generates stats for the metrics pipeline, and forwards traces to a sampled pipeline. This is a lab config to test against a specific binary/version.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  probabilistic_sampler:
    sampling_percentage: 20

connectors:
  datadog/connector: {}

exporters:
  datadog:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}

service:
  pipelines:
    traces/input:
      receivers: [otlp]
      exporters: [datadog/connector]

    traces/sampled:
      receivers: [datadog/connector]
      processors: [probabilistic_sampler]
      exporters: [datadog]

    metrics/apm:
      receivers: [datadog/connector]
      exporters: [datadog]
```

The traces→connector→traces/metrics structure is documented in [Upstream Collector Datadog Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/datadogconnector/README.md). The instance name `datadog/connector` differs from the `datadog` exporter, despite both carrying the Datadog prefix.

This example uses loopback for same-host/compatible-network apps. It lacks production receiver security, sizing, memory limiters, or buffering. Never put real API keys in files; supply them via the Collector environment's secret mechanism.

## 11. Reading the example by data flow

There are three pipelines with distinct roles:

1. `traces/input` ingests source data and sends it to the connector before the sampler.
2. `traces/sampled` receives traces forwarded by the connector and selects the export subset.
3. `metrics/apm` receives stats/metrics produced by the connector and sends them down the corresponding path.

Merely declaring the connector does not activate it. It must be referenced in the proper roles in pipelines. Likewise, generated metrics without an export path will not appear in the backend.

Do not attach the same connector to a second branch that also produces stats from the same data without understanding the result. Never route output traces back into the initial receiver/pipeline in a loop.

If adding resource normalization or other processors, decide whether they run before or after the calculation point. Metadata needed for grouping must reach the calculation point with accurate values. Any sampler or filter placed upstream changes the set metrics see.

## 12. When moving to tail sampling

Tail sampling selects after gathering more information about a trace over a window and policy. It must still sit after the metric-calculation point if the goal is preventing those policies from biasing metrics.

Beyond ordering, verify:

- Spans of the same trace reach the component capable of making the sampling decision.
- Decision wait time is sufficient for observed workloads.
- Memory and limits on in-flight traces.
- How late-arriving spans, long traces, or incomplete traces are handled.
- Whether rollouts, scaling, and routing split a trace across multiple instances.

Putting a metrics connector ahead of the sampler does not fix tail-sampling routing issues. Nor does it make holding traces in memory free of resource cost.

With a gateway, diagram the entire path and mark samplers at every tier. A gateway computing metrics from data already sampled by an upstream node still receives only that post-sampling subset, even if internal gateway ordering looks right.

## 13. Filters that can also alter the denominator

Sampling is not the only step that reduces data. For example:

```text
SDK drops instrumentation for a library.
Filter excludes a route or service.
Processor drops spans by attribute.
Memory pressure causes data to be refused/dropped.
Export errors outlast retention windows.
```

If these occur before the calculation point, metrics have no automatic awareness of missing operations. If they occur after the calculation point on the traces branch, metrics and stored traces can diverge by design.

Some filters are intentional, such as excluding health checks from a business indicator. In that case, document the new denominator: "requests for the selected route group," rather than calling it all requests.

Verify counts against an independent source with matching scope and semantics. Never use retained trace counts as ground truth to validate metrics designed to be independent of sampling.

## 14. Requests, spans, errors, and retries

Suppose 1,000 entry requests each create three dependency spans. The total may be around 4,000 spans in that model, yet the entry request count remains 1,000.

If 100 requests retry a dependency twice more, span count rises while entry request count does not grow proportionally. Metrics by dependency operation carry their own meaning, distinct from endpoint metrics.

For errors, clarify:

```text
Are we counting final failed requests or each failed dependency call?
Does a fallback count as business success?
How does instrumentation set span status/error attributes?
Which HTTP statuses belong to the active error definition?
Can one execution emit multiple exceptions/log events?
```

Do not mechanically substitute exception event count divided by requests for error rate. One request can raise multiple exceptions, or return an error response with no exception stack.

The lab suite should induce cases where you know both final outcomes and actual span data, then compare against chosen metric semantics.

## 15. Verification workload with known figures

Prepare a lab service with normalized routes and synthetic data. Have the SDK send everything to the calculation point in the first test while bounding load.

An illustrative dataset:

| Group | Requests | Outcome | Nominal handler duration |
|---|---:|---|---|
| Fast | 800 | Success | Roughly 100 ms |
| Slow | 100 | Success | Roughly 500 ms |
| Error | 100 | Error per lab definition | Roughly 200 ms |

Arithmetic expectations from nominal durations:

```text
Total requests: 1,000
Total errors: 100
Error rate: 10%
Total nominal duration: 150,000 ms
Nominal mean duration: 150 ms
```

This is not a guarantee that span timings match those exact numbers. Framework overhead, scheduling, and I/O alter actual durations. Use truly measured baselines to evaluate latency, and use known request/error counts to verify counting.

Do not test percentiles against overly tight expected numbers when the system uses histograms/distributions with estimation rules. Confirm distributions, units, buckets/aggregations, and reasonable tolerances.

## 16. Run targeted phases

### Phase A: baseline without Collector sampling

Confirm the source emits accurate entry spans and metrics matching the workload. If the baseline is already off, fix coverage, grouping, timing, or pipelines before adding a sampler.

### Phase B: sampling after the calculation point

Enable the sampler on the traces branch only. Expect metrics for an equivalent workload to stay close to baseline within chosen units and tolerances, while exported trace volume drops per policy.

### Phase C: sampling biased toward errors or slow requests

In the lab, apply a matching policy if supported. Confirm pre-sampling metrics continue reflecting the workload while retained traces show the intended bias for investigation.

### Phase D: wrong-ordering control test in an isolated environment

If needed to demonstrate the principle, place the calculation point after the sampler in a separate lab config. Observe counts or distributions shift toward the selected subset. Restore the proper design afterward; never leave the control test as an active config.

Do not change SDK sampling, Collector policy, and queries simultaneously. Each phase needs one primary change so results remain explainable.

## 17. Align time windows

Metrics are typically aggregated and flushed in windows. Traces also have end timestamps and send latency. A test ending near a query boundary can make counts appear low because data has not arrived yet or landed in the next bucket.

Record milestones:

```text
Workload generation start.
Request sending end.
Remaining request processing end.
Sufficient time for configured pipeline flush/export.
Query window covering actual data.
```

Read metric types and query functions carefully. Per-second rates differ from cumulative window counts; an average rate chart does not automatically equal total requests. Do not sum rate points while ignoring bucket duration or using mismatched rollups.

Select identical service/env/version, operation/resource, and endpoints. If baseline covers one route while a post-sampling query includes health checks, the comparison no longer shares the same denominator.

## 18. Check the metrics path independently

The metrics branch can fail even when trace export succeeds. Check:

- Did the connector actually produce output?
- Did the metrics pipeline receive that output?
- Did the exporter handle the data types/stats payload properly?
- Are there separate send errors or resource limits?
- Did grouping metadata change between the traces and metrics branches?
- Is the query selecting APM stats or a similarly named custom metric?

Do not treat a single debug log line as overall assurance. Monitor internal telemetry supported by the component/version and the data received in the backend.

If the same data passes through two stats sources, counts can inflate. For instance, computing via connector while also enabling another mechanism for the same requests without deduplication design. Inspect calculation sources before assuming the workload doubled itself.

## 19. Cardinality and dimensions

Pre-sampling metrics can see far more operations than retained traces, so dimensions must be managed explicitly. Select service, env, version, normalized route/resource, and dimensions genuinely needed for functionality.

Do not use request IDs, user IDs, URLs containing IDs, or variable-rich error messages as broad dimensions on every measurement. They can explode series counts without aiding overall health monitoring.

However, do not strip dimensions required by a guided APM configuration just to cut cardinality. Understand which dimensions serve host, peer service, operation, or resource semantics and how to reduce data safely for the component.

Report separately:

```text
Retained trace volume.
Metrics/stats data volume.
Dimension set count.
Collector CPU/memory/network.
Investigative value and verified accuracy.
```

Cutting traces does not automatically cut all costs proportionally. The metrics branch and pre-sampling processing still perform work; product billing calculations must also be reviewed separately.

## 20. Metric-skew diagnostic table

| Symptom | Direction to check |
|---|---|
| Hits drop when lowering Collector sample rate | Is calculation downstream of sampler, or are you viewing a different stats source? |
| Error rate very high after keeping errors | Is the query using retained traces instead of pre-sampling metrics? |
| Counts low despite connector before sampler | SDK sampling, upstream filtering/loss, coverage, and flush window |
| Counts nearly doubled | Multiple stats sources or duplicate pipelines, duplicate instrumentation |
| Dependency count higher than entry count | Retries, fan-out, and different operation units |
| Latency differs widely | Biased sampling, route mix, units, query, and aggregation |
| Traces exist but metrics missing | Connector output, metrics pipeline, exporter, and query source |
| Metrics exist but few sample traces | Could be sampling design; check identity and retention policy |
| One version missing stats | Metadata, traffic, source config, and uneven rollout |
| Tail sampling missing trace parts | Routing, decision window, late data, and resource limits |

This table guides which check to run next; it does not assert a guaranteed single cause. Locate the earliest step where actual data diverges from the model and investigate there.

## 21. Verification completion criteria

A pre-sampling trace-metrics path can be considered verified within lab scope when:

- An independent request/error source has clear definitions and recorded figures.
- Entry span coverage and metadata match the measurement unit.
- The pre-calculation set has no unplanned sampling/filtering, or extrapolation is explicitly defined.
- The metrics branch exports accurate data and queries match semantics.
- Reducing traces downstream does not shift metrics beyond explained tolerances.
- Error/slow retention policies shape retained traces as intended without being misused as the all-traffic denominator.
- Collector resources and behavior under missing data are understood within test bounds.

If any part falls short, record its concrete status. "Traces entered Datadog" is transport evidence, not sufficient criteria for this entire objective.

## 22. Architecture and results record template

```text
Service / env / version:
Runtime/SDK and instrumentation:
SDK sampling or extrapolation metadata:
Collector distribution / version:
Connector and exporter/version:

Data path:
Span ingestion point:
Pre-metrics normalization/filtering:
Stats/metrics calculation point:
Collector sampling point:
Metrics path:
Traces path:
Are other stats sources active:

Verification definitions:
Request/operation unit:
Error definition:
Duration/units and aggregation:
Dimensions/grouping:
Independent counting source:

Per-phase results:
Workload and window:
Expected count/error:
Observed metrics and query:
Retained trace volume:
Discrepancy, tolerance, and explanation:
CPU / memory / queue / export errors:
Limitations and remaining items to verify:
```

This template lets others see clearly which sampler "before sampling" refers to and why numbers are considered trustworthy within the tested scope.

## 23. Self-check questions

1. How do APM trace metrics differ from queryable trace counts and custom metrics from spans?
2. Why can computing error rate after an all-errors retention policy corrupt the denominator?
3. Does a connector placed before Collector tail sampling recover spans already dropped by the SDK?
4. How does extrapolation from probability metadata differ from directly measuring all traffic?
5. Does a generic span-metrics connector automatically satisfy all APM semantics?
6. What distinct roles do the connector and exporter both bearing the Datadog name play?
7. Why must the metrics branch be verified independently of the traces branch?
8. How does a request retried twice make span count and entry request count diverge?
9. Nearly doubled counts suggest checking which duplicate calculation sources?
10. Why cannot rate queries and cumulative window counts be swapped arbitrarily?
11. If lowering post-calculation sampling also lowers hits, which layer will you inspect first?
12. What evidence is still missing before calling metrics representative of all real traffic?

Place the calculation point on the right dataset, separate the metrics path from trace selection, and verify against a workload with clear units. When you know what data is observed, what is estimated, and what was dropped earlier, you can control trace volume while still evaluating service health on solid ground.