# Distinguishing Tool Calling, Function Calling, Structured Output, and Agents

When integrating a large language model (LLM) into a Spring application, four concepts often appear together: **tool calling**, **function calling**, **structured output**, and **agent**. They all relate to how the model exchanges data with the application, yet they solve different problems.

- **Structured output** lets the application receive an answer in a predefined data structure.
- **Tool calling** allows the model to propose an operation that the application can execute.
- **Function calling** is the historical name for a function-invocation mechanism, and also part of the name of a specific way to create tools in Spring AI.
- **Agent** is a way of organizing a goal-directed loop: receiving a request, choosing the next step, using tools, observing results, and continuing until a stop condition is met.

The principle to keep clear in every design is: **the model proposes a call; the application is responsible for validating, executing, and controlling the impact of that call**. The model returning a tool call does not mean it has accessed the database or executed a transaction.

This article uses Spring AI as an example, focusing on `@Tool`, `ToolCallback`, input schemas, and `ToolContext`, along with the application's responsibilities in multi-turn orchestration, authorization, error handling, and testing.

## 1. A Scenario to Distinguish the Concepts

Suppose a user asks:

> Check the inventory of SKU A-100 at the Hanoi warehouse. If it is in stock, let me know whether an order of 20 units can be fulfilled.

The application has a business service for looking up inventory. The LLM can participate in several ways:

1. **Structured output:** the model classifies the request into data such as action `CHECK_STOCK`, SKU `A-100`, warehouse `Hanoi`, and quantity `20`. The application receives a strongly typed Java object.
2. **Tool calling:** the model sends a request to call the `lookupInventory` tool with the SKU and warehouse arguments. Spring AI forwards the request to the matching callback; the callback invokes the inventory service and returns the result.
3. **Function calling:** if referring to an early-generation provider API mechanism, this may be the term for the model requesting to call a function. In Spring AI, `FunctionToolCallback` is a way to wrap a `Function`, `Supplier`, `Consumer`, or `BiFunction` into a tool.
4. **Agent:** if the request expands into checking inventory, generating replacement suggestions, waiting for user confirmation, and then creating an order, an agent can orchestrate multiple steps and decide the next step based on the observed results.

The same application can use all four concepts. They are not mutually exclusive choices.

## 2. Tool Calling: The Model Asks the Application to Perform an Operation

Tool calling is the mechanism by which an LLM selects a tool from the set provided by the application and returns a structured tool-call request. The request typically contains:

- The tool name.
- Arguments conforming to the input schema.
- A call identifier, depending on the provider's protocol.

The model does not run Java code itself. The application receives the request, locates the registered callback, validates data and permissions, executes the business logic, and then sends the result back to the conversation. The model can use that result to answer the user or propose another tool call.

### 2.1. Lifecycle of a Tool Call

With `ChatClient`, the general flow in Spring AI proceeds as follows:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Application / ChatClient
    participant M as Model
    participant T as ToolCallingManager
    participant S as Business Service

    U->>C: Request to check inventory
    C->>M: Prompt + tool descriptions + input schema
    M-->>C: Tool call lookupInventory(sku, warehouse)
    C->>T: Forward tool call to callback
    T->>S: Invoke service after validating inputs and permissions
    S-->>T: Inventory result
    T-->>C: Tool result
    C->>M: Conversation history + tool result
    M-->>C: Final answer
    C-->>U: Understandable result
~~~

Key steps:

1. The application sends the prompt along with the definitions of tools allowed for that call.
2. The model decides whether a tool is needed or if it can answer directly.
3. If a tool is needed, the model returns the name and arguments; this is only an execution request.
4. Spring AI resolves the tool name to the matching `ToolCallback` and invokes the callback.
5. The execution result is appended to the conversation history as a tool result.
6. The model receives the result and can either call another tool or generate the final answer.

In standard usage, `ChatClient`'s `ToolCallingAdvisor` manages this loop and uses `ToolCallingManager` to resolve and execute callbacks. If working directly at the `ChatModel` level, the application must understand the Spring AI version in use and manage the loop manually when that call path does not auto-execute tools.

### 2.2. Declaring Tools with `@Tool`

When the application owns the business method and wants to declare it directly, `@Tool` is the concise approach:

~~~java
@Component
class InventoryTools {

    private final InventoryService inventoryService;

    InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "lookupInventory",
        description = "Look up the inventory quantity of a SKU at a specific warehouse."
    )
    public StockView lookupInventory(
            @ToolParam(description = "SKU code to look up") String sku,
            @ToolParam(description = "Warehouse code or name to look up") String warehouse,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing valid tenant context");
        }

        return inventoryService.lookup(tenantId, sku, warehouse);
    }
}

