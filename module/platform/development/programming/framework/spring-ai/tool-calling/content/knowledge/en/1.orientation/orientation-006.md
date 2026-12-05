# When to Use Tools vs. Calling Business Services Directly

In an application using Spring AI, a language model can propose calling a tool to fetch data or perform an operation. That does not mean every user request must go through a tool. For some tasks, the application already knows exactly what to do and can call the business service directly; for other tasks, the model is needed to understand intent, select the appropriate capability, or decide the order of multiple steps. Choosing the right path makes the system easier to control, faster, more cost-effective, and safer.

This lesson situates tool calling within a Spring AI Tool Calling application architecture. The focus is on the boundaries between the model, orchestration layer, callbacks, and business services; how to decide when to let the model request a tool call; and what controls the application must maintain when handling data, access permissions, errors, and multi-turn calls.

## After This Lesson, You Will Be Able To

- Distinguish a business service call decided by application code from a tool call proposed by a model.
- Choose the appropriate execution path based on workflow determinism, reasoning needs, sensitivity, and cost.
- Explain the roles of @Tool, ToolCallback, input schemas, and ToolContext in Spring AI.
- Design a hybrid flow: the model helps understand intent and choose tools, while the application validates, authorizes, and executes business logic.
- Identify risks when handling multi-turn tool calls, data-writing operations, and downstream service errors.

## Two Ways an Application Uses a Business Service

Suppose the system has an order status lookup service. That service can be called in two ways.

**Direct call from application code:** An endpoint receives a structured request, the application already knows which order to look up, and it calls the corresponding service. For example, a user opens the order detail page and clicks the "Refresh Status" button. The controller or application service calls OrderQueryService with the order ID and authenticated identity. There is no need for a language model to pick a tool.

**Call via tool calling:** A user asks in natural language: "Has my latest order been delivered yet?". The application forwards the question and allowed tools to the model. The model determines that an order lookup is needed and generates a tool-call request with appropriate parameters. The application receives that request, validates it, and invokes the callback; the callback delegates to OrderQueryService. The result is sent back to the model so it can phrase the answer.

The key difference lies in **who decides which capability to invoke and with what parameters**. When application code already knows the exact next step, calling directly is usually simpler. When natural-language interpretation or selection across multiple capabilities is needed, tool calling lets the model assist with the selection step.

Tool calling does not grant direct execution authority to the model. The model only emits a structured request. The application remains responsible for locating a valid callback, checking inputs, authenticating and authorizing permissions, calling the service, and processing the result.

## Seeing the Architecture Boundaries Clearly

A typical tool-calling flow includes the following components:

~~~mermaid
flowchart TD
    U[User] --> A[Application and Orchestration Layer]
    A -->|Deterministic workflow| S[Business Service]
    A -->|Needs interpretation or selection| M[Language Model]
    M -->|Tool call request and arguments| A
    A --> V[Validate schema, permissions, and policies]
    V --> C[ToolCallback]
    C --> S
    S --> C
    C -->|Tool result| A
    A -->|Result and conversation history| M
    M -->|Answer or next tool request| A
    A --> U
~~~

The components have distinct responsibilities:

- **The language model** interprets the request, chooses a tool from the provided list, generates arguments matching the schema, and may use results to decide the next step. The model is not where business rules are enforced.
- **The application and orchestration layer** decide which tools are provided in the session, receive tool-call requests, enforce policies, manage conversation history, limit loop rounds, and send results back to the model.
- **ToolCallback** is the execution point the application registers for the model to use. The callback turns a tool request into an in-application call. It can be created from an annotated method or built custom.
- **The business service** holds business rules, checks preconditions, accesses data stores, and performs state changes. Controllers, background jobs, and tool adapters can all call this same service.
- **Identity and access permissions** are determined on the application side. Usernames, tenants, roles, or data scopes must not be trusted simply because the model placed them in arguments.

