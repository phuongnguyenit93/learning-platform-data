# Augmenting Tool Input Schemas with AugmentedToolCallbackProvider When Supported

A Spring AI tool typically has fixed business parameters: `orderId` to look up an order, `customerId` to view a profile, or `keyword` to search documents. Sometimes an application wants the model to supply **additional context about the tool call itself**, such as the query purpose, which answer section will use the result, or an analytics label. That information is helpful for observability, yet adding extra parameters to every `@Tool` method is unnecessary.

Spring AI's `AugmentedToolCallbackProvider<T>` lets you wrap existing callbacks and **add properties to the input JSON Schema seen by the model**. The model is asked to return those extra fields; the wrapping callback extracts them into a Java `record` and sends them to a `Consumer`. By default, augmented fields are **stripped from the JSON arguments before calling the underlying tool**. As a result, business method signatures stay untouched.

This capability **depends on the Spring AI version**: official documentation for the 1.1.x and 2.x branches describes `AugmentedToolCallbackProvider`, whereas 1.0.9 docs do not describe this API. This lesson follows Spring AI **2.1.0**, while noting the different registration style in 1.1.x and fallback options when your version does not support it.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **input schema augmentation** from modifying business methods, modifying tool results, and passing `ToolContext`.
- Explain the flow where the model sees the augmented schema, sends JSON arguments, the consumer receives metadata, and the delegate is called.
- Define a Java `record` with `@ToolParam` to describe extra fields.
- Use `AugmentedToolCallbackProvider.builder()` with `toolObject(...)`, `argumentType(...)`, and `argumentConsumer(...)`.
- Distinguish `toolObject(...)` from `delegate(ToolCallbackProvider)`.
- Understand `removeExtraArgumentsAfterProcessing(true/false)` and its impact on the underlying tool.
- Check version support prerequisites and `ChatClient` API names.
- Treat model-generated metadata as **untrusted**, never using it for identity, authorization, or authoritative proof.
- Test the schema, payload sent to the delegate, metadata events, and cases where the model returns missing/invalid values.
- Avoid adding superfluous fields that increase tokens, collide with names, or leak data through logs.

## When Should You Augment Inputs?

Suppose an existing tool only needs an order ID:

~~~java
@Tool(description = "Look up order status by ID")
public OrderStatus getOrderStatus(String orderId) {
    return orderService.findStatus(orderId);
}
~~~

The model is given a schema containing only `orderId`. Yet the assistant may sometimes need to tag **what the result will be used for**: answering the user directly, cross-checking another source, or summarizing into a report. Instead of modifying dozens of methods into:

~~~java
// Do not add extra telemetry-only fields to every method.
public OrderStatus getOrderStatus(
        String orderId,
        String requestPurpose,
        String answerSection) { /* ... */ }
~~~

the application can keep the original tool signature untouched, and declare `requestPurpose` and `answerSection` in the augmentation layer.

Fields should represent **information the model can reasonably estimate from the conversation**. They are unsuitable for asking the model to supply a trusted tenant ID, authenticated user ID, access token, approval code, or server-side read timestamp.

| Need | Suitable mechanism | Who supplies the data? |
|---|---|---|
| `orderId` for lookup | Original `@Tool` parameter / input schema | Model from user request |
| `requestPurpose` to classify intent | Augmented input schema | Short description by model |
| `answerSection` for content analytics | Augmented input schema | Chosen by model |
| `tenantId`, `userId`, access permissions | `ToolContext` and security principal | Authenticated backend |
| `requestId`, trace ID | `ToolContext` / observability context | Backend |
| Source API `retrievedAt` | Metadata from gateway/service | Application or source |
| Results and source info returned to model | Tool result DTO | Callback / business service |

**Key point:** schema augmentation makes the model produce extra **input arguments**; it does not turn model-generated data into trusted internal context.

## Flow Before and After Augmentation

### Without Augmentation

~~~mermaid
flowchart LR
    A[Original tool: getOrderStatus] --> B[ToolDefinition + inputSchema]
    B --> C[Model]
    C -->|orderId| D[ToolCallback]
    D --> E[OrderService]
    E --> F[Tool result]
~~~

The model only knows parameter `orderId`; Spring AI passes arguments to the callback and the callback executes the tool.

