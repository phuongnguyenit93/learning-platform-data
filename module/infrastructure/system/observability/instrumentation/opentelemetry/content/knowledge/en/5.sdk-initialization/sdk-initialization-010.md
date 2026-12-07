# Flushing Pending Data (forceFlush), Shutdown, and Stop Sequence

The OpenTelemetry SDK typically buffers telemetry before sending it out. This reduces network calls and processing overhead, but creates a window between when an application records a span, metric, or log and when the exporter actually ships the data. If the process stops during that window, some telemetry may not yet have been sent.

Two key operations control telemetry lifecycle: **forceFlush** and **shutdown**. `forceFlush` asks the SDK to push currently pending data while remaining operational. `shutdown` terminates the provider lifecycle, processes remaining data, and releases resources. To stop an application safely, coordinate these operations with stopping incoming requests, finishing active work, and closing components in the right order.

## 1. Why Does Telemetry Need to Be Flushed?

OpenTelemetry components generally do not send each record immediately when created by the application:

- **BatchSpanProcessor** queues finished spans and exports them in batches.
- **PeriodicMetricReader** collects and exports metrics on a periodic interval.
- **BatchLogRecordProcessor** batches log records before sending.
- **OTLP exporter** handles transmitting data to the Collector or configured endpoint.

For example, a request may finish and complete its span, yet that span still sits inside `BatchSpanProcessor`'s queue. If the JVM exits before the next export cycle, the span may never reach the Collector.

Similarly, a metric may be waiting for `PeriodicMetricReader`'s next tick, and a log record may still be buffered in its batch processor. Consequently, the application needs a mechanism to actively push data at critical boundaries, especially prior to process termination.

### 1.1. Buffers Improve Performance but Are Bounded

Batching lowers overhead by grouping many records into one export call. However, buffers have finite capacity. When telemetry generation outpaces export throughput, queues can fill and new records may be dropped according to processor policy.

Flushing cannot recover records that were already dropped earlier. It only instructs components to process data currently waiting in buffers. Therefore, beyond flushing when needed, monitor export errors, queue state, Collector latency, and backend ingestion capacity.

### 1.2. The Three Signals Have Different Export Cadences

| Signal | Common Component | Behavior |
|---|---|---|
| Traces | BatchSpanProcessor | Buffers finished spans and exports in batches |
| Metrics | PeriodicMetricReader | Collects and exports on a periodic interval |
| Logs | BatchLogRecordProcessor | Buffers log records and exports in batches |

A flush call acts only on the corresponding provider or reader. Flushing the tracer provider alone does not guarantee metrics and logs are flushed. Applications managing multiple providers must coordinate all three signals.

## 2. Distinguishing forceFlush and shutdown

These two operations serve distinct purposes and cannot be substituted arbitrarily for each other.

| Criterion | forceFlush() | shutdown() |
|---|---|---|
| Purpose | Pushes pending data at the time of the call | Terminates the SDK/provider lifecycle |
| Does the SDK keep running afterward? | Yes | Providers should no longer be used |
| Where used? | Work boundaries needing flush confirmation, checkpoints, or before a handoff | When the application is preparing to terminate |
| Can it be called repeatedly? | Can be called when needed, though not too frequently | Should be treated as a one-time lifecycle termination call |
| Effect | Asks processors/readers/exporters to process pending data | Flushes remaining data and closes processors, readers, and exporters |

### 2.1. forceFlush: Pushing Data While Keeping the SDK Active

`forceFlush()` asks SDK components to push buffered data. Once finished, the application can continue creating spans, metrics, and logs.

Cases where proactive flushing may be needed:

- An important background job finishes and needs telemetry shipped before changing state.
- A short-lived process is about to exit after completing a batch of work.
- An integration test needs to wait for data to reach a test exporter.
- A maintenance phase needs pending data pushed before advancing to the next step.

Do not call `forceFlush()` on every request. Flushing often blocks waiting on export work and generates extra network load, raising latency or causing contention if many threads invoke it concurrently. For continuous request-serving applications, let batch processors and metric readers run on their normal schedules.

### 2.2. shutdown: Closing the Provider Lifecycle

`shutdown()` is called once the application has stopped generating new telemetry and wants to close the providers. The SDK instructs processors, readers, and exporters to finish processing remaining data to the extent possible, then frees resources.

After `shutdown()`, do not keep using that provider to create telemetry. Late spans or logs may not be recorded; closed exporters and background workers are also no longer ready to transmit data.

