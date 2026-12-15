# Correlating Request ID, Trace ID, and Task Name Instead of Depending on the Carrier

In Java 21 applications, especially when using virtual threads, you should not use the carrier thread as the primary identifier to link logs belonging to the same request. A virtual thread can be mounted and unmounted on different carriers throughout its lifecycle; the carrier is a JVM scheduling detail, not the identity of a request or business task.

Record meaningful application-level identifiers such as `requestId`, `traceId`, `spanId`, and `taskName` in logs, traces, and work contexts. Thread name, thread ID, and virtual/platform status remain useful for diagnostics, but should only serve as supplementary metadata. This approach is also beneficial with platform thread pools, where a worker thread can process many different requests over time.

## 1. Distinguishing the identifiers

The following fields answer different questions:

| Field | Scope and purpose | Should it be used as primary correlation? |
| --- | --- | --- |
| `requestId` | Identifies a request or business unit within the system's scope. May be generated at ingress or received from a gateway after authentication/validation. | Yes, to find logs for the same request. |
| `traceId` | Identifies the entire distributed trace, which may span multiple services and multiple processes. | Yes, to link spans within the same distributed processing flow. |
| `spanId` | Identifies a specific operation/span inside a trace; child spans have a parent span ID. | Yes, to identify the operation emitting the log. |
| `taskName` | Business name or execution step, such as `load-customer`, `authorize-payment`, `write-response`. | Yes, to understand which step a log belongs to; does not replace a unique ID. |
| `threadName` | JVM thread name, often useful when inspecting logs or thread dumps. | Supplementary for diagnostics only. |
| `threadId` | ID of the `Thread` object in the JVM. | Supplementary only; does not represent a request or trace. |
| Carrier thread | Platform thread temporarily executing a virtual thread. | Do not use as a request/task identifier. |

One request can spawn multiple tasks and spans. Multiple requests can also run sequentially on the same platform worker. A trace can pass through multiple services, each with its own internal request ID. Therefore, do not conflate these fields with one another.

## 2. Why isn't the carrier a stable identifier?

A virtual thread is a thread managed by the JVM. When a virtual thread performs a compatible blocking operation, the JVM can unmount it from its carrier so the carrier can handle other work. When the virtual thread resumes execution, the JVM can mount it onto a different carrier.

```text
Request R-42 / Virtual thread V-17
       |
       +-- processes step A on carrier C-3
       |
       +-- blocking I/O: virtual thread unmounts
       |
       +-- continues step B on carrier C-8
       |
       +-- processes step C on carrier C-3 or another carrier
```

This is a conceptual diagram; carrier selection is decided by the JVM. The same request and virtual thread can appear on different carriers. Conversely, a single carrier can sequentially execute many virtual threads.

If logs only record the carrier's name or ID, lines from the same request may be split across multiple groups, while different requests may be mixed into the same carrier group. Use `requestId`/`traceId` for correlation; record `threadName`, `threadId`, and `Thread.currentThread().isVirtual()` as secondary diagnostic information.

## 3. Creating a context with application-level identifiers

A simple approach is to group the needed context into an immutable data type and pass it through calls and tasks:

```java
record CorrelationContext(
        String requestId,
        String traceId,
        String spanId,
        String taskName
) {
    CorrelationContext forTask(String nextTaskName, String nextSpanId) {
        return new CorrelationContext(
                requestId,
                traceId,
                nextSpanId,
                nextTaskName
        );
    }
}
```

`requestId` stays constant within the request scope. `traceId` stays constant within the same trace. When starting a child operation/span, the tracing system creates a new `spanId` and the task context is updated accordingly. `taskName` describes the operation being performed.

Do not generate a new `spanId` using just an arbitrary string if you are using OpenTelemetry or a tracing SDK. Let the tracing SDK manage parent-child relationships, sampling, and propagation; the record above illustrates the context structure that can be written to logs.

## 4. Logging with correlation fields and thread metadata

In Java 21, `System.Logger` can be used to illustrate logging context fields alongside thread metadata. Production applications typically use a logging framework that supports structured logging to store them as separate fields rather than concatenating them into a hard-to-query string.

```java
public final class CorrelatedLogging {
    private static final System.Logger LOGGER =
            System.getLogger(CorrelatedLogging.class.getName());

    private CorrelatedLogging() {}

    static void info(CorrelationContext context, String message) {
        Thread thread = Thread.currentThread();

        LOGGER.log(
                System.Logger.Level.INFO,
                "requestId={0} traceId={1} spanId={2} task={3} "
                        + "threadName={4} threadId={5} virtual={6} message={7}",
                context.requestId(),
                context.traceId(),
                context.spanId(),
                context.taskName(),
                thread.getName(),
                thread.threadId(),
                thread.isVirtual(),
                message
        );
    }
}
```

Example output:

```text
INFO requestId=req-42 traceId=4bf92f3577b34da6a3ce929d0e0e4736 \
spanId=00f067aa0ba902b7 task=load-customer \
threadName=request-vt-17 threadId=91 virtual=true message=customer loaded
```

