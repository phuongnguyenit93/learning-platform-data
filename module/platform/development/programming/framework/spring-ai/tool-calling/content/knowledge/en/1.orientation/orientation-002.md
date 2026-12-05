# Orientation

## Distinguishing Between Answering from Model Knowledge and Accessing Live Data

The `SPRING_AI_TOOL_CALLING` module teaches how to let a language model ask an application to invoke tools through Spring AI. This topic starts with a foundational question: when a user asks a question, is the model answering based on what it learned during training, or has the application queried an external data source to fetch fresh information?

Both approaches can produce answers that look similar, yet their data sources, reliability, execution flows, and security responsibilities are completely different. Understanding the distinction helps you pick the right solution and avoid letting the model guess data that ought to be verified from a business system.

### 1. Answering from the Model's Learned Knowledge

A language model is trained on a large dataset. During training, the model learns language patterns, concepts, relationships, and ways to solve many kinds of questions. When it receives a prompt, the model predicts an appropriate output sequence based on what it has learned and the content currently in the conversation context.

For example, a user asks:

- "What is Dependency Injection?"
- "Explain the difference between `List` and `Set` in Java."
- "Why do we need transactions when updating multiple tables?"

These are general knowledge questions. The model can usually explain them directly without querying a database or calling an external service.

Model knowledge has several important limitations:

- **It is not synonymous with current data.** The model does not know that an order was just updated, a product price just changed, or a meeting was just canceled.
- **It is not a database that can be queried accurately.** The model may roughly recall a number, version name, or rule, but it cannot guarantee returning the exact record.
- **It can produce plausible-sounding information with no basis.** This phenomenon is commonly called hallucination. When data is missing, the model can still generate a fluent response.
- **It does not inherently have access to the application's systems.** Knowing how to call an API or write SQL does not mean the model is connected to that API or database.

Therefore, model knowledge is suited for explanations, summaries, suggestions, drafting text, and questions that do not depend on the latest state of a specific system. For data that can change or requires business accuracy, simply telling the model "answer accurately" is not enough.

### 2. Answering with Live Data

Live data comes from a source that the application can access at request-processing time, such as:

- A database of orders, customers, products, or transactions.
- A REST API, internal service, or partner system.
- Inventory, payment, shipping, or scheduling systems.
- The system clock, files, search engines, or document repositories.

To answer based on these sources, the application must perform a data read and pass the result into the AI processing flow. The model cannot deduce the current state from its training knowledge.

For example, for the question "What is the current status of order `ORD-2026-001`?", the system needs to query the order service. The returned data might include the order ID, status, update timestamp, and shipping details. The model can then interpret those fields into an easy-to-understand answer for the user.

"Live data" does not automatically mean "strictly real-time data" either. A data source may use caches, replicas, delayed synchronization, or contain records that have not yet been updated. The application must understand the characteristics of the source, retrieval timestamp, time zone, and units of measurement before presenting the result.

### 3. Comparing Ways to Bring Data into Responses

There are several ways to combine external data with a model. They can work together, but they solve different problems.

| Approach | Where does the data come from? | Who decides at retrieval time? | Best suited when |
| --- | --- | --- | --- |
| Model knowledge | Patterns and information the model learned | No external source retrieval during the turn | Explaining concepts, writing content, general reasoning |
| Injecting data into the prompt | The application reads data before calling the model | The application | A business flow always needs a predetermined dataset |
| RAG | A document retriever, usually keyword search or a vector store | The application's retrieval pipeline | Q&A over documents, policies, manuals, or knowledge bases |
| Tool calling | Functions, services, or APIs exposed by the application as tools | The model proposes the tool and parameters; the application executes | Context-dependent selective queries or executing business operations |

**Injecting data into the prompt** means the application calls a repository or API itself and inserts the result into the prompt. The model only receives the data the application provides; it does not choose or execute that query.

**RAG (Retrieval-Augmented Generation)** typically finds document passages relevant to the question and places them in context for the model to synthesize an answer. RAG is especially useful when the data consists of semi-structured or unstructured documents. RAG does not by itself modify state in business systems.

**Tool calling** allows the model to ask the application to run an exposed operation. A tool can read data, search, compute, or perform an action. A tool can also invoke a RAG pipeline; thus, RAG and tool calling can be combined rather than treated as mutually exclusive.

### 4. How Does Tool Calling Work?

