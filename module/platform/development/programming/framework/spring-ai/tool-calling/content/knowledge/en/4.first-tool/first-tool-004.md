# Asking Questions That Need Tool Data and Observing Execution Flow

An AI assistant can only answer based on information in the prompt, conversation history, and knowledge the model has learned. When a question needs live system data, such as current warehouse stock quantities, the application must provide a tool so the model can request a lookup. The model decides which tool is appropriate and generates arguments; the application executes the tool, retrieves real data, and sends the result back to the model to formulate the answer.

In this lesson, you will build a read-only `check_stock` tool, ask questions requiring inventory data, and observe the Java method being invoked. The example uses Spring AI 2.x, `ChatClient`, and an in-memory mock data store to keep the focus on the tool-calling flow. When connecting to a real database, the service can be backed by a repository or business API.

After this lesson, you will be able to:

- Recognize which questions require a tool to fetch data from the application.
- Declare a Java method using `@Tool` and describe inputs using `@ToolParam`.
- Register a tool for a `ChatClient` request.
- Observe when a tool is invoked, what arguments the model sends, and what result the tool returns.
- Identify common reasons why the model does not call a tool.

## 1. Understanding What Happens When Asking a Question

Suppose the inventory system has SKU `KB-001` with 12 available units at warehouse `HN-01`. If a user asks “How many units of KB-001 are left?”, the model cannot know this quantity on its own. Inventory data resides in the business system, so the application needs to provide a lookup tool.

The processing flow consists of these steps:

1. The application sends the question along with the `check_stock` tool definition to the model.
2. The model recognizes that the question requires inventory data and returns a call request for `check_stock` with SKU `KB-001`.
3. Spring AI resolves the request by tool name and invokes the corresponding Java method.
4. The method looks up the data and returns the result to Spring AI.
5. Spring AI inserts the result into the conversation history and sends it back to the model.
6. The model formats the result into an answer for the user.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant M as Model
    participant S as Spring AI
    participant T as check_stock
    participant D as Inventory Data

    U->>A: How many units of KB-001 are left?
    A->>M: Question + check_stock definition
    M-->>A: Tool call check_stock(sku="KB-001")
    A->>S: Orchestrate tool call
    S->>T: Invoke Java method
    T->>D: Look up KB-001
    D-->>T: 12 units, warehouse HN-01
    T-->>S: StockLookupResult
    S-->>A: Tool call result
    A->>M: Conversation history + result
    M-->>A: Final answer
    A-->>U: KB-001 has 12 units left at HN-01
```

The key observation is that the model does not call `InventoryService` directly. It only sends a request containing a tool name and parameters. Spring AI and the application execute the Java method.

## 2. Creating Sample Inventory Data

Start with a service containing mock data. This service represents the business layer that the tool will use:

```java
@Service
public class InventoryService {

    private static final Map<String, Stock> STOCKS = Map.of(
            "KB-001", new Stock(12, "HN-01"),
            "KB-002", new Stock(4, "HCM-01"),
            "KB-003", new Stock(0, "HN-01")
    );

    public StockLookupResult findBySku(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }

        String normalizedSku = sku.trim().toUpperCase(Locale.ROOT);
        Stock stock = STOCKS.get(normalizedSku);

        if (stock == null) {
            return new StockLookupResult(
                    normalizedSku, false, null, null, "SKU_NOT_FOUND");
        }

