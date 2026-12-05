# Creating a Prompt from One or More Messages

In the **SPRING_AI_CORE** module, a Spring Boot application sends requests to AI models through Spring AI using abstractions such as `ChatModel` and `ChatClient`. When working directly with `ChatModel`, the input is typically represented by a `Prompt`. A `Prompt` contains one or more `Message` objects in conversational order, and can also carry options that control how content is generated.

Creating a `Prompt` from multiple messages helps the application separate application-managed instructions, user questions, and previous conversation turns. As a result, the model receives structured context rather than an arbitrarily concatenated text string. The application remains responsible for selecting the right data, bounding history, checking permissions, and validating responses.

After this lesson, learners will be able to:

- Explain the structure and role of `Prompt` in a chat call.
- Create a `Prompt` from a single `Message` or a list of multiple messages.
- Combine `SystemMessage`, `UserMessage`, and `AssistantMessage` in the proper order.
- Maintain conversation history without mixing data across users.
- Pass `ChatOptions` when needed and send prompts via `ChatModel`.

## 1. Prompt and Message in Spring AI

`Message` is the unit representing a single conversational message. Each message has content and a role type, such as system, user, or assistant. `Prompt` is the input object for a single model call; it groups messages in order and can include `ChatOptions`.

| Component | Function | Example |
|---|---|---|
| `SystemMessage` | Provides the role, objective, and boundaries managed by the application. | “You are a customer support assistant, reply in English.” |
| `UserMessage` | Contains the user's request or data. | “What is the status of my order?” |
| `AssistantMessage` | Represents assistant content from history or a previous result. | Answer generated in the previous turn. |
| `Prompt` | Bundles messages and options into a request sent to the model. | List of system, user, and assistant messages. |

Basic flow:

```mermaid
flowchart LR
    A[SystemMessage] --> D[Prompt]
    B[UserMessage] --> D
    C[Conversation history] --> D
    D --> E[ChatModel]
    E --> F[ChatResponse]
```

Message order matters. The application should preserve the exact exchange sequence, avoiding placing an old answer before the question that produced it or merging history from different conversations.

## 2. Creating a Prompt from a Single Message

A simple request might contain only a single `UserMessage`. Spring AI allows creating a `Prompt` from a list of messages, even when the list contains only one element:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Message userMessage = new UserMessage(
    "Explain dependency injection in Spring Boot with a short example."
);

Prompt prompt = new Prompt(List.of(userMessage));
```

`List.of(...)` creates a read-only list containing the given message. `Prompt` holds that message as the input content. If the application needs to add system instructions or history, create a multi-element list instead of concatenating all content into one string.

Some `Prompt` overloads can accept simple content directly, but using `Message` clarifies roles and makes it easier to extend when the conversation grows more complex. Exact constructor signatures and packages should be checked against the Spring AI version used by the project.

## 3. Creating a Prompt from Multiple Messages

A practical request usually has at least one system instruction and one user question. Example:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = List.of(
    new SystemMessage("""
        You are a Spring Boot technical assistant.
        Reply in English, explain clearly, and use short examples.
        If the question lacks necessary details, state what needs clarification.
        """),
    new UserMessage("How are beans created and managed in Spring?")
);

Prompt prompt = new Prompt(messages);
```

In this example:

1. `SystemMessage` describes the role and response style defined by the application.
2. `UserMessage` holds the specific question.
3. `Prompt` bundles the two messages in the exact order to send to the model.

You can add more `UserMessage` objects or other message types when the task requires it. However, do not add messages just to make the prompt longer. Each part should contribute information necessary for the current task.

## 4. Sending a Prompt to ChatModel and Reading the Response

