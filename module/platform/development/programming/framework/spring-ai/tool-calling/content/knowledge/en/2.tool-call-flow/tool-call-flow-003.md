# Tool Call ID and Linking Call Requests with Results

When the model asks the application to invoke a tool, it creates a **tool call** containing the tool name and arguments. The application receives that request, checks permissions, executes business code, and sends the result back to the model. In this cycle, `tool_call_id` is the correlation key that lets the application and Spring AI know exactly which result answers which call request.

This is especially important when a single response turn contains multiple tool calls, when tools run asynchronously, or when a tool encounters an error. If results are mismatched, the model could use data from one order to answer about another order even though every tool ran properly.

## 1. What is a tool call ID?

Every tool call request emitted by the model has an identifier. In OpenAI-compatible protocols, the identifier typically appears in the `id` field inside a `tool_calls` element. When the application sends back the result, the `tool_call_id` field of the result message must carry that exact value.

The example below illustrates an order status lookup request:

```json
{
  "role": "assistant",
  "tool_calls": [
    {
      "id": "call_7f2a",
      "type": "function",
      "function": {
        "name": "getOrderStatus",
        "arguments": "{\"orderId\":\"ORD-42\"}"
      }
    }
  ]
}
```

The application executes `getOrderStatus` with `orderId` set to `ORD-42`, then sends back the result attached to the same `call_7f2a` ID:

```json
{
  "role": "tool",
  "tool_call_id": "call_7f2a",
  "content": "{\"orderId\":\"ORD-42\",\"status\":\"SHIPPED\"}"
}
```

The value `call_7f2a` is the link between the two messages. The tool name indicates which action to run; the ID indicates which specific request instance the result belongs to. A single tool can be called multiple times within the same conversation, so matching by tool name alone is not enough.

## 2. How does Spring AI represent IDs in messages?

Spring AI normalizes model data into message types in the `spring-ai-core` layer. Two structures to recognize are:

- `AssistantMessage.ToolCall` represents a tool call request from the model. Key fields include `id`, `type`, `name`, and `arguments`.
- `ToolResponseMessage.ToolResponse` represents an execution result. It carries `id`, `name`, and `responseData`.

In the `SPRING_AI_TOOL_CALLING` module, an application can declare tool methods using `@Tool`. Spring AI uses the tool description and parameter schema to tell the model the name, purpose, and allowed argument structure. For example:

```java
@Tool(description = "Look up order status")
public OrderStatus getOrderStatus(
        @ToolParam(description = "Order ID") String orderId) {
    return orderService.getStatus(orderId);
}
```

`@Tool` describes a capability the model may request; `ToolCallback` is the execution point the application registers with Spring AI. The model generates `arguments` according to the schema, but the application must still validate data and permissions before invoking the method. The tool call ID is generated when the model requests execution, so it is not part of the business schema like `orderId`.

The application must preserve the ID when converting from the request object to the result object:

```java
AssistantMessage.ToolCall call = assistantMessage.getToolCalls().get(0);

String callId = call.id();
String toolName = call.name();
String argumentsJson = call.arguments();

// After the callback has been validated and executed:
String resultJson = "{\"orderId\":\"ORD-42\",\"status\":\"SHIPPED\"}";

ToolResponseMessage.ToolResponse response =
        new ToolResponseMessage.ToolResponse(call.id(), call.name(), resultJson);
```

This snippet focuses on the data relationship between the two structures; looking up the callback, parsing JSON, validation, and error handling belong to the application orchestration layer or `ToolCallingManager`. Constructor names and full message construction details may vary across Spring AI versions, but the correlation rule remains preserving `call.id()` in the corresponding response.

When using `ChatClient` with `ToolCallback` instances under automatic execution, Spring AI and `ToolCallingManager` handle most of the tool call and tool response coordination. The application usually does not need to build result messages manually. Understanding IDs is still necessary for logging, tracing, error handling, testing, or building a custom orchestrator.

## 3. Lifecycle of a tool call

The basic flow consists of the following steps:

1. The application sends the prompt and conversation history to `ChatModel`.
2. The model returns an `AssistantMessage` containing one or more `ToolCall` entries.
3. `ToolCallingManager` or the application orchestrator looks up the callback by tool name and validates arguments and execution permissions.
4. `ToolCallback` executes business logic. The application obtains a result or a handleable error.
5. The orchestrator creates a `ToolResponse` for each request, preserving the ID of the corresponding request.
6. The tool responses are appended to the conversation history and sent back to the model.
7. The model may answer the user or request additional tools. The cycle continues until a final answer is returned or the application hits an orchestration limit.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / ChatClient
    participant M as ChatModel
    participant T as ToolCallingManager
    participant C as ToolCallback
    U->>A: Request order lookup
    A->>M: Prompt + conversation history
    M-->>A: AssistantMessage containing ToolCall(id, name, arguments)
    A->>T: Orchestrate tool calls
    T->>T: Validate schema and permissions
    T->>C: Invoke callback with valid arguments
    C-->>T: Business result
    T-->>A: ToolResponse preserving call ID
    A->>M: History + tool response
    M-->>A: Final answer or next tool call
    A-->>U: Conversation result