        return new StockLookupResult(
                normalizedSku,
                true,
                stock.availableQuantity(),
                stock.warehouseCode(),
                null);
    }

    private record Stock(int availableQuantity, String warehouseCode) {}
}
```

The return value is a clearly structured DTO:

```java
public record StockLookupResult(
        String sku,
        boolean found,
        Integer availableQuantity,
        String warehouseCode,
        String message) {
}
```

The `found` field distinguishes a non-existent SKU from an SKU with a quantity of 0. If the SKU does not exist, `availableQuantity` and `warehouseCode` are left null; the tool returns the `SKU_NOT_FOUND` code so the model can explain the status accurately.

In a real project, the service needs to query within the warehouse or tenant scope that the user is permitted to access. The example above uses static data to keep observing tool calls simple and produce consistent results.

## 3. Declaring the Tool with @Tool

Create a Spring bean containing the method exposed to the model:

```java
@Component
public class InventoryTools {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryTools.class);

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "check_stock",
        description = "Look up available product quantity by SKU code. "
                + "Use this tool when the user asks about inventory or remaining quantity."
    )
    public StockLookupResult checkStock(
            @ToolParam(description = "Product SKU code, for example KB-001") String sku) {

        log.info("Tool check_stock invoked: sku={}", sku);

        StockLookupResult result = inventoryService.findBySku(sku);

        log.info("Tool check_stock completed: found={}, warehouse={}, quantity={}",
                result.found(), result.warehouseCode(), result.availableQuantity());

        return result;
    }
}
```

The two annotations perform two distinct roles:

- `@Tool` marks the method as eligible to be exposed to the model. `name` is the tool name in call requests; `description` helps the model understand when to use the tool.
- `@ToolParam` describes the meaning of the parameter. Spring AI uses the method signature and metadata to generate the input schema for the model.

The `sku` parameter is required by default. Therefore, the schema requires the model to supply this value. If a parameter can genuinely be omitted, declare it explicitly with `@ToolParam(required = false)` or a nullable type matching your project configuration.

Tool methods should call business services rather than embedding all queries and data rules directly. This organization lets the service be reused, tested independently, and enforce permission checks in one place.

## 4. Registering the Tool and Sending Questions with ChatClient

The application needs a `ChatClient` configured with a chat model that supports tool calling. With Spring Boot and a model provider starter, you can create a `ChatClient` bean from the builder provided by Spring AI:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Next, pass the `InventoryTools` bean into the request that needs the tool:

```java
@Service
public class InventoryAssistant {

    private final ChatClient chatClient;
    private final InventoryTools inventoryTools;

    public InventoryAssistant(
            ChatClient chatClient,
            InventoryTools inventoryTools) {
        this.chatClient = chatClient;
        this.inventoryTools = inventoryTools;
    }

    public String askAboutStock(String question) {
        return chatClient.prompt()
                .system("""
                        You are an inventory lookup assistant.
                        When a question requires stock quantity, use the check_stock tool.
                        Do not guess quantities without a result from the tool.
                        If the tool reports the SKU was not found, clearly state that the product has no available data.
                        """)
                .user(question)
                .tools(inventoryTools)
                .call()
                .content();
    }
}
```

Calling `.tools(inventoryTools)` puts the `@Tool` methods of this object into the scope of the current request. The model receives the name `check_stock`, description, and `sku` parameter schema. The tool does not automatically appear in every request across the application; whichever request needs it must be supplied the tool or intentionally configured with default tools.

Invoke the method with a question requiring real data:

```java
String answer = inventoryAssistant.askAboutStock(
        "How many units of product KB-001 are in stock?");

System.out.println(answer);
```

With the sample data, the answer could be: “SKU KB-001 currently has 12 units available at warehouse HN-01.” The exact wording generated by the model may vary, but the quantity and warehouse code must be grounded in the tool result.

## 5. Observing Tool Execution

To see the Java method actually get called, set a breakpoint at `inventoryService.findBySku(sku)` or inspect the logs written by `InventoryTools`. When the request succeeds, sample logs look like:

```text
INFO  InventoryTools - Tool check_stock invoked: sku=KB-001
INFO  InventoryTools - Tool check_stock completed: found=true, warehouse=HN-01, quantity=12
```

The two log lines correspond to the start and end of execution. While debugging, you can observe:

1. The `sku` value sent by the model.
2. The service being called with the normalized SKU.
3. The data found in the service.
4. The `StockLookupResult` DTO returned from the tool method.
5. The final answer that `ChatClient` returns to the application.

With standard `ChatClient` configuration in Spring AI 2.x, `ToolCallingAdvisor` orchestrates the tool-calling loop. The advisor sends tool definitions with the prompt, receives requests from the model, delegates callback execution to the tool management component, and sends the result back to the model. Thus, calling `.call().content()` normally returns only the final answer; logs or breakpoints inside the tool method are a direct way to observe the business code running.

| Observation | What to Confirm |
| --- | --- |
| No `invoked` log | No evidence the tool ran; verify tool registration and model response. |
| `invoked` log present, no `completed` log | The method started, but the service may have thrown an error or been interrupted. |
| Both logs present | The callback ran and returned a result from the service. |
| Logs present, but final answer is wrong | Check the returned DTO, the result history sent back, and how the model phrased it. |

In development environments, `INFO`-level logging as shown in the example can be used. Do not log tokens, credentials, personal data, or full prompt contents. If enabling verbose framework logging, only enable it in controlled environments and review logged data before sharing logs.

## 6. Trying Different Questions

Call the same method again with the following questions to observe how the model uses the results:

| Question | Tool Result | What to Observe |
| --- | --- | --- |
| “How many units of KB-001 are left?” | `found=true`, quantity `12` | The model calls `check_stock` with `sku=KB-001`. |
| “Is KB-002 in stock?” | `found=true`, quantity `4` | The model uses the result to answer a yes/no question. |
| “How many KB-003 are left?” | `found=true`, quantity `0` | Distinguishes a product that exists in data but is out of stock. |
| “How many KB-999 are left?” | `found=false`, `SKU_NOT_FOUND` | The model reports the SKU was not found rather than inventing a quantity. |

The model decides whether to call a tool based on the prompt and provided definitions. If you want to verify an exact execution path in tests, use a mock model response with a fixed tool call instead of relying on non-deterministic choices of a live model.

## 7. When the Model Does Not Call the Tool

Having `@Tool` does not guarantee the model will always invoke that method. Check the following points in order:

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| No logs and generic answer | The tool was not added to the request | Confirm `.tools(inventoryTools)` is present on the right request. |
| Model answers from general knowledge | Question does not indicate a need for live data | Ask directly for the stock quantity of a specific SKU and indicate a lookup is needed. |
| Tool is present but name does not match | Tool name or description is unclear | Check `name`, `description`, and the registered tool list. |
| No tool call despite registration | Chat model or provider configuration does not support tool calling | Check the model, starter version, and corresponding configuration. |
| Method starts but fails | Invalid input or service error | Inspect exceptions and logs at the service boundary. |
| Result exists but final content is wrong | Returned result lacks clarity or model misinterprets it | Inspect the DTO, result message, and system prompt instructions. |

Write tool descriptions in concrete business terms. “Look up data” is too generic; “Look up available product quantity by SKU code” helps the model understand the scope and usage scenario much better.

## 8. Testing the Tool Before Model Integration

Test the service and tool method independently first. For example, a unit test can verify a sample SKU returns the expected quantity:

```java
class InventoryServiceTest {

