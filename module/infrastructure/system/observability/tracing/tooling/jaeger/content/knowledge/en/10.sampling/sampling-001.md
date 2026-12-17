# Sampling Decision Locations and Impact on Observable Data

Sampling determines which traces are kept for processing and storage. In high-traffic systems, recording every trace can increase CPU, network, memory, and storage costs. Sampling helps limit data volume, but where the decision is made directly affects what information Jaeger can observe.

With Jaeger v2 and OpenTelemetry, the sampling decision typically happens at one of two main points:

- **Head-based sampling**: decided right when the trace begins, usually in the OpenTelemetry SDK or Java agent inside the application.
- **Tail-based sampling**: waits for the trace's spans to be collected before deciding whether to keep or drop it, usually in the OpenTelemetry Collector or the Jaeger v2 pipeline.

Jaeger also supports **remote sampling**, where the backend centrally provides policies to the SDK. Remote sampling is a way to manage head-based policies; the SDK is still where the decision to record and export spans is made. Jaeger v2 also supports **adaptive sampling**, which automatically adjusts sampling rates based on observed traffic and distributes policies back to the SDK.

Understanding the exact decision location is critical when investigating missing traces, evaluating error rates, analyzing latency, or comparing data across services. A trace that does not appear in Jaeger may have been dropped at the SDK, dropped at the Collector, lost in the pipeline, or not yet written to storage.

## Where Does Sampling Sit in the Trace Path?

A typical trace is created and processed following this flow:

~~~mermaid
flowchart TD
    A["Request starts"] --> B["OpenTelemetry SDK / Java agent"]
    B --> C{"Head sampler"}
    C -->|"Drop"| X["Do not record or export trace"]
    C -->|"Keep"| D["Record and export spans"]
    D --> E["OTLP receiver / Collector"]
    E --> F{"Tail sampling processor"}
    F -->|"Drop"| Y["Do not forward trace to storage"]
    F -->|"Keep"| G["Jaeger storage exporter"]
    G --> H[("Trace storage")]
    H --> I["Jaeger Query / UI"]
    J["Jaeger remote_sampling"] -. "Provide policy" .-> C
~~~

The locations have different roles:

| Location | Decision-Making Component | Timing | Can Dropped Data Be Recovered Downstream? |
| --- | --- | --- | --- |
| In the application | OpenTelemetry SDK, Java agent, or instrumentation SDK | When the trace starts | No. Spans that are not recorded/exported will not reach the Collector. |
| Jaeger policy service | Remote Sampling Extension provides strategies to the SDK | Before or during SDK sampling | The extension only provides the policy; the decision to keep the trace still occurs in the SDK. |
| Collector/Jaeger pipeline | Tail Sampling Processor | After receiving and accumulating spans | Can keep error/slow traces if the necessary spans arrived before the decision time. |
| Storage and Query | Retention, index, search criteria | After the trace is processed or during querying | These are usually expiration-based deletions or result filtering, not sampling at the start of the trace. |

Therefore, the first question when designing sampling is: do you need to reduce load on the application and network upfront, or do you need to observe enough spans to select traces based on actual outcomes?

## Head-Based Sampling: Deciding at the Start of the Trace

Head-based sampling makes a decision when the root span of the trace is created. The OpenTelemetry SDK invokes the sampler to determine whether the span should be recorded. If the trace is kept, subsequent spans can be recorded and exported via OTLP. If the trace is dropped at the beginning, downstream services usually do not have enough data to form a complete trace in Jaeger.

### Probabilistic Sampler

A probabilistic sampler keeps a fraction of traces based on the trace ID or a corresponding deterministic algorithm. For example, a rate of **0.10** means it expects to keep about 10% of new traces in a sufficiently large set of requests.

With the OpenTelemetry Java SDK/agent, you can configure:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Where:

- **OTEL_TRACES_SAMPLER** selects the sampler type.
- **parentbased_traceidratio** applies the ratio to new traces and respects the parent span's sampling decision when a parent exists.
- **OTEL_TRACES_SAMPLER_ARG** sets the probability between 0 and 1.

For example, a rate of 0.10 keeps approximately 10 out of 100 new traces. This rate does not guarantee exactly 10 traces in every small group or every second; actual results fluctuate depending on trace volume and trace ID distribution.

