# ToolCallback Contract and Responsibilities When Implementing Your Own

`ToolCallback` is Spring AI's low-level extension point for connecting a tool definition to application execution code. When using `@Tool` or `MethodToolCallback`, the framework helps turn a Java method into a callback. When implementing `ToolCallback` yourself, you take direct responsibility for: publishing the contract to the model, receiving and parsing JSON arguments, executing business logic, using context if available, converting the result into a string, and handling errors safely.

Implementing a custom callback is suitable when the tool is more than a simple method call—for example, when it needs to communicate with a custom protocol, perform specialized data transformations, route based on configuration, or combine multiple steps inside an adapter. It is also the way to integrate an external system when there is no suitable Java method to wrap with `MethodToolCallback`.

However, `ToolCallback` is not a place to bypass application rules. The callback must still validate data, access permissions, resource limits, safe idempotency, and protection of sensitive information. The model only proposes a call according to the tool definition; the application decides and executes the action.

## What Does the ToolCallback Contract Include?

At the API level, a callback provides a tool definition and an execution entry point. Current Spring AI versions express the core contract via `getToolDefinition()` and `call(String toolInput)`; the API may also provide an overload accepting `ToolContext` to pass per-call data. Check the actual signatures of the release line you are using before implementing.

| Component | Responsibility |
|---|---|
| `getToolDefinition()` | Returns the name, description, and input schema that the model sees. |
| `getToolMetadata()` | Provides metadata controlling how the framework handles the tool, such as `returnDirect`; the method has default metadata in the current API. |
| `call(String toolInput)` | Receives JSON arguments as a string, validates them, and executes the tool's functionality. |
| `call(String toolInput, ToolContext toolContext)` | Receives additional application-provided context, separate from the model-generated JSON arguments. In the current API, the default overload simply forwards to `call(String)`; callbacks that need context must override this overload. |
| `String` return value | Represents the execution result so Spring AI can send it back to the model as the tool result. |

A callback must keep its definition and execution in sync. If the schema specifies a `customerId` field but the code reads `accountId`, the call can fail at runtime. If the schema allows an action that the code does not support, the model may repeatedly request an operation that cannot be performed.

`getToolMetadata()` differs from `ToolDefinition`: metadata is not the schema sent to the model. For example, `ToolMetadata.builder().returnDirect(true).build()` instructs the framework to return the tool result directly to the caller instead of sending the result back to the model to generate a follow-up response. Only enable this mode when the tool result is already the final output. If a turn has multiple tool calls, `returnDirect` is only applied when all tools in that turn set this value.

## Lifecycle of a Tool Call

```mermaid
flowchart TD
    A["Application registers ToolCallback"] --> B["Spring AI retrieves ToolDefinition"]
    B --> C["Tool definition is sent to the model"]
    C --> D["Model generates tool call and JSON arguments"]
    D --> E["Spring AI invokes the callback"]
    E --> F["Parse JSON and validate input"]
    F --> G["Apply permissions and business rules"]
    G --> H["Execute service"]
    H --> I["Serialize result to String"]
    I --> J["Spring AI sends tool result to the model"]
    J --> K["Model generates follow-up response"]
```

A callback does not decide on its own whether the model will select it. Nor does it send the next chat request itself. Spring AI's orchestration component manages the tool-calling loop and continues the conversation; the callback is responsible for a single tool execution.

## ToolDefinition as the Public Contract

`ToolDefinition` describes the tool before the model calls it. At minimum, the name must be stable and distinguishable, the description must clearly state the functionality and conditions of use, and the input schema must accurately describe the JSON arguments the callback accepts.

Example schema for a customer lookup tool:

```json
{
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "description": "System-assigned customer ID"
    }
  },
  "required": ["customerId"],
  "additionalProperties": false
}
```

The schema above states that the model only needs to generate `customerId`. It does not contain `userId`, `tenantId`, permissions, or tokens. That information must come from the application via trusted context or be resolved again in the service.

The definition can be built using a builder:

```java
ToolDefinition definition = ToolDefinition.builder()
        .name("lookupCustomer")
        .description("Look up basic information of a customer that the current user has permission to view.")
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "customerId": {
                      "type": "string",
                      "description": "System-assigned customer ID"
                    }
                  },
                  "required": ["customerId"]
                }
                """)
        .build();
```

This is an example following the common builder API; check the package and builder signatures in your project's Spring AI version. The schema sent to a provider may only support a subset of JSON Schema. Keywords such as `additionalProperties`, `format`, `oneOf`, numeric constraints, or nested structures should be verified against the target provider.

### Rules for Keeping Schema and Code in Sync

- Every property in the schema must have a clear mapping to a DTO or argument-reading logic.
- Required fields in the schema must be re-validated at execution time.
- Optional fields must have defined rules for handling missing values and null values.
- Data types, enums, units, and date/time formats must match how the application converts them.
- Do not advertise fields that the callback ignores or does not support.
- Inspect the actual schema sent to the model provider after upgrading Spring AI or switching providers.

The schema helps the model produce data in the right shape. It does not replace business validation and does not guarantee that model-generated JSON is always valid.

## Implementing ToolCallback Yourself

The example below demonstrates a customer lookup callback. The callback receives JSON, converts it into a DTO, retrieves `userId` from `ToolContext`, calls a service that checks permissions, and serializes the result into a JSON string.

```java
@Component
public class CustomerLookupTool implements ToolCallback {

    private final ObjectMapper objectMapper;
    private final CustomerQueryService customerQueryService;
    private final ToolDefinition toolDefinition;

    public CustomerLookupTool(
            ObjectMapper objectMapper,
            CustomerQueryService customerQueryService) {
        this.objectMapper = objectMapper;
        this.customerQueryService = customerQueryService;
        this.toolDefinition = ToolDefinition.builder()
                .name("lookupCustomer")
                .description("Look up basic information of a customer that the current user has permission to view.")
                .inputSchema("""
                        {
                          "type": "object",
                          "properties": {
                            "customerId": { "type": "string" }
                          },
                          "required": ["customerId"]
                        }
                        """)
                .build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.toolDefinition;
    }

    @Override
    public String call(String toolInput) {
        return execute(toolInput, Map.of());
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        Map<String, Object> context = toolContext == null
                ? Map.of()
                : toolContext.getContext();
        return execute(toolInput, context);
    }

    private String execute(String toolInput, Map<String, Object> context) {
        try {
            CustomerLookupInput input = objectMapper.readValue(
                    toolInput,
                    CustomerLookupInput.class
            );
            validate(input);

            String userId = requireString(context, "userId");
            CustomerSummary customer = customerQueryService
                    .findVisibleTo(input.customerId(), userId);

            return objectMapper.writeValueAsString(customer);
        }
        catch (Exception ex) {
            // In a real application, log technical details by requestId and do not log sensitive JSON.
            throw new ToolExecutionException(
                    this.toolDefinition,
                    new IllegalStateException("Unable to execute the customer lookup tool")
            );
        }
    }

    private void validate(CustomerLookupInput input) {
        if (input == null || input.customerId() == null || input.customerId().isBlank()) {
            throw new IllegalArgumentException("Missing customer ID");
        }
    }

    private String requireString(Map<String, Object> context, String key) {
        Object value = context.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing valid context: " + key);
        }
        return text;
    }
}
```

The input DTO is declared separately:

```java
public record CustomerLookupInput(String customerId) {
}
```

This example assumes the Spring AI release line in use has the `call(String, ToolContext)` overload. If your project's version defines it differently, implement the actual interface and pass context through the mechanism supported by that version. If the callback does not need context, only `call(String)` is needed and you should not invent a hypothetical overload.

Important point: the default `call(String, ToolContext)` overload in the current interface simply delegates to `call(String)`; it does not automatically pass the context into your callback logic. If the tool needs `userId` or `tenantId`, override the two-parameter overload as shown in the example. If you do not override it, context data can be ignored even when the request provides context.

