# Testing ToolCallback and ToolContext Directly

When developing tool calling with Spring AI, you should not start every test case with a `ChatClient` connected to a real model. When the goal is to verify that a tool generates the right schema, parses arguments properly, converts results to a `String`, receives the tenant/actor from `ToolContext`, and invokes the right business service, you can test `ToolCallback` directly inside the JVM.

In Spring AI 2.1.0, `ToolCallbacks.from(...)` converts objects containing `@Tool` methods into `ToolCallback` instances. Each callback exposes `getToolDefinition()`, `getToolMetadata()`, and the two `call(String)` / `call(String, ToolContext)` methods. Therefore, a unit test can supply JSON arguments directly to the callback, build a `ToolContext`, mock the service with Mockito, and assert the response `String` with Jackson. No API keys, model providers, prompts, or advisor loops are needed.

Key distinction: **direct tests prove the callback behaves correctly for a given input; they do not prove the model will choose that callback**. Model selection, `ToolCallingAdvisor`, `ToolCallingManager`, and multi-turn loops belong to separate test boundaries.

## Lesson Goals and Scope

After this lesson, you should be able to write tests covering:

- Inspecting `ToolDefinition`: name, description, JSON input schema, and required/optional fields.
- Calling `ToolCallback.call(json, context)` and verifying the exact arguments delivered to the service.
- Confirming `ToolContext` is passed out-of-band and never appears in model-generated arguments.
- Verifying output serialization, business results, and that no sensitive metadata leaks.
- Testing missing context, wrong tenant, insufficient permissions, missing/wrong-type arguments, and exceptions.
- Separating internal callback errors from how `ToolCallingManager` formats errors for the model.
- Testing manually constructed callbacks or `FunctionToolCallback` where needed.
- Keeping tests fast, pinpointing failure causes, and avoiding real side effects.

This lesson uses JUnit Jupiter 5, AssertJ, Mockito, and Jackson alongside Spring AI 2.1.0 APIs. The examples are architectural test templates; adapt package names, dependencies, and types to match your codebase.

## Separating Test Layers

~~~mermaid
flowchart TD
    A[Golden JSON arguments] --> B[ToolCallback.call]
    C[Test ToolContext] --> B
    B --> D[Parse and bind to Java parameters]
    D --> E[@Tool method or Function callback]
    E --> F[Mockito fake / application service]
    F --> G[Result DTO]
    G --> H[ToolCallResultConverter]
    H --> I[String tool result]
    I --> J[AssertJ and Jackson assertions]
    K[ToolDefinition and ToolMetadata] --> L[Contract assertions]
~~~

| Test type | What actually runs | What it proves |
|---|---|---|
| Service unit test | Java service and fake dependencies | Business rules, validation, authorization, mapping |
| Direct ToolCallback test | Real callback + method/functional tool + mocked service | JSON binding, ToolContext, converter, schema, and callback errors |
| ToolCallingManager test | Manager + callbacks + ChatResponse with tool calls | Dispatch by name, tool response messages, error processor, and returnDirect |
| ChatClient/Advisor integration test | Advisor loop and fake/stub ChatModel | Multi-round tool orchestration, history, and final answer |
| Provider contract/e2e test | Real model/provider with sandbox services | Whether the model reliably selects tools, forms arguments, and answers |

This forms a testing pyramid: direct callback tests run most frequently because they are fast and deterministic; integration and e2e tests are fewer and target boundaries outside the callback itself.

## Minimal APIs to Know

~~~java
public interface ToolCallback {
    ToolDefinition getToolDefinition();

    ToolMetadata getToolMetadata();

    String call(String toolInput);

    String call(String toolInput, ToolContext toolContext);
}
~~~

`ToolDefinition` is the contract visible to the model: name, description, and `inputSchema` (a JSON Schema represented as a `String`). `ToolMetadata` holds orchestration flags such as `returnDirect` and confirmation requirements. `call(String, ToolContext)` executes the callback with JSON input and internal context.

Create callbacks from an object containing `@Tool`:

~~~java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);
ToolCallback callback = callbacks[0];

String result = callback.call(
        "{\"orderId\":\"ORD-100\"}",
        new ToolContext(Map.of(
                "tenantId", "tenant-a",
                "actorId", "user-7"
        ))
);
~~~

`ToolContext` lives in package `org.springframework.ai.chat.model`. Its constructor accepts a `Map<String, Object>` and exposes `getContext()` as an unmodifiable view. That does not make mutable objects placed inside the map immutable; use simple, immutable values in both tests and production.