```

`ToolCallback` focuses on executing the tool. The ID is per-call orchestration metadata retained by the orchestrator to create the matching result. You should not force business logic to generate a different ID and expect Spring AI to infer it as the tool call ID.

## 4. A response with multiple tool calls

The model can request multiple tools within the same `AssistantMessage`. For example, to answer a question about an order, the model might request looking up order details and payment status:

```json
{
  "role": "assistant",
  "tool_calls": [
    {
      "id": "call_order_01",
      "type": "function",
      "function": {
        "name": "getOrder",
        "arguments": "{\"orderId\":\"ORD-42\"}"
      }
    },
    {
      "id": "call_payment_02",
      "type": "function",
      "function": {
        "name": "getPayment",
        "arguments": "{\"orderId\":\"ORD-42\"}"
      }
    }
  ]
}
```

The application can run the two callbacks sequentially or in parallel if they are independent and the infrastructure permits. Either way, each result must carry the ID of the request that produced it:

| Tool call | Callback | Result ID |
| --- | --- | --- |
| Order lookup | `getOrder` | `call_order_01` |
| Payment lookup | `getPayment` | `call_payment_02` |

Do not match results merely by element position in two lists. When executing in parallel, it is normal for callbacks to finish in a different order than requested. Keep the ID paired with each task throughout processing, then construct the response using the saved ID. When packaging results into history, follow the message ordering and rules required by the provider.

Pseudocode example for a custom orchestrator:

```java
List<ToolResponseMessage.ToolResponse> responses = new ArrayList<>();

for (AssistantMessage.ToolCall call : assistantMessage.getToolCalls()) {
    ToolCallback callback = callbacksByName.get(call.name());
    if (callback == null) {
        responses.add(new ToolResponseMessage.ToolResponse(
                call.id(), call.name(), "{\"ok\":false,\"code\":\"UNKNOWN_TOOL\"}"));
        continue;
    }

    String result = callback.call(call.arguments(), trustedToolContext);
    responses.add(new ToolResponseMessage.ToolResponse(
            call.id(), call.name(), result));
}
```

This is pseudocode to clarify the ID-matching point; a production implementation must handle exceptions per callback, validate JSON against the schema, enforce timeouts, bound result size, and ensure `ToolResponseMessage` construction matches the API of the Spring AI version in use.

## 5. Distinguishing tool call IDs from other identifiers

In real systems, multiple IDs appear in a single request. They have different scopes and purposes:

| Identifier | Scope | Purpose |
| --- | --- | --- |
| `tool_call_id` | A single tool call requested by the model | Pairs a call request with its returned result |
| `conversationId` | A conversation | Retrieves conversation history and multi-turn context |
| `traceId` | A distributed trace | Tracks a request across services and spans |
| `orderId` or `customerId` | A business entity | Identifies the data to read or modify |
| Idempotency key | A business operation requiring duplicate protection | Prevents side effects from being applied multiple times on retries |

These values are not interchangeable. `tool_call_id` does not prove the user is authorized to access an order, is not an order ID, and is not necessarily stable if the model regenerates a request. The application may log `tool_call_id` in logs or spans for traceability, while still maintaining `traceId` and business identifiers for their own purposes.

For tools with side effects such as creating a payment or submitting a refund request, you should not rely solely on the tool call ID to prevent duplicate execution. A retry at the conversation layer can generate a new ID for the same business intent. Use an idempotency key determined by the application or business domain, persist processing state durably, and check it before applying side effects.

## 6. Handling errors while preserving the link

A callback may fail because data does not exist, the user lacks permissions, a downstream service fails, or a timeout occurs. When the orchestrator can return an error to the model, the response must still be attached to the ID of the failed tool call. The error content should have a stable structure so the model can understand the situation and choose the next step.

Example of a business error converted into a safe result:

```json
{
  "ok": false,
  "code": "ORDER_NOT_FOUND",
  "message": "The requested order was not found."
}
```

The orchestrator puts this content into the `responseData` of a `ToolResponse` with the same ID as the original request. The model can inform the user that the order was not found or ask again for the order ID. For transient errors, the application can retry according to a retry policy; for access permission errors, the application must deny the operation according to security rules.

Do not send stack traces, SQL queries, tokens, authentication credentials, or internal data in tool responses. Record technical details in protected application logs and return controlled error codes and messages. Also distinguish callback failures from communication failures between the application and the provider: if it is uncertain whether the provider received the result, design retries and side effects to be idempotent.

## 7. Conversation history and multi-turn orchestration

A tool response is only meaningful when sent inside the exact history containing the assistant message that requested that tool call. When persisting or restoring conversations, the application needs to preserve the relationship among:

- The assistant message containing the list of tool calls and their corresponding IDs.
- The tool responses with IDs matching each tool call.
- Subsequent user and model messages in the same conversation.

If only the final answer is saved and tool calls plus tool responses are dropped, the application loses the audit trail of why the model reached its conclusion. If responses are saved while the original assistant message is lost, the provider may reject the history or the model may no longer understand which request each response answers.

With `ChatMemory` or a custom conversation store, clearly define which messages are saved and when. When using Spring AI's automatic tool-calling flow, verify memory/advisor configuration and the behavior of your deployed version to ensure required messages are retained consistently. When orchestrating manually, send back only validated history in the right order and format supported by the provider.

If a turn has multiple tool calls, the application should only proceed to call the model again after processing the full set of required results according to the protocol. Set limits on tool-call rounds, total duration, and retries to avoid infinite tool-calling loops or unexpected cost spikes.

## 8. Security: an ID is not access permission

A model-generated tool call is untrusted input. The ID serves only for correlation. It does not authenticate identity, grant permissions, or prove that arguments are valid.

Before calling `ToolCallback`, the application must:

1. Parse and validate arguments against the tool's schema; reject missing, mistyped, or out-of-bounds fields.
2. Obtain user identity, tenant, and permissions from the login session or the application's trusted context.
3. Check permissions on the specific resource, such as whether the user is allowed to view the requested `orderId`.
4. Pass only application-verified contextual data through `ToolContext` or an equivalent mechanism.
5. Emit controlled logs with `conversationId`, `tool_call_id`, tool name, and processing outcome; avoid logging sensitive data.

Never take `userId`, `tenantId`, roles, or permissions from model-generated arguments and treat them as authenticated data. If a tool accepts these fields for business reasons, cross-check them against the identity and permissions already verified by the application. `ToolContext` is where application-controlled context is passed; it does not replace permission checks inside the callback or business service.

## 9. Common pairing mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using tool name instead of ID | Multiple calls to the same tool cannot be distinguished | Keep a separate ID for each call |
| Generating a new ID when creating a response | The model cannot match the result to the request | Copy the exact ID from `ToolCall` |
| Matching by array index | Results can be mispaired during parallel execution or retries | Carry the ID with each task and match by ID |
| Dropping one response in a multi-tool-call batch | Conversation history becomes incomplete | Track completion status for every ID |
| Saving a tool response without its original assistant message | Lost context or invalid history | Save messages following the exact cycle |
| Treating the ID as proof of execution permission | Can open up unauthorized access | Authenticate users and check permissions independently |
| Retrying side effects without idempotency | Can create duplicate transactions or operations | Use an idempotency key at the business layer |

## 10. Testing the link between requests and results

Testing should focus on orchestrator behavior and ID relationships. Mock `ToolCallback` instances can be used to test without calling external services.

Important test cases include:

- **Single successful tool call:** the response has the same ID and tool name as the request; result content reflects callback output.
- **Multiple tool calls:** each response matches the right ID even if callbacks finish in a different order than requested.
- **Two calls with the same tool name:** two distinct IDs still produce two independent responses.
- **Callback throws an error:** the error is converted into safe content while preserving the failed call's ID.
- **Nonexistent tool:** the application handles it safely, does not invoke the wrong callback, and does not drop the ID.
- **Duplicate or missing ID:** the orchestrator detects invalid data before pairing results.
- **Unauthorized user:** the callback performs no side effects; the error result remains properly linked.
- **Retries or timeouts:** operations with side effects are not unintentionally executed multiple times.
- **Conversation restoration:** reloaded history still contains assistant tool calls and tool responses with matching IDs.
- **Streaming:** execute only after receiving complete tool call information; do not invoke repeatedly across multiple chunks.

Simple test example for a response builder helper:

```java
ToolResponseMessage.ToolResponse response = toToolResponse(call, resultJson);

