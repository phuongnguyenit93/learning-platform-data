# Wrapping Callbacks with a Decorator for Control and Observability

In Spring AI, `ToolCallback` combines two responsibilities in a single contract: providing the tool definition to the model and executing the tool when the application receives a call request. When a tool has already been created with `MethodToolCallback`, `FunctionToolCallback`, or MCP, you often still need to add permission checks, execution timing, outcome recording, and rate limiting.

A decorator lets you wrap an existing `ToolCallback` to add those behaviors without rewriting the business logic. The decorator forwards the definition, metadata, and invocation to the inner callback while placing control and observability around execution. This creates a shared extension point across multiple tool types while preserving the contract seen by the model.

## 1. Which Extension Points Does ToolCallback Have?

In Spring AI, `ToolCallback` has these main methods:

| Method | Responsibility |
| --- | --- |
| `getToolDefinition()` | Returns the name, description, and input JSON Schema seen by the model |
| `getToolMetadata()` | Returns metadata controlling how the tool is handled, such as `returnDirect` |
| `call(String toolInput)` | Executes the tool with JSON arguments |
| `call(String toolInput, ToolContext toolContext)` | Executes the tool with JSON arguments and application-supplied context |

`MethodToolCallback`, `FunctionToolCallback`, and MCP callbacks all implement this same contract. Therefore, a decorator accepting `ToolCallback` can wrap different implementations without knowing whether the internals were built from annotations, functions, or remote connections.

Two details must be preserved when writing a decorator:

1. **Forward metadata.** `getToolMetadata()` may carry `returnDirect`. If the decorator does not forward this method, the original callback's metadata can be replaced by default metadata and alter the result-return flow.
2. **Forward ToolContext.** In the Spring AI API, the `call(String, ToolContext)` overload has a default implementation that may fall back to `call(String)` if a callback does not override it. The decorator must override this overload itself and pass the exact `ToolContext` down to the inner callback; otherwise, principal, tenant, or correlation ID supplied by the application can be lost.

## 2. How a Decorator Differs from Writing ToolCallback from Scratch

When writing a brand-new `ToolCallback`, the new class must supply its own `ToolDefinition`, metadata, and execution logic. That approach fits when building a tool with a custom protocol or execution source.

A decorator reuses an existing callback. It does not re-parse JSON, generate a new schema, or replace the business function. It simply wraps the call path to add behaviors such as:

- Authorizing permissions based on tool name and `ToolContext`.
- Recording call counts, execution duration, and success/failure outcomes.
- Recording audit events with the minimal required fields.
- Enforcing rate limits, timeouts, or circuit breakers for remote services.
- Standardizing error handling before handing errors back to Spring AI's orchestration mechanism.

The diagram below shows where the decorator sits:

```mermaid
flowchart TD
    A[ToolCallingManager] --> B[Decorated ToolCallback]
    B --> C[Metrics / Audit / Trace]
    C --> D[Authorization check]
    D --> E[Underlying callback]
    E --> F[Business service or MCP]
    F --> E
    E --> D
    D --> B
    B --> A
```

The model only receives the `ToolDefinition` of the registered callback. When the decorator forwards `getToolDefinition()` and `getToolMetadata()`, the tool name, description, schema, and metadata remain intact.

## 3. Implementing an Observability and Authorization Decorator

The following example wraps any callback with an authorizer and an observer. The observer receives only the tool name, duration, and error type; it does not receive raw input or output so sensitive data cannot be logged accidentally.

```java
package com.example.ai.tooling;

import java.time.Duration;
import java.util.Objects;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class ObservedToolCallback implements ToolCallback {

    private static final Logger log =
            LoggerFactory.getLogger(ObservedToolCallback.class);

    private final ToolCallback delegate;
    private final ToolCallAuthorizer authorizer;
    private final ToolCallObserver observer;

    public ObservedToolCallback(
            ToolCallback delegate,
            ToolCallAuthorizer authorizer,
            ToolCallObserver observer) {
        this.delegate = Objects.requireNonNull(delegate);
        this.authorizer = Objects.requireNonNull(authorizer);
        this.observer = Objects.requireNonNull(observer);
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return execute(toolInput, null);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        return execute(toolInput, toolContext);
    }

    private String execute(String toolInput, ToolContext toolContext) {
        String toolName = getToolDefinition().name();
        long startedAt = System.nanoTime();

        try {
            authorizer.authorize(toolName, toolContext);

            String result = toolContext == null
                    ? delegate.call(toolInput)
                    : delegate.call(toolInput, toolContext);

            observeSuccess(toolName, elapsedSince(startedAt));
            return result;
        }
        catch (RuntimeException exception) {
            observeFailure(
                    toolName,
                    elapsedSince(startedAt),
                    exception.getClass().getSimpleName());
            throw exception;
        }
    }

    private Duration elapsedSince(long startedAt) {
        return Duration.ofNanos(System.nanoTime() - startedAt);
    }

    private void observeSuccess(String toolName, Duration duration) {
        try {
            observer.onSuccess(toolName, duration);
        }
        catch (RuntimeException observerFailure) {
            log.warn("Tool observer failed after successful execution: {}", toolName);
        }
    }

    private void observeFailure(
            String toolName, Duration duration, String errorType) {
        try {
            observer.onFailure(toolName, duration, errorType);
        }
        catch (RuntimeException observerFailure) {
            log.warn("Tool observer failed while recording execution failure: {}", toolName);
        }
    }

    public interface ToolCallAuthorizer {
        void authorize(String toolName, ToolContext toolContext);
    }

    public interface ToolCallObserver {
        void onSuccess(String toolName, Duration duration);

        void onFailure(String toolName, Duration duration, String errorType);
    }
}
```

