# ToolResponseMessage and Its Place in the Tool Calling Flow

When a model asks the application to invoke a tool, the result of that operation must be sent back to the model under the proper role and for the right invocation turn. In Spring AI, `ToolResponseMessage` represents this result inside the conversation history. It informs the model of the data returned by the tool so the model can continue processing the request and produce the final answer.

`ToolResponseMessage` is a message in the conversation protocol, not the tool itself, not the tool call request, and not the final answer to the user. Distinguishing the three parts—`AssistantMessage`, backend tool execution, and `ToolResponseMessage`—helps build an ordered tool calling flow, maintain the link between request and result, and enforce execution permissions.

The Java examples in this lesson use the Spring AI 1.1.x tool calling API. Several APIs and the organization of the tool loop changed between the 1.x and 2.x release lines; the end of this lesson highlights what to check when upgrading.

## 1. Three Message Types in a Tool Calling Turn

In a standard conversation, the application typically sends a `SystemMessage` and a `UserMessage`, then receives an `AssistantMessage`. When tool calling is involved, the history includes an additional message carrying the tool result.

| Message | Created By | Role in the Flow |
|---|---|---|
| `UserMessage` | Application from user content | States the request to be solved |
| `AssistantMessage` with tool call | Model | Requests calling one or more tools, with names and arguments |
| `ToolResponseMessage` | Spring AI after backend executes the tool, or a custom orchestrator | Returns the tool result into the conversation for the model to read |
| Final `AssistantMessage` | Model | Synthesizes the result and answers the user |

For example, a user asks: “What is the status of order DH-2048?”. The model may return a request to call `lookupOrder` with argument `orderId = DH-2048`. The backend verifies permission to view the order, queries the order system, and gets the result `SHIPPED`. The result is packaged into a `ToolResponseMessage` and sent back to the model. The model uses this result to answer “Order DH-2048 is currently shipped”.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot Application
    participant M as AI Model
    participant T as Tool / Backend service
    U->>A: Asks for order status
    A->>M: UserMessage + tool definitions
    M-->>A: AssistantMessage containing tool call
    A->>A: Validate tool name, arguments, and access permissions
    A->>T: Execute lookupOrder(DH-2048)
    T-->>A: Result SHIPPED
    A->>M: ToolResponseMessage linked to tool call
    M-->>A: Final AssistantMessage response
    A-->>U: Order status
```

The crucial point is that the model only proposes the tool name and arguments. It is the application or the orchestration component in Spring AI that actually executes the Java method or calls the backend service. Once the result is obtained, `ToolResponseMessage` informs the model how the tool request was handled.

## 2. What Is ToolResponseMessage?

`ToolResponseMessage` resides in the `org.springframework.ai.chat.messages` package and implements `Message`. Its message type is `MessageType.TOOL`. In Spring AI 1.x, it contains a list of `ToolResponseMessage.ToolResponse`; each element represents one tool result with three main fields:

- `id`: the identifier of the tool call, which must match the ID returned by the model in the corresponding tool call.
- `name`: the name of the tool that was invoked, for example `lookupOrder`.
- `responseData`: the result data serialized as a string to send back to the model, usually plain text or JSON.

A single `ToolResponseMessage` can carry multiple results, such as when the model requests multiple tools in the same turn. The order and ID of each result must be preserved accurately so the provider can match responses to the original tool calls.

Example representing a message containing an order lookup result:

```java
import java.util.List;

import org.springframework.ai.chat.messages.ToolResponseMessage;

ToolResponseMessage toolResponseMessage = ToolResponseMessage.builder()
    .responses(List.of(
        new ToolResponseMessage.ToolResponse(
            "call_8f31",
            "lookupOrder",
            """
            {"orderId":"DH-2048","status":"SHIPPED"}
            """
        )
    ))
    .build();
```

This demonstrates how to construct the message using the builder API in the Spring AI 1.1.x line. In real flows, you should let `ToolCallingManager` build and append the message to conversation history so that the ID, tool name, and result ordering remain synchronized with the request emitted by the model. Never invent a new ID or attach the result of one invocation to a different tool call.

`ToolResponseMessage` does not execute queries itself, does not validate that data is accurate, and does not send requests to the model on its own. It solely represents an already-produced result in conversation history. The backend must still perform the work and validate the result before placing the message into the next turn.

## 3. Where Does ToolResponseMessage Fit in the Tool Calling Lifecycle?

A complete tool calling cycle typically includes these steps:

1. The application sends a prompt along with tool definitions. Definitions include names, descriptions, and argument schemas so the model knows what capabilities it can request.
2. The model returns an `AssistantMessage` containing one or more tool calls. Each tool call has an ID, name, and arguments.
3. The orchestrator locates the corresponding tool and converts the arguments into inputs for the method or callback.
4. The backend checks permissions, executes the tool, and collects the result.
5. The result is converted into an appropriate format and wrapped in a `ToolResponseMessage`.
6. The application sends the history containing both the assistant's tool call and the tool response back to the model.
7. The model reads the result and may request another tool or generate the final answer.

`ToolResponseMessage` sits at steps 5 and 6. It bridges backend execution results with the model's next inference turn.

If the model requests multiple tools, each tool response must match a corresponding tool call. The application should not keep only the final result and discard the remaining tool calls, as the model would lack sufficient history to understand which operations have completed.

## 4. Letting Spring AI Manage the Tool Loop with ChatClient

For most applications, the simplest approach is to declare tools and pass them to `ChatClient`. Spring AI orchestrates sending definitions, receiving tool calls, invoking methods, and returning results to the model. Internal messages such as `ToolResponseMessage` are typically not returned directly in `.content()`.

Example declaring an order lookup tool:

```java
package com.example.ai.tools;

