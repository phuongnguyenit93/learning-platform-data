# Principles of Instrumentation via Bytecode Transformation

OpenTelemetry Java Agent automatically instruments Java applications by transforming bytecode when the JVM loads classes. The agent injects measurement calls into supported libraries and frameworks, enabling it to create spans, record attributes, and propagate trace context without modifying the source code of those libraries.

This mechanism operates at runtime. The JVM loads the agent before calling the `main` method, the agent registers class transformers, and then monitors the class loading process. When a matching class or method is detected, the instrumentation transforms the bytecode to add observability logic. The JVM verifies and defines the transformed class; the hooks are executed when the application invokes the corresponding method.

## 1. Bytecode and Runtime Instrumentation

Java code is typically compiled into bytecode inside `.class` files. The JVM executes bytecode rather than running Java source code directly.

Bytecode contains instructions for operations such as:

- Calling methods and accessing fields.
- Creating objects and managing the stack.
- Branching, looping, and handling exceptions.
- Calling libraries or frameworks.
- Returning results from methods.

Instrumentation can add instructions to bytecode before the JVM defines the class. For example, before an HTTP server method executes, the agent can create a span and set the Context; when the method finishes, the agent can record the status, close the Scope, and end the span.

```mermaid
flowchart LR
    A[Java source] --> B[Compiler]
    B --> C[.class bytecode]
    C --> D[JVM class loading]
    D --> E[Agent transformer]
    E --> F[Transformed bytecode]
    F --> G[JVM verification and definition]
    G --> H[Application execution with instrumentation]
```

The agent does not need to modify source files or recompile libraries. The changes occur within the JVM class-loading flow and usually exist only in the running process.

## 2. How Does the JVM Load a Java Agent?

The Java Instrumentation API defines the agent loading mechanism. An agent launched alongside an application typically declares a `premain` entry point in its JAR manifest.

Launch command:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

The JVM reads the `-javaagent` option, loads the agent JAR, and calls the `premain` method before calling the application's `main` method.

Typical entry point signature:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Initialize the agent and register transformers.
}
```

The `Instrumentation` parameter is an object provided by the JVM that allows the agent to register transformers, check retransformation capabilities, and perform instrumentation operations permitted by the JVM.

The agent can receive configuration via `-javaagent` arguments, system properties, or environment variables. OpenTelemetry Java Agent primarily uses configuration following OpenTelemetry conventions such as `otel.service.name`, `otel.exporter.otlp.endpoint`, and `otel.traces.sampler`.

## 3. Instrumentation API and ClassFileTransformer

The Java Instrumentation API provides a mechanism for an agent to register a `ClassFileTransformer`. A transformer receives the class bytecode and can return transformed bytecode.

Conceptual example:

```java
public final class ExampleTransformer
        implements ClassFileTransformer {

    @Override
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null ||
                !className.startsWith("com/example/")) {
            return null;
        }

        // Parse and transform classfileBuffer using a bytecode library.
        // Return the new bytecode if changes were made.
        return null;
    }
}
```

This example illustrates the transformer interface; it does not yet perform bytecode transformation. In a real application, the agent uses a bytecode library to read class structures, select methods, and generate valid bytecode.

Key points:

- The JVM invokes the transformer when a class is defined or when a class undergoes retransformation/redefinition according to registered capabilities.
- The transformer can return new bytecode or leave the class unchanged.
- The transformed class must still pass the JVM verification step.
- A transformation error can cause class loading or linkage errors in the application.
- The order and interaction among multiple agents/transformers can affect the final outcome.

## 4. Byte Buddy and Advice

OpenTelemetry Java Agent uses Byte Buddy to help build bytecode-level instrumentation. Byte Buddy provides an API to select classes, select methods, and apply additional logic; the underlying bytecode manipulation relies on tools such as ASM.

An instrumentation module can:

1. Identify the library or framework to support.
2. Match classes by name, hierarchy, annotation, or other conditions.
3. Match methods to observe.
4. Apply Advice or interceptors to add logic before/after the method.
5. Declare required helpers and dependencies.
6. Ensure transformed bytecode is compatible with the classloader and library version.

Advice typically has two logic regions:

- **On method enter:** runs before the method body, for example, starting a span, reading arguments, and setting the Context.
- **On method exit:** runs when the method finishes, and can receive the return value or exception to record the status and close the span.

Conceptual illustration:

```java
// Illustrative pseudocode, not complete Advice code.
onEnter(methodArguments) {
    Span span = tracer.startSpan("http.server.request");
    Scope scope = span.makeCurrent();
}