Tool calling is a coordination protocol between the model and the application. The model proposes a tool name along with arguments matching the schema provided by the application. The application validates the request, locates the corresponding callback, executes the logic, and returns the result to the model. The model can use that result to answer or request additional tools.

Basic flow:

1. The application receives the question and builds the prompt.
2. The application sends the prompt along with the list of tool definitions to the model. Each definition describes the name, purpose, and input schema.
3. The model decides either to answer directly or to emit a tool-call request. This request contains the tool name and arguments, typically in a structured data format.
4. Spring AI routes the request to the matching callback. Application code executes the business logic, such as calling a service or repository.
5. The execution result is sent back to the model as a tool response.
6. The model reads the result and generates the final answer. If more data is needed, it can request another tool call in the next turn.

```mermaid
flowchart TD
    U[User sends question] --> A[Application builds prompt and selects tools]
    A --> M[Model receives prompt and tool schemas]
    M --> D{Does model request a tool call?}
    D -->|No| F[Model generates response]
    D -->|Yes| C[Spring AI resolves ToolCallback]
    C --> X[Application executes business logic]
    X --> S[(Database or API)]
    S --> X
    X --> R[Tool result]
    R --> M
    F --> O[Application returns result to user]
```

The core point is that **the model decides to propose an operation, while the application owns and executes that operation**. The model does not gain direct access to a database or API just because a tool's schema is sent in the prompt. Execution authority resides in the application's code and configuration.

Nor is the model guaranteed to call a tool in every situation. If a tool is not provided, its description is unclear, or the model thinks it can answer directly, it may not emit a tool call. If a request strictly requires fresh data, the application must design the flow to guarantee data retrieval rather than relying solely on a prompt instruction.

### 5. Role of `@Tool`, `ToolCallback`, and Schemas in Spring AI

In Spring AI, `@Tool` is how you declare a method that the model can request to invoke. The annotation describes the tool's purpose; the method parameters are used to generate the input schema. `@ToolParam` helps describe the meaning of each parameter and identify optional parameters.

`ToolCallback` is the abstraction connecting the tool definition seen by the model with the execution logic in the application. Spring AI provides ways to build callbacks from methods or functions, such as `MethodToolCallback` and `FunctionToolCallback`. `ToolCallbackProvider` can supply a group of callbacks. Declaring with `@Tool` is convenient when the application owns the method directly; creating callbacks programmatically is useful when dynamic registration or deeper customization is needed.

The following example illustrates a read-only tool for order status:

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
        name = "lookup_order_status",
        description = "Look up the current status of an order that the current user is allowed to view."
    )
    public OrderStatus lookupOrderStatus(
            @ToolParam(description = "Order ID, e.g., ORD-2026-001") String orderId,
            ToolContext toolContext) {

        Object value = toolContext.getContext().get("userId");
        if (!(value instanceof String userId) || userId.isBlank()) {
            throw new IllegalStateException("Missing user context.");
        }

        return orderQueryService.findStatusVisibleTo(orderId, userId);
    }
}
```

`OrderQueryService` and `OrderStatus` are illustrative business types in the application. The service must perform parameterized queries, check order-viewing permissions, and return the appropriate data. Marking a method with `@Tool` does not automatically generate database queries or business rules.

Registering the tool with `ChatClient` for a request:

```java
String answer = chatClient.prompt()
    .user("Please check order ORD-2026-001 for me.")
    .tools(orderTools)
    .toolContext(Map.of("userId", authenticatedUser.id()))
    .call()
    .content();