**Do not call `ChatModel.call()` inside direct callback tests.** In Spring AI 2.x, `ChatModel` directly only produces tool call requests; it does not execute callbacks automatically. `ChatClient` with `ToolCallingAdvisor` manages the model/tool loop. Direct tests bypass both and validate the callback contract itself.

## Preparing an Authorized Business Fixture

Consider an order status lookup use case. The model supplies only `orderId`; tenant and actor must come from the application via `ToolContext`.

~~~java
public record OrderSnapshot(
        String orderId,
        String status,
        String trackingCode) {
}

public interface OrderQueryService {
    OrderSnapshot findAuthorized(
            String orderId,
            String tenantId,
            String actorId);
}

public final class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Read order status by order ID without modifying data")
    public OrderSnapshot getOrderStatus(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext toolContext) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }

        if (toolContext == null) {
            throw new IllegalArgumentException("Missing tool context");
        }

        Object tenantId = toolContext.getContext().get("tenantId");
        Object actorId = toolContext.getContext().get("actorId");
        if (!(tenantId instanceof String tenant) || tenant.isBlank()
                || !(actorId instanceof String actor) || actor.isBlank()) {
            throw new IllegalArgumentException("Missing trusted identity");
        }

        return orderQueryService.findAuthorized(orderId, tenant, actor);
    }
}
~~~

Top-level `public` types in this example should be placed in separate matching Java files; the test class in the sections below belongs in its own test file. The tool method delegates to the service rather than querying a database directly. `findAuthorized` is where the application checks that the target record actually belongs to the tenant and that the actor is authorized to read it; verifying non-empty context values is only the first step, not a substitute for authorization.

From the model's perspective, JSON arguments should contain only:

~~~json
{"orderId":"ORD-100"}
~~~

Never add `tenantId`, `actorId`, or `traceId` to model-generated JSON inputs. Those values are trusted orchestration data provided by the server.

## Test 1: Creating the Callback and Calling It Directly with Context

A JUnit Jupiter test using Mockito verifies the full path from JSON input to the service call:

~~~java
class OrderToolCallbackTest {

    private final ObjectMapper mapper = new ObjectMapper();

    private OrderQueryService orderQueryService;
    private ToolCallback callback;

    @BeforeEach
    void setUp() {
        orderQueryService = Mockito.mock(OrderQueryService.class);
        OrderTools tools = new OrderTools(orderQueryService);
        callback = ToolCallbacks.from(tools)[0];
    }

    @Test
    void executesToolWithTrustedContext() throws Exception {
        when(orderQueryService.findAuthorized(
                "ORD-100", "tenant-a", "user-7"))
                .thenReturn(new OrderSnapshot(
                        "ORD-100", "SHIPPING", "TRK-91"));

        ToolContext context = new ToolContext(Map.of(
                "tenantId", "tenant-a",
                "actorId", "user-7"
        ));

        String json = callback.call(
                "{\"orderId\":\"ORD-100\"}",
                context
        );

        JsonNode result = mapper.readTree(json);
        assertThat(result.path("orderId").asText()).isEqualTo("ORD-100");
        assertThat(result.path("status").asText()).isEqualTo("SHIPPING");
        assertThat(result.path("trackingCode").asText()).isEqualTo("TRK-91");

        verify(orderQueryService).findAuthorized(
                "ORD-100", "tenant-a", "user-7");
        verifyNoMoreInteractions(orderQueryService);
    }
}
~~~

In the test file, include standard static imports: `org.assertj.core.api.Assertions.assertThat`, `org.mockito.Mockito.*`, and annotations `org.junit.jupiter.api.BeforeEach` / `Test`. `ObjectMapper` / `JsonNode` come from `com.fasterxml.jackson.databind`. Subsequent tests are additional methods inside this same test class.

This test proves:

1. The factory reads `@Tool` and creates the callback.
2. The callback parses `orderId` from JSON.
3. `ToolContext` delivers tenant/actor into the Java method.
4. The service is called with the exact three expected arguments.
5. The result record is serialized by the default converter into parseable JSON.
6. No extra service invocations occur.

The tool result is a `String` produced by the callback converter; you do not need `ChatClient.entity()` or a model to re-parse it for verification. Using `ObjectMapper.readTree` avoids coupling assertions to JSON field order.

## Test 2: Verifying ToolDefinition and Input Schema