When an application manages its own SDK, keep references to the providers so shutdown can be called. If the Java agent or a Spring Boot starter manages the SDK lifecycle, rely on the lifecycle mechanism provided by that integration; never build an extra global provider just to call shutdown.

### 2.3. Shutdown Already Includes Completing Pending Data

In the OpenTelemetry Java SDK, provider shutdown coordinates stopping underlying components and completing pending data before closing them. Thus, during normal application termination, calling `shutdown()` on providers is the primary closing step.

You can call `forceFlush()` before `shutdown()` if you need an explicit checkpoint or want to inspect the flush result prior to closing. Without that requirement, calling both back to back usually prolongs shutdown time with little added benefit because `shutdown()` already performs final completion work.

## 3. Java API for forceFlush and shutdown

OpenTelemetry Java SDK providers expose flush and shutdown methods. Results are represented by `CompletableResultCode`, enabling the application to wait on asynchronous completion and inspect outcomes.

Common providers:

- **SdkTracerProvider** for traces.
- **SdkMeterProvider** for metrics.
- **SdkLoggerProvider** for logs.

Example illustrating a method flushing all three providers:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

import java.util.concurrent.TimeUnit;

public final class TelemetryFlush {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;

    public TelemetryFlush(
        SdkTracerProvider tracerProvider,
        SdkMeterProvider meterProvider,
        SdkLoggerProvider loggerProvider
    ) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
    }

    public void forceFlush() {
        flush("traces", tracerProvider.forceFlush());
        flush("metrics", meterProvider.forceFlush());
        flush("logs", loggerProvider.forceFlush());
    }

    private void flush(String signal, CompletableResultCode result) {
        result.join(5, TimeUnit.SECONDS);

        if (!result.isDone()) {
            System.err.println("Timed out flushing " + signal);
        } else if (!result.isSuccess()) {
            System.err.println("Failed to flush " + signal);
        }
    }
}
~~~

Each call waits up to 5 seconds in this example. In real systems, choose timeouts suited to export duration, queue size, and task time budgets. This example waits sequentially per signal, so total maximum wait time can exceed a single timeout.

`CompletableResultCode` success does not guarantee data has been durably persisted in the final storage backend. A successful result means the pipeline operation completed per the contracts of the components involved; Collector reception, processing, and backend storage still depend on downstream steps.

### 3.1. Checking Results Instead of Fire-and-Forget Flushing

When awaiting `CompletableResultCode`, distinguish three outcomes:

- **Completed successfully:** the operation finished and reported success.
- **Completed with failure:** a component reported an error while processing or exporting.
- **Timed out:** the operation did not complete within the configured budget.

Do not ignore result statuses in critical processes. Record failures using a logging channel that remains active and observable during shutdown. If a logging bridge already uses the OTel Logs SDK that is currently closing, final shutdown error messages might not be exported through that provider.

### 3.2. Avoid Overly Short or Infinite Timeouts

Too short a timeout causes the application to exit before exporters have a chance to finish. An infinite timeout can hang the process when the Collector is unreachable or the backend responds slowly.

Base your time budget on:

- Number of pending spans, metric data points, and log records.
- Batch size and queue limits.
- OTLP exporter timeouts.
- Network latency and Collector capacity.
- Maximum termination time allowed by the deployment platform.

When the overall deadline is nearly exhausted, do not keep giving each provider a fresh full timeout. Use an overall deadline and allocate remaining time across operations.

## 4. Controlled Shutdown of Providers

When an application configures its own SDK, designate one component that owns the providers and is responsible for closing them. This component should be created alongside the SDK and invoked only once telemetry producers have stopped.

Example:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

import java.util.concurrent.TimeUnit;

public final class TelemetryLifecycle {
    private final SdkTracerProvider tracerProvider;
    private final SdkMeterProvider meterProvider;
    private final SdkLoggerProvider loggerProvider;

    public TelemetryLifecycle(
        SdkTracerProvider tracerProvider,
        SdkMeterProvider meterProvider,
        SdkLoggerProvider loggerProvider
    ) {
        this.tracerProvider = tracerProvider;
        this.meterProvider = meterProvider;
        this.loggerProvider = loggerProvider;
    }

    public void shutdown() {
        CompletableResultCode traces = tracerProvider.shutdown();
        CompletableResultCode metrics = meterProvider.shutdown();
        CompletableResultCode logs = loggerProvider.shutdown();

        await("traces", traces);
        await("metrics", metrics);
        await("logs", logs);
    }

    private void await(String signal, CompletableResultCode result) {
        result.join(5, TimeUnit.SECONDS);

        if (!result.isDone()) {
            System.err.println("Timed out shutting down " + signal);
        } else if (!result.isSuccess()) {
            System.err.println("Failed to shut down " + signal);
        }
    }
}
~~~

