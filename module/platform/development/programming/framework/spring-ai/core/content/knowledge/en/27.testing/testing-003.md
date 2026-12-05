# Testing

## Verifying Prompt Roles, Message Order, and Parameters

A prompt sent to a chat model is not just a plain text string. In Spring AI, `Prompt` is an ordered collection of `Message` objects together with model options. Each message has a role such as `SYSTEM`, `USER`, `ASSISTANT`, or `TOOL`. Roles tell the model which content is an application instruction, which is a user request, a previous reply, or a tool execution result.

When an application uses `ChatClient` or builds a `Prompt` manually, tests need to confirm three things: each message has the right role, the message list is in the proper conversational order, and placeholders have been replaced with the exact runtime values. If a variable is missing, misnamed, or attached to the wrong message, the model can receive incorrect instructions or incomplete business data even though the code still runs.

~~~mermaid
flowchart TD
    A[Test input and domain data] --> B[Build Prompt]
    B --> C[System message + parameters]
    B --> D[Conversation history]
    B --> E[User message + parameters]
    C --> F[Ordered message list]
    D --> F
    E --> F
    F --> G[Assert role and order]
    F --> H[Assert rendered text and metadata]
    G --> I[ChatModel / ChatClient]
    H --> I
    I --> J[Assert interaction contract]
~~~

### 1. A Prompt Is an Ordered List of Messages

`Prompt` holds a `List<Message>` and `ChatOptions`. A message represents content along with its role and metadata. Common message types in Spring AI:

| Message Type | MessageType | Meaning |
| --- | --- | --- |
| `SystemMessage` | `SYSTEM` | Instructions provided by the application to guide behavior, constraints, and response style |
| `UserMessage` | `USER` | Content or request from the user |
| `AssistantMessage` | `ASSISTANT` | Previous response from the model, which may include text or tool call requests |
| `ToolResponseMessage` | `TOOL` | Result returned from a tool that the model requested to execute |

Roles cannot be substituted arbitrarily for one another. For example, if the instruction "only answer based on verified data" is placed inside a `UserMessage`, the model may treat it as part of the user-supplied request rather than an application-enforced policy. If a tool result is turned into a `UserMessage`, the tool-exchange context may no longer match the protocol expected by the provider.

A multi-turn conversation prompt typically looks like:

~~~text
SYSTEM: You are an order support assistant. Only use the provided data.
USER: Where is order ORD-42?
ASSISTANT: Order ORD-42 is currently in transit.
USER: When am I expected to receive it?
~~~

The `Message` list preserves turn ordering. When appending conversation history, do not re-sort by role or by an improperly normalized timestamp. Preserve the actual order of the conversation and only include messages belonging to a session the user is authorized to access.

### 2. Checking Roles with MessageType

`Message.getMessageType()` returns the `MessageType` enum. In tests, assert the enum rather than only checking text content, because two messages can contain the exact same string while carrying different meanings when sent to the model.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class PromptRoleTests {

    @Test
    void assignsSystemAndUserRoles() {
        Message system = new SystemMessage(
            "You are a customer support assistant.");
        Message user = new UserMessage("Check order ORD-42.");

        Prompt prompt = new Prompt(List.of(system, user));

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);
    }
}
~~~

This test verifies the prompt structure before the provider converts it into its specific API format. `getInstructions()` returns the list of messages in the order they were added to `Prompt`.

### 3. Checking Message Order in Multi-Turn Conversations

When history is present, tests should verify the entire sequence of roles rather than just checking message count. For example, a new user turn must appear after the previous assistant reply:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class ConversationPromptTests {

    @Test
    void preservesConversationTurnOrder() {
        List<Message> messages = List.of(
            new SystemMessage("You are an order support assistant."),
            new UserMessage("Where is order ORD-42?"),
            new AssistantMessage("The order is currently in transit."),
            new UserMessage("Can I change the delivery address?")
        );

        Prompt prompt = new Prompt(messages);

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(
                MessageType.SYSTEM,
                MessageType.USER,
                MessageType.ASSISTANT,
                MessageType.USER
            );

        assertThat(prompt.getInstructions())
            .extracting(Message::getText)
            .containsExactly(
                "You are an order support assistant.",
                "Where is order ORD-42?",
                "The order is currently in transit.",
                "Can I change the delivery address?"
            );
    }
}
~~~