Separating layers this way ensures a rule like "customers may only view orders belonging to their own account" is enforced consistently whether a request arrives from a web UI, an API, or an AI assistant.

## When Should You Call a Business Service Directly?

Calling directly is the right choice when the application already knows the operation to perform and does not need model reasoning to pick a tool.

**Workflows with fixed steps.** A user clicks a button to download an invoice, and the system knows to call InvoiceService. A user confirms payment on a checkout screen, and the backend knows to run the designed payment workflow. Putting a model in the middle of a fixed sequence increases latency and adds another point where wrong answers can occur.

**Inputs are already cleanly structured.** A REST endpoint receiving orderId, a queue command containing customerId, or a scheduled task with complete data usually needs no natural-language interpretation. The application should validate the data and call the corresponding service.

**Results must be deterministic and verifiable.** Calculating taxes, checking limits, applying pricing policies, computing shipping fees from a rate table, or checking transaction status are operations the business service must execute under explicit rules. The model can explain results, but it should never replace authoritative algorithms or data sources.

**Sensitive or high-impact operations.** Deleting accounts, transferring funds, issuing refunds, changing permissions, confirming orders, or issuing official documents require explicit verification and approval workflows. If the application already has a confirmation button or dedicated workflow, calling directly after confirmation is usually easier to control. If you still allow an assistant to initiate the action, the application must enforce confirmation and server-side permission checks before executing.

**Latency, throughput, or cost is a priority.** Every model round-trip incurs cost and latency. A simple, frequently invoked task runs far more efficiently when the backend calls the service directly. Tool calling should be added only when intent understanding or orchestration benefits are genuinely needed.

**Background tasks or machine-to-machine integrations.** Data synchronization, event processing, condition-based notifications, and periodic jobs should normally run through standard application flows. There is no need to put a model in a workflow whose conditions and actions are already fully defined.

## When Should You Let the Model Request a Tool Call?

Tool calling fits when the model's language understanding or context-based selection helps the application handle the request better.

**Users express requests in natural language.** A user might say "Find my orders that are arriving late" instead of supplying an exact filter. The model can interpret the intent, identify the order lookup tool, and pass appropriate criteria matching the schema. The application still needs to validate those criteria before querying.

**Multiple valid capabilities exist and context-based selection is needed.** An internal assistant might have tools to search documents, view calendars, check request statuses, and draft messages. From the question, the model selects the appropriate capability. That is the value of tool calling: selection is made based on the meaning of the question rather than writing an if/else branch for every phrasing.

**Information needs to be gathered before acting.** If a user says "Schedule a meeting with the team next week," the model can recognize that it needs to check availability first and then ask about duration or attendees. If a required parameter is still missing, the model should ask the user or the application should request more details; it must not fabricate values.

**Multiple tools need to be coordinated in a flexible order.** A question may require looking up a record, fetching related data, and then synthesizing an answer. The model can propose the next tool based on the result just received. The application must control round count, duration, and permissions for each tool.

**Structured results need to be turned into an easy-to-read response.** A tool returns status data or a list of records; the model can summarize, explain, and answer follow-up questions in conversation. The data source and calculations still come from services, while the model handles communication.

Tool calling is especially useful for read operations with clear permission boundaries, such as looking up order statuses, searching authorized documents, or checking calendar availability. For write operations, add controls such as confirmation, duplicate-execution prevention, and current-state checks.

## Which Approach to Choose? A Decision Table

| Scenario | Typically suitable approach | Reason |
|---|---|---|
| User clicks "Download Invoice" on an order page | Direct call | Application already knows the action and target |
| API receives a valid order ID for lookup | Direct call | Structured input, no model selection needed |
| User asks "Where is my latest order?" | Tool calling | Needs intent interpretation and lookup tool selection |
| Assistant has multiple data sources and must pick based on question | Tool calling | Model can select the right capability |
| Fee calculation based on fixed pricing tables and rules | Direct call | Calculation must produce consistent results |
| Assistant needs to look up data and explain it to the user | Combined | Service supplies data; model presents it |
| Issuing a refund or deleting data | Workflow with confirmation and server checks | Requires permissions, preconditions, and audit trail |
| Nightly synchronization job | Direct call | Schedule and actions are predetermined |