record StockView(
    String sku,
    String warehouse,
    int availableQuantity
) {}
~~~

Key elements:

- `@Tool` marks the method as callable as a tool. `name` defines the name the model sees; names must be unique within the tool set sent for a request.
- `description` explains what the tool does and when to use it. Vague descriptions make it harder for the model to pick the right tool.
- `@ToolParam` describes each parameter so Spring AI can generate the input schema. By default, parameters are usually treated as required; use `required = false` or supported nullable mechanisms when a parameter is genuinely optional.
- `ToolContext` is a special parameter for application data. It is not an input field for the model to fill in.
- The method still calls a normal business service. Keep business rules, data access, and authorization in the appropriate layers rather than putting all logic inside the tool class.

Example of passing the tool and context to `ChatClient`:

~~~java
String answer = chatClient.prompt()
    .user("Check SKU A-100 at the Hanoi warehouse.")
    .tools(inventoryTools)
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
~~~

`authenticatedTenantId` must come from the request's authenticated identity or server-managed security context. Never take tenant, user ID, or role from model-generated content.

### 2.3. `ToolCallback` as the Execution Contract

`@Tool` is a method-level declaration style. At the abstraction level, Spring AI uses `ToolCallback` to represent a tool that the model can request to call.

A callback binds two parts together:

- **Tool definition:** name, description, and input JSON Schema sent to the model.
- **Execution:** code invoked by the application when the matching tool call is received.

Spring AI provides common ways to create callbacks:

| Creation method | Best suited when |
|---|---|
| `@Tool` | You want to declare the tool directly on an application-owned method |
| `MethodToolCallback` | You need to build a tool from a method programmatically, such as dynamic configuration |
| `FunctionToolCallback` | You want to wrap a `Function`, `Supplier`, `Consumer`, `BiFunction`, lambda, or method reference |

Example of creating a tool from a function:

~~~java
record InventoryQuery(String sku, String warehouse) {}

String tenantId = authenticatedTenantId;
ToolCallback lookupInventory = FunctionToolCallback
    .builder("lookupInventory", (InventoryQuery query) ->
        inventoryService.lookup(tenantId, query.sku(), query.warehouse()))
    .description("Look up inventory by SKU and warehouse.")
    .inputType(InventoryQuery.class)
    .build();
~~~

In this example, `InventoryQuery` describes the input data for the function. Spring AI uses the input type to generate the schema. `tenantId` is obtained from the application's authenticated context and captured in the lambda; it does not appear in the data sent by the model. The callback still invokes `InventoryService`; it does not replace the business layer.

Choose a consistent declaration style suited to your application's structure. You can mix multiple callback styles in the same request if needed, but avoid registering duplicate tool names.

### 2.4. Designing Input Schemas

The schema is the contract between the model and the application. A good schema helps the model know what data to provide and reduces argument parsing errors.

An inventory lookup tool might have a conceptual schema like this:

~~~json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "description": "Exact SKU code to look up"
    },
    "warehouse": {
      "type": "string",
      "description": "Known warehouse code or name"
    }
  },
  "required": ["sku", "warehouse"],
  "additionalProperties": false
}
~~~

When designing a schema:

- Give the tool a specific, stable, and unique name.
- Write descriptions in business language, stating conditions for use clearly.
- Describe each field with examples or formatting rules when needed.
- Only mark a field as required when the model can infer it or the user has provided it.
- Constrain values with enums, data types, or appropriate bounds if the API supports them.
- Never include internal data such as permissions, tenant IDs, access tokens, or credentials in the schema for the model to fill in.

A schema helps the model produce requests in the right shape; it is not a security validation mechanism. The application must still validate data at the execution boundary.

## 3. Function Calling: Terminology and Implementation

Function calling is often used to describe a model's ability to return a request to invoke a function rather than generating plain text only. This term became prominent in early LLM APIs, where providers represented callable actions as functions. Many APIs now use the broader concept of tool calling.

In the Spring AI context, distinguish between two usages:

1. **Function calling in the protocol sense:** the name for the mechanism by which a model asks the application to call a function. In this sense, it is close to tool calling.
2. **`FunctionToolCallback` in the Spring AI API sense:** a specific callback class that wraps Java functional interfaces such as `Function`, `Supplier`, `Consumer`, or `BiFunction` into a tool.

Therefore, do not assume that function calling and tool calling are always two completely separate technical mechanisms. When reading a provider's documentation, check which term they use and what their request/response structure looks like. When reading Spring AI code, distinguish the general tool-calling concept from the `FunctionToolCallback` class.