In the sample code, `CustomerQueryService.findVisibleTo(...)` is responsible for checking customer access permissions. Validating inside the callback ensures proper input, while the service should continue enforcing business rules at the data boundary.

The callback bean can be passed directly into `ChatClient`:

```java
String response = chatClient.prompt()
        .user("Look up customer information for CUS-100")
        .tools(customerLookupTool)
        .call()
        .content();
```

In the current Spring AI configuration, beans implementing `ToolCallback` are also discovered by the default resolver for name-based lookup. Whether registered directly or via a bean resolver, ensure tool names are unique within the set of tools provided for a request.

### When Is ToolMetadata Needed?

If the tool result must be the final answer without requiring further interpretation by the model, the callback can provide `returnDirect` metadata:

```java
@Override
public ToolMetadata getToolMetadata() {
    return ToolMetadata.builder()
            .returnDirect(true)
            .build();
}
```

This is a choice driven by product intent, not an error-handling mechanism. When `getToolMetadata()` is not overridden, the callback uses the interface's default metadata, which typically sends the result back to the model.

## Responsibilities When Implementing Yourself

When using a custom-written callback, the application must fulfill all of the following responsibilities:

| Responsibility | What the Callback Needs to Do |
|---|---|
| Publish contract | Return a stable name, description, and schema via `getToolDefinition()`. |
| Parse arguments | Parse JSON using the configured converter; reject malformed or structurally invalid JSON. |
| Validation | Validate required fields, lengths, value ranges, enums, cross-field relationships, and collection limits. |
| Authentication context | Accept identity only from an authenticated application source; never trust values sent by the model. |
| Authorization | Check permissions on the specific resource based on user, tenant, and business state. |
| Execution | Invoke a service or adapter; do not embed complex business logic inside JSON parsing code. |
| Result conversion | Return a structured `String` with sufficient information for the model, typically serialized JSON. |
| Error handling | Classify errors, keep technical logs safe, and avoid exposing internal details in the tool result. |
| Resource limits | Enforce timeouts, item count limits, input size limits, rate limits, and concurrency limits. |
| Concurrency safety | Do not store per-request data in mutable fields of a shared callback. |

These are the real responsibilities shifted to the callback author. `ToolCallback` provides the integration point; it does not automatically make custom execution safe.

## Parsing and Converting JSON Arguments

`toolInput` is a JSON string. Use an application-configured `ObjectMapper` or converter, injected via constructor. Do not create a new `ObjectMapper` per call and do not use manual string manipulation to extract JSON values.

For simple inputs, you can deserialize into a DTO or record. For nested structures, declare concrete types such as `List<FilterItem>` or `SearchCriteria` so the converter retains type information. Avoid `Map<String, Object>` when the schema has a clear structure.

After parsing, verify:

- Whether the JSON is syntactically valid and the root is an object.
- Whether required fields are present and non-empty.
- Whether data types match; do not coerce arbitrary strings into numbers or dates.
- Whether there are extra fields outside the schema; the policy to ignore or reject them must be consistent.
- Whether values fall within valid business domains and reasonable sizes.
- Whether cross-field relationships are valid, for example `fromDate` is not after `toDate`.

Do not assume JSON Schema prevents all bad inputs. A provider may generate missing, mistyped, or out-of-bounds arguments. The callback must always treat arguments as untrusted data.

## ToolContext Is Application-Provided Data

If the API has an overload accepting `ToolContext`, the callback can use it to receive per-request data such as `userId`, `tenantId`, correlation ID, locale, or an application-defined scope.

Distinguish between the two data sources:

| Data | Source | Should It Be in the JSON Schema? |
|---|---|---|
| `customerId`, keywords, price range | Generated by the model from the user request | Yes, if it is a business argument of the tool. |
| Authenticated `userId` | Application or security context | No. |
| Current `tenantId` | Resolved by the application after authentication | No. |
| `requestId` | Generated by the system for tracing | No. |
| API key or token | Application secret/configuration | No. |