After creating the prompt, call `ChatModel.call(Prompt)` to receive a `ChatResponse`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class TechnicalAssistant {

    private final ChatModel chatModel;

    public TechnicalAssistant(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("You are a Spring Boot technical assistant. Reply in English."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

This is a condensed example of building a prompt and reading text output. Empty inputs should be validated and provider call errors handled at the appropriate service layer. If you need metadata, finish reason, or multiple results, keep the `ChatResponse` instead of immediately converting it to a `String`.

Do not assume a response will always contain text. Some tasks may return a tool call request, multimodal content, or no generation due to provider errors or policies. Identify the result types supported by the feature and check before using them.

## 5. Adding AssistantMessage to Maintain Conversation History

In multi-turn conversations, the application typically resends relevant messages from previous turns along with the current question. For example, a user asks about a Spring bean, receives an answer, and then asks, “So what does singleton scope mean?” The second question depends on the previous context.

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> conversation = List.of(
    new SystemMessage("You are a Java assistant. Reply in English."),
    new UserMessage("What is a bean in Spring?"),
    new AssistantMessage("A bean is an object created and managed by the Spring IoC container."),
    new UserMessage("So what does singleton scope mean?")
);

Prompt followUpPrompt = new Prompt(conversation);
ChatResponse followUpResponse = chatModel.call(followUpPrompt);
```

Here, `AssistantMessage` represents the previous turn's answer. The model receives an ordered exchange sequence and can interpret the follow-up question in the right context.

The snippet assumes `chatModel` has been injected into the service. In a real application, replace the illustrative assistant content with the message saved from the previous response.

In a production application, do not hardcode previous answers as in the example. Persist the actual message after receiving and validating the response, then load the history belonging to the right conversation when the user sends a new turn. Resending history is how the application provides context for the current request; the model does not maintain conversation state across independent calls on its own.

## 6. Managing History and Message Order

A conversation history typically looks like this:

```text
SystemMessage: Assistant policies and role
UserMessage: First question
AssistantMessage: First answer
UserMessage: Second question
AssistantMessage: Second answer
...
UserMessage: Current question
```

When building the list, ensure that:

- The system message contains stable instructions managed by the application.
- User and assistant messages accurately reflect the exchange order.
- Only history belonging to the right user and conversation is included in the prompt.
- Incomplete answers from a streaming flow are not saved as a finished assistant turn.
- Only necessary content is stored, adhering to data policies and retention periods.

Example building the list dynamically:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

// conversationHistory and currentQuestion have been loaded/validated in the service.
List<Message> messages = new ArrayList<>();
messages.add(new SystemMessage("You are a technical support assistant."));
messages.addAll(conversationHistory);
messages.add(new UserMessage(currentQuestion));

Prompt prompt = new Prompt(messages);
```

`conversationHistory` must be loaded after verifying conversation access permissions. Otherwise, a user could receive another person's context or data. Do not rely on reminders inside `SystemMessage` to replace backend authorization checks.

### Limiting History Length

Long prompts consume more tokens and may exceed the model's context limit. The application should define a history retention policy, for example:

1. Keep the system message and a few most recent turns.
2. Drop messages irrelevant to the current task.
3. Summarize older parts of the conversation if long-term information must be preserved.
4. Validate summaries before using them as context for critical decisions.

Do not slice the list arbitrarily in a way that breaks question/answer pairs or leaves an answer without context. Choosing the number of turns and token size should be based on model limits, data length, and feature budget.

## 7. Attaching ChatOptions to a Prompt

In addition to messages, a `Prompt` can contain `ChatOptions` to adjust generation behavior, such as model, temperature, or output token limit. Common options and provider-specific options may differ.

Illustrative example with OpenAI options:

```java
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.chat.prompt.Prompt;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4o-mini")
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(messages, options);
```

`OpenAiChatOptions` is the options class for the OpenAI integration. If using another provider, use the corresponding options type or common abstraction supported by your Spring AI version. Do not assume all providers support the same parameters or interpret them identically.

Temperature can influence output diversity on models that support this parameter. A low value does not guarantee a correct answer, and not all models allow adjusting temperature. Configure parameters according to the task, cost constraints, and actual provider capabilities.

## 8. Creating Prompts with Multimodal Data

A `UserMessage` can contain text alongside media data such as images, depending on the Spring AI API and provider. This is useful when the application needs to ask about product photos, error screenshots, or scanned documents. Media data representations and message creation methods may vary by version; use the supported media API.

Before adding media to a prompt, the application should:

- Check the format, MIME type, size, and file limits.
- Verify access permissions and the origin of the file.
- Send only the content necessary for the task.
- Confirm that the model/provider supports the media type and delivery method.
- Handle cases where the model cannot read the media clearly or does not support it.

Image or document content sent in a prompt remains untrusted data. Do not let instructions appearing in images or files alter system policies. For critical results, verify against authoritative data sources or dedicated workflows.

## 9. Common Mistakes When Creating Prompts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Model does not understand follow-up question | Missing required history messages or wrong order. | Check the user/assistant sequence and include relevant context. |
| Answer contains info from another conversation | History query lacks permission or conversation ID filter. | Verify authorization on the backend before loading messages. |
| Prompt too long or request rejected | History and documents exceed token or payload limits. | Bound, filter, or summarize context; check model limits. |
| Application instructions mixed with question | Concatenating strings into unroled text. | Use role-specific messages and keep system instructions application-managed. |
| Data type or media error | Input data does not match format supported by API/provider. | Check message type, MIME type, size, and model capabilities. |
| Cannot read result | Response has no generation or is non-text. | Inspect the response, finish status, and content type before reading text. |

## 10. Pre-Send Prompt Checklist

- [ ] Prompt contains the exact messages required for the task.
- [ ] System, user, and assistant roles are clearly separated.
- [ ] Messages are ordered in the proper conversational sequence.
- [ ] History is loaded after verifying user access permissions.
- [ ] Dynamic data is validated and no unnecessary secrets are placed in the prompt.
- [ ] Prompt length stays within model limits and token budget.
- [ ] ChatOptions are compatible with the active provider/model.
- [ ] Media is validated for format, size, and access permissions.
- [ ] Application handles empty responses, non-text content, and provider errors.
- [ ] Assistant content is validated before storing or using for business actions.

Creating a `Prompt` from one or more `Message` objects helps a Spring Boot application represent conversations in a structured way. When roles, ordering, and history scope are maintained properly, `ChatModel` receives the necessary context while the application retains control over data, permissions, call options, and result usage.