A regular Java function is only called by application code. When wrapped as a tool, the application publishes its name, description, and schema to the model. The model can propose calling that function; the application remains the side that executes it.

## 4. Structured Output: Requesting Answers in a Data Structure

Structured output solves a different problem: the application wants to receive the model's output as typed data, such as a Java record, instead of free-form prose.

For example, the application wants to classify a user's request:

~~~java
record StockIntent(
    String action,
    String sku,
    String warehouse,
    Integer requestedQuantity
) {}

StockIntent intent = chatClient.prompt()
    .user("""
        Analyze the following request and extract the action,
        SKU, warehouse, and quantity if present:
        "Check SKU A-100 at the Hanoi warehouse, need 20 units."
        """)
    .call()
    .entity(StockIntent.class);
~~~

With `.entity(StockIntent.class)`, Spring AI uses the Java type to guide the model into generating structured data, then converts the response content into the corresponding object. The application can read `intent.action()` or `intent.sku()` without manually parsing strings.

Understand the limitations of this approach:

- A schema in the prompt guides the model; without provider-level constrained decoding, the model can still return malformed output.
- Successfully parsing into an object does not prove the values are valid from a business standpoint. For instance, a SKU may be a valid `String` yet not exist.
- For critical data, perform schema validation, business validation, and parse-failure handling. Spring AI offers options such as schema validation and provider-supported structured output; the level of guarantee depends on the model/provider.
- The `.entity(...)` API requires the complete response, so it is not a chunk-by-chunk streaming path.

### 4.1. How Does Structured Output Differ from a Tool Input Schema?

Both schema types may use JSON Schema, but the direction of data differs:

| Criterion | Tool input schema | Structured output schema |
|---|---|---|
| Purpose | Describe arguments for an operation the model wants to request | Describe the shape of the answer the application wants to receive |
| Data direction | Model → application/tool | Model → application |
| Meaning | "Call this tool with these arguments" | "Answer with an object containing these fields" |
| Consequence | Can trigger code and affect systems | The result itself does not execute business operations |
| Example | `lookupInventory(sku, warehouse)` | `StockIntent(action, sku, warehouse, requestedQuantity)` |

A tool result can also be JSON or a structured object. That does not turn tool calling into structured output: the deciding factor is still whether the application is handling an operation-invocation request or parsing the model's answer.

### 4.2. Can Structured Output Be Combined with Tool Calling?

Yes. One flow can use structured output to normalize the request, and then the application decides which tools to offer the model. Another flow can use tool calling to retrieve data and then ask the model for the final answer in a specific structure.

For example:

~~~text
Natural-language request
    ↓
Structured output: StockIntent
    ↓
Application validates SKU, warehouse, quantity, and permissions
    ↓
Tool calling: lookupInventory
    ↓
Tool result: StockView
    ↓
Structured output or text response
~~~

The application can decide to call services itself after receiving `StockIntent` instead of letting the model select a tool. Which approach fits better depends on whether the business decision requires flexible reasoning or must follow a fixed workflow.

## 5. Agent: Orchestrating Multiple Steps Toward a Goal

An agent is a way of organizing a system in which the LLM participates in deciding the next step based on a goal, state, and observed results. An agent typically has these components:

- **Goal:** the objective to accomplish.
- **State or context:** session information and results gathered so far.
- **Decision:** the model chooses to answer, call a tool, or continue to another step.
- **Tools:** the operations permitted by the application.
- **Observation:** the outcome of each operation.
- **Stop condition:** the termination condition, such as having an answer, exhausting the turn budget, or needing user approval.

For example, the request "check stock and prepare an order" might consist of these steps:

1. Identify the SKU, warehouse, and desired quantity.
2. Call the inventory lookup tool.
3. If out of stock, call the replacement-product lookup tool.
4. Summarize the options and ask the user for confirmation.
5. Only after valid confirmation is received, call the order-creation tool.
6. Read the order-creation result and return the order ID to the user.

A single tool call does not automatically constitute an agent. A request may use tool calling once and finish. Conversely, an agent can call multiple tools across multiple turns and adjust its plan based on the results.

### 5.1. The Agent Orchestration Loop

~~~mermaid
flowchart TD
    A["Receive goal and context"] --> B["LLM selects next step"]
    B --> C{"Need to call tool?"}
    C -->|No| D["Generate response"]
    C -->|Yes| E["Application checks permissions and limits"]
    E --> F{"Allowed to execute?"}
    F -->|No| G["Deny or request approval"]
    F -->|Yes| H["Execute tool"]
    H --> I["Record observation and update state"]
    I --> J{"Stop condition reached?"}
    J -->|No| B
    J -->|Yes| D
