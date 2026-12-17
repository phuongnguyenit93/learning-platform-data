# Preventing Context Leaks and Attaching Spans to the Wrong Request

In distributed tracing, a span attaches to the right trace only when the application preserves and propagates the context of the active operation. Context propagation bugs can cause spans from request A to show up in request B's trace, split a trace into multiple pieces, or cause logs to carry a TraceId that does not match the span. These bugs frequently arise at boundaries between threads, thread pools, asynchronous callbacks, reactive pipelines, and message brokers.

OpenTelemetry provides the Context API to manage context within a unit of execution and the Propagators API to carry context across process boundaries. Jaeger v2 ingests spans already carrying TraceId, SpanId, and parent–child relationships; the backend cannot fix relationships that were misattributed by the application. Therefore, you must ensure context is created, activated, propagated, and restored properly before the OTLP exporter sends spans to Jaeger.

This lesson focuses on preventing context leaks and misattributed spans in Java services. The concepts apply to Spring Boot applications, async processing, Reactor, message consumers, and workloads running on Kubernetes.

## 1. What Is Context Propagation?

OpenTelemetry Context is an object holding values associated with the current unit of execution. For tracing, Context typically holds the current Span along with related information such as Baggage. Context is used to identify the parent span when creating a new span, correlate logs with traces, and maintain context across function calls.

Context propagation consists of two operations:

- **Extract:** reads context from an external carrier, such as HTTP headers or message headers, and restores it into an OpenTelemetry Context.
- **Inject:** takes the current Context and writes the information to propagate into a carrier so the next system can extract it.

~~~mermaid
flowchart LR
    A["Request A"] --> B["HTTP server"]
    B --> C["Extract traceparent"]
    C --> D["Context A / Server span A"]
    D --> E["Async task or HTTP client"]
    E --> F["Inject traceparent"]
    F --> G["Next service"]
    G --> H["Extract and create child span"]
~~~

When Service A calls Service B, A transmits its TraceId and current SpanId. B uses A's SpanId as the ParentSpanId for its new span. This enables Jaeger to build the causal relationship between the two services. OpenTelemetry uses W3C Trace Context and W3C Baggage by default in standard Java configurations. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/).

### 1.1. Context vs. Span

Context is the active execution container; Span is the record of a specific operation.

| Concept | Contents | Role |
|---|---|---|
| TraceId | Trace identifier | Groups spans belonging to the same journey |
| SpanId | Current span identifier | Identifies the operation and serves as parent for child spans |
| ParentSpanId | Parent span | Represents parent–child relationship |
| OpenTelemetry Context | Active span and other context values | Provides context for executing code |
| Baggage | Key/value pairs to propagate between services | Shares controlled metadata across service boundaries |

Do not treat a TraceId string stored in a variable as the complete context. Context also carries SpanContext, remote/local state, sampling flags, and potentially Baggage. Copying a TraceId alone and creating a new span loses parent relationships and other propagation metadata.

### 1.2. Context Is Scoped Upon Activation

In OpenTelemetry Java, **Context.current()** returns the Context active on the current thread. To make a span current, call **span.makeCurrent()** to obtain a **Scope**. When the processing block finishes, close the Scope to restore the previous Context.

Standard pattern:

~~~java
Span span = tracer.spanBuilder("checkout.calculate").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateTotal();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

**try-with-resources** guarantees the Scope is closed whether the method returns normally or throws an exception. **span.end()** concludes the span's lifecycle. Closing the Scope and ending the Span are distinct actions: Scope restores the current Context, whereas end() completes the span record.

Never leave a Scope open across the lifetime of another request, store a Scope in a static variable, or close a Scope on a thread different from the one that activated it.

## 2. W3C Trace Context and Baggage

### 2.1. The traceparent header

W3C Trace Context uses the **traceparent** header to transmit basic trace information. Common form for version 00:

~~~text
00-<trace-id>-<parent-id>-<trace-flags>
~~~

Illustrative example:

~~~text
00-a0892f3577b34da6a3ce929d0e0e4736-f03067aa0ba902b7-01
~~~

Components:

- **version:** header format version, e.g., 00.
- **trace-id:** 32 hex characters identifying the trace.
- **parent-id:** 16 hex characters identifying the current span on the sender; the receiver uses it as parent.
- **trace-flags:** trace flags, where the sampled bit is commonly represented by 01.

The **tracestate** header may accompany it to carry vendor-specific state. Do not manually parse or concatenate `traceparent` strings in business code. Use the W3C propagator to validate formatting, handle versions, and extract context per the standard.

If the header is missing or invalid, the propagator cannot restore a valid remote parent. Server instrumentation then normally starts a new trace. If a service receives valid trace context yet attaches context from another request by mistake, spans can be joined into the wrong trace.

### 2.2. Baggage is not trace identity

Baggage is a set of key/values propagated alongside context, for example:

~~~text
baggage: tenant.tier=standard,workflow=checkout
~~~

Baggage does not replace TraceId or SpanId. It provides metadata so services can make decisions or enrich execution context. Add only truly necessary, small values that are permitted across service boundaries.

Do not put passwords, access tokens, session cookies, email addresses, phone numbers, or sensitive personal data into Baggage. Baggage can be forwarded across many services and organizational boundaries; a value added early in the chain may show up in many downstream components. Nor is Baggage an authentication or authorization mechanism.

If you need to derive span attributes from Baggage, explicitly select allowed keys, validate sources, and avoid turning high-cardinality values into uncontrolled query labels.

### 2.3. Configuring propagators in Java

Propagators can be configured via system properties or environment variables:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Common propagators include:

| Propagator | Purpose |
|---|---|
| tracecontext | W3C Trace Context (traceparent, tracestate) |
| baggage | W3C Baggage |
| b3 | B3 single-header |
| b3multi | B3 multi-header |
| jaeger | Legacy Jaeger propagation format |
| xray | AWS X-Ray trace header |