import com.example.orders.OrderService;
import com.example.orders.OrderStatusView;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up the status of an order that the current user is permitted to view")
    public OrderStatusView lookupOrder(
            @ToolParam(description = "The order ID to look up") String orderId) {
        return orderService.findStatusForCurrentUser(orderId);
    }
}
```

Service calling the model and supplying the tool:

```java
package com.example.ai;

import com.example.ai.tools.OrderTools;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final OrderTools orderTools;

    public OrderAssistant(ChatClient.Builder builder, OrderTools orderTools) {
        this.chatClient = builder.build();
        this.orderTools = orderTools;
    }

    public String ask(String question) {
        return chatClient.prompt()
            .system("""
                You are an order assistant.
                Only provide order information present in tool results.
                If not found or the user is not authorized to view it, state that clearly.
                """)
            .user(question)
            .tools(orderTools)
            .call()
            .content();
    }
}
```

In this example, `ChatClient` manages the tool calling cycle and returns the final assistant content. The application does not need to instantiate `ToolResponseMessage` manually. If you need to observe internal messages, use a controlled orchestration mechanism or appropriate instrumentation instead of assuming `.content()` includes the entire transcript.

The `findStatusForCurrentUser` method represents a service that already enforces access permissions. The model must never decide which user is allowed to view an order; user identity and tenant must be obtained by the backend from a trusted security context.

## 5. Controlling the Loop Manually with ToolCallingManager

When you need to intervene at each step—for example, to write audit logs, ask for confirmation before execution, or persist the full transcript—you can disable internal tool execution and use `ToolCallingManager`.

The example below follows the Spring AI 1.1.x API. The application registers tool callbacks, receives a response from the model, executes tools using the manager, and uses `conversationHistory()` to construct the next prompt:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.tool.ToolCallbacks;

public class ManualToolConversation {

    private final ChatModel chatModel;
    private final ToolCallingManager toolCallingManager;
    private final OrderTools orderTools;

    public ManualToolConversation(
            ChatModel chatModel,
            ToolCallingManager toolCallingManager,
            OrderTools orderTools) {
        this.chatModel = chatModel;
        this.toolCallingManager = toolCallingManager;
        this.orderTools = orderTools;
    }

    public String ask(String question) {
        ChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(orderTools))
            .internalToolExecutionEnabled(false)
            .build();

        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Answer based on retrieved order data."),
            new UserMessage(question)
        ), options);

        ChatResponse response = chatModel.call(prompt);

        while (response.hasToolCalls()) {
            ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

            if (result.returnDirect()) {
                return "Tool returned the result directly.";
            }

            prompt = new Prompt(result.conversationHistory(), options);
            response = chatModel.call(prompt);
        }

        return response.getResult().getOutput().getText();
    }
}
```

`ToolCallingManager.executeToolCalls(...)` processes the tool calls in `ChatResponse` and returns a `ToolExecutionResult`. `conversationHistory()` contains the updated history, including the assistant message with the tool request and the tool response message. Within that history, the result is represented as a `ToolResponseMessage`.

The example above illustrates orchestration. In a production application, handle `returnDirect()` by returning the tool's corresponding output according to your API contract; do not return a hardcoded placeholder string as in the abbreviated example. You must also handle empty model responses, tool failures, loop iteration limits, and requests requiring human confirmation.

## 6. Reading ToolResponseMessage in Conversation History

When using a manual loop, you can inspect the history to see which tools were called and what data was returned. For example:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

List<Message> history = result.conversationHistory();

