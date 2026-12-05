# Error Handling

## Classifying Schema, Argument, Resolution, Execution, and External Service Errors

A tool calling request passes through several steps: the application defines the schema, the model generates the tool name and arguments, Spring AI locates the callback, the callback executes the business logic, and the result is converted and potentially sent to an external service. Errors at each step have different root causes and remediation strategies.

In the `SPRING_AI_TOOL_CALLING` module, the application exposes tools using `@Tool`, `ToolCallback`, JSON Schema, and `ToolContext`. The model only requests execution; the application remains responsible for validating data, verifying permissions, running business logic, handling errors, and deciding what information is returned to the model. Classifying errors by the appropriate layer helps avoid incorrect retries, prevent leaking internal details, and maintain accurate business state.

### 1. Tracing Potential Failure Points

A tool call typically goes through the following steps:

```mermaid
flowchart TD
    A[Define ToolDefinition and JSON Schema] --> B[Provider receives tool definitions]
    B --> C[Model generates tool name and JSON arguments]
    C --> D[ToolCallbackResolver / ToolCallingManager resolves callback]
    D --> E[Callback decodes and validates arguments]
    E --> F[Business service executes]
    F --> G[Call database or external service]
    G --> H[Convert result to String]
    H --> I[ToolResponse sent back to model]
    I --> J[Model generates final answer]
```

Each boundary has its own category of errors:

| Layer | Example errors | Primary handling point |
| --- | --- | --- |
| Schema/definition | Invalid JSON Schema, missing description, duplicate tool names, unsupported types | Tool configuration and startup tests |
| Arguments | Malformed JSON, missing fields, wrong types, out-of-range values | Binding, validation, and business service |
| Resolution | Tool name not found, callback not attached to request | `ToolCallbackResolver`, `ToolCallingManager`, request configuration |
| Execution | Order not found, insufficient permissions, invalid state, code bug | Callback and business service |
| External service | Timeout, connection lost, rate limit, auth error, server 5xx | HTTP/MCP client, resilience policy, and integration adapter |
| Result conversion | DTO not serializable, converter failure | `ToolCallResultConverter` and DTO contract |

Do not lump everything into a single "tool failed" message. Record the tool name, call ID, request ID, error layer, and retryability so the system knows which step needs fixing or re-execution.

### 2. Schema and Tool Definition Errors

`ToolDefinition` describes the tool name, purpose, and input schema visible to the model. For method-based tools, Spring AI generates the JSON Schema from the parameter list. The schema guides the model in generating arguments; it does not replace validation in the callback or service.

Common errors at this layer:

- The JSON Schema is invalid or unsupported by the provider.
- Unclear tool descriptions cause the model to pick the wrong tool or misuse parameters.
- Declaring a required field when the model has no way of knowing the value to supply.
- Marking a parameter as optional while the code does not accept `null`.
- Using parameter or return types not supported by `MethodToolCallback`.
- Having two callbacks with the same name in a single tool set.

Example of clearly declaring the name, description, and requirement for each parameter:

```java
@Component
public class OrderTools {

    @Tool(description = "Look up the status of an order that the current user is authorized to view.")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID, for example ORD-2048") String orderId,
            @ToolParam(description = "Whether to include shipping tracking history", required = false)
            Boolean includeTracking,
            ToolContext toolContext) {
        // Execution logic is shown in later sections.
        return null;
    }
}
```

In Spring AI, method parameters are considered required by default. Use `@ToolParam(required = false)` or `@Nullable` to declare them as optional. For optional parameters that may receive `null`, use wrapper types like `Boolean` or `Integer` instead of primitives `boolean` or `int`. `Optional`, `CompletableFuture`, `Future`, `Flow`, `Mono`, and `Flux` are not directly supported as method parameter/return types by `MethodToolCallback`.

Some schema design principles:

- Use field names and data types that accurately reflect the business contract.
- Describe formats, units, timezones, enums, and value limits in the description or schema whenever possible.
- Only mark a field optional if the callback actually has a way to handle its absence.
- Do not put `tenantId`, `userId`, roles, or tokens into the schema for the model to fill in; trusted data belongs in `ToolContext`.
- Verify tool definitions at startup and in integration tests, rather than waiting for the model's first call to discover misconfigurations.