~~~

Spring AI provides building blocks such as `ChatClient`, tool callbacks, advisors, and conversation management mechanisms. You can combine them to build an orchestration loop. Do not assume that every application using `ChatClient` and `@Tool` is already a complete agent. An agent also needs rules for goals, state, loop limits, execution permissions, and stop conditions.

### 5.2. When Do You Need an Agent?

Use direct tool calling when a workflow has few steps, is predictable, and does not require the model to adjust its plan. Consider an agent when:

- The number of steps depends on the outcome of previous steps.
- Multiple tools exist and must be selected dynamically based on context.
- Alternative paths may be needed when one data source yields no results.
- Task state must be maintained across multiple interaction turns.

If a workflow has a fixed order and clear business rules, a standard application workflow is usually easier to control. Do not involve an LLM in decisions that business code can execute deterministically.

## 6. Application Responsibility Boundaries

This is the most critical part when bringing tool calling into a production system. Tool descriptions and schemas only tell the model how to request operations. They do not grant the model authority and do not replace backend checks.

### 6.1. Server-Side Authentication and Authorization

Every tool must be treated like a business endpoint that can be invoked with untrusted data.

- Obtain user ID, tenant ID, and roles from the authenticated principal or security context.
- Verify that the user has permission to access the exact resource before calling repositories or services.
- Enforce permissions on every execution, even if the model was given the tool description in the prompt.
- Expose only the set of tools appropriate for the current user and context.
- Separate read tools from tools that write data or create transactions.
- For high-impact operations, require user confirmation or an explicit approval step.

`ToolContext` is useful for passing server-side data such as tenant ID, user ID, or request metadata to tool methods without exposing those values in the input schema for the model. However, `ToolContext` does not authenticate data or enforce authorization automatically. The application must construct the context from trusted sources and check permissions in the execution logic.

### 6.2. Restricting the Allowed Tool Set

Never expose every tool to every request. A few principles:

- Register only the tools needed for the current task.
- Destructive or write tools should be added per request after checking permissions.
- Avoid configuring sensitive tools as default tools shared across all requests.
- If using name-based tool resolution, ensure the resolver can only return callbacks permitted in that context.
- Set call count limits, execution timeouts, and token budgets for each task.

### 6.3. Validating Arguments and Return Data

Do not assume arguments are valid merely because they conform to JSON Schema. The backend must check:

- Whether the SKU, order ID, or warehouse code exists.
- Whether quantities fall within allowed bounds.
- Whether the user has access to that record.
- Whether the current state permits the operation.
- Whether the returned data contains sensitive information unnecessary for the model.

Return only the subset of data required for the model to complete the task. Never include passwords, access tokens, payment details, or unrelated personal data in a tool result.

## 7. Error Handling and Multi-Turn Orchestration

A tool call can fail at several layers: invalid arguments, callback not found, insufficient permissions, business service rejection, downstream system timeout, or unconvertible results. The application must define consistent handling for each error category.

### 7.1. Error Classification

| Error category | Example | Appropriate handling |
|---|---|---|
| Input error | Missing SKU, negative quantity, invalid format | Reject input; ask the user to supply or fix it |
| Tool resolution error | Tool name does not exist or is not registered | Do not execute; log and return a safe error |
| Authentication/authorization error | Invalid tenant, no permission to view order | Halt operation; do not retry with different credentials |
| Business error | Insufficient stock, order already canceled | Return a structured business result for the model to explain |
| Infrastructure error | Timeout, downstream service connection drop | Retry with limits if the operation is safe; otherwise report an indeterminate status |
| Conversion error | JSON arguments or result cannot be deserialized | Log the technical error; do not treat unparsed data as valid |

Do not send stack traces, SQL queries, internal hostnames, or credentials in content visible to the model. Map technical errors to short, safe error codes and messages.

### 7.2. Retries and Idempotency

Retries are only suitable for transient errors and safely repeatable operations. Looking up inventory can usually be retried. Creating an order, deducting funds, or submitting a payment command requires an idempotency key and a status check before retrying.

In particular, a timeout does not always mean the operation did not happen. For example, an order-creation service may have persisted the order successfully while the response was lost. Calling blindly again could create two orders. In such cases, query by the idempotent request key or transaction status before deciding to proceed.

### 7.3. Orchestrating Multiple Tools

When a model requests multiple tools in a single response, the application must determine whether the operations are independent or have ordering dependencies. Do not assume execution order or parallel execution capabilities unless the framework/provider guarantees them.