assertThat(response.id()).isEqualTo(call.id());
assertThat(response.name()).isEqualTo(call.name());
assertThat(response.responseData()).isEqualTo(resultJson);
```

In addition to unit tests, write integration tests for the `ChatClient` or `ToolCallingManager` flow in use to confirm the provider adapter accepts history containing tool calls and tool responses. Also verify logs and traces to ensure you can trace from a `tool_call_id` to its callback, result, and corresponding conversation turn.

## 11. Implementation checklist

- [ ] Preserve the model-returned ID throughout the entire lifecycle of the tool call.
- [ ] Create exactly one corresponding result for every tool call that needs handling.
- [ ] Track the ID per task when running in parallel or asynchronously.
- [ ] Validate schema, identity, and permissions before executing the callback.
- [ ] Use `ToolContext` for trusted context provided by the application.
- [ ] Convert errors into safe results while preserving the original ID.
- [ ] Save enough conversation history for the model to link tool responses to the assistant message.
- [ ] Use a dedicated idempotency key for business operations with side effects.
- [ ] Bound iteration count, timeouts, retries, and result size.
- [ ] Test multi-tool-call scenarios, errors, retries, conversation restoration, and streaming.

## Conclusion

`tool_call_id` is the correlation key of a tool call request. In Spring AI, `AssistantMessage.ToolCall` carries the ID from the model and `ToolResponseMessage.ToolResponse` carries that ID back along with the result. When using the automatic flow, `ToolCallingManager` assists with orchestration; when building a custom flow, the application must maintain this exact link through validation, execution, error handling, and history persistence. Separating the tool call ID from the conversation ID, trace ID, business identifiers, and idempotency keys makes the system easier to trace and more secure.
