# ParentBased and Parent Context Consistency

In a Java/Spring Boot system with multiple services, a request may traverse a gateway, `order-service`, `inventory-service`, and `payment-service`. Each service creates its own spans, but those spans must share the same Trace ID and the same sampling decision so the backend can display an end-to-end trace. If each service decides sampling independently, a trace may end up with only disconnected fragments: the first service is retained while downstream services are dropped, or a child service is exported without its parent span.

OpenTelemetry provides the **ParentBased sampler** to solve this problem. The sampler inspects the parent Context of the new span. If there is a valid parent, the parent span's sampled decision is usually inherited; if there is no parent, the root sampler decides whether to sample the new trace. This approach ensures all services honor the decision made at the start of the trace.

ParentBased is not an algorithm that picks a separate ratio for each child span. It is a coordination mechanism between the parent's decision and the root span sampling policy. Understanding the local/remote and sampled/unsampled parent branches, along with how the sampled flag is propagated over the network, is essential for configuring consistent sampling.

## What Does Sampling Decide?

When a span starts, the sampler receives information about the new span, the parent context, and initial attributes to make a decision. In the OpenTelemetry SDK, the decision typically falls into one of three categories:

| Decision | Does the span record data in-process? | Is it marked sampled and exported by the standard pipeline? |
|---|---|---|
| DROP | Does not record span | No |
| RECORD_ONLY | Records in-process | Not marked sampled; typically not exported as a sampled span |
| RECORD_AND_SAMPLE | Records span | Yes, span is marked sampled and eligible for processing by SpanProcessor/exporter |

Sampling usually occurs at span creation time. With head sampling in the SDK, if the sampler returns DROP, child spans inheriting the unsampled decision may not be recorded for export. Therefore, reducing data right at the SDK saves application and network resources, but also means the backend cannot analyze the discarded spans.

A multi-span trace should be treated as a single unit of observation. If services sample independently, data may miss the parent, miss intermediate steps, or retain only part of a request. ParentBased propagates the decision from the root to subsequent spans.

## ParentBased Operates by Parent Context

ParentBased classifies the parent into five cases:

1. No valid parent: use the root sampler.
2. Remote and sampled parent: use the remote-parent-sampled branch.
3. Remote and not sampled parent: use the remote-parent-not-sampled branch.
4. Local and sampled parent: use the local-parent-sampled branch.
5. Local and not sampled parent: use the local-parent-not-sampled branch.

A **remote parent** is a SpanContext extracted from an external carrier outside the process, such as HTTP headers or message metadata. A **local parent** is a span already existing in the current process and carried in Context. This distinction allows policies to handle externally arriving parents differently from parents created by the application itself.

With the default configuration, the four parent branches typically use:

| Case | Default Branch Sampler | Outcome |
|---|---|---|
| No parent | Configured root sampler | Root sampler decides |
| Remote parent sampled | AlwaysOn | Keep child span |
| Remote parent not sampled | AlwaysOff | Drop child span |
| Local parent sampled | AlwaysOn | Keep child span |
| Local parent not sampled | AlwaysOff | Drop child span |

Thus, if the parent was sampled, the child span continues to be sampled. If the parent was not sampled, the child span is also not sampled by default. The root sampler is only invoked when the new span has no valid parent.

~~~mermaid
flowchart TD
    A["Start creating span"] --> B{"Has valid parent?"}
    B -->|"No"| R["Root sampler"]
    B -->|"Yes"| C{"Remote parent?"}
    C -->|"Yes"| D{"Parent sampled?"}
    C -->|"No, local"| E{"Parent sampled?"}
    D -->|"Yes"| F["Remote parent sampled"]
    D -->|"No"| G["Remote parent not sampled"]
    E -->|"Yes"| H["Local parent sampled"]
    E -->|"No"| I["Local parent not sampled"]
    F --> J["Decision for child span"]
    G --> J
    H --> J
    I --> J
    R --> J
~~~

These default branches help maintain a single consistent decision across the entire trace. If you want to change behavior on a branch, there should be a clear operational reason and an understanding that doing so may produce incomplete traces.

