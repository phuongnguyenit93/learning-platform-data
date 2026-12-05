# Handling Empty, Null, and No-Data Tool Results

A tool call can run successfully yet find no matching data. For example, a product search returns no matches, an order ID does not exist, or a lookup service returns an empty list. This is a valid business outcome and must be represented clearly so the model knows the application performed the lookup and found no data.

In Spring AI 2.x, the Java value returned by a tool method is converted into a string via `ToolCallResultConverter`. By default, `DefaultToolCallResultConverter` uses Jackson to serialize the result. Therefore, `null`, an empty string, an empty list, and a "not found" outcome can produce different payloads. The application needs to design a meaningful result contract, avoiding forcing the model to guess whether an empty payload means no data, a system error, or a completed operation.

In the `SPRING_AI_TOOL_CALLING` module, the application is responsible for executing tools and interpreting results. The model only receives the tool response string and decides how to continue the conversation. This lesson focuses on distinguishing empty results from errors, choosing appropriate return types, customizing conversion when needed, and testing no-data scenarios.

After this lesson, you will be able to:

- Distinguish `null`, `void`, empty strings, empty collections, and not-found results.
- Understand how `ToolCallResultConverter` converts Java results into strings sent to the model.
- Design result DTOs that clearly express data-present and no-data states.
- Convert `null` values from legacy services into meaningful business outcomes.
- Distinguish no-data outcomes from execution errors and choose appropriate exception handling.
- Test callbacks, tool responses, `returnDirect`, and how the model handles no-data results.

## 1. No data can still be a successful execution

Consider a keyword product search tool. The user asks "Is there any product named `camera-x99`?". The service queries the database and finds no matching record. The tool executed properly; the business outcome is no results.

Distinguish two categories of scenarios:

| Category | Example | Meaning |
|---|---|---|
| Business outcome with no data | No matching products, no appointments, customer ID does not exist | The tool ran and answered the business question |
| Execution failure | Database timeout, missing permissions, external service unavailable, serialization failure | The application failed to complete the operation per contract |

Do not turn every "not found" case into an exception. If finding no matching products is a normal outcome, return a payload representing `NO_RESULTS`. The model can clearly state "no matching products were found" rather than guessing from an error or an empty string.

Conversely, do not return `NO_RESULTS` when the database is unreachable. An infrastructure failure does not prove that no data exists. If you conflate the two cases, the model may falsely tell the user that an order or product does not exist when the system is merely experiencing an outage.

## 2. Different forms of results

The values below are not equivalent:

| Java value | Typical meaning | Shape after default JSON conversion |
|---|---|---|
| `null` | No result object | `null` |
| `""` | A string exists, but its content is empty | `""` |
| `List.of()` | Query succeeded, zero items | `[]` |
| `Map.of()` | Result object has no properties | `{}` |
| `void` | Method declares no return value | Depends on converter and version; should not be used as a model result contract |
| `NO_RESULTS` status DTO | No data according to a specific business rule | JSON object with status, count, and message |

These shapes only describe the post-conversion payload. They do not self-explain the business cause. For instance, `null` might mean "not found" in a legacy service, or it could be a programming bug where a code branch forgot to return a result.

In Spring AI 2.1.0, `ToolCallResultConverter` accepts the object and return type and produces a `String`. The default converter uses Jackson to serialize the object. Thus, a `null` value serializes to the JSON literal `null`, while an empty collection serializes to `[]`. If you need stable semantics for both the caller and the model, return a DTO rather than relying on how an empty payload is interpreted.

## 3. Role of `ToolCallResultConverter`

Every `ToolCallback` returns a result string. For method tools or function tools, Spring AI converts the Java value into a string via `ToolCallResultConverter`:

```java
@FunctionalInterface
public interface ToolCallResultConverter {
    String convert(Object result, Type returnType);
}
```

`DefaultToolCallResultConverter` is the default implementation and uses Jackson. You can configure a custom converter via `@Tool`'s `resultConverter` attribute or callback metadata.

Data flow:

```mermaid
flowchart TD
    A[Tool method / function] --> B[Java value]
    B --> C[ToolCallResultConverter]
    C --> D[Tool result string]
    D --> E[ToolResponseMessage]
    E --> F{Result return path}
    F -->|returnDirect false| G[Send tool result back to model]
    F -->|returnDirect true| H[Return directly to caller]
    G --> I[Model interprets or calls next tool]
```

The converter only formats the result. It cannot determine on its own whether a `null` record means "not found," "not yet computed," or "business error." That meaning must be established in the service or adapter before serialization.

## 4. Why shouldn't you return `null` for not-found cases?

Suppose a legacy service has the signature:

```java
public Product findBySku(String sku) {
    return productRepository.findBySku(sku).orElse(null);
}
```

If the SKU is not found, the tool method returns `null`. The default converter may serialize it to `null`, leaving the model unsure whether:

- the SKU does not exist;
- the query returned null because data is not yet synchronized;
- the service errored and a code branch returned null to swallow the error;
- the tool intentionally returned "no content."

To make the outcome explicit, convert nullable values into a status DTO in the tool adapter layer:

```java
public record ProductLookupResult(
    String status,
    boolean found,
    ProductSummary product,
    String message
) {
    public static ProductLookupResult found(ProductSummary product) {
        return new ProductLookupResult(
            "FOUND", true, product, "Product found."
        );
    }

    public static ProductLookupResult notFound() {
        return new ProductLookupResult(
            "NOT_FOUND", false, null, "No product found for the provided SKU."
        );
    }
}
```

Tool method:

```java
@Component
public class ProductTools {

    private final ProductService productService;

    public ProductTools(ProductService productService) {
        this.productService = productService;
    }

    @Tool(description = "Look up a product by SKU. "
        + "The result has status FOUND or NOT_FOUND.")
    public ProductLookupResult lookupProduct(
            @ToolParam(description = "SKU code to look up") String sku) {

        ProductSummary product = productService.findBySku(sku);
        if (product == null) {
            return ProductLookupResult.notFound();
        }

        return ProductLookupResult.found(product);
    }
}
```

The model receives an object with an explicit `status`. If the status is `NOT_FOUND`, it can state that the product was not found without guessing what `null` means.

A DTO is a more stable contract for the tool. If you need to evolve the result structure later, you can add fields such as `source`, `searchedAt`, or `suggestions` without changing the meaning of `FOUND` and `NOT_FOUND`.

## 5. Representing an empty search list

For queries that can return multiple records, an empty list is usually more reasonable than `null`. Even so, returning just `[]` may not give the model enough context: it does not indicate whether the query succeeded, searched the right scope, or hit a result limit.

You can return an envelope:

```java
public record ProductSearchResult(
    String status,
    String query,
    int count,
    List<ProductSummary> items,
    String message
) {
    public ProductSearchResult {
        items = List.copyOf(items);
    }

    public static ProductSearchResult noResults(String query) {
        return new ProductSearchResult(
            "NO_RESULTS", query, 0, List.of(),
            "No products matched the keyword."
        );
    }

    public static ProductSearchResult found(
            String query, List<ProductSummary> items) {
        return new ProductSearchResult(
            "FOUND", query, items.size(), items,
            "Matching products found."
        );
    }
}
```

```java
@Tool(description = "Search products by keyword. "
    + "Returns status FOUND or NO_RESULTS along with the items list.")
public ProductSearchResult searchProducts(String query) {
    List<ProductSummary> items = productService.search(query);

    if (items == null) {
        throw new IllegalStateException(
            "ProductService must return an empty list instead of null when there are no results."
        );
    }

    if (items.isEmpty()) {
        return ProductSearchResult.noResults(query);
    }

    return ProductSearchResult.found(query, items);
}
```

A `NO_RESULTS` result has three consistent signals: `count` equals 0, `items` is an empty list, and `message` explains the state. Avoid returning `count = 0` with non-empty `items` or status `FOUND` with an empty list.

For paginated APIs, you can add `page`, `pageSize`, `hasNext`, and `totalCount`. Do not use `items = null` to represent an empty page; use an empty list and keep pagination metadata clear.

## 6. Distinguishing optional input from no-data output

An omitted input parameter is different from a lookup result that found nothing.

For example, `category` is an optional filter:

```java
@Tool(description = "Search products by keyword and optional filter")
public ProductSearchResult searchProducts(
        @ToolParam(description = "Search keyword") String query,
        @ToolParam(description = "Category filter, optional", required = false)
        String category) {

    return productService.search(query, category);
}
```

`@ToolParam(required = false)` allows the model to omit the `category` field. At runtime, its value may be `null`; the tool method must define how to interpret that, such as applying no category filter.

Spring AI also supports `@Nullable` to mark a parameter as optional. For method tools, `Optional` is not a supported substitute for parameters or return values; use `@Nullable` or `@ToolParam(required = false)` for optional inputs. Do not return `Optional.empty()` expecting the framework to automatically turn it into `NOT_FOUND`.

Rules to maintain:

- Optional input: allow missing values and apply defaults inside the tool method.
- No-data output: return a business status such as `NOT_FOUND` or `NO_RESULTS`.
- `null` output: use only when `null` is an explicit part of the contract and both converter and caller have been tested.

## 7. `void` methods and payload-less operations

A `void` method fits operations where the caller only needs to know execution occurred, such as sending a signal or recording an audit event. However, `void` cannot express multiple business states such as:

- Operation completed;
- Target object does not exist;
- Operation skipped due to current state;
- No changes needed to be applied.

If the model needs to know what happened, return a confirmation DTO:

```java
public record UpdateResult(
    String status,
    boolean updated,
    String message
) {}
```

```java
@Tool(description = "Update shipping address and return the update status")
public UpdateResult updateShippingAddress(
        String orderId, String newAddress) {

    boolean updated = orderService.updateAddress(orderId, newAddress);
    if (!updated) {
        return new UpdateResult(
            "NOT_UPDATED", false,
            "Unable to update; order does not exist or can no longer be modified."
        );
    }

    return new UpdateResult("UPDATED", true, "Shipping address has been updated.");
}
```

Do not assume `void` always equates to an empty string. The final tool response value depends on the result converter and Spring AI version. If the caller or model relies on the outcome, return a clearly structured type and test the converted payload.

## 8. When should you use an empty string?

An empty string is usually a weak contract because it does not explain why the content is empty. For example:

```java
@Tool(description = "Get customer's public note")
public String getPublicNote(String customerId) {
    return customerService.findPublicNote(customerId).orElse("");
}
```

When the tool returns `""`, the model does not know whether the customer has no note, the customer does not exist, or the service failed to retrieve the note. Use a DTO, or at least a status-bearing structure:

```java
public record NoteLookupResult(
    String status,
    String note,
    String message
) {}
```

If the data is genuinely nullable/emptyable text—such as a user-entered description field—preserve the empty string as a valid data value, but do not use it in place of a `NOT_FOUND` or `ERROR` status.

## 9. No data is different from no tool call

These two cases sit at different layers:

| Scenario | What happened? | Is there a tool response? |
|---|---|---|
| Model does not request a tool | No tool call in assistant response | No |
| Model requests a tool, `NO_RESULTS` outcome | Callback ran and returned an empty business outcome | Yes |
| Model requests a tool, callback returns `null` | Callback ran and converter transformed null | Yes |
| Model requests a tool, callback throws error | Execution failed and exception processor handled it | Depends on error policy; may be error tool response or exception to caller |

Do not inspect `ChatResponse.hasToolCalls()` to infer whether data exists. `hasToolCalls()` only indicates that the model's response requested tool execution. The data returned afterward resides in the tool response message and conversation history.

With `ChatClient`, `ToolCallingAdvisor` executes the callback, appends the result to history, and sends history back to the model to continue. The model can generate a final answer such as "No products were found." If the tool uses `returnDirect = true`, the result is returned directly to the caller and the model does not interpret it further.

## 10. Handling execution errors separately

When a tool method throws an exception, Spring AI wraps the error in `ToolExecutionException` and delegates to `ToolExecutionExceptionProcessor`.

Under default configuration:

- The message of a `RuntimeException` is sent back to the model as a tool result so the model can handle or explain it.
- Checked exceptions and `Error`s are thrown to the caller.
- You can set `spring.ai.tools.throw-exception-on-error=true` to require tool errors to be thrown to the caller for handling.