Services in the same flow must have compatible configurations. If one service injects only B3 while the next extracts only W3C Trace Context, the trace may break at that boundary. Do not enable multiple formats just "to be safe"; determine the protocol used by services and proxies and configure propagators consistently. [OpenTelemetry Java SDK configuration](https://opentelemetry.io/docs/languages/java/configuration/).

## 3. Why Can Context Leak or Attach to the Wrong Request?

### 3.1. Failing to close Scope

This is a frequent bug in manually instrumented code. If `makeCurrent()` is called without closing the Scope, the thread may continue holding the previous operation's Context. When the thread is reused, code handling the next request risks creating child spans under the stale parent.

Error-prone example:

~~~java
Span span = tracer.spanBuilder("request.process").startSpan();
Scope scope = span.makeCurrent();

processRequest();

// If an exception or early return happens before scope.close(),
// the old context may remain active on the thread.
span.end();
~~~

Safe pattern:

~~~java
Span span = tracer.spanBuilder("request.process").startSpan();

try (Scope scope = span.makeCurrent()) {
    processRequest();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Always close Scopes in `finally` or `try-with-resources`. Do not rely on the thread automatically resetting when a request finishes.

### 3.2. Thread pools reusing threads

Thread pools typically use a fixed pool of threads to execute many tasks. Thread A may process request A and then be reused for task B. If A's context is not properly restored, task B can see stale context.

Never store TraceId in a `ThreadLocal` and read it back in a subsequent task. `ThreadLocal` is bound to a thread and has no awareness of request boundaries. If a library integration requires `ThreadLocal`, it must save the previous value, install the new context, and restore the prior value in `finally`.

The OpenTelemetry Context API provides Executor wrappers to capture Context when a task is submitted and activate that Context while the task runs.

### 3.3. Asynchronous execution without propagating context

A request can dispatch new tasks via Executor, CompletableFuture, `@Async`, schedulers, or callbacks. When code executes on a different thread, `Context.current()` does not automatically carry the submitting thread's context in all cases.

Without propagating context, spans created inside the task can become new root spans or attach to an unrelated context. Traces will split or have incorrect parents.

### 3.4. Sharing a carrier or header map

If a message producer reuses a header map across messages without clearing stale `traceparent`, `tracestate`, or `baggage`, subsequent messages can inherit the previous message's context.

Each message must have a carrier matching that send operation. When reusing a header structure, replace or clear old propagation headers before injecting new context. Never hold `traceparent` in a global variable or singleton object shared across requests.

### 3.5. Confusing Context with MDC

SLF4J/Logback MDC is commonly used to attach TraceId and SpanId to logs. MDC is a logging context, whereas OpenTelemetry Context manages spans and propagation. The two mechanisms can be bridged, yet they are not automatically synchronized in all configurations.

If you manually put TraceId into MDC without restoring the prior value, the next request's logs may display the wrong TraceId. Do not use MDC as the source for creating parent spans; retrieve the active span from OpenTelemetry Context.

## 4. Propagating Context Across Executor and CompletableFuture

### 4.1. Using Context.taskWrapping

OpenTelemetry Java provides **Context.taskWrapping()** to wrap an `Executor` or `ExecutorService`. The wrapper captures the current Context when a task is submitted and restores context while the task executes.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService rawExecutor = Executors.newFixedThreadPool(8);
Executor executor = Context.taskWrapping(rawExecutor);

void processAsync(Tracer tracer) {
    executor.execute(() -> {
        Span child = tracer.spanBuilder("inventory.lookup").startSpan();

        try (Scope scope = child.makeCurrent()) {
            lookupInventory();
        } catch (RuntimeException exception) {
            child.recordException(exception);
            child.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            child.end();
        }
    });
}
~~~

When `processAsync()` is called within an active request span, the wrapper captures that Context. When the task runs, the `inventory.lookup` span is created under the right parent. Once the callback completes, the wrapper restores the worker thread's previous Context.

Using `ExecutorService`:

~~~java
ExecutorService rawPool = Executors.newFixedThreadPool(8);
ExecutorService contextualPool = Context.taskWrapping(rawPool);

contextualPool.submit(() -> {
    performBackgroundWork();
});
~~~

`Context.taskWrapping()` handles propagating Context across executor calls. If code inside the task creates its own span and needs that span active for a specific block, still use `try (Scope scope = span.makeCurrent())` and close the scope properly. [OpenTelemetry Java Context API](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java).

### 4.2. Explicitly capturing context for standalone tasks

When you need to preserve context at submission time, you can capture and wrap the task directly:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    processPayment();
}));
~~~

`captured.wrap()` activates the captured context when the `Runnable` runs and restores the worker's context after the `Runnable` finishes. This is explicit when you want exact control over which context passes into the task.

Do not capture context at the moment the task actually starts running if the goal is to propagate the submitting request's context. By then, the worker thread may hold a different context or have lost the original request's context.

### 4.3. CompletableFuture

Methods such as `thenApplyAsync`, `thenComposeAsync`, or `supplyAsync` can shift work onto another executor. Use a context-wrapped executor:

~~~java
ExecutorService rawPool = Executors.newFixedThreadPool(8);
Executor contextualExecutor = Context.taskWrapping(rawPool);

CompletableFuture.supplyAsync(
        () -> loadOrder(),
        contextualExecutor)
    .thenApplyAsync(
        order -> calculateTotal(order),
        contextualExecutor)
    .thenAcceptAsync(
        total -> publishInvoice(total),
        contextualExecutor);
~~~

Each async step runs through the contextual executor, capturing context when each step is submitted. When using the default common `ForkJoinPool` or an uninstrumented executor, do not assume context will propagate accurately. Use a supported executor or wrap explicitly.

If an async chain starts after the request span has ended, context may still carry the `SpanContext` of the ended parent. Design span lifecycles appropriately in that case: create a span for the background operation with an appropriate parent or link, then end the span when the task completes. Never hold a Scope open on the request thread waiting for a task executing on another thread.

