# Declaring a Method with @Tool

In Spring AI, the most direct way to create a tool for a language model is to annotate a Java method with `@Tool`. The annotation lets Spring AI describe the method as a tool with a name, description, and input schema. When the model selects that tool and generates arguments, Spring AI routes the request to the registered Java method for the application to execute.

The model only proposes the tool along with its arguments. The Java method is where you call a service, read data, or perform an action. Therefore, when creating your first tool, pick a small, easily testable business operation with minimal side effects, such as searching for products or looking up an order status.

After this lesson, you will be able to:

- Write a Java method with `@Tool` and clearly describe its functionality.
- Use `@ToolParam` to explain parameters and shape the input schema.
- Register a tool object with `ChatClient` or convert it into a `ToolCallback`.
- Explain how Spring AI executes the method and sends the result back to the model.
- Pass application data via `ToolContext`, while keeping authentication and authorization on the server side.

## 1. `@Tool` Turns a Java Method into a Selectable Tool

A normal Java method is only invoked when application code calls it. When a method is annotated with `@Tool` and registered for a conversation turn, Spring AI can supply the method's definition to the model. This definition tells the model:

- **Tool name:** a stable identifier that the model can request.
- **Tool description:** explains what the tool does, when it should be used, and its limitations.
- **Input schema:** describes the parameters the model needs to produce, including names, data types, descriptions, and required fields.

For example, if the application provides a `search_products` tool, the model can select it when a user asks “Help me find a wireless mechanical keyboard”. It will generate arguments corresponding to the search keyword. The model does not access the product catalog itself; the application receives the request and invokes the Java method.

`@Tool` is not an annotation that creates a REST endpoint, nor does it automatically expose the method to every conversation. It declares a capability that the application can choose to provide to the model on a per-call basis.

## 2. Writing the First Tool

Suppose the application has a `ProductCatalogService` responsible for searching products. We create an adapter class containing the tool method. This method only reads data and returns a bounded list of results.

```java
import java.util.List;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class ProductCatalogTools {

    private final ProductCatalogService catalogService;

    public ProductCatalogTools(ProductCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @Tool(
        name = "search_products",
        description = "Search for products in the catalog by keyword. "
            + "Read-only product information, returning up to 5 results. "
            + "Use this tool when the user wants to search for or compare products."
    )
    public List<ProductSummary> searchProducts(
            @ToolParam(description = "Keyword or product name to search for")
            String keyword) {

        if (keyword == null || keyword.isBlank()) {
            throw new IllegalArgumentException("Search keyword must not be blank");
        }

        String normalizedKeyword = keyword.strip();
        if (normalizedKeyword.length() > 80) {
            throw new IllegalArgumentException("Search keyword is too long");
        }

        return catalogService.search(normalizedKeyword, 5);
    }
}
```

`ProductCatalogService` is an existing business service in the application. Its minimal contract in this example is `search(String keyword, int limit)`, returning a list of `ProductSummary`. The return type contains only the fields needed for the answer:

```java
import java.math.BigDecimal;

public record ProductSummary(
    String productId,
    String name,
    BigDecimal price,
    String currency,
    boolean available
) {}
```

This is the recommended organization: the class with `@Tool` receives the request from Spring AI, performs appropriate input validation, and calls the service. The service remains responsible for querying data and enforcing business rules. Do not put full data access logic, pricing calculations, or authorization logic inside the tool description.

## 3. Writing Clear Tool Names and Descriptions

In the example, `name = "search_products"` sets an explicit, stable tool name. If a custom name is not declared, Spring AI can derive the name from the method according to framework rules; declaring it explicitly avoids coupling to future Java method renames.

The description in `@Tool` is critical information for the model to select the right tool. A description should answer three questions:

1. What does the tool do?
2. When should the tool be used?
3. What limitations or side effects should be known?

Compare these two descriptions:

| Weak Description | Better Description |
|---|---|
| `Search products` | `Search for products in the catalog by keyword; read-only and returns up to 5 results. Use when the user wants to search for or compare products.` |
| `Handle order` | `Look up the status of an order by ID; does not change order status.` |

An overly brief description makes similar tools hard to distinguish. Nor should a description contain directives that contradict the application's actual permissions. Even though the model reads the description and selects the tool, the application must still control execution.