### Using AugmentedToolCallbackProvider

~~~mermaid
flowchart TD
    A[Original tool / ToolCallbackProvider] --> B[AugmentedToolCallbackProvider]
    R[Java record containing extra fields] --> B
    B --> C[ToolDefinition with augmented inputSchema]
    C --> M[Chat Model]
    M -->|JSON: orderId + requestPurpose + answerSection| W[AugmentedToolCallback]
    W --> X[Extract extra record]
    X --> H[AugmentedArgumentEvent]
    H --> U[argumentConsumer]
    W --> P[Strip extra fields if true]
    P --> D[Original ToolCallback]
    D --> S[Business service]
    S --> Z[Tool result]
~~~

Workflow:

1. Obtain the original `ToolCallback` along with `ToolDefinition.inputSchema()`.
2. Use a Java `record` type to generate schemas for the extra fields.
3. Merge schemas into the input schema visible to the model; **do not** change the original tool's signature.
4. The model returns a tool call containing original arguments plus augmented fields.
5. `AugmentedToolCallback` extracts the augmented fields into the record; `argumentConsumer` receives `AugmentedArgumentEvent`.
6. If `removeExtraArgumentsAfterProcessing(true)`, the wrapper removes those fields from the input before calling the original callback.
7. The business result returns to the tool calling loop as normal.

`AugmentedToolCallbackProvider` is a **`ToolCallbackProvider`**, not an `Advisor`. Within the "Advisor Extensions" chapter, it still operates at the **callback/schema layer** of the tool calling loop; there is no need to write a new advisor merely to add fields.

## Version Support Prerequisites

| Version | Documentation status and required API | How to supply to ChatClient |
|---|---|---|
| Spring AI 1.0.9 | Tool Calling docs do not describe `AugmentedToolCallbackProvider`. Do not assume this class exists in dependencies. | If API is absent, wrap `ToolCallback` manually or use explicit business parameters |
| Spring AI 1.1.8 | Has *Tool Argument Augmentation* section, `AugmentedToolCallbackProvider`, and `AugmentedArgumentEvent` | Documentation example uses `defaultToolCallbacks(provider)` |
| Spring AI 2.0.x | Has package `org.springframework.ai.tool.augment` and callback wrappers | Documentation example uses `defaultTools(provider)` |
| Spring AI 2.1.0 | Stable docs continue describing provider, wrapper, and utilities | `defaultTools(provider)` or `prompt().tools(provider)` |

When upgrading, compare the **Spring AI BOM**, Javadoc, and `ChatClient` signatures. A documentation snippet using `defaultToolCallbacks(...)` from 1.1 cannot be copied verbatim into code targeting 2.1.0 without checking.

### Other Prerequisites

- **Java record:** the augmentation type `T` is bounded as `T extends Record`. Use a Java version supporting records and matching the JDK level required by Spring AI/BOM.
- **Tool calling:** the model/provider must support declaring tools and returning JSON arguments matching schemas. Providers may impose rules on strict schemas and `required` flags.
- **Valid schema:** the original schema must be a valid JSON input schema, and extra field names must not collide with original parameter names.
- **Source tool exists:** requires an object with `@Tool` methods or a valid `ToolCallbackProvider`.
- **Logging policy:** augmented data originates from the model and may contain user content or unsafe text; filtering rules must exist before writing telemetry.

This is a Spring AI API managed on the application side. It does not require the model provider to have a special feature named "augmented tool callback". The model simply needs to see and populate the expanded input schema.

## Starting with a Local Java Tool

### Step 1: Keep the Business Method Clean

Example service looking up order status with authorization:

~~~java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
        name = "getOrderStatus",
        description = "Look up status of an order the user is authorized to view"
    )
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String tenantId =
                (String) toolContext.getContext().get("tenantId");
        String userId =
                (String) toolContext.getContext().get("userId");

        return orderQueryService.getVisibleStatus(
                tenantId, userId, orderId
        );
    }
}
~~~

`OrderQueryService` and `OrderStatus` are illustrative business types. Even if the model supplies a valid `orderId`, the service must still verify that the user belongs to the tenant and is allowed to view the order. `ToolContext` is built by the backend per request, not by the model.

### Step 2: Declare Extra Fields with a Record

~~~java
import org.springframework.ai.tool.annotation.ToolParam;