You can use the following questions to make the decision:

1. Does the application already know the exact service and parameters to call? If yes, prefer calling directly.
2. Do you need to understand a natural-language request or choose among multiple tools? If yes, tool calling may be appropriate.
3. If the model picks the wrong tool or generates wrong parameters, what are the consequences? The greater the consequences, the stricter the capability limits, confirmation, and server-side checks must be.
4. Does the operation mutate data or make external commitments? If yes, apply a safe data-writing workflow.
5. Do the benefits of the model outweigh the cost, latency, and operational complexity? If not, calling directly is enough.

## Combining Both Approaches in Spring AI

In many applications, the best option is to let the model handle the parts requiring natural language while the application retains decision-making and business execution authority. Think of this as a hybrid flow:

1. The application authenticates the user and resolves the session context.
2. The application gives the model only the tools appropriate for the current session and purpose.
3. The model selects a tool and generates arguments conforming to the schema.
4. The application validates arguments, access permissions, policies, and current state.
5. The callback calls the existing business service.
6. The application sends the tool result back to the model to produce the response or decide the next step.

In Spring AI, common components play the following roles:

- **@Tool** marks a method that the model can request to invoke. The tool description helps the model understand its purpose and conditions for use.
- **@ToolParam** describes an input parameter, helping the schema clearly express the name, meaning, and requirements of each value.
- **ToolCallback** represents the execution capability of a tool. A callback has a name, description, input schema, and execution logic. Spring AI can generate callbacks from annotated methods; the application can also build custom callbacks.
- **ToolContext** carries context data from the application to tool execution time, such as authenticated user ID, tenant, locale, or trace ID. This data is supplied by the application separately from model-generated arguments. Do not use ToolContext as a storage bin for unnecessary secrets.
- **The business service** continues to hold business logic and access rules. Tool methods should be thin adapters that forward requests to the appropriate service.

The example below illustrates a read-only tool for order status. This shows the design shape; how the tool object or ToolCallback is registered with ChatClient depends on the Spring AI version and application configuration.

~~~java
@Component
class OrderTools {

    private final OrderQueryService orderQueryService;

    OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order that the current customer is allowed to view")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String customerId = (String) toolContext.getContext().get("customerId");

        return orderQueryService.getStatusForCustomer(orderId, customerId);
    }
}
~~~

In this example, the model only provides orderId. customerId comes from the context set by the application after authentication. The getStatusForCustomer service must continue enforcing order ownership; do not rely solely on the tool description or assume the model will always send the right customer ID.

The same service can be called directly from an endpoint:

~~~java
@GetMapping("/orders/{orderId}/status")
OrderStatus getStatus(
        @PathVariable String orderId,
        @AuthenticationPrincipal AppPrincipal principal) {

    return orderQueryService.getStatusForCustomer(
            orderId,
            principal.customerId()
    );
}
~~~

Both call paths share the same business service. As a result, access rules and status retrieval logic are not duplicated inside the tool adapter. When business rules change, the application only needs to update the service and its related tests.

### Designing Schemas So the Model Chooses Accurately

The schema is the contract between the model and the application. A good schema should make clear:

- A tool name describing a concrete action, such as getOrderStatus rather than handleOrder.
- A tool description clearly stating what the tool does, what data is required, and important limitations.
- Easy-to-understand parameter names and descriptions; data types, required fields, enums, length limits, and formats declared clearly whenever possible.
- Parameters containing only data the model needs to decide. Do not ask the model to send passwords, access tokens, roles, trusted tenants, or internal identifiers used for authorization.
- Structured return values containing only the data needed for the next step. Never return full entities or unrelated personal data.

