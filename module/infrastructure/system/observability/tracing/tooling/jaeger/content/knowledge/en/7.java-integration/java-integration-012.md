# Verifying Span Completion and Data Export on Application Shutdown

A span created inside a Java application is not guaranteed to appear immediately in Jaeger. With the OpenTelemetry Java SDK, ending a span only marks the operation complete and passes the span to a SpanProcessor. When an application uses BatchSpanProcessor, spans are typically queued and exported in batches later. When the JVM stops, the process must finish in-flight work, close open spans, flush pending data, and shut down the exporter before the operating system terminates the process.

If this lifecycle is ignored, the final traces right before an application stops may never reach Jaeger v2. A common symptom is traces appearing normally during long-running operation while losing tail data during container restarts, Kubernetes rollouts, or short-lived processes exiting right after a request. This lesson explains span lifecycle, how to flush/shut down the OpenTelemetry Java SDK, Spring and JVM integration, and how to verify export on shutdown.

## 1. Distinguishing Span End, Flush, and Shutdown

Three operations serve different purposes:

| Operation | Meaning | What Is Not Guaranteed |
|---|---|---|
| **span.end()** | Marks the span's operation complete; SpanProcessor receives the span for processing | Does not guarantee the span has been sent over the network or stored in Jaeger |
| **forceFlush()** | Requests SpanProcessors/exporters to push pending data out | Does not automatically end open spans; does not guarantee the backend has indexed it for immediate query |
| **shutdown()** | Terminates the SDK provider and its managed processors/exporters; BatchSpanProcessor attempts to export remaining data before stopping | Cannot guarantee data delivery if the process receives SIGKILL, loses power, times out, or the backend is unavailable |

With BatchSpanProcessor, **span.end()** normally enqueues the span. Background workers send batches on a schedule or when a batch reaches its threshold. Thus, the last request may complete while its spans remain in the queue when the JVM receives a stop signal.

The proper sequence is:

1. Stop accepting new work and wait for in-flight requests/jobs to finish.
2. Ensure all scopes are closed and all spans for that work have called **end()**.
3. Call **forceFlush()** if you need to actively verify queued data is pushed.
4. Call **shutdown()** on the provider owned by the application to close processors and exporters.
5. Exit the process only after completion or once a defined timeout expires.

Do not call **shutdown()** after every request. The provider and exporter are shared application resources; shut them down only once during application termination lifecycle.

## 2. Span Lifecycle in Java

A span must be ended across every execution path, including when operations throw exceptions. The standard pattern is creating the span, making it the current context within a Scope, and calling **span.end()** inside a **finally** block.

~~~java
Span span = tracer.spanBuilder("orders.create").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    reserveInventory();
    persistOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Closing a Scope and ending a span are separate steps. Scope restores the previous current context on the thread; **span.end()** marks the span finished. Never assume closing a Scope automatically ends the span. If **span.end()** is omitted, the span can remain open and never be exported by processors as a completed span.

When a parent span invokes child operations, keep the parent context active while creating child spans. Child spans should be started within the proper scope so parent-child relationships are recorded accurately. Do not end a parent span before child work finishes if you want the trace to reflect true timing and relationships.

### Spans in Asynchronous Processing

With executors, CompletableFuture, or callbacks, the execution thread may differ from the request-handling thread. Current context is not automatically transferred across all async boundaries. Capture context when submitting work and wrap Runnable/Callable with OpenTelemetry Context:

~~~java
Context captured = Context.current();

executor.submit(captured.wrap(() -> {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope scope = child.makeCurrent()) {
        reserveInventory();
    } catch (RuntimeException error) {
        child.recordException(error);
        child.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        child.end();
    }
}));
~~~

This snippet illustrates context propagation; exception handling and return types must fit the actual executor. If async work is still running when application shutdown starts, have an explicit mechanism to await or cancel tasks. Flushing the exporter cannot complete a span whose business code has not yet called **end()**.

## 3. Connecting the OpenTelemetry Java SDK to Jaeger v2 via OTLP

Jaeger v2 ingests traces via OTLP. With OTLP/gRPC, Java applications typically send to port 4317; with OTLP/HTTP, endpoints typically use port 4318 and the OTLP/HTTP traces path. In Docker Compose or Kubernetes, use a DNS/service name reachable from the application instead of localhost if Jaeger runs in a separate container or pod.

The example below manually constructs an SDK provider with BatchSpanProcessor and an OTLP/gRPC exporter:

~~~java
OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://localhost:4317")
    .build();

BatchSpanProcessor processor = BatchSpanProcessor.builder(exporter)
    .setScheduleDelay(500, TimeUnit.MILLISECONDS)
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .setExporterTimeout(5, TimeUnit.SECONDS)
    .build();