Tool names should be unique within the set of tools provided in a single call. Avoid renaming them frequently or using generic names like `run`, `process`, or `execute` when you can accurately describe the specific business action.

## 4. Using `@ToolParam` to Describe Inputs

Method parameters form the schema that the model uses to generate arguments. In the example, the method only takes `keyword`, and `@ToolParam` explains the meaning of that field.

The schema generated by the framework has a structure equivalent to the following simplified example:

```json
{
  "type": "object",
  "properties": {
    "keyword": {
      "type": "string",
      "description": "Keyword or product name to search for"
    }
  },
  "required": ["keyword"]
}
```

The schema tells the model to send a `keyword` string. It helps structure the request and reduces ambiguity. The schema does not validate that the keyword is valid per business rules, guarantee that data exists, or grant access permissions.

For a method with multiple parameters, describe each parameter with `@ToolParam`:

```java
@Tool(
    name = "find_orders",
    description = "Find orders by status and time range."
)
public List<OrderSummary> findOrders(
        @ToolParam(description = "Order status to filter by, for example PAID or SHIPPED")
        OrderStatus status,
        @ToolParam(description = "Number of days looking back from now, maximum 30")
        int withinDays) {

    if (withinDays < 1 || withinDays > 30) {
        throw new IllegalArgumentException("withinDays must be between 1 and 30");
    }
    return orderService.findOrders(status, withinDays);
}
```

The example above illustrates declaring multiple arguments, an enum, and value range limits. `OrderStatus` is an application enum type and `OrderSummary` is the result DTO. The service must still validate the relevant business rules.

Property names in the schema are usually derived from Java parameter names. Enable parameter name retention during compilation so the framework can read the real names instead of generic placeholders like `arg0`.

With Maven, you can configure `maven-compiler-plugin` as follows:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

With Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

`@ToolParam` should have a concise, specific description aimed at whoever generates the arguments. Avoid descriptions like “input value” or simply repeating the field name without explaining its meaning.

## 5. Registering Tools with `ChatClient`

An object containing `@Tool` methods only becomes an available tool when the application passes that object into the call. With `ChatClient`, you can pass the object via `.tools(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductAssistant {

    private final ChatClient chatClient;
    private final ProductCatalogTools productCatalogTools;

    public ProductAssistant(
            ChatClient chatClient,
            ProductCatalogTools productCatalogTools) {
        this.chatClient = chatClient;
        this.productCatalogTools = productCatalogTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(productCatalogTools)
            .call()
            .content();
    }
}
```

The example assumes the application has configured and provided a `ChatClient` bean. When the user asks about a product, `.tools(productCatalogTools)` adds the `@Tool` methods in this object to the call's tool set. The model can choose `search_products` if a lookup is needed.

Per-request registration lets the application scope tools by context. A catalog Q&A flow can receive `ProductCatalogTools`; an order support flow can receive order lookup tools. Only expose the capabilities actually needed for that task.

Do not assume `@Component` automatically exposes all methods of a bean to the model. `@Component` lets Spring manage the object and its dependencies; `.tools(...)` is what supplies the object to the conversation turn in this example.

## 6. From `@Tool` Methods to `ToolCallback`

At the execution layer, Spring AI uses the `ToolCallback` abstraction to represent a tool with a definition and invocation behavior. If you want to register callbacks explicitly, you can convert an object containing `@Tool` methods using `ToolCallbacks.from(...)`:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

ToolCallback[] callbacks = ToolCallbacks.from(productCatalogTools);

String answer = chatClient.prompt()
    .user("Find a wireless mechanical keyboard")
    .toolCallbacks(callbacks)
    .call()
    .content();