## Root Sampler and Sampling Ratio

The root sampler is the policy applied when a new span has no valid parent. With ParentBased, you can choose a root sampler that always samples, never samples, or samples by Trace ID ratio.

Example using a 10% ratio for new traces:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(sampler)
    .build();
~~~

In this example:

- The root span of a new trace is evaluated by TraceIdRatioBased with a target ratio of 0.10.
- If the root is sampled, child spans inherit the sampled decision by default.
- If the root is not sampled, child spans are also not sampled by default.
- Child spans do not re-run the 10% ratio to decide independently.

TraceIdRatioBased uses the Trace ID to make a deterministic decision for the same ID. A 0.10 ratio is a target rate over a set of traces, not a guarantee that exactly one out of every ten requests is kept. Actual traffic, Trace ID generation, and ID distribution can cause the observed rate over a short window to differ from 10%.

Do not configure TraceIdRatioBased independently on each service if the goal is to keep traces intact. For instance, `order-service` might select a trace while `inventory-service` drops its corresponding span due to an independent decision. ParentBased solves this by applying the root sampler only where the trace starts and inheriting the decision at subsequent layers.

## Multi-Service Trace Example

Suppose a request starts in `order-service`, then calls `inventory-service` and `payment-service`:

~~~mermaid
flowchart LR
    A["order-service<br/>root span"] --> B["inventory-service<br/>child span"]
    B --> C["payment-service<br/>child span"]
~~~

If the root sampler chooses sampled:

- `order-service` creates a root span with the sampled flag.
- When calling `inventory-service`, the propagator sends the Trace ID and sampled flag in trace context.
- `inventory-service` extracts the remote parent and ParentBased selects the remote-parent-sampled branch.
- When `inventory-service` calls `payment-service`, the sampled decision continues to propagate.
- The backend receives sampled spans in the same trace.

If the root sampler chooses not sampled:

- `order-service` does not export the trace per the head sampling decision.
- Downstream services extract a parent with the sampled flag off.
- ParentBased defaults to the remote-parent-not-sampled branch and drops child spans.
- Services do not re-sample to produce fragmented trace pieces.

This is the desired behavior in most distributed systems: a trace is kept or dropped by a unified decision, rather than each service producing a random fragment.

## Sampled Flag Propagated via W3C Trace Context

When using W3C Trace Context, the `traceparent` header carries the Trace ID, Parent Span ID, and trace flags. The sampled bit in flags indicates whether the trace context is marked sampled. Example header format:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

In the example, flags `01` indicate the sampled bit is enabled. If flags are `00`, the sampled bit is disabled. This is metadata propagated between services so ParentBased can distinguish between a sampled remote parent and an unsampled remote parent.

On the sending side, the propagator injects trace context into HTTP headers or the appropriate carrier. On the receiving side, the propagator extracts context before creating the server span. Without proper extraction, the new span may not see the remote parent and will be treated as a root; the root sampler is then applied again and the trace can split.

`tracestate` can carry additional vendor-specific information, but you should not assume all backends or SDKs interpret custom fields identically. With W3C Trace Context, the sampled flag in `traceparent` is the standard signal for propagating sampling decisions across services.

## Configuring ParentBased in Java/Spring Boot

### Using the Java SDK

Applications that configure the SDK manually can set a ParentBased sampler on `SdkTracerProvider`:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(sampler)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();
~~~

This snippet illustrates only the sampler and tracer provider. In a real application, attach a SpanProcessor and exporter according to the service's telemetry architecture, and manage SDK shutdown when the application stops. If the Java Agent or Spring Boot starter already owns the SDK, do not create a second provider solely to set a sampler without verifying which instrumentation uses that provider.

### Using the Java Agent or Autoconfigure

With the Java Agent or OpenTelemetry Java autoconfigure supporting standard configuration properties, you can configure:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The sampler name `parentbased_traceidratio` specifies ParentBased with TraceIdRatioBased as the root sampler. The `0.10` argument applies to new traces without a valid parent. Child spans follow the parent's decision via default branches.