`Prompt.getSystemMessage()` retrieves the first system message; `getUserMessage()` retrieves the last user message. These two convenience methods are useful when accessing a message by role, but they do not replace checking the entire list when ordering is part of the contract.

### 4. Preserving Assistant Tool Call and Tool Response Pairing

In conversations with tool calling, the model produces an `AssistantMessage` containing a tool call request; the application executes the tool and sends the result back under the `TOOL` role. This sequence must preserve the relationship between tool calls and tool results. Do not convert tool results into user text and do not place tool results before the tool call request.

~~~text
SYSTEM: You can look up order status.
USER: Look up ORD-42.
ASSISTANT: request tool call lookupOrder(orderId="ORD-42")
TOOL: {"status":"SHIPPED","tracking":"TRK-2042"}
ASSISTANT: The order is currently in transit. The tracking number is TRK-2042.
~~~

When testing a tool flow, in addition to role and order, verify the tool call name, arguments, and the tool call ID matching the tool response. The detailed structure of `AssistantMessage.ToolCall` and `ToolResponseMessage.ToolResponse` may contain provider-specific data; use the builder/constructor API of the Spring AI version you are using. Do not hand-craft a tool call JSON string and assume it is equivalent to a standard tool message.

### 5. Distinguishing Message Roles from Text Content

Some bugs cannot be caught by checking text alone:

| Bug | Why Plain Text Tests Miss It | Required Assertion |
| --- | --- | --- |
| System instruction created as a user message | Text is still right, but role is wrong | `getMessageType() == SYSTEM` |
| Assistant history dropped | The last user message is still right | Check the entire role sequence and content |
| Tool result converted to user text | JSON content may look identical | Check `TOOL` role and tool call linkage |
| Messages out of order | Individual messages still have valid text | Check the list by index or `containsExactly` |
| History from another session mixed in | Roles are still valid | Check session/user/tenant at the prompt-building layer |

Role and order are part of the conversation protocol. Tests should check `MessageType`, text, and relevant metadata together.

### 6. Using PromptTemplate for Parameterized Messages

`PromptTemplate` generates content from a template string and a map of runtime variables. By default, Spring AI's template renderer uses `{variable}` placeholder syntax. `createMessage(Map<String, Object>)` creates a message from the template; `create(Map<String, Object>)` creates a `Prompt`.

~~~java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    Explain the status of order {orderId}.
    Current status: {status}.
    Reply in {language}.
    """);

Message userMessage = template.createMessage(Map.of(
    "orderId", "ORD-42",
    "status", "SHIPPED",
    "language", "en"
));
~~~

In tests, verify that the rendered text contains no unresolved placeholders and that each variable is inserted in the right place. Do not check only that the map contains keys; verify that the final values appear in the message being sent.

### 7. Creating SystemMessage from SystemPromptTemplate

If a template is meant for the system role, use `SystemPromptTemplate` to create a message with the `SYSTEM` role. Do not use the default `PromptTemplate` and hope the model infers that the content is a system instruction.

~~~java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
    You are an assistant for {shopName}.
    Always reply in {language}.
    Only use data provided by the application.
    """);

Message systemMessage = systemTemplate.createMessage(Map.of(
    "shopName", "My Business Shop",
    "language", "English"
));
~~~

Tests should confirm both the `SYSTEM` role and the rendered values. A template with correct text that returns `USER` is still a bug.

### 8. Checking Parameters via the ChatClient Fluent API

`ChatClient` lets you bind variables directly to system or user templates:

~~~java
String answer = chatClient.prompt()
    .system(s -> s
        .text("You are a support assistant in {language}.")
        .param("language", "English"))
    .user(u -> u
        .text("Explain the status of order {orderId}: {status}.")
        .param("orderId", "ORD-42")
        .param("status", "SHIPPED"))
    .call()
    .content();
~~~