If the model cannot determine a required parameter, the application can instruct the model to ask the user. Do not supply a dangerous default value just so the call can proceed.

### Using ToolContext Properly

ToolContext is useful when a callback needs application-determined information that the model should not decide itself. For example:

- customerId or tenantId obtained from the authenticated principal;
- locale or time zone taken from the user profile or session settings;
- correlation ID to link logs across a request;
- data scope or policy metadata computed by the server.

The application must build this context from trusted sources. If a value comes from a user utterance or model-generated argument, treat it as untrusted input and validate it normally. ToolContext does not grant permissions by itself; the business service must still enforce authorization.

## Orchestrating Multi-Turn Tool Calls

A tool-call request may be only the first step. After receiving the result, the model may request a second tool or generate the final answer. Therefore, the application must manage an orchestration loop rather than assuming each question produces exactly one callback.

A processing loop typically proceeds as follows:

1. The application sends the question, necessary history, and list of allowed tools to the model.
2. The model returns the final answer or one or more tool-call requests.
3. The application checks tool names, schemas, call counts, permissions, and policies.
4. The application executes permitted callbacks and collects results.
5. The application appends results to history in tool-result format and calls the model again.
6. The loop terminates when the model answers, hits a limit, or encounters an error requiring termination.

The application must establish upfront limits on loop count, total duration, number of executed tools, and result size. For independent read-only tools, parallel execution may be considered if the framework and business logic permit. For interdependent steps or steps that mutate state, execute sequentially and verify state between steps.

Never let the model run an unbounded loop. If a limit is reached, the application stops orchestration and returns an appropriate message. If a tool fails, the application decides whether to retry or halt; do not blindly resend every operation.

## Access Control and Execution Safety

Every argument generated by the model must be treated as untrusted input. The model can misread the question, pick the wrong tool, omit parameters, or produce a value that is syntactically valid but invalid under business rules.

**Authenticate at the application layer.** User identity must come from the application's authentication mechanism. Never let the model declare which user it is or what role it holds.

**Authorize at the service layer.** Every execution must verify whether the current user is allowed to access the resource or perform the action. For multi-tenant data, queries must be scoped to the authenticated tenant. Hiding a tool from the model's list does not replace backend permission checks.

**Restrict provided tools.** Register only the tools needed for the current task. An order lookup assistant does not need access to user-administration or refund tools. The narrower the tool scope, the smaller the blast radius of a wrong selection.

**Separate read and write operations.** Use distinct names, descriptions, and permissions for read tools versus state-changing tools. For high-impact actions, require explicit user confirmation and re-check preconditions on the server immediately before execution.

**Prevent duplicate execution.** A conversation turn may be resent due to timeouts or retries. For write operations, use an idempotency key or duplicate-command detection. Never allow a repeated tool-call request to accidentally create two orders or process two refunds.

**Minimize returned data.** Include only the fields needed by the model in tool results. Avoid putting tokens, credentials, personal data, or unrelated internal details into conversation history.

**Maintain audit trails.** Record the requesting user or session, tool name, timestamp, outcome, execution duration, and correlation ID. Avoid logging full sensitive parameters or personal data.

## Error Handling in Tool Calling

Distinguish between input errors, permission errors, business errors, and infrastructure errors because each requires a different response.

| Error category | Example | Handling |
|---|---|---|
| Invalid input | Missing orderId, malformed format | Reject execution and ask to provide or fix the data |
| Unauthorized | User tries to view another account's order | Deny per policy without disclosing data |
| Not found | Order ID does not exist or is invisible to the user | Return a safe result, avoiding confirming existence of restricted data |
| Business conflict | Order already shipped so it cannot be canceled | Return a clear business reason for the model to explain |
| Downstream service error | Shipping system unresponsive | Halt or retry with limits if the operation is safe |
| Timeout or model error | No follow-up response received | Terminate cleanly, keeping correlation ID for tracing |

