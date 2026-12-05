# Designing Structured and Semantically Clear Result DTOs

A tool's result is the data that Spring AI passes back to the model or returns directly to the application. Therefore, the return type must clearly express **what happened**, **what data is usable**, **what that data means and in what units**, and **how fresh the data is**. A well-defined DTO helps the model interpret results more accurately, keeps application tests stable, and avoids exposing internal system fields.

In Spring AI, the Java result of a method/function tool is converted into a `String` via `ToolCallResultConverter`. The default converter uses Jackson to serialize the object to JSON. Consequently, you should design a small, strongly typed DTO with a stable contract instead of returning a database entity, a framework object, or an arbitrary message string directly.

## 1. Where does a tool result go?

When a callback executes successfully, Spring AI takes the return value and converts it into a string to create the tool response. This string is typically sent back to the model so the model can continue reasoning and write the final answer. If the tool is configured with `returnDirect = true`, the result can be returned directly to the caller, bypassing the next model turn.

```mermaid
sequenceDiagram
    participant M as ChatModel
    participant O as ToolCallingManager
    participant T as ToolCallback
    participant S as Domain Service
    participant C as ToolCallResultConverter
    M-->>O: Tool call request
    O->>T: call(arguments, ToolContext)
    T->>S: Execute business logic
    S-->>T: Result DTO
    T->>C: convert(result, returnType)
    C-->>O: JSON String
    O-->>M: Tool response
    M-->>O: Next response
```

There are three contracts to keep separate:

| Contract | Purpose |
| --- | --- |
| Input schema | Describes the data the model is allowed to pass into the tool |
| Java return type | Describes the data returned by the business code |
| Tool result JSON | Serialized representation of the result for the model or caller to consume |

The input schema does not automatically define an output schema for the model. The Java return type and the serialized JSON are the actual output contract. Design and test that contract proactively.

## 2. Why return a DTO instead of an entity or String?

Suppose an inventory lookup tool returns `InventoryEntity` directly. The entity might contain internal IDs, lazy relationships, supplier details, import costs, audit fields, or attributes the model does not need to know. Serializing an entity can also cause circular references, unintended relationship loading, or overly large payloads.

Returning a string like `"12 items left"` is also problematic: the application cannot easily distinguish quantity, unit, check timestamp, and not-found status. The model has to infer values from prose, easily confusing "0 items" with "no data".

A dedicated DTO helps to:

- Expose only the fields required for the task.
- Keep data types explicit: numbers are numbers, dates/times are timestamps, and statuses are enums/codes.
- Separately represent success, not found, partial results, and business errors.
- Attach units of measurement, currency, source, and data timestamp.
- Maintain a stable contract when entities or the database change.
- Make it easy to write tests for the JSON content the model will receive.

## 3. A semantically clear result structure

An envelope pattern can consist of five parts:

| Field | Meaning | Design Rule |
| --- | --- | --- |
| `status` | Overall outcome | Use a stable enum, e.g. `SUCCESS`, `NOT_FOUND`, `PARTIAL` |
| `code` | Machine-checkable code | Stable, independent of display wording |
| `message` | Short explanation | Clearly states the outcome; no stack traces or sensitive data |
| `data` | Business payload | Typed DTO containing only necessary fields |
| `meta` | Context about the data | Timestamp, source, schema version, units, or pagination when needed |

Example of an inventory lookup result:

```json
{
  "status": "SUCCESS",
  "code": "INVENTORY_FOUND",
  "message": "Inventory information found.",
  "data": {
    "sku": "SKU-42",
    "warehouseCode": "HCM-01",
    "availableQuantity": 12,
    "quantityUnit": "EA"
  },
  "meta": {
    "dataAsOf": "2026-11-27T09:30:00Z",
    "source": "inventory-service",
    "schemaVersion": "1"
  }
}
```

The model can understand that `availableQuantity` is 12 `EA` units at warehouse `HCM-01`, and that the data was updated at a specific point in time. The application can also read the JSON and check `status` or `code` without parsing prose.

## 4. Declaring DTOs with Java records

Java records are well-suited for tool results because fields are explicitly declared and there are no setters. For example:

```java
import java.time.Instant;

public enum ToolResultStatus {
    SUCCESS,
    NOT_FOUND,
    PARTIAL
}

public record ResultMetadata(
        Instant dataAsOf,
        Instant generatedAt,
        String source,
        String schemaVersion) {
}

public record InventoryData(
        String sku,
        String warehouseCode,
        long availableQuantity,
        String quantityUnit) {
}

public record ToolResult<T>(
        ToolResultStatus status,
        String code,
        String message,
        T data,
        ResultMetadata meta) {

    public static <T> ToolResult<T> success(
            String code, String message, T data, ResultMetadata meta) {
        return new ToolResult<>(
                ToolResultStatus.SUCCESS, code, message, data, meta);
    }

    public static <T> ToolResult<T> notFound(
            String code, String message, ResultMetadata meta) {
        return new ToolResult<>(
                ToolResultStatus.NOT_FOUND, code, message, null, meta);
    }
}
```

`ToolResult<T>` is a reusable envelope, while `InventoryData` describes the inventory-specific payload. Do not create a giant DTO with dozens of nullable fields for every kind of tool; each tool should have a payload tailored to its purpose.

If the system needs partial results, you can add a `partial(...)` factory or a dedicated status along with metadata explaining which part is incomplete. Define statuses upfront and use them consistently across tools.

## 5. Writing tools that return DTOs instead of entities

A tool method can return `ToolResult<InventoryData>` directly. Spring AI receives this object and uses the converter to serialize it:

```java
import java.time.Instant;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(description = "Look up the available-to-sell quantity of a SKU at a warehouse.")
    public ToolResult<InventoryData> lookupInventory(
            @ToolParam(description = "Exact SKU code") String sku,
            @ToolParam(description = "Warehouse code to look up") String warehouseCode) {

        Instant now = Instant.now();
        return inventoryService.findAvailable(sku, warehouseCode)
                .map(snapshot -> ToolResult.success(
                        "INVENTORY_FOUND",
                        "Inventory information found.",
                        new InventoryData(
                                snapshot.sku(),
                                snapshot.warehouseCode(),
                                snapshot.availableQuantity(),
                                snapshot.quantityUnit()),
                        new ResultMetadata(
                                snapshot.dataAsOf(), now, "inventory-service", "1")))
                .orElseGet(() -> ToolResult.notFound(
                        "INVENTORY_NOT_FOUND",
                        "No inventory data found for the requested SKU and warehouse.",
                        new ResultMetadata(
                                null, now, "inventory-service", "1")));
    }
}
```

The example assumes `InventoryService.findAvailable(...)` returns `Optional<InventorySnapshot>` and `InventorySnapshot` is an internal application type. `Optional` here stays inside the service logic; the tool's return value is a concrete DTO. With `MethodToolCallback`, do not use `Optional` as the direct return type of the tool method.

Do not return `snapshot` directly if it is an entity or internal object. Mapping to `InventoryData` is the boundary that controls what data the model is allowed to see.

## 6. Distinguishing zero, not found, and unknown

This is one of the most important semantic distinctions:

| Scenario | Value to return | Meaning |
| --- | --- | --- |
| Queried and quantity is genuinely 0 | `status=SUCCESS`, `availableQuantity=0` | Data exists and the quantity is known |
| No matching record exists | `status=NOT_FOUND`, `data=null` | Resource not found for the lookup key |
| Source service failed to return data | Execution error or agreed technical status | Current quantity is unknown |
| Data exists but is not yet synchronized | `status=PARTIAL` or dedicated freshness status | Result exists but may be incomplete/stale |

Do not use `0` to represent "unknown". Do not use an empty list to represent a query error. Do not return `NOT_FOUND` when the source service times out because those two situations have different meanings.

For list queries, `items: []` typically means the query succeeded but no matching elements were found. If the query failed, return an error according to a separate error contract. For single-item lookups, `data: null` can represent not found; document the convention clearly in the DTO and tool description.

## 7. Using meaningful types and units

Do not turn every value into a `String`. Data types tell the model how to compare, calculate, and interpret results.