### 3. Argument Errors: JSON, Data Types, and Business Values

Even when the schema is valid, the model can still send incorrect arguments. Separate them into three categories:

1. **Syntax or binding errors:** JSON fails to parse, a field has the wrong type, or it cannot be converted to the Java type.
2. **Contract errors:** missing required field, blank string, invalid enum, or malformed ID format.
3. **Business errors:** properly formatted ID that does not exist, quantity exceeding inventory, or order state disallowing the operation.

Schemas help reduce errors but do not guarantee the model will always comply. The callback/service must still verify inputs before querying or mutating state.

Example of validating arguments and context before calling the service:

```java
@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up order status by order ID.")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID in the format ORD-xxxx") String orderId,
            ToolContext toolContext) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{4,12}")) {
            throw new InvalidToolArgumentsException("Invalid order ID format.");
        }

        String tenantId = requireContextValue(toolContext, "tenantId");
        String userId = requireContextValue(toolContext, "userId");

        return orderService.findVisibleOrder(orderId, tenantId, userId);
    }

    private String requireContextValue(ToolContext context, String key) {
        Object value = context == null ? null : context.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing required authentication context.");
        }
        return text;
    }
}
```

`InvalidToolArgumentsException` is an application-defined exception. This snippet illustrates input validation before invoking the service. If using Jakarta Bean Validation, invoke `Validator` explicitly or integrate validation at the service boundary; do not assume JSON Schema automatically triggers Bean Validation for every `@Tool` method.

Example with a DTO:

```java
public record TransferRequest(
        @NotBlank String sourceAccount,
        @NotBlank String destinationAccount,
        @Positive BigDecimal amount,
        @NotBlank String currency) {
}

@Tool(description = "Create a transfer request between two accounts.")
public TransferReceipt requestTransfer(TransferRequest request) {
    Set<ConstraintViolation<TransferRequest>> violations =
        validator.validate(request);

    if (!violations.isEmpty()) {
        throw new InvalidToolArgumentsException("Invalid transfer details.");
    }

    return transferService.requestTransfer(request);
}
```

Validation must happen before side effects. For financial transactions, beyond data types, you must also check account ownership, limits, balance, supported currencies, and confirmation rules.

### 4. Tool Resolution Errors

After receiving the tool name, `ToolCallingManager` needs to locate the corresponding `ToolCallback`. The callback may be attached directly to the request or looked up via `ToolCallbackResolver` when resolution fallback is enabled.

Common errors:

- The model calls a tool name that differs from `ToolDefinition.name()`.
- The callback is not registered or not attached to the request.
- The resolver cannot find the callback and returns `null`.
- Two callbacks in the same tool set share the same name.
- A callback was removed or disabled, yet the model still invokes the old name.

In Spring AI 2.0.2, if no callback is found, `ToolCallingManager` throws an `IllegalStateException` with a message like `No ToolCallback found for tool name`. Resolution fallback is disabled by default; it can be enabled with `spring.ai.tools.resolution.fallback.enabled=true`, but should only be turned on when the application controls every callback the resolver may return.

Duplicate tool names also need explicit handling. `ChatClient` inspects the merged tool list and raises an `IllegalStateException` when duplicate names exist. If calling `ChatModel` directly and assembling `ToolCallingChatOptions` manually, call `ToolCallingChatOptions.validateToolCallbacks(...)` or ensure unique name namespaces; the manual path may resolve the first callback by name without reporting a conflict.

| Scenario | Behavior | Remediation |
| --- | --- | --- |
| No callback matches the name | `IllegalStateException` | Match the name in the model response against tool definitions and the request |
| Callback exists but is not attached to the request | Does not execute when fallback is disabled | Add the callback via `.tools(...)`/`.defaultTools(...)` or enable controlled fallback |
| Duplicate callback names | `ChatClient` reports a configuration error | Rename or add source-based namespaces |
| Tool disabled in registry | Resolver returns no callback | Update the list of tools the model is allowed to see |

Resolution errors are typically configuration or capability issues. Do not repeatedly retry the same tool call if the callback cannot be found; fix the tool list or issue a new request with valid tools.

### 5. Execution Errors in Callbacks and Business Services

Once the callback is resolved and running, errors can originate from business logic or internal infrastructure:

- The order or customer does not exist.
- The user lacks permission to access the resource.
- The current state does not permit the operation.
- Data conflicts or database constraint violations.
- Programming bugs, misconfiguration, or data serialization failures.

Distinguish normal business outcomes from execution errors. For example, "order not found" can be a structured `NOT_FOUND` result; a database timeout is an infrastructure error. Do not turn every case into an empty string or `0`, as neither the model nor the application will be able to distinguish the state.

For execution failures, Spring AI wraps the exception in `ToolExecutionException` and delegates it to `ToolExecutionExceptionProcessor`. The processor has two options: produce an error string to send back to the model, or throw the exception for the caller to handle.

### 6. Default Behavior of `ToolExecutionExceptionProcessor`

When using the Spring Boot starter, Spring AI auto-configures `DefaultToolExecutionExceptionProcessor`. Per the Spring AI 2.0.2 documentation:

- The message of a `RuntimeException` is sent back to the model as a tool error response.
- Checked exceptions and `Error` are always rethrown to the caller.
- You can set `spring.ai.tools.throw-exception-on-error=true` to propagate tool errors to the caller for handling.

```properties
spring.ai.tools.throw-exception-on-error=true
```

With the default behavior, the model can read the error and explain it or try an alternative approach. This is helpful for fixable input errors, but requires caution: exception messages may contain SQL, hostnames, tokens, internal paths, or customer data. Never expose raw technical exceptions directly to the model.

If you want to decide which errors are sent to the model and which must halt the request, provide a custom `ToolExecutionExceptionProcessor`:

```java
@Configuration(proxyBeanMethods = false)
public class ToolErrorConfiguration {

    @Bean
    ToolExecutionExceptionProcessor toolExecutionExceptionProcessor() {
        return exception -> {
            Throwable cause = exception.getCause();

            if (cause instanceof InvalidToolArgumentsException) {
                return "{\"code\":\"INVALID_ARGUMENT\","
                    + "\"retryable\":false,"
                    + "\"message\":\"Invalid input provided. Please check the ID and format.\"}";
            }

            if (cause instanceof OrderNotFoundException) {
                return "{\"code\":\"ORDER_NOT_FOUND\","
                    + "\"retryable\":false,"
                    + "\"message\":\"Order not found within the authorized scope.\"}";
            }

            if (cause instanceof UpstreamUnavailableException) {
                return "{\"code\":\"UPSTREAM_UNAVAILABLE\","
                    + "\"retryable\":true,"
                    + "\"message\":\"The related service is temporarily unavailable.\"}";
            }

            // Unclassified errors must be handled by the caller and logged internally.
            throw exception;
        };
    }
}
```

The business exceptions in the example are application-defined types. The returned string is a safe message for the model to read; internal logs still retain the cause, stack trace, and correlation ID for investigation. For a custom `ToolCallback`, throw `ToolExecutionException` from `call()` when execution fails so the processor receives the error per Spring AI's contract.

### 7. Designing Error Messages for the Model

Error messages sent to the model should be concise, stable, and actionable. There is no need to include stack traces or infrastructure details.

An error envelope can include:

| Field | Meaning |
| --- | --- |
| `code` | Stable error code for classification by both model and application |
| `retryable` | Whether retrying is permitted under known policy |
| `message` | Safe description and guidance on next steps |
| `correlationId` | Reference ID for the caller to look up internal logs if needed |

Example:

```json
{
  "code": "UPSTREAM_TIMEOUT",
  "retryable": true,
  "message": "The shipping service did not respond in time. You may retry shortly.",
  "correlationId": "req-8f21"
}
```

The model can explain the error to the user, but the application must still govern retries. The `retryable` field in the message does not automatically trigger retries and does not grant the model permission to loop indefinitely. Enforce retry counts, timeouts, and tool-call limits at the application layer.

Do not include the following data in a tool error response:

- API keys, bearer tokens, cookies, or secrets.
- SQL statements, connection strings, internal hostnames, or stack traces.
- Personal data or records belonging to another tenant.
- Raw exception content from external services if it contains sensitive request/response payloads.

### 8. External Service Errors

Tools are often adapters calling REST APIs, databases, MCP servers, or payment services. Errors must be classified by recoverability and business semantics.