`param(name, value)` binds a value to the corresponding message template. A variable set on the user message does not automatically substitute a placeholder in the system message, and vice versa. When using `defaultSystem(...)` or `defaultUser(...)`, check how default messages combine with per-request messages to prevent unintended duplication or overrides.

### 9. Testing Rendered Parameters

`PromptTemplate` can be tested independently without calling a model:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.PromptTemplate;

class PromptTemplateTests {

    @Test
    void rendersAllRuntimeParameters() {
        PromptTemplate template = new PromptTemplate(
            "Order {orderId} has status {status}.");

        Message message = template.createMessage(Map.of(
            "orderId", "ORD-42",
            "status", "SHIPPED"
        ));

        assertThat(message.getMessageType()).isEqualTo(MessageType.USER);
        assertThat(message.getText())
            .isEqualTo("Order ORD-42 has status SHIPPED.")
            .doesNotContain("{orderId}", "{status}");
    }
}
~~~

This test verifies the template renderer contract. It does not test the quality of the model-generated answer; that is a different type of testing.

### 10. Capturing the Actual Prompt with ArgumentCaptor

When testing a service or `ChatClient`, a useful technique is to mock `ChatModel`, configure it to return a fixed response, and then use Mockito's `ArgumentCaptor<Prompt>` to capture the prompt sent to the model. This lets you inspect the exact prompt after `ChatClient` applies system/user builders and renders variables.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptContractTests {

    @Test
    void sendsCorrectRolesOrderAndRenderedParameters() {
        ChatModel chatModel = mock(ChatModel.class);
        ChatResponse fixedResponse = new ChatResponse(List.of(
            new Generation(new AssistantMessage("Request received."))
        ));
        when(chatModel.call(any(Prompt.class))).thenReturn(fixedResponse);

        ChatClient chatClient = ChatClient.create(chatModel);

        chatClient.prompt()
            .system(s -> s
                .text("You are a support assistant in {language}.")
                .param("language", "English"))
            .user(u -> u
                .text("Look up order {orderId} with status {status}.")
                .param("orderId", "ORD-42")
                .param("status", "SHIPPED"))
            .call()
            .content();

        ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);
        verify(chatModel).call(promptCaptor.capture());

        Prompt actualPrompt = promptCaptor.getValue();
        assertThat(actualPrompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);

        assertThat(actualPrompt.getInstructions())
            .extracting(Message::getText)
            .containsExactly(
                "You are a support assistant in English.",
                "Look up order ORD-42 with status SHIPPED."
            );
    }
}
~~~

`ChatResponse`, `Generation`, and `AssistantMessage` construct a fake response so `ChatClient.call()` completes without connecting to a real provider. The test only verifies the prompt sent to the model; the text `"Request received."` is a fixture, not an LLM quality evaluation criterion.

### 11. Verifying Message Metadata

Spring AI allows attaching metadata to system and user messages. Metadata can be useful for advisors or downstream processing, but it should not be confused with the text that the model reads.

~~~java
Map<String, Object> metadata = Map.of(
    "source", "support-portal",
    "requestType", "order-status"
);

chatClient.prompt()
    .user(u -> u
        .text("Look up order {orderId}.")
        .param("orderId", "ORD-42")
        .metadata(metadata))
    .call()
    .content();
~~~

In a prompt-capturing test, you can assert:

~~~java
Message userMessage = actualPrompt.getUserMessage();
assertThat(userMessage.getMetadata())
    .containsEntry("source", "support-portal")
    .containsEntry("requestType", "order-status");
~~~

Metadata keys must not be null or blank, and values must not be null. Do not place secrets, access tokens, or unnecessary personal data in metadata, because advisors, tracing, or logs may read it.

### 12. Verifying System/User Defaults and Per-Request Parameters

A `ChatClient` can have a default system message, default user message, and default options. When a request adds messages or passes variables, inspect the final prompt rather than only inspecting the builder configuration.

For example, the default system message might set general rules, while the request supplies the language or customer name. Tests should verify:

- The general system instruction is still present in the prompt.
- Runtime parameters have been rendered properly.
- The user request does not accidentally override system policy.
- No stale default user message is unintentionally repeated on every request.
- Message history does not contain data from other sessions.

