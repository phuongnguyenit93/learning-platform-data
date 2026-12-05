# Providing Name, Description, and Input Schema

**FunctionToolCallback** lets you expose a Java function as a tool that the model can ask the application to execute. When creating a callback, the application must provide three key pieces of information: the tool name, a description of its purpose, and an input schema. Spring AI packages this information into a **ToolDefinition**, then binds the definition to the execution function.

The name helps the system identify the exact tool. The description helps the model understand when to call it and what to use it for. The schema tells the model which fields to send, their data types, and which fields are required. These three parts form the contract between the model and the application.

## 1. Where does FunctionToolCallback fit in tool calling?

Spring AI supports multiple ways to define tools. **@Tool** fits when you want to annotate a method directly; **MethodToolCallback** fits when creating a callback from a specific method; **FunctionToolCallback** fits when logic is already expressed using **Function**, **Supplier**, **Consumer**, **BiFunction**, a lambda, or a method reference.

FunctionToolCallback turns a function into a **ToolCallback**. The callback provides the definition to the model and receives JSON data to convert into Java types before invoking the function. The application still owns the execution logic and is responsible for validating data, verifying permissions, and handling results.

~~~mermaid
sequenceDiagram
    participant App as Spring Application
    participant Client as ChatClient
    participant Model as Model
    participant Callback as FunctionToolCallback
    participant Service as Business Service

    App->>Client: Send prompt with ToolCallback
    Client->>Model: Prompt + ToolDefinition
    Model-->>Client: Tool call + JSON arguments
    Client->>Callback: Pass JSON input
    Callback->>Callback: Deserialize to DTO
    Callback->>Service: Invoke function
    Service-->>Callback: Business result
    Callback-->>Client: Tool result as String
    Client->>Model: Send tool result
    Model-->>Client: Final answer
    Client-->>App: Return content
~~~

When using **ChatClient**, Spring AI orchestrates the tool calling loop: sending definitions, receiving tool calls, finding callbacks, executing them, sending results back to the model, and continuing until the model produces a final answer. If calling **ChatModel** directly at the low-level API, the application must handle the tool calling loop itself; merely sending a tool definition does not mean the callback will run automatically.

## 2. Three parts of ToolDefinition

ToolDefinition is the contract seen by the model. It has three fields:

| Field | Meaning | Question to answer |
| --- | --- | --- |
| **name** | Identifier name of the tool | Which tool should the model request to call? |
| **description** | Description of purpose and usage | When should this tool be called? |
| **inputSchema** | JSON Schema of the input data | Which fields must be sent and with what types? |

A good tool definition helps the model pick the right tool and generate structured arguments. It does not grant access permissions to the model and does not replace application-side checks.

## 3. Providing the tool name

The name is passed as the first argument to the builder:

~~~java
FunctionToolCallback.builder(
    "lookup_inventory",
    inventoryService::lookup
)
~~~

This name is the identifier on the tool calling side. It does not have to match the Java method name. For example, the method might be named **findAvailableStock**, while the tool name exposed to the model is **lookup_inventory**.

A good name should be:

- Unique across the entire set of tools provided to the same chat request.
- Expressive of the action and business object, such as **lookup_inventory** or **find_order_status**.
- Stable when internal classes or methods are renamed.
- Free of overly generic names such as **process**, **execute**, or **get_data**.

Do not use the same name for two callbacks with different behaviors. If two tools both handle orders, where one looks up status and the other cancels an order, give them distinct names so the model can tell them apart.

## 4. Writing descriptions so the model chooses the right tool

The description is supplied using the **description(...)** method:

~~~java
FunctionToolCallback.builder(
        "lookup_inventory",
        inventoryService::lookup
    )
    .description("""
        Look up sellable inventory quantity by SKU.
        Use when the user asks whether a product is in stock or how many remain.
        This tool only reads inventory data and does not modify quantities.
        """)
~~~

The description should clarify:

1. What action the tool performs and on what type of data.
2. Which questions or conditions are appropriate for calling the tool.
3. Any special format or convention required for the input.
4. Whether the tool is read-only or has state-changing side effects.
5. Important business constraints the model needs to know when selecting it.