| Data | Appropriate type/representation | Notes |
| --- | --- | --- |
| Item quantity | `long` or `int` | Also return unit such as `EA`, `BOX`, `KG` |
| Price | `BigDecimal` | Always include ISO 4217 currency code such as `VND`, `USD` |
| Rate / Ratio | `BigDecimal` or `double` as required | Specify clearly whether ratio is `0.15` or `15` percent |
| Instant in time | `Instant` or `OffsetDateTime` | Serialize as ISO-8601 with timezone/offset |
| Business date | `LocalDate` | Do not attach a timezone if it is strictly a calendar date |
| Status | Enum or stable code | Do not use free-form prose as a logic key |
| Identifier | `String`, UUID | Do not coerce IDs that may have leading zeros into numbers |

Example with price:

```java
import java.math.BigDecimal;

public record PriceData(
        BigDecimal amount,
        String currency) {
}
```

```json
{
  "amount": 125000.00,
  "currency": "VND"
}
```

Do not return `"125.000"` without specifying whether the dot is a decimal separator or a thousands separator. Separate numeric data and unit codes help the model avoid confusion when aggregating or comparing values.

## 8. Timestamps, freshness, and data source

A result of "12 items in stock" is insufficient if the user is asking about current stock while the data is stale. The DTO should distinguish:

- `generatedAt`: when the application generated the response.
- `dataAsOf`: the point in time the source data reflects.
- `source`: the source service/system if helpful for interpretation.
- `schemaVersion`: the contract version if long-term compatibility is needed.

`generatedAt` does not replace `dataAsOf`. A newly generated response might contain cached data from several minutes earlier. If freshness affects decisions, include the data timestamp and a freshness status in the result.

Use `Instant` or `OffsetDateTime` to serialize instants into ISO-8601. Do not use strings like `"just now"` or `"today"` as timestamps because they depend on locale and timezone. For `LocalDate`, use it only when the data represents a calendar date rather than an exact point in time.

## 9. List results, pagination, and payload limits

Do not return thousands of records in a single tool result. Large payloads increase token usage, latency, and cost, and can cause the model to overlook important parts. Limit the number of items and provide pagination metadata:

```java
public record PageMetadata(
        int page,
        int pageSize,
        long totalElements,
        boolean hasNext) {
}

public record CustomerSearchData(
        List<CustomerSummary> items,
        PageMetadata page) {
}
```

JSON example:

```json
{
  "status": "SUCCESS",
  "code": "CUSTOMERS_FOUND",
  "message": "Matching customers found.",
  "data": {
    "items": [
      {"customerId": "C-100", "displayName": "Nguyen A"},
      {"customerId": "C-101", "displayName": "Tran B"}
    ],
    "page": {
      "page": 0,
      "pageSize": 2,
      "totalElements": 18,
      "hasNext": true
    }
  }
}
```

If `hasNext=true`, the model can decide to call the next page when needed. Set a maximum `pageSize` in the service; do not let the model request an arbitrary count. For large datasets, consider returning a clearly sorted top-N or providing a dedicated pagination tool.

## 10. Designing structured errors

Do not use an arbitrary error string for every situation. Separate expected business outcomes from unexpected execution failures:

| Category | Example | Recommended handling |
| --- | --- | --- |
| Valid business outcome | Order not found | Return a `NOT_FOUND` DTO with a stable code |
| Invalid input | Empty SKU, pageSize exceeds limit | Validate and return a standardized input error or ask the model to re-prompt |
| Insufficient permissions | Caller is not allowed to view the resource | Reject at the policy/security boundary; avoid leaking whether the resource exists |
| Dependency failure | Database or service timeout | Throw `ToolExecutionException`; handle via exception processor |
| Programming error | Unexpected null, serialization failure | Log internally, return a generic error to the caller/model |

Example DTO for a known business error:

```json
{
  "status": "NOT_FOUND",
  "code": "ORDER_NOT_FOUND",
  "message": "No order found for the provided order ID.",
  "data": null,
  "meta": {
    "generatedAt": "2026-11-27T09:30:00Z",
    "schemaVersion": "1"
  }
}
```