Corresponding system properties can be used if supported by the initialization mechanism:

~~~bash
-Dotel.traces.sampler=parentbased_traceidratio
-Dotel.traces.sampler.arg=0.10
~~~

Precedence between system properties and environment variables follows the autoconfigure mechanism of the version in use. If the application uses a starter with its own property binding, verify configuration names and how the starter initializes the SDK. Do not assume `application.yml`, the Java Agent, and a manual SDK builder share the same property system.

## Customizing the Four Parent Branches

ParentBased allows configuring separate behavior for local/remote sampled/unsampled parents. In the Java SDK, you can use the builder to customize the branches:

~~~java
Sampler sampler = Sampler.parentBasedBuilder(
        Sampler.traceIdRatioBased(0.10))
    .setRemoteParentSampled(Sampler.alwaysOn())
    .setRemoteParentNotSampled(Sampler.alwaysOff())
    .setLocalParentSampled(Sampler.alwaysOn())
    .setLocalParentNotSampled(Sampler.alwaysOff())
    .build();
~~~

This explicitly declares the default values to make the policy easy to read. In many applications, `Sampler.parentBased(rootSampler)` is sufficient. Only override individual branches when there is a specific requirement, such as a trust boundary or a forwarding rule agreed upon across teams.

For example, configuring `remote-parent-not-sampled` as `AlwaysOn` will cause the current service to record spans even though upstream marked the trace as unsampled. This can be useful in certain intentional forwarding policies, but it produces partial traces: the backend may see spans in downstream services without seeing the root or preceding spans. Similarly, setting `local-parent-sampled` to `AlwaysOff` will cut off part of a trace within the same process.

Do not change default branches just so "every service gets a span on every request." If you need to observe an independent operation, start a new trace with a clear business boundary; if you want to preserve an end-to-end trace across services, inherit the parent decision.

## How Are Local Parent and Remote Parent Different?

The local/remote distinction does not mean remote parents are more important than local parents. It describes where the SpanContext was created:

- **Local parent:** a parent span created within the same process and already present in Context. For example, a controller span calling a service span and then a database span.
- **Remote parent:** a SpanContext arriving from another process via propagation. For example, `inventory-service`'s server span receiving context from `order-service`'s client span.

If propagation is missing, a remote parent may go unrecognized. The server span then becomes a root from the SDK's perspective and uses the root sampler. Consequently, `inventory-service` may choose a different sampled status from `order-service`. Thus, ParentBased consistency depends on both the sampler and proper context injection/extraction.

When using the Java Agent or Spring Boot instrumentation, HTTP servers/clients are usually instrumented automatically. If creating manual instrumentation, ensure context is extracted before creating the server span and injected when sending outbound requests. Do not create an extra manual server span if the Agent already creates the boundary span for the same request.

## ParentBased and Head Sampling

ParentBased is commonly used as an SDK head sampler. The decision is made when the span starts, before knowing the overall trace outcome. The advantage is early data reduction and consistent decisions via parent context. The disadvantage is that the root sampler does not know whether the request will ultimately fail or be slow if those attributes only appear after the operation completes.

For example, 10% TraceIdRatioBased does not guarantee every error trace is kept. A failing request can fall into the 90% of dropped traces if the root decided not to sample before the error occurred.

If you need to keep traces based on final outcomes such as errors, high latency, or attributes appearing in a downstream span, consider tail sampling at the Collector. However, the Collector can only decide on the spans it receives. If SDK ParentBased already DROPped the trace and did not send those spans, the Collector has no data to re-select.

A tail sampling architecture typically configures the SDK to send the necessary spans to the Collector, after which the Collector buffers spans by Trace ID during a wait window and decides to keep or drop the entire trace. This increases network traffic, memory, routing requirements, and operational complexity. When using tail sampling, ensure spans with the same Trace ID reach the same tail sampler group and size queues/buffers for the load.

## ParentBased in Systems with Multiple Entry Points

A trace can start from multiple sources:

- HTTP requests entering a gateway.
- Message consumers receiving messages from a broker.
- Scheduled jobs triggering themselves.
- Batch jobs or background tasks created independently.

For HTTP or messages with a valid remote parent, ParentBased inherits the sampled decision from upstream. For scheduled jobs or batch jobs without a parent, the root sampler applies the policy for new traces. If a background task is submitted from a request and needs to continue that trace, you must capture and propagate Context in-process or via appropriate propagation metadata; otherwise, it may become a root and use the root sampler independently.

Do not use a separate root sampler per service to simulate entry points. Clearly identify which boundaries genuinely start a new trace, which boundaries continue an existing trace, and ensure Context is propagated across both async execution and network protocols.

## Testing Parent Consistency

ParentBased tests should cover the root and all four parent branches:

| Case | Input Context | Expectation with Default Configuration |
|---|---|---|
| Root | No valid parent | Follows root sampler |
| Remote sampled | Remote SpanContext with sampled flag | New span sampled |
| Remote not sampled | Remote SpanContext without sampled flag | New span not sampled |
| Local sampled | In-process parent span is sampled | New span sampled |
| Local not sampled | In-process parent span is not sampled | New span not sampled |

In addition to sampler unit tests, run integration tests across two services or a test harness simulating inject/extract:

1. Create a root span in service A with a root sampler that makes a deterministic decision.
2. Inject Context into a carrier using the propagator.
3. Extract the carrier on service B's side.
4. Create a new span under the extracted Context.
5. Verify the Trace ID, parent span ID, and sampled flag of the child span.
6. Repeat with both sampled root and unsampled root.

For ratio testing, use a sampler or chosen Trace IDs to produce both sampled and unsampled cases. Do not send just a few requests and conclude a 10% ratio is wrong; the ratio is a statistical target, not an evenly spaced schedule per request.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| First service has trace but downstream service has no spans | Parent sampled flag is off, exporter did not send, or server failed to extract context properly | Check `traceparent`, propagator, and ParentBased branches |
| Downstream service has spans but root span is missing | Downstream did not receive parent or `remote-parent-not-sampled` branch was overridden | Check inject/extract and branch configuration |
| Each service keeps a different ratio of traces | Services use independent root samplers or propagation is broken | Use ParentBased and verify Context across every hop |
| Error trace does not appear | Head sampler already DROPped before request failed | Consider tail sampling and send required data to the Collector |
| Background task becomes a new trace unexpectedly | Context was not propagated across executor or message metadata | Capture Context or propagate trace context across the task boundary |
| Increasing root ratio does not change child span ratio as expected | ParentBased only uses the root sampler when there is no parent | Evaluate root spans and sampled flags; do not recalculate ratio per child |

## Checklist for Configuring ParentBased in Production

- Identify clearly where traces start and where existing traces are merely continued.
- Choose a root sampler aligned with traffic, cost, and investigatability goals.
- Use ParentBased so child spans inherit the parent's decision.
- Understand and document policies for `local-parent-sampled`, `local-parent-not-sampled`, `remote-parent-sampled`, and `remote-parent-not-sampled`.
- Do not override parent branches just to create unintended partial traces.
- Ensure propagators inject/extract W3C Trace Context or the agreed format.
- Verify the sampled flag through gateways, service meshes, HTTP clients/servers, and message brokers.
- Verify whether the Java Agent, Spring Boot starter, or SDK builder actually owns the running sampler.
- Distinguish SDK head sampling from Collector tail sampling.
- If using tail sampling, ensure the Collector receives the necessary spans and the same trace is routed consistently.
- Test sampled/unsampled roots as well as both local and remote parent branches.
- Monitor sampled rates, dropped spans, OTLP traffic, and traces with missing segments.

ParentBased helps Java/Spring Boot services honor the sampling decision made at the parent. The root sampler decides new traces; spans with a valid parent follow the corresponding local or remote branch and inherit the sampled flag by default. This reduces the risk of each service exporting only a fragment of a trace. Such consistency works only when Context is propagated accurately across executors and networks, so sampler, propagator, and instrumentation must be verified as a unified chain.