public record ModelUseMetadata(
    @ToolParam(
        description = "Purpose of using the result, brief description",
        required = false
    )
    String requestPurpose,

    @ToolParam(
        description = "Usage label: SUMMARY, CROSS_CHECK, or OTHER",
        required = false
    )
    String answerSection
) {}
~~~

Both fields are **optional**. The model may omit them, and you should not force the model to fabricate a purpose or unknown label.

`@ToolParam` on record components helps `ToolInputSchemaAugmenter` generate names, descriptions, types, and required flags. If a field is genuinely required by contract, you can set `required = true`; the model is then asked to supply a value, yet the backend **must still validate it**. Marking required does not make a value trustworthy.

### Step 3: Wrap the Tool with AugmentedToolCallbackProvider

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.tool.augment.AugmentedToolCallbackProvider;

@Configuration(proxyBeanMethods = false)
public class AugmentedToolConfiguration {

    @Bean
    AugmentedToolCallbackProvider<ModelUseMetadata> orderToolProvider(
            OrderTools orderTools,
            MeterRegistry meterRegistry) {

        return AugmentedToolCallbackProvider
                .<ModelUseMetadata>builder()
                .toolObject(orderTools)
                .argumentType(ModelUseMetadata.class)
                .argumentConsumer(event -> {
                    ModelUseMetadata metadata = event.arguments();

                    if (metadata == null) {
                        return;
                    }

                    // Only record counts; do not log rawInput() or free-form text.
                    meterRegistry.counter(
                            "ai.tool.augmented.call",
                            "tool",
                            event.toolDefinition().name()
                    ).increment();

                    // If recording labels, use only a checked allowlist of labels.
                    String label = switch (
                            metadata.answerSection() == null
                                ? ""
                                : metadata.answerSection()
                    ) {
                        case "SUMMARY" -> "summary";
                        case "CROSS_CHECK" -> "cross_check";
                        default -> "other";
                    };

                    meterRegistry.counter(
                            "ai.tool.augmented.section",
                            "section",
                            label
                    ).increment();
                })
                .removeExtraArgumentsAfterProcessing(true)
                .build();
    }
}
~~~

Other components such as `MeterRegistry` come from the application's metrics infrastructure. The example uses a small label set rather than passing model-generated strings directly as metric tags due to high-cardinality risks.

With `toolObject(orderTools)`, the wrapper creates callbacks matching the `@Tool` methods on the object and augments their schemas. When you want to apply augmentation to **only one tool**, use an object with one tool or wrap that specific callback via `ToolCallbackProvider.from(...)` to avoid accidentally augmenting every tool.

### Step 4: Register with ChatClient

With Spring AI **2.0.x/2.1.0**:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(orderToolProvider)
        .build();
~~~

Or add the provider only on the relevant request:

~~~java
String answer = chatClient.prompt()
        .user("Check status of order DH-1024")
        .tools(orderToolProvider)
        .toolContext(Map.of(
                "tenantId", authenticatedUser.tenantId(),
                "userId", authenticatedUser.userId()
        ))
        .call()
        .content();
~~~

Here `authenticatedUser` must come from a trusted backend authentication source.

With Spring AI **1.1.x**, the documentation examples use:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultToolCallbacks(orderToolProvider)
        .build();
~~~

Do not mix both registration styles just to be "safer". Use the API of your project's exact version and never register the same callback twice under the same name.

## Schema Before and After Augmentation

This is a conceptual illustration for `getOrderStatus`. Actual JSON Schemas may contain extra fields such as `additionalProperties` or descriptions produced by the generator/version.

### Original Schema

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID to look up"
    }
  },
  "required": ["orderId"]
}
~~~

### Augmented Schema Sent to Model

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID to look up"
    },
    "requestPurpose": {
      "type": "string",
      "description": "Purpose of using the result, brief description"
    },
    "answerSection": {
      "type": "string",
      "description": "Usage label: SUMMARY, CROSS_CHECK, or OTHER"
    }
  },
  "required": ["orderId"]
}
~~~

The model may send:

~~~json
{
  "orderId": "DH-1024",
  "requestPurpose": "Answer delivery progress question",
  "answerSection": "SUMMARY"
}
~~~

`argumentConsumer` receives the record:

~~~java
new ModelUseMetadata(
    "Answer delivery progress question",
    "SUMMARY"
)
~~~

With `removeExtraArgumentsAfterProcessing(true)`, the original callback receives arguments equivalent to:

~~~json
{
  "orderId": "DH-1024"
}
~~~

The method `getOrderStatus(String orderId, ToolContext ctx)` does not need `requestPurpose` or `answerSection` parameters. `ToolContext` continues to be passed per request as before.

> **Note:** The schema transformer adjusts **tool inputs seen by the model**; it does not automatically add properties to result DTOs or change Java signatures. Data received by the consumer from the model must never be treated as system-verified telemetry.

## Roles of Components in the augment Package

Spring AI provides the main components under `org.springframework.ai.tool.augment`:

| Component | Responsibility |
|---|---|
| `AugmentedToolCallbackProvider<T extends Record>` | Wraps an object containing tools or another `ToolCallbackProvider`, producing augmented callbacks |
| `AugmentedToolCallback<T extends Record>` | Wraps an individual callback, swaps input schema, and handles extra arguments before delegating |
| `AugmentedArgumentEvent<T>` | Holds `toolDefinition()`, `rawInput()`, and `arguments()` |
| `ToolInputSchemaAugmenter` | Low-level utility to add one or a group of fields to a JSON Schema |
| `ToolInputSchemaAugmenter.AugmentedArgumentType` | Describes name, type, description, and required flag of a new field |

### What Does AugmentedArgumentEvent Contain?

`argumentConsumer(event -> ...)` receives an event with:

- `event.toolDefinition()`: the tool definition associated with the call.
- `event.rawInput()`: raw JSON of the tool call, including both business arguments and augmented fields.
- `event.arguments()`: extracted record `T`; per Javadoc, this value may be `null`.

The consumer may receive events from multiple tools if the provider wraps an object with multiple methods. When routing logic is needed, inspect `event.toolDefinition().name()` and check the record value.

**Do not log full `rawInput()`** in production: it may contain user identifiers, query parameters, or personal data. If auditing is needed, store filtered metadata or a backend-generated correlation ID and follow retention policies.

### Is Tool Metadata Preserved?

Spring AI 2.1.0 Javadoc for `AugmentedToolCallback` states that `getToolMetadata()` delegates to the underlying callback's metadata, preserving attributes such as `returnDirect()` and `requiresConfirmation()`. Therefore, schema augmentation should not silently turn a confirmation-required tool into an unconfirmed one.

Even so, for tools with side effects, write integration tests verifying policy behavior on your exact version. Never rely on augmentation as an approval, authorization, or data-restriction mechanism.

## Wrapping an Existing ToolCallbackProvider

You do not always own the class with `@Tool`. You might already have callbacks from `FunctionToolCallback`, a library, or an MCP client.

The builder supports two mutually alternative sources:

- `.toolObject(existingToolObject)`: scans an object with `@Tool` methods and wraps generated callbacks.
- `.delegate(existingProvider)`: takes callbacks from another provider and wraps them.

Example from a function callback:

~~~java
import org.springframework.ai.tool.FunctionToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.augment.AugmentedToolCallbackProvider;

FunctionToolCallback original = FunctionToolCallback
        .builder("lookupOrder", orderService::lookup)
        .description("Look up order by ID")
        .inputType(OrderLookupRequest.class)
        .build();

ToolCallbackProvider originalProvider =
        ToolCallbackProvider.from(original);

AugmentedToolCallbackProvider<ModelUseMetadata> augmented =
        AugmentedToolCallbackProvider
                .<ModelUseMetadata>builder()
                .delegate(originalProvider)
                .argumentType(ModelUseMetadata.class)
                .argumentConsumer(event -> {
                    ModelUseMetadata metadata = event.arguments();
                    if (metadata != null) {
                        metrics.recordToolSelection(
                                event.toolDefinition().name(),
                                metadata.answerSection()
                        );
                    }
                })
                .removeExtraArgumentsAfterProcessing(true)
                .build();
~~~

`metrics.recordToolSelection(...)` is an application method that must validate/sanitize labels before recording; it is not a Spring AI API. `OrderLookupRequest` and `OrderService` are also illustrative business types. You can pass `.tools(augmented)` per request or `.defaultTools(augmented)` on the builder.