Never send stack traces, SQL queries, credentials, or infrastructure details to the model or user. Return stable error codes and safe messages so the orchestration layer can decide whether to ask again, try another tool, or report that the request cannot be completed.

Retry automatically only when you know the operation is safely repeatable or protected by idempotency. For write operations, check the status of the previous attempt before resending.

## Example: Order Support Assistant

Consider these three requests:

**"What is the status of order 8472?"**

If this is asked in the assistant UI, the model can pick getOrderStatus and extract ID 8472. The callback uses the identity in ToolContext to call the lookup service. If the user is on the detail page for order 8472 and clicks refresh, the endpoint can call the exact same service directly.

**"Find my late orders and explain which ones need attention."**

This is a great fit for tool calling. The model can choose a conditional order-search tool, receive a user-scoped list, and summarize it. The rules defining "late delivery" should be computed in the service using shipping data and defined policies; the model can explain the results.

**"Cancel order 8472 for me."**

This natural-language request must not be treated as sufficient for immediate execution. The assistant can look up cancelability and present the impact. The application asks the user for confirmation. After confirmation, the backend re-checks permissions and order status, then calls the cancellation service with duplicate-execution protection. The model can help orchestrate the dialogue, but the authority to allow cancellation belongs to the application and business service.

## Testing the Design

Tests must verify both business logic and the path through tool calling:

- **Business service tests:** state rules, ownership, cancellation conditions, fee calculations, and edge cases must work when called directly.
- **Callback tests:** name, description, schema, parameter mapping, and return values match the contract.
- **Context tests:** ToolContext contains the exact identity and tenant set by the application; the callback does not take permissions from model-generated arguments.
- **Authorization tests:** users cannot view or modify others' data by asking the model to swap identifiers.
- **Orchestration tests:** the model requests one tool, multiple tools, follow-up tools based on results, or answers directly without calling tools.
- **Input and error tests:** missing parameters, wrong types, disallowed tool names, timeouts, service errors, and empty results are all handled safely.
- **Write-operation tests:** confirmation, state changes between check and execution, retries, and idempotency.
- **Limit tests:** loop rounds, total duration, and result sizes do not exceed policy.

Beyond automated tests, evaluate different phrasings of the same intent to see whether the model selects the right tool and produces complete parameters. Evaluating model selection does not replace testing permissions and business rules.

## Common Mistakes

- **Turning every service method into a tool.** Large tool lists with overlapping descriptions make selection harder for the model and widen the attack surface. Expose only the capabilities truly needed by the assistant.
- **Putting business logic inside @Tool methods.** This splits logic away from API and job flows, making it harder to reuse and test. Keep tool adapters calling business services.
- **Trusting permission parameters sent by the model.** customerId, tenantId, or role from the model do not prove identity. Obtain them from authenticated server context.
- **Using the model in place of deterministic calculations.** Do not let the model calculate money, decide permissions, or guess transaction statuses when the backend has standard rules and authoritative data.
- **Allowing write operations without confirmation or deduplication.** A natural-language reply is not proof that a user confirmed an irreversible action.
- **Assuming only a single tool call will happen.** The model may request multiple steps; the application must bound and orchestrate the loop.
- **Returning too much data to the model.** Tool results should be small, structured, and contain only the necessary data.

## Design Takeaways

Call services directly when the workflow and action are already explicit in application code. Use tool calling when the model needs to understand natural-language requests, choose among capabilities, or orchestrate next steps. In both cases, business services remain the place where rules execute; the application always retains responsibility for authentication, authorization, input validation, error handling, and impact control.

A good Spring AI Tool Calling integration is not measured by how many tools are exposed. It is defined by each tool having a clear purpose, an understandable schema, least-privilege permissions, a thin callback, and a testable execution path.