The class above does four critical things:

- Returns `ToolDefinition` and `ToolMetadata` verbatim from the underlying callback.
- Overrides both `call(...)` overloads so `ToolContext` is never dropped.
- Enforces authorization before invoking the underlying callback.
- Measures duration and records status after execution; if the observer throws a runtime error, the decorator logs a warning and preserves the business outcome.

The decorator only catches `RuntimeException` to record telemetry and then rethrows that exact exception. It does not turn errors into fake result strings, swallow exceptions, or disrupt the error-handling mechanism the application configured for Spring AI. For severe failures like `Error`, the class does not attempt to continue handling.

## 4. Writing an Authorizer Based on Trusted Context

The model can propose a tool call and provide JSON arguments, but it must never decide the user's identity or permissions. The authorizer must retrieve the principal, tenant, or scope from the `ToolContext` populated by the application after authentication.

Simple example authorizing a group of order-reading tools:

```java
package com.example.ai.tooling;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
class OrderToolAuthorizer implements ObservedToolCallback.ToolCallAuthorizer {

    private final ToolPermissionService permissionService;

    OrderToolAuthorizer(ToolPermissionService permissionService) {
        this.permissionService = permissionService;
    }

    @Override
    public void authorize(String toolName, ToolContext toolContext) {
        if (toolContext == null || toolContext.getContext() == null) {
            throw new AccessDeniedException("Missing authenticated user context");
        }

        Object principal = toolContext.getContext().get("principalId");
        Object tenant = toolContext.getContext().get("tenantId");

        if (!(principal instanceof String principalId) || principalId.isBlank()
                || !(tenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new AccessDeniedException("Invalid user context");
        }

        permissionService.assertCanInvoke(principalId, tenantId, toolName);
    }
}
```

`ToolPermissionService` is an application-defined policy service; it checks whether the principal and tenant are permitted to invoke that tool name. `principalId` and `tenantId` must be supplied by the application's authentication layer; never take those values from model-generated JSON arguments.

Checking at the decorator is a boundary guard around the callback. The business service must still verify permissions on individual resources, such as whether the user is allowed to read the exact requested order. Checking permissions at both layers prevents a permitted tool from mistakenly accessing a record belonging to another tenant.

## 5. Timing, Metrics, and Auditing Without Leaking Data

The observer can integrate with Micrometer, OpenTelemetry, or a dedicated audit system. Useful diagnostic fields to record include:

| Field | Purpose |
| --- | --- |
| Tool name | Distinguishes which tool was called |
| Outcome | Counts success, denied, failure, or timeout |
| Duration | Tracks latency and detects slow tools |
| Correlation/trace ID | Links the tool call to the broader request and trace |
| Error type | Groups failures without logging input content |
| Authenticated actor/tenant | Audits access when retention policy allows storing it |

Do not log raw `toolInput`, full results, prompts, tokens, passwords, access keys, or personal data by default. If a business identifier must be audited, select the minimal field, mask/encrypt as needed, and enforce retention limits. Metrics labels must have low cardinality: use fixed tool names and outcomes; avoid putting user IDs, tenant IDs, request IDs, or parameter values into labels.

Example observer using Micrometer:

```java
import java.time.Duration;

import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
class MicrometerToolCallObserver implements ObservedToolCallback.ToolCallObserver {

    private final MeterRegistry meterRegistry;

    MicrometerToolCallObserver(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public void onSuccess(String toolName, Duration duration) {
        record(toolName, duration, "success");
    }

    @Override
    public void onFailure(String toolName, Duration duration, String errorType) {
        record(toolName, duration, "failure");
    }

    private void record(String toolName, Duration duration, String outcome) {
        meterRegistry.counter(
                "spring.ai.tool.calls",
                "tool", toolName,
                "outcome", outcome).increment();

        meterRegistry.timer(
                "spring.ai.tool.duration",
                "tool", toolName,
                "outcome", outcome).record(duration);
    }
}
```

In the example, `toolName` is the static tool name declared at registration, not an arbitrary user-supplied string. If a tool name could contain dynamic values, normalize or map it to a fixed set of labels. You can add a separate `denied` outcome if the authorizer throws a distinct authorization exception and the observer classifies that exception.

Metrics and audits serve different purposes. Metrics support trends and alerting and should not contain granular identities. Audits support tracing specific actions and require stricter read access controls and retention policies. `ToolCallObserver` in the example is designed for non-essential, fail-open telemetry. If auditing is a mandatory business requirement, implement a dedicated audit gate before side effects or use a transactional outbox; do not place mandatory auditing inside an observer that swallows errors. A fail-closed policy must be decided before the business action begins, because an audit write failure after a transaction completes cannot automatically roll back side effects.

## 6. Wiring the Decorator with the Underlying Callback in Spring

You can build the underlying callback from `FunctionToolCallback` and wrap it before exposing it as a bean. Register only the wrapped callback for that tool, avoiding publishing both the raw callback and the decorator in the tool list under the same name.

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderToolConfiguration {

    @Bean
    ToolCallback lookupOrderTool(
            OrderService orderService,
            OrderToolAuthorizer authorizer,
            MicrometerToolCallObserver observer) {

        ToolCallback delegate = FunctionToolCallback
                .builder("lookupOrder", orderService::lookup)
                .description("Look up the status of an order that the current user is permitted to view")
                .inputType(OrderLookupRequest.class)
                .build();

        return new ObservedToolCallback(delegate, authorizer, observer);
    }
}
```

Then pass the wrapped bean into a request:

```java
import java.util.Map;

String answer = chatClient.prompt()
        .user(question)
        .tools(lookupOrderTool)
        .toolContext(Map.of(
                "principalId", authenticatedPrincipalId,
                "tenantId", authenticatedTenantId,
                "correlationId", correlationId))
        .call()
        .content();
```

`OrderLookupRequest`, `OrderService`, and the `ChatClient` bean belong to the application. `authenticatedPrincipalId`, `authenticatedTenantId`, and `correlationId` must come from the authenticated request context. If using Spring AI 1.x APIs, check the callback registration method against your pinned version; what stays constant is that `ChatClient` receives the wrapped callback.

When Spring auto-discovers `ToolCallback` beans, avoid exposing both the underlying callback and the wrapped callback simultaneously if they share the same tool name. Two definitions with the same name can cause errors or make tool resolution ambiguous. Creating the delegate inside a factory method as shown above ensures only one callback is published.

## 7. Ordering Multiple Decorators

A callback can be wrapped in multiple layers. The order must reflect each layer's responsibility and desired effect:

```mermaid
flowchart TD
    A[Tool call] --> B[Metrics / tracing]
    B --> C[Authorization]
    C --> D[Rate limit]
    D --> E[Timeout / circuit breaker]
    E --> F[Underlying callback]
    F --> G[Service or remote system]