If the delegate is an MCP `ToolCallbackProvider`, schema augmentation still runs on the Spring AI client side over callbacks returned by that provider. However, check whether the MCP server accepts extra arguments if `removeExtraArgumentsAfterProcessing(false)` is set. In practice, keep `true` so the MCP server receives the exact original schema; also test callback names, catalog refreshes, and metadata fields forwarded to `_meta`.

## removeExtraArgumentsAfterProcessing(true/false)

This setting determines **which input is forwarded to the original callback**, not whether the model sees the new fields.

| Value | Effect | Recommendation |
|---|---|---|
| `true` (default) | Extracts metadata, removes augmented fields before calling delegate | Best default when you do not want to alter the original tool contract |
| `false` | Still extracts metadata, but retains extra fields in JSON sent to delegate | Use only when the delegate explicitly accepts or ignores unknown fields |

Example:

~~~java
.removeExtraArgumentsAfterProcessing(true)
~~~

Even though the model returns `requestPurpose`, the original tool receives only `orderId`.

If set to:

~~~java
.removeExtraArgumentsAfterProcessing(false)
~~~

the original tool may receive `requestPurpose` and `answerSection` as well. For DTOs with unknown-property checks, strict schema validation, or MCP servers validating input schemas, those extra fields can cause errors. Do not set `false` simply to let the consumer read metadata — the consumer already receives the record before the delegate runs.

**Rule of thumb:** unless there is an explicit business requirement, keep `true`.

## Adding Fields with Low-Level ToolInputSchemaAugmenter

`AugmentedToolCallbackProvider` is the high-level option when you want to alter schemas and handle extras before invoking the delegate. When you only want to manipulate schemas, `ToolInputSchemaAugmenter` provides a dedicated API.

Example adding one property:

~~~java
import org.springframework.ai.tool.augment.ToolInputSchemaAugmenter;

String schema = ToolInputSchemaAugmenter.augmentToolInputSchema(
        originalCallback.getToolDefinition().inputSchema(),
        "requestPurpose",
        String.class,
        "Purpose of using the result described by the model",
        false
);
~~~

This method takes: original schema, property name, Java type, description, and required flag. The utility also has overloads accepting a list of `AugmentedArgumentType` and `toAugmentedArgumentTypes(YourRecord.class)` to extract field descriptors from a record.

**Warning:** modifying `ToolDefinition.inputSchema()` alone without a wrapper processing JSON arguments can send out-of-contract parameters to the original tool. If you need safe augmentation and argument extraction, use `AugmentedToolCallbackProvider` or `AugmentedToolCallback` rather than altering the schema alone.

### Avoiding Name and Structural Collisions

- Never add a field with the same name as an original parameter, such as adding `orderId` again.
- Never reuse an augmented field name with two different meanings across versions.
- Avoid complex data types if the model/provider does not support the corresponding schema.
- Write clear `@ToolParam(description=..., required=...)` annotations.
- Do not ask for information the model has no basis to know.
- If the original schema specifies `additionalProperties: false`, test the augmented schema and delegate payload instead of concatenating JSON strings manually.

## Distinguishing Augmentation, ToolContext, and Advisors

These three mechanisms serve different purposes:

| Mechanism | Is data visible to the model? | Purpose |
|---|---|---|
| Original input schema | Yes | Business parameters of the tool |
| Augmented tool input schema | Yes | Lets the model attach metadata to tool arguments |
| `ToolContext` | Not sent in tool schema | Internal request data supplied by app: user, tenant, request ID |
| `ToolCallingAdvisor` | Not a schema field | Orchestrates the model–tool calling loop and returns tool results |
| `ToolCallbackProvider` | Model sees only final callback definitions | Supplies one or more callbacks to the request |
| Tool result converter | Model sees output after tool runs | Converts callback return value into a tool result |

For example, the need "know which user invoked the tool" must use the authenticated principal and `ToolContext`, not:

~~~java
// Untrusted: the model can fabricate userId.
public record UnsafeMetadata(String userId, String tenantId) {}
~~~

Similarly, to record the actual timestamp when a tool read the database, the backend must generate the timestamp via `Clock`. A `readAt` field emitted by the model in augmented JSON does not prove when data was read.

