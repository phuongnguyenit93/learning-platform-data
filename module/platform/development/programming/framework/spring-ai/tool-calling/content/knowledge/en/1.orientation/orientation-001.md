# What Is Tool Calling and What Problems Does It Solve

A large language model (LLM) can understand questions, reason over context, and generate natural-language responses. However, the model itself does not know the latest state in an application's database, cannot perform calculations using business services on its own, and does not have direct access to internal systems. If you only ask the model to answer from what it learned during training or from the prompt, the application hits a limit whenever a question requires changing data or a real action.

**Tool calling** is the mechanism by which the model proposes using a function that the application has exposed. The model selects an appropriate tool and generates structured arguments; the application receives that request, validates it, and executes the function using its own code. The result is sent back to the model so it can explain the outcome or combine it with subsequent steps before answering the user.

Within Spring AI, tool calling bridges the model's language understanding with the application's Java services and business logic. Mechanisms such as `@Tool`, `ToolCallback`, input schemas, and `ToolContext` support declaring tools, describing input data, integrating execution, and passing necessary context. They do not replace the application's business layer or authorization mechanisms.

## Why Isn't Prompting Alone Enough?

A good prompt can guide how the model answers, but it does not by itself grant the ability to access data or perform operations. There are several common categories of problems:

- **Data that changes over time:** order statuses, account balances, inventory, appointments, or processing progress can change after the model was trained. The model cannot reliably infer current values solely from learned knowledge.
- **Information residing in private systems:** customer data, records, contracts, and internal workflows usually exist only in APIs or databases controlled by the application.
- **Calculations or lookups requiring deterministic results:** calculating fees, checking eligibility, finding available slots, or aggregating metrics should be performed by authoritative code and data.
- **Actions that create changes in the system:** booking an appointment, creating a support ticket, or updating a status are actions with real side effects. A text response from the model cannot replace calling a business service and confirming the result.

You could put all the data into the prompt for the model to read, but that approach does not work when the data is large, changes continuously, must be scoped per user, or requires recording a transaction. Tool calling lets the application expose only the necessary operations and execute them at the moment they are needed.

## How Does Tool Calling Work?

Tool calling is a round-trip exchange between the application, the model, and the tool. The model does not execute Java code directly. It returns a tool-call request in a structured format supported by the model's protocol; the application is responsible for handling that request.

A typical flow consists of these steps:

1. **The application declares the allowed tools.** Each tool has a name, a description of its purpose, and a schema describing its input parameters. The schema helps the model know what the tool does and what data to supply.
2. **The application sends the question along with the tool definitions to the model.** The prompt provides conversational context; the tool list informs the model which capabilities the application is making available.
3. **The model decides how to respond.** The model can answer directly if no tool is needed, or request to call one or more tools with the corresponding arguments.
4. **The application validates and executes.** The application checks whether the tool is in the allowlist, validates the data, verifies the caller's permissions, and invokes the corresponding business code.
5. **The application sends the result back to the model.** The execution result is correlated with the original tool-call request so the model can use it in the proper context.
6. **The model continues or completes the response.** The model may interpret the result, request another tool if needed, or generate the final answer. The application orchestrates the loop and limits the number of execution steps.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Spring Application
    participant M as Language Model
    participant T as Tool / Business Service
    U->>A: Ask question
    A->>M: Prompt + tool definitions
    M-->>A: Tool call request + arguments
    Note over A: Check schema, allowlist, and permissions
    A->>T: Invoke business function
    T-->>A: Execution result
    A->>M: Tool result
    M-->>A: Final answer (or next tool request)
    A-->>U: Response
```

The key point of this flow is that **execution authority always remains with the application**. The model only proposes the tool and parameters. The application can reject the request, ask for additional confirmation, limit the number of calls, or return an appropriate business error.

## What Types of Problems Does Tool Calling Solve?

Tool calling is especially useful when an answer needs to combine natural language with an existing capability in the system:

| Need | What the tool can do | Role of the model |
|---|---|---|
| Look up latest data | Read order status, inventory, or appointments from an API | Understand the request, select the tool, and interpret the result |
| Rule-based calculations | Call a service to calculate fees, taxes, discounts, or eligibility | Gather parameters and present the result |
| Search within the system | Call an API to search records, invoices, or support tickets with filters | Translate natural-language questions into search parameters |
| Execute a workflow | Book an appointment, open a support ticket, or submit a business request | Identify intent, collect missing information, and report the outcome |
| Multi-step coordination | Look up information and use the result to call the next service | Orchestrate the conversation and decide the next step within the granted tools |

For example, a user asks: "Where is order DH-2048?". The model recognizes that current data is needed and selects the order lookup tool. The application verifies that the user has permission to view that order, calls `OrderService`, and sends the returned status to the model. The model can then phrase it as: "The order is out for delivery and expected to arrive today," based on the real result provided by the service.

If the user follows up with a request to change the shipping address, that is a data-writing action. The application must check the address-change policy, order status, and user permissions, and may require confirmation before executing. The model proposing a tool call does not mean the action has been approved.

## Tool Calling in Spring AI

Spring AI provides components for Java applications to describe and connect tools with models. The core concepts can be understood as follows:

- **`@Tool`:** marks a Java method as a tool that can be exposed to the model. The annotation's description helps the model understand the method's purpose and when to use it.
- **`@ToolParam`:** describes a method parameter, such as the meaning of an order ID or the bounds of a filter. Parameter metadata helps shape the schema that the model uses to generate arguments.
- **Input schema:** a structured representation of parameter names, types, and descriptions. Schemas reduce ambiguity when converting natural-language requests into input data, though the application must still validate data at execution time.
- **`ToolCallback`:** an abstraction representing a callable tool. It connects the tool definition with its execution logic, allowing the application to register and invoke tools through a uniform interface.
- **`ToolContext`:** carries application-supplied context during execution, such as a request correlation ID, tenant information, or authenticated identity data. This context is for the application side; it should not be treated as model-verified data or an automatic authorization mechanism.

The minimal example below illustrates how to declare a lookup tool. `OrderService` is a business service managed by the application:

```java
import org.springframework.stereotype.Component;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up the current status of an order.")
    public OrderStatus lookupOrder(
            @ToolParam(description = "The order ID to look up") String orderId) {
        return orderService.findStatus(orderId);
    }
}
```

When configuring `ChatClient`, the application can provide the tool bean for the corresponding call:

```java
String answer = chatClient.prompt()
        .user("What is the status of order DH-2048?")
        .tools(orderTools)
        .call()
        .content();