Direct tests do more than invoke the method; they also confirm what tool is advertised to the model and whether its input schema is accurate:

~~~java
@Test
void advertisesOnlyModelSuppliedArguments() throws Exception {
    ToolDefinition definition = callback.getToolDefinition();

    assertThat(definition.name()).isEqualTo("getOrderStatus");
    assertThat(definition.description())
            .contains("order status");

    JsonNode schema = mapper.readTree(definition.inputSchema());

    assertThat(schema.path("type").asText()).isEqualTo("object");
    assertThat(schema.path("properties").has("orderId")).isTrue();
    assertThat(schema.path("required").toString()).contains("orderId");

    assertThat(schema.path("properties").has("tenantId")).isFalse();
    assertThat(schema.path("properties").has("actorId")).isFalse();
    assertThat(schema.path("properties").has("toolContext")).isFalse();
}
~~~

In production tests, compare schemas using a JSON tree or normalized schema snapshots rather than raw string comparisons sensitive to whitespace or property ordering. When changing a tool's name, description, parameter types, `@ToolParam(required = false)`, or other schema annotations, tests should catch unintended breaking changes immediately.

A valid schema helps the model form arguments, but **does not prove the service validates business rules**. Cases like nonexistent order IDs or cross-tenant orders must still be tested at the service/callback level.

### Asserting orchestration metadata separately

~~~java
@Test
void keepsFrameworkMetadataExplicit() {
    ToolMetadata metadata = callback.getToolMetadata();
    assertThat(metadata).isNotNull();
    assertThat(metadata.returnDirect()).isFalse();
}
~~~

If a tool uses `@Tool(returnDirect = true)`, check that flag explicitly. However, calling `callback.call(...)` directly only returns a `String`; it does not run a model loop to demonstrate `returnDirect`. Skipping the subsequent model call must be tested at the `ToolCallingManager`/advisor level.

## Test 3: Missing ToolContext Must Be Rejected

Never allow a tool to default to reading system-wide tenants or picking the first tenant when context is missing. The fixture checks this before touching any repository.

~~~java
@Test
void rejectsMissingContextBeforeCallingService() {
    assertThatThrownBy(() -> callback.call(
            "{\"orderId\":\"ORD-100\"}",
            new ToolContext(Map.of())
    ))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(orderQueryService);
}
~~~

For `MethodToolCallback` backed by a Java method, exceptions thrown by the method are typically wrapped in `ToolExecutionException` (with the cause holding the original exception). This occurs at the callback boundary; **direct tests do not require `ToolExecutionExceptionProcessor`**.

When calling `callback.call(String)` on a method that requires `ToolContext`, the code must also fail safely. When implementing a custom `ToolCallback`, note that the `ToolContext` overload on the interface may have a default implementation delegating to the contextless overload; override it explicitly whenever context handling is required.

### Context supplied but missing a required key

~~~java
@Test
void rejectsContextWithoutActor() {
    ToolContext context = new ToolContext(
            Map.of("tenantId", "tenant-a")
    );

    assertThatThrownBy(() -> callback.call(
            "{\"orderId\":\"ORD-100\"}",
            context
    ))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(orderQueryService);
}
~~~

Check blank strings, wrong types, or `null` according to your policy. Never store a trusted default tenant/actor inside a shared `ToolCallback` instance used across requests.

## Test 4: Validating Tenant and Permissions in the Service

A user might know an order ID belonging to another tenant. Tests must confirm the callback does not turn that order ID into read access.

~~~java
@Test
void rejectsCrossTenantAccess() {
    when(orderQueryService.findAuthorized(
            "ORD-OTHER", "tenant-a", "user-7"))
            .thenThrow(new SecurityException("Not authorized to read order"));

    ToolContext context = new ToolContext(Map.of(
            "tenantId", "tenant-a",
            "actorId", "user-7"
    ));

    assertThatThrownBy(() -> callback.call(
            "{\"orderId\":\"ORD-OTHER\"}", context))
            .isInstanceOf(ToolExecutionException.class)
            .hasCauseInstanceOf(SecurityException.class);

    verify(orderQueryService).findAuthorized(
            "ORD-OTHER", "tenant-a", "user-7");
}
~~~

Here the test verifies that **the callback forwards the exact identity and propagates the authorization error**. Because the service is mocked, it does not prove the real database query filters `tenant_id` properly. You must write a separate integration test for the `OrderQueryService` implementation using data belonging to two tenants.