Resource resource = Resource.getDefault().merge(
    Resource.builder()
        .put("service.name", "orders-java")
        .put("deployment.environment.name", "local")
        .build()
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .addSpanProcessor(processor)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("orders-instrumentation");
~~~

Main imports belong to OpenTelemetry Java SDK and OTLP exporter packages, including io.opentelemetry.api.trace, io.opentelemetry.context, io.opentelemetry.sdk, io.opentelemetry.sdk.trace, io.opentelemetry.sdk.trace.export, and io.opentelemetry.exporter.otlp. Use the OpenTelemetry BOM to align SDK and exporter artifact versions.

The endpoint value in the example fits when Jaeger OTLP/gRPC is published on the same machine. If the application runs in another container, replace localhost with the Jaeger Service or container DNS. When using OTLP/HTTP, choose the matching HTTP exporter and proper HTTP traces endpoint; do not point a gRPC exporter at an HTTP port.

Service names should be stable per logical service, such as **orders-java**. Do not set service.name to pod names or process IDs because that fragments one service into many services in dependency queries.

### Batch Queues and Span Loss Risk

BatchSpanProcessor has a bounded queue. When span creation outpaces export for sustained periods, the queue can fill up and drop new spans. Parameters like max queue size, max export batch size, schedule delay, and exporter timeout affect memory, latency, and drain capability during shutdown.

| Parameter | Impact |
|---|---|
| Schedule delay | Maximum scheduled wait before the worker sends a batch; smaller values reduce latency but increase export frequency |
| Max queue size | Maximum spans that can wait; increasing requires more memory |
| Max export batch size | Maximum spans in one export call; must fit receiver/proxy limits |
| Exporter timeout | Timeout for a single export call; must balance against shutdown timeouts and network latency |

Do not increase queues indefinitely to solve shutdown issues. Large queues increase memory pressure and do not help if Jaeger or the network is down. Monitor SDK logs/metrics, exporter failures, queue pressure, and actual export durations.

## 4. Flushing and Shutting Down the SDK Provider in a Controlled Manner

The OpenTelemetry Java SDK exposes **forceFlush()** and **shutdown()** on SdkTracerProvider. Both return a CompletableResultCode, allowing bounded waiting and checking whether the operation succeeded or failed.

~~~java
static void stopTelemetry(SdkTracerProvider tracerProvider) {
    CompletableResultCode flushResult = tracerProvider.forceFlush();
    flushResult.join(8, TimeUnit.SECONDS);

    if (!flushResult.isSuccess()) {
        System.err.println("OpenTelemetry forceFlush did not complete successfully");
    }

    CompletableResultCode shutdownResult = tracerProvider.shutdown();
    shutdownResult.join(8, TimeUnit.SECONDS);

    if (!shutdownResult.isSuccess()) {
        System.err.println("OpenTelemetry shutdown did not complete successfully");
    }
}
~~~

This example illustrates a provider created and owned by the application. In real systems, use a logger and metrics instead of System.err, and align timeouts with the overall shutdown budget. **shutdown()** also instructs processors to stop and flush remaining data; calling **forceFlush()** beforehand is useful when you want to observe flush results separately or proactively push batches before closing the provider.

Always invoke shutdown even if forceFlush fails. If the backend is temporarily unavailable, shutdown may still fail to deliver everything, but local resources must still be released and the lifecycle closed cleanly. Log errors, the trace ID of the final request, and OTLP receiver status for investigation.

Do not call shutdown on a provider the application does not own. For example, if the OpenTelemetry Java Agent or a framework starter manages the SDK, lifecycle handling may already be built in. Creating a second provider or closing the agent-managed provider can cause duplicate exports, lost telemetry, or break other instrumentations. Establish clear SDK ownership before adding hooks.

## 5. Integrating with Spring and Application Lifecycle

In Spring applications, tie shutdown to the ApplicationContext lifecycle. If the application constructs SdkTracerProvider manually, a bean can manage the provider and close it when the context stops:

~~~java
@Component
public final class TelemetryLifecycle {
    private final SdkTracerProvider tracerProvider;

    public TelemetryLifecycle(SdkTracerProvider tracerProvider) {
        this.tracerProvider = tracerProvider;
    }

    @PreDestroy
    public void stop() {
        CompletableResultCode flush = tracerProvider.forceFlush();
        flush.join(8, TimeUnit.SECONDS);

        CompletableResultCode shutdown = tracerProvider.shutdown();
        shutdown.join(8, TimeUnit.SECONDS);
    }
}
~~~

This snippet applies only when the bean genuinely owns the provider and nothing else closes it. In apps using the Spring Boot OpenTelemetry starter or Java agent, follow the lifecycle documentation of that integration version; do not add a bean closing a shared SDK if the starter/agent already manages it.

With a Spring Boot server, enable graceful shutdown so the server stops accepting new connections and waits for in-flight requests within a bounded window:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

The timeout per shutdown phase should fit request draining and telemetry flushing. If a phase expires before the last request calls **span.end()**, the SDK cannot export that span. If the phase is too long, rollouts can stall and exceed Kubernetes limits.

Avoid calling SDK shutdown immediately on receiving a stop signal while the server is still serving requests. Let the framework finish draining first, then let the lifecycle bean flush/shut down the provider.

## 6. JVM Shutdown Hooks and Their Limitations

For plain Java applications without a framework lifecycle, register a shutdown hook to clean up the application-owned provider:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> stopTelemetry(tracerProvider), "otel-shutdown")
);
~~~