Regarding the "Advisor Extensions" chapter, remember that augmentation happens at the **callback boundary**; it does not add an advisor, enforce authorization, or replace the multi-round orchestration logic of `ToolCallingAdvisor`.

## Using Model-Generated Metadata Safely

### Metadata Is a Model Claim, Not Evidence

`requestPurpose` or `answerSection` can help analyze how the model uses tools, but they are not "system ground truth". The model can pick the wrong label, return text violating the description, or be influenced by user content.

Therefore:

- Use labels only for telemetry or low-stakes categorization hints.
- Never rely on labels to grant permissions, select tenants, or bypass approval.
- Never let the model decide security classification, role, or policy enforcement.
- Never interpret a model-reported `confidence` field as a calibrated probability or guaranteed reliability.
- Do not use a "reasoning" field to request/extract internal model reasoning. If an explanation is needed, ask for a **brief, high-level purpose description**; do not treat it as a private chain of thought.

### Avoiding Leaks via Logging and Metrics

`event.rawInput()` may contain customer IDs, search queries, or sensitive content. Do not log full payloads without policies and sanitization. `event.arguments()` also comes from model-generated JSON.

If recording metrics, constrain the label set:

~~~java
String section = switch (String.valueOf(metadata.answerSection())) {
    case "SUMMARY" -> "summary";
    case "CROSS_CHECK" -> "cross_check";
    default -> "other";
};

counter("ai.tool.section", "section", section).increment();
~~~

Never use free-form `requestPurpose` as a metric tag. Unbounded strings create unbounded cardinality, raise costs, and overload observability systems.

If text must be stored for analytics, store it only in a separately controlled pipeline with retention, access controls, PII scrubbing, and audit logging. Do not perform heavy I/O or long blocking waits inside `argumentConsumer`; it sits on the tool execution path and will add latency.

### Consumers Can Fail

Javadoc allows `event.arguments()` to be `null`. Handle nulls, missing fields, out-of-enum values, and deserialization/validation errors per version contract.

If the consumer throws an exception before the delegate runs, the tool call may fail to complete as expected. For non-critical telemetry, use bounded writes and explicit error handling; for mandatory policies, validate and fail safely rather than trusting model-generated values.

## Multiple Tools in One Provider

When `toolObject(...)` has multiple `@Tool` methods, the provider wraps all matching callbacks. The same augmentation record is added to every schema.

Example:

~~~java
@Component
class CustomerTools {
    @Tool(description = "Look up customer")
    CustomerSummary getCustomer(String customerId) { /* ... */ }

    @Tool(description = "List orders")
    List<OrderSummary> getOrders(String customerId) { /* ... */ }
}
~~~

If the whole object is wrapped with `ModelUseMetadata`, both `getCustomer` and `getOrders` expose `requestPurpose` and `answerSection`. You can check the tool name via `AugmentedArgumentEvent.toolDefinition()`.

Consider:

1. Are the augmented fields truly appropriate for **every** tool?
2. Does it inflate schema tokens for tools that need no metadata?
3. Do special tools like write tools or MCP server tools require stricter schemas?
4. Should you use multiple smaller providers rather than wrapping the entire catalog?

For large tool catalogs, augmentation lengthens every input schema and increases token costs. Avoid wrapping every tool by default when only a few need extra metadata.

## Preserving Business Execution Mechanisms

Schema augmentation does not replace other Spring AI mechanisms:

- **`ToolCallbackResolver`:** still needed to look up callbacks by name when using dynamic resolution.
- **`ToolContext`:** still carries trusted backend data to tools.
- **`ToolCallingAdvisor`:** still orchestrates the tool calling loop and model calls.
- **`ToolMetadata.returnDirect`:** still decides whether results return directly instead of back to the model per version behavior.
- **`ToolMetadata.requiresConfirmation`:** still determines whether an operation needs approval when that feature is enabled.
- **Retry/deadline/idempotency:** remain responsibilities of the service and orchestration layers.

A tool with `requiresConfirmation` metadata does not become automatically "approved" simply because the consumer receives `requestPurpose = "approved"`. Approval must come from the application's trusted confirmation mechanism.

## Testing Schema Augmentation

Test at least three levels: schema generation, callback invocation, and `ChatClient` integration.