Never return stack traces, SQL queries, or another tenant's order details in the tool result. If the application wants the model to receive a safe error message, sanitize the message after the policy denies access; never let the callback mask a permission error as a successful response.

## Test 5: Contexts from Two Calls Must Not Bleed Across Requests

A single `ToolCallback` may serve many different requests. It must never store `tenantId` or `actorId` in mutable fields updated on each call, which causes cross-tenant leaks under concurrency.

~~~java
@Test
void usesContextOfEachInvocationIndependently() {
    when(orderQueryService.findAuthorized(
            "ORD-A", "tenant-a", "user-a"))
            .thenReturn(new OrderSnapshot(
                    "ORD-A", "PENDING", "TRK-A"));

    when(orderQueryService.findAuthorized(
            "ORD-B", "tenant-b", "user-b"))
            .thenReturn(new OrderSnapshot(
                    "ORD-B", "SHIPPING", "TRK-B"));

    String first = callback.call(
            "{\"orderId\":\"ORD-A\"}",
            new ToolContext(Map.of(
                    "tenantId", "tenant-a",
                    "actorId", "user-a"))
    );

    String second = callback.call(
            "{\"orderId\":\"ORD-B\"}",
            new ToolContext(Map.of(
                    "tenantId", "tenant-b",
                    "actorId", "user-b"))
    );

    assertThat(first).contains("ORD-A");
    assertThat(second).contains("ORD-B");
    verify(orderQueryService).findAuthorized(
            "ORD-A", "tenant-a", "user-a");
    verify(orderQueryService).findAuthorized(
            "ORD-B", "tenant-b", "user-b");
}
~~~

This sequential test catches bugs where a callback caches the first call's context. It is not enough to prove thread safety. For stateful components or shared services, add concurrent tests using an `ExecutorService` and barrier to overlap two calls, verifying that neither operation receives the other request's tenant/actor.

### ToolContext protects its map from writes

~~~java
@Test
void exposesReadOnlyContextMap() {
    ToolContext context = new ToolContext(Map.of(
            "tenantId", "tenant-a"
    ));

    assertThatThrownBy(() ->
            context.getContext().put("tenantId", "tenant-b"))
            .isInstanceOf(UnsupportedOperationException.class);

    assertThat(context.getContext().get("tenantId"))
            .isEqualTo("tenant-a");
}
~~~

This tests the immutability of the map view, not authorization. Passing `tenant-a` from the test still relies on trusting the caller; in production, identity must come from a server-verified principal/session.

## Test 6: Invalid Arguments and JSON Schema Boundaries

Tests should distinguish two categories of errors:

1. **Invalid format/data types:** malformed JSON syntax, invalid enum values, unparseable numbers, fields incompatible with the Java type.
2. **Invalid business state:** blank `orderId`, order outside tenant, disallowed status, exceeded quota.

Do not treat the input schema as a security control or validator for all business invariants. JSON Schema is sent to the model to guide argument generation; how a callback reacts to specific JSON depends on the converter, Spring AI version, and method signature.

| Test input | Test expectation |
|---|---|
| Valid JSON with `orderId` | Service is called with the exact `orderId`. |
| Malformed JSON | Callback reports an error; no side effects execute. |
| Missing `orderId` | Reject write operations; if framework binds `null`, service must reject it. |
| `orderId` is object/array instead of string | Clearly records parse/bind or input-type validation failure. |
| `orderId` is empty string | Service must enforce business validation rules. |
| JSON includes `tenantId` differing from `ToolContext` | Model-supplied field is never used for authorization decisions. |
| Invalid enum | Clear error; never silently pick a dangerous default. |
| Oversized input payload | Length/resource validation protects callback/service. |

### Testing malformed JSON

~~~java
@Test
void doesNotCallBusinessServiceForMalformedJson() {
    assertThatThrownBy(() -> callback.call(
            "{\"orderId\":",
            new ToolContext(Map.of(
                    "tenantId", "tenant-a",
                    "actorId", "user-7"))
    )).isInstanceOf(RuntimeException.class);

    verifyNoInteractions(orderQueryService);
}
~~~

Do not hardcode every parse error as `ToolExecutionException` in tests without checking the exact implementation and version. Some argument errors may be thrown as another runtime exception before tool logic runs. The key takeaway is that invalid input must not trigger side effects, not that a default error message always contains fixed wording.

### Testing arguments with a spoofed tenant field