This example initiates `shutdown()` on all three providers before awaiting each result. That lets shutdown operations start nearly concurrently while still bounding waits per result. In real applications, enforce a shared overall deadline so you do not exceed the platform's allowed stop time.

Do not call `shutdown()` from individual requests or from multiple beans sharing ownership of one provider. Designate a single lifecycle owner to prevent closing providers while other threads are still recording telemetry.

## 5. Safe Application Stop Sequence

Stopping telemetry is part of application graceful shutdown. Closing the SDK too early means in-flight requests or background tasks may emit spans and logs after exporters have already closed. Waiting too long risks the platform forcefully killing the process before flushing finishes.

A sensible stop sequence follows these steps:

~~~text
Receive termination signal
       |
       v
Mark instance not ready for new traffic
       |
       v
Stop accepting new requests and messages
       |
       v
Wait for in-flight requests and background tasks to finish
       |
       v
Write final logs and end active spans
       |
       v
Shut down tracer, meter, and logger providers
       |
       v
Await completion within shutdown deadline
       |
       v
Exit process
~~~

### 5.1. Stop Accepting New Work First

Upon receiving a termination signal, remove the instance from traffic distribution. In Kubernetes, readiness probes or equivalent orchestration controls stop routing new requests to the pod. The web server should also enter graceful shutdown to reject new connections per policy while draining active requests.

For message consumers, stop receiving new messages or pause polling before closing telemetry providers. If a consumer keeps processing messages after SDK shutdown, spans and logs for those messages can be lost.

### 5.2. Wait for Active Requests and Tasks

After stopping new work, wait for in-flight requests to finish within time limits. Also stop schedulers, worker pools, consumers, and asynchronous tasks according to the application's dependency order.

Background workers must have explicit stop or drain mechanisms. If a worker keeps running after providers close, creating new spans or exporting metrics may fail or have no effect.

Do not prematurely end spans of running requests just to flush quickly. Let work complete according to graceful shutdown policy; if the deadline expires, note that some work and telemetry may remain incomplete.

### 5.3. End Spans and Write Final Logs

Before shutting down providers, operations that have started must end their spans. Final logs regarding shutdown status, drained request counts, or shutdown errors should be written while the logging pipeline is still open.

If a log bridge connects SLF4J/Logback to the OTel Logs SDK, closing the logger provider too early can prevent subsequent logs from being exported. Therefore, shut down providers only after components capable of emitting logs have finished their work.

### 5.4. Shut Down Providers and Exporters

Once the application no longer creates new telemetry, invoke shutdown on the providers owned by the application. The SDK coordinates shutting down underlying processors, metric readers, and exporters.

When providers share exporters or components are managed by another SDK, clarify ownership to avoid closing the same resource twice. Do not close an exporter separately if a provider or processor already owns and manages that exporter's lifecycle.

### 5.5. Set an Appropriate Shutdown Deadline

Total time to drain requests, stop workers, flush telemetry, and exit the application must remain shorter than the platform's termination grace period.

For instance, if the platform grants 45 seconds before force-killing, the application can budget one portion for request draining, one for workers, and the remainder for telemetry shutdown. This is purely a planning example; actual numbers must reflect request durations, telemetry volume, and deployment settings.

## 6. Integrating with Spring Boot

Spring Boot supports graceful shutdown for embedded web servers. You can enable it and set timeouts per shutdown phase:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

This configuration instructs the server to stop accepting new requests gracefully and bounds the wait time per lifecycle phase. It is not a total guarantee for the entire process; other phases and SDK closing hooks must still fit inside the platform's termination grace period.

With a self-created SDK, manage providers through a Spring bean and close them when `ApplicationContext` terminates. Illustrative example:

~~~java
import jakarta.annotation.PreDestroy;

public class TelemetryShutdownBean {
    private final TelemetryLifecycle telemetryLifecycle;

    public TelemetryShutdownBean(TelemetryLifecycle telemetryLifecycle) {
        this.telemetryLifecycle = telemetryLifecycle;
    }

    @PreDestroy
    public void closeTelemetry() {
        telemetryLifecycle.shutdown();
    }
}
~~~

This example uses `jakarta.annotation.PreDestroy`, suitable for Spring Boot 3. For Spring Boot 2 applications still on the Java EE namespace, import `javax.annotation.PreDestroy` and ensure the annotation dependency is on the classpath.