### 1. Unit Test Augmented Schema

Create a test tool or `@Tool` method and its wrapping provider. Retrieve the augmented callback:

~~~java
ToolCallback[] callbacks = augmentedProvider.getToolCallbacks();

assertThat(callbacks).hasSize(1);

JsonNode schema = objectMapper.readTree(
        callbacks[0].getToolDefinition().inputSchema()
);

assertThat(schema.path("properties").has("orderId")).isTrue();
assertThat(schema.path("properties").has("requestPurpose")).isTrue();
assertThat(schema.path("properties").has("answerSection")).isTrue();
assertThat(schema.path("required").toString()).contains("orderId");
~~~

Since fields in `ModelUseMetadata` are marked `required = false`, also verify `requestPurpose` and `answerSection` are absent from the `required` array. Avoid comparing the whole JSON against a rigid string; property ordering or generator formatting can vary across versions.

### 2. Unit Test Consumer and Delegate

Use a test object with a `@Tool` method accepting the original parameter. Pass JSON containing extra fields:

~~~java
AtomicReference<ModelUseMetadata> captured = new AtomicReference<>();

AugmentedToolCallbackProvider<ModelUseMetadata> provider =
        AugmentedToolCallbackProvider.<ModelUseMetadata>builder()
                .toolObject(testTools)
                .argumentType(ModelUseMetadata.class)
                .argumentConsumer(e -> captured.set(e.arguments()))
                .removeExtraArgumentsAfterProcessing(true)
                .build();

ToolCallback callback = provider.getToolCallbacks()[0];

String result = callback.call("""
    {
      "orderId": "DH-1024",
      "requestPurpose": "Check delivery progress",
      "answerSection": "SUMMARY"
    }
    """);

assertThat(captured.get()).isNotNull();
assertThat(captured.get().answerSection()).isEqualTo("SUMMARY");
assertThat(result).contains("DH-1024");
~~~

`testTools` must be a test fixture with a `@Tool` method returning output containing the order ID. To verify extra stripping, wrap a spy delegate and assert the received JSON **does not contain** `requestPurpose` or `answerSection`. For `removeExtraArgumentsAfterProcessing(false)`, write the inverse test verifying behavior and that the delegate accepts extra fields.

### 3. Integration Test via ChatClient

Use a fake `ChatModel` returning a tool call matching the new schema and verify:

1. The model receives the schema with augmented fields.
2. The model returns arguments including `orderId` and extra metadata.
3. The consumer receives one `AugmentedArgumentEvent` with the exact tool name.
4. The original callback executes once with `orderId`.
5. `ToolContext` contains tenant/user from the request, never replaced by model-generated metadata.
6. The tool result returns to the model through `ToolCallingAdvisor` to generate the final answer.
7. No error occurs when the model omits optional fields.
8. Unknown/invalid labels are normalized or handled per policy.
9. If the original tool requires approval/returnDirect, metadata is preserved and checked properly.

Add separate tests for callbacks from `ToolCallbackProvider.from(...)`, from `toolObject(...)`, and for builds where the dependency version lacks the augmentation class (legacy branch builds must use an alternative implementation).

## When the Version or Provider Does Not Support It

If your project uses Spring AI 1.0.x or lacks `org.springframework.ai.tool.augment.AugmentedToolCallbackProvider`, do not assume copying imports from 2.1 documentation will compile or run.

Alternatives:

### Option A: Add Parameters to the Business DTO When Needed for the Operation

If the extra field is a genuine business parameter, put it directly into the method or DTO:

~~~java
public record SearchRequest(
        String query,
        String desiredFormat
) {}

@Tool(description = "Search documents and return in requested format")
public SearchResult search(SearchRequest request) {
    return searchService.search(request);
}
~~~

This is clearer than augmentation because `desiredFormat` is part of the tool's contract, not telemetry metadata.

### Option B: Write a Custom ToolCallback Wrapper on Older Versions Without the API

A wrapper can:

1. Read `ToolDefinition` of the original callback.
2. Build an augmented schema using an appropriate API or controlled JSON Schema manipulation.
3. On `call(...)`, parse the model's JSON arguments.
4. Extract extra fields and pass them to the consumer.
5. Remove those fields from JSON before calling the delegate.
6. Preserve `ToolMetadata` and forward `ToolContext`.
7. Return the delegate's result unchanged.