onExit(returnValue, thrownException) {
    if (thrownException != null) {
        span.recordException(thrownException);
        span.setStatus(StatusCode.ERROR);
    }
    scope.close();
    span.end();
}
```

Real-world instrumentation must preserve state between entry and exit, handle early returns, exceptions, nested calls, and asynchronous methods. The pseudocode above only illustrates the lifecycle concept.

## 5. How Is a Method Instrumented?

Suppose a framework has a request-handling method. The agent can add observability logic around the method without modifying the source class.

Before instrumentation, the simple logic flow:

```java
public Response handle(Request request) {
    return controller.process(request);
}
```

After instrumentation, the execution flow may conceptually correspond to:

```java
public Response handle(Request request) {
    Span span = startServerSpan(request);
    try (Scope scope = span.makeCurrent()) {
        Response response = controller.process(request);
        recordResponse(span, response);
        return response;
    } catch (Throwable error) {
        recordError(span, error);
        throw error;
    } finally {
        span.end();
    }
}
```

This is an illustrative model, not the exact bytecode generated by the agent. Actual instrumentation must preserve the original behavior, method signature, exception semantics, and resource-closing rules.

A method may be instrumented at multiple points if multiple modules observe it. Therefore, the agent needs matching conditions and coordination mechanisms to avoid creating duplicate spans or measuring the same operation multiple times.

## 6. Execution Flow of OpenTelemetry Java Agent

Overall flow:

```mermaid
sequenceDiagram
    participant JVM
    participant Agent
    participant Transformer
    participant App as Application class
    participant SDK as OpenTelemetry SDK
    participant Collector

    JVM->>Agent: Load -javaagent
    JVM->>Agent: Call premain(Instrumentation)
    Agent->>Transformer: Register instrumentation modules
    JVM->>Transformer: Class load event
    Transformer->>Transformer: Match class and methods
    Transformer-->>JVM: Return transformed bytecode
    JVM->>App: Verify and define class
    App->>SDK: Execute injected tracing hooks
    SDK->>Collector: Export spans/metrics/logs as configured
```

At the final step, data is sent according to the configured pipeline. The Java Agent does not guarantee that the Collector is always available; the exporter has queues, timeouts, and retries depending on its implementation, while the Collector needs the corresponding receiver.

## 7. Instrumentation Modules and Support Scope

OpenTelemetry Java Agent organizes instrumentation by supported libraries/frameworks. Common groups include:

- Servlet and Spring Web MVC for HTTP servers.
- WebClient, Apache HttpClient, or OkHttp for HTTP clients.
- JDBC for database calls.
- Kafka or messaging libraries for producers/consumers.
- Executors and certain asynchronous frameworks for context propagation.
- Other RPC libraries or frameworks according to the agent version's support list.

Each module typically has its own activation conditions, matchers, and metadata extraction logic. A module may create spans, record metrics, or perform context propagation depending on its function.

Not every version of a library is supported. When upgrading Spring Boot, Reactor, HTTP clients, or database drivers, check the compatibility matrix for the exact Java Agent version in use.

## 8. ClassLoader and Class Visibility

A Java application can have multiple classloaders: bootstrap, platform, system/application, and custom classloaders from frameworks or application servers. A class can only directly reference classes visible to its own classloader.

Instrumentation must handle this carefully. If transformed bytecode calls a helper class that the application's classloader cannot find, the application may encounter `NoClassDefFoundError`, `ClassNotFoundException`, or linkage errors.

OpenTelemetry Java Agent has its own classloader architecture and mechanisms to make the required APIs/helpers available to instrumentation. Internal details may vary across versions, but the goal is to keep the agent's implementation isolated from application dependencies while allowing injected hooks to call the proper APIs.

Principles:

- Do not bundle a standalone SDK inside every instrumentation module.
- Avoid having multiple classloaders load incompatible API versions.
- Check class visibility issues when using application servers or plugin classloaders.
- Ensure instrumented helpers are accessible at the time the method executes.
- Do not assume the Spring Boot executable JAR classloader behaves identically to every application server.

## 9. Context Propagation in Instrumentation

Instrumentation does not just measure method duration. It also carries Context across processing boundaries.

For an HTTP server:

1. The agent extracts trace context from inbound headers.
2. Creates a server span with the appropriate parent.
3. Activates the span in the current Context.
4. Controller and service code execute within that Context.

For an HTTP client:

1. The agent reads the current Context.
2. Creates a client span as a child of the current span.
3. Injects trace context into outbound headers.
4. Calls the client library.
5. Ends the client span when the call completes.

For executors or callbacks, instrumentation can capture Context and restore it when the task executes on another thread, provided the corresponding integration is enabled.

If propagation is lost at a boundary, the trace may split into multiple roots or child spans without the expected parent. Both framework instrumentation and async propagation mechanisms need to be verified.

## 10. From Created Span to Collector

Bytecode instrumentation typically invokes the OpenTelemetry API or agent helpers to generate data. The SDK performs sampling, span processing, and exporting.

```mermaid
flowchart TD
    A[Instrumented method] --> B[OpenTelemetry API]
    B --> C[Sampler]
    C --> D[Span]
    D --> E[SpanProcessor]
    E --> F[OTLP exporter]
    F --> G[OpenTelemetry Collector]
    G --> H[Backend]