## 5. Spring @Async and ThreadPoolTaskExecutor

In Spring, `@Async` typically runs methods on an executor. When the executor uses a thread pool, context must be captured when the task is submitted and activated when the task runs.

Spring's `ThreadPoolTaskExecutor` supports `TaskDecorator`. You can use a decorator to wrap the `Runnable` with OpenTelemetry Context:

~~~java
import io.opentelemetry.context.Context;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
public class AsyncConfiguration {

    @Bean("traceExecutor")
    public Executor traceExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("trace-async-");
        executor.setTaskDecorator(task -> Context.current().wrap(task));
        executor.initialize();
        return executor;
    }
}
~~~

Use this executor in a service:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReceiptService {

    @Async("traceExecutor")
    public void sendReceipt(String orderId) {
        renderAndSendReceipt(orderId);
    }
}
~~~

Enable async processing in the application with `@EnableAsync` on an appropriate configuration class. `TaskDecorator` is invoked when the task is handed to the executor; the decorator captures the current Context and wraps the task to restore context upon execution.

If Spring Boot or instrumentation automatically manages propagation for a given executor, verify before adding a manual decorator to avoid redundant wrapping or unnecessary overhead. Spring Framework also provides `ContextPropagatingTaskDecorator` as of Spring Framework 6.1 to propagate observation/logging context across tasks; OpenTelemetry integration depends on the context propagation bridge installed in the application. [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html).

### 5.1. Pitfalls specific to @Async

- Calling an `@Async` method within the same class can bypass the Spring proxy, preventing the method from running on the executor as expected.
- Creating `new Thread()` directly bypasses configured executors.
- Adding `TaskDecorator` to one executor while `@Async` actually uses a different executor.
- Sharing a common executor across workloads without applying a consistent context policy.
- Catching and swallowing exceptions prevents spans from being marked as errored even when the operation fails.

Check which executor Spring actually selects, confirm tasks run on threads with the expected prefix, and inspect traces in Jaeger to ensure async spans belong to the right request.

## 6. Context in Reactor and Reactive Pipelines

Reactive pipelines can switch execution across multiple threads via `publishOn`, `subscribeOn`, schedulers, or callbacks. Reactor uses Reactor Context to keep subscription-scoped data; OpenTelemetry Context is a separate API. Never assume `ThreadLocal` always represents the active subscription.

Compatible OpenTelemetry instrumentation can bridge Reactor Context with OpenTelemetry Context to preserve traces across operators. When using Spring WebFlux, Reactor Netty, or other reactive libraries, verify the instrumentation version and enabled context propagation mechanism.

Guidelines when working with reactive code:

- Never keep a Scope open from `Mono` creation until pipeline completion if subscription can happen on another thread.
- Avoid reading `Context.current()` at pipeline assembly time if the operation actually executes at subscription time.
- Use Reactor-compatible instrumentation so context is activated properly inside callbacks.
- When manually instrumenting an operator, create the span within the actual execution scope and end it on terminal signals such as complete, error, or cancel.
- Never store a `Span` in a mutable variable shared across multiple subscriptions.

A common mistake is starting a span right when a method returns a `Mono` and ending it before the publisher is actually subscribed to. The span then records near-zero duration and does not cover the operation. Create spans along the actual execution path, such as via `defer` or supported reactive instrumentation, and end them when the publisher finishes.

With Spring Framework 6.1+, `ContextPropagatingTaskDecorator` supports tasks dispatched to another thread in a `TaskExecutor`, but it does not replace Reactor Context propagation. Both mechanisms address different types of execution switching.

## 7. Propagating Context Across Message Brokers

HTTP normally has a synchronous request and response. Message brokers can create asynchronous processing flows spanning multiple services, multiple consumers, and multiple retries. Producers must inject context into message headers; consumers extract context from headers to create processing spans.

