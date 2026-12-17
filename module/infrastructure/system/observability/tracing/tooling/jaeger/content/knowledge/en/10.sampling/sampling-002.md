# Head Sampling at the OpenTelemetry SDK

Head sampling is the approach of deciding whether to keep or drop a trace right when the root span begins to be created. The OpenTelemetry SDK makes this decision before knowing the full duration, status, or outcome of the request. If the trace is selected, child spans can continue recording data and be exported over OTLP to Jaeger v2. If the trace is dropped, the SDK generally does not record or export spans belonging to that trace.

With Jaeger v2, head-based sampling resides primarily on the application or OpenTelemetry SDK/Java Agent side. Jaeger receives spans that have been exported to the OTLP receiver; Jaeger cannot recover spans that the SDK dropped before sending. Therefore, you must choose the sampler and sampling rate where traces are created, while ensuring services propagate trace context properly so the decision stays consistent across service boundaries.

## 1. When Does Head Sampling Run?

When an application starts an instrumented operation, the SDK creates the root span. The sampler is invoked at this exact moment to decide whether the span should be recorded and marked sampled. The decision is reflected in the context's trace flags and can be propagated to downstream services.

~~~text
Request arrives at application
        |
        v
Create root span
        |
        v
OpenTelemetry SDK invokes sampler
        |
        +---- DROP ----------------------> Do not record / do not export trace
        |
        +---- RECORD_AND_SAMPLE
                    |
                    v
              Record span and events
                    |
                    v
              Inject trace context
                    |
                    v
           Downstream services
                    |
                    v
                 OTLP
                    |
                    v
                Jaeger v2
~~~

Head sampling has these characteristics:

- The decision is made early, before the request finishes.
- The SDK can discard the majority of traces right inside the application, reducing data to serialize, transmit over the network, and store.
- Child spans need to inherit the parent's decision to avoid splitting a single trace into randomly sampled and dropped pieces.
- The sampler does not know in advance whether the request will be slow, fail, or exceed a latency threshold.

For example, if the root trace sampling rate is 10%, a selected trace continues carrying the sampled flag across services with proper context propagation. A dropped trace will not automatically reappear in Jaeger simply because a child span encounters an error.

## 2. Sampling Decisions and Trace Flags

An OpenTelemetry sampler returns a decision for a span when the span is created. In normal operation, the two most common outcomes are:

| Decision | Meaning | Observable Outcome |
| --- | --- | --- |
| **DROP** | Do not record span | Span is not exported to Jaeger |
| **RECORD_AND_SAMPLE** | Record span and mark sampled | Span is recorded and can be sent by SpanProcessor/exporter |

The OpenTelemetry SDK also defines the **RECORD_ONLY** decision for cases where spans must be recorded without setting the sampled flag. This is an advanced option; when using a custom sampler, check how the SDK and SpanProcessor handle this decision. For standard head sampling configurations, focus on distinguishing traces that are DROP from traces that are RECORD_AND_SAMPLE.

With W3C Trace Context, the **traceparent** field contains the trace ID, parent span ID, and trace flags. The lowest bit of trace flags represents sampled:

- **00**: sampled bit is not set.
- **01**: sampled bit is set.

Illustrative example:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
                                                           ^^
                                                           sampled
~~~

Trace flags are signals propagated in context, not proof that every backend has definitely stored the span. Exporters can fail, Collectors can filter data, or storage can reject writes. When investigating, check both the SDK sampling decision and subsequent OTLP stages.

## 3. Common Samplers in OpenTelemetry

The OpenTelemetry SDK provides basic samplers:

| Sampler | How It Works | Use Case |
| --- | --- | --- |
| **AlwaysOn** | Selects every root span | Local development or low-traffic testing |
| **AlwaysOff** | Drops every root span | Temporarily disabling tracing or testing configuration |
| **TraceIdRatioBased** | Selects root traces at a ratio based on trace ID | Limiting trace volume at a steady level |
| **ParentBased** | Decides based on the parent's sampling decision; uses a dedicated sampler for roots | Keeping decisions consistent across multiple services |

In most distributed systems, use **ParentBased** wrapping a root sampler. For example, **ParentBased(TraceIdRatioBased(0.10))** selects roughly 10% of new traces starting at the origin service, then preserves that decision for child spans that have a valid parent context.

**TraceIdRatioBased** uses the trace ID to make a deterministic selection. The same trace ID and ratio usually yield the same result, reducing the chance of independent services making different decisions when evaluating a root trace. The ratio is a target probability over a sufficiently large set of traces; actual trace counts over a short window can deviate noticeably.

Do not configure **TraceIdRatioBased** independently on every span without checking the parent. Otherwise, each service may decide on its own to keep or drop its spans, creating traces missing entire branches. **ParentBased** solves this by respecting the parent's sampled flag.

## 4. How Does ParentBased Keep Traces Consistent?

A distributed trace can span multiple processes. The first service typically creates the root span and makes the sampling decision. When context is injected into a request or message, downstream services extract the parent context and create child spans.

The ParentBased sampler typically applies these branches:

| Parent Context Type | Typical Decision |
| --- | --- |
| No parent (root span) | Invoke configured root sampler |
| Remote parent sampled | Sample child span |
| Remote parent not sampled | Do not sample child span |
| Local parent sampled | Sample child span |
| Local parent not sampled | Do not sample child span |

Example: the API service selects a trace and marks it sampled. Trace context is propagated via W3C **traceparent** to the checkout, inventory, and payment services. Downstream SDKs using ParentBased will continue recording spans for that trace even if each service has its own root sampler ratio. They do not independently re-sample spans that already have a parent.

Conversely, if the API drops the trace and sends an unsampled context, downstream services using ParentBased respect that decision. This is the desired behavior to maintain a consistent decision across a trace.

If propagation breaks, a downstream service may fail to recognize the parent and create a new root span. The downstream service's root sampler is then invoked independently. In Jaeger, the trace may split into two trace IDs or retain only part of the request flow. Therefore, sampling and context propagation must be configured together.

## 5. Configuring Head Sampling via Environment Variables

The OpenTelemetry SDK supports configuring samplers through standard environment variables:

| Variable | Meaning |
| --- | --- |
| **OTEL_TRACES_SAMPLER** | Sampler name |
| **OTEL_TRACES_SAMPLER_ARG** | Sampler argument, typically the ratio for TraceIdRatioBased |

Example configuring the Java Agent to select about 10% of root traces and preserve the parent's decision:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio \
OTEL_TRACES_SAMPLER_ARG=0.10 \
OTEL_SERVICE_NAME=checkout \
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

On Windows PowerShell:

~~~powershell
$env:OTEL_TRACES_SAMPLER = "parentbased_traceidratio"
$env:OTEL_TRACES_SAMPLER_ARG = "0.10"
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

The name **parentbased_traceidratio** combines ParentBased with TraceIdRatioBased for the root. The value **0.10** is a 10% ratio; the value must be between 0.0 and 1.0. A value of 0.0 drops all root traces, while 1.0 selects every root trace. When changing the rate, roll it out consistently with your environment policy and monitor actual traffic.

If using system properties instead of environment variables, the Java Agent supports corresponding property names with the **otel.** prefix. Example:

~~~bash
java \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -javaagent:opentelemetry-javaagent.jar \
  -jar checkout.jar
~~~

Do not confuse **OTEL_TRACES_SAMPLER_ARG** with a ratio applied to every span. With ParentBased, the ratio is used at the root; spans with a parent follow the parent's decision.

## 6. Configuring the Sampler Directly in the Java SDK

When an application manages the OpenTelemetry SDK itself, the sampler can be configured via the Java API. Example:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

public final class TelemetryConfig {
    public static SdkTracerProvider createTracerProvider() {
        Sampler sampler = Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        );

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .build();

        return SdkTracerProvider.builder()
            .setSampler(sampler)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();
    }
}
~~~

This snippet only illustrates the sampler and exporter setup. The application needs to register **SdkTracerProvider** with **OpenTelemetrySdk**, obtain tracers from that SDK, and shut down the provider when the process terminates to flush remaining batched data. If using the Java Agent or Spring Boot Starter that already manages the SDK, do not create an additional standalone provider just to set the sampler; configure the sampler through the mechanism supported by the agent/starter.

Several points to note:

- The sampler is bound to the TracerProvider at initialization; changing environment variables after the process starts will not automatically change the sampler.
- Do not instantiate a new TracerProvider per request.
- Within a single application, there should be one clear sampling configuration for shared tracers.
- If an application has multiple pipelines or multiple providers, understand that each provider can have its own sampler and exporter.

## 7. Choosing a Sampling Rate by Traffic and Budget

The sampling rate must be chosen based on request volume, average spans per trace, span size, and retention duration. Do not pick a number simply because it is common in another system.

A simple estimation formula:

\[
\text{Spans/day} =
\text{Requests/sec} \times 86\,400
\times \text{Average spans/trace}
\times \text{Sampling ratio}
\]

For example, a service receiving 100 requests/second, with an average of 8 spans per trace and a 10% sampling rate:

\[
100 \times 86\,400 \times 8 \times 0.10
= 6\,912\,000\ \text{spans/day}
\]

This is the estimated number of selected spans before accounting for retries, multi-service traces, attributes/events size, protocol overhead, processors, and retention. Use actual measurements from the SDK/Collector for capacity planning.

Factors to consider:

- **Incoming load:** requests or messages per second and peak spikes.
- **Trace size:** average number of spans, events, and attributes.
- **Storage budget:** capacity, retention period, indexes, and query costs.
- **Criticality:** payment, authentication, or critical data-processing services may need different observability policies than lower-risk services.
- **Environment:** development can often sample 100%; production needs a rate matching load and operational goals.
- **Consistency:** services must propagate parent context and apply ParentBased to avoid fragmented traces.

The sampling ratio does not guarantee exactly one-tenth of requests in every minute. It is a target probability over a trace set; when volume is small, actual rates can fluctuate. When evaluating, observe over a sufficiently long period and compare against actual request traffic.

## 8. Head Sampling Does Not Know Errors or Latency in Advance