For example, the description "Look up product" is not clear enough if the application also has tools to search products by name or category. A description like "Look up sellable inventory quantity by SKU; use when the user asks whether a product is in stock; read-only" helps the model distinguish the exact purpose.

A description is not a security mechanism. Writing "only administrators may call" does not replace permission checks in the application. If a tool can read or modify sensitive data, the service must still authenticate the user and verify permissions on the resource.

## 5. Declaring the input type with inputType

The second parameter of the builder is the function to be called. The function method needs an input type that Spring AI can convert from JSON. For a function accepting a DTO, pass the DTO class via **inputType(...)**:

~~~java
public record InventoryQuery(
    String sku,
    Boolean includeWarehouse
) {}

public record InventoryResult(
    String sku,
    int availableQuantity,
    String warehouseName
) {}
~~~

Service example:

~~~java
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    public InventoryResult lookup(InventoryQuery query) {
        // Query data and apply business rules here.
        return new InventoryResult(
            query.sku(),
            12,
            Boolean.TRUE.equals(query.includeWarehouse())
                ? "Southern Warehouse"
                : null
        );
    }
}
~~~

When **InventoryQuery.class** is provided, Spring AI uses the input type to generate the JSON Schema. Upon receiving JSON arguments, the callback also uses this type to convert the data into an InventoryQuery object before calling the function.

The input type should be a clearly structured DTO or record. Input and output data types must be serializable/deserializable by the application's conversion configuration. A public DTO with clearly typed fields keeps the contract easy to understand and test.

## 6. Describing fields and specifying required fields

Field names and Java types are not always enough for the model to understand business meaning. You can use **@ToolParam** on record components to describe each field and mark optional fields:

~~~java
import org.springframework.ai.tool.annotation.ToolParam;

public record InventoryQuery(
    @ToolParam(
        description = "Product SKU code, e.g., SKU-100"
    )
    String sku,

    @ToolParam(
        description = "Whether to include the warehouse name in the result",
        required = false
    )
    Boolean includeWarehouse
) {}
~~~

In this example:

- **sku** is the product identifier the model must send.
- **includeWarehouse** is optional; the model can omit it if the user does not ask for warehouse info.
- The **Boolean** type allows the application to distinguish between true, false, and null when special handling is needed.

By default, input fields are treated as required. You can use **@ToolParam(required = false)** to mark a field optional; compatible metadata such as **@Nullable** or Jackson/Swagger annotations may also participate in schema generation according to Spring AI's precedence rules.

Setting required properly is critical. If the model has no way to determine a value yet the schema marks it required, the model may guess. Only mark fields as required when they are necessary and can be determined from the request or trusted context.

## 7. Building a complete callback with FunctionToolCallback

Combine the name, description, and input type to build the callback:

~~~java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InventoryToolConfiguration {

    @Bean
    ToolCallback lookupInventory(InventoryService inventoryService) {
        return FunctionToolCallback.builder(
                "lookup_inventory",
                inventoryService::lookup
            )
            .description("""
                Look up sellable inventory quantity by SKU.
                Use when the user asks whether a product is in stock or how many remain.
                Warehouse name can be requested if the user needs it.
                This tool only reads inventory data.
                """)
            .inputType(InventoryQuery.class)
            .build();
    }
}
~~~

Here, Spring injects **InventoryService** into the **@Bean** method. The method reference **inventoryService::lookup** is passed to FunctionToolCallback so the callback invokes the right service when a tool call occurs. The builder creates ToolDefinition from the name, description, and schema generated from **InventoryQuery**.

Spring AI discovers beans of type **ToolCallback** in the application context and makes them available to the tool resolution mechanism. You can inject the callback bean into the chat orchestration component and pass it into the request.

## 8. Providing an explicit JSON schema

In most cases, using **inputType(...)** so Spring AI generates the schema from the DTO is sufficient. When you need full control over the schema sent to the model, the builder also provides **inputSchema(...)** to declare an explicit JSON Schema.

Example:

~~~java
return FunctionToolCallback.builder(
        "lookup_inventory",
        inventoryService::lookup
    )
    .description(
        "Look up sellable inventory by SKU."
    )
    .inputType(InventoryQuery.class)
    .inputSchema("""
        {
          "type": "object",
          "properties": {
            "sku": {
              "type": "string",
              "description": "SKU code, e.g., SKU-100"
            },
            "includeWarehouse": {
              "type": "boolean",
              "description": "Whether to include the warehouse name in the result"
            }
          },
          "required": ["sku"],
          "additionalProperties": false
        }
        """)
    .build();
~~~

The two declarations serve different purposes:

| Approach | Role |
| --- | --- |
| **inputType(InventoryQuery.class)** | Supplies the Java type so the callback converts JSON into the input object; Spring AI can generate the schema from this type |
| **inputSchema("...")** | Directly provides the JSON Schema seen by the model |

When declaring a schema manually, you still need to provide **inputType** so the callback knows which Java type to use when deserializing JSON. Keep the schema synchronized with the DTO accepted by the function. Field names, data types, required fields, and object structure must match what the callback can deserialize. If the schema requires a field that the DTO lacks, or allows null when the Java type cannot handle it, the call may fail during execution.

The schema needs a root object with appropriate **properties** and **required** fields. Field descriptions should specify format, unit, timezone, or valid value sets if those details affect argument generation. Some providers only support a subset of JSON Schema, so test the actual schema against the model/provider your application deploys.

## 9. Passing ToolCallback to ChatClient

You can supply the callback specifically for a single request:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class InventoryAssistant {

    private final ChatClient chatClient;
    private final ToolCallback lookupInventory;

    public InventoryAssistant(
            ChatClient.Builder chatClientBuilder,
            ToolCallback lookupInventory) {
        this.chatClient = chatClientBuilder.build();
        this.lookupInventory = lookupInventory;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(lookupInventory)
            .call()
            .content();
    }
}
~~~

When calling **answer(...)**, the callback is provided via **tools(...)** and is only available for that request. If the callback matches the question, the model may emit a call request named **lookup_inventory** with JSON arguments matching the published schema. ChatClient orchestrates the callback and returns the tool result to the model to generate the final answer.

If a tool needs to be available in every request of a ChatClient, it can be registered via **defaultTools(...)** when building the client. Consider tool exposure scope carefully: sensitive operations or operations with side effects should generally be added per request after the application has verified permissions and intent.

Starting in Spring AI 2.0, **ToolCallback** beans must be registered explicitly for function-style tools. The old approach of declaring a bare Function bean and resolving it by name via **toolNames(...)** has been removed. Use **FunctionToolCallback.builder(...)** to build callbacks explicitly.

## 10. Supported function forms

FunctionToolCallback can wrap multiple functional interface types:

| Type | Input form | Result form | Use case |
| --- | --- | --- | --- |
| **Function<I, O>** | One object I | One result O | Look up or process a request |
| **Supplier<O>** | No arguments | One result O | Fetch data requiring no parameters |
| **Consumer<I>** | One object I | No business result | Perform an action |
| **BiFunction<I, ToolContext, O>** | Object I and tool context | One result O | Need per-request data provided by the application |

Example using Supplier:

~~~java
ToolCallback serverStatus = FunctionToolCallback
    .builder("get_server_status", statusService::currentStatus)
    .description("Get the current operational status of the service.")
    .build();
~~~

Example using BiFunction to receive execution context:

~~~java
import org.springframework.ai.chat.model.ToolContext;

ToolCallback tenantInventory = FunctionToolCallback
    .builder(
        "lookup_tenant_inventory",
        (InventoryQuery query, ToolContext context) ->
            inventoryService.lookupForTenant(
                query,
                (String) context.getContext().get("tenantId")
            )
    )
    .description("Look up inventory for a SKU within the current tenant.")
    .inputType(InventoryQuery.class)
    .build();
~~~

The tenant ID in this example comes from **ToolContext** provided by the application, not a field chosen by the model in JSON. The service must still verify access permissions for that tenant's data.

