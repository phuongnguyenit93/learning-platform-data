# Wrapping REST APIs or SDKs in a Tool Service with a Clear Contract

A REST API or SDK should not be exposed directly to a language model as an arbitrary function-calling surface. Instead, the application should place a tool service layer between the model and the business system. This layer publishes a small, stable, business-meaningful contract; validates inputs; enforces authorization; invokes the REST API or SDK using application-managed credentials; normalizes errors; and returns only the necessary data.

In Spring AI, the contract seen by the model is represented by `ToolDefinition`, consisting of a name, a description, and an input JSON Schema. Execution is represented by `ToolCallback`, which can be declared with `@Tool`, built with `FunctionToolCallback` or `MethodToolCallback`, or implemented directly when you need to proxy another tool source. The model only proposes the tool call and arguments; the application itself is responsible for executing the call against the backend service.

This article builds an order status lookup example via a REST API, then shows how to swap the REST gateway for an SDK without changing the tool contract.

## 1. Why Is a Tool Service Layer Needed?

Suppose the system currently has an API:

~~~http
GET /internal/v3/tenants/{tenantId}/orders/{orderId}/status
Authorization: Bearer <service-token>
X-Region: ap-southeast-1
~~~

If this API is exposed directly to the model, the model has to know many details outside the scope of business reasoning: internal endpoints, tenants, tokens, headers, status codes, response structures, and authorization rules. This bloats the schema and expands the attack surface.

Instead, expose a business-level tool:

~~~text
get_order_status(orderNumber)
~~~

The model only needs to provide the order number. The application determines the tenant and user from the authenticated context, checks read permission for the order, calls the internal API, transforms the response into a concise result, and returns that result to the conversation loop.

Key benefits:

- **Decouple contract from infrastructure:** Change endpoints, SDK providers, or authentication mechanisms without altering the tool schema.
- **Reduce model privileges:** Expose only explicitly designed actions; never let the model choose URLs, headers, or credentials.
- **Enforce business rules:** Validation, authorization, quantity limits, state checks, and idempotency are handled in the application.
- **Normalize errors:** Translate HTTP errors or SDK exceptions into safe business errors.
- **Easy to test:** The tool service can be tested with a fake gateway without calling an LLM or external systems.

## 2. Three Contracts to Distinguish

A solid integration has three separate contract layers:

| Contract | Consumer | Contents |
|---|---|---|
| Tool contract | Model | Tool name, description, input JSON Schema, and result shape |
| Application service contract | Application | Business DTOs, validation, authorization, business results, and business errors |
| Remote API/SDK contract | Integrated system | HTTP endpoints, SDK methods, credentials, timeouts, retries, and provider data types |

Details from the third contract should not leak into the first. For example, `tenantId`, bearer tokens, arbitrary URLs, SDK class names, or internal error codes are generally not arguments the model should decide on its own.

A reference architecture:

~~~mermaid
flowchart TD
    U[User] --> C[ChatClient]
    C --> M[Model: tool definition and JSON arguments]
    M --> A[ToolCallingAdvisor / ToolCallingManager]
    A --> T[Tool facade: @Tool / ToolCallback]
    T --> S[Application service]
    S --> V[Validation and authorization]
    V --> G[REST gateway or SDK adapter]
    G --> R[Business system]
    R --> G
    G --> S
    S --> T
    T --> A
    A --> M
    M --> C
~~~

The tool facade is the adapter for the AI protocol. The application service is where business rules are enforced. The REST gateway or SDK adapter is where external integration details are isolated.

## 3. Choosing How to Declare Tools in Spring AI

Spring AI provides three main ways to create a `ToolCallback`:

| Declaration approach | When to use |
|---|---|
| `@Tool` | You own the method and want to declare it directly on the facade class |
| `FunctionToolCallback` | You want to wrap a `Function`, `BiFunction`, method reference, or lambda |
| `MethodToolCallback` | You need to create a callback from an existing method or register tools dynamically |

All three approaches produce a `ToolCallback` that can be passed to `ChatClient` or the tool orchestration mechanism.

### `@Tool`: the default choice for a facade

Use `@Tool` when the tool class is controlled by the application:

~~~java
@Component
public class OrderTools {

    private final OrderApplicationService orderService;