A head sampler makes its decision when the span starts. At that point, the SDK does not know how long the request will take, what status it will end with, or whether an exception will occur. Therefore:

- Simple head sampling cannot be used to keep only traces with status ERROR.
- It cannot guarantee keeping traces slower than a latency threshold unknown at start time.
- A trace that is DROP at the SDK does not reach Jaeger or the Collector for later analysis.
- Increasing the sampling rate improves observability but also increases collection, transmission, and storage costs.

If the requirement is to keep error or slow traces, consider tail sampling at the OpenTelemetry Collector. In that case, the SDK must export enough traces to the Collector so the Collector can wait for required spans before deciding to keep or drop. If the head sampler has already DROP the trace in the application, the tail sampler has no data to recover.

Tail sampling also requires routing spans of the same trace to the same Collector instance or a tier with appropriate trace aggregation. If spans of the same trace are scattered across locations that do not share sampling state, the final decision may lack data. Head sampling and tail sampling solve different problems; choose based on budget and investigation requirements.

## 9. Verifying Sampling in Jaeger and the OTLP Pipeline

When changing samplers, verify across multiple layers:

1. Confirm **OTEL_TRACES_SAMPLER** and **OTEL_TRACES_SAMPLER_ARG** are present in the right process.
2. Send a sufficiently large set of requests to observe the trace appearance ratio.
3. Verify spans are exported to the Jaeger or Collector OTLP receiver.
4. Search for traces by service and time range in the Jaeger UI.
5. Compare application request counts with stored trace counts, factoring in the sampling rate.
6. If traces span multiple services, check that downstream spans share the same trace ID and a consistent sampled decision.

Do not rely solely on trace counts displayed in Jaeger to conclude the sampler is working properly. Data can be lost at the exporter, network, receiver, processor, or storage. Monitor SDK/Collector metrics, exporter logs, and accepted/refused/sent/failed span counts to distinguish intentional sampling from data transmission errors.

Example scenario: an API receives 10,000 requests with a configured 10% root ratio. Theoretically around 1,000 traces are selected. If only 600 traces appear in Jaeger, check which requests the SDK selected, whether the exporter sent them successfully, whether the Collector applies additional filtering or sampling, and whether storage is rejecting writes. Do not automatically raise the ratio to 20% before identifying the cause of the discrepancy.

## 10. Common Head Sampling Pitfalls

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| No traces in Jaeger | Sampler set to AlwaysOff or ratio is 0 | Check sampler and `arg` parameter |
| Only part of services appear in trace | Broken propagation or downstream not using ParentBased | Check W3C propagator and SDK config in each service |
| Error traces do not appear | Root trace dropped before error outcome is known | Increase ratio in a controlled way or consider tail sampling |
| Trace rate fluctuates sharply by minute | Small request count in measurement window | Measure over longer intervals and compare with request count |
| Sampling variable changed but behavior unchanged | Process not restarted or code-configured SDK overrides env vars | Check effective configuration and restart workload |
| Some traces have different trace IDs downstream | Parent context not extracted or new root span created | Check `traceparent` header across HTTP/message brokers |
| Jaeger has fewer traces than selected spans | Exporter error, Collector filter, storage error, or wrong query time range | Check logs and metrics at each OTLP stage |

When using the Java Agent, check startup logs to confirm the agent loaded the right configuration. When using the manual SDK, check where TracerProvider is created and confirm the actual sampler was passed to the builder. If a library configures another SDK on its own, identify which provider is creating spans before changing settings.

## 11. Hands-On Lab

Build a Java application with an HTTP endpoint and send traces via OTLP to Jaeger v2. Test the same set of requests with these configurations:

1. **AlwaysOn:** send 100 requests and observe all traces.
2. **AlwaysOff:** send 100 requests and verify traces are not exported from the SDK.
3. **ParentBased(TraceIdRatioBased(0.10)):** send a larger set of requests, estimate the selected trace ratio, and compare with the 10% target.
4. Create a downstream service receiving trace context from the first service. Verify child spans follow the parent's sampled flag.
5. Disable propagation downstream and send new requests. Observe the trace ID and sampling decision changing when downstream creates an independent root span.
6. Intentionally trigger a slow or error request. Confirm head sampling cannot foresee this outcome when deciding at the root span.
7. If a Collector supporting tail sampling is available, try sending traces with appropriate SDK sampling and compare how error/slow traces are retained versus head sampling.

Learners finish when they can explain when the sampler is invoked, distinguish DROP from RECORD_AND_SAMPLE, configure ParentBased with TraceIdRatioBased, read the sampled flag in trace context, estimate span volume by ratio, and identify why error traces may not appear in Jaeger.

## 12. References

- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): concepts of head sampling, parent-based, and trace ID ratio.
- [OpenTelemetry – Trace SDK sampling specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling): sampler decisions and span recording behavior.
- [OpenTelemetry – SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): OTEL_TRACES_SAMPLER and OTEL_TRACES_SAMPLER_ARG.
- [OpenTelemetry Java – Samplers](https://opentelemetry.io/docs/languages/java/sdk/#sampler): configuring samplers in the Java SDK.
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and trace flags.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): receiving OTLP traces and querying data in the Jaeger UI.