    private final InventoryService inventoryService = new InventoryService();

    @Test
    void returnsAvailableQuantityForKnownSku() {
        StockLookupResult result = inventoryService.findBySku("KB-001");

        assertTrue(result.found());
        assertEquals(12, result.availableQuantity());
        assertEquals("HN-01", result.warehouseCode());
    }

    @Test
    void reportsUnknownSku() {
        StockLookupResult result = inventoryService.findBySku("KB-999");

        assertFalse(result.found());
        assertEquals("SKU_NOT_FOUND", result.message());
    }
}
```

Integration tests need to verify the full loop: prompt with tools, model returning a tool call, callback executing, result being appended to history, and model producing the final response. You can use a fake chat model or mock responses containing tool calls to control test scenarios and avoid network dependencies or model invocation costs. Also verify the service is called the expected number of times with the expected arguments.

Scenarios to include in the test suite:

- The model does not request a tool and answers directly.
- The model calls `check_stock` with a valid SKU.
- The model sends a non-existent SKU.
- Arguments are missing or malformed.
- The service throws an exception or times out.
- The user lacks permission to view data for the corresponding warehouse.

## 9. Safety Boundaries When Expanding the Example

`check_stock` is a read-only tool, making it a safe starting point. When moving to real data, never treat model-generated arguments as trusted input:

- Validate SKU presence, length, and format in the service.
- Determine the user and tenant from the server's security context; never take permissions from the prompt or model-sent parameters.
- Verify the user has permission to view the corresponding warehouse and product.
- Limit result counts, execution duration, and tool-call iterations.
- Return only the fields needed for the answer; never return entities containing internal information.
- Log enough to trace execution while stripping out sensitive data.

If you later create data-modifying tools such as `create_order` or `cancel_order`, add business state checks, duplicate-execution prevention, auditing, and user confirmation mechanisms where appropriate. A model requesting an action does not mean the user authorized that action.

## 10. Expected Outcomes

After completing this exercise, you should be able to observe a single tool invocation pass through all of these points:

1. `ChatClient` sends the question along with the `check_stock` definition.
2. The model requests calling the tool with the `sku` parameter.
3. The `InventoryTools.checkStock(...)` method is executed.
4. `InventoryService` returns structured inventory data.
5. The result is sent back to the model and appears in the final answer.

If you only receive a final answer without observing the tool method, use a breakpoint or log inside `checkStock` to confirm the execution path. This is an important step to distinguish an answer the model fabricated itself from an answer grounded in system data.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)

The examples use Spring AI 2.x APIs. If your project uses the 1.x branch, consult the matching version's documentation because tool-calling orchestration mechanisms and related APIs may differ.
