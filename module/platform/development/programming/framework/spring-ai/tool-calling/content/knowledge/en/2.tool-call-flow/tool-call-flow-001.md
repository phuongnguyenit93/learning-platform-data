# Tool Definition Includes Name, Description, and Parameter Schema

When integrating tool calling, the application needs to tell the model which tools exist, what each tool does, and what structure the input data must follow. In Spring AI, this descriptive contract is represented by **ToolDefinition**. A definition has three core components:

- **name**: the identifier of the tool.
- **description**: a description of the tool's purpose and the situations in which it should be used.
- **inputSchema**: a JSON Schema describing the input parameters.

**ToolDefinition** answers the question “which tools can the model request to call and what data must it send?”. **ToolCallback** connects that definition to the execution code in the application. Distinguishing these two concepts keeps the interface exposed to the model clear while keeping business control on the application side.

## 1. Where does the tool definition sit in the tool-calling flow?

When the application sends a chat request with tools attached, Spring AI includes the corresponding definitions in the request sent to the model. The model reads the name, description, and schema to decide whether a tool call is needed. If so, the model returns a call request containing the tool name along with JSON arguments.

The processing flow typically proceeds as follows:

1. The application selects the tools allowed for the current request.
2. Spring AI includes the definitions of those tools in the request sent to the model.
3. The model selects a tool and generates arguments matching the input schema.
4. Spring AI resolves the tool name to the corresponding **ToolCallback**; the callback passes the input data to the application's execution logic.
5. The application validates the data, verifies permissions, and invokes the business service.
6. The execution result is sent back to the model so the model can continue answering or request another tool call.

The model only sends tool call requests (a single turn may contain one or more call requests). It does not access the database on its own, does not execute Java methods itself, and does not grant permissions to users. The application is responsible for resolving, executing, and handling the results. Depending on the integration approach and Spring AI version, the framework can orchestrate the tool-calling loop; if the application works directly with low-level APIs, the application must recognize tool calls, execute the callback, and send results back to the model.

## 2. Tool name (name)

The tool name is the identifier that the model uses when generating a call request. Spring AI uses this name to look up the corresponding callback, so the name must be unique within the set of tools provided for the same model request.

A good name should:

- Express the action and business entity, such as **find_order_status** or **create_support_ticket**.
- Remain stable across releases if the meaning of the tool does not change.
- Clearly distinguish actions with different effects. **find_order_status** should be distinct from **cancel_order**.
- Avoid generic names such as **process**, **get_data**, or **handle_request**.

With the **@Tool** annotation, if **name** is not declared, Spring AI defaults to using the method name. You can set an explicit name to prevent an internal method rename from accidentally changing the interface seen by the model:

~~~java
@Tool(
    name = "find_order_status",
    description = "Look up the status of an order by order ID."
)
public OrderStatus findOrderStatus(String orderId) {
    return orderQueryService.findStatus(orderId);
}
~~~

You should not reuse the same name for two tools with different meanings. If two tools both operate on orders—one only reading status while the other cancels the order—give them separate names and descriptions so the model does not confuse them.

## 3. Tool description (description)

The description helps the model understand what the tool is for and when to choose it. This is guidance for tool selection, not decoration for source code. A tool name usually conveys only part of the meaning; the description needs to clarify the rest.

A useful description should answer these questions:

- What action does the tool perform and on which entity?
- What user questions or conditions are appropriate for calling the tool?
- Does the tool only read data or can it mutate state?
- Are there any business constraints the model needs to know before proposing a call?

For example, the description “Look up order” is too brief because it does not state which identifier is needed or what the result is used for. A more specific description could be:

> Look up the current status of an order by order ID. Use when the user asks whether an order is being processed, shipped, or delivered. This tool only reads information and does not modify the order.

The description must accurately match actual behavior. If the tool only looks up by order ID, do not write that it can search by customer name. If the tool has side effects, clearly state that action so the model has a basis to distinguish it from read-only tools.

Do not use **description** as a substitute for authentication or authorization. Writing “only administrators may use this” in the description does not prevent an unauthorized call request. The application must still verify permissions at execution time.

## 4. Parameter schema (inputSchema)

**inputSchema** describes the data structure the model must send when calling the tool. Spring AI uses JSON Schema to represent input fields, data types, required fields, and related descriptive information.

The schema must be clear enough for the model to produce valid arguments. For each field, define:

- A meaningful field name consistent with the business concept.
- Data type: string, number, boolean, array, or object.
- Field description, format, unit of measurement, or time zone if applicable.
- Required fields and optional fields.
- The set of valid values if the field only accepts fixed choices.