```

The sampler determines the recording/sampled state when the span starts. The SpanProcessor receives the span according to its lifecycle. The exporter sends data out. If a trace is dropped by a head sampler, the Collector cannot recover that span using tail sampling.

The Java Agent can configure the SDK and exporter itself via environment variables or system properties. When using the agent, avoid initializing another global SDK in the application unless there is an explicit design for it.

## 11. Running the Java Agent with Spring Boot

Example application launch:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -jar application.jar
```

Environment variables can be used instead of system properties:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

`-javaagent` must be placed in the JVM command line before `-jar`. With Docker or Kubernetes, you can place the option in the entrypoint or `JAVA_TOOL_OPTIONS`, but you must verify that the variable is passed to the intended JVM process.

In production, pin the agent version and configure the endpoint via deployment settings or secret/config management. Do not use unencrypted test endpoints if telemetry traverses untrusted networks.

## 12. Enabling/Disabling Instrumentation Modules

The agent typically allows enabling or disabling individual modules to adjust instrumentation scope. Specific property names depend on the module and version.

Illustrative example:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
OTEL_INSTRUMENTATION_KAFKA_ENABLED=true
```

Disabling JDBC instrumentation stops the corresponding JDBC hooks, but it does not necessarily disable database-related spans created manually by the application. Similarly, disabling one module does not disable other instrumentations.

Before disabling a module:

- Identify which spans are being generated by that module.
- Check whether other modules depend on or overlap with it.
- Verify the exact configuration name for the agent version.
- Assess the impact on dashboards and alerts.
- Test in staging before rolling out.

Do not disable the entire agent just to eliminate a single duplicate span. Adjust the specific module or custom instrumentation boundary instead.

## 13. Combining Auto-Instrumentation and Manual Instrumentation

The Java Agent is well-suited for observing supported technical boundaries. Application code can still use the OpenTelemetry API to add spans for business workflows that the agent does not understand.

For example, the agent automatically creates HTTP server and JDBC spans; the application creates an `order.submit` span wrapping the business workflow:

```java
Span span = tracer.spanBuilder("order.submit")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    inventoryService.reserve();
    orderRepository.save();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

JDBC and HTTP spans created by the agent can become child spans of the business span if Context is propagated properly.

Avoid creating custom spans that duplicate the exact same operation already instrumented by the agent. For example, do not create an extra `http.client.call` span around an HTTP call that already has an automatic client span if both spans only measure the same request. Instead, create a broader business span if needed to explain the workflow.

## 14. Performance Impact

Instrumentation adds work at matched method points. Overhead can come from:

- Analyzing and transforming bytecode at startup or class load time.
- Hooks executing when methods are called.
- Creating SpanContexts, attributes, and events.
- Sampling, SpanProcessor, and exporters.
- Context propagation across threads, executors, or callbacks.
- Serializing and transmitting telemetry.

Actual overhead depends on the number of enabled modules, number of instrumented methods, request throughput, sampling, number of attributes, and the exporter pipeline.

Ways to control overhead:

- Enable only the instrumentation needed for observability goals.
- Use sampling appropriate for the throughput.
- Avoid high-cardinality attributes or large payloads.
- Do not create overly granular custom spans.
- Monitor CPU, heap, allocations, startup time, and exporter queues.
- Measure overhead on representative traffic before wide rollout.

Do not evaluate overhead solely by JVM startup time. Hooks running on the request path can affect latency under high load.

## 15. Compatibility and Limitations

Bytecode transformation depends on the JVM, bytecode version, classloaders, and library structure. Common limitations include:

- Libraries or frameworks not yet on the supported list.
- Methods changed between library versions.
- Java modules/JPMS restricting reflective or package access.
- Another agent transforming the same class.
- Classes loaded too early or unable to undergo retransformation per JVM capabilities.
- Native methods or code executing outside Java bytecode cannot be instrumented in the standard way.
- Native images lack the class loading/runtime transformation mechanism of a standard JVM; the Java Agent is not the default instrumentation method for GraalVM native executables.

Consult the agent's compatibility matrix and release notes. For critical systems, test on the exact JDK, Spring Boot, server runtime, drivers, and client libraries being deployed.

## 16. Multiple Java Agents in the Same JVM

A process can be launched with multiple `-javaagent` options. Agents can register transformers and transform the same class. The outcome depends on initialization order, coordination capabilities, and how each transformer handles already-transformed bytecode.

Risks:

- Two agents instrumenting the same method and creating duplicate spans or metrics.
- One transformer being incompatible with bytecode generated by another transformer.
- Classloader or helper injection changes causing linkage errors.
- Increased startup time and overhead during method execution.

If multiple agents must be used, test startup ordering and inspect logs from each agent. Do not add a new agent to production merely assuming transformers are always compatible.

## 17. Debugging When Instrumentation Does Not Work

When automatic spans do not appear, check in order:

1. Did the JVM receive the `-javaagent` argument properly?
2. Does the agent JAR exist and is it the right version?
3. Did the agent start successfully before the application?
4. Is the library in use within the supported instrumentation scope?
5. Is the library version compatible with the instrumentation module?
6. Is the module disabled by a property or environment variable?
7. Can the classloader see the required helpers/APIs?
8. Was the span dropped by the sampler?
9. Can the exporter connect to the Collector?
10. Is the Collector receiving and forwarding data?

You can enable Java Agent debug logs in a test environment:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.debug=true \
  -jar application.jar
```

Debug logs can be very verbose and contain class names, method names, or internal metadata. Enable them only during necessary investigation; do not leave broad debug mode enabled long-term in production.

## 18. Java Agent Deployment Checklist

- [ ] Select a Java Agent version compatible with the JDK and framework.
- [ ] Launch the JVM with `-javaagent` before `-jar`.
- [ ] Confirm `premain` and transformers were installed successfully.
- [ ] Verify required instrumentation modules are enabled.
- [ ] Configure service name, Resource, sampler, and OTLP endpoint.
- [ ] Confirm trace context is extracted/injected at HTTP and messaging boundaries.
- [ ] Combine custom spans for business logic without duplicating auto spans.
- [ ] Check classloader and compatibility when using an application server.
- [ ] Test interactions if multiple Java Agents are present.
- [ ] Measure startup time, CPU, heap, and request latency.
- [ ] Verify spans in the Collector and backend.
- [ ] Pin the agent version and have a rollback plan.

The Java Agent uses bytecode transformation to inject observability logic into libraries and frameworks when the JVM loads classes. `premain`, the Instrumentation API, and transformers provide the foundation for matching classes/methods, injecting Advice, and executing hooks at runtime. By understanding classloaders, lifecycle, context propagation, and compatibility limits, Java/Spring Boot teams can use auto-instrumentation to collect consistent telemetry while adding manual instrumentation for business logic without creating duplicate spans or unnecessary overhead.
