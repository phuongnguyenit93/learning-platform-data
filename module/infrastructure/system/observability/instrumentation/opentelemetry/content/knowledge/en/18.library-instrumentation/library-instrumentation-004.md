# Instrumentation Scope Name and Version for Libraries

When a Java library creates a span, metric, or log using the OpenTelemetry API, the data is associated with an **instrumentation scope**. The scope indicates which instrumentation component emitted the telemetry. The two most important identifying fields are the name and version. They help operators distinguish which library produced the telemetry, track changes across instrumentation releases, and identify the source when multiple libraries run within the same application.

An instrumentation scope is neither the service identity nor the name of an individual span. A Spring Boot application may emit telemetry from HTTP client instrumentation, database instrumentation, business libraries, and custom application-instrumented code. Each component should use a stable scope name, while the scope version should reflect the version of that instrumentation library itself.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this lesson focuses on naming and versioning scopes for Java libraries. The content clarifies the boundaries between Resource, instrumentation scope, and span attributes; how to create Tracer, Meter, and Logger via the OpenTelemetry API; naming/versioning rules; and how to verify scopes when traces, metrics, and logs are exported through a Collector.

## 1. Instrumentation Scope Describes the Component Emitting Telemetry

An instrumentation scope is metadata attached to telemetry to identify the library or component that produced it. When a library obtains a Tracer from the OpenTelemetry API, the Tracer is created within a scope that has a name and optionally a version. Spans created from that Tracer carry the corresponding scope information.

Conceptual model:

~~~mermaid
flowchart TD
    A["OpenTelemetry API"] --> B["Instrumentation scope"]
    B --> C["Name"]
    B --> D["Version"]
    B --> E["Tracer / Meter / Logger"]
    E --> F["Spans"]
    E --> G["Metric data"]
    E --> H["Log records"]
    F --> I["OTLP"]
    G --> I
    H --> I
    I --> J["Collector / Backend"]
~~~

The scope answers the question: "Which instrumentation component produced this telemetry?". It does not answer "Which service is running?" or "Which request is being processed?".

For example, a service named `orders-api` might use:

- `com.example.orders.client-instrumentation` to instrument an internal HTTP client.
- `com.example.orders.persistence-instrumentation` to instrument storage operations.
- `com.example.orders` for instrumentation written directly by application code.

Distinct scopes help the backend categorize telemetry by emitting source. There is no need to create a new scope for every request or every span.

## 2. Three Metadata Layers to Distinguish

Resource, instrumentation scope, and span attributes often appear together in a trace, yet each serves a distinct purpose.

| Component | Description | Example |
|---|---|---|
| Resource | The service/process or entity emitting telemetry | `service.name=orders-api`, `service.version=5.2.0` |
| Instrumentation scope | The library or component generating telemetry | `name=com.example.orders.client`, `version=2.1.0` |
| Span attributes | Details of the specific operation | `http.request.method=POST`, `server.address=inventory` |

A service can run multiple instrumentation libraries simultaneously. The Resource for that telemetry may be identical because it is emitted by the same service, while the instrumentation scopes differ because the telemetry sources are different.

Example:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0
  deployment.environment.name = production

Instrumentation scope:
  name = com.example.orders.inventory-client
  version = 2.1.0

Span:
  name = inventory.reserve
  attributes:
    http.request.method = POST
    server.address = inventory.internal
~~~

Do not put a library's version into `service.version` if it is not the application/service version. Likewise, do not put the service identity into the scope name just to substitute for Resource. Preserving clear boundaries allows the backend to group data consistently.

## 3. Rules for Naming a Scope

A scope name should identify an instrumentation library or a component responsible for emitting telemetry. The name needs to remain stable across runs, be meaningful to operators, and be distinct enough to avoid collisions with other libraries.

### 3.1 Use a Clearly Namespaced Name

In Java, you can use a package-style name or reverse-DNS-style name controlled by your organization:

~~~text
com.example.orders.instrumentation
com.example.orders.http-client
io.acme.inventory.jdbc
com.example.platform.messaging
~~~

Namespaced names prevent collisions with third-party libraries. If the library is published as a standalone artifact, the scope name should align with the identity of that artifact or its primary instrumentation package.

A well-chosen name typically has these characteristics:

- Stable across releases.
- Contains no runtime data such as request IDs, tenant IDs, or hostnames.
- Does not change across dev/staging/production environments.
- Does not use individual class or method names as separate scopes for every operation.
- Does not collide with the scope of another instrumentation library in the same system.

### 3.2 Scope Name Is Not Span Name

The scope name identifies the telemetry source; the span name describes the operation being performed.

| Scope name | Span name |
|---|---|
| `com.example.orders.instrumentation` | `orders.validate` |
| `com.example.orders.http-client` | `HTTP POST` or operation per semantic conventions |
| `io.acme.inventory.jdbc` | `SELECT inventory` |