Create a separate context per request. Do not hold `userId` or `tenantId` in mutable fields of a singleton callback, because concurrent requests can leak context across users. Validate the type and presence of context values before using them.

`ToolContext` only transports data; it does not grant permissions on its own. The service must still verify whether the user is allowed to view or modify the resource specified in the arguments.

## Designing Return Results

`ToolCallback` returns a `String`. This string is sent back to the model as the tool result. If the result is structured data, it is usually best to serialize a small DTO to JSON rather than concatenating strings manually.

The result should:

- Contain only the fields needed for the next response.
- Use clear field names and values consistent with the schema and business domain.
- Optionally include status, data source, or update timestamp if that helps the model answer accurately.
- Exclude full entities, unnecessary personal data, tokens, secrets, SQL, or stack traces.
- Have a bounded size so it does not bloat the context window or model cost.

For large results, return a bounded subset of data, a reference ID, or a message indicating that the query needs to be narrowed. Do not return entire records or unbounded lists to the model.

If you implement the callback yourself, you directly produce the result `String`. `ToolCallResultConverter` is a useful extension point for method/function declaration styles whose return objects need conversion; it does not change the `ToolCallback.call(...)` contract of returning a `String`.

## Error Handling and Business Outcomes

A callback can encounter several kinds of errors:

1. Invalid or unconvertible JSON.
2. Missing parameters or validation violations.
3. Resource not found.
4. User lacks access permission.
5. Business state does not allow the operation.
6. Downstream service timeout, connection loss, or rate limit.
7. Failure to serialize the result.

Distinguish normal business outcomes from execution failures. For example, "customer not found" may be a safe structured result for the model to explain. Database errors or internal authentication failures should not be turned into "not found" because that masks the incident.

Spring AI and application configuration may provide a tool exception-handling mechanism. Use the policy appropriate for your running version: some errors are converted into a sanitized tool result for the model to respond to, while others should halt the request and throw an error to the caller. Never swallow all exceptions and return an empty string.

For a custom callback, throw `ToolExecutionException` when execution fails. `ToolExecutionExceptionProcessor` receives this exception and decides whether to convert an error message into a tool result for the model or throw the error back to the caller. In the current default configuration, a runtime exception's message may be sent back to the model; the property `spring.ai.tools.throw-exception-on-error=true` instructs it to throw the error to the caller. Therefore, do not wrap raw database messages or internal exceptions and let them be sent by default. Use sanitized messages and/or configure a custom processor to control error content.

Do not return `ex.getMessage()` indiscriminately. The message may contain SQL, table names, internal paths, hosts, tokens, or user data. Record technical details in logs with sensitive data masked; return a short message with an error code or safe status.

## Safety for Write Operations and Idempotency

For read-only tools, risks typically lie in access control and returned data. For write tools such as creating orders, canceling orders, making payments, or updating profiles, additional safeguards are needed:

- Require user confirmation for sensitive operations per product policy.
- Check current state before performing a state transition.
- Use an idempotency key or unique request ID to prevent duplicate execution when the model/provider retries.
- Set timeouts and retry only when the operation can be safely repeated.
- Record an audit event with actor, resource, outcome, and correlation ID.
- Limit call counts and verify permissions on each individual resource.

The model may call the same tool again or generate multiple tool calls in a single turn. A callback must not assume each request is executed only once.

## Lifecycle, Thread Safety, and Configuration

Callbacks are typically registered and reused across many requests. Design them as components that can be invoked concurrently:

- Inject shared, thread-safe dependencies such as services, configured `ObjectMapper`, and clients.
- Keep `ToolDefinition` immutable after initialization.
- Do not write input, context, results, or conversation state into shared mutable fields.
- Create local variables for each invocation.
- If an underlying client is not thread-safe, synchronize access or create clients appropriately according to the library's documentation.
- Configure timeouts, connection pools, rate limits, and concurrency limits on the corresponding client or service.