Shutdown hooks normally run when the JVM receives a catchable termination signal such as SIGTERM or when the app calls **System.exit()**. However, hooks do not run on SIGKILL, power loss, severe runtime crashes, or when a container is terminated right after its termination grace period expires.

Do not place lengthy business logic or unbounded waits inside a shutdown hook. Hooks must use explicit timeouts, avoid initiating new requests, avoid waiting on already closed thread pools, and not depend on services that may already be stopped. Closing the exporter should be one of the final steps after span-generating work has stopped.

If the application uses the Java agent, let the agent manage its own provider. Do not register a second hook to shut down the agent's SDK unless agent documentation explicitly confirms that API/lifecycle is supported.

## 7. Shutdown Order in Kubernetes

When a Pod is deleted or a Deployment rolls out, Kubernetes marks the Pod as terminating, runs lifecycle hooks if configured, and sends SIGTERM to container processes. After **terminationGracePeriodSeconds** elapses, containers can be killed via SIGKILL. Therefore, flush time must fit inside the total shutdown budget.

Deployment configuration example:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: example/orders:1.0.0
          command: ["java", "-jar", "/app/orders.jar"]
~~~

With Spring Boot, combine server graceful shutdown with matching lifecycle timeouts. The 60-second budget in the example is illustrative; measure request drain time, worker pool shutdown, forceFlush, and shutdown on real workloads. Total duration needs headroom before Kubernetes sends SIGKILL.

Desired sequence:

1. Pod enters termination and stops receiving new traffic via readiness/endpoint routing.
2. Server waits for in-flight requests to finish; each request closes its Scope and calls **span.end()**.
3. Application stops producers/workers or waits for background tasks per policy.
4. Telemetry lifecycle calls forceFlush if needed, then shuts down the provider/exporter.
5. JVM exits before the grace period expires.

If the container runs via a shell wrapper, ensure the shell forwards signals to the JVM, such as using **exec java -jar ...** in the script. Specifying the Java command directly as shown ensures the JVM receives SIGTERM cleanly. A shell process at PID 1 that fails to forward signals can prevent Java hooks from running as expected.

A **preStop** hook can be used for custom draining steps, but hook execution time counts toward the termination grace period. Do not add fixed sleeps without measurable justification; verify endpoint propagation delays and load balancer behavior first.

## 8. Aligning Timeouts Across Components

A configuration can fail even when every individual component works if timeouts are incompatible. For instance, if the exporter timeout is 10 seconds while Kubernetes gives the app only 5 seconds to stop, shutdown may be cut short before export completes.

Account for each interval:

| Interval | Question to Answer |
|---|---|
| Request drain | What is the maximum time an in-flight request takes to complete? |
| Background task drain | Are workers or scheduled tasks creating spans; how long should we wait? |
| Export timeout | How long is a single OTLP send allowed to wait? |
| Force flush | What is the total time allowed to push the queue? |
| SDK shutdown | How much additional time do processors/exporters need to stop? |
| Container grace period | How much time does Kubernetes allow before SIGKILL? |

Set finite forceFlush and shutdown timeouts fitting within the remaining grace window. Do not blindly sum all timeouts since some operations run sequentially or overlap; measure real timings in logs and leave buffer headroom. If the exporter performs long retries, consider tightening retry/timeout settings during shutdown or accepting a bounded data loss limit.

## 9. Verifying the Final Span Reached Jaeger

A lifecycle test should specify a trace ID and observable criteria:

1. Start Jaeger v2 with an OTLP receiver and confirm it listens on an endpoint reachable by the app.
2. Start the Java application with a fixed service.name.
3. Send a request creating a trace with a root span and at least one child span.
4. Ensure code ends spans via **end()** before the app stops.
5. Send SIGTERM or trigger a graceful Spring ApplicationContext stop.
6. Collect forceFlush/shutdown logs and CompletableResultCode outcomes.
7. Open the Jaeger UI or query by trace ID after the application has stopped.
8. Verify span count, parent-child relationships, timestamps, status, and attributes.