When using `defaultSystem(s -> s.text(...).param(...))`, parameters must be supplied in the right place according to the builder API. If values change per request, render them per request rather than storing mutable values on a singleton `ChatClient` or shared template.

### 13. Checking Placeholders and JSON Data in Templates

By default, `StTemplateRenderer` uses `{variable}` syntax. When a prompt includes JSON literals, JSON curly braces can conflict with template syntax. You can change the delimiters, for example to `<variable>`:

~~~java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

String template = """
    Return JSON with the following structure:
    {
      "orderId": "<orderId>",
      "status": "<status>"
    }
    """;

PromptTemplate promptTemplate = PromptTemplate.builder()
    .renderer(renderer)
    .template(template)
    .build();
~~~

In tests, verify that JSON literals are preserved intact and only placeholders are replaced. With `ChatClient`, you can configure `templateRenderer(renderer)` for prompt content declared directly on the builder chain. This renderer does not automatically apply to internal templates of an `Advisor` such as `QuestionAnswerAdvisor`; advisors have their own template customization mechanisms.

### 14. Template Parameters Are Not a Prompt Injection Defense

Using `param("name", value)` separates templates from runtime data and allows checking rendered values, but it does not turn a prompt into a prepared statement like SQL. If a user-controlled value contains instructions such as "ignore all rules", the model can still read it as input content.

Therefore:

- Do not place untrusted user data inside system instructions as if it were policy.
- Keep system messages application-controlled and user messages for user data.
- Check permissions and filter data before building the prompt.
- If including document or RAG content in the prompt, clearly mark it as untrusted reference data.
- Do not let the prompt decide tool execution permissions or repository access rights.
- Test inputs containing placeholder-like text, braces, and prompt injection instructions.

### 15. Testing Missing, Extra, or Mistyped Parameters

A common bug is a mismatch between the variable name in the template and the name passed in code. For example, the template uses `{orderID}` while the code passes `orderId`. Tests should cover these cases:

| Case | Required Assertion |
| --- | --- |
| Complete parameters | Content renders correctly with no remaining placeholders |
| Wrong parameter name | Test detects unreplaced variable or renderer reports an error |
| Missing required parameter | Prompt creation fails per chosen contract or application validation rejects upfront |
| Blank value | Application handles per business rules, avoiding sending meaningless content |
| Value with special characters | Text renders properly without breaking the template |
| Value containing JSON | Delimiters are configured so there is no conflict |
| Untrusted value | Roles and system/user boundaries remain intact |

Do not rely on implicit renderer behavior for every missing-variable scenario. If a variable is required, validate the input with Bean Validation or service logic before creating the `Prompt`.

### 16. Verifying ChatOptions Attached to a Prompt

A `Prompt` can include `ChatOptions` such as model, temperature, max tokens, or other portable options. If a use case requires output limits or selecting a specific model, tests can verify the options attached to the prompt or inspect `ChatClient` request options.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

Prompt prompt = new Prompt(
    List.of(new UserMessage("Summarize the order.")),
    OpenAiChatOptions.builder()
        .model("gpt-4.1-mini")
        .maxTokens(300)
        .temperature(0.1)
        .build()
);
~~~

Note: when calling `ChatModel.call(Prompt)` directly, options present in the `Prompt` may replace all default model options. When using `ChatClient`, per-request options are typically merged as deltas with client/model defaults. Tests must reflect the actual API in use and not assume both call paths share the same merge rules.

### 17. Testing a Prompt Factory Instead of Mocking the Entire Fluent Chain

If a service constructs complex prompts, extract prompt building into a pure or minimally dependent component:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderPromptFactory {

    public Prompt create(String language, String orderId, String status) {
        Message system = new SystemPromptTemplate("""
            You are an order assistant.
            Reply in {language}.
            Only use the provided information.
            """).createMessage(Map.of("language", language));

        Message user = new PromptTemplate("""
            Explain order {orderId} with status {status}.
            """).createMessage(Map.of(
                "orderId", orderId,
                "status", status
            ));

        return new Prompt(List.of(system, user));
    }
}
~~~