A single Tracer can create many spans with different span names. Do not create a new Tracer per span just to vary the operation name.

### 3.3 Do Not Name Scopes After Deployment Instances

The following names are unsuitable as scope names:

~~~text
orders-api-pod-7f9c8d
orders-api-prod
orders-api-request-8c2a
com.example.orders.instrumentation.user-123
~~~

Pod, environment, and request details are runtime information. They belong in Resource or attributes when meaningful and of appropriate cardinality. Putting them in scope names creates numerous near-duplicate scopes in the backend and makes aggregation difficult.

## 4. Rules for Scope Versioning

The scope version describes the version of the instrumentation library emitting telemetry. It identifies which version of the instrumentation generated the telemetry, especially when an application uses multiple libraries or multiple versions coexist.

Example:

~~~text
Scope:
  name = com.example.orders.http-client
  version = 2.4.1
~~~

If the library follows semantic versioning, you can use the artifact's release version such as `2.4.1`. What matters is that the version accurately reflects the telemetry-emitting component, not the deployed service version.

### 4.1 Scope Version Differs from service.version

Suppose service `orders-api` version `5.2.0` uses instrumentation library version `2.4.1`:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0

Instrumentation scope:
  name = com.example.orders.http-client
  version = 2.4.1
~~~

If the service is upgraded to `5.3.0` while the instrumentation library remains unchanged, the Resource version changes whereas the scope version stays the same. If the instrumentation library is upgraded to `2.5.0`, the scope version changes even if the service version does not.

Do not copy `service.version` into every instrumentation scope. Doing so misleads the backend into treating the application version as the library instrumentation version.

### 4.2 When the Version Is Unknown

If a library does not have a reliable version, you can use the API overload that takes only the scope name so the SDK records an unspecified version according to its convention. Do not assign `latest`, `unknown-build`, or an arbitrary string just to keep the version field non-empty.

If build metadata such as a commit SHA is available, use it as the version only when the organization has a clear convention and can interpret that value. Never use version as a substitute for trace ID, build ID, or deployment ID.

### 4.3 Version Must Be Stable Within a Release

Do not derive the version from startup timestamps or request timestamps. The scope version should stay consistent for all telemetry emitted by the same instrumentation release. If the version changes constantly per request, data fragments across many scopes and becomes hard to compare.

## 5. Creating a Tracer with Scope Name and Version

The OpenTelemetry API lets you obtain a Tracer by instrumentation scope name and version:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class OrdersInstrumentation {
    private static final String SCOPE_NAME =
        "com.example.orders.instrumentation";

    private static final String SCOPE_VERSION = "2.4.1";

    private final Tracer tracer;

    public OrdersInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            SCOPE_NAME,
            SCOPE_VERSION
        );
    }
}
~~~

The name and version are declared stably at the library level. The Tracer is reused across operations instrumented by the library.

Example creating a span:

~~~java
Span span = tracer.spanBuilder("orders.validate")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validationService.validate(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Spans created from this Tracer carry the declared instrumentation scope. Scope metadata is attached to telemetry by the SDK; there is no need to manually add `instrumentation.scope.name` or `instrumentation.scope.version` as span attributes.

### 5.1 One Tracer for Multiple Operations

An instrumentation library can create multiple span names under the same Tracer:

~~~java
public void loadOrder(String orderId) {
    Span span = tracer.spanBuilder("orders.load").startSpan();
    // Handle span lifecycle.
}

public void validateOrder(Order order) {
    Span span = tracer.spanBuilder("orders.validate").startSpan();
    // Handle span lifecycle.
}

public void persistOrder(Order order) {
    Span span = tracer.spanBuilder("orders.persist").startSpan();
    // Handle span lifecycle.
}
~~~

Sharing the scope indicates that all three operations were emitted by the same instrumentation component. Span names still distinguish the individual functions. In production code, use a shared helper to ensure exceptions, Scope, and `span.end()` are properly managed.

## 6. Using the Same Scope Identity for Meter and Logger

Instrumentation scope applies not only to traces. OpenTelemetry Metrics and Logs also carry scope information to identify the component emitting telemetry.

Example:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.trace.Tracer;

public final class OrdersTelemetry {
    private static final String SCOPE_NAME =
        "com.example.orders.instrumentation";
    private static final String SCOPE_VERSION = "2.4.1";

    private final Tracer tracer;
    private final Meter meter;
    private final Logger logger;

    public OrdersTelemetry(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            SCOPE_NAME, SCOPE_VERSION
        );
        this.meter = openTelemetry.getMeter(
            SCOPE_NAME, SCOPE_VERSION
        );
        this.logger = openTelemetry.getLogsBridge().get(
            SCOPE_NAME, SCOPE_VERSION
        );
    }
}
~~~