### 7.1. Producer injects context

Carrier-agnostic example using a `Map` as message headers:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();

TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(
        Context.current(),
        headers,
        (carrier, key, value) -> carrier.put(key, value));

sendMessage(topic, payload, headers);
~~~

The producer injects the current context into the carrier. Adapters for Kafka, RabbitMQ, or other brokers convert those key/values into message headers per their respective APIs. This example illustrates the general mechanism; converting `String` to `byte[]` and attaching headers depend on the client library.

Each message must carry the context of the operation that produced it. If reusing a header map, remove stale propagation headers before injecting.

### 7.2. Consumer extracts and creates span

Upon receiving a message, the consumer extracts context from headers. Using `Context.root()` as the base context for an independent message prevents the task from inheriting leftover context on the worker thread if the message lacks valid trace headers.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;

import java.util.Collections;
import java.util.Map;

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<Map<String, String>>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier == null ? Collections.emptyList() : carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier == null ? null : carrier.get(key);
            }
        };

TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();

Context extracted = propagator.extract(Context.root(), messageHeaders, getter);

Span consumerSpan = tracer.spanBuilder("orders.consume")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    processOrder(messagePayload);
} catch (RuntimeException exception) {
    consumerSpan.recordException(exception);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    consumerSpan.end();
}
~~~

In production code, declare a shared getter rather than instantiating one per message. If using Kafka instrumentation or your broker's instrumentation, the library may inject/extract context and create producer/consumer spans automatically; avoid adding parallel manual propagation that creates duplicate spans.

### 7.3. Batch consumers and Span Links

A consumer may receive multiple messages in a single batch. Each message can come from a different trace. Picking the first message's context as parent for the entire batch wrongly attributes all remaining messages to that trace.

For a batch with multiple independent upstream contexts, create a separate batch processing span and add Span Links to each valid SpanContext:

~~~java
SpanBuilder builder = tracer.spanBuilder("orders.batch.process")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

for (Context messageContext : extractedMessageContexts) {
    SpanContext remote = Span.fromContext(messageContext).getSpanContext();

    if (remote.isValid()) {
        builder.addLink(remote);
    }
}

Span batchSpan = builder.startSpan();

try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(messages);
} finally {
    batchSpan.end();
}
~~~

Links represent relationships to multiple origin operations without pretending all messages share a single parent. This is a better fit for batches, fan-in, or work triggered by multiple independent events.

### 7.4. Retries and dead-letter queues

When a consumer retries a message, explicitly decide the trace relationship for each attempt:

- Preserve the message's original trace context so subsequent processing stays linked to the producer.
- Create a dedicated span for each processing or retry attempt to observe individual attempts.
- Record attempt count using a bounded-cardinality attribute.
- When moving a message to a dead-letter queue, inject the forwarding operation's context or create a span for the dead-letter action.

Never retain the previous message's context on the consumer thread. Each new message must extract context from its own headers, even when headers are missing or invalid.

## 8. Preventing External Context from Causing Misattribution

Context received via HTTP headers or message headers may arrive from systems outside your trust boundary. Trace context is observability metadata, not user identity and not proof of authentication.

If a public endpoint accepts arbitrary `traceparent` headers, external callers can send forged TraceIds or sampling flags. This can mix traces with externally controlled data, skew sampling, or cause confusion during investigations.

At trust boundaries, establish explicit policies:

- For authenticated internal services, valid remote context can usually be continued.
- For requests from the Internet or untrusted partners, consider discarding the remote parent and starting a new internal trace.
- If linkage with the external trace is needed, you can record the remote SpanContext as a link after validating it.
- Never use trace IDs, baggage, or tracestate to make access control decisions.
- Never forward uncontrolled Baggage across organizational boundaries.

If you need to start a new trace at the edge, instrumentation can be configured to ignore parents from untrusted sources or start a dedicated root span per policy. Check how framework instrumentation extracts context before adding custom filters; avoid creating two server spans for the same request.