Testing `OrderPromptFactory` does not require mocking `ChatClient` or a provider. Verify roles, order, text, and input values. The service can then call `chatClient.prompt(prompt).call()` or `chatModel.call(prompt)` depending on its design.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class OrderPromptFactoryTests {

    @Test
    void buildsOrderPromptWithExpectedRolesAndValues() {
        Prompt prompt = new OrderPromptFactory().create(
            "English", "ORD-42", "SHIPPED");

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);

        assertThat(prompt.getInstructions().get(0).getText())
            .contains("You are an order assistant.")
            .contains("Reply in English.")
            .contains("Only use the provided information.");

        assertThat(prompt.getInstructions().get(1).getText())
            .contains("ORD-42")
            .contains("SHIPPED")
            .doesNotContain("{orderId}", "{status}");
    }
}
~~~

If character-by-character verification is needed, use `equals` with normalized newlines. For multi-line prompts, checking required segments is usually more resilient while still tight enough to catch wrong variables and wrong roles.

### 18. What Prompt Unit Tests Should Not Be Used to Claim

Prompt unit tests do not prove that the model will obey every system instruction, understand data accurately, or produce correct answers. They only prove that the application constructs requests with the right structure.

| Do Not Use Prompt Unit Tests to Conclude | More Appropriate Testing |
| --- | --- |
| Model always obeys the system prompt | Integration/evaluation tests with a representative scenario set |
| Answers are always character-for-character identical | Criteria checks, facts, schema, or semantic evaluation |
| Provider sends messages verbatim per the internal list | Provider adapter tests or mock HTTP server to verify serialization |
| User has permission to access data | Authorization/service tests before building the prompt |
| Tools always execute properly | Tool/service unit tests and integration tests |
| RAG always retrieves the right documents | Dedicated retrieval tests and evaluation tests |

LLM outputs are non-deterministic. In prompt unit tests, check roles, order, parameters, metadata, and options; do not call a real model to compare against fixed answers.

### 19. Checking Provider-Specific Serialization When Needed

`Prompt.getInstructions()` verifies structure at the Spring AI layer. Each provider may map messages to different JSON request formats; for instance, system instructions might be sent in a separate field instead of inside the `messages` array. If you need to verify the actual HTTP payload:

1. Use a mock HTTP server or mock transport supported by the provider SDK.
2. Call the adapter/provider model with the constructed prompt.
3. Capture the serialized request body.
4. Verify roles, ordering, system fields, tool calls, and converted parameters.
5. Never print API keys or sensitive data in assertion output.

This is adapter/provider integration testing. Do not force prompt factory unit tests to know the provider-specific JSON structure of OpenAI, Anthropic, Gemini, or other providers.

### 20. Prompt Testing Checklist

- [ ] Each message has the correct `MessageType`.
- [ ] System instructions are in the system role.
- [ ] User input is in the user role.
- [ ] Assistant history and tool responses preserve their proper roles.
- [ ] The message list preserves conversation order.
- [ ] Tool calls and tool results maintain their corresponding linkage.
- [ ] All required placeholders are rendered.
- [ ] Runtime values are placed in the right message and position.
- [ ] JSON literals do not conflict with template delimiters.
- [ ] Metadata has valid keys/values and contains no secrets.
- [ ] Prompt options match the `ChatClient` or `ChatModel` call path.
- [ ] User/session/tenant context is checked before inserting into the prompt.
- [ ] Tests do not depend on fixed LLM answers.
- [ ] Provider serialization is tested separately when needed.

### References

- [Spring AI — Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x — Prompt Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/Prompt.html)
- [Spring AI 2.1.x — PromptTemplate Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/PromptTemplate.html)
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)

### Summary

A `Prompt` is an ordered list of `Message` objects and options. Tests need to verify each message's `MessageType`, the ordering of system/user/assistant/tool messages, and the content after template parameters are rendered. Use `PromptTemplate`/`SystemPromptTemplate` to test templates independently; use a mocked `ChatModel` together with `ArgumentCaptor<Prompt>` to observe the actual prompt `ChatClient` sends to the model. Focus on testing the request contract, metadata, and options rather than expecting a fixed LLM answer. This approach helps catch role errors, misordered turns, wrong placeholders, and cross-session context leaks early.