Do not place endpoints, API keys, or user tenants inside descriptions or schemas. Environment configuration and secret managers are the proper places to manage connection details.

## When Should You Implement ToolCallback Yourself?

| Need | Typically Suitable Approach |
|---|---|
| A simple Java method with Spring dependencies | `@Tool` or `MethodToolCallback`. |
| An existing `Function`/`Supplier` | `FunctionToolCallback`. |
| Full control over schema, parser, routing, or custom protocol integration | Implement `ToolCallback` yourself. |
| Reusing an external adapter with specialized transformation logic | A custom callback can be used to wrap that adapter. |

Do not implement it yourself just to rename a method or rewrite a simple service call. Every custom callback increases the code you must test and maintain: schema, parsing, validation, context, results, and errors.

## Testing a Custom ToolCallback

Tests should focus on the contract and execution boundaries:

| Scenario | What to Verify |
|---|---|
| Tool definition | Name, description, and schema are stable and match parsing code. |
| Valid JSON | DTO is constructed properly and the service receives the expected arguments. |
| Malformed JSON | Callback rejects it with a controlled error. |
| Missing fields or wrong types | Validation blocks execution before calling the service. |
| Extra fields | Reject/ignore behavior matches the chosen policy. |
| Valid context | Identity and tenant are passed accurately to the service. |
| Missing or mistyped context | Callback rejects safely. |
| Unauthorized access | Service does not return data belonging to another user/tenant. |
| Large or sensitive result | Data is bounded and unnecessary fields are stripped. |
| External service errors | Timeouts, retries, and error messages follow policy. |
| Concurrent calls | No context or state leaks between two requests. |
| Retried write operation | Idempotency prevents unintended duplicate execution. |

In addition to unit tests for the parser and callback logic, write integration tests that register the callback with `ChatClient` or `ToolCallingManager` according to your project version's API. Inspect the actual schema sent to the provider and verify the tool result is properly linked to the tool call. Use a mock model for reproducible tests; use a real model in a controlled evaluation suite to assess tool selection.

## Practice Exercise

Build the `lookupCustomer` callback yourself:

1. Create `CustomerLookupInput` with a `customerId` field.
2. Create `ToolDefinition` with a name, description, and schema containing only `customerId`.
3. Write `CustomerLookupTool implements ToolCallback` and inject `ObjectMapper` and `CustomerQueryService`.
4. Parse JSON into the DTO, validate the customer ID, and reject invalid input.
5. Retrieve `userId` from `ToolContext` if supported by the API; do not take `userId` from JSON arguments.
6. Call a permission-checking service and serialize the result into a JSON string.
7. Test malformed JSON, missing context, unauthorized access, oversized results, and two concurrent requests.
8. Register the callback in a chat request and verify the full tool call lifecycle.

You are done when you can clearly explain what the callback publishes, what data it receives from the model, what data it receives from the application, how it executes, what result it returns, and how it handles errors.

## Pre-Production Checklist for Your Callback

- [ ] `getToolDefinition()` returns a name, description, and schema matching the implementation.
- [ ] The schema only exposes business arguments that the model is allowed to generate.
- [ ] JSON is parsed with a configured converter and deserialized into a concrete type.
- [ ] Input is re-validated at runtime.
- [ ] `ToolContext` is received separately and contains only trusted application-provided data.
- [ ] The service checks permissions on the specific user, tenant, and resource.
- [ ] Results are serialized into a structured string with bounded size and sensitive data removed.
- [ ] Errors are classified without leaking stack traces or internal details.
- [ ] The callback is concurrency-safe and does not store per-request state in shared fields.
- [ ] Write operations have confirmation, auditing, and idempotency when required.
- [ ] Unit tests, integration tests, and schema/provider checks are in place.

Implementing `ToolCallback` yourself means taking responsibility for the entire contract between the model and application code. A reliable callback publishes a clear schema, validates every argument, keeps trusted context separate from model data, executes through an authorized service, and returns safe results so the model can continue the conversation.