- Independent queries may run in parallel if the service permits.
- Operations depending on prior results must run sequentially.
- Each tool call needs its own timeout and resource limits.
- Agents need a loop cap and clear stop conditions.
- When approval is required, pause before the sensitive operation and persist the pending-confirmation state; do not let the model interpret an ambiguous reply as consent.

## 8. Integration Testing Tool Calling

Tests must prove both the data contract and execution behavior. Checking merely that the model returns a paragraph mentioning a tool name is not enough.

### 8.1. Unit Tests for Business Logic

Test `InventoryService` independently of the LLM:

- Returns accurate inventory by tenant, SKU, and warehouse.
- Prevents access to another tenant's data.
- Handles non-existent SKUs.
- Handles invalid warehouses and out-of-bounds quantities.

Core business rules must be tested at the service layer so they hold whether invoked from an LLM tool, a REST API, or another flow.

### 8.2. Testing Tool Methods and Schemas

Test methods annotated with `@Tool` or callbacks:

- Tool name and description accurately match the intended purpose.
- Schema includes all expected fields and data types.
- Required and optional fields are declared properly.
- `ToolContext` does not appear as an argument the model must supply.
- Missing or invalid context data cannot bypass permission checks.
- Returned results do not leak sensitive fields.

### 8.3. Integration Tests for the Tool-Calling Loop

Use a mock `ChatModel` or a test model with deterministic responses to test the entire flow:

1. The application sends the prompt and tool definitions.
2. The model returns a tool call with the specified name and arguments.
3. The matching callback is invoked exactly once.
4. The tool result is fed back into the conversation history.
5. The model receives the tool result and produces the final answer.
6. No tool is executed if the request is denied during authorization checks.

Also test cases where the model answers directly without tools, calls a non-existent tool, sends malformed arguments, a tool times out, and a tool returns a business error. Deterministic responses keep tests reliable without depending on whether an LLM picks the exact phrasing on every run.

### 8.4. Safety and Side-Effect Tests

For tools that write data or perform external actions, test these scenarios:

- Unauthorized users cannot invoke the tool, even when prompted to do so.
- The model cannot supply its own tenant ID or user ID to access other data.
- Operations requiring confirmation do not run before valid confirmation is received.
- Retries do not create duplicate records or transactions.
- Logs and tool results contain no secrets.
- Agents stop when exceeding configured loop counts, durations, or budgets.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "The model called the tool, so the business logic ran." | The model only returns a request; the application or framework executes the callback. |
| "Function calling and tool calling are always different." | Function calling is often a historical term or a way of referring to a tool form; in Spring AI, `FunctionToolCallback` is a specific implementation type. |
| "Structured output is tool calling because both use JSON." | Structured output shapes the answer; tool calling asks the application to perform an operation. |
| "Having `@Tool` means you have an agent." | `@Tool` only declares a tool; an agent also requires a goal, state, orchestration loop, and stop conditions. |
| "A valid schema means the request is safe." | Schemas only control data shape; validation and authorization must be enforced by the backend. |
| "`ToolContext` automatically guarantees access control." | `ToolContext` only transports internal data; the application must still verify its origin and enforce permissions. |
| "You can retry every tool call on timeout." | Retrying write operations can cause duplicate side effects; idempotency and status checks are required. |

## 10. Choosing a Mechanism for a Request

You can use the following questions to select the right component:

1. Does the application just need a response with well-defined data fields? Use structured output.
2. Does the model need to pick and request an operation exposed by the application? Use tool calling.
3. Do you already have a Java function and want to expose it as a tool? Consider `FunctionToolCallback`.
4. Does the workflow have multiple result-dependent steps where the model must decide the next step? Consider an agent.
5. Does the workflow have a fixed sequence and clear rules? Use a standard workflow/service; involve the LLM only in steps that truly require language understanding or unstructured data handling.

In real systems, multiple mechanisms are often combined: structured output to normalize inputs, tool calling to access business logic, and an agent to orchestrate when the workflow needs adaptation. Execution authority, data validation, resource limits, and error control always stay with the application.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring `@Tool`, `ToolCallback`, `MethodToolCallback`, `FunctionToolCallback`, input schemas, `ToolContext`, and the execution loop.
- [Spring AI — Structured Output](https://docs.spring.io/spring-ai/reference/api/structured-output.html): converting model responses to Java types, schema validation, and provider-native structured output.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring `ChatClient`, providing tools, and customizing the orchestration loop.

Specific APIs may change across Spring AI versions and model providers. When implementing, verify against the documentation for the exact version in use, especially regarding callback registration, automatic tool orchestration, and provider-native structured output mechanisms.
