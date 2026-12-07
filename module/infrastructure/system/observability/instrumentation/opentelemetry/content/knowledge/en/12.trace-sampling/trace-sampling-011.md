# Multi-Tier Sampling and the Risk of Dropping Data Before Final Decision

A trace in a Java/Spring Boot application can pass through multiple services, HTTP clients, databases, and message brokers. Retaining every trace can cause an observability system to consume significant CPU, memory, bandwidth, and storage cost. Sampling selects which traces are sent to the backend. However, when sampling happens across multiple tiers, data can be dropped before a downstream tier has enough information to make a better decision.

The key factor to understand is **sampling timing**. Head sampling decides when a span starts; tail sampling waits for spans to arrive at the Collector before evaluating the trace. If the SDK drops a trace prior to export, the Collector cannot recover those spans to decide based on errors or latency. Multi-tier design must define which tier holds authority for the final decision, which tier only sheds load, and how consistency is preserved across services.

## 1. Sampling Along the Trace Path

Sampling is the mechanism that selects which traces or spans are recorded and exported. In OpenTelemetry, SDK-level sampling decisions occur when a span is created. A system can also sample at the Collector or backend after data has been received.

~~~mermaid
flowchart TD
    A["Request reaches Java/Spring Boot"] --> B["SDK creates span"]
    B --> C{"Head sampler"}
    C -->|Drop| D["Do not export span"]
    C -->|Record and sample| E["Span processor / OTLP exporter"]
    E --> F["OpenTelemetry Collector"]
    F --> G{"Tail sampling"}
    G -->|Keep| H["Backend stores trace"]
    G -->|Drop| I["Discard trace"]
    H --> J["Backend retention / query policy"]
~~~

Tiers can be divided into:

- **SDK or Java Agent:** sampling at span creation time, commonly called head sampling.
- **OpenTelemetry Collector:** tail sampling after receiving spans from applications.
- **Backend or ingestion platform:** may further apply quotas, retention, or separate sampling.

These tiers do not have access to the same information. The SDK knows context and attributes available when the span starts. The Collector can observe multiple completed spans and evaluate the status, duration, or attributes of the whole trace. The backend receives data after earlier decisions have already been applied.

Trace sampling does not automatically sample metrics and logs. The three signals have different pipelines and storage requirements, even though trace ID/span ID can link logs to traces.

## 2. Head Sampling: Early Decisions in the SDK

Head sampling decides right when a span is created. For new traces, the sampler typically keeps or drops based on trace ID, a configured ratio, attributes available at start time, or other rules.

Pros:

- Reduces spans recorded and exported directly inside the application.
- Cuts network bandwidth from services to the Collector.
- Lowers load on exporters and ingestion infrastructure.
- Decides fast, without buffering whole traces in memory to wait.

A key limitation is that the sampler usually does not know the final outcome of the request. At span start, the application does not yet know whether the request will error, be slow, or throw an exception. Therefore, head samplers struggle to selectively keep error or high-latency traces when those signals appear only after processing completes.

For example, if the SDK samples only 10% of incoming traces, the remaining 90% may never be exported. A downstream Collector cannot re-select traces already dropped at the SDK.

## 3. Parent-Based and Trace ID Ratio Sampling

In distributed applications, services must make consistent sampling decisions. If each service picks its own ratio independently, a trace can end up as disconnected span fragments.

A parent-based sampler helps child spans follow the parent span's decision passed through context. The root sampler decides for new traces; child spans normally inherit the sampled flag from parent context.

Java SDK configuration example:

~~~java
SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(
            Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)
            )
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build()
        )
        .build();
~~~

In the example, root spans use a 10% trace ID ratio; child spans follow the parent's sampling decision. Services receiving the same trace context can keep decisions consistent if they use parent-based sampling and propagation works properly.

With the Java Agent or SDK auto-configuration, you can configure via environment variables:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The 0.10 ratio is only an example. The right value depends on traffic, cost, Collector capacity, and investigation needs.

A parent-based sampler cannot fix broken context propagation by itself. If an outbound request omits trace context or the target service fails to extract it, the target service may create a new root span and make a different sampling decision. The trace can then split into multiple pieces.

## 4. Sampling Decisions Propagate via Trace Context

W3C Trace Context uses the `traceparent` header to carry trace ID, parent span ID, and trace flags. Within trace flags, the sampled bit indicates whether the trace is marked sampled.

With a parent-based sampler, the receiving service can rely on the remote parent's sampled flag to decide child spans. This is why propagation and sampling must be designed together.