## 9. Context Propagation and Jaeger v2

Jaeger receives spans via OTLP. Every span already carries TraceId, SpanId, ParentSpanId, or links. Jaeger constructs traces from those fields; it does not infer which request created a span or fix relationships misattributed by the application.

| Propagation state | Resulting appearance in Jaeger |
|---|---|
| Context propagated properly | Spans across services reside in the same trace with logical parent relationships |
| Context not propagated | Each service may create its own root span; trace is fragmented |
| Reusing previous request's context | Spans from a new request appear under an old trace |
| Scope left unclosed | Subsequent spans may inherit wrong context on reused threads |
| Batch picks arbitrary parent | Multiple independent operations get grouped into one trace with false parentage |
| Baggage propagated too broadly | Unnecessary metadata appears in many services, increasing data exposure risk |

When investigating, open the trace and check:

- Does the TraceId match the request under test?
- Is the server span a root or child of the expected remote parent?
- Are async spans created under the right request span?
- Are consumer spans linked to producer spans via appropriate parents or links?
- Do spans have plausible timestamps and durations?
- Do any spans from other services or unrelated requests appear in the same trace?

If TraceId is right yet ParentSpanId is wrong, inspect where the span is created and what the active Context is when `startSpan()` is called. If the trace splits, inspect inject/extract at HTTP or message boundaries before investigating storage.

## 10. Diagnosing Context Leaks and Misattribution

| Symptom | Possible cause | Resolution |
|---|---|---|
| Request B has Request A's TraceId | Scope A was not closed or manual `ThreadLocal` was not restored | Use `try-with-resources`, remove manual `ThreadLocal`s |
| Async span becomes a root span | Context was not propagated across executor | Use `Context.taskWrapping` or `Context.wrap` |
| Async span attaches to an unrelated trace | Context captured too late on the worker thread | Capture context when submitting the task |
| Fails only under high load | Thread pool reuses threads exposing race/context leaks | Inspect scopes, executor decorators, and concurrent requests |
| Trace breaks after HTTP call | Header not injected or extracted, incompatible protocols | Check W3C Trace Context and HTTP instrumentation |
| Trace breaks after message broker | Producer did not write header or consumer failed to extract | Check carrier and broker instrumentation |
| All batch messages share one parent | One message context used as parent for entire batch | Create a batch span with links to upstream contexts |
| Logs carry wrong TraceId while trace is right | MDC was not restored | Use logging instrumentation and clear MDC per scope |
| Baggage appears outside expected scope | Propagator forwards metadata too broadly | Restrict keys, filter at trust boundaries |
| External traces dictate sampling | Trusting sampling flags from untrusted remote callers | Apply trust boundary policies and appropriate samplers |

### 10.1. Inspecting Context.current()

When suspecting a thread retains stale context, log carefully at task boundaries:

~~~java
SpanContext current = Span.current().getSpanContext();

logger.debug(
        "traceId={}, spanId={}, valid={}",
        current.getTraceId(),
        current.getSpanId(),
        current.isValid());
~~~

Use such logging only in test environments or when diagnosing; avoid logging baggage or sensitive request data. Place checks at the start and end of tasks to confirm context is active only within the intended block.

If a task is expected to be independent yet `Span.current()` is already valid before creating a new span, verify that the task starts from root context or an intentionally captured context. Never wipe `ThreadLocal` globally, as that can break instrumentation-managed context.

### 10.2. Testing Scopes and exception paths

Add tests for both success paths and exception paths. Scopes must close in both cases. For callbacks with multiple return branches, use `try-with-resources` so no branch forgets to restore context.

### 10.3. Verifying header propagation

In test environments, verify outbound requests carry a valid `traceparent` and the destination service creates spans with the matching TraceId. Do not hand-edit headers by concatenating TraceIds from logs. Use propagators to inject/extract so formatting and flags are handled properly.

## 11. Hands-On Exercise: Testing Two Concurrent Requests