Configuration example:

```properties
spring.ai.tools.throw-exception-on-error=true
```

Choose based on your application contract. For "no matching products," return `NO_RESULTS` as a successful outcome. For a database timeout, report an execution error and let the caller handle retries or return a service-temporarily-unavailable message.

Do not throw `RuntimeException("No product found")` if `NOT_FOUND` is a normal scenario. Under default settings, a RuntimeException message can be fed back to the model as an error result; the model may misinterpret unclear messages. If you must use exceptions for business errors, categorize and sanitize messages, avoiding stack traces, SQL, or sensitive data.

If implementing `ToolCallback` directly, throw `ToolExecutionException` when the callback fails so `ToolExecutionExceptionProcessor` handles it via Spring AI's mechanism.

## 11. Customizing `ToolCallResultConverter`

A status-bearing DTO is usually the first choice. Create a custom converter only when multiple tools share the same serialization rule, need output normalization, or must strip fields that must not reach the model.

Example converter turning `null` into a specific JSON envelope:

```java
import java.lang.reflect.Type;
import org.jspecify.annotations.Nullable;
import org.springframework.ai.tool.execution.DefaultToolCallResultConverter;
import org.springframework.ai.tool.execution.ToolCallResultConverter;

public class NullAsNoDataConverter implements ToolCallResultConverter {

    private final ToolCallResultConverter delegate =
        new DefaultToolCallResultConverter();

    @Override
    public String convert(@Nullable Object result, @Nullable Type returnType) {
        if (result == null) {
            return """
                {"status":"NO_DATA","found":false,"message":"No matching data found."}
                """;
        }

        return delegate.convert(result, returnType);
    }
}
```

You can attach the converter to a method:

```java
@Tool(
    description = "Look up profile by ID",
    resultConverter = NullAsNoDataConverter.class
)
public CustomerProfile findProfile(String customerId) {
    return customerService.findProfile(customerId);
}
```

The converter in the example needs a no-argument constructor so the framework can instantiate it from the annotation. If the converter needs complex dependencies, consider configuring the callback explicitly or transforming the result directly in the tool method instead of trying to inject services into the converter.

Do not apply a "treat every null as NO_DATA" rule globally if some tools use null to signal errors or other states. Use such a converter only when every tool attached to it shares a tested, consistent contract. Otherwise, converting null to a DTO in each tool is clearer.

## 12. `returnDirect` with empty results

By default, the tool result is sent back to the model for interpretation and conversation continuation. When `returnDirect = true`, the result goes straight to the caller without further model processing.

For a tool returning `NO_RESULTS`, decide what the caller expects:

- If the caller is a backend API, the `NO_RESULTS` JSON envelope may be the right contract.
- If the caller is a user interface, an application service layer may be needed to translate the DTO into a readable message.
- If you want the model to explain the outcome and suggest alternative keywords, leave `returnDirect = false`.

If the model requests multiple tool calls in one turn, `returnDirect` is applied only if every tool in the batch sets `returnDirect = true`. If at least one tool does not have the flag enabled, results are returned to the model.

Do not enable `returnDirect` merely because the result is empty. A no-data result may still need the model to explain the search scope or ask the user for additional details.

## 13. Guiding the model to interpret no-data

Structured results tell the model the status, yet the system prompt should still specify how to respond:

```text
When the tool result has status = NOT_FOUND or NO_RESULTS:
- Clearly state that the system found no matching data.
- Do not guess or fabricate replacement records.
- Do not claim the system encountered an error if the tool did not report an error.
- Suggest a next step only when supported by context, such as asking for the SKU again.

When the tool result has status = ERROR or the callback reports an error:
- Do not present a technical failure as a business outcome.
- State that the data could not be verified because the lookup failed.
```

The system prompt guides phrasing. Access control, correctness, and true state must be guaranteed by services and DTOs, not by prompting instructions alone.

## 14. Testing result shapes

Test both the Java value before conversion and the resulting string after conversion.