- Parent marked sampled: child span typically continues sampling via the remote-parent-sampled branch.
- Parent not marked sampled: child span is typically dropped via the remote-parent-not-sampled branch of the parent-based sampler.
- No valid parent context: sampler treats the span as a root and applies the root sampler.
- Context lost or overwritten: trace may split into multiple roots or have inconsistent sampling decisions.

Do not manually tweak the sampled bit in headers to force another service to export traces. Use standard samplers and propagators, and verify configuration across participating services.

If the Collector performs tail sampling after the SDK has exported spans, the Collector's keep/drop decision cannot reach back in time to change the `traceparent` header already sent in the request. Therefore, SDK sampling and Collector sampling must have clearly separated roles.

## 5. Tail Sampling: Deciding After the Collector Receives the Trace

Tail sampling waits for a trace's spans to arrive at the Collector before evaluating. Policies can rely on:

- Trace having a span with status `ERROR`.
- Trace duration exceeding a threshold.
- Trace containing a critical service, route, or business type attribute.
- Trace passing through a monitored service.
- Trace having events or attributes matching criteria.
- Trace selected by ratio or composite policies.

Tail sampling can retain slow or failing traces even when most requests are normal. This is its primary advantage over head sampling when final outcomes are known only after the request finishes.

However, tail sampling can evaluate only the data the Collector actually receives. If the SDK or an upstream proxy already dropped the trace, the Collector cannot restore missing spans.

Tail sampling also requires a wait period to gather a trace's spans. If a span arrives late after the Collector has already decided, the trace may miss spans or be handled according to the late-span behavior of the version/configuration in use.

## 6. Example Tail Sampling Configuration in the Collector

The following example illustrates a Collector receiving OTLP, retaining error or slow traces, and exporting selected traces to the backend:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512

  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 3000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000

  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp]
~~~

This is an illustrative configuration for a single Collector instance. In production, adjust endpoints, TLS, and memory limits to match actual infrastructure; verify processor names and capabilities against the running Collector version.

In this example:

- `decision_wait` is how long the Collector waits for spans before deciding.
- `num_traces` limits how many traces are held in memory awaiting a decision.
- `expected_new_traces_per_sec` helps the processor estimate memory needs from traffic.
- `memory_limiter` protects the Collector when memory pressure rises.
- `batch` groups data after tail sampling before export.

The example policies keep traces with error spans or latency above threshold. When combining multiple policies, verify OR/AND combination semantics and proper configuration for your Collector version. Do not pick `decision_wait`, `num_traces`, or memory limits by guesswork; base them on trace rate, spans per trace, span size, and request completion times.

## 7. The Risk of Dropping Data Before Final Decision

This is the central challenge of multi-tier sampling. An early sampling tier can discard traces that a later tier needs to evaluate.

Example:

1. The Java Agent exports only 10% of traces due to head sampling.
2. Collector tail sampling receives only a small fraction of traces.
3. The Collector aims to keep every trace with errors or latency over one second.
4. A failing request falls into the 90% dropped by the SDK and never reaches the Collector.
5. The tail sampler cannot know that trace failed and cannot retain it.

| Tier | Visible Data | Risk |
|---|---|---|
| SDK head sampler | Context and data available at span creation | Drops traces before final outcome is known |
| Exporter/agent gateway | Spans recorded and sent by SDK | Full queues or failed retries cause missing spans |
| Collector tail sampler | Spans received by Collector | Incomplete traces, late arrivals, or spans split across Collectors |
| Backend sampling/retention | Traces surviving earlier tiers | Further drops traces needed for investigation or expires retention |

Once spans are dropped and not exported, subsequent tiers cannot reconstruct the lost content. That is why you should not pair low-ratio head sampling with tail sampling while expecting decisions across all traffic.

## 8. Combining Head and Tail Sampling

There are two common strategies, each suited to a different goal.

### 8.1. Prioritize Tail Sampling for Outcome-Based Decisions

If the goal is keeping error traces, slow traces, or traces with special attributes, let the Collector receive enough candidate traces before making the final decision.

With the Java Agent, sampler configuration can use:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

In this deployment model, the SDK records and exports spans for the Collector to evaluate. The Collector keeps traces matching policies and drops the rest.

Pros:

- Tail sampler can evaluate errors and latency after processing finishes.
- Multiple criteria can be combined on the same trace.
- Avoids losing error traces just because a head sampler dropped them earlier.

Trade-offs:

- Applications transmit a larger volume of telemetry to the Collector.
- The Collector needs more memory and processing capacity.
- Traces must be routed to the right instance and given an appropriate decision window.
- If the Collector overloads or drops data, candidate traces may not reach the final decision.