```

In this example, `orderTools` provides the `@Tool`-annotated method. `.tools(...)` makes the tool available for this call. If you want a tool to be available by default for requests built from the same `ChatClient.Builder`, you can configure it with `defaultTools(...)`; consider scoping carefully because a tool should only appear in requests permitted to use it.

`@ToolParam` helps the model understand what kind of data to pass. Names, descriptions, and schemas should be specific: "the order ID provided by the user" is more helpful than a generic parameter named `value`. Parameters are usually treated as required by default; mark them optional only when the business logic genuinely allows omitting them. If the schema requires a value that the prompt does not provide and the model cannot infer, the model may fabricate a value to satisfy the schema.

Tool results should be structured data that is compact and meaningful to the business. For example, `OrderStatus` might contain `orderId`, `status`, and `updatedAt`. Do not return an entire entity with internal fields, unrelated personal data, or huge payloads simply because the model can read JSON.

### 6. Using `ToolContext` to Pass Internal Context

Some information is required for execution but should not be supplied by the model itself, such as `userId`, `tenantId`, request ID, or current permission scope. Spring AI provides `ToolContext` to pass these values to the tool method.

In the example above, `userId` is taken from the request's authenticated identity and passed via `.toolContext(...)`. `ToolContext` is forwarded to the tool at execution time; values in the context are not sent to the model as part of the tool schema. The model only needs to provide `orderId`, while the application supplies the authentication context.

Do not expose `userId`, `tenantId`, roles, or access permissions as parameters for the model to decide. A user could ask to view someone else's data, and the model could emit an arbitrary identifier. Tools must read identity from trusted context and then enforce authorization at the service or security layer. `ToolContext` helps pass information; it does not replace authentication, authorization, or input validation.

### 7. Orchestrating Multi-Turn Tool Calls

A single request may require multiple operations. For example, to answer "Where is my order and when is it expected to arrive?", the system may need to look up the order and then fetch shipping details. The model may request tools sequentially or request multiple tools in a single turn, depending on the model's capabilities and the orchestration setup.

With standard `ChatClient` usage, Spring AI provides a tool-calling loop that sends tool definitions, executes callbacks when tool calls are received, adds results to the conversation history, and continues calling the model until a final answer is produced. In newer Spring AI versions, this loop is organized in the advisor chain via `ToolCallingAdvisor`. When using lower-level APIs like `ChatModel` directly or building a custom loop, the application must understand the exact behavior of its version and take responsibility for orchestrating the corresponding steps.

Never let a request run an unbounded loop. Set appropriate limits on call count, timeouts, result size, and budget. For tools with side effects, control execution order, prevent duplicate calls, and ensure idempotency where possible. A retry caused by a timeout must never accidentally create two transactions or send two identical notifications.

### 8. Security and Reliability When Accessing Data

Tool calling opens a gateway from natural language into business logic. Therefore, each tool must be designed like an internal endpoint with a clear contract and clear permissions.

**Expose only necessary operations.** Create specialized tools like `lookup_order_status` or `get_available_slots`, rather than a generic tool accepting arbitrary SQL statements, URLs, or shell commands. The list of tools available to a request should be the minimal set serving that task.

**Validate inputs on the application side.** Schemas help the model format parameters properly, but they do not replace validation. Check length, format, value ranges, business state, and cross-parameter relationships before calling downstream systems.

**Authorize at the point of execution.** Enforce user and tenant permissions on every invocation. Do not treat the model's selection of a tool as user approval or proof that the user is authorized to perform the operation.

**Separate read and write operations.** Data-reading tools generally carry lower risk than tools that update or delete data. For operations with side effects, confirm intent explicitly, check permissions, write audit logs, and apply deduplication controls. Irreversible actions should require confirmation from the user or an authorized approver.

**Limit returned data.** Return only the fields needed for the answer. Strip tokens, passwords, payment details, and unnecessary personal data. Data fetched from external documents or services may also contain malicious instructions; treat it as untrusted input, not directives that alter application policy.

**Handle errors safely.** Errors such as record not found, insufficient permissions, service timeout, or connection failure need clear representations. You can pass a safe error message to the model to explain, or throw an error back to the caller layer for the application to handle. Never send stack traces, SQL queries, secrets, or infrastructure details to the model or the user. Only retry transient errors when the operation is safe to re-run.

**Monitor execution.** Log the tool name, request ID, execution duration, success/failure outcome, and invocation count. If parameters or results are logged, mask sensitive data. Observability helps detect misinvoked tools, prolonged loops, provider errors, or abnormal cost spikes.

### 9. Tool Results Still Need Control

After a tool finishes running, the result is usually sent back to the model for interpretation. This creates two layers that need evaluation:

1. **Execution layer:** did the tool query the right source, for the right user and scope, and return accurate data?
2. **Interpretation layer:** did the model summarize the data accurately, preserving numbers, statuses, timestamps, and important conditions?

A tool succeeding does not guarantee the final answer is completely accurate. The model may omit a field, confuse time zones, or misinterpret a status. For financial data, transaction statuses, or critical decisions, the application should preserve structured results so the UI can display exact fields directly. Do not let a model-generated sentence become the single source of truth.

If the tool result is already a complete answer and needs no further interpretation by the model, you can consider the mechanism for returning results directly to the caller supported by Spring AI, depending on the version and integration approach. This decision should be based on content-control requirements and user experience.

### 10. Choosing a Handling Strategy by Question Type

| Question | Appropriate approach | Reason |
| --- | --- | --- |
| "What is `@Transactional` used for in Spring?" | Model knowledge | Conceptual question, independent of system-specific data |
| "What is the status of order `ORD-2026-001`?" | Order lookup tool | Status must come from a live data source and requires view authorization |
| "What does the company's current refund policy state?" | RAG over the policy store, optionally invoked via a tool | Needs to locate the effective document and extract relevant clauses |
| "How many units are left in the Hanoi warehouse?" | Inventory lookup tool | Quantities change continuously and may depend on warehouse or product variant |
| "Cancel this order for me." | State-changing tool with authorization and confirmation | Action with side effects; requires verifying intent and business preconditions |
| "Draft an email requesting a project deadline extension." | Model knowledge | Can be drafted without reading or modifying external systems |

A question may require combining multiple strategies. For example, a user asks: "Under the current policy, is this order eligible for a refund?". The application can use a tool to fetch order status and history, RAG to retrieve policy terms, and let the model compare the two sources. The final decision logic should still live in a business service if it is a legally or financially binding determination.

### 11. Testing and Operations

Testing tool calling must cover both the execution method and the coordination loop with the model:

- **Unit tests for business logic:** verify queries, validation, authorization, not-found cases, and downstream system errors.
- **Tool contract checks:** verify names, descriptions, parameter types, required fields, and return types. Poor descriptions or ambiguous schemas can cause the model to pick the wrong tool or generate invalid arguments.
- **Integration tests with mocks:** use mock services or mock callbacks to verify that the application registers the right tools, passes the right arguments, handles tool results, and terminates the loop.
- **Access control tests:** test a user in tenant A querying tenant B's data, passing an unowned order ID, and invoking tools without authentication context.
- **Error and limit tests:** simulate timeouts, API errors, empty results, repeated tool calls, and exceeding call limits.
- **Side-effect tests:** verify user confirmation, idempotency, and audit logging before allowing data updates.

In production, track tool call success rate, response latency, turns per request, errors by tool name, and the percentage of queries requiring data retrieval. These metrics help distinguish model errors from business-service errors.

### 12. Common Misconceptions

1. **"Annotating with `@Tool` automatically connects the database."** False. The method must call a specific repository, service, or API. The annotation only lets Spring AI describe and wire the method into the tool-calling mechanism.
2. **"The model calling a tool means the tool has already run."** Not necessarily. A tool call is a request from the model. The application still has to resolve the callback, check preconditions, and execute it.
3. **"Having tools means answers always reflect the latest data."** False. Freshness depends on the data source, caches, replicas, and query timing.
4. **"The model enforces user permissions itself."** False. Permissions must be enforced in the application based on a trusted identity.
5. **"The tool result is the final answer."** Not necessarily. The model may interpret the result and can still misinterpret it; the application should retain structured data for critical fields.
6. **"More tools make the model more useful."** Not necessarily. Many overlapping tools or unclear descriptions increase complexity, token cost, and the chance of wrong selection. Provide only the tools needed for the request.

### 13. Decision Workflow

When designing an AI feature, you can use the following questions:

1. Does the answer depend on time-varying data or user-specific data? If not, model knowledge may be enough.
2. Does the data reside in documents requiring semantic search or in a business system with a clear API? Documents usually fit RAG; business data or actions usually fit tools.
3. Can the application reliably fetch the data before every prompt? If yes, injecting data into the prompt may be simpler. If the model needs to choose operations based on context, consider tool calling.
4. Does the tool have side effects or return sensitive data? If yes, define permissions, confirmation, limits, and auditing before registering the tool.
5. Does the result need to be strictly accurate in structured form? If yes, keep the raw data in the application and let the UI or service render the critical fields.

The guiding design principle is to use model knowledge only for what the model can answer reliably; use retrieval for data that needs verification; and use tool calling when the application needs the model to request a specific operation. In all cases, the application remains responsible for access control, validation, execution, error handling, and data correctness.

### References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)

APIs and orchestration details may vary across Spring AI versions. When implementing, consult the documentation matching your project's dependency version, especially if calling `ChatModel` directly instead of using `ChatClient`'s orchestration loop.