In Java 21, `Thread.threadId()` is the current API for retrieving a thread ID; `Thread.getId()` is deprecated. `Thread.isVirtual()` indicates whether the current thread is a virtual thread. Both values are useful for runtime analysis, but should not be used in place of a request ID or trace ID.

## 5. Naming tasks and virtual threads

A task name should describe a stable business job or technical operation, for example:

- `validate-order`
- `load-customer`
- `authorize-payment`
- `publish-event`
- `write-http-response`

Avoid naming tasks from arbitrary user-supplied content. Task names should not contain emails, tokens, account numbers, or personal data. If there are many task types, use a controlled set of names so logs and metrics remain analyzable.

Java 21 allows naming virtual threads with `Thread.Builder`:

```java
Thread.ofVirtual()
        .name("load-customer")
        .start(() -> loadCustomer());
```

With an executor that creates one virtual thread per task, you can use a thread factory that sets a prefix and sequence number:

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newThreadPerTaskExecutor(
        Thread.ofVirtual().name("request-vt-", 0).factory()
)) {
    executor.submit(() -> handleRequest());
}
```

Prefixes help identify thread categories in thread dumps. However, `request-vt-17` is still just a runtime thread name, not a request ID; the request context should still be recorded separately. If a single virtual thread performs multiple steps, log `taskName` per operation rather than continuously renaming the thread.

## 6. Passing context explicitly across tasks

Passing context through parameters is the easiest approach to verify because data boundaries are explicit in method signatures. It does not depend on which platform thread, virtual thread, or carrier a task runs on.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ContextPropagationExample {
    public static void main(String[] args) throws Exception {
        CorrelationContext requestContext = new CorrelationContext(
                "req-42",
                "4bf92f3577b34da6a3ce929d0e0e4736",
                "00f067aa0ba902b7",
                "handle-request"
        );

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<?> future = executor.submit(() -> {
                CorrelationContext taskContext = requestContext.forTask(
                        "load-customer",
                        "b9c7c989f97918e1"
                );

                CorrelatedLogging.info(taskContext, "loading customer");
                loadCustomer(taskContext);
            });

            future.get();
        }
    }

    private static void loadCustomer(CorrelationContext context) {
        CorrelatedLogging.info(context, "customer lookup started");
    }
}
```

The IDs in the example are illustrative only. In a real tracing application, `traceId` and `spanId` must come from the active tracing context, not be hard-coded or incremented as strings in business code.

If using `CompletableFuture`, a callback's executor may be a different thread. Capture the context before creating the callback and pass it into the callback, or use an instrumentation/context-propagation library integrated with your framework. Do not assume lambdas automatically carry all `ThreadLocal` values from the creating thread.

## 7. ThreadLocal, MDC, and context propagation

Many logging frameworks provide an MDC (Mapped Diagnostic Context) to add `requestId`, `traceId`, or `spanId` to logs without passing every field to every log statement. Many MDC implementations rely on `ThreadLocal`. This has several consequences:

- For virtual threads, `ThreadLocal` is attached to the virtual thread, not the carrier. When a virtual thread unmounts and remounts onto another carrier, context belonging to the virtual thread stays with the virtual thread.
- When a task is handed off to another thread, such as an executor callback or `CompletableFuture`, MDC is not automatically copied in all cases.
- For platform thread pools, if MDC is set without clearing it in `finally`, the next request may see stale data on a reused worker.
- Some frameworks or instrumentations provide context capture/restore mechanisms; behavior depends on the library and configuration, not a general Java SE guarantee.

Example of the cleanup rule when using a logging framework's MDC:

```java
// Conceptual example with a logging framework's MDC.
MDC.put("requestId", context.requestId());
MDC.put("traceId", context.traceId());
try {
    handleRequest();
} finally {
    MDC.remove("requestId");
    MDC.remove("traceId");
}
```

`MDC` is not part of Java SE 21; the example above applies only if the application uses a logging framework with a corresponding MDC API. For tasks running through an executor, use the framework's capture/restore wrapper or pass context explicitly. Do not use `InheritableThreadLocal` as a general solution for thread pools: values are inherited when creating a thread, not each time a task is submitted to an existing worker.

## 8. Trace ID, span ID, and W3C Trace Context

In distributed tracing, `traceId` identifies the entire trace; `spanId` identifies a single span within the trace. When one service calls another, the caller's client span becomes the parent of the receiver's server span. Spans typically share the trace ID while having distinct span IDs.

W3C Trace Context defines the `traceparent` header with the general structure:

```text
version-trace-id-parent-id-trace-flags
```

Example:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example, the trace ID is 32 hex characters, the parent ID is 16 hex characters, and the flags are 2 hex characters. When making an outbound request, tracing instrumentation creates a client span and injects `traceparent` with the appropriate parent ID. Do not copy the inbound header verbatim to the outbound request if doing so breaks the parent-child span relationship.

Java `HttpClient` does not automatically implement distributed tracing or generate `traceparent` simply because a request has a URI. You can use the OpenTelemetry Java agent/instrumentation or a compatible library to create spans and inject/extract context. If implementing propagation manually, adhere to W3C Trace Context and validate syntax; do not concatenate header strings arbitrarily.