This approach requires more code and testing, especially around `required`, `additionalProperties`, and exception handling. Avoid editing JSON Schemas via raw string concatenation.

### Option C: Use ToolContext When the Application Must Supply the Value

If the real goal is user ID, tenant, trace ID, or policy version, augmentation is unnecessary. Put those values into `ToolContext` from the backend and keep them out of the JSON Schema sent to the model.

## Common Mistakes

- **Thinking augmentation adds parameters to Java methods:** it expands the schema seen by the model and wraps callbacks; original methods keep their signatures.
- **Confusing it with changing output schemas:** this API handles **tool input schemas**, not transforming tool result DTOs.
- **Assuming model-generated metadata is trustworthy:** the model may guess, suffer prompt injection, or return invalid values.
- **Using augmented fields for tenant/user IDs:** obtain those from the security principal and `ToolContext`.
- **Setting `required = true` for fields the model cannot know:** the model may hallucinate values to satisfy the field.
- **Forgetting `removeExtraArgumentsAfterProcessing(true)` with strict delegates:** leftover JSON fields may fail deserialization/validation.
- **Forgetting to handle `event.arguments() == null`:** the consumer may throw an exception.
- **Logging full `rawInput()`:** may expose sensitive information in logs.
- **Using free-form text as metric labels:** creates high cardinality and increases cost.
- **Wrapping many tools when only one needs metadata:** bloats every schema unnecessarily.
- **Using 1.1.x `defaultToolCallbacks(...)` blindly in 2.x code:** registration APIs changed.
- **Using classes absent from the 1.0.x BOM:** verify the version or write a compatible wrapper.
- **Skipping approval/authorization because consumer received label `"approved"`:** that is merely model text.
- **Modifying `ToolDefinition` without handling JSON at execution:** the original tool may receive unexpected parameters.

## Pre-Adoption Checklist

- [ ] Verified Spring AI version and that package `org.springframework.ai.tool.augment` is on the classpath.
- [ ] Used `defaultToolCallbacks(...)` for 1.1.x or `defaultTools(...)` for 2.x per documentation.
- [ ] Model/provider supports the augmented input schema.
- [ ] Augmented Java type is a record with clear `@ToolParam` annotations.
- [ ] Augmented field names do not collide with original parameter names.
- [ ] Only requested fields the model has a valid basis to provide.
- [ ] Kept stripping extras enabled by default before calling delegates.
- [ ] Consumer handles null records, invalid labels, and errors safely.
- [ ] Never used augmented metadata as a source of authorization or approval.
- [ ] Never logged raw tool input; telemetry uses bounded cardinality.
- [ ] `ToolContext` is still passed from backend, never mixed into augmented schema.
- [ ] Tests cover schema/required flags, consumer, delegate input, metadata, and `ChatClient` loop.
- [ ] Tools with side effects still enforce approval, authorization, deadlines, and idempotency.

## Key Takeaways

`AugmentedToolCallbackProvider` is a wrapper for `ToolCallback`s that **expands the input schema** visible to the model. Extra fields are declared via a Java record, extracted for `argumentConsumer`, and by default stripped from the JSON sent to the underlying tool. It is useful for analytics metadata or usage intent, and **unsuitable** for identity and access-control data that the backend must authenticate.

The API is documented in Spring AI 1.1.x and 2.x; how the provider is registered with `ChatClient` varies by version. On Spring AI 1.0.x or environments lacking this API, use business DTOs, `ToolContext`, or a custom callback wrapper. Always verify the actual schema, delegate payload, and business execution permissions with tests rather than assuming the model fills every field accurately.

## References

- [Spring AI 2.1.0 — Tool Calling, Tool Argument Augmentation](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0.2 — Tool Calling, Tool Argument Augmentation](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 1.1.8 — Tool Calling, Tool Argument Augmentation](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html)
- [Spring AI 1.0.9 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI API — AugmentedToolCallbackProvider.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/augment/AugmentedToolCallbackProvider.Builder.html)
- [Spring AI API — AugmentedArgumentEvent](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/augment/AugmentedArgumentEvent.html)
- [Spring AI API — ToolInputSchemaAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/augment/ToolInputSchemaAugmenter.html)