Ensure components generating telemetry stop before this bean closes providers. In applications with schedulers, consumers, or dedicated workers, establish explicit lifecycle dependencies so workers drain first. Do not rely on arbitrary bean ordering to guarantee telemetry flushes.

If using the Java agent or a starter managing the SDK, do not add a `TelemetryShutdownBean` to close a provider the application does not own. Let the integration managing the SDK perform shutdown. Adding a separate provider creates two telemetry pipelines and fragments data.

## 7. Cases Where Data Can Still Be Lost

Flushing and shutting down reduce the risk of losing telemetry, but cannot guarantee final storage delivery in every case.

| Scenario | Why Data Can Be Lost | Risk Mitigation |
|---|---|---|
| JVM is forcefully killed | Shutdown hooks and lifecycle callbacks cannot run | Use SIGTERM, graceful shutdown, and an adequate termination grace period |
| Batch queue is already full | Records may have been dropped prior to flush | Monitor queues, scale export capacity, and tune batching carefully |
| Collector is unreachable | Exporters fail to deliver data | Check retries, timeouts, queues, and Collector health |
| Backend rejects or slows down | Data is not accepted or stored successfully | Monitor exporter errors and backend ingestion |
| Shutdown timeout is too short | Providers do not finish exporting before exit | Allocate an adequate shutdown deadline |
| Providers close too early | Requests or workers still generate telemetry after shutdown | Drain all producers before closing the SDK |
| Logs emitted after logger provider closes | Logging bridge no longer has an active pipeline | Emit final logs before shutting down the logger provider |

A successful shutdown on the application side is not absolute proof that data was persisted durably in the backend. When high reliability is required, monitor export outcomes, Collector queues, and backend ingestion health together.

## 8. Testing Flush and Shutdown

Test the telemetry lifecycle with a test exporter or test Collector to verify data ships on schedule.

A test can perform these steps:

1. Initialize the SDK with a test exporter.
2. Create and end a span.
3. Record a metric measurement.
4. Emit a log record if the Logs SDK is enabled.
5. Call `forceFlush()` on the providers.
6. Assert the test exporter received the expected data.
7. Call `shutdown()` and verify components terminated.
8. Verify the application does not keep using closed providers.

Additional scenarios worth testing:

- Exporter responds slower than the timeout.
- Collector is unavailable when shutdown starts.
- Queue holds more data than a single batch.
- Requests are in flight when the server receives a stop signal.
- Asynchronous workers remain active while `ApplicationContext` closes.
- One provider fails to flush, yet the remaining providers still shut down cleanly.

Do not merely assert that the shutdown method was called. Verify data reaching the exporter, completion status, timeout enforcement, and error-handling behavior.

## 9. Operational Principles

- Use batching and periodic export during normal operation; call `forceFlush` only at intentional boundaries.
- Never call `forceFlush` on every request or on latency-sensitive execution paths.
- Use `shutdown` to terminate the provider lifecycle and handle remaining pending telemetry.
- Shut down only after requests, workers, and consumers have stopped emitting telemetry.
- Await asynchronous completion with a bounded deadline.
- Log timeouts and export errors via an active logging channel.
- Ensure a single component owns the lifecycle of each provider and exporter.
- Do not manually close an SDK managed by the Java agent or starter.
- Set the application's graceful shutdown timeout shorter than the platform's termination grace period.
- Test normal shutdown, failing exporters, and termination while work is active.

## 10. Pre-Production Checklist

- [ ] Identified which provider owns traces, metrics, and logs.
- [ ] Identified matching batch processors, metric readers, and exporters.
- [ ] Understood that `forceFlush()` only pushes pending data while the SDK keeps running.
- [ ] Understood that `shutdown()` terminates the provider lifecycle.
- [ ] `forceFlush` is not called per request.
- [ ] Flush and shutdown timeouts are chosen from realistic budgets.
- [ ] Process exists to stop receiving traffic and drain active requests.
- [ ] Schedulers, consumers, and workers stop before closing providers.
- [ ] Final logs are written before shutting down the logger provider.
- [ ] Spring Boot graceful shutdown and termination grace period are properly aligned.
- [ ] Tested slow exporters, disconnected Collectors, and shutdown timeouts.
- [ ] Verified in tests that traces, metrics, and logs actually reach the exporter.

## Conclusion

`forceFlush()` pushes pending telemetry while keeping the SDK operational; `shutdown()` closes the provider lifecycle and processes remaining data before releasing resources. When stopping a Java/Spring Boot application, stop accepting new work, wait for requests and workers to finish, emit final logs, and then shut down providers within a bounded deadline. This sequence minimizes dropped data and prevents closing exporters while the application is still producing telemetry.