```

`ToolCallbacks.from(...)` inspects methods annotated with `@Tool` and creates corresponding callbacks. `.toolCallbacks(...)` registers those callbacks for the turn. This passes the same group of tools in the abstraction form that Spring AI uses during orchestration.

Both `.tools(productCatalogTools)` and `.toolCallbacks(callbacks)` can be used to supply tools. Choose the approach that fits your application's structure; do not register the same tool twice via both methods in a single turn.

## 7. What Happens When the Model Calls a Tool?

When executing a call with tools, the general processing flow is as follows:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatClient
    participant M as Model
    participant T as ToolCallback
    participant J as Java @Tool Method
    participant S as ProductCatalogService

    U->>C: Find a wireless mechanical keyboard
    C->>M: Prompt + search_products definition and schema
    M-->>C: ToolCall(search_products, keyword)
    C->>T: Forward request to callback
    T->>J: Invoke method with keyword
    J->>J: Validate and normalize input
    J->>S: search(keyword, 5)
    S-->>J: List of ProductSummary
    J-->>T: Tool output
    T-->>C: Tool result
    C->>M: Send tool result to conversation
    M-->>C: Final answer
    C-->>U: Display search results
```

Key steps:

1. `ChatClient` sends the user message along with the definitions of the registered tools to the model.
2. The model decides whether a tool is needed. If so, it creates a tool call containing the tool name and arguments matching the schema.
3. Spring AI resolves the tool name to the corresponding callback and passes the arguments to the callback.
4. The callback invokes the Java method. The method validates the input and calls the business service.
5. The result is converted back into a tool response in the conversation history.
6. The model reads the result and produces the final answer or requests another tool.

Therefore, the first response containing a tool call is not always content to display to the user. In the standard `ChatClient` flow, Spring AI orchestrates tool execution and continues exchanging with the model before returning the final content from `.content()`.

## 8. Passing Application Data via `ToolContext`

There is information a method needs that the model should not generate itself, such as a tenant ID from the login session, an authenticated principal, or a correlation ID. Do not add these values as public parameters in the schema just to have the model echo them back.

Spring AI provides `ToolContext` to pass application-supplied data to a tool method. For example, an order lookup tool can receive `orderId` from the model and `tenantId` from the context:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up the status of an order by ID within the current tenant. "
            + "Read-only order information; does not modify order status."
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalStateException("Missing tenant context");
        }

        return orderQueryService.findStatus(orderId, tenantId);
    }
}
```

The application obtains the tenant from the authenticated principal or session and passes it into the call:

```java
String answer = chatClient.prompt()
    .user("What is the current status of order ORD-2026-001?")
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .tools(orderTools)
    .call()
    .content();