Do not put exception classes, stack traces, SQL, table names, tokens, or infrastructure details in `message`. For execution errors, Spring AI wraps the error in `ToolExecutionException` and passes it to `ToolExecutionExceptionProcessor`. The processor can generate a safe message to send back to the model or propagate the error to the caller. A custom `ToolCallback` should throw `ToolExecutionException` when execution fails so the framework handles it through that mechanism.

Do not turn every error into `status=SUCCESS` just to keep the model going. Likewise, do not turn a system failure into `NOT_FOUND`, as that causes the model to make false assertions about business data.

## 11. Results with side effects must describe execution status

For tools that create orders, update records, or submit payments, the result must clearly state whether the action was accepted, completed, or pending. Do not use a single `success` boolean if the business workflow has multiple states.

Example:

```java
public enum OperationStatus {
    ACCEPTED,
    COMPLETED,
    REJECTED,
    PENDING
}

public record CreateOrderData(
        String orderId,
        OperationStatus operationStatus,
        String idempotencyKey) {
}
```

Distinguish `ACCEPTED` from `COMPLETED`: the system may have accepted the request while background processing is not yet finished. Return `operationId` or `orderId` so the caller can query subsequent status. If retries occur, use an idempotency key at the business layer; the tool call ID only correlates a single model invocation and does not guarantee deduplication.

For operations requiring user confirmation, a `PENDING` result should specify which confirmation step is needed. Do not return a result as if it were completed if the transaction or workflow has not yet committed.

## 12. Limiting data and protecting sensitive information

Tool results are usually sent back to the model. Therefore, every field in the DTO can become input data for the model and may appear in the final response. Apply the principle of data minimization:

- Do not return passwords, API keys, access tokens, refresh tokens, or secrets.
- Do not return entire entities or internal relationships.
- Do not return PII if the query does not require it.
- Do not return internal costs, margins, admin notes, or private audit fields unless authorized.
- Do not return data from another tenant; check permissions before querying and before serializing.
- Limit string lengths, item counts, and payload size.
- Do not put secret data into `message` or `meta` just because they are auxiliary fields.

`@JsonIgnore` or a custom serializer can help control JSON output, but a dedicated DTO remains a clearer way to bound what the tool exposes. Do not rely solely on hiding fields on an entity.

## 13. ToolCallResultConverter and JSON serialization

Spring AI converts a tool result to a `String` via `ToolCallResultConverter`:

```java
@FunctionalInterface
public interface ToolCallResultConverter {
    String convert(Object result, Type returnType);
}
```

`DefaultToolCallResultConverter` uses Jackson to serialize the result. For ordinary DTOs/records, the default converter is usually sufficient; there is no need to manually convert objects to JSON inside each tool method.

When custom formatting is needed, you can provide a custom converter via `@Tool(resultConverter = ...)`, `ToolMetadata`, or the `MethodToolCallback`/`FunctionToolCallback` builder, depending on how the tool is registered and the Spring AI version. The converter should focus on serialization and formatting. Sensitive data filtering, permission checks, and entity-to-DTO mapping should happen before the converter in the business layer.

Example converter using Jackson:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.lang.reflect.Type;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public class JsonToolResultConverter implements ToolCallResultConverter {

    private final ObjectMapper objectMapper;

    public JsonToolResultConverter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public String convert(Object result, Type returnType) {
        try {
            return objectMapper.writeValueAsString(result);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalStateException("Unable to serialize tool result.", ex);
        }
    }
}
```

The example above illustrates a general-purpose JSON converter. In a real application, configure `ObjectMapper` consistently with the application, ensure Java time types serialize properly, and do not mutate a shared mapper's configuration after initialization.

With `MethodToolCallback`, you can attach the converter on the builder:

```java
ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(toolDefinition)
        .toolMethod(method)
        .toolObject(toolObject)
        .toolCallResultConverter(jsonToolResultConverter)
        .build();