Commonly used samplers:

| Sampler | Behavior | Use Case |
| --- | --- | --- |
| **always_on** | Keeps all traces | Local, development, or low-traffic testing |
| **always_off** | Drops all traces | Intentionally disabling tracing or testing the data path |
| **traceidratio** | Keeps traces according to a probabilistic ratio | Simple configuration when services use compatible policies |
| **parentbased_always_on** | New root traces are kept; child spans follow the parent's decision | Environments that need to keep new traces and maintain consistent decisions for child spans |
| **parentbased_traceidratio** | Uses the parent's decision; new traces follow the ratio | Consistent distributed sampling across services |

### Parent-Based Sampling and Cross-Service Consistency

In a multi-service system, a request may start a trace at the API gateway and then flow through the order service, inventory service, and payment service. When the gateway decides to keep the trace, downstream services need to continue that same decision. When the gateway decides to drop the trace, downstream services should also follow suit to avoid producing only a few fragmented spans.

A parent-based sampler uses the sampling decision in the parent context. W3C Trace Context propagates the sampled flag in the **traceparent** header. OpenTelemetry instrumentation can use this flag to preserve the decision across HTTP or RPC.

~~~text
Gateway
  trace T: sampled = true
       |
       +-- order-service: continues trace T
              |
              +-- inventory-service: continues trace T
              |
              +-- payment-service: continues trace T
~~~

If each service independently applies its own ratio and ignores the parent's decision, the same request might only have spans in a few services. Jaeger will then display incomplete traces or multiple groups of spans that are difficult to correlate.

Parent-based sampling does not mean every service must use the same probability for new traces. What matters is that the receiving service respects the decision already present in the context. Ensure that services use compatible propagators and that gateways, ingresses, service meshes, or message brokers do not strip the trace context.

### Advantages and Limitations of Head Sampling

Head sampling reduces load early. When the SDK drops a trace, the application does not need to export that trace's spans, thereby reducing network traffic, Collector throughput, and storage. This is a suitable choice for high-traffic systems that need to limit overhead right at the application.

The downside is that the sampler does not know the outcome of the request when making the decision. It does not yet know whether a downstream service will fail or whether the request will exceed a latency threshold. A rare error may fall into a dropped trace; a very slow request may also fail to appear in Jaeger if dropped from the start.

Head sampling is suitable for obtaining a representative sample of overall traffic. It does not automatically guarantee keeping every error trace or every slow trace.

## Jaeger Remote Sampling: Centralized Policy, Decision at the SDK

Remote sampling allows the SDK to fetch sampling policies from Jaeger instead of configuring ratios separately in each application. Jaeger v2 provides the **remote_sampling extension** to serve the Remote Sampling API over HTTP and gRPC. An OpenTelemetry SDK with a compatible sampler will periodically query the policy and apply it in the application.

Important point: remote sampling is not tail sampling. Jaeger provides centralized policies, but the SDK still decides right at the start of the trace. Therefore, remote sampling retains the early load-reduction benefits of head sampling while enabling uniform policy operations at scale.

### Service and Operation Policies

Jaeger remote sampling supports probabilistic and rate-limiting strategies:

- **Probabilistic**: keeps traces according to a predefined probability, for example 10%.
- **Rate limiting**: limits the number of traces kept per unit of time, for example a maximum of 5 traces per second per service.

Policies can apply by default to all services, specifically per service, or granularly by operation. Service and operation names in the policy file must match the names actually emitted by the SDK/instrumentation.

Example strategy file:

~~~json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.10,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.50
        }
      ]
    },
    {
      "service": "payment-api",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
~~~

In the example:

- New traces for **checkout-api** are sampled with a 10% probability.
- Operation **POST /checkout** has its own rate of 50%.
- **payment-api** is rate-limited to 5 traces per second.
- Services without a specific policy use the default 1% probability.

Rate limiting can be applied at the service level; Jaeger remote sampling does not support rate limiting per operation inside **operation_strategies**. For probabilistic strategies, use a number between 0 and 1. Rate limiting controls traces per second, so the effective percentage may decrease as traffic increases.

### Declaring the Remote Sampling Extension in Jaeger v2

Jaeger v2 is configured using YAML in the OpenTelemetry Collector format. Example of declaring the extension using a strategy file:

~~~yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

service:
  extensions: [remote_sampling]
~~~

In a complete configuration, keep the other extensions and pipelines that Jaeger requires, such as **jaeger_storage**, **jaeger_query**, and the traces pipeline. The file path must exist in the Jaeger runtime environment; if running in a container or Kubernetes, mount the file to the exact location and grant read permissions to the process.

The strategy file is automatically reloaded when its contents change according to the extension's reload mechanism. This allows changing policies centrally without redeploying individual applications. Monitor reload logs and verify probability/rate values before rolling changes out to shared environments.

If remote sampling is enabled without declaring any strategies, Jaeger v2 returns a default probabilistic policy of **0.001**, or about 0.1%, for services. Do not rely on this default for production; explicitly declare a default strategy to prevent traces from disappearing unexpectedly.

### Configuring the OpenTelemetry SDK to Use the Jaeger Remote Sampler

The OpenTelemetry Java SDK includes the **jaeger_remote** and **parentbased_jaeger_remote** samplers. Example:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
OTEL_TRACES_SAMPLER_ARG=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.10
~~~

Replace the endpoint with the actual gRPC address that the **remote_sampling** extension is listening on in your environment. Port 5779 here is only a configuration example; verify the declared listener and your system's Service/Ingress. **pollingIntervalMs** sets how often the SDK polls for new policies; **initialSamplingRate** is the temporary probability used before the SDK has fetched a policy from the backend.

When the SDK successfully fetches a policy, it applies the remote strategy for the service/operation. If Jaeger is unreachable, the SDK uses the configured initial sampling rate to avoid losing all traces just because the policy service is temporarily unavailable.

### Adaptive Sampling

Adaptive sampling automatically adjusts probabilities based on observed traffic to target a goal number of traces per second for each service/operation. Jaeger observes incoming spans, computes the appropriate probability, and serves that policy to the SDK via remote sampling.

When a new service or operation appears, the system can use **initial_sampling_probability** initially, then adjust once enough traffic data is available. Adaptive sampling requires a **sampling_store** to store traffic statistics and calculated probabilities; supported backends depend on the Jaeger configuration, such as memory for all-in-one or storage backends documented for that version.

Adaptive sampling is still a way to control head sampling remotely. It does not wait for all spans of a trace before choosing to keep that trace. Therefore, it helps control volume per service/operation but cannot prioritize a specific error trace based on the trace's final status.

## Tail-Based Sampling: Deciding After Receiving Spans

Tail-based sampling waits for the Collector to receive spans before evaluating the trace. When enough data arrives or the wait timer expires, the processor applies policies to decide whether to keep or drop the trace.

Jaeger v2 supports tail sampling using the **tail_sampling processor** in the pipeline. This approach is suitable when you want to keep error traces, slow traces, or traces with specific attributes that a head sampler cannot know at the beginning of a request.

### Example Policy to Keep Error Traces, Slow Traces, and a Baseline of Normal Traces

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000

      - name: keep-baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
~~~

The example above illustrates the policy idea: keep traces with an ERROR status span, keep traces with a duration exceeding 1,000 ms, and keep an additional ~5% of traces as a baseline sample. This is a processor/pipeline snippet; it must be merged into a complete Jaeger v2 configuration file with declared receivers, exporters, and storage backend. Policies are evaluated according to the tail sampling processor's rules; if adding drop or composite policies, verify how decisions are combined to avoid accidentally dropping traces you need to keep.

### Conditions for Tail Sampling to Make Accurate Decisions

The tail sampler must see all the necessary spans of the same trace. When spans of trace T arrive at different Collector instances, each instance only sees a partial view of the data and may make the wrong decision.

In multi-Collector deployments, trace ID-based routing is required so that all spans of the same trace reach the same tail-sampling instance. You can use a front-end Collector tier with a load balancing exporter routing by trace ID, then forward to the group of Collectors running tail sampling.

~~~mermaid
flowchart LR
    A["SDKs / Applications"] --> B["Collector tier 1"]
    B -->|"Hash by trace ID"| C1["Tail sampler 1"]
    B -->|"Hash by trace ID"| C2["Tail sampler 2"]
    C1 --> D["Jaeger storage"]
    C2 --> D
~~~

Do not use random load balancing across tail samplers without a consistent routing mechanism. When scaling up/down or changing backend members, the trace ID mapping may shift; evaluate the impact on traces currently buffered in memory and sticky routing policies.

### decision_wait and Memory

The tail sampler must hold spans in memory while waiting for a decision. Two key parameters:

- **decision_wait**: the timer-based wait duration before evaluating a trace.
- **num_traces**: the maximum number of traces held in memory awaiting a decision.

If **decision_wait** is too short, late-arriving spans may not be factored into the decision. If it is too long, memory requirements increase and traces wait longer before being exported to storage. If **num_traces** is too low relative to the new trace rate, the processor may have to evict pending traces before making a decision.

Tail sampling increases Collector overhead because it must receive and temporarily buffer many spans, including traces that are ultimately dropped. It also increases the latency between request completion and when the trace appears in Jaeger.

### Late Spans and Finalized Decisions

Spans arriving after the tail sampler has already made a decision may not be evaluated alongside the original data. If a decision cache still holds the trace ID, late-arriving spans can inherit the previous decision. If there is no cache or the decision has been evicted from memory, the processor may treat the late span as a new trace and make a different decision.

This can produce incomplete traces or inconsistent decisions. Monitor late span counts, prematurely evicted traces, and evaluation latency; tune decision_wait, num_traces, and the decision cache based on measured traffic.

## Comparing Head Sampling, Remote Sampling, and Tail Sampling

| Criterion | Head Sampling at SDK | Jaeger Remote Sampling | Tail Sampling at Collector |
| --- | --- | --- | --- |
| Where keep/drop decision is made | SDK/agent when trace starts | SDK/agent per policies fetched from Jaeger | Collector after receiving spans |
| Where policy is managed | Configured per SDK or deployment | Centralized in Jaeger `remote_sampling` extension | Policy configured at the Collector |
| Knows if trace is error/slow at end of request? | No | No; still head-based | Yes, if required spans arrive before decision time |
| Reduces application and network load early | Yes | Yes | No; application still creates and sends spans to Collector |
| Collector memory cost | Lower | Lower | Higher due to holding traces during wait window |
| Can selectively keep error/slow traces | Not directly | Not directly | Yes |
| Trace ID routing requirement | Requires consistent propagation and parent-based sampling | Requires SDK policy fetching and proper propagation | Mandatory that all spans of a trace reach the same tail sampler |
| Latency before trace appears in Jaeger | Usually low | Usually low | Higher due to `decision_wait` and policy processing |

Jaeger remote sampling and adaptive sampling do not replace tail sampling. They centrally control probabilities or rate limits at the start of the trace. Tail sampling is appropriate when you want to select based on information that only emerges after the request completes.

## How Does Sampling Affect Observable Data?

Sampling alters the set of traces an operator sees. Jaeger can only display spans that were sent, kept through the pipeline, and written to storage. Therefore, the number of traces in Jaeger does not equal the total number of requests the application handled.

### Request Counts and Error Rates

If the SDK only keeps 10% of traces, Jaeger usually sees only a fraction of requests. Counting traces in Jaeger and treating that as total requests will undercount the metrics. With uniform probabilistic sampling over a sufficiently large sample, you can estimate the population by scaling by the sampling probability; however, do not treat the result as an exact count for small time windows.

If a policy keeps error traces at a higher probability than successful traces, the stored trace set is biased toward errors. An error rate computed directly from kept traces will be higher than the true error rate. With a policy that keeps slow traces, the latency distribution in Jaeger is likewise skewed toward slow requests.

### Latency Distribution and SLOs

Probabilistic head-based sampling can yield a reasonably representative sample of the latency distribution if the sampling decision is independent of the request outcome and has no bias across services/operations. Even so, small samples may miss rare distribution tails like P99 or very infrequent errors.

Latency-based tail sampling intentionally keeps more slow traces. This data is very useful for investigating bottlenecks, but it is no longer a random sample of all traffic. Do not calculate overall P95/P99 from a purposefully selected set of traces and use it in place of official metrics/SLOs.

Use a metrics backend to compute request rates, error rates, and latency histograms for SLOs; use sampled traces to investigate specific root causes. If generating metrics from spans, understand the sampling policy and how the system adjusts counts before using them as accurate indicators.

### Service Relationships and Dependency Graph

The dependency graph in Jaeger is derived from collected client/server spans. If one service or operation has a lower sampling rate than others, some edges in the graph may appear less frequently or disappear. This does not necessarily mean the service is no longer being called.

If services along the same flow use incompatible policies, traces may be missing spans in certain branches. Parent-based sampling and context propagation help maintain a consistent decision across services. With operation-level remote sampling, verify actual operation names and the default policy so an important branch is not accidentally dropped.

### Error Traces and Rare Incidents

Head sampling can miss rare errors because the decision is made before the outcome is known. If an error occurs only in 1 out of 100,000 requests and the sampling rate is 1%, the error trace will likely not appear in Jaeger.

Tail sampling can keep error traces based on span status ERROR, but only when:

1. The SDK has sent the trace to the Collector.
2. Involved services have proper instrumentation and propagation.
3. Required spans reach the same tail sampler before the decision.
4. The policy checks the right error status or attributes.
5. Memory and `decision_wait` are sufficient so the processor does not evict the trace before processing.

Tail sampling cannot keep a trace that a head sampler already dropped in the application. If error prioritization via tail sampling is required, ensure services along the path send complete spans to the Collector.

### Cost and Capacity

Stored span volume depends on request count, sampling rate, average spans per trace, and average span size. Simple estimate:

\[
\text{spans/sec} \approx
\text{requests/sec} \times
\text{sampling rate} \times
\text{average spans/trace}
\]

For example, a system with 2,000 requests/second, a 5% sampling rate, and an average of 12 spans per trace:

\[
2,000 \times 0.05 \times 12 = 1,200
\]

The system will generate approximately 1,200 spans/second sent out if the above assumptions hold. This is an initial estimate; span size, retries, traffic bursts, and other pipelines will affect actual capacity.

Head sampling reduces span volume right at the application. Tail sampling still has to ingest spans before making a decision, so it saves storage without a corresponding reduction in upstream network and ingestion resources.

## Operations That Are Not Sampling

Several mechanisms can cause data to disappear without being a trace-level sampling decision:

| Mechanism | Behavior | Impact |
| --- | --- | --- |
| **Filter processor** | Drops spans or events based on conditions | Can leave traces missing spans and break parent-child relationships |
| **Attributes processor** | Modifies, deletes, or adds attributes | Changes span content; does not necessarily drop the trace |
| **Memory limiter** | Applies back-pressure or refuses data when Collector nears memory exhaustion | Data may be refused; monitor errors and retries |
| **Exporter queue/retry** | Temporarily holds and resends data on backend errors | Can cause delays; in-memory queues can be lost on restart |
| **Storage retention/TTL** | Deletes old data upon expiration | Previously stored traces may no longer be queryable after expiration |
| **Query filter/time range** | Returns only data matching search criteria | The trace may exist but not appear in current search results |

In particular, the Collector's Filter Processor can drop individual spans and create incomplete traces. If the goal is to select entire traces by error or latency, use a tail sampling policy instead of filtering individual spans without full trace context.

## Choosing a Sampling Location by Operational Goal

| Goal | Suitable Approach | Reason |
| --- | --- | --- |
| Reduce CPU, network, and storage right at the application | Head sampling | Decides before exporting spans |
| Manage uniform rates across many services | Jaeger remote sampling | Centralized policy; SDK fetches and applies at start of trace |
| Keep error or slow traces | Tail sampling | Can evaluate status, latency, and attributes after receiving spans |
| Maintain a target trace volume per service/operation | Adaptive sampling | Automatically adjusts probabilities based on observed traffic |
| Easy investigation in local/dev | Always-on sampling | Keeps all traces when traffic is small |
| Create a baseline sample while still prioritizing errors | Head sampling for baseline combined with tail sampling | Must ensure the head sampler does not prematurely drop traces the tail sampler needs to see |

A production strategy often starts with a head sampling rate suited to traffic and budget. For services needing centralized policies, Jaeger remote sampling can be used. If keeping error or slow traces is required, deploy tail sampling at the Collector gateway and ensure all spans of a trace are routed to the same instance.

No single sampling rate fits every service. Health check endpoints may need no tracing; payment or order processing flows may require higher rates; very high-traffic services may need rate limiting or adaptive sampling. Decide based on investigation requirements, SLOs, cost, and storage capacity.

## Sampling Verification Workflow in Jaeger v2

When traces do not appear or observed metrics change unexpectedly, check each decision point:

1. **Check the SDK/agent**: read the sampler setting, probability, remote sampling configuration, and logs when the policy server is unreachable.
2. **Check propagation**: verify `traceparent` and the sampled flag are propagated through gateways, HTTP/RPC, and message brokers; check that services use parent-based samplers properly.
3. **Check remote sampling**: verify Jaeger has the `remote_sampling` extension enabled, the strategy file is read, service/operation names match, and the SDK can reach the gRPC endpoint.
4. **Check the tail sampler**: inspect policies, `decision_wait`, `num_traces`, memory, prematurely evicted trace counts, and late-arriving spans.
5. **Check routing**: if running multiple tail samplers, verify all spans with the same trace ID reach the same instance.
6. **Check the post-sampling pipeline**: inspect filters, exporter queues, retries, storage errors, and backend health.
7. **Cross-check independent metrics**: compare request counts and error rates from the metrics backend against trace counts in Jaeger; do not use sampled trace counts as total requests.

### Three-Request Verification Exercise

In a test environment, set **OTEL_TRACES_SAMPLER=always_on** for applications along the trace path so every required span is sent to the Collector. Then generate three types of requests:

- A normal request with duration below the latency threshold.
- A request intentionally generating an error so the span has status ERROR.
- A request intentionally slow enough to exceed the tail sampling threshold.

With 100% head sampling, verify all three traces reach the Collector. Next, enable tail sampling to keep ERROR and threshold-exceeding latency traces while keeping a small percentage of normal traces. Verify error and slow traces appear in Jaeger; some normal traces may be dropped according to the baseline policy.

Next, try lowering head sampling in the SDK. When a trace is dropped upfront, the tail sampler will not receive that trace even if the policy keeps errors. This test proves that tail sampling can only select from the set of traces already sent to the Collector.

## Monitoring Sampling Quality

Sampling also needs to be observed as part of the pipeline. Monitor:

- Kept trace rate by service and operation.
- Spans exported by SDKs and received by Collectors.
- Traces dropped by the tail sampler, evicted prematurely, or arriving after a decision.
- Sampling evaluation latency and time traces spend in buffer.
- Memory usage and number of traces awaiting decisions.
- Queues, retries, and exporter errors after sampling.
- Discrepancies between request metrics and stored trace counts.

If the trace rate in Jaeger drops suddenly, distinguish between a recent sampling policy change and an exporter, collector, storage, or query failure. If the request rate is unchanged but the trace rate drops, inspect the sampler and remote policy before concluding the application is no longer generating traces.

## Best Practices

- Clearly identify where each pipeline's sampling decision occurs: SDK, remote sampling, or tail sampler.
- Use parent-based sampling and consistent propagation to prevent traces from fragmenting across services.
- Use head sampling when early load reduction is needed; use tail sampling when selection by final error or latency is needed.
- Remote sampling centralizes policy but does not change the head sampler's decision location.
- When using tail sampling, send all necessary spans to the same instance by trace ID; allocate sufficient memory and `decision_wait`.
- Do not combine low head sampling with an expectation that the tail sampler will recover traces already dropped at the SDK.
- Set an explicit default strategy in Jaeger remote sampling; do not rely on unexpected default rates.
- Use a metrics backend for request rate, error rate, and latency SLOs; use sampled traces for investigation.
- Assess sampling impact on the dependency graph, latency distribution, and error rates before comparing data across services.
- Distinguish sampling from filter processors, exporter failures, retention, and query filters.
- Monitor late-arriving spans, prematurely evicted traces, and storage errors to pinpoint where data is lost.

## References

- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Java – Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Collector – Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector – Agent to Gateway Deployment](https://opentelemetry.io/docs/collector/deploy/other/agent-to-gateway/)