| Error group | Example | Recommended action |
| --- | --- | --- |
| Request error | HTTP 400, malformed payload or missing field | Fix arguments or mapping; do not retry the same request |
| Unauthenticated | HTTP 401 | Refresh credentials according to the application flow |
| Forbidden | HTTP 403 | Deny the operation; do not retry to bypass permissions |
| Resource not found | HTTP 404 | Return `NOT_FOUND` status if appropriate for the business contract |
| Rate limit | HTTP 429 | Respect `Retry-After` if present; retry with limits |
| Timeout/connection lost | DNS, connect timeout, read timeout, connection reset | May retry if the operation is safe and deadline remains |
| Server error | HTTP 5xx | May retry with backoff; use circuit breaker when needed |
| State conflict | HTTP 409 or optimistic-lock conflict | Re-read state and make a business decision; do not loop blindly |

This is a common classification for HTTP services; individual APIs may define status codes and retryability differently. For write operations, require an idempotency key or business command ID before retrying because a timeout does not indicate whether the server committed the request.

Example adapter calling a shipping service:

```java
public DeliveryStatus getDeliveryStatus(String orderId) {
    try {
        return restClient.get()
            .uri("/deliveries/{orderId}", orderId)
            .retrieve()
            .body(DeliveryStatus.class);
    }
    catch (HttpClientErrorException.NotFound ex) {
        throw new DeliveryNotFoundException(orderId, ex);
    }
    catch (HttpClientErrorException.TooManyRequests ex) {
        throw new UpstreamRateLimitedException("delivery-service", ex);
    }
    catch (ResourceAccessException ex) {
        throw new UpstreamUnavailableException("delivery-service", ex);
    }
    catch (HttpServerErrorException ex) {
        throw new UpstreamUnavailableException("delivery-service", ex);
    }
}
```

The exceptions in the example are application-defined types. The adapter translates transport errors into meaningful exceptions so `ToolExecutionExceptionProcessor` or the orchestration layer can decide how to respond.

### 9. MCP Services and Timeouts

When tools are provided by an MCP server, the local callback acts as a proxy calling through an MCP client. Therefore, errors can arise from connectivity, timeouts, protocol sessions, or errors returned by the MCP server.

In the Spring AI MCP Client Boot Starter:

- `spring.ai.mcp.client.request-timeout` defaults to 20 seconds per exchange.
- For modern Streamable HTTP, you can configure the full call timeout using `spring.ai.mcp.client.modern.call-timeout`.
- `unreachable-cool-down` allows temporarily pausing queries to a server deemed unreachable.
- In a modern connection, connection loss, timeouts, missing responses, or 5xx/408/429 statuses are treated as server unavailability; 401/403/404 statuses are thrown to the caller so the application can handle authentication, permissions, or configuration.

Configuration example:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 20s
        modern:
          call-timeout: 45s
          unreachable-cool-down: 30s