The example below illustrates a schema for an order lookup tool:

~~~json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID, for example ORD-2026-001"
    },
    "includeHistory": {
      "type": "boolean",
      "description": "Whether to also retrieve the status change history"
    }
  },
  "required": ["orderId"]
}
~~~

In this example, **orderId** is a required field. **includeHistory** is an optional field; when the model omits this field, the application needs an appropriate default rule. If a field accepts values from a fixed set of choices, it can be represented with **enum**, for example:

~~~json
{
  "type": "string",
  "enum": ["PENDING", "PAID", "SHIPPED", "DELIVERED"]
}
~~~

The schema should describe data that the model can actually determine. For example, if the user does not provide a customer ID and the model has no reliable source to know that ID, you should not design a required parameter that forces the model to guess. Consider asking the user, using the application's authentication context, or designing an optional parameter with safe default behavior.

### Required and optional parameters

For tools declared as methods, Spring AI treats parameters as required by default. You can use **@ToolParam(required = false)** to mark an optional parameter. **@Nullable** can also indicate an optional parameter according to Spring AI's rules.

~~~java
@Tool(description = "Look up an order by ID and optionally retrieve status history.")
public OrderDetails findOrder(
        @ToolParam(description = "Order ID to look up") String orderId,
        @ToolParam(
            description = "Whether to retrieve status history",
            required = false
        ) Boolean includeHistory) {

    return orderQueryService.findOrder(
        orderId,
        Boolean.TRUE.equals(includeHistory)
    );
}
~~~

Marking the required status incorrectly can cause the model to fabricate data. For example, if **customerId** is declared as required but the user only provides a name, the model might guess a customer ID. Choose the required status based on whether the value can be determined and on business rules, not based on whether the Java method declares a parameter.

### Describing each parameter

The tool-level description tells the model when to call the tool; the parameter-level description explains how to construct the value for each field. Information such as date format, currency unit, time zone, identifier format, or the meaning of an enum value should be documented right on the corresponding parameter.

For example, **date** is not clear enough if the system expects a date in a specific time zone. A description like “Date to look up, formatted as YYYY-MM-DD in the Asia/Ho_Chi_Minh time zone” helps reduce the chance of the model sending malformed data or misunderstanding the point in time.

Do not pack multiple unrelated values into a single free-form string if they can be represented as separate fields. The clearer the schema, the easier it is for the application to validate and convert the data.

## 5. Declaring definitions with @Tool and @ToolParam

This is a convenient way to declare tools when the application owns the method to expose as a tool. Spring AI reads the annotations to generate a **ToolDefinition** and binds the definition to the method invocation logic.

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(
        name = "find_order_status",
        description = """
            Look up the current status of an order by order ID.
            Use when the user asks whether an order is being processed, shipped,
            or delivered. This tool only reads information and does not modify the order.
            """
    )
    public OrderStatus findOrderStatus(
            @ToolParam(
                description = "Order ID, for example ORD-2026-001"
            ) String orderId) {

        return orderQueryService.findStatus(orderId);
    }
}
~~~

Pass the object containing the **@Tool**-annotated method into the **ChatClient** request:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("What is the status of order ORD-2026-001?")
    .tools(new OrderTools(orderQueryService))
    .call()
    .content();
~~~

In the example:

- **@Tool** defines the name and description at the tool level.
- **@ToolParam** adds a description for **orderId**.
- The Java type of the parameter is used to generate the data type in the schema.
- The method calls the business service to retrieve the actual result.

Spring AI also supports declaring tools with **MethodToolCallback** or **FunctionToolCallback**. These approaches are useful when you need to create tools dynamically, use functions or method references, or when you cannot attach annotations to an existing method. Regardless of how it is declared, the model still needs to receive a definition with a clear name, description, and input schema.

## 6. Creating a ToolDefinition explicitly

When you need full control over the schema or want to create tools at runtime, you can build a **ToolDefinition** directly:

~~~java
ToolDefinition definition = ToolDefinition.builder()
    .name("find_order_status")
    .description(
        "Look up the current status of an order by order ID."
    )
    .inputSchema("""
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
        """)
    .build();
~~~

**ToolDefinition** only describes the contract that the model sees. To execute, the application also needs a **ToolCallback** that links the definition to the handling logic. **ToolCallback** provides the definition and a method that accepts JSON input to execute the tool; Spring AI provides built-in implementations such as **MethodToolCallback** and **FunctionToolCallback**.