If one service still uses a low-ratio sampler while other services export everything, the tail sampler may receive only partial traces. Align sampling strategy across services participating in the same trace.

### 8.2. Use Head Sampling to Cap Load, Accepting Tail Sampling on a Subset

In very high-traffic or bandwidth-constrained systems, you can apply head sampling first to shed load, then run tail sampling on the subset that cleared head sampling.

Example:

- Head sampling retains 20% of traces.
- Collector tail sampling keeps 25% of received traces.

If both decisions are independent and sequential, the final rate is roughly 5% of original traffic. However, the tail sampler can select only from the 20% forwarded to it. Traces dropped by the head sampler have zero chance of being kept even if they contain errors.

This approach reduces load, yet does not guarantee keeping all error or slow traces. Document this limitation clearly in observability policies and avoid describing tail sampling as if it evaluated all traffic.

## 9. Multi-Tier Sampling Ratios and Trace Loss Probability

If sampling tiers are independent and each retains a separate probability, the final retention rate can be estimated as the product of the probabilities.

| Tier | Retention Rate |
|---|---:|
| SDK head sampling | 50% |
| Collector tail sampling on received set | 20% |
| Backend sampling | 50% |
| Approximate final rate | 5% |

Formula when decisions are independent:

~~~text
P(final keep) = p1 × p2 × ... × pn
~~~

This is only an estimation model. In reality, parent-based sampling creates correlated decisions across spans of the same trace; tail sampling policies often depend on errors or latency rather than independent probabilities; backends may enforce per-tenant or per-service quotas. Therefore, you cannot always multiply configured percentages to derive the actual retention rate.

Measure trace counts at each tier and compare:

- Root traces created in applications.
- Spans/traces exported by the SDK.
- Traces received by the Collector.
- Traces retained by the tail sampler.
- Traces confirmed ingested and stored by the backend.

Looking solely at rates in the backend makes it hard to determine whether data was lost in the SDK, network, Collector, or backend.

## 10. All Spans of a Trace Must Reach the Same Tail Sampler

Tail sampling needs to group spans by trace ID before deciding. If spans of the same trace are spread across multiple Collector instances, each instance sees only part of the trace and can make uninformed decisions.

In multi-Collector deployments:

- Place a gateway or routing layer ahead of the tail-sampling Collector pool.
- Route by trace ID so spans of the same trace land on the same instance.
- Keep configuration and policies consistent across instances.
- Watch rebalances, restarts, and topology changes because they can affect traces awaiting a decision.
- Size capacity by concurrent traces, not only requests per second.

Collectors ingesting telemetry from many services can use the load-balancing exporter or a routing tier supporting consistent hashing by trace ID. Exact configuration depends on Collector version and deployment architecture. Do not use plain round robin ahead of tail samplers if it routes spans of the same trace to different instances.

## 11. Configuring Java/Spring Boot by Sampling Objective

### 11.1. Head Sampling with Ratio for Root Traces

When needing to shed load right at the application, configure the Java Agent:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

This configuration keeps roughly 10% of root traces by ratio and makes child spans honor parent decisions. It does not guarantee retaining all error traces.

### 11.2. Exporting Full Candidates for Tail Sampling

When the Collector makes tail sampling decisions, configure the SDK/agent not to drop traces before export, for example:

~~~bash
OTEL_TRACES_SAMPLER=always_on
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Apply consistently across services participating in tail sampling decisions. Check whether agent extensions, starters, or custom configurations override the sampler.

### 11.3. Do Not Mix Policies Without Knowing the Decision Point

If some services use `always_on`, others use a ratio sampler, and a gateway samples yet again, the tail sampler will see only partial traces. Deployment documentation should explicitly specify:

- Who makes the initial sampling decision?
- Who makes the final decision?
- Which tiers are permitted to drop traces?
- Do services honor parent decisions?
- Are there exception policies for critical services or production?
- Which metrics confirm traces are not being dropped unintentionally?

## 12. Choosing Tail Sampling Policies by Operational Value

Tail sampling is most useful when policies mirror real investigation questions.

| Need | Usable Criteria | Notes |
|---|---|---|
| Keep error traces | Span status ERROR | Instrumentation must set status appropriately |
| Keep slow traces | Trace latency above threshold | Pick thresholds from SLOs and latency distributions |
| Keep critical operations | `service.name`, route, or business attributes | Use stable values; avoid uncontrolled cardinality |
| Keep traces by tenant/tier | Baggage or allowlisted attributes | Do not place sensitive data in baggage |
| Baseline sampling for trend observation | Probabilistic or rate-limited policy | Monitor actual rate and representativeness |