| Case | Required assertion |
|---|---|
| Service finds a record | `status = FOUND`, `found = true`, payload has the record |
| Service finds no record | `status = NOT_FOUND`, `found = false`, no product object |
| Search yields no results | `status = NO_RESULTS`, `count = 0`, `items = []` |
| Service unexpectedly returns null | Adapter turns it into a clear status or test catches invalid null |
| Empty string is valid data | Output remains distinguishable from `NOT_FOUND` |
| Empty collection | JSON output is `[]` or envelope has `items: []` |
| Tool method returns void | Verify actual payload per converter/version; do not rely on empty-string assumptions |
| Database timeout | Error routed via exception processor or thrown to caller per config |
| Custom converter receives null | Result matches the defined JSON schema |
| `returnDirect = true` | Caller receives payload directly; no follow-up model interpretation turn |

Example unit test for a not-found result:

```java
@Test
void returnsNotFoundWhenSkuDoesNotExist() {
    when(productService.findBySku("SKU-404")).thenReturn(null);

    ProductLookupResult result = productTools.lookupProduct("SKU-404");

    assertThat(result.status()).isEqualTo("NOT_FOUND");
    assertThat(result.found()).isFalse();
    assertThat(result.product()).isNull();
    assertThat(result.message()).contains("No product found");
}
```

And testing the converted tool callback payload:

```java
@Test
void callbackSerializesNoResultsEnvelope() {
    String toolResult = productSearchCallback.call("""
        {"query":"camera-x99"}
        """);

    assertThatJson(toolResult)
        .when(Option.IGNORING_EXTRA_FIELDS)
        .isEqualTo("""
            {
              "status": "NO_RESULTS",
              "query": "camera-x99",
              "count": 0,
              "items": [],
              "message": "No products matched the keyword."
            }
            """);
}
```

At the integration level with `ChatClient`, use a mock model to verify the tool response carries the right tool call ID and content sent back to the model. Verify that the model receives `NO_RESULTS` and produces an answer without fabricating products.

## 15. Common pitfalls

| Symptom | Cause | Remedy |
|---|---|---|
| Model claims "found" despite an empty list | Tool returned `[]` without an explicit status | Return a `NO_RESULTS` envelope and `count = 0` |
| Model misunderstands `null` result | Null does not explain why there is no object | Convert null to `NOT_FOUND` or `NO_DATA` in the adapter |
| Cannot distinguish empty string from not found | Used `""` for both cases | Use a DTO with an explicit status |
| Database timeout interpreted as no records | Caught exception and returned an empty list | Separate infrastructure errors from business outcomes |
| Tool returns `Optional` and fails serialization | `Optional` is unsupported for method tools | Return a DTO or nullable value per contract |
| Caller does not receive payload directly | `returnDirect` is off or not all tools in batch enable it | Check metadata on every callback |
| Converter returns malformed JSON | Custom converter built an invalid string | Parse and test JSON before sending to the model |
| Logs contain internal data | Logged raw arguments or results into spans/logs | Mask data and log only necessary fields |

## 16. Takeaways

- `null`, `""`, `[]`, `{}`, and `void` are distinct shapes; do not use them interchangeably.
- `ToolCallResultConverter` turns Java values into tool response strings. By default Spring AI uses Jackson to serialize results.
- Finding no data is a normal business outcome if the query succeeded; database timeouts or permission errors are execution failures.
- DTOs with `status`, `found`, `count`, `items`, and `message` help the model interpret results unambiguously.
- For method tools, avoid `Optional`; use `@Nullable` or `@ToolParam(required = false)` for optional inputs.
- `ToolExecutionExceptionProcessor` handles callback errors; errors must not be disguised as empty results.
- `returnDirect` decides whether the result goes directly to the caller or back to the model; choose based on the output contract.

When a tool finds no data, return a result with an explicit status and keep execution errors on a separate path. Convert Java values into stable payloads, test the actual string the model receives, and instruct the model to state clearly when no data is present. That prevents "not found" from being mistaken for "system is down" or a hallucinated answer.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 — Tool Specification Reference](https://docs.spring.io/spring-ai/reference/2.1/tools/reference.html)
- [Spring AI API — DefaultToolCallResultConverter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/DefaultToolCallResultConverter.html)
- [Spring AI API — ToolCallResultConverter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