~~~java
@Test
void ignoresModelSuppliedTenantForAuthorization() {
    when(orderQueryService.findAuthorized(
            "ORD-100", "tenant-a", "user-7"))
            .thenReturn(new OrderSnapshot(
                    "ORD-100", "SHIPPING", "TRK-91"));

    callback.call(
            """
            {
              "orderId": "ORD-100",
              "tenantId": "tenant-evil",
              "actorId": "admin"
            }
            """,
            new ToolContext(Map.of(
                    "tenantId", "tenant-a",
                    "actorId", "user-7"))
    );

    verify(orderQueryService).findAuthorized(
            "ORD-100", "tenant-a", "user-7");
}
~~~

This test is meaningful only if the current callback tolerates extra JSON fields; some configurations reject unknown fields outright. In that case, failing closed is also safe: tests should accept a controlled rejection and verify the service did not run, rather than forcing the parser to ignore unknown fields.

**Do not turn assertions about how the parser handles extra fields into a security requirement.** Even if the framework ignores extra fields, the application service trusts only the verified `ToolContext`; if the framework rejects them, the callback produces no side effects either.

## Testing Missing Primitive Parameters Explicitly

For methods with optional primitive parameters such as `int`, `long`, or `boolean`, a model omitting the field can behave differently across Spring AI versions. If the argument binds to `null` and reflection attempts to pass it to a primitive, an error may occur before the tool body executes.

Prefer wrapper types (`Integer`, `Long`, `Boolean`) for fields that may be omitted, paired with explicit validation. Add a test like:

~~~java
@Test
void rejectsMissingRequiredArgumentsBeforeAnyWrite() {
    assertThatThrownBy(() -> callback.call(
            "{}",
            new ToolContext(Map.of(
                    "tenantId", "tenant-a",
                    "actorId", "user-7"))
    )).isInstanceOf(RuntimeException.class);

    verifyNoInteractions(orderQueryService);
}
~~~

**Note on the fixture:** If the demo method uses `String` without actively validating `orderId`, JSON missing that field may bind as `null` and reach the mock, causing the test above to fail. The fixture earlier in this lesson intentionally includes this guard:

~~~java
if (orderId == null || orderId.isBlank()) {
    throw new IllegalArgumentException("Missing order ID");
}
~~~

Validation must run before `findAuthorized`. Direct testing exposes validation gaps instead of treating the model schema as sufficient.

## Test 7: FunctionToolCallback with Input DTO and Context

Not every tool is declared with `@Tool`. Spring AI also supports `FunctionToolCallback` for `Function`, `Supplier`, `Consumer`, and `BiFunction`. For tools needing `ToolContext`, `BiFunction` receives both the input DTO and context:

~~~java
public record OrderLookupRequest(String orderId) {
}

BiFunction<OrderLookupRequest, ToolContext, OrderSnapshot> action =
        (request, context) -> {
            String tenantId =
                    (String) context.getContext().get("tenantId");
            String actorId =
                    (String) context.getContext().get("actorId");
            if (tenantId == null || actorId == null) {
                throw new IllegalArgumentException("Missing identity");
            }
            return orderQueryService.findAuthorized(
                    request.orderId(), tenantId, actorId);
        };

ToolCallback functionCallback = FunctionToolCallback
        .builder("lookupOrder", action)
        .description("Look up order status by order ID")
        .inputType(OrderLookupRequest.class)
        .build();

String result = functionCallback.call(
        "{\"orderId\":\"ORD-100\"}",
        new ToolContext(Map.of(
                "tenantId", "tenant-a",
                "actorId", "user-7"))
);
~~~

With this approach, test the `ToolDefinition` generated from `OrderLookupRequest`, JSON deserialization into the record, and `ToolContext` reaching the `BiFunction`. Just like `@Tool`, context must never become a property the model is expected to generate.

If you use a single-argument `Function`, check whether the callback implementation reads `ToolContext` before relying on context. Direct tests catch callbacks that ignore the `ToolContext` overload.

## Test 8: Constructing MethodToolCallback Manually

When you need explicit control over naming, schemas, or dynamic tool registration, you can build `MethodToolCallback` from a `Method` and `ToolDefinition`:

~~~java
Method method = ReflectionUtils.findMethod(
        OrderTools.class,
        "getOrderStatus",
        String.class,
        ToolContext.class
);
assertThat(method).isNotNull();

ToolDefinition definition = ToolDefinitions.builder(method)
        .description("Look up order status with authorization check")
        .build();

MethodToolCallback explicit = MethodToolCallback.builder()
        .toolDefinition(definition)
        .toolMethod(method)
        .toolObject(new OrderTools(orderQueryService))
        .build();