```

When one MCP server is temporarily unavailable, the application can continue using tools from other servers if the remaining tool set satisfies the request. Do not assume all tools within the same provider share the same health status.

Additional note on identity: an MCP client session may be shared across multiple requests. If the server responds differently per user, you must properly configure client scoping and pass credentials per request; do not use a shared session as an authorization boundary for individual users.

### 10. Retries, Timeouts, and Idempotency

Not every error should be retried. Define retry logic at the adapter or service layer rather than asking the model to keep invoking the tool indefinitely.

| Scenario | Retry? | Conditions |
| --- | --- | --- |
| Malformed JSON or missing arguments | No | The model or caller must construct a new valid request |
| Tool name does not exist | No | Fix tool registration or tool name |
| Insufficient permissions | No | Only proceed after valid permissions are granted |
| HTTP 429 | Conditional | Respect `Retry-After`, backoff, and attempt limits |
| Timeout on read | Possible | Within remaining deadline and retry budget |
| Timeout on write | Only if idempotent | Verify whether the previous request was already committed |
| HTTP 5xx | Conditional | Backoff, circuit breaker, and safe operation |
| Result conversion error | Do not immediately retry business logic | Fix DTO/converter or schema compatibility |

For operations with side effects, use an application-generated idempotency key. The model-supplied tool call ID is useful for correlating a single invocation, but it can change when the model retries or issues a new tool call. A stable operation ID helps the service detect completed requests and avoid sending an email, charging a payment, or updating a record twice.

Set timeouts shorter than the overall request deadline. If each tool is retried multiple times without a shared budget, a single query can tie up a worker longer than the user's wait tolerance or exceed loop limits.

### 11. Result Conversion Errors

After the method succeeds, Spring AI must convert the return value into a `String` for the tool response. `DefaultToolCallResultConverter` uses Jackson by default to serialize objects to JSON. You can override the converter on `@Tool`, `ToolMetadata`, or the `MethodToolCallback`/`FunctionToolCallback` builder.

Conversion errors can happen when:

- The DTO contains a non-serializable field.
- The object graph has circular references.
- The return type is incompatible with the converter.
- The DTO contains excessively large data or data that should not be sent to the model.
- The result schema changed without updating the prompt/tool contract.

`MethodToolCallback` does not support `Optional`, async types like `CompletableFuture`/`Future`, reactive types like `Mono`/`Flux`, or functional types as parameters or return values. Return a synchronous, small, clearly structured DTO. Do not return database entities with lazy relations or the system's entire object graph.

Example of a minimal return DTO:

```java
public record OrderSummary(
        String orderId,
        String status,
        Instant updatedAt,
        String trackingReference) {
}
```

If a method updated the database but failed to serialize the result, the side effect may already be committed even though the caller only sees an error. Therefore, persist the operation ID and business state; do not retry a write operation simply because response serialization failed.

### 12. Preventing Business Errors from Becoming Access Escalations

Authorization errors must be handled explicitly and consistently. Do not return denied resource details to the model if the user is not permitted to view them.

Examples:

- `ORDER_NOT_FOUND`: no matching order exists.
- `ACCESS_DENIED`: the user does not have permission to view the order.
- `TENANT_SCOPE_MISMATCH`: the resource does not belong to the current tenant.
- `UPSTREAM_UNAVAILABLE`: the shipping system is temporarily unresponsive.

For some APIs, returning the same message for "not found" and "forbidden" helps prevent resource ID enumeration. Choose the policy based on your threat model and API contract. In all cases, tenant/user checks must use the application-supplied `ToolContext`; never use a model-supplied value as identity.

### 13. Observability and Error Logging

To investigate errors, you need to correlate the user request, the tool call, and the outbound service request. Record:

- `conversationId`, `requestId`, and `toolCallId`.
- Tool name and tool definition version.
- Error category: `SCHEMA`, `ARGUMENT`, `RESOLUTION`, `EXECUTION`, `UPSTREAM`, `RESULT_CONVERSION`.
- Business error code or HTTP status.
- Execution duration, retry count, and timeout.
- Final outcome: success, error returned to the model, or exception propagated to the caller.

Spring AI provides the `spring.ai.tool` Micrometer observation to measure execution duration and propagate tracing context. Exporting arguments and results as span attributes is disabled by default because the data may be sensitive. Enable it only when your data protection policy permits.

In development environments, you can enable DEBUG logging:

```properties
logging.level.org.springframework.ai=DEBUG
```

Do not write full payloads or exception messages to production logs if they may contain personal information, tokens, or service secrets. Use error codes and correlation IDs to look up detailed records in controlled systems.

### 14. Testing Each Error Layer

Do not test only the model's final answer. Verify each boundary to know where errors are caught and whether callbacks execute unintentionally.

**Schema testing:**

- Generated schema has the correct name, description, types, and required fields.
- Optional parameters are marked properly.
- Tool names are unique.
- Method parameter/return types are supported.
- The provider accepts the configured tool definitions.

**Argument testing:**

- Valid JSON maps cleanly to Java arguments.
- Malformed or mistyped JSON is rejected.
- Missing required fields and optional values are handled properly.
- Out-of-domain business values are rejected before side effects.
- Primitives/wrappers and `null` values are tested against the exact signature.

**Resolution testing:**

- Callback with the matching name is found.
- Non-existent names produce a clear error.
- Disabling fallback prevents unattached callbacks from executing.
- Duplicate names are caught during configuration or validation.

**Execution testing:**

- Domain exceptions are converted into error responses or thrown according to policy.
- Authorization/tenant checks run before queries and side effects.
- `ToolExecutionExceptionProcessor` sends only sanitized messages to the model.
- Checked exceptions and unrecoverable errors are propagated to the caller per policy.

**External service testing:**

- Timeouts, connection resets, 401, 403, 404, 429, and 5xx responses are properly classified.
- Retries are bounded and respect `Retry-After` if present.
- Idempotency prevents write operations from running twice.
- Circuit breakers or cooldowns do not unintentionally disable unrelated independent tools.

**Result testing:**

- DTO serializes cleanly and contains no sensitive fields.
- Converter errors are caught.
- Serialization failures after a side effect do not trigger blind retries of the operation.

Example test for a processor mapping a business error to a safe message:

```java
@Test
void mapsOrderNotFoundToSafeToolError() {
    ToolExecutionExceptionProcessor processor = exception -> {
        if (exception.getCause() instanceof OrderNotFoundException) {
            return "{\"code\":\"ORDER_NOT_FOUND\",\"retryable\":false}";
        }
        throw exception;
    };

    ToolExecutionException exception = new ToolExecutionException(
        toolDefinition,
        new OrderNotFoundException("ORD-2048"));

    assertThat(processor.process(exception))
        .isEqualTo("{\"code\":\"ORDER_NOT_FOUND\",\"retryable\":false}");
}
```

This test checks the application's mapping logic. A separate integration test must verify that `DefaultToolCallingManager` actually places the error string into the tool response and that the model receives the exact content.

### 15. Decision Table: Where to Handle Errors?

| Error detected at | Where to fix? | Send error back to model? | Retry? |
| --- | --- | --- | --- |
| Invalid schema or provider rejects tool definition | Tool configuration/schema | Usually no; fix configuration before running | No |
| JSON arguments have syntax/type errors | Input binding and error processor | Can send a short error for the model to correct | Only after new valid arguments are supplied |
| Business-invalid values | Callback/service validation | Can send error code and request valid details | Do not automatically retry the same arguments |
| Callback not found | Registration/resolver/request tools | Usually caller needs to fix configuration | No |
| Insufficient permissions | Authorization/service | Return only a safe denial message | No |
| Resource does not exist | Business service | Can return `NOT_FOUND` | No, unless data is eventually consistent |
| External service timeout/5xx | Adapter/resilience layer | Can report temporarily unavailable | Conditional, with deadline and idempotency |
| External service 401/403 | Authentication/authorization | Report authentication needed or forbidden | Do not retry with the same credentials |
| Result serialization fails | DTO/result converter | Should not ask the model to guess the result | Fix converter; do not re-run side effect |

### 16. Error Handling Workflow for a Tool Call

1. Identify the tool name and request/call ID for log correlation.
2. Verify the tool definition and schema are valid and the name is unique.
3. Parse arguments and validate types, required fields, formats, and bounds.
4. Read trusted identity from `ToolContext` and verify permissions and tenant.
5. Execute the business service; distinguish domain outcomes from technical errors.
6. For external services, classify status/timeouts and apply bounded retries and idempotency.
7. Convert the result to a small DTO and serialize via the converter.
8. If an error occurs, map to a safe error code or throw an exception to the caller per policy.
9. Record status and correlation ID; do not log secrets or sensitive payloads.
10. Continue the loop only when the tool response and business state are clearly determined.

In Spring AI, schemas, resolvers, callbacks, and exception processors handle different parts of the tool calling lifecycle. Classifying errors by layer helps give the model useful information to correct requests while keeping execution control in the application. For critical operations, the service must verify permissions and state; for external services, adapters must manage timeouts and retries; for all errors, the application must protect internal data and avoid repeating side effects.

### References

- [Spring AI 2.0.2 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0.2 Reference — Tool Specification and Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html#_exception_handling)
- [Spring AI 2.0.2 API — ToolExecutionException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
- [Spring AI 2.0.2 API — ToolExecutionExceptionProcessor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolExecutionExceptionProcessor.html)
- [Spring AI 2.0.2 Reference — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.0.2 Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

The exception processor, resolver, and MCP client examples in this article are based on Spring AI 2.0.2. Cross-check your project's actual dependencies and external service contracts before applying status mappings, timeouts, or retry policies.