You can understand the relationship between the components as follows:

| Component | Responsibility |
| --- | --- |
| **ToolDefinition** | Exposes the name, description, and input schema to the model |
| **ToolCallback** | Connects the definition to execution behavior |
| **@Tool** | Declares a Java method as a tool |
| **@ToolParam** | Describes and specifies the required status of a parameter |
| **ToolContext** | Passes contextual data from the application to execution time |

## 7. Distinguishing input schema from ToolContext

Not all data a method needs should be requested from the model. **ToolContext** lets the application pass internal information to the tool at execution time, such as tenant ID, authenticated user ID, or request-scoped information. This data is not included in the schema sent to the model and does not need to be generated by the model.

For example, if a user is logged into the **acme** tenant, the application can pass the current tenant through the tool context. The tool reads the tenant from this context to scope the query:

~~~java
@Tool(description = "Look up order information by order ID.")
public OrderStatus findOrderStatus(
        @ToolParam(description = "Order ID to look up") String orderId,
        ToolContext toolContext) {

    String tenantId =
        (String) toolContext.getContext().get("tenantId");

    return orderQueryService.findStatusForTenant(tenantId, orderId);
}
~~~

When calling **ChatClient**, the application can pass the context:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("Check the status of order ORD-2026-001")
    .tools(orderTools)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

**tenantId** in the example above comes from the login session verified by the application. Do not expose **tenantId** as a parameter for the model to choose if its purpose is to restrict data to the current tenant. The same principle applies to user IDs, roles, access permissions, and other security-sensitive information.

## 8. Design and testing principles

A good definition should help the model pick the right tool and generate meaningful input data. However, a schema does not replace server-side validation. Model-generated input must still be parsed, validated, and checked against business rules before execution.

When designing tools for business systems, keep the following in mind:

1. **Scope tools appropriately per request.** Only provide the tools that the current user and business flow are permitted to use. If a tool is not included in a request, the model cannot propose calling it in that request.
2. **Enforce permissions in the application layer.** Do not treat names, descriptions, or schemas as authorization mechanisms. Business services must verify the user, tenant, and resource permissions before reading or modifying data.
3. **Separate read operations from write operations.** Use distinct names for lookup, update, payment, or cancellation. For sensitive actions, require a confirmation step or an approval mechanism appropriate to application policy.
4. **Handle invalid input.** Verify whether identifiers exist, dates match the expected format, quantities fall within limits, and enum values are supported.
5. **Return actionable errors.** Distinguish between invalid input, resource not found, insufficient permissions, and downstream service failures. Only send back to the model the error information it needs; do not leak stack traces, secrets, or internal data.
6. **Limit returned data.** Tool results may be placed back into the model's context. Only return fields needed for the question; avoid sending full entities, personal information, or unrelated data.
7. **Design safely for repeated calls.** The model may request calling a tool multiple times within a conversation. For write operations, consider idempotency, pre-execution state checks, and audit logging.

Definitions and callbacks should be tested at both levels:

- **Contract checks:** are names unique; do descriptions accurately state behavior; does the schema have the right types, required fields, optional fields, and formats?
- **Execution checks:** valid input, missing or mistyped input, nonexistent resources, unauthorized users, downstream service failures, and repeated tool calls.
- **Integration checks:** verify that the model can pick the right tool for representative questions, generate valid arguments, and use the tool result in the subsequent answer.

Several signs indicate a definition needs improvement:

| Sign | How to adjust |
| --- | --- |
| The model frequently picks the wrong tool | Clarify differences in **name** and **description**; narrow each tool's scope |
| The model guesses codes or IDs | Review required fields; ask the user to provide them or read values from trusted context |
| Dates, times, or measurements are often wrong | Specify format, time zone, and unit clearly in the parameter description |
| The tool receives too much unrelated data | Split parameters into structured fields and expose only necessary data |
| The tool performs unintended actions | Separate read/write tools, restrict provided tools, and add confirmation plus permission checks |

## 9. Takeaways

**ToolDefinition** is the communication contract between the model and the application:

- **name** uniquely identifies the tool to be called.
- **description** helps the model understand the purpose and when to call it.
- **inputSchema** helps the model produce arguments in the structure the application expects.

Spring AI can generate definitions from methods via **@Tool** and **@ToolParam**, or let you build them explicitly when greater control is needed. After the model proposes a tool call, **ToolCallback** and the application handle resolution, validation, execution, and returning the result. Designing clear definitions helps the model use tools more accurately; enforcing permissions and data validation on the application side ensures business operations are performed safely.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