assertThat(explicit.getToolDefinition().name())
        .isEqualTo("getOrderStatus");
~~~

Next, call `explicit.call(json, context)` and compare the result/arguments against callbacks built with `ToolCallbacks.from(...)`. If using a custom `ToolCallResultConverter`, verify the formatter actually runs rather than merely checking setters or builders.

`MethodToolCallback` can invoke private or static methods depending on the API, but when your project relies on Spring transaction/security proxies, distinguish between reflection calling a method and the call passing through a Spring bean proxy. Direct callback tests will not prove transactions apply if the target object was instantiated with `new` or bypassed the proxy.

## Test 9: Testing a Custom Result Converter

Sometimes you need to serialize the result record into a custom string format instead of default JSON. A custom callback must keep that contract stable.

~~~java
ToolCallResultConverter converter = (value, returnType) -> {
    OrderSnapshot snapshot = (OrderSnapshot) value;
    return snapshot.orderId() + "|" + snapshot.status();
};

Method method = ReflectionUtils.findMethod(
        OrderTools.class,
        "getOrderStatus",
        String.class,
        ToolContext.class
);

MethodToolCallback callbackWithConverter = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method)
                .description("Look up order status")
                .build())
        .toolMethod(method)
        .toolObject(new OrderTools(orderQueryService))
        .toolCallResultConverter(converter)
        .build();
~~~

A subsequent test can stub `OrderQueryService` to return an `OrderSnapshot` and assert:

~~~java
String output = callbackWithConverter.call(
        "{\"orderId\":\"ORD-100\"}",
        new ToolContext(Map.of(
                "tenantId", "tenant-a",
                "actorId", "user-7"))
);

assertThat(output).isEqualTo("ORD-100|SHIPPING");
~~~

This example assumes the service is stubbed to return the expected snapshot. A custom converter must never accidentally serialize tenant/actor IDs, session tokens, or internal data. If the tool result is read by a model, use a clear, stable, size-bounded format.

## Direct Callback Tests and ToolExecutionExceptionProcessor

A common misconception is that the callback itself turns exceptions into safe explanations for the model. In reality, there are two distinct boundaries:

~~~mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Callback as ToolCallback
    participant Service as Domain service
    participant Manager as ToolCallingManager
    participant Processor as ToolExecutionExceptionProcessor
    Test->>Callback: call(JSON, ToolContext)
    Callback->>Service: Execute
    Service--xCallback: RuntimeException
    Callback--xTest: ToolExecutionException
    Note over Test,Callback: Direct test stops here
    Manager->>Callback: call(JSON, ToolContext)
    Callback--xManager: ToolExecutionException
    Manager->>Processor: process(error)
    Processor-->>Manager: Safe error text or throw
~~~

Direct tests should assert what the callback throws and whether unintended side effects are prevented. A separate `ToolCallingManager` test should construct a fake `ChatResponse` containing a tool call and verify that the exception processor returns an error tool result or rethrows according to configuration.

In Spring AI 2.1.0, the default processor can forward `RuntimeException` messages as tool responses; the `spring.ai.tools.throw-exception-on-error` property switches whether errors are rethrown to the caller. Therefore:

- Do not expect all exceptions to be converted into strings inside `callback.call(...)`.
- Never use exception text containing stack traces, SQL, secrets, or tenant data as test expectations for model answers.
- Do not assume all malformed JSON errors are wrapped in `ToolExecutionException` across every version.
- Test parse/bind errors, method exceptions, external service failures, and authorization errors separately.
- Whenever changing error policy, re-run tests at both the callback and manager/advisor boundaries.

## Testing Custom Callbacks and Both call Overloads

If your team implements `ToolCallback` directly (such as an MCP proxy, gRPC adapter, or audit wrapper), note that the interface provides a default `call(String, ToolContext)` overload. If left un-overridden, implementations may delegate straight to `call(String)` and silently drop the context.

A contract-preserving wrapper should:

~~~java
public final class DelegatingOrderCallback implements ToolCallback {

    private final ToolCallback delegate;

    public DelegatingOrderCallback(ToolCallback delegate) {
        this.delegate = delegate;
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
        return delegate.call(toolInput);
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        return delegate.call(toolInput, toolContext);
    }
}
~~~

Test the wrapper using a Mockito mock or fake callback to verify:

~~~java
ToolCallback delegate = mock(ToolCallback.class);
ToolContext context = new ToolContext(Map.of(
        "tenantId", "tenant-a"
));
when(delegate.call("{\"orderId\":\"ORD-100\"}", context))
        .thenReturn("{\"ok\":true}");

ToolCallback wrapped = new DelegatingOrderCallback(delegate);
String actual = wrapped.call(
        "{\"orderId\":\"ORD-100\"}", context);

assertThat(actual).isEqualTo("{\"ok\":true}");
verify(delegate).call("{\"orderId\":\"ORD-100\"}", context);
~~~

Also assert `getToolDefinition()` and `getToolMetadata()` to make sure the wrapper does not alter name, schema, or `returnDirect`. Never register both the wrapper and the original under the same name in the tool catalog.

## Testing Side Effects with Fake Repositories or Sandboxes

For tools that update orders, send emails, or process payments, direct callback tests must never touch real services. Use an in-memory fake service storing state changes or a Mockito mock recording invocations, for example:

~~~java
verify(commandService, times(1)).cancelOrder(
        eq("ORD-100"),
        eq("tenant-a"),
        eq("user-7"),
        anyString());
~~~

At the same time, test that:

- Repeated requests with the same idempotency key do not create duplicate side effects in the business layer owning idempotency.
- Missing permissions or confirmation prevent the callback/service from executing the operation.
- When the tool receives the same `orderId` from two tenants, it never reuses the previous request's context.
- If the callback fails after the service has already committed, the system does not treat the model missing a result as a rollback.
- No real network requests occur in unit tests; integration tests use stub HTTP servers or sandbox environments.

Note: confirmations are handled by `ToolCallingAdvisor`/`ToolCallingManager` before execution. Calling a callback directly intentionally bypasses that confirmation layer. **Do not use direct callback tests to conclude a tool has a proper approval gate**; test the confirmation layer explicitly, and keep authorization inside the service.

## Checking Timeouts, Cancellation, and Concurrency

Synchronous direct callback tests have no concept of model streaming. However, you can still test how service code handles cancellation tokens, timeouts, or concurrent requests if those are part of the business contract.

Example concurrency test plan:

1. Build a `ToolCallback` that stores no mutable identity in instance fields.
2. Use an `ExecutorService` to run N concurrent `callback.call(json, contextN)` invocations.
3. Use a `CountDownLatch` so all tasks start simultaneously.
4. Have a fake service record every `(orderId, tenantId, actorId)` tuple received.
5. Assert each tuple matches its corresponding request; no tenant/actor leaks across requests.
6. Shut down the `ExecutorService` at the end of the test with a timeout so the test never hangs.

For real write logic, use database integration tests to verify transactions and locking; Mockito cannot prove isolation, lost-update prevention, or deadlock safety. For `Flux` cancellation and streaming tool loops, test the advisor/stream path rather than calling a synchronous callback and inferring the entire stream cancels properly.

## Designing Readable Test Data and Test Names

A comprehensive checklist of direct tests covers most callback bugs:

| Test case | Input | Expectation |
|---|---|---|
| Valid arguments + context | Valid `orderId`, complete tenant/actor | Exact service call and JSON result |
| Definition shape | Callback from `@Tool` | Exact name, description, and schema |
| Context not model input | Schema + `ToolContext` | `tenantId`/`actorId` absent from `properties` |
| Missing context | Empty map | Rejected, service not called |
| Missing actor | Only `tenantId` | Rejected, service not called |
| Invalid tenant | Resource from another tenant | Authorization rejects access |
| Two requests | Two distinct contexts | Identities never mix |
| Missing required `orderId` | Empty JSON | Validation rejects, no side effects |
| Malformed JSON | Incomplete JSON | Parser/binder rejects |
| Bad enum / number | Wrong value types | Side-effecting service never called |
| Unknown JSON properties | Model injects `tenantId` | Spoofed `tenantId` is ignored |
| Null/blank values | Empty string or `null` | Business validation rejects |
| Default result converter | Result record | Parseable JSON string |
| Custom converter | Result record | Agreed custom format |
| Function tool with context | DTO and `ToolContext` | `BiFunction` receives both |
| Wrapper callback | Both `call` overloads | Delegates properly without altering `ToolDefinition` |
| Model/tool processor error | `ToolExecutionException` | Manager applies configured error policy |
| `returnDirect` | `ToolMetadata` | Flag matches; loop behavior tested separately |
| Confirmation | Tool with side effects | Tested at advisor/manager layer, not callback alone |