Run at least two distinct scenarios:

| Scenario | Stop Method | Outcome to Observe |
|---|---|---|
| Graceful | SIGTERM or lifecycle-clean ApplicationContext stop | Ended spans are flushed and queryable after the app stops |
| Abrupt | SIGKILL or killing process without letting hooks run | Queued spans may be lost; used as a control baseline to understand limits |

Do not use the abrupt scenario as a lifecycle success criterion. It demonstrates process limits when cleanup cannot run. During graceful tests, record the trace ID, request timestamp, SIGTERM timestamp, flush duration, shutdown duration, and when the trace becomes visible in Jaeger.

The Query UI may not show the trace instantaneously when SDK forceFlush returns because storage/indexing/querying introduce their own latency. Distinguish export completion from query readiness. If traces do not appear, check receiver/exporter logs and storage before concluding the shutdown hook failed to run.

## 10. Diagnosing Traces Lost on Application Shutdown

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Final request lacks spans | Span never called end() or exception skipped finally | Inspect span creation code and all exit branches |
| Spans ended but never reached Jaeger | Batch queue not flushed or exporter not shut down | Check lifecycle logs, forceFlush, and shutdown results |
| Only some spans lost under high load | Batch queue full, slow exporter, or receiver rejections | Check queue/drop metrics, exporter failures, and receiver errors |
| Traces lost during Kubernetes rollouts | Grace period too short; SIGKILL before flush finishes | Correlate Pod events, termination timing, and JVM logs |
| Hook never runs | SIGKILL, crash, or shell fails to forward SIGTERM | Check exit code, PID 1, container command, and signal handling |
| Child span detached from parent trace | Context not propagated across executor or callback | Check Context capture/wrap and scope handling |
| Trace has parent span but missing child spans | Async work unfinished when parent or SDK shuts down | Await task completion and end span in finally |
| Flush succeeds but UI shows no trace | Storage/index/query lag or wrong query time range | Search by trace ID, inspect receiver/storage logs, and widen time range |
| Shutdown timeout | Exporter waiting on backend or retries exceed budget | Measure export latency, timeouts, and grace period |

When investigating, record:

- Service name, trace ID, and span ID of the last request.
- Span start/end times and timestamp when the app received SIGTERM.
- BatchSpanProcessor queue/batch configuration and exporter endpoint.
- forceFlush/shutdown outcomes and duration of each step.
- JVM exit code, container termination reason, and Kubernetes grace period.
- Jaeger receiver, exporter/storage logs, and when the trace becomes queryable.

Do not simply increase termination grace period before identifying the bottleneck. If spans never ended, waiting longer does not help. If receiver/storage is unreachable, flushing may still fail after waiting longer. Distinguish span lifecycle bugs, exporter errors, and backend failures.

## 11. Implementation Checklist

Before deploying a Java service into environments with frequent rollouts/restarts, verify:

- All manual spans are ended in finally, even when exceptions occur.
- Scopes are closed explicitly and context is propagated properly across async tasks.
- BatchSpanProcessor has appropriate queue, batch size, schedule delay, and exporter timeout.
- OTLP endpoint targets Jaeger v2 with the right protocol, DNS, TLS, and port.
- The application has one clear owner for the SDK provider.
- The provider calls forceFlush when needed and shutdown once during lifecycle.
- Code does not shut down an SDK managed by the Java agent or framework if the app does not own it.
- Server stops accepting new traffic and drains in-flight requests/jobs before closing the exporter.
- JVM receives SIGTERM; shell wrappers forward signals if present.
- Kubernetes grace period exceeds total drain, flush, and shutdown durations plus headroom.
- Logs/metrics record export failures, flush timeouts, and shutdown outcomes.
- Graceful stop testing confirms the final trace is queryable in Jaeger.

## 12. Conclusion

For the final trace to appear in Jaeger v2, a Java application must complete both the span lifecycle and the exporter lifecycle. **span.end()** finishes the operation and queues the span for processing; **forceFlush()** pushes pending data; **shutdown()** closes the provider, processors, and exporters. These actions must occur after the server stops accepting new requests and active work finishes.

In Kubernetes, SIGTERM and the termination grace period dictate whether the application has enough time to drain, flush, and shut down. Manage the SDK strictly under its rightful owner, propagate context across asynchronous flows, configure bounded timeouts, and verify by trace ID after a graceful stop. Doing so cleanly separates unended spans, unsent batches, exporter failures, and data that reached the backend but is not yet queryable.