```

- **Metrics/tracing on the outside** to record rejected requests, wait times, and errors from inner layers.
- **Authorization before execution** so invalid requests never reach the service.
- **Rate limit** before calling a remote system to cap load per authenticated principal or tenant. Never use model-claimed values as the rate-limit key.
- **Timeout/circuit breaker** close to the remote dependency to isolate network failures or unavailable services.
- **Underlying callback at the innermost layer** to execute business logic.

Retries require separate consideration. Retry only idempotent operations or operations protected by an idempotency key. If a tool creates orders, transfers funds, or sends notifications, blind retries can repeat the same action multiple times. Circuit breakers and timeouts must also be tuned to the target service's SLA rather than sharing a single value across all tools.

If you only need Spring AI's standard metrics, tracing, or observations, check the built-in instrumentation before writing a custom decorator to avoid double counting. Custom decorators shine when you need per-tool policies, custom redaction, business auditing, or specialized error handling.

## 8. Error Handling and Preserving Callback Semantics

A decorator should distinguish policy errors, input errors, and service execution errors. This classification keeps telemetry meaningful and preserves Spring AI's error handling.

| Scenario | Recommended Decorator Behavior |
| --- | --- |
| Insufficient permissions | Do not invoke delegate; record denied outcome; throw authorization error |
| Invalid JSON or parameters | Let underlying callback/validation handle it; record input error; preserve exception |
| Business service rejects | Record error type; rethrow exception or business result per underlying contract |
| Timeout or connection failure | Record system error; apply configured timeout/circuit breaker |
| Observer/metrics failure | For non-essential telemetry, isolate observer failure so the tool result is unchanged |
| Mandatory audit failure | Apply fail-open/fail-closed per defined business requirements |

Do not catch every exception and return a string such as `"An error occurred"` if the application relies on `ToolExecutionExceptionProcessor`. Turning exceptions into plain-text success results can mislead the model into thinking the tool succeeded and continuing reasoning on untrustworthy output. If errors need to be mapped to safe messages for the model, configure that in the proper application/Spring AI error-handling layer and preserve internal error codes for logs, traces, or audits.

Nor should a decorator unintentionally alter `ToolDefinition`. Changing the tool name or schema when you only meant to add metrics can prevent a model's request from matching the callback resolved at runtime. Passing `getToolDefinition()` through unchanged is the safe choice for an observability wrapper.

## 9. Testing the Decorator

Tests should verify both the added behavior and the forwarded contract. Use a mock callback to test the decorator independently of the model and remote services.

| Case | What to Verify |
| --- | --- |
| Tool definition | `getToolDefinition()` returns the same definition from delegate |
| Metadata | `getToolMetadata()` preserves `returnDirect` and other metadata |
| Call without context | `call(String)` forwards input exactly once to delegate |
| Call with context | `call(String, ToolContext)` passes the exact context object to the matching overload |
| Success | Observer receives tool name and duration; delegate result is returned intact |
| Denied | Delegate is not invoked; observer records failure/denied |
| Delegate throws | Observer records error type; same exception is rethrown |
| Observer throws | Callback result remains intact for fail-open telemetry |
| Sensitive data | Input/output never appears in logs or metrics labels |
| Concurrent calls | No state from one invocation leaks into another |

Example unit test with Mockito:

```java
import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void forwardsToolContextToDelegate() {
    ToolContext context = new ToolContext(Map.of("tenantId", "tenant-test"));
    when(delegate.getToolDefinition()).thenReturn(toolDefinition);
    when(delegate.getToolMetadata()).thenReturn(toolMetadata);
    when(delegate.call("{\"orderId\":\"ORD-1\"}", context))
            .thenReturn("{\"status\":\"SHIPPED\"}");

    ObservedToolCallback callback =
            new ObservedToolCallback(delegate, authorizer, observer);

    String result = callback.call("{\"orderId\":\"ORD-1\"}", context);

    assertThat(result).isEqualTo("{\"status\":\"SHIPPED\"}");
    verify(delegate).call("{\"orderId\":\"ORD-1\"}", context);
    verify(authorizer).authorize(toolDefinition.name(), context);
    verify(observer).onSuccess(eq(toolDefinition.name()), any(Duration.class));
}
```

This test assumes `delegate`, `toolDefinition`, `toolMetadata`, `authorizer`, and `observer` are initialized with appropriate Mockito fixtures. Add tests verifying that metadata is forwarded and that the delegate is never invoked when the authorizer denies access.

## 10. Pre-Production Checklist for Using a Decorator

- [ ] Decorator forwards `ToolDefinition` and `ToolMetadata`.
- [ ] Both `call(...)` overloads are overridden; `ToolContext` is forwarded intact.
- [ ] Authorization runs before the underlying callback and relies on application-supplied context.
- [ ] Business service still checks permissions on each individual resource.
- [ ] Metrics have low cardinality and contain no inputs, outputs, or dynamic identities.
- [ ] Logs and audits have explicit redaction, retention, and access policies.
- [ ] Observer does not alter results when non-essential telemetry fails.
- [ ] Errors from the delegate are recorded and rethrown rather than turned into fake success results.
- [ ] Retries apply only to safe/idempotent operations.
- [ ] Only the wrapped callback is registered for each tool name.
- [ ] Unit tests cover context, metadata, authorization, errors, and concurrent calls.

A decorator is a wrapper around `ToolCallback` that lets you apply consistent control and observability policies across many tool types. By forwarding the definition, metadata, and `ToolContext` accurately while preserving the underlying callback's results and errors, the application can add authorization, metrics, tracing, and auditing without changing the tool contract used by the model.

## References

- [Spring AI — Tool Calling and ToolCallback](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — ToolCallback and Tool Definition](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [ToolCallback API](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/ToolCallback.html)
- [ToolMetadata API](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/metadata/ToolMetadata.html)