`requestId` and `traceId` may appear together in logs, though they do not necessarily share the same value:

- `requestId` typically serves request lookup in a single application or gateway.
- `traceId` links distributed operations, which may encompass multiple internal requests and retries.
- `spanId` helps identify the specific operation emitting the log.

## 9. Do not use request ID or trace ID as high-cardinality metric labels

Correlation IDs are very useful in logs and traces, but are usually unsuitable as metric labels/tags. Every request can generate a new request ID and trace ID; putting them into counter or histogram labels can make the number of time series grow nearly linearly with request count, consuming memory and overloading the metrics system.

For metrics, prefer dimensions with a finite or bounded value set, for example:

- HTTP method: `GET`, `POST`, `PUT`.
- Route template: `/orders/{id}` rather than a URL with a concrete ID.
- Operation: `authorize-payment`, `load-customer`.
- Status class: `2xx`, `4xx`, `5xx`.
- Service name and deployment environment.

Keep `requestId`, `traceId`, and `spanId` in logs/traces for detailed lookup; use cardinality-controlled metric labels to track trends and SLOs.

## 10. Safety when logging and receiving correlation fields

Correlation fields may originate from request headers or external systems. Do not log arbitrary untrusted values directly:

- Limit the length and format of `requestId`; reject or replace values containing control characters such as CR/LF.
- Do not use tokens, session IDs, emails, phone numbers, or personal data as correlation IDs.
- Do not record access tokens, cookies, authorization headers, or sensitive payloads in baggage/logs.
- If a gateway sends a request ID, decide clearly which gateways are trusted and whether a new internal ID should be generated.
- For `traceparent`, use a W3C-compliant parser/instrumentation instead of assuming every header string is valid.
- Do not allow clients to arbitrarily generate task names or span names with unbounded cardinality.

A trace ID is not an authentication secret. Knowing a trace ID does not grant access to a request; access to log and trace backends still needs to be controlled according to security policies.

## 11. Correlation workflow when investigating a request

1. Start from the request ID or trace ID in the ingress log.
2. Find all logs with the same `requestId`; use `traceId` to follow across other services and processes.
3. Group logs by `spanId` to identify the specific operation.
4. Read `taskName` to see which business step is executing.
5. Only then use `threadName`, `threadId`, and the `virtual=true` flag to see what kind of thread the task ran on.
6. If you need to inspect scheduler/carrier or mount/unmount status, use appropriate JVM diagnostic tools; do not infer request relationships solely from carrier names.
7. For failures across executor boundaries, check context propagation/capture-restore and MDC cleanup in both successful and failed tasks.

## 12. Common pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Logs of the same request appear under multiple carrier threads | Virtual threads can be mounted onto different carriers. | Correlate using `requestId`/`traceId`; keep carrier as diagnostic metadata only. |
| Different requests share the same thread name | Thread pools reuse workers across multiple tasks. | Record request ID and task name in every log event. |
| Logs inside a callback lack a trace ID | Callback ran on another thread and context was not captured/propagated. | Pass context explicitly or use instrumentation supporting context propagation. |
| Subsequent request receives previous request's MDC | Worker thread was reused without clearing MDC. | Capture/restore MDC and clean up in `finally`. |
| Using thread ID as request ID | A thread can handle many requests; a request can span many threads. | Generate request ID at ingress and preserve it across tasks. |
| Using one trace ID for all spans without distinct span IDs | Cannot distinguish operations within the same trace. | Create distinct spans per operation using the tracing SDK. |
| Using request ID as a metric label | Cardinality grows with request count. | Keep IDs in logs/traces; keep metric dimensions bounded. |
| Copying inbound `traceparent` verbatim to outbound | Parent-child relationship may break because outbound needs a new client span. | Use tracing instrumentation to create spans and inject headers properly. |

## 13. Design checklist

1. Generate or validate `requestId` at the ingress boundary.
2. Use a tracing SDK to manage `traceId`, `spanId`, parent-child relationships, and W3C propagation.
3. Log `taskName` using stable business operation names.
4. Pass correlation context via parameters or a supported context propagation mechanism.
5. Record thread name, thread ID, and `isVirtual()` as diagnostic metadata, not as primary linking keys.
6. If using MDC/ThreadLocal, capture/restore across executor boundaries and clean up in `finally`.
7. Keep request/trace IDs in logs and traces; avoid placing them in high-cardinality metric labels.
8. Check for log injection, personal data, and credentials before logging.
9. Test with both platform thread pools and virtual threads if the application supports both models.

## 14. Official References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread model, mount/unmount, carrier threads, and ThreadLocal.
- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): `threadId()`, `getName()`, `isVirtual()`, and virtual-thread builders.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, and propagation across systems.
- [OpenTelemetry Context](https://opentelemetry.io/docs/specs/otel/context/): context propagation and relationship between context and tracing.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/): automatic span creation and propagation for supported libraries.
- [Java SE 21 API — `System.Logger`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.Logger.html): Java's standard logging API.