```

If Jackson already serializes your DTO according to the contract, keep the default converter to reduce configuration and avoid creating two different JSON formats across tools.

## 14. returnDirect: does the model receive the tool result or not?

By default, the tool result is sent back to the model so it can continue the conversation. When tool metadata has `returnDirect=true`, the result is returned directly to the caller and the next model turn is skipped. This is appropriate when the tool's output is already the final answer and needs no further interpretation by the model.

```java
ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();
```

When using `returnDirect`, the DTO still needs clear semantics because the application caller will receive that result. When a single turn has multiple tool calls, Spring AI only honors `returnDirect` if all tools in that turn have this flag enabled; if any tool does not have it enabled, the results are sent back to the model.

Choose `returnDirect` based on the workflow's goal, not as a way to hide data. If a tool result contains sensitive data, filter it before returning regardless of whether the result goes through the model or directly to the caller.

## 15. Testing the DTO and JSON contract

Testing should not only verify that the method returns an object. You must verify that the final JSON has the exact field names, types, values, and null/empty conventions that the model will receive.

| Case | What to verify |
| --- | --- |
| Success | `status`, `code`, `data`, and `meta` are correct |
| Not found | `NOT_FOUND`, `data=null`, distinct code |
| Zero quantity | Still `SUCCESS` with quantity equal to 0 |
| Source data unavailable | Not faked as 0 or `NOT_FOUND` |
| Price | Has numeric amount and separate currency |
| Timestamp | ISO-8601 with correct timezone/offset |
| Empty list | `items=[]` and valid pagination metadata |
| Large payload | Has page size and size limits |
| Sensitive data | No tokens, PII, or internal fields |
| Serialization failure | Error handled safely without leaking data |
| Side effect | `ACCEPTED`/`COMPLETED`/`PENDING` accurately reflects state |

Example serialization test:

```java
@Test
void shouldSerializeInventoryResultWithExplicitSemantics() throws Exception {
    ToolResult<InventoryData> result = ToolResult.success(
            "INVENTORY_FOUND",
            "Inventory information found.",
            new InventoryData("SKU-42", "HCM-01", 0, "EA"),
            new ResultMetadata(
                    Instant.parse("2026-11-27T09:30:00Z"),
                    Instant.parse("2026-11-27T09:31:00Z"),
                    "inventory-service",
                    "1"));

    String json = objectMapper.writeValueAsString(result);
    JsonNode node = objectMapper.readTree(json);

    assertThat(node.path("status").asText()).isEqualTo("SUCCESS");
    assertThat(node.path("data").path("availableQuantity").asLong()).isZero();
    assertThat(node.path("data").path("quantityUnit").asText()).isEqualTo("EA");
    assertThat(node.path("meta").path("dataAsOf").asText())
            .isEqualTo("2026-11-27T09:30:00Z");
}
```

The test above intentionally uses a quantity of 0 to prove that zero is a valid known outcome, not a not-found state. Add JSON snapshot/contract tests if multiple tools or services consume the DTO.

## 16. Tool result design checklist

- [ ] Tool methods return dedicated DTOs/records, not JPA entities or framework objects.
- [ ] `status` and `code` have a stable, easy-to-check value set.
- [ ] `message` is short, clear, and contains no internal information.
- [ ] `data` contains only the fields required for the task.
- [ ] Numbers, currencies, units, and timestamps use clear types/formats.
- [ ] Zero, empty, not found, unknown, and source errors are distinguished.
- [ ] `dataAsOf` is included when data freshness affects the answer.
- [ ] Lists are bounded and include pagination metadata.
- [ ] Side effects distinguish accepted, pending, completed, and rejected.
- [ ] Tool results contain no credentials, PII, or cross-tenant data.
- [ ] JSON serialization is tested with an actual ObjectMapper/converter.
- [ ] `returnDirect` is chosen based on the workflow, and data is still filtered before returning.
- [ ] Execution errors are routed through `ToolExecutionException`/processor according to policy.

## References

- [Spring AI 2.1 — Tool Calling: Result Conversion and Return Direct](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — Tool Calling and ToolCallResultConverter](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [ToolCallResultConverter API — Spring AI 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
- [DefaultToolCallResultConverter API — Spring AI 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/execution/DefaultToolCallResultConverter.html)

A tool result is the data contract that the model or application will consume. Return a DTO with a stable structure, clearly distinguish statuses and data, specify units along with timestamps, bound payloads, and strip sensitive fields. When the output contract is explicit, the model has a solid basis for answering and the application can verify results in code instead of inferring from prose.