## 11. Verifying the generated contract

After building the callback, you can inspect the definition it exposes:

~~~java
ToolCallback callback = FunctionToolCallback
    .builder("lookup_inventory", inventoryService::lookup)
    .description("Look up sellable inventory by SKU.")
    .inputType(InventoryQuery.class)
    .build();

ToolDefinition definition = callback.getToolDefinition();

String name = definition.name();
String description = definition.description();
String inputSchema = definition.inputSchema();
~~~

This inspection is useful in unit tests or contract tests. You can verify:

- The tool name is accurate and does not collide with other tools in the same set.
- The description is non-empty and reflects actual behavior.
- The schema is valid JSON.
- The schema contains the needed fields, accurate data types, and proper required flags.
- The DTO received by the function is compatible with the published schema.

Test both the execution function separately and the built callback. A test calling the service directly does not prove the schema sent to the model is accurate; conversely, checking the schema does not prove the service handles data properly.

## 12. Common pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Model does not select the tool | Description is too generic or does not state when to use it | Write a specific description covering action, data, and invocation scenarios |
| Model omits fields | Required field is marked optional | Re-verify required flags and default rules |
| Model sends wrong types | Schema and DTO are inconsistent | Check inputType, inputSchema, and Java types |
| Callback fails to deserialize | JSON is incompatible with DTO or type is unsupported | Use a public DTO, explicit types, and check binding |
| Duplicate tool name | Multiple callbacks share the same identifier in a request | Assign distinct names and check the final tool set |
| Tool bean not found | Callback not registered as a bean or not passed to ChatClient | Declare a @Bean of type ToolCallback and inject the right callback |
| DTO changed but schema did not update as expected | Using an outdated explicit inputSchema | Update the manual schema or remove inputSchema to generate from inputType |

Do not use the tool description to replace validation or authorization. The model can generate schema-compliant arguments while the SKU still does not exist, the user lacks permission to view the data, or inventory state has changed. The function must call a business service that enforces these checks.

## 13. Design principles

1. **Unique and stable name.** The name is the identifier the model uses to request callback execution.
2. **Behavior-oriented description.** State purpose, suitable scenarios, data types, and tool limitations.
3. **Use clear DTOs.** Choose an input type with clear structure and concretely typed fields.
4. **Set required accurately.** Do not force the model to guess information it cannot know.
5. **Keep schema and DTO synchronized.** Especially when declaring JSON Schema manually.
6. **Limit provided tools.** Only pass callbacks appropriate for the request and the user's permissions to ChatClient.
7. **Validate at runtime.** Schemas do not replace validation, authentication, authorization, or business rules.
8. **Return controlled results.** Only send necessary data back to the model and never expose internal secrets.

## Practice exercise

Create a FunctionToolCallback named **find_customer_profile** to look up a customer profile by customer ID.

Requirements:

- Create a **CustomerQuery** record with a customer ID field.
- Create a **CustomerProfile** result type containing display name and account status.
- Use a function or method reference to **CustomerService**.
- Provide the name **find_customer_profile** and clearly describe usage scenarios.
- Use **inputType(CustomerQuery.class)** to generate the schema.
- Add field descriptions using **@ToolParam**.
- Register the callback as a Spring bean and pass it to **ChatClient.tools(...)**.
- Verify definition.name(), description(), and inputSchema().
- Handle non-existent IDs and access permissions in the service.

Once completed, answer for yourself: what three pieces of information does the model see in ToolDefinition; how does inputType help when converting JSON to Java; when should you supply inputSchema manually?

## Key takeaways

With FunctionToolCallback, the builder accepts the tool name and execution function. **description(...)** explains what the tool does and when it should be used. **inputType(...)** supplies the Java type so Spring AI can generate the schema and convert JSON arguments into the input object. When direct schema control is needed, **inputSchema(...)** can be used, provided it stays synchronized with the DTO. The callback is then supplied to ChatClient so the application can orchestrate execution and return results to the model.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [FunctionToolCallback.Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/function/FunctionToolCallback.Builder.html)