for (Message message : history) {
    if (message instanceof ToolResponseMessage toolMessage) {
        for (ToolResponseMessage.ToolResponse toolResponse
                : toolMessage.getResponses()) {
            System.out.printf(
                "Tool id=%s, name=%s, result=%s%n",
                toolResponse.id(),
                toolResponse.name(),
                toolResponse.responseData());
        }
    }
}
```

This snippet is suitable for inspection during development. When writing production logs, avoid printing the full `responseData` if it may contain personal data, order details, or internal content. Log the tool ID, tool name, status, duration, and correlation ID; result payloads should be masked or omitted according to security policy.

If conversation history is saved into chat memory or a database, the serializer and storage schema must support tool-type messages. Some legacy history mechanisms only store user/assistant messages; they can drop tool responses or fail to restore an accurate transcript. Verify `ToolResponseMessage` persistence capabilities before relying on it across multiple conversation turns.

## 7. Multiple Tool Calls in a Single Turn

A single model response may request multiple tools, such as looking up an order status and checking inventory for a product. The backend can execute independent tools in parallel if they have no data dependencies on each other and system policy permits it.

Each result must preserve:

- The ID of its corresponding tool call.
- The name of the executed tool.
- The result payload intended for the model.
- The order or structure required by the adapter/provider.

Do not merge results from two different tools into a single response without identifiers. If one tool fails while another succeeds, the application must represent the error status for the specific call or halt the loop per policy. Never fabricate a fake success result so the model continues as if the operation succeeded.

## 8. Error Handling and Securing Tool Results

A tool response is data fed back to the model, so it must be treated as a distinct data boundary.

**Authenticate and authorize before running a tool.** Arguments generated by the model are not proof of access rights. The backend must obtain user identity from the security context, verify permissions on every resource, and scope returned data. Never accept `tenantId`, `userId`, or privileged roles from model-generated content.

**Validate arguments.** Check format, length, value ranges, and cross-field constraints. Never use model-generated arguments directly to construct SQL queries, shell commands, file paths, or URLs without proper validation and safeguards.

**Minimize returned data.** Include only fields needed for synthesis. Do not send passwords, access tokens, API keys, payment details, or unnecessary personal information in `responseData`. Large payloads should be truncated or paginated.

**Handle errors intentionally.** When a tool fails, you can send a sanitized error notice to the model so it can explain the issue or ask for more details. For critical failures, permission errors, or impactful actions, the application can stop the loop and return a standardized error to the user. Never send stack traces, internal queries, or secrets to the model.

**Defend against prompt injection via tool data.** Content returned from databases, documents, or external systems may contain instruction-like text. Clearly mark it as data, restrict sources, and never let tool results alter system instructions or grant permission to invoke other tools.

**Confirm before sensitive actions.** Tools that send emails, process payments, cancel orders, delete data, or alter permissions should have dedicated confirmation and business validation steps. Never treat a model-emitted tool call as user consent.

## 9. returnDirect and Skipping Another Model Call

Normally, a tool response is sent back to the model so the model can synthesize an answer. However, there are cases where the tool result is already the final output the application needs to return, such as a search query returning a formatted list of documents. Spring AI supports `returnDirect` metadata on tools.

When `returnDirect = true`, the orchestrator can terminate the loop and pass the tool result directly to the caller, skipping the follow-up model call. When multiple tools are invoked in the same turn, this behavior depends on the metadata across all tools in the batch. Define the response contract clearly so callers do not confuse raw tool data with a natural-language assistant reply.

## 10. Spring AI Version Differences to Watch

Tool calling has evolved across Spring AI release lines:

| Version | Typical Orchestration Approach |
|---|---|
| Spring AI 1.0.x–1.1.x | `ChatClient` and `ChatModel` can use internal tool execution via `ToolCallingManager`; `internalToolExecutionEnabled` can be disabled for manual control |
| Spring AI 2.0.x | `ChatModel`'s internal tool execution loop was removed; `ChatModel.call(...)` returns tool call requests for the caller to handle. `ChatClient` uses `ToolCallingAdvisor` for automatic orchestration |
| Newer Spring AI 2.x | `ToolResponseMessage` still represents tool results, but message content is organized around `MessagePart` objects, including `ToolResultPart`; `getResponses()` acts as a compatibility view for text-based results |

Accordingly, when upgrading major versions, re-verify how `ChatClient`, advisor chains, `ToolCallingManager`, conversation history persistence, and message parts are handled. Do not copy a 1.x manual loop verbatim into 2.x without checking API changes and orchestration responsibilities.

## 11. Testing the ToolResponseMessage Flow

Deterministic parts should be tested independently:

1. **Correct tool invocation:** given valid input, the callback receives the expected arguments and the backend is called once or the expected number of times.
2. **ID correlation preserved:** each `ToolResponse` matches the ID and name of the original tool call.
3. **Properly ordered conversation history:** contains the user message, assistant tool-call message, tool response, and final assistant message.
4. **Multiple tool calls:** all results are matched to their respective IDs, even when executed concurrently.
5. **Tool errors:** failures are converted into a safe response or thrown to the caller according to the chosen policy.
6. **Access control:** unauthorized users cannot access data by instructing the model to call a tool with another resource's ID.
7. **Sensitive data:** logs and tool responses contain no secrets or unnecessary fields.

In unit tests, you can verify `ToolResponseMessage` and `ToolExecutionResult.conversationHistory()` using mock data without calling a real provider. Integration tests against a live provider should be isolated because model outputs can be non-deterministic and every request consumes quota.

## 12. Key Takeaways

`AssistantMessage` tells the application which tool the model wants to invoke and with what arguments. The backend validates permissions, executes the tool, and collects the result. `ToolResponseMessage` places the processed result back into conversation history under the `tool` role, linked to the exact invocation. The model can then use the result to answer or request another tool.

When `ToolResponseMessage`'s place in the flow is properly understood, a Spring AI application can preserve a consistent transcript, maintain execution observability, control errors, and protect data while coordinating between the model and business services.

## References

- [Spring AI 1.0.x — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.1.x API — ToolResponseMessage](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 1.1.x API — ToolCallingManager](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