Using the same name/version across signals emitted by the same instrumentation library helps the backend identify the source consistently. However, the scope identity must accurately reflect the emitting library. If a separate component has an independent release lifecycle, it may need its own scope name/version.

### 6.1 Avoid Confusing Logger Scope with Logging Frameworks

The OpenTelemetry Logger scope identifies the instrumentation library emitting a LogRecord via the Logs API. It is not necessarily the same as a logger name in SLF4J, Logback, or Log4j. Logging frameworks may name loggers by class, package, or category; OpenTelemetry scope is separate metadata.

If using an appender/bridge that forwards framework logs to OpenTelemetry, check which scope the integration assigns. Do not assume the framework logger name automatically becomes the instrumentation scope name.

## 7. Libraries Should Receive the OpenTelemetry API, Not Own the SDK

An instrumentation library is responsible for creating telemetry for operations it understands. It should usually depend on the OpenTelemetry API and receive an `OpenTelemetry` instance from the application or framework.

Do not create `SdkTracerProvider`, `SdkMeterProvider`, `SdkLoggerProvider`, exporters, or a global SDK inside a shared library. Those components belong to the host application's configuration, which controls the Resource, sampling, exporters, endpoints, and lifecycle.

Constructor injection example:

~~~java
public final class InventoryClientInstrumentation {
    private final Tracer tracer;

    public InventoryClientInstrumentation(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory.client",
            "1.8.0"
        );
    }
}
~~~

This approach lets the application control the SDK and share the same provider across multiple libraries. If a library creates its own SDK, telemetry may be routed to a different exporter, use a different Resource, or fail to share Context with the current trace.

### 7.1 Do Not Register GlobalOpenTelemetry Yourself

A library should not call `GlobalOpenTelemetry.set(...)` to replace the application's global SDK. Global registration belongs to the application or agent bootstrap responsibility. Mutating the global instance can conflict with the Java agent, Spring Boot starter, or another integration.

If the library API needs an instance, accept it via constructor/factory. If the library is designed for an environment with a global accessor, use it according to a clear contract without altering global state.

## 8. One Scope or Multiple Scopes?

Choose scopes based on component boundaries and release lifecycles.

| Scenario | Approach |
|---|---|
| One library emits spans, metrics, and logs | Use the same scope name/version for signals emitted by that library |
| One library has multiple classes contributing instrumentation | Share one scope; distinguish operations using span names and attributes |
| Two independent libraries in the same service | Each library has its own scope |
| One library has independently released instrumentation modules | Separate scopes can be used per module |
| Multiple instrumentation versions coexist | Keep the version matching whichever release actually emitted the telemetry |
| Differing only by service environment | Keep the scope name/version; describe environment in Resource |

Do not create a scope per class if those classes are merely internal implementation details of the same instrumentation library. Likewise, do not merge multiple independent libraries into one scope simply because they run in the same service.

### 8.1 Scope Name Is Not a Strict Hierarchy

A scope name can use a package-style prefix for readability, but backends do not necessarily interpret dots as a parent-child structure. Do not rely on naming such as `com.example.orders.http` and `com.example.orders.db` expecting the backend to automatically aggregate them under a parent scope `com.example.orders`.

To group telemetry by service, use Resource. To group by operation, use span names or attributes. The scope name solely identifies the instrumentation source.

## 9. Semantic Conventions and Schema URL

The scope name/version tells you which library produced telemetry. Semantic conventions define the names and meanings of attributes, span names, and metric names so different systems interpret data consistently.

For example, an HTTP client library should follow HTTP semantic conventions instead of inventing arbitrary keys for method, status code, or server address. Scope identity does not replace semantic conventions.

An instrumentation scope can include a schema URL when telemetry conforms to an established schema. The schema URL tells the backend or transformation components which schema version is applied. Do not use scope version in place of schema URL: the library version and the semantic schema version are two distinct concepts.

~~~text
Instrumentation scope:
  name = com.example.orders.http-client
  version = 2.4.1
  schema_url = https://opentelemetry.io/schemas/...
~~~

Only declare a schema URL when the instrumentation truly conforms to that schema and the API/SDK in use supports specifying that field. Do not fabricate URLs or use the schema URL as the artifact version.

## 10. Verifying Scope in Exported Telemetry

After the application emits telemetry, you can inspect the instrumentation scope in the backend or received OTLP data.

A trace span typically carries scope metadata similar to:

~~~text
Resource:
  service.name = orders-api
  service.version = 5.2.0

Scope:
  name = com.example.orders.http-client
  version = 2.4.1

Span:
  name = HTTP POST
  trace_id = ...
  span_id = ...
~~~