The goal is to prove Request A and Request B never share context even when processed on the same thread pool.

### Step 1: Issue two independent requests

Send two nearly simultaneous requests to the same endpoint, each with its own trace context or letting server instrumentation create a new trace. Use two distinct test correlation values to identify workloads in test logs; never use a correlation ID as a TraceId.

### Step 2: Trigger asynchronous processing

In each request, submit a task via an executor. Use `Context.taskWrapping()` or a configured `TaskDecorator` to propagate context. The task creates a child span and adds a non-sensitive test attribute to identify the operation.

### Step 3: Intentionally throw an error in one task

Have task A throw an exception after its span is activated. Ensure exception-handling code records the exception/status, closes the Scope, and ends the span. Task B continues running on the pool and must retain B's TraceId.

### Step 4: Verify in Jaeger

In the Jaeger UI, verify:

- Trace A contains only spans from request A and task A.
- Trace B contains only spans from request B and task B.
- Task A shows Error status if processing failed.
- No span from B appears under Trace A or vice versa.
- After both tasks finish, a subsequent standalone task does not inherit old context.

Repeat multiple times under higher concurrency to surface bugs caused by thread reuse. One passing run is insufficient to prove all exception paths and callbacks restore context properly.

## 12. Hands-On Exercise: Message Consumer Receiving Messages from Multiple Traces

Create two independent producer operations, each sending a message with its own context. A consumer processes each message on a shared thread pool.

Verify:

1. Producer injects context into each message's headers.
2. Consumer extracts context from the headers of the exact message being received.
3. Consumer creates a `CONSUMER` kind span under the right parent.
4. After processing the first message, the thread is reused for the second message.
5. The second message's trace does not inherit the first message's TraceId or Baggage.

Open the Jaeger UI and search for each TraceId. Each trace must contain its corresponding producer span and consumer span. If the consumer processes batches, verify the batch span uses links to source messages rather than picking an arbitrary parent.

## 13. Safe Implementation Principles

- Use the OpenTelemetry Context API to manage the active span; do not build replacement `ThreadLocal` mechanisms.
- Close every Scope via `try-with-resources` or `finally`.
- Propagate Context at async task submission time; do not read arbitrary context from worker threads.
- Use executor wrappers or `TaskDecorator` for thread pools not automatically supported by instrumentation.
- For reactive pipelines, use compatible instrumentation and preserve context in reactive execution context.
- For message brokers, inject/extract context per message; never share propagation headers across messages.
- For batches with multiple upstreams, consider Span Links.
- Enforce trust boundaries before accepting remote context and Baggage.
- Never use TraceId or Baggage as authentication or authorization mechanisms.
- Test concurrency, exceptions, retries, timeouts, and tasks that run after the originating request completes.

## 14. Completion Checklist

- [ ] Understand differences between OpenTelemetry Context, Span, and Baggage.
- [ ] Identified propagators used across services.
- [ ] HTTP requests inject/extract W3C Trace Context properly.
- [ ] Every Scope is closed across all execution paths.
- [ ] Executors propagate context at task submission time.
- [ ] Spring `@Async` uses an executor configured with context propagation.
- [ ] Reactive pipelines do not rely on arbitrary `ThreadLocal`s.
- [ ] Producers and consumers propagate context per message.
- [ ] Batch consumers use links when multiple independent upstream contexts exist.
- [ ] Baggage contains only allowlisted metadata.
- [ ] Trust boundaries enforce policies for remote trace context.
- [ ] Concurrent requests never share TraceId or parent spans.
- [ ] Exception paths do not leak context into subsequent tasks.
- [ ] Jaeger displays span relationships matching originating requests and messages.

## References

- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Instrumentation ecosystem and context propagation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java — Context API](https://github.com/open-telemetry/opentelemetry-java/blob/main/context/src/main/java/io/opentelemetry/context/Context.java)
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)
- [Spring Framework — TaskDecorator](https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/core/task/TaskDecorator.html)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