    public OrderTools(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Look up the current status of an order that the user is
            allowed to view. Use when the user asks what step an order is at.
            Accepts only an order number; do not use this tool to cancel or modify an order.
            """
    )
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order number, e.g. ORD-8F31A2")
            String orderNumber,
            ToolContext toolContext) {

        ActorContext actor = requireActor(toolContext);
        return orderService.getStatus(orderNumber, actor);
    }

    private ActorContext requireActor(ToolContext toolContext) {
        Object value = toolContext.getContext().get("actor");
        if (!(value instanceof ActorContext actor)) {
            throw new MissingActorContextException();
        }
        return actor;
    }
}
~~~

`ToolContext` has the type `org.springframework.ai.chat.model.ToolContext`. This parameter is meant for internal execution data, not an argument generated by the model. Including it in the method lets the facade receive the context attached to the request by the application.

When building the `ChatClient` or sending a prompt, pass the actor derived from the authenticated principal:

~~~java
ActorContext actor = actorContextFactory.from(authentication);

String answer = chatClient.prompt()
    .user(question)
    .toolContext(Map.of("actor", actor))
    .call()
    .content();
~~~

In this example, `authentication` is the identity authenticated by Spring Security in the application. Do not take `actor`, `tenantId`, roles, or permissions from the prompt content or from JSON arguments generated by the model.

### `FunctionToolCallback`: when wrapping a function or SDK method

If a tool fits a function with strongly typed input and output, you can build the callback using the builder:

~~~java
@Bean
ToolCallback getOrderStatusTool(OrderApplicationService orderService) {
    return FunctionToolCallback
        .builder(
            "get_order_status",
            (OrderStatusQuery query, ToolContext context) ->
                orderService.getStatus(
                    query.orderNumber(),
                    actorFrom(context)
                )
        )
        .description(
            "Look up the status of an order that the current user is allowed to view."
        )
        .inputType(OrderStatusQuery.class)
        .build();
}
~~~

`inputType(...)` supplies the Java type so Spring AI can generate the JSON Schema. For functions that need `ToolContext`, use the overload accepting a `BiFunction` as shown above.

### When to implement `ToolCallback` directly?

Only implement `ToolCallback` directly when you need full control over `ToolDefinition`, input parsing, invoking a remote tool source, or result conversion. A typical REST API does not require a custom callback: a `@Tool` facade calling an application service and then a REST gateway is usually easier to maintain.

## 4. Designing a Small, Clear Tool Contract

`ToolDefinition` is the contract the model sees. It consists of:

- `name`: a unique name within the set of tools provided for a request.
- `description`: what the tool does, when to use it, and what limitations apply.
- `inputSchema`: a JSON Schema describing the arguments.

For example, an order status lookup tool only needs one order number:

~~~json
{
  "type": "object",
  "properties": {
    "orderNumber": {
      "type": "string",
      "description": "Order number, e.g. ORD-8F31A2"
    }
  },
  "required": ["orderNumber"],
  "additionalProperties": false
}
~~~

Design principles:

1. **Use business language.** `get_order_status` is clearer than `invokeOrderStatusEndpoint`.
2. **Describe both purpose and limitations.** State when to call it, what data may be passed, and what actions the tool does not perform.
3. **Expose only required inputs.** Do not put URLs, HTTP methods, headers, bearer tokens, SQL statements, or tenant names in the schema.
4. **Distinguish required from optional.** Do not mark a field as required if the model cannot know that value.
5. **Use constrained types and value domains.** Prefer enums, numbers with min/max, formatted strings, or records with explicit fields over an arbitrary `Map<String, Object>`.
6. **Keep names stable and unique.** Do not reuse the same name for two callbacks with different semantics or permissions.
7. **Keep the schema compatible.** Adding an optional field is usually less breaking than renaming or changing the meaning of a required field.

Spring AI generates the JSON Schema from method parameters or the function's input type. `@ToolParam` can provide a description and required flag; by default, parameters are required. You can use `@Nullable` or supported annotations to indicate optional fields.

Example of an optional parameter:

~~~java
@Tool(description = "Search orders by code and optional status")
public List<OrderSummary> searchOrders(
        @ToolParam(description = "Order number or partial code")
        String query,
        @ToolParam(
            description = "Return only orders in this status",
            required = false
        )
        OrderStatus status) {
    // ...
}
~~~

Do not rely on JSON Schema as a substitute for server-side validation. The schema helps the model produce better inputs; clients can still send invalid JSON, the model can guess wrong, and business rules must still be checked in the application.

## 5. Placing Validation and Authorization in the Application Service

The tool facade should not be the only place checking data or permissions. Put reusable rules in the application service so REST gateways, SDK adapters, controllers, and tools all share the same policy.

Example DTOs and context:

~~~java
public record OrderStatusQuery(
    @NotBlank
    @Pattern(regexp = "ORD-[A-Z0-9]{6,12}")
    String orderNumber
) {}

public record ActorContext(
    String subjectId,
    String tenantId
) {}

public record OrderStatusResult(
    String orderNumber,
    String status,
    Instant lastUpdated,
    String nextStep
) {}
~~~

The application service validates the input, checks permissions, and only then calls the gateway:

~~~java
@Service
public class OrderApplicationService {

    private final Validator validator;
    private final OrderAuthorization authorization;
    private final OrderGateway orderGateway;
    private final OrderResultMapper mapper;

    public OrderApplicationService(
            Validator validator,
            OrderAuthorization authorization,
            OrderGateway orderGateway,
            OrderResultMapper mapper) {
        this.validator = validator;
        this.authorization = authorization;
        this.orderGateway = orderGateway;
        this.mapper = mapper;
    }

    public OrderStatusResult getStatus(
            String orderNumber,
            ActorContext actor) {

        OrderStatusQuery query = new OrderStatusQuery(orderNumber);
        Set<ConstraintViolation<OrderStatusQuery>> violations =
            validator.validate(query);

        if (!violations.isEmpty()) {
            throw new InvalidToolInputException(
                "Invalid order number."
            );
        }

        authorization.requireCanReadOrder(
            actor.subjectId(),
            actor.tenantId(),
            query.orderNumber()
        );

        OrderApiResponse response = orderGateway.getStatus(
            actor.tenantId(),
            query.orderNumber()
        );

        return mapper.toToolResult(response);
    }
}
~~~

In this example, `Validator` is invoked explicitly. Do not assume that placing `@NotBlank`, `@Pattern`, or `@Valid` on a tool method automatically triggers Spring MVC's full validation mechanism.

Authorization must check permissions on the specific resource. The fact that a user is logged in or allowed to use the tool does not mean they are allowed to read every order. For multi-tenant data, always scope queries by the authenticated tenant and verify permissions in the application service or an authoritative business service.

`ToolContext` is a mechanism for passing context, not an authentication mechanism. Only put values in it that the server derived from a principal, session, or credential store. Do not let the model choose `subjectId`, `tenantId`, role lists, or tokens.

## 6. Wrapping a REST API with a Typed Gateway

Do not let `@Tool` call `RestClient` directly. Create a dedicated gateway for the external API:

~~~java
public interface OrderGateway {
    OrderApiResponse getStatus(String tenantId, String orderNumber);
}
~~~

Configure `RestClient` with a fixed base URL managed by the application:

~~~java
@Configuration
class OrderApiConfiguration {

    @Bean
    RestClient orderRestClient(
            RestClient.Builder builder,
            OrderApiProperties properties) {

        return builder
            .baseUrl(properties.baseUrl())
            .build();
    }
}
~~~

The gateway translates the business call into an HTTP request:

~~~java
@Component
public class RestOrderGateway implements OrderGateway {

    private final RestClient restClient;

    public RestOrderGateway(RestClient orderRestClient) {
        this.restClient = orderRestClient;
    }

    @Override
    public OrderApiResponse getStatus(
            String tenantId,
            String orderNumber) {

        return restClient.get()
            .uri(
                "/v1/tenants/{tenantId}/orders/{orderNumber}/status",
                tenantId,
                orderNumber
            )
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new OrderNotFoundException();
                }
            )
            .onStatus(
                HttpStatusCode::is4xxClientError,
                (request, response) -> {
                    throw new OrderApiRejectedException();
                }
            )
            .onStatus(
                HttpStatusCode::is5xxServerError,
                (request, response) -> {
                    throw new OrderApiUnavailableException();
                }
            )
            .body(OrderApiResponse.class);
    }
}
~~~

This is an illustrative example; `OrderApiProperties`, the exceptions, and the response DTO are application-defined types. A production configuration should set up an appropriate request factory, connect/read timeouts, TLS, credentials, and interceptors for your infrastructure.

`RestClient` is a synchronous HTTP client with a fluent API that converts requests and responses to Java types. When you need fine-grained status handling, `retrieve().onStatus(...)` lets you map HTTP errors to application exceptions. By default, `RestClient` throws `RestClientException` for 4xx/5xx responses.

A few guidelines when wrapping REST:

- The base URL must come from trusted configuration, not an argument supplied by the model.
- Use URI templates and validated path variables; avoid arbitrary URL string concatenation.
- Credentials should be obtained from an OAuth2 authorized client, secret manager, or service-to-service mechanism; never place tokens in the tool schema.
- If a tenant must be passed down to the API, use the authenticated and authorized tenant.
- Map the API response to an internal DTO; do not return the entire raw response if it contains PII, tokens, debug fields, or internal metadata.

### Using an HTTP Service Client instead of writing individual requests

If an API has many endpoints and a stable contract, Spring Framework allows you to declare a Java interface using `@HttpExchange`, `@GetExchange`, `@PostExchange` and generate a proxy with `HttpServiceProxyFactory`. The proxy can use `RestClient`, `WebClient`, or `RestTemplate` as its transport.

The benefit is that the application service calls a typed Java interface rather than dealing directly with URLs and HTTP headers. The tool facade layer remains unchanged:

~~~text
@Tool facade
    -> OrderApplicationService
        -> OrderApi interface proxy
            -> REST endpoint
~~~

## 7. Wrapping a Vendor SDK the Same Way

When the integrated system provides a Java SDK, keep the SDK behind an adapter. Do not expose all SDK methods, classes, or exceptions directly to the model.

Example:

~~~java
public interface PaymentGateway {
    PaymentStatusResponse getStatus(
        String tenantId,
        String paymentReference
    );
}

@Component
public class VendorPaymentGateway implements PaymentGateway {

    private final VendorPaymentSdk sdk;

    public VendorPaymentGateway(VendorPaymentSdk sdk) {
        this.sdk = sdk;
    }

    @Override
    public PaymentStatusResponse getStatus(
            String tenantId,
            String paymentReference) {

        VendorPayment raw = sdk.payments().get(
            tenantId,
            paymentReference
        );

        return new PaymentStatusResponse(
            raw.reference(),
            raw.status().name(),
            raw.updatedAt()
        );
    }
}
~~~

The application service should not depend directly on the vendor SDK's return types. The gateway is responsible for:

- Converting business DTOs into SDK requests.
- Selecting the proper credentials and tenant scope.
- Normalizing data types, time zones, currencies, and enums.
- Translating vendor-specific exceptions into application exceptions.
- Hiding unnecessary internal details in the result.
- Isolating SDK version changes from the tool contract.

As a result, when switching from REST to an SDK or changing vendors, `@Tool` and the JSON Schema can stay the same.

## 8. Handling Errors from REST APIs or SDKs

Raw HTTP client or SDK exceptions should not propagate straight to the model. Categorize errors into business groups and decide whether the application should continue or stop:

| Error source | Suggested normalization | Should retry? |
|---|---|---|
| Malformed input or missing field | `InvalidToolInputException` with a short message | No |
| Resource not found | `OrderNotFoundException` | No |
| User lacks permission | `AccessDeniedException` or generic denial error | No |
| API rejects 4xx request | `UpstreamRejectedException` | Usually no |
| API rate limit 429 | `UpstreamRateLimitException` | Possibly, honoring `Retry-After` and budget |
| Timeout or transient network error | `UpstreamTimeoutException` | Possibly, if the operation is safe |
| API 5xx | `UpstreamUnavailableException` | Possibly, with bounded retries |

### Retry rules

- Only retry errors that are likely transient, with bounded retry counts and total wait time.
- Use exponential backoff with jitter; honor `Retry-After` if the service provides it.
- GET requests are usually retryable, though you must still consider the API's semantics.
- Do not retry POST/PUT/PATCH requests with side effects unless there is an explicit idempotency mechanism.
- For operations that create payments, refunds, orders, or send notifications, generate an idempotency key on the server and persist execution state so a retry does not cause duplicate actions.
- HTTP client timeouts must fit within the overall tool and model-call timeout budget. Never let a tool wait indefinitely.

### Do not leak internal errors to the model

Spring AI wraps execution errors in `ToolExecutionException` and passes them to `ToolExecutionExceptionProcessor`. The processor can either convert the error message into a tool result for the model to respond to, or throw the exception back to the caller.

By default in Spring AI 2.1.0, `DefaultToolExecutionExceptionProcessor` sends the message of a `RuntimeException` back to the model; checked exceptions and `Error` are rethrown. You can configure `spring.ai.tools.throw-exception-on-error=true` to require errors to be thrown to the caller for handling.

Therefore, do not put raw HTTP bodies, stack traces, SQL, internal hostnames, tokens, or debug details in exception messages. Use normalized messages such as:

~~~json
{
  "ok": false,
  "code": "ORDER_SERVICE_UNAVAILABLE",
  "message": "The order service is temporarily unavailable. Please try again later."
}
~~~

For authorization errors, avoid revealing whether an order exists if security policy forbids it. A generic denial error may be more appropriate.

## 9. Protecting Tools with Side Effects

Read-only tools and state-mutating tools do not carry the same risk. They can be grouped as follows:

| Category | Examples | Controls |
|---|---|---|
| Read-only | Order lookup, payment status check | Resource-level authorization, result limits |
| Reversible write | Updating notes, rescheduling appointments | Authorization, validation, audit |
| High-impact write | Canceling an order, issuing a refund, transferring funds | Strict authorization, idempotency, user confirmation |
| Irreversible/destructive | Deleting data, closing an account | Explicit approval, audit, and dedicated policies |

Spring AI 2.1.0 supports marking tools that require confirmation with `requiresConfirmation = true`:

~~~java
@Tool(
    name = "cancel_order",
    description = "Cancel an order when the user has permission and has confirmed.",
    requiresConfirmation = true
)
public CancellationResult cancelOrder(
        @ToolParam(description = "Order number to cancel")
        String orderNumber,
        ToolContext toolContext) {
    ActorContext actor = requireActor(toolContext);
    return orderService.cancel(orderNumber, actor);
}
~~~

The confirmation mechanism pauses the tool-calling loop so the application can collect an allow/deny decision before executing. However, confirmation does not replace authorization: the application must still authenticate the approver and verify permissions on the resource. Do not treat a model's request to call a tool as user consent.

## 10. Returning Structured and Minimal Results

Tool results are typically serialized to a string to send back to the model. Spring AI uses `ToolCallResultConverter`; the default converter uses Jackson to serialize objects.

Prefer returning a small DTO with clear field names:

~~~json
{
  "orderNumber": "ORD-8F31A2",
  "status": "IN_TRANSIT",
  "lastUpdated": "2026-11-27T08:30:00Z",
  "nextStep": "The order is being shipped to the delivery address."
}
~~~

Do not return an entire domain object or vendor response if it contains dozens of irrelevant fields. A status lookup tool does not need to return full transaction history, payment details, full street addresses, or other personal data.

Guidelines for output:

- Return only the fields needed for the model to answer the question.
- Use enums or stable status codes, accompanied by a clear description if needed.
- Normalize time zones and date-time formats.
- Limit list sizes, paginate, and cap string lengths.
- Never return secrets, bearer tokens, session cookies, stack traces, or unnecessary internal IDs.
- If a result is too large, return a summary and a safe handle so the application can fetch details in a separate step.

`returnDirect = true` is only appropriate when the tool result itself is the desired output and no further synthesis by the model is needed. For results that need explanation or integration with conversation context, returning the tool result to the model is the standard choice.

## 11. Synchronous REST Clients, Asynchronous SDKs, and Return Type Limits

`RestClient` fits a synchronous tool with a clear request/response flow. `WebClient` supports non-blocking I/O, reactive flows, and streaming; however, you should not assume a tool method can return any reactive or future type.

With `MethodToolCallback`, Spring AI does not support `Optional`, `CompletableFuture`, `Future`, `Mono`, `Flux`, `Flow`, or functional types as parameter or return types of a tool method. These types are not converted into schemas or tool results the way method callbacks expect.

If an SDK or API only provides reactive results:

- You can build a synchronous adapter with a bounded timeout if the architecture permits it and it does not block an event loop.
- For long-running tasks, split into two tools: `submit_operation` returning an `operationId`, and `get_operation_status` querying the status.
- If progress streaming is needed, use a dedicated workflow or SSE/WebSocket endpoint for the application instead of trying to serialize a `Flux` into a tool result.
- Do not call `.block()` indiscriminately on a reactive event loop.

Choose the execution model based on the nature of the SDK and how the application runs—not simply on whether a Java type compiles.

## 12. Testing the Contract from Tool to External Service

Tests should cover both the contract the model sees and the actual behavior of the application.

| Test layer | What to verify |
|---|---|
| Tool definition | Unique name, clear description, accurate schema, and no sensitive fields |
| Input validation | Empty strings, malformed inputs, and out-of-range values are rejected |
| ToolContext | Actor/tenant comes from server context; missing context prevents API calls |
| Authorization | A user in tenant A cannot read or modify resources in tenant B |
| Application service | Calls the gateway only after input and permissions are valid |
| REST gateway | Correct URL, method, headers, serialization, and status mapping |
| SDK adapter | Correct input/output mapping and vendor exception translation |
| Retry/idempotency | Timeouts do not cause duplicate side effects |
| Result conversion | Output is concise JSON without secrets or extraneous data |
| Tool confirmation | High-risk tools wait for a valid decision |
| Integration | Tool call flows through `ChatClient` and returns results matching the contract |

A unit test for the application service can use a mock gateway:

~~~java
@Test
void deniesAccessBeforeCallingGateway() {
    ActorContext actor = new ActorContext("user-1", "tenant-A");

    doThrow(new AccessDeniedException("Access denied"))
        .when(authorization)
        .requireCanReadOrder("user-1", "tenant-A", "ORD-8F31A2");

    assertThatThrownBy(() ->
        service.getStatus("ORD-8F31A2", actor)
    ).isInstanceOf(AccessDeniedException.class);

    verifyNoInteractions(orderGateway);
}
~~~

This is an illustrative example where `requireCanReadOrder(...)` throws an exception when the user lacks permission. The key point is verifying that the gateway is never called when access is denied.

You should also add contract tests for `ToolCallback.getToolDefinition()` or callbacks generated from `@Tool`: verify the name, description, JSON Schema, required fields, and enum values. For the REST gateway, use an HTTP stub such as `MockRestServiceServer` or WireMock to test status mapping, timeouts, and payloads. For an SDK, mock the adapter interface rather than mocking every internal vendor class.

## 13. Common Design Mistakes

| Anti-pattern | Risk | Alternative |
|---|---|---|
| Letting the model pass arbitrary URLs or hosts | SSRF, calling unintended internal services | Fix the base URL in configuration |
| Letting the model pass bearer tokens or arbitrary headers | Credential leakage and identity spoofing | Manage credentials on the server |
| Letting the model pass tenant/user IDs directly | Cross-tenant access | Derive the actor from server-created `ToolContext` |
| Calling the SDK directly from `@Tool` | Facade tightly coupled to vendor, hard to test | Use an application service and gateway adapter |
| Returning raw API responses | PII exposure and wasted tokens | Map to a minimal result DTO |
| Relying solely on JSON Schema | Invalid inputs can still reach runtime | Re-validate in the application service |
| Using one generic tool with arbitrary `operation` and `payload` | Ambiguous contract, hard to enforce permissions | Split tools by business action |
| Retrying every exception | Duplicate side effects or system overload | Classify errors and use idempotency |
| Treating tool calling as authorization | The model may request unauthorized actions | Check permissions on every execution |
| Returning `Mono`/`CompletableFuture` from tool methods | Results are not serialized as intended | Return a synchronous DTO or use a job workflow |

## 14. Pre-Release Checklist for a Tool

- [ ] Tool name is unique, stable, and expresses a business action.
- [ ] Description clearly states purpose, use cases, and limitations.
- [ ] JSON Schema contains only the arguments the model genuinely needs to supply.
- [ ] Required/optional fields and enums are declared accurately.
- [ ] Tool facade does not call arbitrary endpoints or accept credentials from the model.
- [ ] Application service re-validates inputs on the server.
- [ ] Tenant and actor come from trusted context, never from the prompt.
- [ ] Authorization checks permissions for every resource and every action.
- [ ] REST gateway or SDK adapter isolates provider-specific details.
- [ ] Timeouts, retries, circuit breakers, and idempotency match the operation.
- [ ] Upstream errors are normalized and do not leak internal details.
- [ ] Output DTO is concise, structured, and stripped of sensitive data.
- [ ] Tools with side effects are risk-classified and require confirmation where appropriate.
- [ ] Unit tests, contract tests, and integration tests cover the path from tool to service.
- [ ] Logs, metrics, and traces do not record raw secrets or unnecessary personal data.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, `@Tool`, `ToolCallback`, `ToolContext`, JSON Schema, result conversion, exception handling, and observability.
- [Spring AI 2.1.x — ToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html): callback contract and execution methods.
- [Spring AI 2.1.x — FunctionToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/function/FunctionToolCallback.html): callbacks based on `Function`, `BiFunction`, `Supplier`, and `Consumer`.
- [Spring AI 2.1.x — ToolContext API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ToolContext.html): execution context not sent to the model.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pausing and requiring approval before running a tool.
- [Spring Framework 7 — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `WebClient`, HTTP Service Clients, and HTTP error handling.

A good tool service is not a mirror of a REST endpoint or an SDK method. It is a small, strongly typed business contract protected by validation and authorization, with external communication details kept inside the gateway. This layering makes Spring AI integrations safer, easier to evolve, and independently testable from the model.