When the scope name/version is unexpected, check where the Tracer/Meter/Logger is created. If the library creates a Tracer with the name-only overload, the SDK may record an empty version. If each module creates a Tracer with a different name, the backend will show multiple scopes.

### 10.1 Testing with the In-Memory SDK

You can use the SDK testing artifact and `InMemorySpanExporter` to verify spans are created accurately. For SDK versions providing the `InstrumentationScopeInfo` API, check the scope on `SpanData`:

~~~java
import io.opentelemetry.sdk.common.InstrumentationScopeInfo;

SpanData spanData = inMemoryExporter.getFinishedSpanItems().get(0);

InstrumentationScopeInfo scopeInfo =
    spanData.getInstrumentationScopeInfo();

assertThat(scopeInfo.getName())
    .isEqualTo("com.example.orders.instrumentation");

assertThat(scopeInfo.getVersion())
    .isEqualTo("2.4.1");
~~~

This example demonstrates the assertion portion; tests must configure `SdkTracerProvider` with `SimpleSpanProcessor` and `InMemorySpanExporter`, create a span via the Tracer with the declared scope, and end the span before reading the exporter. The test API artifact version must align with the OpenTelemetry SDK in use.

### 10.2 Checking Consistency Across Signals

If the same library emits traces, metrics, and logs, verify that all three signals carry appropriate scope identities. Do not verify only spans, because metric streams and log records have their own scope metadata.

You can inspect this using the Collector debug exporter in development environments or query metadata in the backend. In production, avoid enabling full-payload debug export at levels that risk exposing sensitive data or adding heavy load.

## 11. Interacting with the Java Agent and Other Instrumentation

An application may simultaneously use the Java agent and manual instrumentation. The agent can create spans for HTTP clients, databases, or frameworks; an internal library can create its own business spans. Each source can have a different instrumentation scope.

Scopes help identify the emitting source, though they do not automatically eliminate duplicate instrumentation. If both the Java agent and a library instrument the same HTTP call, two spans covering the same operation may appear. Inspect the span name, parent-child relationship, scope name, and active instrumentation paths.

Example distinction:

~~~text
Scope: io.opentelemetry.javaagent.http
Span: HTTP POST

Scope: com.example.orders.business
Span: orders.submit
~~~

Two spans can be valid if one describes the HTTP client call and the other describes the order submission business operation. However, if both represent the exact same HTTP client operation, review the instrumentation to eliminate duplication.

Do not use scope names to disguise or rename telemetry sources to make duplicates disappear. Resolve the issue in agent configuration or instrumentation code.

## 12. Common Naming and Versioning Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Backend shows too many scopes | Scope name includes request, tenant, or instance IDs | Use a stable library-level name |
| Scope version is always empty | Tracer obtained using name-only overload or version omitted | Pass artifact version if known |
| Scope version equals service.version | Application version used by mistake | Use the instrumentation library's version |
| Same library emits many near-identical scopes | Each class chooses its own scope name | Unify scope identity at the library level |
| Cannot distinguish two instrumentation libraries | Both share the same scope name | Use distinct namespaces for each library |
| Scope name changes across environments | Environment or hostname concatenated into name | Move environment/instance into Resource |
| Logs have a different scope from traces | Logger created from another provider or integration | Check the OpenTelemetry instance and bridge/appender |
| Version change not visible in backend | Backend has not received new telemetry or query hides scope metadata | Inspect OTLP payload and rollout timing |
| Duplicate spans still exist | Confusing scope metadata with deduplication mechanisms | Inspect agent, starter, and manual instrumentation |

## 13. Scope Setup Workflow for a Java Library

When developing an instrumentation library:

1. Identify which component is responsible for emitting telemetry.
2. Choose a stable scope name within a namespace controlled by the library.
3. Choose the scope version matching the release version of the instrumentation artifact.
4. Do not use `service.version`, environment, or request IDs as scope version/name.
5. Create Tracer, Meter, and Logger from the same OpenTelemetry instance if they belong to the same library.
6. Receive the OpenTelemetry API from the application; do not create SDKs/exporters/global providers.
7. Use span names and semantic attributes to describe operations.
8. If schema URL is supported and truly applies, declare the appropriate schema URL.
9. Test scope metadata across traces, metrics, and logs.
10. Verify coexistence with the Java agent or starter to catch duplicate instrumentation.
11. Keep scope identity stable across releases and update the version when the instrumentation library is upgraded.

Instrumentation scope name and version are small but important pieces of metadata for tracing telemetry back to its source. The name identifies the instrumentation library or component; the version identifies the release of that component itself. By keeping them separate from Resource and span attributes, using a consistent identity across signals owned by the same library, and avoiding dynamic values, backends can classify traces, metrics, and logs clearly in Java/Spring Boot systems.