```

In the schema sent to the model, `orderId` is a public argument. `tenantId` is passed in `ToolContext` created by the application, so it is not a field the model needs to generate. The service must still verify permission to view the specific order; knowing the tenant does not mean the user is allowed to read every resource in that tenant.

Do not put passwords, access tokens, or unnecessary secrets into the context. Pass only the minimum data needed for the call and create a separate context per request to avoid mixing contexts across sessions or tenants.

## 9. Choosing Appropriate Parameter and Return Types

The schema is the interface between the model and the method. Prefer simple types with clear business meaning:

| Type | Suitable Use Case | Notes |
|---|---|---|
| `String` | Keywords, identifiers, city names | Check for blank values, length, and format |
| Integer/Decimal | Quantities, limits, price ranges | Check min/max and boundary values |
| `boolean` | Enable/disable a clear option | Describe the exact meaning of `true` and `false` |
| `enum` | Status or option type with a finite value set | Verify states are valid for current business rules |
| DTO/record | Group multiple structured fields | Expose only needed fields, describe each field |

Return types also need to be designed for the model to read. Return a small DTO or record with clear field names. Avoid directly returning JPA entities, objects with lazy relationships, internal data, unrelated personal information, or unbounded query results.

If the result is large, limit the number of records or return only summary fields. The model does not need entire product records if the user only asked for a few suitable options.

## 10. Validating Inputs, Permissions, and Tool Side Effects

The model can generate incorrect, missing, or inappropriate arguments. `@ToolParam` and the schema help produce the right data shape, but the method and service must still perform real input validation.

For a product search tool, limit keyword length and result count. For an order lookup tool, validate the order ID, tenant, and read permission. For a data-modifying tool, verify the current state, execution permission, approval conditions, and duplicate prevention.

Some design principles:

- Register only the tools needed for the current task.
- Start with read-only tools to verify the schema and execution flow.
- Place permission checks in the service layer or server-side guard; do not rely on prompts or model decisions.
- Do not directly concatenate model-generated strings into SQL, shell commands, filesystem paths, or internal URLs.
- For write, delete, payment, or notification operations, require proper confirmation/approval workflows and idempotency mechanisms.
- Limit timeouts, result counts, returned payload size, and tool-calling rounds.

A tool description can help the model understand scope, but it is not a security boundary. Java code and services must enforce those rules every time a callback is invoked.

## 11. Handling Errors in Tool Methods

Common errors include invalid parameters, data not found, insufficient permissions, and downstream service outages. Distinguish between error types so the application can respond appropriately:

| Situation | Recommended Handling |
|---|---|
| Empty or malformed argument | Reject before calling the service and record an input error |
| Data not found | Return an empty result or business error per the tool's contract |
| Insufficient permissions | Stop the operation; do not disclose data or internal details |
| Service timeout | Apply timeouts and bounded retries if the operation is safe to repeat |
| Unexpected error | Log technical details in controlled logs; do not put stack traces or secrets into the tool result |

Do not catch every exception and return a “Success” string. If the method failed to execute, the result must reflect failure so the model does not falsely claim the operation succeeded. For critical transactional data, the application should confirm state from the service or source system before asserting the outcome.

## 12. Testing the First Tool

Test each layer to pinpoint whether an issue lies in the schema, the method, or the service.

**Unit testing the `@Tool` method:** call the method directly with valid keywords, empty strings, overly long strings, and boundary inputs. Confirm the service receives the properly normalized keyword and result limit.

**Service testing:** confirm queries are accurate, tenant scoping is enforced, unauthorized users are rejected, and returned data contains no sensitive fields.

**Tool contract testing:** inspect the tool name, description, field names, data types, and required fields generated by Spring AI. Pay particular attention to parameter names during Java compilation.

**Integration testing with `ChatClient`:** use a mock model or sample responses to verify that the model can request the right tool, the callback invokes the right method, the result is sent back to the conversation, and the final answer reflects the returned data.

A basic test matrix:

| Test Case | Expected Result |
|---|---|
| Question requiring product search | Model requests `search_products` with a valid `keyword` |
| Question unrelated to catalog | Tool is not called if unnecessary |
| Empty or overly long keyword | Method rejects the input |
| Service returns no results | Model receives an empty result and explains appropriately |
| Callback encounters an error | Does not generate a fake answer claiming search succeeded |
| User from another tenant | Service returns no out-of-scope data |

Do not test only the case where the model picks the right tool. Also test cases where the model does not need a tool, picks wrong arguments, or requests an operation the user is not authorized to perform.

## 13. Common Mistakes When Declaring `@Tool`

| Mistake | Cause and Fix |
|---|---|
| Model does not see the tool | Object was not passed to `.tools(...)` or callbacks were not registered for the turn |
| Model picks the wrong tool | Name or description is too generic; write descriptions stating purpose, usage conditions, and limits |
| Schema has parameter names like `arg0` | Java parameter names were not preserved at compile time; enable the `-parameters` option |
| Malformed arguments | Parameter description is unclear or data type is too broad; use specific types and server-side validation |
| Tool returns too much data | Returning entities or unbounded lists; use summary DTOs and limit results |
| User reads another tenant's data | Authorization relied only on model arguments; take context from the authenticated session and enforce permissions in the service |
| Method with side effects called repeatedly | Missing approval and idempotency; design controls before executing write operations |

## 14. Key Takeaways

- `@Tool` marks a Java method that Spring AI can expose to the model when the application registers the object containing that method.
- The name and description in `@Tool` help the model recognize the capability; descriptions must be specific and reflect real limitations.
- `@ToolParam` describes arguments. The schema helps structure requests but does not replace validation and authorization.
- `.tools(...)` passes an object containing `@Tool` methods; `ToolCallbacks.from(...)` can convert those methods into `ToolCallback` instances to register via `.toolCallbacks(...)`.
- `ToolContext` carries application-supplied data, such as an authenticated tenant, separate from model-generated arguments.
- Tool methods call business services; services are responsible for permissions, rules, and data integrity.

When creating your next tool, start with a small operation and clearly define its inputs, outputs, required permissions, and side effects. Then write `@Tool`, describe parameters with `@ToolParam`, register the tool on the right calls, and test both success and rejection cases.