```

In this example, the annotations provide metadata for Spring AI to build the tool definition; `.tools(orderTools)` brings the tool into the scope of the chat call. When the model requests a call to `lookupOrder`, Spring AI's tool-calling integration connects the request to the Java method, receives the result, and continues the exchange with the model. `OrderService` remains the place that holds business rules and data access.

This is an illustrative example of the modern Spring AI-style API. When implementing, verify the exact packages and method signatures against the Spring AI version used in your project, and configure a model/provider that supports tool calling.

## Distinguishing Tool Calling from RAG and Standard Responses

All three approaches can coexist in an AI application, but they serve different goals:

| Approach | Primary goal | Suitable example |
|---|---|---|
| Prompting and model knowledge | Answer from existing conversation context and model knowledge | Explaining a common concept |
| RAG (Retrieval-Augmented Generation) | Retrieve relevant document passages and place them in context for the model to synthesize | Asking about rules in a user manual |
| Tool calling | Ask the application to execute a function or structured system query | Checking order status or creating a support ticket |

The boundary is not always absolute. A tool can perform a document search query, and a RAG pipeline can be encapsulated behind a tool. Choose based on the nature of the task: if you need to fetch knowledge passages to read, use retrieval; if you need to invoke an operation or service with a defined input/output contract, tool calling is the natural choice.

## Application Responsibilities and Safety Principles

Tool calling opens a path from conversation to real systems. Therefore, the application must treat requests generated by the model as untrusted input and apply the standard controls of a business API.

1. **Expose only the necessary tools.** Each tool should have a narrow purpose with a clear name and description. Never expose a generic tool that can run arbitrary SQL statements, shell commands, or model-generated URLs.
2. **Authenticate and authorize on the server side.** Obtain the user's identity from the authenticated session or security context. Never use a `userId`, `tenantId`, or role filled in by the model as proof of access rights. Check permissions for each resource and each action.
3. **Validate all arguments.** Schemas help the model produce data in the right shape, but they do not guarantee valid values. Check format, bounds, current state, and business invariants before calling services.
4. **Manage state-changing actions.** Separate read and write tools when appropriate. For sensitive or hard-to-reverse operations, require explicit user confirmation and re-check preconditions immediately before execution.
5. **Bound execution.** Configure timeouts, quotas, loop iteration limits, and the number of tools available per request. For operations that may be retried, consider an idempotency key to avoid creating duplicate transactions.
6. **Handle errors safely.** Distinguish between authentication errors, authorization errors, missing data, state conflicts, and external dependency failures. Return only the information the model needs to explain the issue; do not include stack traces, secrets, or sensitive internal data in the result.
7. **Log and monitor.** Record the requester, tool name, timestamp, correlation ID, outcome, and denial decisions according to the system's data policy. Avoid logging tokens, credentials, or unnecessary personal data.
8. **Limit returned data.** Tools should return only the fields needed for the answer. The model does not need to receive an entire entity or database record if only the status and update time are required.

`ToolContext` can help pass trusted context from the application to the tool, but it does not verify identity itself, does not replace Spring Security, and does not grant permissions automatically. Tools must use the context set by the application and still enforce authorization checks before accessing resources.

## Limitations to Understand Properly

Tool calling does not guarantee that the model will always choose the right tool or always produce accurate arguments. The model may choose the wrong tool, omit a parameter, misinterpret an ambiguous request, or propose an inappropriate action. Providers can also differ in support level, tool-call representation, and multi-tool calling capabilities.

Therefore, the application needs handling paths for when there is no tool call, when arguments are invalid, when a tool fails, and when the result is insufficient to answer. For ambiguous requests, the model should ask the user for clarification or the application should request additional information before executing. Never infer that an action succeeded merely because the model claims it succeeded; only the execution result from the business system confirms that.

## When Should You Use Tool Calling?

Consider tool calling when an answer depends on current data, a calculation with clear rules, an internal API, or an action that must be executed. The best-suited tools are usually small business functions with well-defined inputs and outputs, verifiable permissions, and observable results.

If a question only requires explaining general knowledge, a standard model call is usually enough. If you need to synthesize content from documents, retrieval/RAG may be a better fit. If you need to change state in the system, tool calling can serve as the bridge, while the authorization and execution decisions remain with the application.

Mastering this boundary lays the foundation for learning the next parts of the `SPRING_AI_TOOL_CALLING` module: declaring tools with `@Tool`, using `ToolCallback`, designing input schemas, passing context with `ToolContext`, orchestrating multi-turn calls, enforcing authorization, handling errors, and writing integration tests with safe business services.