You do not need a separate test class for every row. Group variants with `@ParameterizedTest` and `@MethodSource`, while keeping authorization and side-effect tests readable with descriptive names.

## What Direct Tests Cannot Prove

Direct `ToolCallback` tests give high confidence for adapter code, but do not cover:

1. **Model selection:** whether the model chooses the right tool.
2. **Prompt injection:** whether untrusted content tricks the model into switching tools or arguments.
3. **Loop orchestration:** whether `ToolCallingAdvisor` returns tool results to the model and stops on time.
4. **Multi-tool behavior:** tool call IDs, execution order, and `returnDirect` when multiple tools appear together.
5. **Provider schema compliance:** whether the provider obeys the input JSON schema.
6. **Framework error policy:** how `ToolExecutionExceptionProcessor` handles errors at the manager layer.
7. **Real transactions:** whether the service commits/rolls back properly through Spring proxies and databases.
8. **Remote integration:** whether MCP, HTTP, database drivers, or downstream APIs are compatible.

Therefore, an effective test strategy runs direct callback tests on every pull request, integration tests with fake `ChatModel`/manager/service to verify orchestration, and a small set of provider contract tests in a controlled environment.

## Hands-On Exercise

Build three tools:

1. `getOrderStatus(orderId)`: reads order details; requires `tenantId`/`actorId`.
2. `getRefundEligibility(orderId)`: checks refund eligibility with no side effects.
3. `requestRefund(orderId)`: issues a refund command with idempotency, requiring permission/confirmation.

For each tool, write direct tests that:

- Generate `ToolCallback` instances with `ToolCallbacks.from` and verify `name`/`inputSchema`.
- Invoke `call(String, ToolContext)` with fixed JSON and two contexts for two separate tenants.
- Mock the service to verify exact arguments, zero extra calls, and no cross-tenant data leakage.
- Parse output JSON or assert custom formatter output.
- Test missing context, invalid JSON types, missing fields, invalid enums, and service exceptions.
- Wrap the callback while preserving `ToolDefinition`/`ToolMetadata`, exercising both overloads.
- For `requestRefund`, prove the service rejects missing idempotency or permissions; test the approval gate separately at the advisor/manager layer.

The ultimate goal is that every test runs without connecting to a model provider, and any failure pinpoints whether the bug lies in the schema, JSON binding, context propagation, authorization adapter, result conversion, or downstream service.

## Pre-Merge Checklist

- [ ] `ToolCallbacks.from` produces the expected set of callbacks.
- [ ] `ToolDefinition` name/description/inputSchema are verified with stable assertions.
- [ ] `ToolContext` and identity fields do not appear in the model input schema.
- [ ] `callback.call(json, context)` receives exact arguments and context.
- [ ] Services are mocked/faked; no real network calls or live writes occur in unit tests.
- [ ] Outputs are parsed/inspected structurally rather than depending on JSON field order.
- [ ] Missing/blank contexts are rejected before querying sensitive resources.
- [ ] Cross-tenant access is verified in service integration tests.
- [ ] Malformed JSON/missing required fields cause no side effects.
- [ ] Tests respect the boundary between `ToolExecutionException` and `ToolExecutionExceptionProcessor`.
- [ ] Callback wrappers delegate both overloads and framework metadata.
- [ ] Side-effecting tools are also tested for idempotency, authorization, and confirmation at the proper layer.
- [ ] Context isolation and concurrency tests exist for shared callbacks.
- [ ] Raw tool arguments, credentials, or sensitive context values are never logged in test output.
- [ ] Separate manager/advisor tests cover loops, `returnDirect`, confirmations, and tool-result messages.
- [ ] Separate provider contract tests run when changing models/providers or schema behavior.

**Conclusion:** testing `ToolCallback` and `ToolContext` directly is the fastest, most deterministic, and least expensive test layer to prove your Java tools enforce their input/output contracts and never confuse model-generated inputs with trusted application data. Once this layer is stable, test `ToolCallingManager`, `ToolCallingAdvisor`, and providers at their respective boundaries; never ask a direct test to prove behavior it does not execute.

## References

- [Spring AI 2.1.0 — Tool Calling, ToolCallback, JSON Schema, and ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling and application-managed loops](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.x API — ToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring AI 2.1.x API — MethodToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html)
- [Spring AI 2.1.x API — ToolContext](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/chat/model/ToolContext.html)
- [Spring AI 2.1.x API — ToolExecutionException and result conversion](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/package-summary.html)