If you want to keep error traces, instrumentation must mark error spans properly. Merely logging at ERROR level does not automatically set span status to `ERROR`. If you want to keep slow traces, understand how the processor calculates latency and choose thresholds aligned with SLOs.

Do not retain every trace of an endpoint just because its route name embeds dynamic IDs. Use route templates and normalized attributes so policies do not depend on unique values.

## 13. Collector Capacity and Decision Window

The tail sampler must hold spans in memory until decision criteria are met or the wait window expires. Capacity depends on:

- New traces per second.
- Average spans per trace.
- Span and attribute sizes.
- `decision_wait` duration.
- Concurrent waiting traces.
- Number of policies and evaluation cost.
- Collector instance count and load distribution.

If `decision_wait` is too short, late-arriving spans may not be evaluated with the trace. If it is too long, waiting traces accumulate and memory demand grows. If `num_traces` is too low for traffic, the processor may be forced to decide or handle traces under its version's limit behavior before the trace is complete.

Monitor memory usage, pending trace counts, evicted or dropped traces, late-arriving spans, throughput, and exporter errors. Combine memory limiters, controlled autoscaling, and trace ID routing.

Do not simply raise `decision_wait` to fix missing-span traces when the actual root cause is broken routing or SDK data drops.

## 14. Sampling, Log Correlation, and Metrics

Trace sampling reduces the number of queryable traces, while logs and metrics can continue being collected under their own policies.

- Log records carrying a trace ID can still exist even when the corresponding trace was not exported or was dropped by the Collector.
- Aggregated metrics can still reflect all requests, including requests without a retained trace.
- Exemplars may reference traces no longer stored, depending on pipeline and backend.
- During error investigation, logs can point to a trace ID, yet the backend may not find the trace because sampling discarded it.

Do not conclude from a log without a trace in the backend that the request never happened. Combine aggregate metrics, logs, retained traces, and per-tier sampling indicators.

## 15. Multi-Tier Sampling Verification Workflow

Before rolling out a new policy, run a test batch containing successful, failing, and varying-latency requests.

1. Send normal requests to verify trace creation and propagation across services.
2. Send deliberately failing requests to verify span status `ERROR` and error retention by the tail policy.
3. Send requests exceeding the latency threshold to verify the latency policy.
4. Send requests across multiple services and message brokers to confirm all spans reach the same tail sampler.
5. Check that traces dropped by the head sampler do not appear at the Collector, confirming early-tier limits.
6. Compare trace counts across SDK export, Collector ingestion, Collector retention, and backend ingest.
7. Increase traffic load to test the memory limiter, `num_traces`, `decision_wait`, and queues.
8. Restart or scale the Collector to observe effects on traces awaiting decisions.
9. Verify logs and metrics still support investigating requests whose traces were not retained.

When counts diverge, pinpoint where data was lost: SDK sampler, exporter queue, network, routing, tail sampler, or backend ingest.

## 16. Multi-Tier Sampling Design Checklist

- [ ] Defined which tier performs head sampling and which performs tail sampling.
- [ ] Identified where the final decision is made.
- [ ] Do not head-drop traces before the Collector if the tail sampler must evaluate all traffic.
- [ ] Parent-based sampler and propagation configured consistently across services.
- [ ] Understood the sampled bit in `traceparent` and its effect on child spans.
- [ ] Spans of the same trace routed to the same tail-sampling Collector.
- [ ] `decision_wait`, `num_traces`, and memory limits sized from actual traffic.
- [ ] Policies keeping error and slow traces verified with test requests.
- [ ] Measured traces at each tier to spot data loss prior to final decision.
- [ ] Backend sampling or retention does not inadvertently discard traces meant to be kept.
- [ ] Logs, metrics, and exemplars interpreted accurately when traces are sampled.
- [ ] Plan in place to monitor Collector memory, late spans, dropped traces, and exporter errors.

## 17. Conclusion

Multi-tier sampling helps balance cost and diagnostic value, but early decisions can discard data needed by later tiers. Head sampling in the SDK sheds load quickly, yet usually does not know whether a trace will fail or be slow. Tail sampling in the Collector can evaluate final outcomes after receiving spans, yet can do so only on data that actually reached the Collector.

If you want tail sampling to decide over complete traces, SDKs and participating services must export full candidate spans; the Collector must receive all spans of each trace and buffer them for an appropriate wait window. If using head sampling to shed load upfront, accept that tail sampling evaluates only the retained subset. Defining each tier's role clearly, keeping propagation consistent, routing by trace ID, and measuring trace counts at every step prevents dropping data before the final decision.
